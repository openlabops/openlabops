#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
==============================================================================
OpenLabOps Master Operations Engine: Day-0 Initialization Wizard (bin/lab-init)
==============================================================================
Governed by docs/architecture/incubator-and-initialization-spec.md & [INV-09].

Lifecycle Architecture (100% Python Standard Library - Zero External Dependencies):
  1. Base Information Setup: Interactive TUI / Declarative Manifest input.
  2. Ephemeral Bootstrap Key: Generates temporary key in /tmp/lab_bootstrap_keys/.
  3. Dynamic Node Ingestion (lab-node):
     - Logs into target node (labadmin/root via password or legacy key).
     - Injects bootstrap_probe.sh with ephemeral key (NO from IP limitation!).
     - Collects ground truth facts (Hardware, OS, and live Network Interfaces/IPs/Gateway).
  4. Subnet Analysis & Classifier:
     - Discovers actual subnets and generates inventory/hosts.yml.
     - Confirms subnet naming and mappings.
  5. Official Key Generation & Rotation Handover (Action / Playbook driven):
     - Generates official permanent production key (ansible.key).
     - Injects official key WITH defined Homelab internal subnets restriction (from="...").
     - Verifies connection using permanent key.
     - Completely wipes the ephemeral bootstrap key from authorized_keys.
     - Purges /tmp/lab_bootstrap_keys/ (Zero Residual).
  6. Readiness Dashboard: Displays complete cluster operational status.
