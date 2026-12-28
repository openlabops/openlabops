# -*- coding: utf-8 -*-
"""
L3 引導與納管精靈互動層 (engine/ui/wiz.py)
統合 onboard.py 與 initialize.py 之終端 ANSI 樣式、Banner、步驟標題、互動輸入與節點救援對話框。
詳細說明見 docs/code/ui-wiz.md。
"""

import getpass
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from engine.bsd_dialog import BSDDialog, is_bsd_tui_supported

C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_DIM = "\033[2m"
C_RED = "\033[31m"
C_GREEN = "\033[32m"
C_YELLOW = "\033[33m"
C_BLUE = "\033[34m"
C_MAGENTA = "\033[35m"
C_CYAN = "\033[36m"


def ui_banner() -> None:
    """輸出 Day-0 引導精靈標題橫幅。"""
    print(f"\n{C_BOLD}{C_CYAN}╔══════════════════════════════════════════════════════════════════════╗")
    print("║        OpenLabOps Master Operations Engine: Day-0 Init Wizard         ║")
    print("║     Zero External Dependencies | 100% Native Production Suite        ║")
    print(f"╚══════════════════════════════════════════════════════════════════════╝{C_RESET}\n")


def step_header(step_num: int, total_steps: int, title: str) -> None:
    """輸出引導流程步驟標題。"""
    print(f"\n{C_BOLD}{C_BLUE}[Step {step_num}/{total_steps}] {title}{C_RESET}")
    print(f"{C_DIM}{'─' * 60}{C_RESET}")


def interactive_prompt(prompt_text: str, default: Optional[str] = None, is_secret: bool = False) -> Optional[str]:
    """統一終端互動輸入（支援密文與非 TTY 降級）。"""
    suffix = f" [{default}]" if default else ""
    full_prompt = f"{C_CYAN}{prompt_text}{suffix}: {C_RESET}"
    if is_secret:
        if sys.stdin.isatty():
            val = getpass.getpass(full_prompt)
        else:
            print(full_prompt, end="", flush=True)
            val = sys.stdin.readline().strip()
    else:
        val = input(full_prompt).strip()
    return val if val else default


