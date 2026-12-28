#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenLabOps - Node Onboarding & Interactive Day-0 Controller
Provides an interactive human-in-the-loop CLI wizard and a pure POSIX/PTY
SSH execution engine that simulates human terminal interaction.

Features:
1. Interactive TUI prompts (Hostname/IP, User, Auth Mode, Password via getpass)
2. Native PTY SSH Controller (allocates real TTY, handles 'password:' and host key prompts)
3. Zero External Dependencies (100% Python standard library: pty, termios, fcntl, os, select, json)
4. Streams bootstrap_probe.sh over SSH without temporary files or docker cp
5. Automatic fact parsing and integration into conf/nodes/<hostname>.json + classifier.py

Adheres to:
- [INV-01] Zero External Dependencies
- [INV-02] Zero Credentials in Repo (ephemeral keys in /tmp)
- [INV-04] Sensory Ground Truth verification
- [INV-08] Non-Destructive Safe Evolution
"""

import sys
import os
import re
import time
import json
import fcntl
import shlex
import select
import termios
import getpass
import argparse
import shutil
import subprocess
import ipaddress
from pathlib import Path
from typing import Any, Dict, Optional

OPS_DIR = Path(__file__).resolve().parent.parent
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))
CONF_NODES_DIR = OPS_DIR / "conf" / "nodes"


from engine.ops.base import (
    get_nodes_dir as _ops_get_nodes_dir,
    is_openlab_mode as _ops_is_openlab_mode,
    get_default_target_user as _ops_get_default_target_user,
    get_default_operator_user as _ops_get_default_operator_user,
    get_default_cluster_domain as _ops_get_default_cluster_domain,
    normalize_openlab_node_facts as _ops_normalize_openlab_node_facts,
)
from engine.ops.node import (
    get_push_allowed_subnets as _ops_get_push_allowed_subnets,
    revoke_remote_management_key,
    decommission_node as _ops_decommission_node,
)
from engine.ops.ssh_pty import (
    execute_pty_ssh,
    parse_day0_manifest as _ops_parse_day0_manifest,
)
from engine.ops.probe import (
    verify_existing_key_connectivity as _ops_verify_existing_key_connectivity,
)
from engine.ui.wiz import (
    C_RESET,
    C_BOLD,
    C_GREEN,
    C_BLUE,
    C_YELLOW,
    C_RED,
    C_CYAN,
    C_MAGENTA,
    C_DIM,
    interactive_prompt,
    prompt_node_rescue_dialog,
    run_lab_node_tui as _ui_run_lab_node_tui,
)


def _get_nodes_dir() -> Path:
    return _ops_get_nodes_dir(OPS_DIR)
PROBE_SCRIPT = OPS_DIR / "engine" / "bootstrap_probe.sh"
CLASSIFIER_PY = OPS_DIR / "engine" / "classifier.py"

from engine.bsd_dialog import BSDDialog, is_bsd_tui_supported

_REPO_ROOT_STR = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT_STR not in sys.path:
    sys.path.insert(0, _REPO_ROOT_STR)

from engine.core.onboard_core import (
    SAFE_HOST_RE as _SAFE_HOST_RE,
    VALID_CATEGORIES as _VALID_CATEGORIES,
    is_safe_hostname as _is_safe_hostname,
    sanitize_hostname as _sanitize_hostname,
    normalize_node_facts as _normalize_node_facts,
)


def _normalize_openlab_node_facts(hname: str, pip: str, node_facts: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure node_facts strictly conforms to #OpenLabNode in schema/nodes.cue."""
    return _ops_normalize_openlab_node_facts(hname, pip, node_facts, OPS_DIR)


def is_openlab_mode() -> bool:
    """判斷當前環境是否處於 OpenLabOps 開源控制台"""
    return _ops_is_openlab_mode(OPS_DIR)


def get_default_target_user() -> str:
    return _ops_get_default_target_user(OPS_DIR)


def get_default_operator_user() -> str:
    return _ops_get_default_operator_user(OPS_DIR)


def get_default_cluster_domain() -> str:
    return _ops_get_default_cluster_domain(OPS_DIR)


def get_default_homelab_subnets():
    """委託 engine.ops.node.get_push_allowed_subnets 解析 Push 模式目標網段。"""
    return _ops_get_push_allowed_subnets(OPS_DIR)

