#!/usr/bin/env python3
"""
OpenLabOps Cluster SSH Key Management & Rotation Suite (lab-ssh)
負責統籌全網伺服器 SSH 金鑰輪換 (Lab, OpenLabOps/Virtualization, Git-OpenLabOps)、
端點金鑰生成 (WSL 自動辨識)、定點清除 (Revoke) 與客戶端金鑰同步。
"""

import os
import sys
import socket
import platform
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed

LIB_DIR = os.path.abspath(os.path.dirname(os.path.realpath(__file__)))
if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)

from core.ui_theme import ui_header, ui_kv, ui_divider, ui_info, ui_success, ui_warn, ui_error
from core.ui_menu import ui_select, ui_confirm
from core.config import get_cluster_prefix
from core.version import get_local_version
from core.gitea_api import gitea_dispatch
from sync_ssh_config import sync_ssh_config
from sync_ssh_keys import sync_ssh_keys
from revoke_host_ssh_key import revoke_endpoint_key, main as revoke_main
from generate_host_ssh_key import generate_host_ssh_key, sync_pub_to_secrets, apply_key_to_servers, get_default_endpoint_name, is_wsl


def rotate_ansible_keys(target_nodes: str = "dev") -> bool:
    target_desc = f" (同步私鑰至工作端點: {target_nodes})" if target_nodes else ""
    ui_info(f"正在向 Gitea Actions 派發 Ansible 自動化金鑰輪換工作流{target_desc}...")
    return gitea_dispatch("rotate-ansible-keys.yml", {
        "ref": "main",
        "inputs": {"target_nodes": target_nodes}
    })

# 向後相容別名
rotate_ansible_keys = rotate_ansible_keys


def rotate_storage_keys(target_nodes: str = "dev") -> bool:
    if get_cluster_prefix() == "openlab":
        ui_info("OpenLabOps 環境不支援專用儲存設備金鑰輪換（特化設備已排除）。")
        return True
    target_desc = f" (同步私鑰至工作端點: {target_nodes})" if target_nodes else ""
    ui_info(f"正在向 Gitea Actions 派發 儲存與設備 (Storage & Appliances) 金鑰輪換工作流{target_desc}...")
    return gitea_dispatch("rotate-storage-keys.yml", {
        "ref": "main",
        "inputs": {"target_nodes": target_nodes}
    })

# 向後相容別名
rotate_openlab_keys = rotate_storage_keys


def rotate_kvm_keys(target_nodes: str = "dev") -> bool:
    if get_cluster_prefix() == "openlab":
        ui_info("OpenLabOps 環境不支援 Virtualization 宿主機金鑰輪換。")
        return True
    target_desc = f" (同步私鑰至工作端點: {target_nodes})" if target_nodes else ""
    ui_info(f"正在向 Gitea Actions 派發 Virtualization 宿主機金鑰輪換工作流{target_desc}...")
    return gitea_dispatch("rotate-kvm-keys.yml", {
        "ref": "main",
        "inputs": {"target_nodes": target_nodes}
    })


def rotate_git_keys(target_nodes: str = "all:!appliances") -> bool:
    target_desc = f" (同步私鑰至工作端點: {target_nodes})" if target_nodes else ""
    ui_info(f"正在向 Gitea Actions 派發 Git 平台認證金鑰輪換工作流{target_desc}...")
    return gitea_dispatch("rotate-git-keys.yml", {
        "ref": "main",
        "inputs": {"target_nodes": target_nodes}
    })


