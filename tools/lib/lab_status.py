#!/usr/bin/env python3
"""
OpenLabOps Cluster Status Dashboard (lab-status)
零快取、即時並行活體探測 (Zero-Cache Real-Time Telemetry Dashboard)
匯總展示：
1. 工具鏈自身狀態 (版本、軟連結完整性、Gitea Token 權限)
2. SSH 金鑰對齊狀態 (本地 ~/.ssh 存活監控、Gitea/GitHub 認證探測)
3. 全網各主機活體 authorized_keys 零信任深度安全稽核 (合法 / 舊版殘留 / 帳號越權 / 非法後門)
4. 全網各節點即時套件與系統更新現況 (各主機待更新數量與套件摘要)
"""

import logging
import os
import sys
import json
import stat
import glob
import time
import socket
import argparse
import subprocess
import concurrent.futures
import re
import unicodedata
from datetime import datetime
from pathlib import Path

LIB_DIR = os.path.abspath(os.path.dirname(os.path.realpath(__file__)))
if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)

from core.ui_theme import ui_header, ui_kv, ui_divider, ui_info, ui_success, ui_warn, ui_error
from core.version import get_local_version, get_remote_version, compare_versions, print_version
from core.gitea_api import load_gitea_token, GITEA_URL, REPO_OWNER, fetch_repo_raw, list_repo_contents
from core.config import get_path, get_managed_keys, get_repo_name, is_openlab, TOOLS_ROOT
from core.live_probe import probe_all_cluster_nodes, probe_single_node, get_live_cluster_targets, fast_tcp_alive_check
from core.i18n import t, get_locale

SSH_DIR = get_path("ssh_dir", os.path.expanduser("~/.ssh"))
dev_secrets = TOOLS_ROOT.parent / "openlab-secrets" / "ssh-key"
SECRETS_DIR = str(dev_secrets) if dev_secrets.exists() else ""
SYSTEM_BIN_DIR = get_path("system_bin_dir", "/usr/local/bin")
OPENLAB_DIR = get_path("openlab_dir", "/usr/local/bin/openlab")

EXPECTED_SYMLINKS = [
    "lab-tools",
    "lab-status",
    "lab-node",
    "lab-config",
    "lab-setup",
    "lab-ssh",
    "lab-info",
    "lab-backup",
    "lab-boot-sync",
    "lab-upgrade",
    "lab-git-watch",
    "lab-man",
    "sync-ops-tools",
    "sync-ssh-config",
    "sync-ssh-keys",
    "generate-host-ssh-key",
    "revoke-host-ssh-key",
    "render-node-doc",
]

_raw_keys = get_managed_keys()
MANAGED_KEYS = [
    (k["name"], k["type"], k["desc"]) for k in _raw_keys
] if _raw_keys and isinstance(_raw_keys[0], dict) else _raw_keys

from core.status_core import (
    ANSI_REGEX,
    CARD_WIDTH,
    collect_git_watch_summary,
    pad_cjk,
    truncate_cjk,
    visible_len,
)


def get_key_meta(key_path: str) -> tuple:
    """
    透過 ssh-keygen 獲取金鑰指紋、Comment 與演算法類型。
    若為私鑰 (*.key)，優先以 ssh-keygen -yf 直接自私鑰推導公鑰再計算指紋，
    避免 OpenSSH 自動讀取同目錄下殘留之舊版 .key.pub 檔案。
    """
    if not os.path.exists(key_path):
        return "", "", ""
    try:
        if not key_path.endswith(".pub"):
            pub_res = subprocess.run(
                ["ssh-keygen", "-yf", key_path],
                capture_output=True, text=True, check=True
            )
            res = subprocess.run(
                ["ssh-keygen", "-lf", "-"],
                input=pub_res.stdout, capture_output=True, text=True, check=True
            )
        else:
            res = subprocess.run(
                ["ssh-keygen", "-lf", key_path],
                capture_output=True, text=True, check=True
            )
        parts = res.stdout.strip().split()
        if len(parts) >= 2:
            fp = parts[1]
            ktype = parts[-1].strip("()") if parts[-1].startswith("(") else "unknown"
            comment = " ".join(parts[2:-1]) if len(parts) > 3 else ""
            if comment == "no comment":
                comment = ""
            return fp, comment, ktype
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/lab_status.py", 111, _exc)
    return "", "", ""