def prompt_node_rescue_dialog(
    target: Dict[str, Any],
    error_reason: str,
    dialog: Any = None,
    non_interactive: bool = False,
) -> str:
    """
    統一節點連線救援與設定修改對話框 (Shared by lab-init and lab-node)。
    回傳 "retry" (已更新 target 字典) 或 "skip"。
    """
    if non_interactive:
        return "skip"

    hname = target.get("name", target.get("ip", "node"))
    ip = target.get("ip", hname)
    cur_user = target.get("initial_user") or target.get("user") or "labadmin"
    cur_key = target.get("key_file") or ""
    cur_pass = target.get("initial_password") or ""
    cur_port = str(target.get("ssh_port") or target.get("port") or 22)
    cur_role = target.get("node_category") or target.get("inv_group_role") or "server"

    prompt_msg = (
        f"節點 [{hname}] ({ip}) 連線或提權受阻！\n"
        f"原因: {error_reason}\n"
        f"請更新連線設定後按 <Retry Node>，或按 <Skip Node> 略過此節點。"
    )

    fields = [
        {"key": "role", "label": "節點分類角色 (Role):", "value": cur_role, "secret": False, "help": "server / dev / desktop / hypervisor / storage"},
        {"key": "user", "label": "SSH 登入帳號 (User):", "value": cur_user, "secret": False, "help": "目標主機 SSH 帳號 (如 labadmin, root, ubuntu, lab)"},
        {"key": "key_file", "label": "SSH 私鑰路徑 (Key):", "value": cur_key, "secret": False, "help": "私鑰絕對路徑或 ~/.ssh/ 檔名 (如 ~/.ssh/ansible.key)"},
        {"key": "password", "label": "SSH/Sudo 密碼 (Password):", "value": cur_pass, "secret": True, "help": "該帳號之 SSH 登入密碼或 Sudo 提權密碼"},
        {"key": "port", "label": "SSH 端口 (Port):", "value": cur_port, "secret": False, "help": "目標主機 SSH 連線埠號 (預設: 22)"},
    ]

    use_bsd = False
    if dialog is not None:
        use_bsd = True
    elif is_bsd_tui_supported():
        dialog = BSDDialog(title="OpenLabOps Node Rescue Console", subtitle="Connection & Credential Setup")
        use_bsd = True

    if use_bsd:
        r_vals, btn = dialog.form(
            title=f"Node Rescue: {hname}",
            prompt=prompt_msg,
            fields=fields,
            buttons=["Retry Node", "Skip Node"],
            width=76,
            height=22,
        )
        if btn == "Retry Node" and r_vals:
            target["initial_user"] = r_vals.get("user") or cur_user
            target["user"] = target["initial_user"]
            target["key_file"] = os.path.expanduser(r_vals["key_file"]) if r_vals.get("key_file") else None
            target["initial_password"] = r_vals.get("password") or None
            try:
                target["ssh_port"] = int(r_vals.get("port") or 22)
            except ValueError:
                target["ssh_port"] = 22
            target["port"] = target["ssh_port"]
            target["node_category"] = r_vals.get("role") or cur_role
            target["scenario"] = "key_auth" if target.get("key_file") else ("password_only" if target.get("initial_password") else "existing_key")
            return "retry"
        return "skip"

    print(f"\n{C_YELLOW}══════════════════════════════════════════════════════════════════════{C_RESET}")
    print(f"{C_BOLD}  ⚠️  節點 [{hname}] ({ip}) 連線或提權受阻！{C_RESET}")
    print(f"  原因: {C_RED}{error_reason}{C_RESET}")
    print(f"{C_YELLOW}══════════════════════════════════════════════════════════════════════{C_RESET}")
    choice = interactive_prompt("是否要修改設定重試此節點 (r=Retry, s=Skip)? [r/s]", default="r") or "r"
    if choice.lower().startswith("r"):
        target["node_category"] = interactive_prompt("  節點角色 (server/dev/desktop/hypervisor/storage)", default=cur_role)
        target["initial_user"] = interactive_prompt("  SSH 登入帳號", default=cur_user)
        target["user"] = target["initial_user"]
        r_key = interactive_prompt("  SSH 私鑰路徑 (留空使用密碼或 Agent)", default=cur_key)
        target["key_file"] = os.path.expanduser(r_key) if r_key else None
        r_pass = interactive_prompt("  SSH / Sudo 密碼 (留空則不更換)", default=cur_pass, is_secret=True)
        target["initial_password"] = r_pass or None
        r_port = interactive_prompt("  SSH 端口", default=cur_port) or "22"
        try:
            target["ssh_port"] = int(r_port)
        except ValueError:
            target["ssh_port"] = 22
        target["port"] = target["ssh_port"]
        target["scenario"] = "key_auth" if target.get("key_file") else ("password_only" if target.get("initial_password") else "existing_key")
        return "retry"
    return "skip"