def rotate_all_server_keys(target_nodes: str = "dev") -> bool:
    """一鍵平行輪換所有伺服器 SSH 金鑰（各自獨立、互不阻塞）"""
    is_openlab_env = get_cluster_prefix() == "openlab"
    flow_desc = "Ansible ∥ Git" if is_openlab_env else "Ansible ∥ Storage(OpenLabOps) ∥ Virtualization ∥ Git"
    ui_header(f"🚀 [一鍵平行] 同時輪換全網 SSH 金鑰 ({flow_desc})")
    ui_kv("受控伺服器範圍", "全網已納管伺服器 (All Managed Fleet Servers)")
    ui_kv("新私鑰發布端點", f"管理控制台與開發群組 ({target_nodes})")
    ui_divider()

    git_targets = "all:!appliances" if target_nodes == "dev" else target_nodes
    jobs = [
        ("Ansible (ansible.key)", lambda: rotate_ansible_keys(target_nodes)),
        ("Git (git.key)", lambda: rotate_git_keys(git_targets)),
    ]
    if not is_openlab_env:
        jobs.insert(1, ("Storage/Servers (id_user.key)", lambda: rotate_storage_keys(target_nodes)))
        jobs.insert(2, ("Virtualization Hypervisor (ansible.key)", lambda: rotate_kvm_keys(target_nodes)))

    results = {}
    with ThreadPoolExecutor(max_workers=len(jobs)) as executor:
        future_map = {executor.submit(fn): label for label, fn in jobs}
        for future in as_completed(future_map):
            label = future_map[future]
            try:
                results[label] = bool(future.result())
            except Exception as exc:
                ui_error(f"{label} 派發例外: {exc}")
                results[label] = False

    ui_divider()
    all_ok = True
    for label, _ in jobs:
        ok = results.get(label, False)
        if ok:
            ui_success(f"✅ {label}: 輪換成功")
        else:
            ui_warn(f"❌ {label}: 輪換失敗或中斷（不影響其他金鑰）")
            all_ok = False
    ui_divider()
    if all_ok:
        ui_success("🎉 全網所有伺服器與 Git 金鑰平行輪換全數完成！")
    else:
        ui_warn("⚠️ 部分金鑰輪換失敗，其餘獨立流水線已正常完成。")
    return all_ok