def parse_key_age_from_comment(comment: str, key_path: str = "") -> dict:
    """
    從金鑰 Comment 標籤解析輪換時間 (格式如 openlab-YYYYMMDDHHMM) 或利用檔案 mtime
    回傳：存活天數、格式化字串、狀態標籤 (良好/建議輪換/緊急)
    """
    now = datetime.now()
    m = re.search(r'(\d{12})$', comment)
    created_dt = None

    if m:
        try:
            created_dt = datetime.strptime(m.group(1), "%Y%m%d%H%M")
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/lab_status.py", 128, _exc)

    if not created_dt and key_path and os.path.exists(key_path):
        try:
            mtime = os.path.getmtime(key_path)
            created_dt = datetime.fromtimestamp(mtime)
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/lab_status.py", 135, _exc)

    if not created_dt:
        return {
            "days": -1,
            "created_str": "未知",
            "age_str": "未知",
            "status": "UNKNOWN",
            "desc": "無時間戳記",
            "badge": "\033[90m● 未知\033[0m"
        }

    diff = now - created_dt
    days = diff.days
    hours = diff.seconds // 3600

    if days > 0:
        age_str = f"{days}d"
    else:
        age_str = f"{hours}h"

    if days > 90:
        status = "CRITICAL"
        desc = "過期建議輪換"
        badge = f"\033[31m▲ {age_str} (逾90天)\033[0m"
    elif days > 60:
        status = "WARNING"
        desc = "即將到期"
        badge = f"\033[33m▲ {age_str} (逾60天)\033[0m"
    else:
        status = "HEALTHY"
        desc = "良好"
        badge = f"\033[32m● {age_str} (良好)\033[0m"

    return {
        "days": days,
        "created_str": created_dt.strftime("%Y-%m-%d %H:%M"),
        "age_str": age_str,
        "status": status,
        "desc": desc,
        "badge": badge
    }


def check_tools_health(quick: bool = False) -> dict:
    """檢查本地版本、遠端版本比對、系統軟連結與 Token 狀態"""
    local_ver = get_local_version()
    remote_ver = "離線" if quick else (get_remote_version() or "未知")
    if remote_ver in ("離線", "未知"):
        status_desc = ""
    else:
        cmp = compare_versions(local_ver, remote_ver)
        status_desc = "● 最新" if cmp >= 0 else f"\033[33m▲ 建議更新至 v{remote_ver}\033[0m"

    # 檢查 /usr/local/bin 軟連結完整度
    missing_links = []
    broken_links = []
    total_expected = len(EXPECTED_SYMLINKS)

    for cmd in EXPECTED_SYMLINKS:
        link_path = os.path.join(SYSTEM_BIN_DIR, cmd)
        if not os.path.lexists(link_path):
            missing_links.append(cmd)
        elif not os.path.exists(link_path):
            broken_links.append(cmd)

    ok_links_count = total_expected - len(missing_links) - len(broken_links)

    # 檢查 Gitea Token 狀態與權限
    token_val = load_gitea_token()
    token_status = "未設置"
    from core.config import get_token_file
    token_file = get_token_file()
    if os.path.exists(token_file):
        mode = stat.S_IMODE(os.stat(token_file).st_mode)
        if mode == 0o600:
            token_status = f"0600 安全隔離 ({os.path.basename(token_file)})"
        else:
            token_status = f"\033[33m權限非 0600 ({oct(mode)})\033[0m"
    elif token_val:
        token_status = "環境變數/記憶體載入"

    return {
        "local_version": local_ver,
        "remote_version": remote_ver,
        "version_status": status_desc,
        "total_links": total_expected,
        "ok_links": ok_links_count,
        "missing_links": missing_links,
        "broken_links": broken_links,
        "token_status": token_status,
        "token_loaded": bool(token_val),
    }