def run_lab_node_tui(
    dialog: Any = None,
    *,
    ops_dir: Optional[Path] = None,
    onboard_node_fn: Any = None,
    decommission_node_fn: Any = None,
    get_nodes_dir_fn: Any = None,
    classifier_py: Optional[Path] = None,
) -> None:
    """
    OpenLabOps Unified Node Management TUI (BSDInstall-Style Curses Console)。
    所有業務操作（onboard / decommission / nodes_dir / classifier）皆以依賴注入傳入，
    保持 L3 層純粹負責互動與流程呈現。
    """
    import json
    import subprocess
    from pathlib import Path as _Path

    if not is_bsd_tui_supported():
        print("終端不支援 Curses TUI，請直接使用 CLI 子指令：lab-node add <IP> / lab-node list")
        return

    if dialog is None:
        dialog = BSDDialog(title="OpenLabOps Node Management Console", subtitle="Node Lifecycle & Inventory Controller")

    base_dir = ops_dir or _Path(__file__).resolve().parent.parent.parent
    clf_path = classifier_py or (base_dir / "engine" / "classifier.py")

    def _nodes_dir() -> _Path:
        return get_nodes_dir_fn() if get_nodes_dir_fn else (base_dir / "conf" / "nodes")

    while True:
        menu_items = [
            ("onboard", "納管全新或救援目標節點 (Onboard / Rescue Node)"),
            ("list", "檢視目前已納管節點清冊 (List Managed Nodes Ground Truth)"),
            ("remove", "除役並移除指定節點 (Decommission Node & Revoke Key)"),
            ("sync", "同步本機節點至遠端倉庫 (Sync Local Nodes to Repo)"),
            ("classify", "編譯主機清冊 (Re-compile Ansible Inventory)"),
            ("exit", "離開節點管理主控台 (Exit Controller)"),
        ]
        choice, btn = dialog.menu(
            "Node Operations Menu",
            "請選擇欲執行的節點維運作業:",
            menu_items,
            buttons=["Select", "Exit"],
            width=76,
            height=20,
        )
        if not choice or choice in ("exit", "Cancel") or btn.lower() in ("exit", "cancel"):
            break

        if choice == "onboard":
            node_fields = [
                {"key": "host", "label": "Target Host / IP:", "value": "", "help": "目標主機 IP 位址或 Hostname"},
                {"key": "user", "label": "Initial SSH User:", "value": "labadmin", "help": "初始 SSH 登入帳號 (預設 labadmin)"},
                {"key": "role", "label": "Node Category (Role):", "value": "server", "help": "server / dev / desktop / hypervisor / storage"},
                {"key": "password", "label": "Initial Password:", "value": "", "secret": True, "help": "SSH 密碼 (若使用既有金鑰可留空)"},
                {"key": "key_file", "label": "Private Key File:", "value": "", "help": "SSH 私鑰路徑 (留空則使用預設 ~/.ssh 金鑰)"},
                {"key": "target_user", "label": "Target Ops User:", "value": "lab", "help": "受控維運帳號 (預設 lab)"},
                {"key": "allowed_subnets", "label": "Allowed Subnets:", "value": "", "help": "允許來源網段 (留空則自動探測)"},
            ]
            vals, f_btn = dialog.form(
                "Node Ingestion Parameters",
                "請輸入待納管主機之連線與安全授權資訊:",
                node_fields,
                buttons=["Onboard", "Cancel"],
                width=76,
                height=22,
            )
            if not vals or not vals.get("host") or f_btn in ("Cancel", "Exit"):
                continue

            target_node = {
                "ip": vals["host"].strip(),
                "name": vals["host"].strip(),
                "initial_user": vals.get("user") or "labadmin",
                "user": vals.get("user") or "labadmin",
                "node_category": vals.get("role") or "server",
                "key_file": os.path.expanduser(vals["key_file"]) if vals.get("key_file") else None,
                "initial_password": vals.get("password") or None,
                "ssh_port": 22,
                "target_user": vals.get("target_user") or "lab",
                "allowed_subnets": vals.get("allowed_subnets") or None,
            }

            def _tui_prompt(msg: str, secret: bool = True) -> Optional[str]:
                return dialog.password_dialog("In-Flight Authentication", msg)

            while True:
                onboard_res = [False, None]

                def _do_onboard(log_fn):
                    ok, facts_or_err = onboard_node_fn(
                        host=target_node["ip"],
                        user=target_node["user"],
                        port=target_node["ssh_port"],
                        password=target_node.get("initial_password"),
                        key_file=target_node.get("key_file"),
                        target_user=target_node.get("target_user", "lab"),
                        allowed_subnets=target_node.get("allowed_subnets"),
                        interactive=False,
                        callback=log_fn,
                        node_category=target_node.get("node_category", "server"),
                        prompt_callback=_tui_prompt,
                    )
                    onboard_res[0] = ok
                    onboard_res[1] = facts_or_err
                    return ok

                dialog.progress_box(
                    "Node Onboarding Pipeline",
                    f"Connecting to {target_node['user']}@{target_node['ip']}...",
                    _do_onboard,
                    width=76,
                    height=22,
                )

                if onboard_res[0] and isinstance(onboard_res[1], dict):
                    facts = onboard_res[1]
                    hname = facts.get("hostname", target_node["ip"])
                    pip = facts.get("primary_ip", target_node["ip"])
                    distro = facts.get("distribution", "Unknown")
                    cat = facts.get("node_category", "server")

                    if (base_dir / ".git").exists():
                        try:
                            nd = _nodes_dir()
                            nd.mkdir(parents=True, exist_ok=True)
                            (nd / f"{hname}.json").write_text(json.dumps(facts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
                        except OSError:
                            pass

                    def _do_reg(log_fn):
                        log_fn(f"Node: {hname} ({pip}) | {cat} | {distro}")
                        log_fn(f"Dispatching register-node-fact.yml for {hname}...")
                        try:
                            from tools.lib.core.gitea_api import gitea_dispatch, register_node_fact_via_runner
                            ok_reg = register_node_fact_via_runner(hname, facts, action="upsert", wait=True)
                            log_fn("Remote federation updated." if ok_reg else "Remote registration returned warning.")
                            log_fn(f"Dispatching deploy-ssh-keys.yml for {hname}...")
                            gitea_dispatch(
                                "deploy-ssh-keys.yml",
                                payload={
                                    "ref": "main",
                                    "inputs": {
                                        "target_hosts": hname,
                                        "target_user": target_node.get("target_user", "lab"),
                                        "deploy_authorized_keys": "true",
                                        "deploy_client_keys": "false",
                                    },
                                },
                                wait=False,
                            )
                            return ok_reg
                        except Exception as e:
                            log_fn(f"Error: {e}")
                            return False

                    dialog.progress_box("Registering Node to Federation", hname, _do_reg, width=76, height=20)
                    dialog.msgbox("Onboarding Complete", f"節點 [{hname}] ({pip}) 已成功納管並自動同步至遠端集群事實庫！")
                    break

                fail_err = str(onboard_res[1] or "連線或提權逾時失敗")
                rescue_choice = prompt_node_rescue_dialog(target_node, fail_err, dialog=dialog)
                if rescue_choice != "retry":
                    dialog.msgbox("Onboarding Notice", f"維運者已放棄節點 [{target_node['ip']}] 之納管。")
                    break

        elif choice == "remove":
            existing_nodes = []
            for p in sorted(_nodes_dir().glob("*.json")):
                if p.name == "current.json":
                    continue
                try:
                    data = json.loads(p.read_text(encoding="utf-8"))
                    hname = data.get("hostname", p.stem)
                    pip = data.get("primary_ip", "Unknown IP")
                    cat = data.get("node_category", "server")
                    existing_nodes.append((hname, f"{pip:<16} [{cat}]"))
                except (OSError, json.JSONDecodeError) as e:
                    sys.stderr.write(f"Warning: Failed to parse node file {p}: {e}\n")
                    continue

            if not existing_nodes:
                dialog.msgbox("No Managed Nodes", "目前無任何已納管的節點事實記錄。")
                continue

            rem_target, rem_btn = dialog.menu(
                "Select Node to Decommission",
                "請選擇欲從集群中除役下架的節點:",
                existing_nodes,
                buttons=["Decommission", "Cancel"],
                width=76,
                height=20,
            )
            if not rem_target or rem_btn in ("Cancel", "Exit"):
                continue

            confirm_msg = (
                f"警告：確定要除役並移除節點 [{rem_target}] 嗎？\n\n"
                f"此操作將會：\n"
                f"  1. 嘗試連線該主機並自 authorized_keys 收回管理公鑰\n"
                f"  2. 將節點事實封存至 conf/nodes/archive/\n"
                f"  3. 自 CMDB 與 inventory 移除該主機記錄"
            )
            if dialog.yesno("Confirm Node Decommission", confirm_msg, width=74, height=16, default=False):
                rem_res = [False]

                def _do_remove(log_fn):
                    ok = decommission_node_fn(rem_target, callback=log_fn)
                    rem_res[0] = ok
                    return ok

                dialog.progress_box("Decommissioning Node", f"Removing {rem_target}...", _do_remove, width=76, height=20)
                if rem_res[0]:
                    dialog.msgbox("Decommission Complete", f"節點 [{rem_target}] 已成功自集群除役下架！")
                else:
                    dialog.msgbox("Decommission Notice", f"節點 [{rem_target}] 已除役（遠端金鑰可能未成功收回）。")

        elif choice == "list":
            from engine.bsd_dialog import pad_to_width
            col_w = (22, 17, 12, 22)

            def _fmt_row(c1: str, c2: str, c3: str, c4: str) -> str:
                return f"{pad_to_width(c1, col_w[0])} {pad_to_width(c2, col_w[1])} {pad_to_width(c3, col_w[2])} {pad_to_width(c4, col_w[3])}"

            lines = [_fmt_row("主機名稱", "主要 IP", "分類角色", "系統發行版"), "-" * (sum(col_w) + 3)]
            nodes_map = {}
            source_label = ""
            is_online = False
            try:
                from tools.lib.core.gitea_api import fetch_remote_node_facts
                remote_nodes, source_label, is_online = fetch_remote_node_facts()
                for d in remote_nodes:
                    h = d.get("hostname", "")
                    if h:
                        nodes_map[h] = d
            except Exception:
                is_online = False

            if not is_online:
                lines.append("  (離線狀態：無法連線至 Gitea 聯邦倉庫取得節點事實)")
            elif not nodes_map:
                lines.append("  (目前尚未有任何節點事實紀錄)")
            else:
                for h in sorted(nodes_map.keys()):
                    d = nodes_map[h]
                    lines.append(_fmt_row(h, d.get("primary_ip", ""), d.get("node_category", "server"), str(d.get("distribution", d.get("os_family", "")))))
                src_info = f" | 來源: {source_label}" if source_label else ""
                lines.insert(0, f"全網已納管節點: {len(nodes_map)} 台{src_info}\n")
            dialog.msgbox("Managed Nodes Ground Truth", "\n".join(lines), width=84, height=22)

        elif choice == "sync":
            sync_err = [""]

            def _do_sync(log_fn):
                try:
                    from tools.lib.lab_node import sync_nodes_to_federation
                    ok = sync_nodes_to_federation(dry_run=False, emit=log_fn)
                    if not ok:
                        sync_err[0] = "部分或全部節點同步失敗，請檢查上方日誌與 Gitea/Runner 連線狀態。"
                    return ok
                except Exception as e:
                    sync_err[0] = str(e)
                    log_fn(f"[✗] 同步異常: {e}")
                    return False

            ok_sync = dialog.progress_box("Syncing Nodes to Federation Repo", "lab-node sync", _do_sync, width=78, height=20)
            if ok_sync:
                dialog.msgbox("Sync Complete", "本機與遠端聯邦倉庫節點清冊已完成同步！")
            else:
                dialog.msgbox("Sync Notice", f"節點同步未完全成功：\n\n{sync_err[0]}")

        elif choice == "classify":
            clf_err = [""]

            def _do_clf(log_fn):
                if not clf_path.exists():
                    msg = f"[✗] 缺乏本地編譯引擎：{clf_path} 不存在"
                    clf_err[0] = msg
                    log_fn(msg)
                    return False
                local_nodes = [p for p in _nodes_dir().glob("*.json") if p.name != "current.json"]
                if not local_nodes:
                    log_fn("[!] 缺乏本機節點資料 (conf/nodes/ 目前無節點 JSON)")
                log_fn("Executing classifier.py --apply...")
                try:
                    r = subprocess.run([sys.executable, str(clf_path), "--apply"], capture_output=True, text=True)
                except Exception as e:
                    clf_err[0] = str(e)
                    log_fn(f"[✗] 執行失敗: {e}")
                    return False
                for line in r.stdout.splitlines():
                    if line.strip():
                        log_fn(line.strip())
                for line in r.stderr.splitlines():
                    if line.strip():
                        log_fn(f"[ERR] {line.strip()}")
                if r.returncode != 0:
                    clf_err[0] = r.stderr.strip() or f"Exit code {r.returncode}"
                    return False
                if not local_nodes:
                    clf_err[0] = "缺乏本機節點資料 (conf/nodes/ 無節點 JSON)，僅產出空白基準。"
                    return False
                return True

            ok_clf = dialog.progress_box("Compiling Inventory", "classifier.py", _do_clf, width=76, height=20)
            if ok_clf:
                dialog.msgbox("Inventory Compiled", "Ansible inventory/hosts.yml 與 current.json 已成功編譯完成！")
            else:
                dialog.msgbox("Inventory Compile Notice", f"編譯未完成或缺乏本機資料：\n\n{clf_err[0]}")
