# -*- coding: utf-8 -*-
"""
L1 原生 PTY/SSH 與 Day-0 清單解析模組 (engine/ops/ssh_pty.py)
從 engine/onboard.py 抽離，零外部相依 (100% Python 標準庫)。
"""

import logging
import fcntl
import getpass
import os
import select
import sys
import termios
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from engine.ops.base import (
    OPS_DIR,
    get_default_operator_user,
    get_default_target_user,
)


def execute_pty_ssh(
    host: str,
    user: Optional[str] = None,
    port: int = 22,
    password: Optional[str] = None,
    key_file: Optional[str] = None,
    command: Optional[str] = None,
    input_stream: Optional[str] = None,
    timeout: int = 30,
    prompt_callback: Optional[Callable[[str, bool], Optional[str]]] = None,
) -> Tuple[int, str]:
    """
    透過 Python 標準庫 pty 分配真實虛擬終端 (Controlling TTY)，
    原生模擬人類鍵盤輸入，處理 OpenSSH 的主機指紋確認、SSH 密碼與 sudo 提權密碼提示詞。
    100% Python 標準庫，零外部套件 (無 pexpect / paramiko / sshpass)。
    """
    import pty
    user = user or get_default_operator_user(OPS_DIR)

    master, slave = pty.openpty()
    try:
        attrs = termios.tcgetattr(slave)
        attrs[3] = attrs[3] & ~termios.ECHO
        termios.tcsetattr(slave, termios.TCSANOW, attrs)
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 48, _exc)

    pid = os.fork()

    if pid == 0:
        os.close(master)
        os.setsid()
        try:
            fcntl.ioctl(slave, termios.TIOCSCTTY, 0)
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 58, _exc)

        os.dup2(slave, 0)
        os.dup2(slave, 1)
        os.dup2(slave, 2)
        os.close(slave)

        ssh_cmd = [
            "ssh",
            "-tt",
            "-o", "StrictHostKeyChecking=accept-new",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", "ControlMaster=no",
            "-o", "ControlPath=none",
            "-o", "NumberOfPasswordPrompts=1",
            "-p", str(port),
        ]
        if key_file:
            ssh_cmd.extend(["-i", str(key_file), "-o", "IdentitiesOnly=yes"])

        ssh_cmd.append(f"{user}@{host}")
        if command:
            ssh_cmd.append(command)

        try:
            os.execvp("ssh", ssh_cmd)
        except Exception:
            os._exit(1)
        os._exit(1)

    os.close(slave)
    output_chunks: List[str] = []
    sent_ssh_password = False
    sent_sudo_password = False
    sent_passphrase = False
    sent_stream = False
    start_time = time.time()

    while time.time() - start_time < timeout:
        r, _, _ = select.select([master], [], [], 0.05)
        if master in r:
            try:
                data = os.read(master, 2048)
            except OSError:
                break
            if not data:
                break

            text = data.decode("utf-8", errors="replace")
            output_chunks.append(text)

            if "are you sure you want to continue connecting" in text.lower():
                time.sleep(0.05)
                os.write(master, b"yes\n")

            if "enter passphrase for key" in text.lower():
                if prompt_callback:
                    pw = prompt_callback(f"節點 [{host}] SSH 私鑰需要 Passphrase 解鎖:\n{text.strip()[:90]}", True)
                    if pw:
                        time.sleep(0.05)
                        os.write(master, pw.encode("utf-8") + b"\n")
                        sent_passphrase = True
                        continue
                elif not sent_passphrase and password:
                    time.sleep(0.05)
                    os.write(master, password.encode("utf-8") + b"\n")
                    sent_passphrase = True
                    continue
                elif sys.stdin.isatty():
                    try:
                        pw = getpass.getpass(f"\n節點 [{host}] SSH 私鑰需要 Passphrase 解鎖: ")
                        if pw:
                            time.sleep(0.05)
                            os.write(master, pw.encode("utf-8") + b"\n")
                            sent_passphrase = True
                            continue
                    except (KeyboardInterrupt, EOFError) as _exc:
                        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 135, _exc)
                output_chunks.append("\n[ERROR: KEY_PASSPHRASE_REQUIRED] SSH 私鑰設有 Passphrase 保護，請改用無密碼私鑰或先將金鑰載入 ssh-agent。\n")
                try:
                    os.write(master, b"\n")
                except Exception as _exc:
                    logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 140, _exc)
                break

            if any(p in text.lower() for p in ["'s password:", "password:"]) and "[sudo]" not in text.lower():
                if not sent_ssh_password and password:
                    time.sleep(0.05)
                    os.write(master, password.encode("utf-8") + b"\n")
                    sent_ssh_password = True
                elif not sent_ssh_password and prompt_callback:
                    pw = prompt_callback(f"請輸入節點 [{host}] 之 SSH 登入密碼 ({user}):", True)
                    if pw:
                        time.sleep(0.05)
                        os.write(master, pw.encode("utf-8") + b"\n")
                        sent_ssh_password = True
                    else:
                        output_chunks.append("\n[ERROR: SSH_PASSWORD_REQUIRED] SSH 登入需要密碼，維運者取消輸入。\n")
                        try:
                            os.write(master, b"\x03\n")
                        except Exception as _exc:
                            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 159, _exc)
                        break
                elif not password:
                    output_chunks.append("\n[ERROR: SSH_PASSWORD_REQUIRED] SSH 登入需要密碼，請提供密碼或指定已授權之 SSH 私鑰。\n")
                    try:
                        os.write(master, b"\x03\n")
                    except Exception as _exc:
                        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 166, _exc)
                    break

            if any(p in text.lower() for p in ["[sudo] password for", "password for "]):
                if not sent_sudo_password and password:
                    time.sleep(0.05)
                    os.write(master, password.encode("utf-8") + b"\n")
                    sent_sudo_password = True
                elif not sent_sudo_password and prompt_callback:
                    pw = prompt_callback(f"節點 [{host}] Sudo 提權需要密碼 ({user}):", True)
                    if pw:
                        time.sleep(0.05)
                        os.write(master, pw.encode("utf-8") + b"\n")
                        sent_sudo_password = True
                    else:
                        output_chunks.append("\n[ERROR: SUDO_PASSWORD_REQUIRED] Sudo 提權需要密碼，維運者取消輸入。\n")
                        try:
                            os.write(master, b"\x03\n")
                        except Exception as _exc:
                            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 185, _exc)
                        break
                elif not password:
                    output_chunks.append("\n[ERROR: SUDO_PASSWORD_REQUIRED] Sudo 提權需要密碼，請提供 Sudo 密碼或改用免密帳號 (如 lab / root)。\n")
                    try:
                        os.write(master, b"\x03\n")
                    except Exception as _exc:
                        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 192, _exc)
                    break
                elif sent_sudo_password:
                    if prompt_callback:
                        pw = prompt_callback(f"節點 [{host}] Sudo 密碼錯誤！請重新輸入 Sudo 密碼 ({user}):", True)
                        if pw:
                            time.sleep(0.05)
                            os.write(master, pw.encode("utf-8") + b"\n")
                            sent_sudo_password = True
                            continue
                    output_chunks.append("\n[ERROR: SUDO_PASSWORD_INCORRECT] Sudo 密碼錯誤，提權失敗。\n")
                    try:
                        os.write(master, b"\x03\n")
                    except Exception as _exc:
                        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 206, _exc)
                    break

            if any(p in text.lower() for p in ["permission denied", "authentication failed"]):
                if not password or sent_ssh_password:
                    output_chunks.append("\n[ERROR: SSH_PERMISSION_DENIED] SSH 認證被拒絕 (Permission denied)。\n")
                    try:
                        os.write(master, b"\x03\n")
                    except Exception as _exc:
                        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 215, _exc)
                    break

            if input_stream and not sent_stream and "===OPENLAB_PIPE_READY===" in text:
                time.sleep(0.1)
                payload = input_stream.encode("utf-8") + b"\n===OPENLAB_PROBE_EOF===\n"
                chunk_size = 512
                for offset in range(0, len(payload), chunk_size):
                    chunk = payload[offset:offset + chunk_size]
                    while chunk:
                        _, w_ready, _ = select.select([], [master], [], 2.0)
                        if not w_ready:
                            break
                        written = os.write(master, chunk)
                        chunk = chunk[written:]
                    time.sleep(0.005)
                sent_stream = True

            if sent_stream and "===OPENLAB_NODE_JSON_END===" in text and 'echo "===OPENLAB_NODE_JSON_END==="' not in text:
                try:
                    os.write(master, b"\nexit\n")
                except Exception as _exc:
                    logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 237, _exc)
                time.sleep(0.2)
                break

    try:
        os.close(master)
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 244, _exc)

    exit_status = 0
    try:
        for _ in range(20):
            wpid, status = os.waitpid(pid, os.WNOHANG)
            if wpid == pid:
                exit_status = status >> 8
                break
            time.sleep(0.05)
        else:
            try:
                os.kill(pid, 9)
                os.waitpid(pid, 0)
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 259, _exc)
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/ssh_pty.py", 261, _exc)

    return exit_status, "".join(output_chunks)