def check_ssh_keys_alignment(quick: bool = False) -> dict:
    """檢查本地受控私鑰 (~/.ssh/*.key) 權限、Comment 存活期與連通性"""
    keys_report = []

    for key_file, expected_type, desc in MANAGED_KEYS:
        local_path = os.path.join(SSH_DIR, key_file)
        local_exists = os.path.exists(local_path)
        local_fp, local_comment, local_ktype = get_key_meta(local_path) if local_exists else ("", "", "")

        # 與對應公鑰 (.pub) 進行指紋交叉比對，優先比對本地 secrets 倉庫，其次本機 .pub
        pub_name = key_file[:-4] + ".pub" if key_file.endswith(".key") else f"{key_file}.pub"
        pub_candidates = []
        if SECRETS_DIR and os.path.exists(os.path.join(SECRETS_DIR, pub_name)):
            pub_candidates.append(os.path.join(SECRETS_DIR, pub_name))
        local_pub_path = os.path.join(SSH_DIR, pub_name)
        if os.path.exists(local_pub_path):
            pub_candidates.append(local_pub_path)

        pub_fp, pub_comment = "", ""
        for pc in pub_candidates:
            pfp, pcmt, _ = get_key_meta(pc)
            if pfp:
                pub_fp, pub_comment = pfp, pcmt
                break

        aligned = bool(local_exists and (not pub_fp or local_fp == pub_fp))
        if aligned and pub_comment:
            local_comment = pub_comment

        perm_ok = False
        perm_str = ""
        if local_exists:
            mode = stat.S_IMODE(os.stat(local_path).st_mode)
            perm_str = oct(mode)
            perm_ok = (mode == 0o600)

        ktype = local_ktype or expected_type
        comment = local_comment or "(無 Comment)"
        age_info = parse_key_age_from_comment(comment, local_path)

        keys_report.append({
            "key_name": key_file,
            "type": ktype,
            "desc": desc,
            "comment": comment,
            "age_info": age_info,
            "local_exists": local_exists,
            "local_fp": local_fp,
            "perm_str": perm_str,
            "perm_ok": perm_ok,
            "aligned": aligned,
        })

    auth_probes = {}
    if not quick:
        git_key = os.path.join(SSH_DIR, "git.key")
        if os.path.exists(git_key):
            def probe_git_auth(target_host: str, expected_match: str) -> bool:
                try:
                    res = subprocess.run(
                        ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=3",
                         "-o", "StrictHostKeyChecking=accept-new",
                         "-i", git_key, "-T", target_host],
                        capture_output=True, text=True, timeout=5
                    )
                    out = res.stdout + res.stderr
                    return (expected_match in out if expected_match else False) or "successfully authenticated" in out
                except Exception:
                    return False

            import urllib.parse
            git_host = urllib.parse.urlparse(GITEA_URL).hostname or "gitea.lab"
            admin_user = os.environ.get("ADMIN_USER", "labadmin")

            from core.config import get_manifest_value
            github_enabled = bool(
                os.environ.get("ENABLE_GITHUB_PROBE") == "1"
                or get_manifest_value("git_platform", "github_mirror") in ("true", "True", "1")
            )

            with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
                future_gitea = executor.submit(probe_git_auth, f"git@{git_host}", admin_user)
                future_github = executor.submit(probe_git_auth, "git@github.com", "") if github_enabled else None
                auth_probes["gitea"] = future_gitea.result()
                if future_github is not None:
                    auth_probes["github"] = future_github.result()

    return {
        "keys": keys_report,
        "auth_probes": auth_probes,
    }


def reconcile_keys_with_live_authorized_keys(keys_data: dict, live_nodes_map: dict) -> dict:
    """
    以全網節點活體 authorized_keys 與 Git SSH 探測結果為準，
    交叉驗證本機受控私鑰是否真正與伺服器端對齊 (非僅比對本機 .pub)。
    """
    if not keys_data or not live_nodes_map:
        return keys_data

    online_fps = set()
    ansible_account_fps = set()
    kvm_fps = set()
    for _, node_res in live_nodes_map.items():
        if node_res.get("status") != "ONLINE":
            continue
        for k in node_res.get("keys", []):
            fp = k.get("fingerprint", "")
            if not fp:
                continue
            online_fps.add(fp)
            acc = k.get("account", "")
            if acc in ("lab", "ansible"):
                ansible_account_fps.add(fp)
            if node_res.get("package_manager") == "esxcli" or "kvm" in str(node_res.get("os", "")).lower():
                kvm_fps.add(fp)

    auth_probes = keys_data.get("auth_probes", {})
    for k_item in keys_data.get("keys", []):
        if not k_item.get("local_exists") or not k_item.get("local_fp"):
            continue
        kname = k_item.get("key_name", "")
        lfp = k_item["local_fp"]
        if kname in ("git.key", "git.key"):
            if "gitea" in auth_probes:
                k_item["aligned"] = bool(auth_probes["gitea"])
        elif kname == "ansible.key":
            if kvm_fps:
                k_item["aligned"] = (lfp in kvm_fps)
        elif kname in ("ansible.key", "ansible.key"):
            if ansible_account_fps:
                k_item["aligned"] = (lfp in ansible_account_fps)
        elif kname in ("id_user.key", "id_user.key"):
            if online_fps:
                k_item["aligned"] = (lfp in online_fps)

    return keys_data