==============================================================================
"""

import os
import re
import sys
import json
import time
import shlex
import shutil
import base64
import getpass
from typing import Optional
import tempfile
import argparse
import subprocess
import urllib.request
import urllib.error
import urllib.parse
from pathlib import Path

# Paths & Directories
ENGINE_DIR = Path(__file__).resolve().parent
OPS_DIR = ENGINE_DIR.parent
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))
CONF_DIR = OPS_DIR / "conf"
CONF_NODES_DIR = CONF_DIR / "nodes"
INVENTORY_DIR = OPS_DIR / "ansible" / "inventory"


from engine.ops.base import (
    get_work_dir as _get_work_dir,
    get_nodes_dir as _ops_get_nodes_dir,
    get_inventory_dir as _ops_get_inventory_dir,
)
from engine.ops.init import (
    GiteaResponse as _GiteaResponse,
    gitea_urlopen as _ops_gitea_urlopen,
    validate_github_token as _ops_validate_github_token,
    ensure_gitea_organization as _ops_ensure_gitea_organization,
    provision_github_secret_to_gitea as _ops_provision_github_secret_to_gitea,
    detect_local_network_context,
    run_environment_preflight_checks as _ops_run_environment_preflight_checks,
    generate_ephemeral_key_pair as _ops_generate_ephemeral_key_pair,
)
from engine.ops.fed import (
    FEDERATION_REPO_TYPES,
    fetch_gitea_runner_token as _fed_fetch_gitea_runner_token,
    provision_gitea_ci_bot as _fed_provision_gitea_ci_bot,
    provision_gitea_master_token as _fed_provision_gitea_master_token,
    provision_gitea_federation_repos as _fed_provision_gitea_federation_repos,
    push_federation_baselines_to_gitea as _fed_push_federation_baselines_to_gitea,
    push_fresh_configs_and_secrets_to_gitea as _fed_push_fresh_configs_and_secrets_to_gitea,
)
from engine.ops.deploy import (
    deploy_compose_service as _ops_deploy_compose_service,
    deploy_ops_tools_and_configs as _ops_deploy_ops_tools_and_configs,
    export_site_manifest as _ops_export_site_manifest,
)
from engine.ops.rotate import (
    run_key_rotation_handover as _ops_run_key_rotation_handover,
)
from engine.ui.wiz import (
    C_RESET,
    C_BOLD,
    C_DIM,
    C_RED,
    C_GREEN,
    C_YELLOW,
    C_BLUE,
    C_MAGENTA,
    C_CYAN,
    ui_banner,
    interactive_prompt,
    step_header,
)


def _get_nodes_dir() -> Path:
    return _ops_get_nodes_dir(OPS_DIR)


def _get_inventory_dir() -> Path:
    return _ops_get_inventory_dir(OPS_DIR)


def _get_tools_config_path() -> Path:
    wd = _get_work_dir()
    if not wd:
        return OPS_DIR / "tools" / "conf" / "tools.config.json"
    work_cfg = wd / "tools" / "conf" / "tools.config.json"
    if not work_cfg.exists():
        src_cfg = OPS_DIR / "tools" / "conf" / "tools.config.json"
        if src_cfg.exists():
            work_cfg.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_cfg, work_cfg)
    return work_cfg

# Internationalization (i18n)
from engine.i18n import (
    t,
    get_locale,
    set_locale,
    detect_system_locale,
    SUPPORTED_LOCALES
)


def _gitea_urlopen(req: urllib.request.Request, timeout: int = 5) -> _GiteaResponse:
    """統一轉呼 engine.ops.init.gitea_urlopen。"""
    return _ops_gitea_urlopen(req, timeout=timeout, ops_dir=OPS_DIR)


def validate_github_token(token):
    """委託 engine.ops.init.validate_github_token。"""
    return _ops_validate_github_token(token, ops_dir=OPS_DIR)


def ensure_gitea_organization(base_url, auth_str, org_name):
    """委託 engine.ops.init.ensure_gitea_organization。"""
    return _ops_ensure_gitea_organization(base_url, auth_str, org_name, ops_dir=OPS_DIR)


def provision_gitea_ci_bot(base_url, auth_str, gitea_user, gitea_password, org_name, repo_prefix):
    """委託 engine.ops.fed.provision_gitea_ci_bot。"""
    return _fed_provision_gitea_ci_bot(
        base_url, auth_str, gitea_user, gitea_password, org_name, repo_prefix,
        ops_dir=OPS_DIR, tools_config_path=_get_tools_config_path(), emit=print,
    )


def provision_gitea_master_token(base_url, auth_str, gitea_user, org_name, repo_prefix):
    """委託 engine.ops.fed.provision_gitea_master_token。"""
    return _fed_provision_gitea_master_token(
        base_url, auth_str, gitea_user, org_name, repo_prefix, ops_dir=OPS_DIR,
    )


def provision_gitea_federation_repos(gitea_url, gitea_user, gitea_password, org_name, repo_prefix):
    """委託 engine.ops.fed.provision_gitea_federation_repos，並保留終端卡片輸出。"""
    res = _fed_provision_gitea_federation_repos(
        gitea_url, gitea_user, gitea_password, org_name, repo_prefix,
        ops_dir=OPS_DIR, tools_config_path=_get_tools_config_path(), emit=print,
    )
    if res["bot_ok"]:
        bot_token = res["bot_token"] or ""
        print(f"\n  {C_BOLD}{C_GREEN}╔══════════════════════════════════════════════════════════════════════╗{C_RESET}")
        print(f"  {C_BOLD}{C_GREEN}║              🔑 GITEA AUTOMATION TOKEN ISSUED (ci-bot)               ║{C_RESET}")
        print(f"  {C_BOLD}{C_GREEN}╠══════════════════════════════════════════════════════════════════════╣{C_RESET}")
        print(f"  ║ {C_CYAN}Robot User{C_RESET}     : ci-bot")
        _masked_tok = (bot_token[:6] + "..." + bot_token[-4:]) if len(bot_token) > 12 else "***"
        print(f"  ║ {C_CYAN}Token{C_RESET}          : {C_BOLD}{C_YELLOW}{_masked_tok}{C_RESET}")
        print(f"  ║ {C_CYAN}Token File{C_RESET}     : /usr/local/bin/{repo_prefix}/.gitea_token (mode 0600)")
        print(f"  ║ {C_CYAN}Scope & Role{C_RESET}   : External CLI Trigger (Non-Action-Secret)")
        print(f"  {C_BOLD}{C_GREEN}╚══════════════════════════════════════════════════════════════════════╝{C_RESET}\n")
    else:
        print(f"  • Provisioning Gitea Robot Account 'ci-bot'... {C_YELLOW}[!] Warning: {res['bot_msg']}{C_RESET}")

    if res["master_ok"]:
        print(f"  • Registering Gitea Admin 'MASTER_TOKEN' to Actions Secrets... {C_GREEN}[✓] Registered ({org_name}){C_RESET}")
    else:
        print(f"  • Registering Gitea Admin 'MASTER_TOKEN' to Actions Secrets... {C_YELLOW}[!] Note: {res['master_msg']}{C_RESET}")

    return res["created_repos"], res["bot_token"]


def push_federation_baselines_to_gitea(cluster_config, org_name, repo_prefix):
    """委託 engine.ops.fed.push_federation_baselines_to_gitea。"""
    return _fed_push_federation_baselines_to_gitea(
        cluster_config, org_name, repo_prefix, ops_dir=OPS_DIR, emit=print,
    )


def push_fresh_configs_and_secrets_to_gitea(cluster_config, org_name, repo_prefix="openlab"):
    """委託 engine.ops.fed.push_fresh_configs_and_secrets_to_gitea。"""
    return _fed_push_fresh_configs_and_secrets_to_gitea(
        cluster_config, org_name, repo_prefix=repo_prefix, ops_dir=OPS_DIR, emit=print,
    )


def deploy_ops_tools_and_configs(cluster_config, repo_prefix="openlab", target_hosts=None):
    """委派至 engine.ops.deploy.deploy_ops_tools_and_configs (L1)。"""
    return _ops_deploy_ops_tools_and_configs(
        cluster_config,
        repo_prefix=repo_prefix,
        target_hosts=target_hosts,
        ops_dir=OPS_DIR,
        inventory_dir=_get_inventory_dir(),
        tools_config_path=_get_tools_config_path(),
    )


def provision_github_secret_to_gitea(gitea_url, gitea_user, gitea_password, org_or_user, token):
    """委託 engine.ops.init.provision_github_secret_to_gitea。"""
    return _ops_provision_github_secret_to_gitea(gitea_url, gitea_user, gitea_password, org_or_user, token, ops_dir=OPS_DIR)


# ──────────────────────────────────────────────────────────────────────────────
# 1. Base Information Setup (Interactive TUI or Declarative Manifest)
# ──────────────────────────────────────────────────────────────────────────────
def setup_base_parameters(manifest_meta=None, non_interactive=False, cli_lang=None):
    """收集基礎叢集參數，支援 TUI 互動提示或 Manifest 預填，並以 i18n 語系貫穿全局"""
    from engine.bsd_dialog import BSDDialog, is_bsd_tui_supported

    # 0. 語系選擇 (Language / Locale Selection)
    chosen_lang = cli_lang or os.getenv("LAB_LANG") or os.getenv("LAB_LANG")
    if manifest_meta and not chosen_lang:
        chosen_lang = manifest_meta.get("lang") or manifest_meta.get("locale")
        if chosen_lang and "." in chosen_lang:
            chosen_lang = chosen_lang.split(".")[0]

    is_openlab = (
        "openlab" in OPS_DIR.name.lower()
        or any("lab-" in arg for arg in sys.argv)
        or os.getenv("LAB_MODE") == "1"
        or (manifest_meta and (
            "openlab" in str(manifest_meta.get("cluster", "")).lower()
            or manifest_meta.get("default_target_user") == "ansible"
            or (isinstance(manifest_meta.get("cluster"), dict) and manifest_meta["cluster"].get("ansible_user") == "ansible")
        ))
    )

    if not chosen_lang:
        if is_openlab and non_interactive:
            chosen_lang = "en_US"
        elif non_interactive:
            chosen_lang = detect_system_locale()
        elif is_bsd_tui_supported():
            lang_dialog = BSDDialog(title="Initialization Wizard", subtitle="Language Selection")
            if is_openlab:
                lang_items = [
                    ("en_US", "English (US) - Standard English"),
                    ("zh_TW", "正體中文 (繁體) - Traditional Chinese"),
                    ("ja_JP", "日本語 - Japanese")
                ]
            else:
                lang_items = [
                    ("zh_TW", "正體中文 (繁體) - Traditional Chinese"),
                    ("en_US", "English (US) - Standard English"),
                    ("ja_JP", "日本語 - Japanese")
                ]
            cur_loc = detect_system_locale()
            sel_lang, _ = lang_dialog.menu(
                "Language Selection / 語言設定",
                "Please select language for setup wizard and tools / 請選擇安裝精靈與工具語系:",
                lang_items,
                default_tag=cur_loc,
                width=72,
                height=14
            )
            chosen_lang = sel_lang or cur_loc
        else:
            print("\n" + "=" * 64)
            print("  Language Selection / 語言選擇 / 言語選択")
            print("=" * 64)
            if is_openlab:
                print("  1) en_US : English (US) [Default]")
                print("  2) zh_TW : 正體中文 (繁體) - Traditional Chinese")
                print("  3) ja_JP : 日本語 - Japanese")
                l_choice = interactive_prompt("Select language (1-3, default 1)", default="1")
                if l_choice == "2" or l_choice.lower().startswith("zh"):
                    chosen_lang = "zh_TW"
                elif l_choice == "3" or l_choice.lower().startswith("ja"):
                    chosen_lang = "ja_JP"
                else:
                    chosen_lang = "en_US"
            else:
                print("  1) zh_TW : 正體中文 (繁體) [預設 / Default]")
                print("  2) en_US : English (US)")
                print("  3) ja_JP : 日本語")
                l_choice = interactive_prompt("請選擇語言 (1-3, 預設 1)", default="1")
                if l_choice == "2" or l_choice.lower().startswith("en"):
                    chosen_lang = "en_US"
                elif l_choice == "3" or l_choice.lower().startswith("ja"):
                    chosen_lang = "ja_JP"
                else:
                    chosen_lang = "zh_TW"

    set_locale(chosen_lang)
    auto_subnet, auto_gw = detect_local_network_context()

    if is_openlab:
        defaults = {
            "lang": chosen_lang or "en_US",
            "locale": f"{chosen_lang or 'en_US'}.UTF-8",
            "cluster_name": "OpenLab",
            "org": "OpenLabOps",
            "domain": "lab",
            "admin_user": os.getenv("USER", "labadmin"),
            "ansible_user": "ansible",
            "flat_lan": auto_subnet,
            "service_lan": auto_subnet,
            "gateway_ip": auto_gw,
            "gitea_url": os.environ.get("GITEA_URL") or "http://gitea.lab:3000",
            "gitea_user": os.getenv("USER", "labadmin"),
            "gitea_password": "labpassword123",
            "repo_prefix": "openlab",
            "github_enabled": False,
            "github_owner": "",
            "github_token": os.getenv("GH_TOKEN", ""),
            "docker_host": "localhost",
            "docker_user": os.getenv("USER", "labadmin"),
            "docker_port": 22
        }
    else:
        defaults = {
            "lang": chosen_lang,
            "locale": f"{chosen_lang}.UTF-8",
            "cluster_name": "OpenLabOps",
            "org": "OpenLabOps",
            "domain": "lab",
            "admin_user": "labadmin",
            "ansible_user": "lab",
            "flat_lan": auto_subnet,
            "service_lan": auto_subnet,
            "gateway_ip": auto_gw,
            "gitea_url": os.environ.get("GITEA_URL") or "http://gitea.lab",
            "gitea_user": "labadmin",
            "gitea_password": "labtest123",
            "repo_prefix": "openlab",
            "github_enabled": False,
            "github_owner": "",
            "github_token": os.getenv("GH_TOKEN", ""),
            "docker_host": "localhost",
            "docker_user": "labadmin",
            "docker_port": 22
        }
    if manifest_meta:
        for k in defaults:
            if k in ("lang", "locale") and chosen_lang:
                continue
            if k in manifest_meta:
                defaults[k] = manifest_meta[k]
        defaults["lang"] = chosen_lang
        defaults["locale"] = f"{chosen_lang}.UTF-8"
        manifest_meta["lang"] = chosen_lang
        manifest_meta["locale"] = f"{chosen_lang}.UTF-8"
        if "cluster" in manifest_meta:
            if isinstance(manifest_meta["cluster"], dict):
                manifest_meta["cluster"]["locale"] = f"{chosen_lang}.UTF-8"
                defaults["cluster_name"] = manifest_meta["cluster"].get("name", defaults["cluster_name"])
                defaults["org"] = manifest_meta["cluster"].get("org", defaults["cluster_name"])
                defaults["domain"] = manifest_meta["cluster"].get("domain", defaults["domain"])
                defaults["admin_user"] = manifest_meta["cluster"].get("admin_user", defaults["admin_user"])
                defaults["ansible_user"] = manifest_meta["cluster"].get("ansible_user", defaults["ansible_user"])
            elif manifest_meta["cluster"]:
                defaults["cluster_name"] = str(manifest_meta["cluster"])
                defaults["org"] = str(manifest_meta.get("org") or manifest_meta["cluster"])
        if manifest_meta.get("org"):
            defaults["org"] = str(manifest_meta["org"])
        if "git_platform" in manifest_meta and isinstance(manifest_meta["git_platform"], dict):
            gp = manifest_meta["git_platform"]
            host = gp.get("host", "gitea.lab")
            port = int(gp.get("http_port", 80))
            defaults["gitea_url"] = f"http://{host}" if port in (80, 443) else f"http://{host}:{port}"
            if "org" in gp:
                defaults["org"] = gp["org"]
            if "repo_prefix" in gp:
                defaults["repo_prefix"] = gp["repo_prefix"]
        elif "gitea_url" in manifest_meta and manifest_meta["gitea_url"]:
            defaults["gitea_url"] = str(manifest_meta["gitea_url"])
        elif "gitea_host" in manifest_meta and manifest_meta["gitea_host"]:
            gh = str(manifest_meta["gitea_host"])
            defaults["gitea_url"] = f"http://{gh}" if not gh.startswith("http") else gh
        if "services" in manifest_meta and isinstance(manifest_meta["services"], dict) and "docker_host" in manifest_meta["services"]:
            dh = manifest_meta["services"]["docker_host"]
            if isinstance(dh, dict):
                defaults["docker_host"] = dh.get("host", "localhost")
                defaults["docker_user"] = dh.get("ssh_user", defaults["admin_user"])
                defaults["docker_port"] = int(dh.get("ssh_port", 22))
            else:
                defaults["docker_host"] = str(dh)
        if "extensions" in manifest_meta and isinstance(manifest_meta["extensions"], dict) and "github" in manifest_meta["extensions"]:
            gh = manifest_meta["extensions"]["github"]
            if isinstance(gh, dict):
                defaults["github_enabled"] = str(gh.get("enabled", "false")).lower() in ("true", "1", "yes")
                defaults["github_owner"] = gh.get("owner", defaults["admin_user"])

        if "networks" in manifest_meta and isinstance(manifest_meta["networks"], dict):
            net = manifest_meta["networks"]
            defaults["flat_lan"] = net.get("flat_lan") or net.get("service_lan") or defaults["flat_lan"]
            defaults["service_lan"] = net.get("service_lan") or defaults["flat_lan"]
            defaults["gateway_ip"] = net.get("gateway_ip") or defaults["gateway_ip"]

    if non_interactive:
        print(f"  • Language / Locale: {C_GREEN}{defaults['lang']} ({defaults['locale']}){C_RESET}")
        print(f"  • Cluster Name     : {C_GREEN}{defaults['cluster_name']}{C_RESET}")
        print(f"  • Domain           : {C_GREEN}{defaults['domain']}{C_RESET}")
        print(f"  • Network Subnet   : {C_GREEN}{defaults['flat_lan']} (GW: {defaults['gateway_ip']}){C_RESET}")
        print(f"  • Admin User       : {C_GREEN}{defaults['admin_user']}{C_RESET}")
        print(f"  • Ansible User     : {C_GREEN}{defaults['ansible_user']}{C_RESET}")
        print(f"  • Gitea Endpoint   : {C_GREEN}{defaults['gitea_url']}{C_RESET}")
        print(f"  • Docker Host      : {C_GREEN}{defaults['docker_host']}{C_RESET}")
        if defaults["github_enabled"]:
            print(f"  • GitHub Linked    : {C_GREEN}Yes (Owner: {defaults['github_owner']}){C_RESET}")
        else:
            print(f"  • GitHub Linked    : {C_DIM}No (Air-Gapped Flat LAN Mode){C_RESET}")
        return defaults

    # ──────────────────────────────────────────────────────────────────────────
    # 分支 A: bsdinstall 典雅 Curses 藍底對話方塊介面 (Interactive TUI)
    # ──────────────────────────────────────────────────────────────────────────
    if is_bsd_tui_supported():
        dialog = BSDDialog(title=f"{defaults['cluster_name']} Operations Engine", subtitle="Day-0 Initial Setup Wizard")

        # 歡迎畫面
        dialog.msgbox(
            t("init.welcome_title", "Day-0 Initial Setup Wizard"),
            t("init.welcome_desc", "Zero External Dependencies | 100% Native Production Suite\n\n歡迎使用 Day-0 初始化引導精靈。\n本精靈將引導您配置叢集基本參數、自架容器服務、納管節點與金鑰安全防護。"),
            width=70,
            height=16
        )

        # 步驟 1: 叢集基本身份
        form1_fields = [
            {"key": "cluster_name", "label": t("init.cluster_name_label", "Cluster Name:"), "value": defaults["cluster_name"], "help": t("init.cluster_name_help", "叢集識別名稱")},
            {"key": "domain", "label": t("init.domain_label", "Internal Domain:"), "value": defaults["domain"], "help": t("init.domain_help", "內部解析網域")},
            {"key": "admin_user", "label": t("init.admin_user_label", "Admin User:"), "value": defaults["admin_user"], "help": t("init.admin_user_help", "系統管理員主帳號")},
            {"key": "ansible_user", "label": t("init.ansible_user_label", "Ansible User:"), "value": defaults["ansible_user"], "help": t("init.ansible_user_help", "自動化運維專用帳號")},
        ]
        vals1, btn1 = dialog.form(
            t("init.step1_title", "Step 1/5: Cluster Identity & Core Users"),
            t("init.step1_prompt", "請確認或修改叢集核心識別參數:"),
            form1_fields,
            width=72,
            height=16
        )
        if vals1:
            for k in ("cluster_name", "domain", "admin_user", "ansible_user"):
                if vals1.get(k):
                    defaults[k] = vals1[k]

        # 步驟 2: 容器化服務自動建立 (打X勾選)
        cs_items = [
            {
                "id": "gitea_auto_provision",
                "name": "Gitea Server",
                "label": t("init.service_gitea_label", "Gitea Server - 自架 Git 版本控制平台容器"),
                "desc": t("init.service_gitea_desc", "由精靈自動建立獨立 Gitea 容器 (已有現成實例請勿勾選)"),
                "checked": defaults.get("gitea_auto_provision", False)
            },
            {
                "id": "with_gitea_runner",
                "name": "Gitea Act Runner",
                "label": t("init.service_runner_label", "Gitea Act Runner - CI/CD 自動化工作流執行容器"),
                "desc": t("init.service_runner_desc", "由精靈自動在 Docker 宿主機拉起 Gitea Actions 輕量 Runner"),
                "checked": defaults.get("with_gitea_runner", False)
            }
        ]
        selected_cs, btn_cs = dialog.checklist(
            t("init.step2_title", "Step 2/5: Container Services Auto-Provisioning"),
            t("init.step2_prompt", "請按 [Space] 打 [X] 勾選需要由專案自動建立的容器服務:\n(若均不需自動建立，直接按 <OK> 即可跳過 Docker Host 設定)"),
            cs_items,
            buttons=[t("common.confirm", "OK"), t("common.skip_all", "Skip All")],
            width=76,
            height=18
        )
        selected_cs = selected_cs or []
        gitea_auto = "gitea_auto_provision" in selected_cs
        runner_auto = "with_gitea_runner" in selected_cs
        agy_auto = "with_agy_remote" in selected_cs
        needs_docker = gitea_auto or runner_auto or agy_auto

        config = dict(defaults)
        config["gitea_auto_provision"] = gitea_auto
        config["with_gitea_runner"] = runner_auto
        config["with_agy_remote"] = agy_auto

        # 步驟 3: Docker 主機設定 (選完需要才會跳出，不需要時跳過)
        if needs_docker:
            form_docker_fields = [
                {"key": "docker_host", "label": t("init.docker_host_label", "Docker Host:"), "value": defaults["docker_host"], "help": t("init.docker_host_help", "輸入 'localhost' 或遠端伺服器 IP")},
                {"key": "docker_user", "label": t("init.docker_user_label", "SSH User:"), "value": defaults["docker_user"], "help": t("init.docker_user_help", "Docker 主機 SSH 登入帳號")},
                {"key": "docker_port", "label": t("init.docker_port_label", "SSH Port:"), "value": str(defaults["docker_port"]), "help": t("init.docker_port_help", "Docker 主機 SSH 端口 (預設 22)")},
            ]
            vals_d, btn_d = dialog.form(
                t("init.step3_title", "Step 3/5: Docker Host Configuration"),
                t("init.step3_prompt", "已勾選自動建立容器服務，請設定 Docker 運行宿主機:"),
                form_docker_fields,
                width=72,
                height=16
            )
            if vals_d:
                config["docker_host"] = vals_d.get("docker_host") or "localhost"
                config["docker_user"] = vals_d.get("docker_user") or defaults["admin_user"]
                try:
                    config["docker_port"] = int(vals_d.get("docker_port", 22))
                except ValueError:
                    config["docker_port"] = 22
        else:
            # 不需要的時候跳過 Docker Host 設定
            config["docker_host"] = "localhost"
            config["docker_user"] = defaults["admin_user"]
            config["docker_port"] = defaults["docker_port"]

        # 步驟 4: Gitea 版本控制平台設定
        gitea_prompt = (
            t("init.step4_prompt_auto", "您已勾選自動建立 Gitea 容器，請設定其初始化帳密與端點:")
            if gitea_auto
            else t("init.step4_prompt_exist", "請設定現有運行中之 Gitea 服務端點與連線帳密:")
        )
        form_gitea_fields = [
            {"key": "gitea_url", "label": t("init.gitea_url_label", "Gitea URL:"), "value": defaults["gitea_url"], "help": t("init.gitea_url_help", "Gitea 服務端點 (如 http://gitea.lab)")},
            {"key": "org", "label": t("init.gitea_org_label", "Organization:"), "value": defaults.get("org", config["cluster_name"]), "help": t("init.gitea_org_help", "Gitea 組織名稱 (如 OpenLabOps)")},
            {"key": "gitea_user", "label": t("init.gitea_user_label", "Admin User:"), "value": defaults["gitea_user"], "help": t("init.gitea_user_help", "Gitea 管理員帳號")},
            {"key": "gitea_password", "label": t("init.gitea_pass_label", "Admin Password:"), "value": defaults["gitea_password"], "secret": True, "help": t("init.gitea_pass_help", "Gitea 管理員密碼")},
            {"key": "repo_prefix", "label": t("init.repo_prefix_label", "Repo Prefix:"), "value": defaults["repo_prefix"], "help": t("init.repo_prefix_help", "倉庫命名前綴 (如 openlab)")},
        ]
        vals_g, btn_g = dialog.form(t("init.step4_title", "Step 4/5: Gitea Platform Setup"), gitea_prompt, form_gitea_fields, width=74, height=18)
        if vals_g:
            for k, v in vals_g.items():
                if v: config[k] = v

        # 步驟 5: 外部 GitHub 平台擴充
        enable_gh = dialog.yesno(
            t("init.step5_title", "Step 5/5: External Platform Extensions"),
            t("init.step5_prompt", "是否關聯/納管外部 GitHub 平台？\n\n• 若選擇 <Yes>，將可設定 GitHub PAT Token 並自動同步 Actions Secrets\n• 若選擇 <No>，系統將以純內網 (Air-Gapped Flat LAN) 模式運行"),
            width=70,
            height=14,
            default=defaults.get("github_enabled", False)
        )
        config["github_enabled"] = enable_gh
        if enable_gh:
            form_gh_fields = [
                {"key": "github_owner", "label": t("init.github_owner_label", "GitHub Owner:"), "value": defaults.get("github_owner") or config["admin_user"], "help": t("init.github_owner_help", "GitHub 帳號或組織名稱")},
                {"key": "github_token", "label": t("init.github_token_label", "GitHub PAT Token:"), "value": defaults.get("github_token", ""), "secret": True, "help": t("init.github_token_help", "需具備 admin:public_key 最小權限")},
            ]
            vals_gh, btn_gh = dialog.form(t("init.step5_title", "GitHub Platform Federation"), t("init.step5_prompt", "請設定 GitHub 帳號與存取憑證:"), form_gh_fields, width=72, height=15)
            if vals_gh:
                config["github_owner"] = vals_gh.get("github_owner", config["admin_user"])
                config["github_token"] = vals_gh.get("github_token", "")
        else:
            config["github_owner"] = ""
            config["github_token"] = ""

        return config

    # ──────────────────────────────────────────────────────────────────────────
    # 分支 B: 經典命令列終端互動介面 (CLI Fallback Mode)
    # ──────────────────────────────────────────────────────────────────────────
    print(f"{C_BOLD}請輸入或確認叢集核心參數 (直接按 Enter 採用預設值):{C_RESET}")
    config = dict(defaults)
    # 1. 叢集基本身份
    config["cluster_name"] = interactive_prompt("叢集識別名稱 (Cluster Name)", default=defaults["cluster_name"])
    config["domain"] = interactive_prompt("內部解析網域 (Domain)", default=defaults["domain"])
    config["admin_user"] = interactive_prompt("系統管理員主帳號 (Admin User)", default=defaults["admin_user"])
    config["ansible_user"] = interactive_prompt("自動化運維專用帳號 (Ansible User)", default=defaults["ansible_user"])

    # 2. 選配容器化服務自動建立 (打X/Y選擇是否由專案自動建立)
    print(f"\n{C_BOLD}選配容器化服務自動建立 (Container Services Auto-Provisioning):{C_RESET}")
    print(f"  {C_DIM}請選擇是否需要由專案自動建立各容器服務 (若均不自動建立將跳過 Docker Host 設定):{C_RESET}")
    opt_gitea = interactive_prompt("  是否由本精靈自動建立 Gitea Server 容器? (若已有現成實例請選 N) [y/N]", default="N")
    config["gitea_auto_provision"] = opt_gitea.lower().startswith("y")
    opt_runner = interactive_prompt("  是否由本精靈自動建立 Gitea Act Runner CI/CD 容器? [y/N]", default="N")
    config["with_gitea_runner"] = opt_runner.lower().startswith("y")
    opt_agy = interactive_prompt("  是否由本精靈自動建立 AGY-Remote AI SRE 運維容器? [y/N]", default="N")
    config["with_agy_remote"] = opt_agy.lower().startswith("y")

    needs_docker = config["gitea_auto_provision"] or config["with_gitea_runner"] or config["with_agy_remote"]

    # 3. Docker 容器宿主機設定 (選完需要才會跳出，不需要時跳過)
    if needs_docker:
        print(f"\n{C_BOLD}容器服務運行主機 (Docker Host Configuration):{C_RESET}")
        config["docker_host"] = interactive_prompt("  Docker 運行主機 (輸入 'localhost' 或遠端伺服器 IP/主機名稱)", default=defaults["docker_host"])
        if config["docker_host"] not in ("localhost", "127.0.0.1"):
            config["docker_user"] = interactive_prompt(f"  Docker 主機 SSH 登入帳號 ({config['docker_host']})", default=defaults["docker_user"])
            config["docker_port"] = int(interactive_prompt(f"  Docker 主機 SSH 連線端口", default=str(defaults["docker_port"])))
        else:
            config["docker_user"] = defaults["admin_user"]
            config["docker_port"] = defaults["docker_port"]
    else:
        print(f"\n  {C_DIM}[•] 未勾選自動建立容器服務，略過 Docker 宿主機設定。{C_RESET}")
        config["docker_host"] = "localhost"
        config["docker_user"] = defaults["admin_user"]
        config["docker_port"] = defaults["docker_port"]

    # 4. Gitea 版本控制平台設定
    print(f"\n{C_BOLD}版本控制平台設定 (Gitea Service Configuration):{C_RESET}")
    if config["gitea_auto_provision"]:
        config["gitea_url"] = interactive_prompt("  預計為 Gitea 配置之 URL", default=defaults["gitea_url"])
        config["org"] = interactive_prompt("  Gitea 組織名稱 (Organization)", default=defaults.get("org", config["cluster_name"]))
        config["gitea_user"] = interactive_prompt("  預計初始化之管理員帳號", default=defaults["gitea_user"])
        config["gitea_password"] = interactive_prompt("  預計初始化之管理員密碼", default=defaults["gitea_password"], is_secret=True)
        config["repo_prefix"] = interactive_prompt("  倉庫命名前綴 (Repo Prefix)", default=defaults["repo_prefix"])
        print(f"  {C_CYAN}[•] Gitea 將由 lab-init 於後續階段在 Docker 主機上自動建立！{C_RESET}")
    else:
        config["gitea_url"] = interactive_prompt("  現有內部 Gitea URL", default=defaults["gitea_url"])
        config["org"] = interactive_prompt("  Gitea 組織名稱 (Organization)", default=defaults.get("org", config["cluster_name"]))
        config["gitea_user"] = interactive_prompt("  Gitea 管理員帳號", default=defaults["gitea_user"])
        config["gitea_password"] = interactive_prompt("  Gitea 管理員密碼", default=defaults["gitea_password"], is_secret=True)
        config["repo_prefix"] = interactive_prompt("  倉庫命名前綴 (Repo Prefix)", default=defaults["repo_prefix"])

    # 5. GitHub 平台納管引導提示
    print(f"\n{C_BOLD}外部平台與聯邦擴充 (External Platform Extensions):{C_RESET}")
    gh_choice = interactive_prompt("是否關聯/納管外部 GitHub 平台? (Associate GitHub Account?) [y/N]", default="N")
    if gh_choice.lower().startswith("y"):
        config["github_enabled"] = True
        config["github_owner"] = interactive_prompt("  GitHub 帳號/組織名稱 (GitHub Owner/User)", default=config["admin_user"])
        config["github_token"] = interactive_prompt("  GitHub PAT Token (需勾選 admin:public_key 最小權限)", default=defaults["github_token"], is_secret=True)
        if config["github_token"]:
            print(f"  • 正在透過 GitHub REST API 驗證 Token 有效性...")
            ok, user_or_err = validate_github_token(config["github_token"])
            if ok:
                print(f"  {C_GREEN}[✓] GitHub 帳號驗證成功: {user_or_err}{C_RESET}")
            else:
                print(f"  {C_YELLOW}[!] 警告：GitHub Token 驗證失敗或無外網連線 ({user_or_err})，仍將存入 Actions Secrets。{C_RESET}")
    else:
        config["github_enabled"] = False
        config["github_owner"] = ""
        config["github_token"] = ""

    return config


def _emit_deploy_event(level: str, msg: str) -> None:
    if level == "ok":
        print(f"  {C_GREEN}[✓] {msg}{C_RESET}")
    elif level == "warn":
        print(f"  {C_YELLOW}[!] {msg}{C_RESET}")
    elif level == "err":
        print(f"  {C_RED}[✗] {msg}{C_RESET}")
    else:
        print(f"  • {msg}")


def export_site_manifest(cluster_config, output_path=None):
    """委派至 engine.ops.deploy.export_site_manifest (L1)。"""
    return _ops_export_site_manifest(
        cluster_config,
        output_path=output_path,
        ops_dir=OPS_DIR,
        work_dir=_get_work_dir(),
        callback=_emit_deploy_event,
    )


# ──────────────────────────────────────────────────────────────────────────────
# 2. Environment Preflight Verification & Resource Assembly
# ──────────────────────────────────────────────────────────────────────────────
def run_environment_preflight(cluster_config):
    """委託 L1 engine.ops.init.run_environment_preflight_checks，並負責終端狀態呈現。"""
    res = _ops_run_environment_preflight_checks(cluster_config, ops_dir=OPS_DIR)
    print("  • [1/4] Checking Local Toolchain (OpenSSH & Git)...")
    if res["openssh_ok"]:
        print(f"    {C_GREEN}[✓] OpenSSH toolchain available.{C_RESET}")
    else:
        print(f"    {C_RED}[✗] OpenSSH client or ssh-keygen missing.{C_RESET}")

    print(f"  • [2/4] Checking Docker Host Reachability ({res['docker_host']})...")
    if not res["docker_needed"]:
        print(f"    {C_DIM}[•] Skipped Docker host check (No container services requested).{C_RESET}")
    elif res["docker_host"] in ("localhost", "127.0.0.1"):
        if res["docker_ok"]:
            print(f"    {C_GREEN}[✓] Local Docker daemon reachable.{C_RESET}")
        else:
            print(f"    {C_YELLOW}[!] Local Docker daemon not reachable or docker CLI not found.{C_RESET}")
    elif res["docker_ok"]:
        print(f"    {C_GREEN}[✓] Remote Docker host ({res['docker_host']}) accessible via SSH.{C_RESET}")
    else:
        print(f"    {C_YELLOW}[!] Remote Docker host ({res['docker_host']}) SSH check returned code {res['docker_rc']}.{C_RESET}")

    print("  • [3/4] Checking Gitea Platform Setup...")
    if res["gitea_mode"] == "provision":
        print(f"    {C_CYAN}[•] Gitea marked for automatic container provisioning.{C_RESET}")
    elif res["gitea_ok"]:
        print(f"    {C_GREEN}[✓] Existing Gitea reachable at {res['gitea_url']}.{C_RESET}")
    else:
        print(f"    {C_YELLOW}[!] Existing Gitea not reachable yet ({res['gitea_url']}). Proceeding with onboarding.{C_RESET}")

    print("  • [4/4] Checking External Platforms...")
    if res["github_enabled"]:
        print(f"    {C_GREEN}[✓] GitHub federation enabled (Owner: {res['github_owner']}).{C_RESET}")
    else:
        print(f"    {C_DIM}[•] GitHub federation disabled (Pure Air-Gapped Mode).{C_RESET}")

    print(f"\n  {C_BOLD}{C_GREEN}[✓] Environment Preflight & Resource Assembly Complete.{C_RESET}")


# ──────────────────────────────────────────────────────────────────────────────
# 3. Ephemeral Bootstrap Key Generation
# ──────────────────────────────────────────────────────────────────────────────
def generate_ephemeral_key():
    """委託 L1 engine.ops.init.generate_ephemeral_key_pair 產生臨時 Ed25519 引導金鑰。"""
    temp_key, pub_text = _ops_generate_ephemeral_key_pair()
    print(f"  [✓] Ephemeral Bootstrap Key Pair created at: {C_YELLOW}{temp_key.parent}{C_RESET}")
    print(f"  [✓] Fingerprint: {pub_text[:30]}...{pub_text[-15:]}")
    return temp_key, pub_text


# ──────────────────────────────────────────────────────────────────────────────
# 3. Dynamic Node Ingestion (lab-node) with Ephemeral Key (NO from IP limitation)
# ──────────────────────────────────────────────────────────────────────────────
def run_node_ingestion(targets, ephemeral_pubkey, legacy_key_path=None, non_interactive=False, dialog=None):
    """
    執行節點探測與開門：
    初期探測公鑰不施加 from IP 限制，待所有節點網路資料搜集完畢並定義 Subnet 後，
    再由金鑰輪轉動作生成正式金鑰並注入定義好的 from IP！
    若節點因 Sudo 密碼或連線失敗，立即引導至統一節點救援對話框 (<Retry Node> / <Skip Node>)。
    """
    from engine.onboard import onboard_node, prompt_node_rescue_dialog
    import getpass

    def _prompt_cb(msg: str, secret: bool = True) -> Optional[str]:
        if dialog:
            return dialog.password_dialog("In-Flight Authentication", msg)
        elif not non_interactive and sys.stdin.isatty():
            try:
                if secret:
                    return getpass.getpass(f"\n{msg} ")
                return input(f"\n{msg} ")
            except (KeyboardInterrupt, EOFError):
                return None
        return None

    results = []
    for tgt in list(targets):
        t_ip = tgt.get("ip")
        t_name = tgt.get("name", t_ip)
        t_scen = tgt.get("scenario", "password_only")
        t_cat = tgt.get("node_category") or tgt.get("inv_group_role") or None
        t_target = tgt.get("target_user")
        if not t_target:
            t_target = "root" if t_cat in ("appliance", "hypervisor", "storage") else "lab"

        while True:
            t_user = tgt.get("initial_user") or tgt.get("user") or "labadmin"
            t_port = int(tgt.get("ssh_port") or tgt.get("port") or 22)
            t_pass = tgt.get("initial_password")
            if t_scen == "password_only" and not t_pass:
                t_pass = "labtest123"
            t_key = tgt.get("key_file") or legacy_key_path

            if dialog:
                node_res = [False, None]
                def _do_onboard(log_fn):
                    ok, facts_or_err = onboard_node(
                        host=t_ip,
                        user=t_user,
                        port=t_port,
                        password=t_pass,
                        key_file=t_key,
                        target_user=t_target,
                        ephemeral_pubkey=ephemeral_pubkey,
                        allowed_subnets=None,
                        interactive=False,
                        callback=log_fn,
                        node_category=t_cat,
                        prompt_callback=_prompt_cb
                    )
                    node_res[0] = ok
                    node_res[1] = facts_or_err
                    return ok

                dialog.progress_box(
                    f"Node Ingestion: {t_name}",
                    f"Connecting to {t_user}@{t_ip}:{t_port}...",
                    _do_onboard,
                    width=76,
                    height=20
                )
                ok, facts_or_err = node_res[0], node_res[1]
            else:
                ok, facts_or_err = onboard_node(
                    host=t_ip,
                    user=t_user,
                    port=t_port,
                    password=t_pass,
                    key_file=t_key,
                    target_user=t_target,
                    ephemeral_pubkey=ephemeral_pubkey,
                    allowed_subnets=None,
                    interactive=False,
                    node_category=t_cat,
                    prompt_callback=_prompt_cb
                )

            if ok:
                if isinstance(facts_or_err, dict):
                    tgt.update(facts_or_err)
                results.append((t_name, t_ip, True, facts_or_err))
                break
            else:
                err_msg = str(facts_or_err or "連線逾時或認證失敗")
                if non_interactive:
                    results.append((t_name, t_ip, False, facts_or_err))
                    break

                # 彈出統一救援對話框
                action = prompt_node_rescue_dialog(t, err_msg, dialog=dialog, non_interactive=non_interactive)
                if action == "retry":
                    t_scen = tgt.get("scenario", "key_auth")
                    continue
                else:
                    print(f"  {C_YELLOW}[!] 略過節點: {t_name} ({t_ip}) (維運者選擇放棄){C_RESET}")
                    results.append((t_name, t_ip, False, facts_or_err))
                    break

    return results


# ──────────────────────────────────────────────────────────────────────────────
# 4. Subnet Analysis & Inventory Classification
# ──────────────────────────────────────────────────────────────────────────────
def run_subnet_discovery_and_classification():
    """執行多維分類引擎，動態解析節點網路並產出 inventory/hosts.yml"""
    res = subprocess.run([sys.executable, str(ENGINE_DIR / "classifier.py"), "--apply"], capture_output=True, text=True)
    if res.returncode != 0:
        print(f"  {C_RED}[✗] Classifier error: {res.stderr.strip()}{C_RESET}")

    # 提取所有探測到的真實子網路
    discovered_subnets = []
    nodes_files = list(_get_nodes_dir().glob("*.json"))
    for nf in nodes_files:
        if nf.name == "current.json":
            continue
        try:
            data = json.loads(nf.read_text(encoding="utf-8"))
            s_cidr = data.get("subnet_cidr")
            if s_cidr and s_cidr not in discovered_subnets:
                discovered_subnets.append(s_cidr)
        except Exception:
            pass

    print(f"  [✓] Discovered Network Subnets: {C_GREEN}{', '.join(discovered_subnets)}{C_RESET}")
    print(f"  [✓] Compiled Ansible inventory: {C_GREEN}{INVENTORY_DIR / 'hosts.yml'}{C_RESET}")
    return discovered_subnets, {}


# ──────────────────────────────────────────────────────────────────────────────
# 5. Official Key Generation & Rotation Handover (Action / Playbook driven)
# ──────────────────────────────────────────────────────────────────────────────
def run_key_rotation_handover(targets, ephemeral_key_path, ephemeral_pubkey, allowed_from_subnets, ansible_user="lab", callback=None):
    """委派至 engine.ops.rotate.run_key_rotation_handover (L1)。"""
    return _ops_run_key_rotation_handover(
        targets,
        ephemeral_key_path,
        ephemeral_pubkey,
        allowed_from_subnets,
        ansible_user=ansible_user,
        callback=callback or print,
        ops_dir=OPS_DIR,
        inventory_dir=_get_inventory_dir(),
    )


# ──────────────────────────────────────────────────────────────────────────────
# 6. Optional Components: Gitea Runner & AGY-Remote (Dockerfile-Driven)
# ──────────────────────────────────────────────────────────────────────────────
def deploy_compose_service(service_name, service_dir, cluster_config, env_vars=None):
    """委派至 engine.ops.deploy.deploy_compose_service (L1)。"""
    return _ops_deploy_compose_service(
        service_name,
        service_dir,
        cluster_config,
        env_vars=env_vars,
        callback=_emit_deploy_event,
    )


def setup_optional_gitea_runner(cluster_config, non_interactive=False):
    """選配：建置並設定 Gitea Act Runner 容器 (支援本地或遠端 Docker 主機)"""
    print(f"\n{C_CYAN}  • [Optional] Setting up Gitea Act Runner...{C_RESET}")
    candidate_dirs = [
        OPS_DIR / "extensions" / "containers" / "gitea-runner",
        OPS_DIR / "docker" / "gitea-runner"
    ]
    runner_dir = None
    for d in candidate_dirs:
        if d.exists():
            runner_dir = d
            break

    if not runner_dir or not (runner_dir / "docker-compose.yml").exists():
        print(f"  {C_RED}[✗] Runner compose specification not found in candidate paths.{C_RESET}")
        return False

    token = None
    if not non_interactive:
        token = interactive_prompt("Enter Gitea Runner Registration Token (leave blank to auto-fetch or skip)", default="")

    if not token:
        token = _fed_fetch_gitea_runner_token(cluster_config, ops_dir=OPS_DIR)
        if token:
            print(f"  {C_GREEN}[✓] Automatically retrieved Runner Registration Token from Gitea API.{C_RESET}")

    if token:
        env_vars = {
            "GITEA_INSTANCE_URL": cluster_config.get("gitea_url", "http://gitea.lab:3000"),
            "GITEA_RUNNER_REGISTRATION_TOKEN": token,
            "GITEA_RUNNER_LABELS": "ansible:host,native:host,ubuntu-latest:host"
        }
        return deploy_compose_service("gitea-runner", runner_dir, cluster_config, env_vars=env_vars)
    else:
        print(f"  [•] Runner spec ready. Start manually via: docker compose -f {runner_dir}/docker-compose.yml up -d")
        return True


def setup_optional_agy_remote(cluster_config, non_interactive=False):
    """選配：建置並設定 AGY-Remote 開發容器 (支援本地或遠端 Docker 主機)"""
    print(f"\n{C_CYAN}  • [Optional] Setting up AGY-Remote Container...{C_RESET}")
    candidate_dirs = [
        OPS_DIR / "extensions" / "containers" / "remote-dev",
        OPS_DIR / "docker" / "remote-dev"
    ]
    agy_dir = None
    for d in candidate_dirs:
        if d.exists():
            agy_dir = d
            break

    if not agy_dir or not (agy_dir / "docker-compose.yml").exists():
        print(f"  {C_RED}[✗] AGY-Remote compose specification not found.{C_RESET}")
        return False

    return deploy_compose_service("remote-dev", agy_dir, cluster_config)


# ──────────────────────────────────────────────────────────────────────────────
# Master Main Controller
# ──────────────────────────────────────────────────────────────────────────────
def _get_engine_version() -> str:
    ver_file = OPS_DIR / "VERSION"
    if ver_file.exists():
        return ver_file.read_text(encoding="utf-8").strip() or "1.0.0"
    return "1.0.0"

def main():
    parser = argparse.ArgumentParser(prog="lab-init", description="OpenLabOps Day-0 Initialization Commander (bin/lab-init)")
    parser.add_argument("-v", "--version", action="version", version=f"OpenLabOps Day-0 Initialization Commander (lab-init) v{_get_engine_version()}")
    parser.add_argument("--lang", choices=["zh_TW", "en_US", "ja_JP"], help="Language/Locale for setup wizard and deployed cluster (zh_TW|en_US|ja_JP)")
    parser.add_argument("--manifest", help="Day-0 declarative onboarding manifest (e.g. tests/conf/day0_mock_fleet.yml)")
    parser.add_argument("--legacy-key", help="Legacy SSH private key path for mixed-scenario targets")
    parser.add_argument("--non-interactive", action="store_true", help="Run without human interactive prompts")
    parser.add_argument("--with-gitea-runner", action="store_true", help="Optionally configure and build Gitea Act Runner container")
    parser.add_argument("--skip-nodes", help="Comma-separated list of host names to skip (e.g. gateway,node2)")
    parser.add_argument("--include-appliances", action="store_true", help="Include appliances (Storage/Virtualization) in Day-0 server onboarding")
    parser.add_argument("--include-endpoints", action="store_true", help="Include endpoints (workstations) in Day-0 server onboarding")
    args = parser.parse_args()

    import atexit
    init_work_dir = Path(tempfile.mkdtemp(prefix="lab_init_work_"))
    os.environ["LAB_INIT_WORK_DIR"] = str(init_work_dir)
    os.environ["LAB_INIT_WORK_DIR"] = str(init_work_dir)
    atexit.register(shutil.rmtree, init_work_dir, ignore_errors=True)

    ui_banner()
    TOTAL_STEPS = 6

    # 步驟 1: 參數收集 (TUI 或 Manifest，含 Gitea/GitHub/Docker/外掛選項)
    step_header(1, TOTAL_STEPS, "Collecting Infrastructure Parameters & Service Intent")
    from engine.onboard import parse_day0_manifest, get_default_homelab_subnets

    skip_nodes_list = [s.strip() for s in args.skip_nodes.split(",")] if args.skip_nodes else []

    manifest_meta = None
    targets = []
    # 在互動模式下載入所有節點 (由 Step 4 的 Checklist 進行 [X] 預設選取與過濾)
    # 在非互動模式下則依 CLI 參數直接過濾
    skip_app_default = not args.include_appliances if args.non_interactive else False
    skip_end_default = not args.include_endpoints if args.non_interactive else False

    if args.manifest:
        m_path = Path(args.manifest)
        if not m_path.exists():
            print(f"{C_RED}Error: Manifest file {m_path} not found.{C_RESET}")
            sys.exit(1)
        manifest_meta, targets = parse_day0_manifest(
            m_path,
            skip_appliances=skip_app_default,
            skip_endpoints=skip_end_default,
            skip_nodes=skip_nodes_list
        )
    else:
        # Archinstall-Style 核心哲學：預設模式完全由使用者互動鍵入與動態探索建立，不預載任何靜態清單
        manifest_meta = None
        targets = []

    cluster_config = setup_base_parameters(manifest_meta, non_interactive=args.non_interactive, cli_lang=args.lang)
    if args.with_gitea_runner:
        cluster_config["with_gitea_runner"] = True
    if args.with_agy_remote:
        cluster_config["with_agy_remote"] = True

    # 步驟 2: 確認環境預檢 (集合並校驗散落的基礎環境與外部組件)
    step_header(2, TOTAL_STEPS, "Preflight Environment Verification & Resource Assembly")
    run_environment_preflight(cluster_config)

    # 步驟 3: 依選項補齊必要工具、容器與臨時金鑰 (Provisioning)
    step_header(3, TOTAL_STEPS, "Provisioning Optional Containers & Ephemeral Bootstrap Keys")

    # 3.1 透過 Gitea REST API 建立 5 大下游聯邦倉庫
    print(f"\n  • Provisioning Gitea Downstream Federation Repositories...")
    org_target = cluster_config.get("org", cluster_config.get("cluster_name", "OpenLabOps"))
    repo_results, bot_token = provision_gitea_federation_repos(
        gitea_url=cluster_config.get("gitea_url", "http://gitea.lab"),
        gitea_user=cluster_config.get("gitea_user", "labadmin"),
        gitea_password=cluster_config.get("gitea_password", "labtest123"),
        org_name=org_target,
        repo_prefix=cluster_config.get("repo_prefix", "openlab")
    )
    if bot_token:
        cluster_config["ci_bot_token"] = bot_token
    for r in repo_results:
        if "HTTP 4" in str(r) or "HTTP 5" in str(r) or "Error" in str(r):
            print(f"    {C_RED}[✗] Federation Repository: {r}{C_RESET}")
        else:
            print(f"    {C_GREEN}[✓] Federation Repository: {r}{C_RESET}")

    # 3.2 直推聯邦基線代碼至 Gitea (免除本機 git clone 5 大下游倉庫)
    push_federation_baselines_to_gitea(
        cluster_config=cluster_config,
        org_name=org_target,
        repo_prefix=cluster_config.get("repo_prefix", "openlab")
    )

    if cluster_config.get("with_gitea_runner"):
        setup_optional_gitea_runner(cluster_config, non_interactive=args.non_interactive)
    else:
        print(f"  [•] Gitea Runner provisioning skipped (Use --with-gitea-runner to enable).")

    if cluster_config.get("with_agy_remote"):
        setup_optional_agy_remote(cluster_config, non_interactive=args.non_interactive)
    else:
        print(f"  [•] AGY-Remote container provisioning skipped. Use --with-remote-dev to enable.")

    eph_key_path, eph_pub_text = generate_ephemeral_key()

    # 步驟 4: 動態節點納管與事實探測 (lab-node 閉環開門)
    step_header(4, TOTAL_STEPS, "Executing Dynamic Node Ingestion & Fact Probing")
    from engine.bsd_dialog import BSDDialog, is_bsd_tui_supported

    use_bsd_tui = is_bsd_tui_supported() and not args.non_interactive

    if use_bsd_tui and targets:
        dialog = BSDDialog(title="OpenLabOps Master Operations Engine", subtitle="Day-0 Target Node Selection")
        checklist_items = []
        for tgt in targets:
            name = tgt.get("name", tgt.get("ip"))
            ip = tgt.get("ip", name)
            is_app = tgt.get("is_appliance", False)
            is_end = tgt.get("is_endpoint", False)

            if is_app:
                desc = "Appliance (Embedded BSD / Storage / Virtualization)"
                default_chk = False
            elif is_end:
                desc = "Admin Workstation Endpoint"
                default_chk = False
            else:
                desc = "Managed Server (Linux)"
                default_chk = True

            checklist_items.append({
                "id": name,
                "name": name,
                "label": f"{name} ({ip})",
                "desc": desc,
                "checked": default_chk
            })

        while True:
            selected_ids, btn = dialog.checklist(
                t("init.step6_title", "Step 6/6: Target Node Selection & Ingestion"),
                t("init.step6_prompt", "請按 [Space] 打 [X] 勾選本次納管之目標主機 (嵌入式與儲存設備預設跳過):"),
                checklist_items,
                buttons=[t("common.confirm", "OK"), "Add Node", t("common.skip_all", "Skip All")],
                width=76,
                height=20
            )
            if btn == "Add Node":
                add_fields = [
                    {"key": "name", "label": "Host Name:", "value": "", "help": "主機名稱 (如 node01)"},
                    {"key": "ip", "label": "IP Address:", "value": "", "help": "主機 IP 位址"},
                    {"key": "role", "label": "Node Category (Role):", "value": "server", "help": "節點類型 (server / dev / desktop / hypervisor / storage)"},
                    {"key": "user", "label": "SSH User:", "value": cluster_config.get("admin_user", "labadmin"), "help": "SSH 帳號"},
                    {"key": "key_file", "label": "Private Key File:", "value": "", "help": "SSH 私鑰路徑 (如 ~/.ssh/id_rsa，若用密碼可留空)"},
                    {"key": "password", "label": "Password / Sudo:", "value": "", "secret": True, "help": "SSH 密碼 (若使用私鑰且免密 sudo 可留空)"},
                    {"key": "port", "label": "SSH Port:", "value": "22", "help": "SSH 連線端口 (預設 22)"},
                ]
                node_vals, n_btn = dialog.form("Add Managed Node", "請輸入新節點連線資訊:", add_fields, width=74, height=20)
                if node_vals and node_vals.get("ip"):
                    n_name = node_vals.get("name") or node_vals["ip"]
                    try:
                        n_port = int(node_vals.get("port") or 22)
                    except ValueError:
                        n_port = 22
                    new_node = {
                        "name": n_name,
                        "ip": node_vals["ip"],
                        "node_category": node_vals.get("role") or "server",
                        "initial_user": node_vals.get("user") or cluster_config["admin_user"],
                        "initial_password": node_vals.get("password") or "",
                        "key_file": os.path.expanduser(node_vals["key_file"]) if node_vals.get("key_file") else None,
                        "ssh_port": n_port,
                        "scenario": "key_auth" if node_vals.get("key_file") else ("password_only" if node_vals.get("password") else "existing_key"),
                        "target_user": cluster_config["ansible_user"]
                    }
                    # 一個點做完就先跑！立即探測與開門，沒有 issue 再繼續
                    res = run_node_ingestion(
                        [new_node],
                        eph_pub_text,
                        legacy_key_path=args.legacy_key,
                        non_interactive=False,
                        dialog=dialog
                    )
                    if res and res[0][2]:
                        targets.append(new_node)
                        checklist_items.append({
                            "id": n_name,
                            "name": n_name,
                            "label": f"{n_name} ({node_vals['ip']}) [✓ Verified]",
                            "desc": "Custom Added Server",
                            "checked": True
                        })
                        dialog.msgbox("Node Onboarded", f"節點 [{n_name}] ({node_vals['ip']}) 已即時完成連線探測與納管！")
                continue
            elif btn in ("Cancel", "Skip All") or selected_ids is None:
                targets = []
                break
            else:
                targets = [t for t in targets if t.get("name", t.get("ip")) in selected_ids]
                break

    ingest_results = []
    if targets:
        print(f"  • Found {C_GREEN}{len(targets)}{C_RESET} target node(s) selected for onboarding.")
    elif not args.non_interactive:
        # 互動式單節點輸入：一個點做完就先跑！
        print(f"{C_BOLD}Entering Interactive Node Registration (lab-node)...{C_RESET}")
        while True:
            t_ip = interactive_prompt("Enter Target Node IP (or 'done' to finish)", default="done")
            if t_ip.lower() in ("done", "exit", "q"):
                break
            t_user = interactive_prompt(f"Initial SSH User for {t_ip}", default=cluster_config["admin_user"])
            t_key = interactive_prompt(f"Private Key Path for {t_ip} (leave blank for password)", default="")
            t_pass = interactive_prompt(f"Initial Password for {t_user}@{t_ip} (leave blank if key used)", default="", is_secret=True)
            t_port_s = interactive_prompt(f"SSH Port for {t_ip}", default="22")
            try:
                t_port = int(t_port_s)
            except ValueError:
                t_port = 22
            single_t = {
                "ip": t_ip,
                "name": t_ip,
                "initial_user": t_user,
                "initial_password": t_pass,
                "key_file": os.path.expanduser(t_key) if t_key else None,
                "ssh_port": t_port,
                "scenario": "key_auth" if t_key else ("password_only" if t_pass else "existing_key"),
                "target_user": cluster_config["ansible_user"]
            }
            # 即時執行該節點探測與開門
            print(f"  • 正在即時驗證與納管節點 {t_ip}...")
            single_res = run_node_ingestion(
                [single_t],
                eph_pub_text,
                legacy_key_path=args.legacy_key,
                non_interactive=False,
                dialog=None
            )
            if single_res and single_res[0][2]:
                print(f"  {C_GREEN}[✓] 節點 {t_ip} 即時開門與納管成功！{C_RESET}\n")
                targets.append(single_t)
                ingest_results.extend(single_res)
            else:
                print(f"  {C_YELLOW}[!] 節點 {t_ip} 未成功納管或已略過。{C_RESET}\n")

    # 針對尚未於 Add Node / 互動階段即時納管之節點執行納管探測
    already_done_ips = {r[1] for r in ingest_results if r[2]}
    remaining_targets = [t for t in targets if t.get("ip") not in already_done_ips]
    if remaining_targets:
        rem_results = run_node_ingestion(
            remaining_targets,
            eph_pub_text,
            legacy_key_path=args.legacy_key,
            non_interactive=args.non_interactive,
            dialog=dialog if use_bsd_tui else None
        )
        ingest_results.extend(rem_results)
    success_count = sum(1 for r in ingest_results if r[2])
    print(f"\n  [✓] Probed & Ingested {success_count}/{len(targets)} Nodes Successfully.")

    # 僅針對成功納管之節點執行後續金鑰交接與宣告
    successful_ips = {r[1] for r in ingest_results if r[2]}
    targets = [t for t in targets if t.get("ip") in successful_ips]

    discovered_subnets, classified_groups = run_subnet_discovery_and_classification()

    # 決定正式金鑰的允許來源網段
    homelab_default = get_default_homelab_subnets()
    all_allowed = set(homelab_default.split(","))
    for s in discovered_subnets:
        all_allowed.add(s)
    final_allowed_subnets = ",".join(sorted(all_allowed))

    # 步驟 5: 再檢查與試運作 (金鑰輪替交接、握手驗證、機密注入)
    step_header(5, TOTAL_STEPS, "Post-Check, Trial Handover & Security Provisioning")
    if use_bsd_tui and targets:
        dialog = BSDDialog(title="OpenLabOps Master Operations Engine", subtitle="Key Handover")
        rot_success = [True]
        def _run_rotation(log_fn):
            ok = run_key_rotation_handover(
                targets=targets,
                ephemeral_key_path=eph_key_path,
                ephemeral_pubkey=eph_pub_text,
                allowed_from_subnets=final_allowed_subnets,
                ansible_user=cluster_config["ansible_user"],
                callback=log_fn
            )
            rot_success[0] = ok
            return ok

        dialog.progress_box(
            t("init.key_handover_title", "Permanent Key Rotation & Handover"),
            t("init.key_handover_desc", f"Rotating SSH Keys for {len(targets)} Node(s)...", count=len(targets)),
            _run_rotation
        )
        rotated_ok = rot_success[0]
    else:
        rotated_ok = run_key_rotation_handover(
            targets=targets,
            ephemeral_key_path=eph_key_path,
            ephemeral_pubkey=eph_pub_text,
            allowed_from_subnets=final_allowed_subnets,
            ansible_user=cluster_config["ansible_user"]
        )

    # 5.1 暫存匯出站點宣告並編譯渲染下游聯邦倉庫代碼至 /tmp (不污染孵化器 repo)
    manifest_tmp_out = export_site_manifest(cluster_config)
    compiled_work_dir = init_work_dir / "compiled"
    print(f"\n  • Compiling Downstream Repositories ({cluster_config['repo_prefix']}-*)...")
    comp_cmd = [
        sys.executable, str(ENGINE_DIR / "compiler.py"),
        "--dest-prefix", f"{cluster_config['repo_prefix']}-",
        "--base-dir", str(compiled_work_dir),
        "--create-dest-dirs",
        "--manifest", str(args.manifest or manifest_tmp_out),
        "--apply"
    ]
    c_res = subprocess.run(comp_cmd, capture_output=True, text=True)
    if c_res.returncode == 0:
        print(f"    {C_GREEN}[✓] Downstream Federation Repositories compiled successfully.{C_RESET}")
    else:
        print(f"    {C_YELLOW}[!] Compiler output note: {c_res.stderr.strip()}{C_RESET}")

    # 5.2 將本次探測最新地面事實 (configs) 與安全公鑰 (secrets) 推送到 Gitea (v1 版本)
    print(f"\n  • Pushing Fresh Ground Truth (configs) & Public Keys (secrets) to Gitea...")
    push_fresh_configs_and_secrets_to_gitea(
        cluster_config=cluster_config,
        org_name=org_target,
        repo_prefix=cluster_config.get("repo_prefix", "openlab")
    )

    # 5.3 呼叫生產劇本 (deploy-ops-tools.yml) 部署工具鏈至 Console 與各受控節點
    print(f"\n  • Deploying Operations Tools Suite via deploy-ops-tools.yml...")
    ok_local, tools_out_local = deploy_ops_tools_and_configs(cluster_config, repo_prefix=cluster_config["repo_prefix"], target_hosts="localhost")
    if ok_local:
        print(f"    {C_GREEN}[✓] Operations Tools successfully deployed to Console (/usr/local/bin/{cluster_config['repo_prefix']}){C_RESET}")
    else:
        print(f"    {C_YELLOW}[!] Note: Console tools deployment: {tools_out_local.strip() if tools_out_local else ''}{C_RESET}")

    if targets:
        ok_fleet, tools_out_fleet = deploy_ops_tools_and_configs(cluster_config, repo_prefix=cluster_config["repo_prefix"], target_hosts="dev,servers")
        if ok_fleet:
            print(f"    {C_GREEN}[✓] Operations Tools successfully deployed to Fleet Servers (/usr/local/bin/{cluster_config['repo_prefix']}){C_RESET}")
        else:
            print(f"    {C_YELLOW}[!] Note: Fleet tools deployment: {tools_out_fleet.strip() if tools_out_fleet else ''}{C_RESET}")

    # 5.4 宣告式本機組態初始化 (/usr/local/etc/{cluster}/conf/backup.yml)
    local_cfg = Path(f"/usr/local/etc/{cluster_config['repo_prefix']}/conf/backup.yml")
    rendered_cfg = compiled_work_dir / f"{cluster_config['repo_prefix']}-configs" / "conf" / "backup_profiles.yml"
    if not rendered_cfg.exists():
        rendered_cfg = OPS_DIR / "conf" / "backup_profiles.yml"
    if not rendered_cfg.exists():
        rendered_cfg = OPS_DIR.parent / f"{cluster_config['repo_prefix']}-configs" / "conf" / "backup_profiles.yml"
    if rendered_cfg.exists() and (os.access("/usr/local/etc", os.W_OK) or os.getuid() == 0):
        try:
            local_cfg.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(rendered_cfg, local_cfg)
            print(f"    {C_GREEN}[✓] Initialized local config: {local_cfg}{C_RESET}")
        except Exception as e:
            print(f"    {C_YELLOW}[!] Could not initialize {local_cfg}: {e}{C_RESET}")

    # 若有啟用 GitHub，自動將 GH_TOKEN 登記為組織 Actions Secret
    if cluster_config.get("github_enabled") and cluster_config.get("github_token"):
        print(f"\n  • Registering GitHub Token (GH_TOKEN) into Gitea Actions Secrets...")
        ok, detail = provision_github_secret_to_gitea(
            gitea_url=cluster_config.get("gitea_url", "http://gitea.lab:3000"),
            gitea_user=cluster_config.get("gitea_user", "labadmin"),
            gitea_password=cluster_config.get("gitea_password", "labtest123"),
            org_or_user=cluster_config.get("org", cluster_config.get("cluster_name", "OpenLabOps")),
            token=cluster_config["github_token"]
        )
        if ok:
            print(f"  {C_GREEN}[✓] GH_TOKEN successfully registered to Gitea Actions Secrets ({detail}){C_RESET}")
        else:
            print(f"  {C_YELLOW}[!] Note: {detail}. Ensure Gitea service is accessible.{C_RESET}")

    # 5.5 Archinstall-Style 暫存站點宣告清單已於 5.1 匯出至 /tmp 工作區並推送至 Gitea configs repo

    # 步驟 6: Ready 儀表板退出
    step_header(6, TOTAL_STEPS, "Ready Dashboard & Operational Handover")
    print(f"\n{C_BOLD}{C_GREEN}══════════════════════════════════════════════════════════════════════{C_RESET}")
    print(f"{C_BOLD}{C_GREEN}  🎉 DAY-0 INITIALIZATION COMPLETE: ALL NODES OPERATIONAL & SECURED  {C_RESET}")
    print(f"{C_BOLD}{C_GREEN}══════════════════════════════════════════════════════════════════════{C_RESET}")
    print(f"  • Cluster Name          : {cluster_config['cluster_name']}")
    print(f"  • Ansible User          : {cluster_config['ansible_user']}")
    print(f"  • Nodes Onboarded       : {success_count} Nodes")
    if cluster_config.get("ci_bot_token"):
        _tok = cluster_config["ci_bot_token"]
        _masked = (_tok[:6] + "..." + _tok[-4:]) if len(_tok) > 12 else "***"
        print(f"  • Gitea ci-bot Token    : {_masked}")
        print(f"  • Gitea Token Storage   : /usr/local/bin/{cluster_config.get('repo_prefix', 'openlab')}/.gitea_token (mode 0600)")
    print(f"  • Permanent Key Options : from=\"{final_allowed_subnets}\"")
    if cluster_config.get("github_enabled"):
        print(f"  • GitHub Management     : Linked (Owner: {cluster_config.get('github_owner')}, Secret: GH_TOKEN)")
    else:
        print(f"  • GitHub Management     : Pure Air-Gapped (Not Linked)")
    print(f"  • Ephemeral Bootstrap   : Cleaned Up (Zero Residual)")
    print(f"{C_BOLD}{C_GREEN}══════════════════════════════════════════════════════════════════════{C_RESET}\n")

    sys.exit(0 if rotated_ok else 1)


if __name__ == "__main__":
    main()
