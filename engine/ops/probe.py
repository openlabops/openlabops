# -*- coding: utf-8 -*-
"""
L1 既有 SSH 金鑰連通性探測模組 (engine/ops/probe.py)
從 engine/onboard.py 抽離，零 ANSI 色彩、零 UI 耦合，透過 callback 回報進度。
"""

import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from engine.ops.base import OPS_DIR, get_default_operator_user


def verify_existing_key_connectivity(
    targets: List[Dict[str, Any]],
    default_user: Optional[str] = None,
    callback: Optional[Callable[[str], None]] = None,
    ssh_dir: Optional[Path] = None,
) -> Tuple[List[Dict[str, Any]], List[Tuple[Dict[str, Any], str]]]:
    """
    [INV-04] 強制執行現有金鑰連線確認 (Existing Key Connectivity Verification)。
    回傳 (verified_targets, failed_targets)，其中 failed_targets 元素為 (target, err_msg)。
    """
    default_user = default_user or get_default_operator_user(OPS_DIR)
    def _log(msg: str) -> None:
        if callback:
            try:
                callback(msg)
            except Exception:
                pass

    _log(f"  • [Mandatory Verification] Probing Existing SSH Key Connectivity to Fleet ({len(targets)} Nodes)...")
    verified: List[Dict[str, Any]] = []
    failed: List[Tuple[Dict[str, Any], str]] = []

    base_ssh_dir = ssh_dir or (Path.home() / ".ssh")

    for t in targets:
        name = t.get("name", t.get("ip"))
        ip = t.get("ip", name)
        user = t.get("initial_user") or t.get("user") or default_user
        port = int(t.get("ssh_port") or t.get("port") or 22)
        key_file = t.get("key_file")

        candidate_keys: List[Path] = []
        if key_file:
            kp = Path(key_file).expanduser()
            if kp.exists():
                candidate_keys.append(kp)
            elif (base_ssh_dir / key_file).exists():
                candidate_keys.append(base_ssh_dir / key_file)
            elif (base_ssh_dir / f"{key_file}.key").exists():
                candidate_keys.append(base_ssh_dir / f"{key_file}.key")

        for ck in ["gateway.key", "id_user.key", "ansible.key", "ansible.key", "openlab.key", "id_ed25519", "id_rsa", "id_ecdsa"]:
            p = base_ssh_dir / ck
            if p.exists() and p not in candidate_keys:
                candidate_keys.append(p)

        if base_ssh_dir.exists():
            for p in sorted(base_ssh_dir.iterdir()):
                if (
                    p.is_file()
                    and not p.name.endswith(".pub")
                    and not p.name.endswith(".old")
                    and p.name not in ("config", "known_hosts", "known_hosts.old", "authorized_keys")
                ):
                    if p not in candidate_keys:
                        candidate_keys.append(p)

        connected = False
        last_err = ""
        probe_cmd = "echo 'SSH_OK' && ([ $(id -u) -eq 0 ] || sudo -n true 2>/dev/null && echo 'SUDO_NOPW' || echo 'SUDO_PW_REQUIRED')"

        alias_cmd = [
            "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
            "-o", "StrictHostKeyChecking=accept-new",
            "-p", str(port),
            str(name), probe_cmd,
        ]
        try:
            r = subprocess.run(alias_cmd, capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and "SSH_OK" in r.stdout:
                connected = True
                t["verified_ssh_target"] = f"-p {port} {name}" if port != 22 else name
                if "SUDO_PW_REQUIRED" in r.stdout and not t.get("initial_password"):
                    t["sudo_pw_required"] = True
        except Exception as e:
            last_err = str(e)

        if not connected:
            for kpath in candidate_keys:
                cmd = [
                    "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
                    "-o", "StrictHostKeyChecking=accept-new",
                    "-o", "IdentitiesOnly=yes",
                    "-p", str(port),
                    "-i", str(kpath),
                    f"{user}@{ip}", probe_cmd,
                ]
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                    if r.returncode == 0 and "SSH_OK" in r.stdout:
                        connected = True
                        port_opt = f"-p {port} " if port != 22 else ""
                        t["verified_ssh_target"] = f"{port_opt}-i {kpath} {user}@{ip}"
                        t["key_file"] = str(kpath)
                        if "SUDO_PW_REQUIRED" in r.stdout and not t.get("initial_password"):
                            t["sudo_pw_required"] = True
                        break
                    last_err = r.stderr.strip() or f"Exit {r.returncode}"
                except Exception as e:
                    last_err = str(e)

        if not connected:
            cmd = [
                "ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
                "-o", "StrictHostKeyChecking=accept-new",
                "-p", str(port),
                f"{user}@{ip}", probe_cmd,
            ]
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
                if r.returncode == 0 and "SSH_OK" in r.stdout:
                    connected = True
                    port_opt = f"-p {port} " if port != 22 else ""
                    t["verified_ssh_target"] = f"{port_opt}{user}@{ip}"
                    if "SUDO_PW_REQUIRED" in r.stdout and not t.get("initial_password"):
                        t["sudo_pw_required"] = True
                elif not last_err:
                    last_err = r.stderr.strip() or f"Exit {r.returncode}"
            except Exception as e:
                last_err = str(e)

        if connected:
            verified.append(t)
            if t.get("sudo_pw_required"):
                _log(f"    [!] {name:<12} ({ip:<15}) -> Reachable via SSH ({t.get('verified_ssh_target')}), but Sudo requires password!")
            else:
                _log(f"    [✓] {name:<12} ({ip:<15}) -> Reachable via existing SSH key ({t.get('verified_ssh_target')})")
        else:
            failed.append((t, last_err))
            _log(f"    [✗] {name:<12} ({ip:<15}) -> Connection Failed: {last_err or 'No response'}")

    return verified, failed