def load_ssot_secrets_keys() -> dict:
    """自本地 ~/.ssh/ 與 Gitea API 載入所有受控公鑰資訊 (SSOT)"""
    ssot_keys = {}
    pub_files = []

    # 1. 若本地已有 openlab-secrets 倉庫，優先作為 SSOT 基準
    if SECRETS_DIR and os.path.exists(SECRETS_DIR):
        pub_files.extend(glob.glob(os.path.join(SECRETS_DIR, "*.pub")))

    # 2. 補充本機 ~/.ssh/*.pub
    local_pubs = glob.glob(os.path.join(SSH_DIR, "*.pub"))
    pub_files.extend(local_pubs)

    pub_files = list(dict.fromkeys(pub_files))

    KEY_POLICY = {
        "ansible.key": {"role": "Ansible 自動化 Master Key", "allowed_accounts": ["ansible", "lab"]},
        "id_user.key": {"role": "管理 Master Key", "allowed_accounts": ["root", "admin", "labadmin", "opc"]},
        "git.key": {"role": "版控認證金鑰", "allowed_accounts": ["git"]},
    }
    if not is_openlab():
        KEY_POLICY.update({
            "ansible.key": {"role": "Ansible 自動化 Master Key", "allowed_accounts": ["lab"]},
            "id_user.key": {"role": "萬能管理 Master Key", "allowed_accounts": ["labadmin", "root", "opc"]},
            
            "gateway.key": {"role": "Gateway 專用金鑰", "allowed_accounts": ["labadmin", "root"]},
            "git.key": {"role": "版控認證金鑰", "allowed_accounts": ["git", "labadmin"]},
        })

    for pf in pub_files:
        kname = os.path.basename(pf).replace(".pub", ".key")
        fp, comment, ktype = get_key_meta(pf)
        if not fp:
            continue

        b64 = ""
        try:
            with open(pf, "r", encoding="utf-8") as f:
                parts = f.read().strip().split()
                if len(parts) >= 2:
                    b64 = parts[1]
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/lab_status.py", 412, _exc)

        policy = KEY_POLICY.get(kname, {"role": "受控公鑰", "allowed_accounts": ["labadmin", "root", "opc"]})
        ssot_keys[fp] = {
            "key_name": kname,
            "pub_file": os.path.basename(pf),
            "fingerprint": fp,
            "b64": b64,
            "comment": comment,
            "key_type": ktype,
            "role": policy["role"],
            "allowed_accounts": policy["allowed_accounts"],
        }
    return ssot_keys