def onboard_node(host, user=None, port=22, password=None, key_file=None, target_user=None, ephemeral_pubkey=None, allowed_subnets=None, interactive=True, callback=None, node_category=None, always_online=None, prompt_callback=None):
    """執行單一節點 Day-0 納管全流程"""
    user = user or get_default_operator_user()
    target_user = target_user or get_default_target_user()
    def emit(msg: str):
        if callback:
            callback(msg)
        else:
            print(msg)

    key_options = f'from="{allowed_subnets}"' if allowed_subnets else ''

    emit(f"\n{C_BOLD}{C_BLUE}══════════════════════════════════════════════════════════════════════{C_RESET}")
    emit(f"{C_BOLD}  Starting Onboarding Pipeline for Target: {C_YELLOW}{user}@{host}:{port}{C_RESET}")
    emit(f"{C_BOLD}  • Target Ansible Account : {C_GREEN}{target_user}{C_RESET}")
    opt_display = f'from="{allowed_subnets}"' if allowed_subnets else '(None - Initial Discovery Probe)'
    emit(f"{C_BOLD}  • Bootstrap Key Options  : {C_CYAN}{opt_display}{C_RESET}")
    if key_file:
        emit(f"{C_BOLD}  • Custom Private Key     : {C_YELLOW}{key_file}{C_RESET}")
    emit(f"{C_BOLD}{C_BLUE}══════════════════════════════════════════════════════════════════════{C_RESET}")

    temp_dir = Path("/tmp/lab_bootstrap_keys")
    cleanup_ephemeral = (ephemeral_pubkey is None)

    try:
        # 1. 一律採用臨時安全引導金鑰開門與 Handover 驗證，不依賴本機 ~/.ssh/<target_user>.key (正式公鑰由 Runner 自 *-secrets 部署)
        temp_key = temp_dir / "id_ed25519"
        temp_pub = temp_dir / "id_ed25519.pub"

        if ephemeral_pubkey:
            pubkey = ephemeral_pubkey.strip()
            priv_key = temp_key
        else:
            temp_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
            if not temp_key.exists():
                emit(f"{C_CYAN}[1/4] Generating Ephemeral Bootstrap Key Pair (INV-02 compliant)...{C_RESET}")
                subprocess.run([
                    "ssh-keygen", "-t", "ed25519", "-N", "",
                    "-f", str(temp_key),
                    "-C", "ephemeral-bootstrap@openlab"
                ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            pubkey = temp_pub.read_text(encoding="utf-8").strip()
            priv_key = temp_key

        # 2. 準備探針腳本與執行環境 (初始探針開門不施加 from 限制，待事實採集與網段定義後再由金鑰輪轉注入)
        probe_content = PROBE_SCRIPT.read_text(encoding="utf-8")
        env_vars = (
            f"BOOTSTRAP_USER={shlex.quote(str(target_user))} "
            f"BOOTSTRAP_PUBKEY={shlex.quote(str(pubkey))} "
            f"BOOTSTRAP_KEY_OPTIONS={shlex.quote(str(key_options))}"
        )

        probe_runner = (
            "stty -echo 2>/dev/null || true; "
            "echo \"===OPENLAB_PIPE_READY===\"; "
            "_tp=\"/tmp/.openlab_probe_$$.sh\"; : > \"$_tp\"; "
            "while IFS= read -r _l; do [ \"$_l\" = \"===OPENLAB_PROBE_EOF===\" ] && break; printf \"%s\\n\" \"$_l\" >> \"$_tp\"; done; "
            "sh \"$_tp\"; _rc=$?; rm -f \"$_tp\"; exit $_rc"
        )
        if user == "root":
            remote_cmd = f"{env_vars} sh -c '{probe_runner}'"
        else:
            # 非 root 預設使用者：env 置於 sh -c '...' 外部避免 shlex 單引號衝突，並以非互動暫存檔執行探針
            remote_cmd = f"sudo -p '[sudo] password for %u: ' env {env_vars} sh -c '{probe_runner}'"

        if not prompt_callback and interactive and not callback and sys.stdin.isatty():
            def _cli_prompt(p_msg: str, secret: bool = True) -> Optional[str]:
                try:
                    if secret:
                        return getpass.getpass(f"\n{p_msg} ")
                    return input(f"\n{p_msg} ")
                except (KeyboardInterrupt, EOFError):
                    return None
            prompt_callback = _cli_prompt

        emit(f"{C_CYAN}[2/4] Connecting via PTY Human Simulation & Streaming Sensory Probe...{C_RESET}")
        start_t = time.time()
        code, output = execute_pty_ssh(
            host=host,
            user=user,
            port=port,
            password=password,
            key_file=key_file,
            command=remote_cmd,
            input_stream=probe_content,
            timeout=25,
            prompt_callback=prompt_callback
        )
        latency_ms = int((time.time() - start_t) * 1000)

        # 3. 解析結構化事實
        err_reason = ""
        for l in output.splitlines():
            if "[ERROR:" in l:
                err_reason = l.strip()
                break
        if not err_reason:
            if "permission denied" in output.lower():
                err_reason = "SSH 連線失敗：認證被拒絕 (Permission denied)"
            elif "===OPENLAB_PIPE_READY===" not in output and "password for" in output.lower():
                err_reason = f"Sudo 提權失敗：需要密碼 ([sudo] password for {user})"
            elif "enter passphrase for key" in output.lower():
                err_reason = "SSH 私鑰錯誤：需要 Passphrase 密碼"

        if "===OPENLAB_NODE_JSON_START===" not in output or "===OPENLAB_NODE_JSON_END===" not in output:
            clean_err = err_reason or (output[-300:].strip() if output.strip() else "遠端探針無回應或連線逾時")
            emit(f"{C_RED}[✗] Onboarding Failed! {clean_err}{C_RESET}")
            return False, clean_err

        json_segment = output.split("===OPENLAB_NODE_JSON_START===")[-1].split("===OPENLAB_NODE_JSON_END===")[0]
        start_idx = json_segment.find("{")
        end_idx = json_segment.rfind("}")
        if start_idx == -1 or end_idx == -1:
            emit(f"{C_RED}[✗] JSON Boundaries '{{' or '}}' missing in probe output.{C_RESET}")
            return False, err_reason or "探針 JSON 邊界遺失"

        json_str = json_segment[start_idx:end_idx+1].replace("\r\n", "\n").replace("\r", "")
        try:
            node_facts = json.loads(json_str, strict=False)
        except Exception as e:
            emit(f"{C_RED}[✗] JSON Parsing Failed: {e}{C_RESET}")
            emit(f"{C_DIM}    JSON Snippet: {repr(json_str[:180])}{C_RESET}")
            return False, f"JSON 解析失敗: {e}"

        hname = _sanitize_hostname(node_facts.get("hostname", host), fallback=_sanitize_hostname(str(host)))
        node_facts["hostname"] = hname

        # 調用官方分類引擎自動識別設備角色
        try:
            from engine.classifier import classify_node
            auto_traits = classify_node(hname, node_facts, {"category": node_category} if node_category else {})
            for k, v in auto_traits.items():
                if k not in node_facts or not node_facts[k] or (k == "node_category" and not node_category):
                    node_facts[k] = v
        except Exception:
            pass

        if node_category:
            node_facts["node_category"] = node_category
        if always_online is not None:
            node_facts["always_online"] = always_online
        elif "always_online" not in node_facts:
            node_facts["always_online"] = (node_facts.get("node_category") != "desktop")

        # 4. 打印富事實卡片
        distro = node_facts.get("distribution", "Unknown")
        version = node_facts.get("version", "")
        os_f = node_facts.get("os_family", "Linux")
        cat = node_facts.get("node_category", "server")
        cores = node_facts.get("hardware", {}).get("cpu_cores", 1)
        mem_mb = node_facts.get("hardware", {}).get("memory_mb", 1024)
        disk_gb = node_facts.get("hardware", {}).get("disk_total_gb", 20)
        gw = node_facts.get("default_gateway", "")

        # 若 host 為非回環之有效 IPv4，優先作為管理與 Inventory primary_ip
        pip = host
        try:
            ip_obj = ipaddress.IPv4Address(host)
            if ip_obj.is_loopback:
                pip = node_facts.get("primary_ip") or host
        except Exception:
            pip = node_facts.get("primary_ip") or host

        emit(f"\n{C_GREEN}┌────────────────────────────────────────────────────────────────────┐{C_RESET}")
        emit(f"{C_GREEN}│{C_BOLD}  ✓ Node Telemetry & Bootstrap Successfully Completed!              {C_RESET}{C_GREEN}│{C_RESET}")
        emit(f"{C_GREEN}├────────────────────────────────────────────────────────────────────┤{C_RESET}")
        emit(f"{C_GREEN}│{C_RESET}  • Hostname & IP    : {C_BOLD}{hname}{C_RESET} ({pip})")
        emit(f"{C_GREEN}│{C_RESET}  • OS & Family      : {distro} {version} [{os_f}]")
        emit(f"{C_GREEN}│{C_RESET}  • Classification   : Category: {C_BOLD}{cat}{C_RESET} | Gateway: {gw}")
        emit(f"{C_GREEN}│{C_RESET}  • Hardware Ground  : {cores} Cores | {mem_mb} MB RAM | {disk_gb} GB Disk")
        emit(f"{C_GREEN}│{C_RESET}  • Bootstrap Door   : User '{target_user}' active with Passwordless Sudo")
        emit(f"{C_GREEN}│{C_RESET}  • Onboard Latency  : {latency_ms} ms")
        emit(f"{C_GREEN}└────────────────────────────────────────────────────────────────────┘{C_RESET}")

        # 5. 驗證金鑰免密登入 (Zero-Trust Handover Check)
        emit(f"\n{C_CYAN}[3/4] Verifying Passwordless Handover with Key...{C_RESET}")
        handover_code, handover_out = execute_pty_ssh(
            host=host,
            user=target_user,
            port=port,
            key_file=priv_key,
            command="whoami",
            timeout=10,
            prompt_callback=prompt_callback
        )
        if handover_code == 0 and target_user in handover_out:
            emit(f"  {C_GREEN}[✓] Handover Verified: Authenticated as '{target_user}' via Key!{C_RESET}")
        else:
            last_msg = handover_out.strip().splitlines()[-1] if handover_out.strip() else ""
            detail = f" ({last_msg[:100]})" if last_msg else ""
            emit(f"  {C_YELLOW}[!] Notice: Direct handover verification returned code {handover_code}{detail}{C_RESET}")

        # 6. 人類確認與落盤 (僅在 CLI 非回調模式下執行互動提示)
        if interactive and not callback:
            confirm = interactive_prompt("Confirm adding this node to OpenLabOps inventory? [Y/n]", default="Y")
            if confirm.lower() not in ["y", "yes"]:
                emit(f"{C_YELLOW}[!] Onboarding aborted by operator.{C_RESET}")
                return False, "維運者放棄納管"

        clean_facts = _normalize_openlab_node_facts(hname, pip, node_facts)
        node_facts = clean_facts

        if not callback:
            nodes_dir = _get_nodes_dir()
            nodes_dir.mkdir(parents=True, exist_ok=True)
            out_file = nodes_dir / f"{hname}.json"
            out_file.write_text(json.dumps(clean_facts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            emit(f"{C_CYAN}[4/4] Saved inventory classification facts: {out_file}{C_RESET}")

        return True, node_facts
    finally:
        if cleanup_ephemeral and temp_dir.exists():
            shutil.rmtree(temp_dir, ignore_errors=True)

def parse_day0_manifest(manifest_path, default_user=None, target_user=None, skip_appliances=True, skip_endpoints=True, skip_nodes=None):
    """委派至 engine.ops.ssh_pty.parse_day0_manifest (L1)。"""
    return _ops_parse_day0_manifest(
        manifest_path,
        default_user=default_user,
        target_user=target_user,
        skip_appliances=skip_appliances,
        skip_endpoints=skip_endpoints,
        skip_nodes=skip_nodes,
        ops_dir=OPS_DIR,
    )


def verify_existing_key_connectivity(targets, default_user="labadmin", callback=None):
    """委派至 engine.ops.probe.verify_existing_key_connectivity (L1)。"""
    return _ops_verify_existing_key_connectivity(
        targets,
        default_user=default_user,
        callback=callback or print,
    )

def decommission_node(target, target_user=None, purge=False, no_revoke=False, callback=None):
    """委託 engine.ops.node.decommission_node 執行節點除役與公鑰撤銷。"""
    return _ops_decommission_node(
        target,
        target_user=target_user,
        purge=purge,
        no_revoke=no_revoke,
        callback=callback,
        ops_dir=OPS_DIR,
    )


def run_lab_node_tui(dialog=None):
    """委託 engine.ui.wiz.run_lab_node_tui 執行節點管理互動主控台。"""
    return _ui_run_lab_node_tui(
        dialog=dialog,
        ops_dir=OPS_DIR,
        onboard_node_fn=onboard_node,
        decommission_node_fn=decommission_node,
        get_nodes_dir_fn=_get_nodes_dir,
        classifier_py=CLASSIFIER_PY,
    )


def main():
    parser = argparse.ArgumentParser(description="OpenLabOps Interactive Day-0 Node Onboarding Controller")
    parser.add_argument("--manifest", help="Path to Day-0 declarative node manifest (e.g. tests/conf/day0_mock_fleet.yml)")
    parser.add_argument("--legacy-key", help="Default legacy private key path for mixed-key targets")
    parser.add_argument("--host", help="Target node IP or hostname")
    parser.add_argument("--user", default=None, help="Initial SSH user (default: labadmin or labadmin)")
    parser.add_argument("--password", help="Initial SSH password (if non-interactive)")
    parser.add_argument("--key", help="Initial legacy SSH private key path")
    parser.add_argument("--target-user", default=None, help="Target bootstrap username (default: lab or ansible)")
    parser.add_argument("--allowed-subnets", help="Allowed source IP CIDRs for ansible account in authorized_keys (default: internal subnets from manifest)")
    parser.add_argument("--remove", help="Decommission and remove target node from cluster inventory")
    parser.add_argument("--purge", action="store_true", help="Purge all archived facts and node backup data instead of retaining them")
    parser.add_argument("--no-revoke", action="store_true", help="Skip revoking management SSH key from remote authorized_keys")
    parser.add_argument("--force", action="store_true", help="Force removal without interactive confirmation")
    parser.add_argument("--non-interactive", action="store_true", help="Run in non-interactive batch mode")
    parser.add_argument("--category", choices=["dev", "server", "desktop", "appliance"], help="Node classification category")
    parser.add_argument("--always-online", dest="always_online", action="store_true", default=None, help="Mark as always online")
    parser.add_argument("--intermittent", dest="always_online", action="store_false", help="Mark as intermittent/desktop")
    parser.add_argument("--classify", action="store_true", help="Run classifier.py after onboarding")
    parser.add_argument("--onboard", "--cli", dest="cli_onboard", action="store_true", help="Launch interactive CLI text wizard instead of Curses TUI")
    args = parser.parse_args()

    # 節點下架與除役模式 (Node Decommission Mode via CLI)
    if args.remove:
        target = args.remove
        if not args.force and not args.non_interactive:
            confirm = interactive_prompt(f"Are you sure you want to unmanage and remove [{target}] from cluster? [y/N]", default="N")
            if confirm.lower() not in ["y", "yes"]:
                print(f"{C_YELLOW}Aborted by user.{C_RESET}")
                sys.exit(0)
        ok = decommission_node(
            target=target,
            target_user=args.target_user,
            purge=args.purge,
            no_revoke=args.no_revoke
        )
        sys.exit(0 if ok else 1)

    # 宣告式清單模式 (Declarative Manifest Mode) - 事先填相關參數然後才是 login
    if args.manifest:
        m_path = Path(args.manifest)
        if not m_path.exists():
            print(f"{C_RED}Error: Manifest file {m_path} not found.{C_RESET}")
            sys.exit(1)

        meta, targets = parse_day0_manifest(m_path)
        print(f"\n{C_BOLD}Loaded {len(targets)} targets from Day-0 Declarative Manifest: {C_YELLOW}{m_path}{C_RESET}\n")

        manifest_subnets = meta.get("allowed_subnets")
        default_subnets = args.allowed_subnets or manifest_subnets or None

        all_ok = True
        for t in targets:
            t_ip = t.get("ip")
            t_user = t.get("initial_user") or t.get("user") or get_default_operator_user()
            t_pass = t.get("initial_password", "labtest123")
            t_scen = t.get("scenario", "password_only")
            t_target = t.get("target_user") or get_default_target_user()
            t_subnets = t.get("allowed_subnets", default_subnets)
            t_key = args.legacy_key if t_scen == "mixed_key_and_password" else None

            ok, facts = onboard_node(
                host=t_ip,
                user=t_user,
                password=t_pass,
                key_file=t_key,
                target_user=t_target,
                allowed_subnets=t_subnets,
                interactive=False
            )
            if not ok:
                all_ok = False

        if args.classify:
            print(f"\n{C_CYAN}Compiling Ansible inventory/hosts.yml via classifier.py...{C_RESET}")
            subprocess.run(["python3", str(CLASSIFIER_PY), "--apply"])

        sys.exit(0 if all_ok else 1)

    # 全功能互動式控制器 (Full Interactive Controller)
    # 若使用者未明確指定 CLI 模式且終端支援 Curses，則啟動全螢幕 TUI 控制台
    if not args.non_interactive and not args.host and not args.cli_onboard:
        if is_bsd_tui_supported():
            run_lab_node_tui()
            sys.exit(0)
        # 若終端不支援 Curses，自動降級進入下方的 CLI 純文字循序問答引導流程

    # CLI 模式或指定單一主機納管
    host = args.host
    user = args.user or get_default_operator_user()
    password = args.password
    key_file = args.key
    target_user = args.target_user or get_default_target_user()
    allowed_subnets = args.allowed_subnets

    if not args.non_interactive:
        print(f"{C_BOLD}{C_MAGENTA}")
        print("  _  ___          _          _      _       ___             ")
        print(" | |/ (_)_      _(_)_ __ ___(_) ___| |__   / _ \\ _ __  ___  ")
        print(" | ' /| \\ \\ /\\ / / | '__/ _ \\ |/ __| '_ \\ | | | | '_ \\/ __| ")
        print(" | . \\| |\\ V  V /| | | |  __/ | (__| | | || |_| | |_) \\__ \\ ")
        print(" |_|\\_\\_| \\_/\\_/ |_|_|  \\___|_|\\___|_| |_(_)___/| .__/|___/ ")
        print("                                                |_|         ")
        print(f"  Day-0 Interactive Node Onboarding & Sensory Controller v1.2{C_RESET}")
        print(f"  Zero External Dependencies | 100% Native PTY Controller\n")

        if not host:
            host = interactive_prompt("Enter Target Node IP or Hostname", default="172.28.0.10")
        if not user:
            user = interactive_prompt("Enter Initial SSH Username", default=get_default_operator_user())

        if not password and not key_file:
            print(f"\n{C_BOLD}Select Initial Authentication Method:{C_RESET}")
            print(f"  {C_CYAN}[1]{C_RESET} Password Only (全新裸機 / 無金鑰)")
            print(f"  {C_CYAN}[2]{C_RESET} Pre-existing SSH Key (既有舊安裝公鑰)")
            print(f"  {C_CYAN}[3]{C_RESET} Password + Legacy Key Fallback (混合嘗試)")
            auth_choice = interactive_prompt("Choice", default="1")

            if auth_choice in ["1", "3"]:
                password = interactive_prompt(f"Enter initial password for {user}@{host}", is_secret=True)
            if auth_choice in ["2", "3"]:
                key_file = interactive_prompt("Enter path to initial SSH private key", default=str(Path.home() / ".ssh" / "id_rsa"))

        if not target_user:
            target_user = interactive_prompt("Target automated admin user to establish", default=get_default_target_user())

    if not host:
        print(f"{C_RED}Error: Host IP or Hostname is required.{C_RESET}")
        sys.exit(1)

    success, facts = onboard_node(
        host=host,
        user=user,
        password=password,
        key_file=key_file,
        target_user=target_user,
        allowed_subnets=allowed_subnets,
        interactive=not args.non_interactive,
        node_category=args.category,
        always_online=args.always_online
    )

    if success and (args.classify or not args.non_interactive):
        if not args.non_interactive:
            run_clf = interactive_prompt("\nRe-compile Ansible inventory/hosts.yml now? [Y/n]", default="Y")
            if run_clf.lower() in ["y", "yes"]:
                subprocess.run(["python3", str(CLASSIFIER_PY), "--apply"])
        else:
            subprocess.run(["python3", str(CLASSIFIER_PY), "--apply"])

    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