def parse_day0_manifest(
    manifest_path: Any,
    default_user: Optional[str] = None,
    target_user: Optional[str] = None,
    skip_appliances: bool = True,
    skip_endpoints: bool = True,
    skip_nodes: Optional[List[str]] = None,
    ops_dir: Optional[Path] = None,
) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
    """
    透過共用純標準庫 YAML 解析器 (core.yaml_parser) 解析 Day-0 節點納管宣告清單 [INV-01, INV-03]。
    """
    base = ops_dir or OPS_DIR
    default_user = default_user or get_default_operator_user(base)
    target_user = target_user or get_default_target_user(base)
    lib_dir = str(base / "tools" / "lib")
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    from core.yaml_parser import extract_manifest_hosts_metadata, parse_yaml_file

    data = parse_yaml_file(manifest_path)
    skip_set = set(skip_nodes or [])

    meta: Dict[str, Any] = {}
    for k, v in data.items():
        if k in ("inventory", "targets"):
            continue
        meta[k] = v
        if isinstance(v, dict):
            for sub_k, sub_v in v.items():
                if not isinstance(sub_v, (dict, list)):
                    meta[sub_k] = sub_v

    targets: List[Dict[str, Any]] = []
    if isinstance(data.get("targets"), list):
        for item in data["targets"]:
            if isinstance(item, dict) and (item.get("name") or item.get("ip")):
                h_name = str(item.get("name", item.get("ip", "")))
                if h_name not in skip_set:
                    targets.append({k: str(v) for k, v in item.items()})

    meta_map = extract_manifest_hosts_metadata(data)
    for hname, hmeta in meta_map.items():
        cat = hmeta.get("category", "server")
        is_app = (cat == "appliance")
        is_end = (cat == "desktop")
        is_dev = (cat == "dev")
        if (skip_appliances and is_app) or (skip_endpoints and is_end) or (hname in skip_set):
            continue
        u_val = hmeta.get("user") or default_user
        entry: Dict[str, Any] = {
            "name": hname,
            "ip": hmeta["ip"],
            "initial_user": u_val,
            "user": u_val,
            "target_user": target_user,
            "scenario": "existing_key",
            "inv_group": "appliances" if is_app else ("desktops" if is_end else ("dev" if is_dev else "servers")),
            "is_appliance": is_app,
            "is_endpoint": is_end,
            "is_dev": is_dev,
        }
        if hmeta.get("key_name"):
            entry["key_file"] = hmeta["key_name"]
        if hmeta.get("key_profile"):
            entry["key_profile"] = hmeta["key_profile"]
        targets.append(entry)

    return meta, targets