def audit_node_authorized_keys(ssot_keys: dict, live_nodes_map: dict = None) -> dict:
    """全網伺服器各帳號 authorized_keys 活體授權與非法金鑰安全稽核"""
    records = []
    summary = {
        "total_nodes": 0,
        "total_keys": 0,
        "authorized_count": 0,
        "residual_count": 0,
        "rogue_count": 0,
        "policy_violation_count": 0,
        "has_rogue_keys": False,
    }

    if not live_nodes_map:
        return {"records": records, "summary": summary}

    for hname, node_info in live_nodes_map.items():
        auth_keys = node_info.get("keys", [])
        if not auth_keys and node_info.get("status") != "ONLINE":
            continue

        summary["total_nodes"] += 1

        for entry in auth_keys:
            summary["total_keys"] += 1
            account = entry.get("account", "unknown")
            ktype = entry.get("key_type", "unknown")
            fp = entry.get("fingerprint", "")
            comment = entry.get("comment", "")
            options = entry.get("options", "")
            b64 = entry.get("b64", "")

            # 比對 SSOT 金鑰 (優先指紋比對，其次 base64 比對)
            matched_ssot = ssot_keys.get(fp)
            if not matched_ssot and b64:
                for s_fp, s_info in ssot_keys.items():
                    if s_info.get("b64") and s_info["b64"] == b64:
                        matched_ssot = s_info
                        break

            if matched_ssot:
                key_id = matched_ssot["key_name"]
                if account in matched_ssot["allowed_accounts"]:
                    status = "AUTHORIZED"
                    desc = "合法最新"
                    badge = "\033[32m● AUTHORIZED (最新)\033[0m"
                    summary["authorized_count"] += 1
                else:
                    status = "POLICY_VIOLATION"
                    desc = f"帳號越權 (非 {','.join(matched_ssot['allowed_accounts'])})"
                    badge = f"\033[33m▲ POLICY ({desc})\033[0m"
                    summary["policy_violation_count"] += 1
            else:
                # 安全原則：絕不憑未受信任之 comment 字串將未知公鑰降級為 RESIDUAL（避免偽造 comment 繞過 ROGUE 告警）
                # 僅在具備 from="..." 來源 IP 限制且 comment 吻合輪換格式時，附加「疑似輪換殘留」視覺提示，不改變 ROGUE 判定。
                key_id = "未知金鑰"
                status = "ROGUE"
                has_ip_limit = bool(options and 'from="' in options)
                looks_like_rotation = bool(
                    comment
                    and re.match(r"^(openlab|storage|lab|ansible|kvm)-(rotation|\d{12})\b", comment.strip())
                )
                if has_ip_limit and looks_like_rotation:
                    desc = "非法未受控 (疑似輪換殘留)"
                    badge = "\033[33m▲ ROGUE (疑似輪換殘留)\033[0m"
                else:
                    desc = "非法未受控"
                    badge = "\033[31m✖ ROGUE (非法未受控)\033[0m"
                summary["rogue_count"] += 1
                summary["has_rogue_keys"] = True

            records.append({
                "hostname": hname,
                "account": account,
                "key_id": key_id,
                "key_type": ktype,
                "comment": comment,
                "options": options or "(無 IP 限制)",
                "fingerprint": fp,
                "status": status,
                "desc": desc,
                "badge": badge,
            })

    return {
        "records": records,
        "summary": summary,
    }


def _classify_node_group(target: dict, os_val: str, pkg_mgr: str) -> str:
    """依節點角色與系統類型歸類為顯示分組 (workstation / gateway / server / appliance)"""
    role = str(target.get("role", "") or "").lower()
    os_lower = str(os_val or "").lower()
    mgr_lower = str(pkg_mgr or "").lower()
    if role in ("dev", "desktop") or target.get("is_local"):
        return "workstation"
    if target.get("is_bsd") or "bsd" in os_lower or mgr_lower in ("pkg", "fbsd-base") or "network" in os_lower:
        return "gateway"
    if target.get("is_kvm") or target.get("is_storage") or role in ("hypervisor", "storage") or mgr_lower in ("esxcli", "firmware"):
        return "appliance"
    return "server"


def _node_group_defs() -> list:
    """回傳節點分組順序與多語系標題定義"""
    return [
        ("workstation", t("status.group_workstation", "控制台與端點 (Workstations)")),
        ("gateway", t("status.group_gateway", "閘道與網路 (Gateways & Network)")),
        ("server", t("status.group_server", "伺服器節點 (Servers)")),
        ("appliance", t("status.group_appliance", "儲存與虛擬化 (Storage & Hypervisors)")),
    ]


def check_nodes_and_packages(live_nodes_map: dict = None) -> dict:
    """彙總伺服器節點即時探測狀態與套件更新現況"""
    nodes_report = []
    if not live_nodes_map:
        return {"nodes": []}

    for target in get_live_cluster_targets():
        hname = target["name"]
        d = live_nodes_map.get(hname, {})
        os_val = d.get("os", target.get("os", "Linux"))
        status = d.get("status", "ONLINE")
        if "bsd" in os_val.lower() and status == "ONLINE":
            grp = _classify_node_group(target, os_val, "pkg")
            nodes_report.append({
                "hostname": hname,
                "os": os_val,
                "package_manager": "pkg",
                "group": grp,
                "status": status,
                "upg_count": d.get("upg_count", 0),
                "upg_samples": d.get("upg_samples", []),
                "reboot_required": False,
                "reboot_reason": "",
                "elapsed": d.get("elapsed", 0.0),
            })
            fu_cnt = d.get("fu_count", 0)
            fu_smp = d.get("fu_sample", "")
            nodes_report.append({
                "hostname": f"{hname}(base)",
                "os": os_val,
                "package_manager": "fbsd-base",
                "group": grp,
                "status": status,
                "upg_count": fu_cnt,
                "upg_samples": [fu_smp] if fu_smp else [],
                "reboot_required": d.get("reboot_required", False),
                "reboot_reason": d.get("reboot_reason", ""),
                "elapsed": 0.0,
            })
        else:
            pkg_mgr = d.get("package_manager") or target.get("mgr", "generic")
            err_type = d.get("debug_info", {}).get("error_type", "")
            nodes_report.append({
                "hostname": hname,
                "os": os_val,
                "package_manager": pkg_mgr,
                "group": _classify_node_group(target, os_val, pkg_mgr),
                "status": status,
                "error_type": err_type,
                "upg_count": d.get("upg_count", 0),
                "upg_samples": d.get("upg_samples", []),
                "reboot_required": d.get("reboot_required", False),
                "reboot_reason": d.get("reboot_reason", ""),
                "elapsed": d.get("elapsed", 0.0),
            })

    return {"nodes": nodes_report}