def interactive_menu():
    while True:
        local_ver = get_local_version()
        ui_header(f"OpenLabOps Cluster SSH Suite (lab-ssh v{local_ver})")
        ui_kv("控制端點", socket.gethostname() + (" [WSL 環境]" if is_wsl() else ""))
        ui_kv("工具版本", f"v{local_ver}")
        ui_divider()

        is_openlab = get_cluster_prefix() == "openlab"
        opt_all = "🚀 [一鍵平行] 同時輪換所有伺服器 SSH 金鑰 (Ansible ∥ Git)" if is_openlab else "🚀 [一鍵平行] 同時輪換所有伺服器 SSH 金鑰 (Ansible ∥ Storage ∥ Virtualization ∥ Git)"
        opt_ansible = "🔑 派發 Ansible SSH 自動化金鑰輪換 (rotate-ansible-keys.yml)"
        opt_storage = "🔑 派發 儲存與伺服器主金鑰輪換 (rotate-storage-keys.yml)"
        opt_kvm = "🔑 派發 Virtualization 宿主機專用金鑰輪換 (rotate-kvm-keys.yml)"
        opt_git = "🔑 派發 Git 平台認證金鑰輪換 (rotate-git-keys.yml)"
        opt_host = "💻 本地生成當前端點 SSH 金鑰對並部署至伺服器 (支援 WSL 自動辨識)"
        opt_revoke = "🚫 派發清除特定端點公鑰 (revoke-host-key.yml)"
        opt_clean_auth = "🧹 稽核與清理全網 authorized_keys 殘留公鑰 (clean-authorized-keys.yml)"
        opt_sync_keys = "🔄 同步本機受控 SSH 管理金鑰 (~/.ssh/*.key)"
        opt_sync_cfg = "🔄 同步本機標準 ~/.ssh/config 連線別名設定"
        opt_exit = "❌ 退出 SSH 控制台"

        options = [opt_all, opt_ansible]
        if not is_openlab:
            options.extend([opt_storage, opt_kvm])
        options.extend([opt_git, opt_host, opt_revoke, opt_clean_auth, opt_sync_keys, opt_sync_cfg, opt_exit])

        choice_idx, selected_val = ui_select("請選取 SSH 維運項目:", options)

        if selected_val == opt_all:
            confirm_msg = "確定要平行輪換全網 Ansible 與 Git 金鑰？ (私鑰將自動發布至 dev 群組)" if is_openlab else "確定要平行輪換全網 Ansible、Storage、Virtualization 與 Git 金鑰？ (私鑰將自動發布至 dev 群組)"
            if ui_confirm(confirm_msg, "y"):
                rotate_all_server_keys("dev")
        elif selected_val == opt_ansible:
            if ui_confirm("確定要輪換全網 Ansible 金鑰？ (私鑰將自動發布至 dev 群組)", "y"):
                rotate_ansible_keys("dev")
        elif selected_val == opt_storage:
            if ui_confirm("確定要輪換 儲存與伺服器 (id_user.key) 金鑰？ (私鑰將自動發布至 dev 群組)", "y"):
                rotate_storage_keys("dev")
        elif selected_val == opt_kvm:
            if ui_confirm("確定要輪換 Virtualization 宿主機 (ansible.key) 金鑰？ (私鑰將自動發布至 dev 群組)", "y"):
                rotate_kvm_keys("dev")
        elif selected_val == opt_git:
            if ui_confirm("確定要輪換 Git 認證金鑰？ (私鑰將自動發布至所有標準節點)", "y"):
                rotate_git_keys("all:!appliances")
        elif selected_val == opt_host:
            ep_name = get_default_endpoint_name()
            custom_name = input(f"請輸入端點名稱 (預設: {ep_name}): ").strip().lower() or ep_name
            k_path, p_path = generate_host_ssh_key(custom_name)
            if k_path and p_path:
                sync_p = sync_pub_to_secrets(custom_name, p_path)
                if ui_confirm(f"確定要將 [{custom_name}.pub] 套用至伺服器群 (servers) 的管理者帳號？", "y"):
                    apply_key_to_servers(custom_name, sync_p or p_path)
        elif selected_val == opt_revoke:
            from revoke_host_ssh_key import main as revoke_main
            revoke_main([])
        elif selected_val == opt_clean_auth:
            from clean_authorized_keys import dispatch_clean_authorized_keys
            if ui_confirm("確定要實際清理全網非白名單之 authorized_keys？（選 N 則僅執行 Dry-Run 稽核）", "n"):
                dispatch_clean_authorized_keys("all", dry_run=False)
            else:
                dispatch_clean_authorized_keys("all", dry_run=True)
        elif selected_val == opt_sync_keys:
            sync_ssh_keys()
        elif selected_val == opt_sync_cfg:
            sync_ssh_config()
        elif selected_val == opt_exit:
            ui_info("已退出 lab-ssh 控制台。")
            break


