# -*- coding: utf-8 -*-
"""
L1 正式金鑰產生與三階段輪換交接模組 (engine/ops/rotate.py)
從 engine/initialize.py 抽離，零 ANSI、零 UI，透過 callback 回報進度。
"""

import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from engine.ops.base import OPS_DIR, get_default_target_user, get_inventory_dir
from engine.ops.ssh_pty import execute_pty_ssh


def _run_ssh_with_backoff(cmd_list: List[str], stdin_data: Optional[str] = None, retries: int = 2):
    """遇到 SSH 交握限流或瞬斷時進行短暫退避重試，避免觸發 MaxStartups / 防火牆限流。"""
    transient_markers = (
        "kex_exchange_identification",
        "Connection reset by peer",
        "Connection closed by",
        "Connection timed out",
    )
    last_res = None
    for attempt in range(retries + 1):
        last_res = subprocess.run(
            cmd_list,
            input=stdin_data,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        if last_res.returncode == 0:
            return last_res
        err_txt = last_res.stderr or ""
        if attempt < retries and any(m in err_txt for m in transient_markers):
            time.sleep(1.5 * (attempt + 1))
            continue
        return last_res
    return last_res


def run_key_rotation_handover(
    targets: List[Dict[str, Any]],
    ephemeral_key_path: Optional[Path],
    ephemeral_pubkey: str,
    allowed_from_subnets: str,
    ansible_user: Optional[str] = None,
    callback: Optional[Callable[[str], None]] = None,
    ops_dir: Optional[Path] = None,
    inventory_dir: Optional[Path] = None,
) -> bool:
    """
    金鑰輪換交接階段（純 L1，零 ANSI）：
    1. 產生或驗證正式生產金鑰 (~/.ssh/<ansible_user>.key)
    2. 優先透過 rotate-ansible-keys.yml 或 SSH/PTY 追加正式公鑰（含 from= 限制）並移除臨時公鑰
    3. 使用新私鑰驗證 SSH 連線
    4. 銷毀本地臨時引導金鑰 (/tmp/lab_bootstrap_keys)
    """
    base = ops_dir or OPS_DIR
    ansible_user = ansible_user or get_default_target_user(base)
    inv_dir = inventory_dir or get_inventory_dir(base)

    def _log(msg: str) -> None:
        if callback:
            try:
                callback(msg)
            except Exception:
                pass

    _log(f"  • Generating Permanent Production SSH Key Pair for '{ansible_user}'...")
    ssh_home = Path(os.environ.get("LAB_SSH_HOME", str(Path.home() / ".ssh")))
    ssh_home.mkdir(mode=0o700, exist_ok=True)
    perm_key = ssh_home / f"{ansible_user}.key"
    perm_pub = ssh_home / f"{ansible_user}.pub"

    keygen_pub = Path(str(perm_key) + ".pub")
    if not perm_key.exists():
        subprocess.run(
            [
                "ssh-keygen", "-t", "ed25519", "-N", "",
                "-f", str(perm_key),
                "-C", f"{ansible_user}@openlab-master",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        perm_key.chmod(0o600)
    else:
        _log(f"  [•] Existing Permanent Key preserved: {perm_key}")

    derived_res = subprocess.run(["ssh-keygen", "-y", "-P", "", "-f", str(perm_key)], capture_output=True, text=True)
    if derived_res.returncode == 0 and derived_res.stdout.strip():
        derived_pub = derived_res.stdout.strip()
        derived_body = " ".join(derived_pub.split()[:2])
        if keygen_pub.exists():
            existing_pub = keygen_pub.read_text(encoding="utf-8").strip()
            existing_body = " ".join(existing_pub.split()[:2])
            if existing_body == derived_body:
                perm_pub_text = existing_pub
            else:
                _log(f"  [!] Detected mismatched {keygen_pub.name}; regenerating from {perm_key.name}...")
                perm_pub_text = f"{derived_pub} {ansible_user}@openlab-master"
                keygen_pub.write_text(perm_pub_text + "\n", encoding="utf-8")
        else:
            perm_pub_text = f"{derived_pub} {ansible_user}@openlab-master"
        perm_pub.write_text(perm_pub_text + "\n", encoding="utf-8")
    elif keygen_pub.exists():
        perm_pub_text = keygen_pub.read_text(encoding="utf-8").strip()
        perm_pub.write_text(perm_pub_text + "\n", encoding="utf-8")
    elif perm_pub.exists():
        perm_pub_text = perm_pub.read_text(encoding="utf-8").strip()
    else:
        raise RuntimeError(f"Failed to derive or read public key for {perm_key}: {derived_res.stderr.strip()}")

    _log(f"  [✓] Permanent Key Generated: {perm_key}")
    _log(f'  • Injecting Defined from IP Restriction: from="{allowed_from_subnets}"')

    ansible_bin = shutil.which("ansible-playbook")
    playbook_file = base / "ansible" / "playbooks" / "rotate-ansible-keys.yml"
    inventory_file = inv_dir / "hosts.yml"
    if not inventory_file.exists():
        inventory_file = base / "ansible" / "inventory" / "hosts.yml"

    playbook_servers_rotated = False
    if ansible_bin and playbook_file.exists() and inventory_file.exists():
        _log(f"  • Invoking Official Ansible Playbook: {playbook_file.name} (Three-Stage Protocol)...")
        rot_cmd = [
            ansible_bin,
            "-i", str(inventory_file),
            str(playbook_file),
            "-e", f"bootstrap_key={ephemeral_key_path}",
            "-e", "target_hosts=servers",
            "-e", f"ansible_user={ansible_user}",
            "-e", f"custom_pub_key_path={perm_pub}",
            "-e", f"new_pub_key_path={perm_pub}",
            "-e", f"new_priv_key_path={perm_key}",
            "-e", f"old_pub_key={ephemeral_pubkey}",
            "-e", f'ansible_key_options=from="{allowed_from_subnets}"',
        ]
        res = subprocess.run(rot_cmd, capture_output=True, text=True)
        if res.returncode == 0:
            _log("  [✓] Fleet Servers key rotation succeeded via rotate-ansible-keys.yml!")
            playbook_servers_rotated = True
        else:
            _log(f"  [!] Note: Ansible playbook rotation output:\n{res.stdout.strip()[-300:] if res.stdout else ''}")

    all_rotated = True
    for tgt in targets:
        t_ip = tgt.get("ip")
        t_name = tgt.get("name", t_ip)
        is_appliance = (
            tgt.get("node_category") in ("appliance", "hypervisor", "storage")
            or tgt.get("inv_group_role") == "appliances"
            or tgt.get("appliance_type") in ("storage", "kvm")
        )
        t_target_user = tgt.get("target_user")
        if not t_target_user:
            t_target_user = "root" if is_appliance else ansible_user
        t_port = int(tgt.get("ssh_port") or tgt.get("port") or 22)

        if playbook_servers_rotated and not is_appliance and t_target_user == ansible_user:
            _log(f"  • Verifying Handover on [{t_name}] ({t_ip}) with Permanent Key...")
        else:
            _log(f"  • Rotating SSH Key on [{t_name}] ({t_ip})...")
            new_entry = f'from="{allowed_from_subnets}" {perm_pub_text}'
            q_user = shlex.quote(str(t_target_user))
            q_new_entry = shlex.quote(new_entry)
            q_eph_pub = shlex.quote(str(ephemeral_pubkey))
            rotate_script = f"""
set -e
/sbin/mount -u -w /cf 2>/dev/null || true
TARGET_USER={q_user}
USER_HOME=""
if command -v getent >/dev/null 2>&1; then
    USER_HOME=$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || true)
fi
if [ -z "$USER_HOME" ] && [ -f /etc/passwd ]; then
    USER_HOME=$(grep -E "^${{TARGET_USER}}:" /etc/passwd 2>/dev/null | cut -d: -f6 || true)
fi
if [ -z "$USER_HOME" ] || [ ! -d "$USER_HOME" ]; then
    if [ "$TARGET_USER" = "root" ]; then
        USER_HOME="/root"
    else
        USER_HOME="/home/$TARGET_USER"
    fi
fi
AUTH_FILE="$USER_HOME/.ssh/authorized_keys"
[ -f /cf/conf/authorized_keys ] && AUTH_FILE="/cf/conf/authorized_keys"
[ -f /etc/ssh/keys-root/authorized_keys ] && AUTH_FILE="/etc/ssh/keys-root/authorized_keys"
mkdir -p "$USER_HOME/.ssh" 2>/dev/null || true
chmod 0700 "$USER_HOME/.ssh" 2>/dev/null || true

printf '%s\\n' {q_new_entry} >> "$AUTH_FILE"

grep -vF -- {q_eph_pub} "$AUTH_FILE" > "$AUTH_FILE.tmp" || true
if [ -s "$AUTH_FILE.tmp" ]; then
    mv -f "$AUTH_FILE.tmp" "$AUTH_FILE"
else
    rm -f "$AUTH_FILE.tmp"
fi
chmod 0600 "$AUTH_FILE"
[ -f /cf/conf/authorized_keys ] && cp -f /cf/conf/authorized_keys /root/.ssh/authorized_keys 2>/dev/null || true
/sbin/mount -u -r /cf 2>/dev/null || true
[ -x /sbin/auto-backup.sh ] && /sbin/auto-backup.sh >/dev/null 2>&1 || true
"""
            candidate_keys: List[Path] = []
            if ephemeral_key_path and ephemeral_key_path.exists():
                candidate_keys.append(ephemeral_key_path)
            if perm_key and perm_key.exists() and perm_key not in candidate_keys:
                candidate_keys.append(perm_key)
            if tgt.get("key_file"):
                kf = Path(os.path.expanduser(tgt["key_file"]))
                if kf.exists() and kf not in candidate_keys:
                    candidate_keys.append(kf)

            res = None
            if candidate_keys:
                cmd = [
                    "ssh",
                    "-o", "BatchMode=yes",
                    "-o", "StrictHostKeyChecking=accept-new",
                    "-o", "UserKnownHostsFile=/dev/null",
                    "-o", "IdentitiesOnly=yes",
                    "-o", "ConnectTimeout=5",
                    "-p", str(t_port),
                ]
                for cand_k in candidate_keys:
                    cmd.extend(["-i", str(cand_k)])
                cmd.extend([f"{t_target_user}@{t_ip}", "sh"])
                res = _run_ssh_with_backoff(cmd, stdin_data=rotate_script)

            if res is None or (res.returncode != 0 and "Permission denied" in (res.stderr or "")):
                u = tgt.get("initial_user") or tgt.get("user") or t_target_user
                p = tgt.get("initial_password")
                k = tgt.get("key_file")
                if p or k:
                    inner_cmd = (
                        f"TARGET_USER={q_user}; "
                        f'USER_HOME=$(getent passwd "$TARGET_USER" 2>/dev/null | cut -d: -f6 || echo "/home/$TARGET_USER"); '
                        f'[ -z "$USER_HOME" ] && USER_HOME="/home/$TARGET_USER"; '
                        f'mkdir -p "$USER_HOME/.ssh" && chmod 0700 "$USER_HOME/.ssh" && '
                        f"printf '%s\\n' {q_new_entry} >> \"$USER_HOME/.ssh/authorized_keys\" && "
                        f'chmod 0600 "$USER_HOME/.ssh/authorized_keys"'
                    )
                    code, out = execute_pty_ssh(
                        host=str(t_ip),
                        user=str(u),
                        port=t_port,
                        password=p,
                        key_file=k,
                        command=f"sudo sh -c {shlex.quote(inner_cmd)}",
                        timeout=15,
                    )
                    res = subprocess.CompletedProcess(args=[], returncode=code, stderr=out if code != 0 else "")

            if res is None or res.returncode != 0:
                err_msg = res.stderr.strip() if res and res.stderr else "Unknown SSH error"
                _log(f"  [✗] Failed to rotate key on {t_name} ({t_ip}): {err_msg}")
                all_rotated = False
                continue

        verify_cmd = [
            "ssh",
            "-o", "BatchMode=yes",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", "IdentitiesOnly=yes",
            "-o", "ConnectTimeout=5",
            "-p", str(t_port),
            "-i", str(perm_key),
            f"{t_target_user}@{t_ip}",
            "echo 'OK'",
        ]
        v_res = _run_ssh_with_backoff(verify_cmd)
        if v_res.returncode == 0:
            _log(f"  [✓] Handover Verified on {t_name} ({t_ip}) with Permanent Key & Defined from IP!")
        else:
            _log(f"  [✗] Verification failed on {t_name} ({t_ip}) with Permanent Key!")
            all_rotated = False

    shutil.rmtree("/tmp/lab_bootstrap_keys", ignore_errors=True)
    _log("  [✓] Ephemeral Bootstrap Keys purged from /tmp/ (Zero Residual).")

    return all_rotated