def collect_sync_drift_warnings(live_nodes_map: dict) -> dict:
    """比對各線上標準節點之 last_synced_commit 與 .gitea_token 指紋是否落後"""
    import hashlib
    if not live_nodes_map:
        return {"ssh_drift": [], "token_drift": [], "expected_commit": "", "expected_token_sha": ""}

    prefix = "openlab" if is_openlab() else "openlab"
    expected_commit = ""
    try:
        from lab_boot_sync import get_remote_ssh_keys_commit
        expected_commit = get_remote_ssh_keys_commit() or ""
    except (ImportError, OSError) as e:
        sys.stderr.write(f"Warning: Failed to fetch remote ssh-key commit: {e}\n")
        expected_commit = ""

    expected_token_sha = ""
    try:
        raw_status = fetch_repo_raw(f"{prefix}-secrets", "token-sync/status.json")
        if raw_status:
            st_data = json.loads(raw_status)
            expected_token_sha = st_data.get("current_token_sha", "")
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/lab_status.py", 623, _exc)
    if not expected_token_sha:
        try:
            tok = load_gitea_token()
            if tok:
                expected_token_sha = hashlib.sha256(tok.encode("utf-8")).hexdigest()[:12]
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/lab_status.py", 630, _exc)

    ssh_drift = []
    token_drift = []
    for target in get_live_cluster_targets():
        hname = target["name"]
        d = live_nodes_map.get(hname, {})
        if d.get("status") != "ONLINE":
            continue
        mgr = (d.get("package_manager") or target.get("mgr", "")).lower()
        os_val = (d.get("os") or target.get("os", "")).lower()
        if mgr == "esxcli" or "kvm" in os_val or "storage" in os_val:
            continue

        node_commit = d.get("synced_commit", "")
        if expected_commit and node_commit != expected_commit:
            ssh_drift.append({"hostname": hname, "local": node_commit[:8] if node_commit else "NONE", "expected": expected_commit[:8]})

        node_tok = d.get("token_sha", "")
        if expected_token_sha and node_tok != expected_token_sha:
            token_drift.append({"hostname": hname, "local": node_tok or "NONE", "expected": expected_token_sha})

    return {
        "ssh_drift": ssh_drift,
        "token_drift": token_drift,
        "expected_commit": expected_commit,
        "expected_token_sha": expected_token_sha,
    }




from status_ui import (
    render_authorized_keys_audit,
    render_dashboard,
    render_dashboard_borderless,
    render_debug_diagnostics,
    render_git_watch_section,
    render_sync_drift_section,
)


