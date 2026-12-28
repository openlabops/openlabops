# -*- coding: utf-8 -*-
"""
L1 單機生命週期模組 (engine/ops/node.py)
收斂 onboard.py / lab_node.py 特有之單機納管參數、Push 範圍解析、遠端公鑰撤銷與節點除役。
零 UI、零 ANSI、零 argparse [L1 邊界規範]。
詳細說明見 docs/code/ops-node.md。
"""

import json
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Callable, Optional

from engine.core.onboard_core import is_safe_hostname, sanitize_hostname
from engine.ops.base import OPS_DIR, get_default_target_user, get_nodes_dir, is_openlab_mode


def get_push_allowed_subnets(ops_dir: Optional[Path] = None) -> str:
    """
    從站點 manifest 解析 Push 模式內部網段清單。
    - OpenLabOps: 僅 service_lan (192.168.1.0/24) 與 openlab_mesh (10.140.0.0/24)。
    - OpenLabOps: 預設 flat_lan / service_lan (192.168.1.0/24)。
    （註：此為 Push 目標網段範圍，不等於 automation key 的 push_source_ips / from="..."。）
    """
    base = ops_dir or OPS_DIR
    manifest_file = base / "conf" / "openlab.manifest.yml"
    if not manifest_file.exists():
        manifest_file = base / "conf" / "openlab.manifest.yml"
    subnets = []
    if manifest_file.exists():
        with open(manifest_file, "r", encoding="utf-8") as f:
            in_networks = False
            for line in f:
                stripped = line.strip()
                if stripped.startswith("networks:"):
                    in_networks = True
                    continue
                if in_networks:
                    if line and not line.startswith(" ") and not line.startswith("\t"):
                        break
                    if ":" in stripped:
                        k, v = stripped.split(":", 1)
                        k = k.strip()
                        v = v.split("#")[0].strip().strip('"\'')
                        if k in ["flat_lan", "service_lan", "openlab_mesh", "homelab_cidr"] and v:
                            if v not in subnets:
                                subnets.append(v)
    if subnets:
        return ",".join(subnets)
    return "192.168.1.0/24" if is_openlab_mode(base) else "192.168.1.0/24,10.140.0.0/24"


import re

_SAFE_USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")


def is_safe_username(username: str) -> bool:
    return bool(username and _SAFE_USERNAME_RE.match(username))


def revoke_remote_management_key(
    host: str,
    target_user: Optional[str] = None,
    timeout: int = 8,
    ops_dir: Optional[Path] = None,
) -> bool:
    """
    連線至遠端節點，自其 ~/.ssh/authorized_keys 中收回管理端公鑰（解除管控）。
    100% 原生 Python 標準庫調用 OpenSSH。
    """
    if not is_safe_hostname(str(host)):
        return False
    target_user = target_user or get_default_target_user(ops_dir or OPS_DIR)
    if not is_safe_username(str(target_user)):
        return False
    pubkeys_to_revoke = []
    for cand in [
        Path.home() / ".ssh" / f"{target_user}.pub",
        Path.home() / ".ssh" / f"{target_user}.key.pub",
        Path.home() / ".ssh" / "ansible.pub",
        Path.home() / ".ssh" / "ansible.key.pub",
        Path.home() / ".ssh" / "ansible.pub",
        Path.home() / ".ssh" / "ansible.key.pub",
    ]:
        if cand.exists():
            try:
                content = cand.read_text(encoding="utf-8").strip()
                parts = content.split()
                if len(parts) >= 2:
                    pubkeys_to_revoke.append(parts[1])
                elif content:
                    pubkeys_to_revoke.append(content)
            except OSError:
                pass

    priv_key = None
    for cand_k in [
        Path.home() / ".ssh" / f"{target_user}.key",
        Path.home() / ".ssh" / "ansible.key",
        Path.home() / ".ssh" / "ansible.key",
        Path.home() / ".ssh" / "id_ed25519",
    ]:
        if cand_k.exists():
            priv_key = cand_k
            break

    unique_keys = [k for k in sorted(set(pubkeys_to_revoke)) if k]
    if not unique_keys:
        return False

    grep_filters = " ".join([f"-e {shlex.quote(k)}" for k in unique_keys])
    remote_sh = (
        f"if [ -f ~/.ssh/authorized_keys ]; then "
        f"(grep -vF {grep_filters} ~/.ssh/authorized_keys > ~/.ssh/authorized_keys.tmp || true) && "
        f"mv ~/.ssh/authorized_keys.tmp ~/.ssh/authorized_keys && "
        f"chmod 0600 ~/.ssh/authorized_keys && "
        f"echo '===REVOKE_SUCCESS==='; "
        f"else echo '===REVOKE_NO_FILE==='; fi"
    )

    ssh_cmd = [
        "ssh",
        "-o", "StrictHostKeyChecking=accept-new",
        "-o", "BatchMode=yes",
        "-o", f"ConnectTimeout={timeout}",
    ]
    if priv_key:
        ssh_cmd.extend(["-i", str(priv_key)])
    ssh_cmd.extend(["--", f"{target_user}@{host}", remote_sh])

    try:
        res = subprocess.run(ssh_cmd, capture_output=True, text=True, timeout=timeout + 2)
        return "===REVOKE_SUCCESS===" in res.stdout or "===REVOKE_NO_FILE===" in res.stdout
    except (subprocess.SubprocessError, OSError):
        return False