def main(args_list=None):
    from core.i18n import t
    parser = argparse.ArgumentParser(prog="lab-ssh", description=t("ssh.cli_desc", "OpenLabOps SSH Management & Rotation Suite (lab-ssh)"))
    parser.add_argument("-v", "--version", action="store_true", help=t("common.cli_version", "Show version information"))
    parser.add_argument("-a", "--rotate-all", action="store_true", help=t("ssh.cli_rotate_all", "Rotate all server SSH keys sequentially (Ansible, Storage, Git)"))
    parser.add_argument("--rotate-ansible", "--rotate-lab", action="store_true", help=t("ssh.cli_rotate_ansible", "Dispatch Ansible automation SSH key rotation"))
    parser.add_argument("--rotate-storage", "--rotate-openlab", action="store_true", help=t("ssh.cli_rotate_storage", "Dispatch Storage & Server master SSH key rotation"))
    parser.add_argument("--rotate-kvm", action="store_true", help=t("ssh.cli_rotate_kvm", "Dispatch Virtualization Hypervisor SSH key rotation"))
    parser.add_argument("--rotate-git", action="store_true", help=t("ssh.cli_rotate_git", "Dispatch Git platform SSH key rotation"))
    parser.add_argument("-t", "--target", type=str, default="control-node", help=t("ssh.cli_target", "Target endpoint for post-rotation key deployment (default: control-node)"))
    parser.add_argument("-g", "--gen-key", nargs="?", const="", help=t("ssh.cli_gen_key", "Generate local endpoint SSH key and deploy to servers (optional hostname)"))
    parser.add_argument("--sync-keys", action="store_true", help=t("ssh.cli_sync_keys", "Sync local managed SSH private and public keys"))
    parser.add_argument("--sync-config", action="store_true", help=t("ssh.cli_sync_config", "Sync standard ~/.ssh/config host aliases"))
    parser.add_argument("--revoke", type=str, help=t("ssh.cli_revoke", "Revoke SSH public key for the specified endpoint (e.g. --revoke laptop)"))
    parser.add_argument("--clean-auth-keys", action="store_true", help=t("ssh.cli_clean_auth", "Audit and clean stale/unauthorized keys from remote authorized_keys"))
    parser.add_argument("--apply", action="store_true", help=t("ssh.cli_apply", "Apply changes for --clean-auth-keys (default: dry-run)"))
    parser.add_argument("--dry-run", "--check", dest="dry_run", action="store_true", help="Preview action without dispatching remote workflows")
    parser.add_argument("--non-interactive", action="store_true", help="Fail instead of opening interactive menu when no action flag is provided")
    parser.add_argument("--json", dest="as_json", action="store_true", help="Output structured JSON result")

    args = parser.parse_args(args_list)

    if args.version:
        from core.version import print_version
        print_version("OpenLabOps SSH Suite (lab-ssh)")
        return

    action = (
        "rotate-all" if args.rotate_all
        else "rotate-ansible" if args.rotate_ansible
        else "rotate-storage" if args.rotate_storage
        else "rotate-kvm" if args.rotate_kvm
        else "rotate-git" if args.rotate_git
        else "gen-key" if args.gen_key is not None
        else "sync-keys" if args.sync_keys
        else "sync-config" if args.sync_config
        else "revoke" if args.revoke
        else "clean-auth-keys" if args.clean_auth_keys
        else ""
    )

    if args.dry_run and action:
        import json
        payload = {"tool": "lab-ssh", "action": action, "dry_run": True, "ok": True, "target": args.target, "message": f"Would run ssh action '{action}'"}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"[DRY-RUN] {payload['message']} (target={args.target})")
        return

    if not action and (args.non_interactive or args.as_json or args.dry_run):
        import json
        payload = {"tool": "lab-ssh", "action": "none", "dry_run": bool(args.dry_run), "ok": False, "target": args.target, "message": "No action flag specified"}
        print(json.dumps(payload, ensure_ascii=False, indent=2) if args.as_json else f"[ERROR] {payload['message']}")
        sys.exit(1)

    from core.lockout import enforce_lockout_guard
    enforce_lockout_guard(allow_readonly=False)

    if args.rotate_all:
        rotate_all_server_keys(args.target)
        return

    if args.rotate_ansible:
        rotate_ansible_keys(args.target)
        return

    if args.rotate_storage:
        rotate_storage_keys(args.target)
        return

    if args.rotate_kvm:
        rotate_kvm_keys(args.target)
        return

    if args.rotate_git:
        rotate_git_keys(args.target if args.target != "control-node" else "all:!appliances")
        return

    if args.gen_key is not None:
        ep = args.gen_key.strip().lower() or get_default_endpoint_name()
        ui_header(f"產生端點主機 [{ep}] SSH 金鑰對並部署")
        k_path, p_path = generate_host_ssh_key(ep)
        if k_path and p_path:
            sync_p = sync_pub_to_secrets(ep, p_path)
            if ui_confirm(f"確定要將 [{ep}.pub] 部署至伺服器群 labadmin 帳號？", "y"):
                apply_key_to_servers(ep, sync_p or p_path)
        return

    if args.sync_keys:
        sync_ssh_keys()
        return

    if args.sync_config:
        sync_ssh_config()
        return

    if args.revoke:
        revoke_endpoint_key(args.revoke.strip().lower(), purge_secrets=True)
        return

    if args.clean_auth_keys:
        from clean_authorized_keys import dispatch_clean_authorized_keys
        dispatch_clean_authorized_keys(target_hosts=args.target if args.target != "control-node" else "all", dry_run=not args.apply)
        return

    interactive_menu()


if __name__ == "__main__":
    main()