def main():
    parser = argparse.ArgumentParser(description="OpenLabOps Cluster Status Dashboard (lab-status)")
    parser.add_argument("-v", "--version", action="store_true", help="顯示工具版本號")
    parser.add_argument("-q", "--quick", action="store_true", help="快速模式 (僅探測本機，略過全網遠端節點)")
    parser.add_argument("-k", "--keys-only", action="store_true", help="僅顯示受控私鑰狀態與存活監控")
    parser.add_argument("-a", "--audit-keys", action="store_true", help="深入稽核全網各節點帳號 authorized_keys，揪出非受控或非法後門金鑰")
    parser.add_argument("-n", "--nodes-only", action="store_true", help="僅顯示伺服器節點與套件狀態")
    parser.add_argument("-d", "--debug", action="store_true", help="顯示各節點連線探測詳細診斷日誌 (STDERR、Exit Code、執行指令)")
    parser.add_argument("-p", "--probe", metavar="HOST", help="單獨測試與探測指定節點 (例如 --probe gateway)")
    parser.add_argument("-b", "--box", action="store_true", help="使用彩色卡片外框模式 (Box Cards UI)")
    parser.add_argument("-t", "--table", "--plain", action="store_true", help="無外框極簡表格輸出模式 (預設)")
    parser.add_argument("--json", action="store_true", help="以結構化 JSON 輸出")
    parser.add_argument("--non-interactive", action="store_true", help="非互動模式 (與其他 L2 CLI 合約對齊)")

    args = parser.parse_args()

    if args.version:
        print_version("OpenLabOps Cluster Status Dashboard (lab-status)")
        return

    if args.probe:
        from core.live_probe import probe_single_node_by_name
        ui_header(f"節點單獨測試與探針診斷: {args.probe}")
        res = probe_single_node_by_name(args.probe, debug=True)
        render_debug_diagnostics({args.probe: res})
        print("\n\033[1m探測數據原始 JSON:\033[0m")
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    use_live_tty = (
        sys.stdout.isatty()
        and not args.json
        and not args.quick
        and not args.keys_only
        and not args.audit_keys
        and not args.nodes_only
        and not args.debug
    )

    prev_lines = [0]
    render_lock = None
    _render_frame = None

    if use_live_tty:
        import io
        import shutil
        import threading
        from contextlib import redirect_stdout

        render_lock = threading.Lock()

        def _render_frame(t_data, k_data, n_data, a_data, elapsed_val: float, g_data):
            buf = io.StringIO()
            with redirect_stdout(buf):
                render_dashboard(t_data, k_data, n_data, a_data, elapsed_val, borderless=not args.box, git_data=g_data)
            frame = buf.getvalue()
            line_cnt = frame.count("\n")
            term_rows = shutil.get_terminal_size((120, 40)).lines
            if prev_lines[0] > 0:
                if prev_lines[0] < term_rows:
                    sys.stdout.write(f"\033[{prev_lines[0]}A\r\033[J")
                else:
                    return
            sys.stdout.write(frame)
            sys.stdout.flush()
            prev_lines[0] = line_cnt

        # 1. 按下 Enter 後立即繪製儀表板骨架 (< 0.05s)，不等待遠端 API / Runner
        init_tools = check_tools_health(quick=True)
        init_keys = check_ssh_keys_alignment(quick=True)
        init_nodes = {"nodes": [{"hostname": "載入中...", "os": "正在同步節點清冊", "package_manager": "-", "group": "server", "status": "PENDING", "upg_count": 0, "upg_samples": [], "reboot_required": False}]}
        init_audit = {"records": [], "summary": {"total_nodes": 0, "total_keys": 0, "authorized_count": 0, "residual_count": 0, "rogue_count": 0, "has_rogue_keys": False}}
        _render_frame(init_tools, init_keys, init_nodes, init_audit, 0.0, {"repos": [], "issues": []})

    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=4) as pool:
        f_tools = pool.submit(check_tools_health, quick=args.quick)
        f_keys = pool.submit(check_ssh_keys_alignment, quick=args.quick)
        f_ssot = pool.submit(load_ssot_secrets_keys)
        f_targets = None if args.keys_only else pool.submit(get_live_cluster_targets)

        tools_data = f_tools.result()
        keys_data = f_keys.result()
        ssot_keys = f_ssot.result()
        targets = f_targets.result() if f_targets else []

    probe_elapsed = 0.0
    if args.keys_only:
        live_nodes_map = {}
    elif args.quick:
        if targets:
            local_target = next((t for t in targets if t.get("is_local")), targets[0])
            local_res = probe_single_node(local_target, debug=args.debug)
            live_nodes_map = {local_target["name"]: local_res}
        else:
            live_nodes_map = {}
    else:
        if use_live_tty:
            alive_map = fast_tcp_alive_check(targets)
            live_nodes_map = {}
            for t_item in targets:
                t_name = t_item["name"]
                is_up = alive_map.get(t_name, False)
                live_nodes_map[t_name] = {
                    "hostname": t_name,
                    "os": t_item.get("os", "Linux"),
                    "package_manager": t_item.get("mgr", "generic"),
                    "status": "PENDING" if is_up else "OFFLINE",
                    "keys": [],
                    "upg_count": 0,
                    "upg_samples": [],
                    "reboot_required": False,
                    "reboot_reason": "",
                    "git_repos": [],
                    "elapsed": 0.0,
                    "debug_info": {},
                }

            def _refresh_now(elapsed_val: float):
                reconcile_keys_with_live_authorized_keys(keys_data, live_nodes_map)
                n_data = check_nodes_and_packages(live_nodes_map)
                a_data = audit_node_authorized_keys(ssot_keys, live_nodes_map)
                g_data = collect_git_watch_summary(live_nodes_map)
                _render_frame(tools_data, keys_data, n_data, a_data, elapsed_val, g_data)

            # 2. 立即更新各節點 TCP 連線狀況
            _refresh_now(0.0)

            def _on_done(res_item: dict):
                with render_lock:
                    live_nodes_map[res_item["hostname"]] = res_item
                    _refresh_now(0.0)

            # 3. 並行探測並在每台完成時即時刷新 pkg 狀態
            live_nodes_map, probe_elapsed = probe_all_cluster_nodes(debug=args.debug, on_node_done=_on_done)
            with render_lock:
                import shutil
                term_rows = shutil.get_terminal_size((120, 40)).lines
                if prev_lines[0] > 0 and prev_lines[0] < term_rows:
                    sys.stdout.write(f"\033[{prev_lines[0]}A\r\033[J")
                elif prev_lines[0] >= term_rows:
                    sys.stdout.write("\n")
                sys.stdout.flush()
                reconcile_keys_with_live_authorized_keys(keys_data, live_nodes_map)
                n_data = check_nodes_and_packages(live_nodes_map)
                a_data = audit_node_authorized_keys(ssot_keys, live_nodes_map)
                g_data = collect_git_watch_summary(live_nodes_map)
                render_dashboard(tools_data, keys_data, n_data, a_data, probe_elapsed, borderless=not args.box, git_data=g_data)
            return
        else:
            if not args.json:
                print(f"\033[36m[INFO]\033[0m 正在並行探測 {len(targets)} 台節點活體狀態...", flush=True)
            live_nodes_map, probe_elapsed = probe_all_cluster_nodes(debug=args.debug)

    reconcile_keys_with_live_authorized_keys(keys_data, live_nodes_map)
    nodes_data = check_nodes_and_packages(live_nodes_map)
    audit_data = audit_node_authorized_keys(ssot_keys, live_nodes_map)
    git_data = collect_git_watch_summary(live_nodes_map)
    drift_data = collect_sync_drift_warnings(live_nodes_map)

    if args.json:
        result = {
            "timestamp": datetime.now().isoformat(),
            "probe_elapsed_seconds": probe_elapsed,
            "tools": tools_data,
            "ssh_keys": keys_data,
            "authorized_keys_audit": audit_data,
            "nodes": nodes_data,
            "git_watch": git_data,
            "sync_drift": drift_data,
        }
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return

    if args.audit_keys:
        render_authorized_keys_audit(audit_data)
        return

    if args.keys_only:
        ui_header("SSH 金鑰狀態與存活監控 (SSH Keys Status & Lifecycle)")
        for k in keys_data["keys"]:
            age_info = k["age_info"]
            ui_kv(k["key_name"], f"{k['type']} | Comment: {k['comment']} | 存活: {age_info['age_str']} ({age_info['desc']}) | Aligned: {k['aligned']} | Perm: {k['perm_str']}")
        if keys_data.get("auth_probes"):
            ui_divider()
            ui_kv("Gitea Probe", "OK" if keys_data["auth_probes"].get("gitea") else "FAIL")
            ui_kv("GitHub Probe", "OK" if keys_data["auth_probes"].get("github") else "FAIL")
        return

    if args.nodes_only:
        ui_header("伺服器節點與即時套件更新現況")
        for n in nodes_data.get("nodes", []):
            ui_kv(n["hostname"], f"OS: {n['os']} | Pkg: {n['package_manager']} | 待更新: {n['upg_count']} ({','.join(n['upg_samples'])})")
        return

    # 預設採用無外框表格模式 (-t)，若管理者加上 -b / --box 則切換為卡片外框模式
    render_dashboard(tools_data, keys_data, nodes_data, audit_data, probe_elapsed, borderless=not args.box, git_data=git_data, drift_data=drift_data)

    if args.debug:
        render_debug_diagnostics(live_nodes_map)


if __name__ == "__main__":
    main()