def decommission_node(
    target: str,
    target_user: Optional[str] = None,
    purge: bool = False,
    no_revoke: bool = False,
    callback: Optional[Callable[[str], None]] = None,
    ops_dir: Optional[Path] = None,
) -> bool:
    """除役並移除指定節點事實與管控公鑰。"""
    base = ops_dir or OPS_DIR
    classifier_py = base / "engine" / "classifier.py"

    def emit(msg: str) -> None:
        if callback:
            callback(msg)

    if not is_safe_hostname(str(target)):
        emit(f"[✗] Error: Invalid target hostname '{target}'.")
        return False

    if target_user is not None and not is_safe_username(str(target_user)):
        emit(f"[✗] Error: Invalid target username '{target_user}'.")
        return False

    target_file = None
    target_hname = str(target)
    target_data = {}

    nodes_dir = get_nodes_dir(base)
    if (nodes_dir / f"{target}.json").exists():
        target_file = nodes_dir / f"{target}.json"
    else:
        for p in nodes_dir.glob("*.json"):
            if p.name == "current.json":
                continue
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                if (data.get("hostname") or "").lower() == target.lower() or data.get("primary_ip") == target:
                    target_file = p
                    target_data = data
                    target_hname = data.get("hostname", target)
                    break
            except (OSError, json.JSONDecodeError) as e:
                emit(f"[!] Warning: Failed to parse node file {p}: {e}")
                continue

    if not target_file:
        emit(f"[✗] Error: Node '{target}' facts not found in {nodes_dir}.")
        return False

    if not target_data and target_file.exists():
        try:
            target_data = json.loads(target_file.read_text(encoding="utf-8"))
            target_hname = target_data.get("hostname", target)
        except (OSError, json.JSONDecodeError):
            pass

    target_hname = sanitize_hostname(str(target_hname), fallback=sanitize_hostname(str(target)))
    target_ip = target_data.get("primary_ip") or target_data.get("ansible_host") or target
    target_account = target_user or target_data.get("ansible_user") or get_default_target_user(base)

    emit(f"Decommissioning Node: {target_hname} ({target_ip})")

    if not no_revoke:
        emit(f"  • Attempting to revoke management key from [{target_hname}] ({target_ip})...")
        revoked = revoke_remote_management_key(target_ip, target_user=target_account)
        if revoked:
            emit("    [✓] Remote management key successfully revoked from authorized_keys.")
            emit(f"    [✓] Target node [{target_hname}] is now unmanaged.")
        else:
            emit(f"    [!] Warning: Could not connect to [{target_ip}] to revoke key (offline or already unmanaged).")
    else:
        emit("  [!] Notice: Remote key revocation skipped.")

    if purge:
        target_file.unlink(missing_ok=True)
        emit(f"  [✓] Node facts purged: {target_file}")
        if is_safe_hostname(target_hname):
            for backup_root in [
                Path("/tmp/dr_backup_vault") / target_hname,
                base.parent / "openlab-configs" / "backups" / target_hname,
                base.parent / "openlab-configs" / "backups" / target_hname,
            ]:
                if backup_root.exists():
                    shutil.rmtree(backup_root, ignore_errors=True)
                    emit(f"  [✓] Purged backup vault directory: {backup_root}")
    else:
        archive_dir = nodes_dir / "archive"
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive_file = archive_dir / f"{target_hname}_{int(time.time())}.json"
        target_file.rename(archive_file)
        emit(f"  [✓] Node facts archived to: {archive_file}")

    if classifier_py.exists():
        emit("  • Re-compiling Ansible inventory/hosts.yml & current.json...")
        subprocess.run([sys.executable, str(classifier_py), "--apply"], capture_output=True)

    emit(f"  [✓] Node [{target_hname}] decommission complete.")
    return True
