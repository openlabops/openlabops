# -*- coding: utf-8 -*-
"""
OpenLabOps - L3 叢集狀態儀表板終端渲染層 (status_ui)
File: tools/lib/status_ui.py
從 tools/lib/lab_status.py 拆出，負責卡片/無框看板、Git 同步警示、
連線診斷與 authorized_keys 稽核報表之純終端呈現。
"""

from core.gitea_api import GITEA_URL
from core.i18n import t
from core.status_core import (
    CARD_WIDTH,
    pad_cjk,
    truncate_cjk,
    visible_len,
)
from core.ui_theme import ui_header

DEFAULT_CARD_COLOR = "\033[1;36m"
_ANSI_DIM = "\033[2m"
_ANSI_RESET = "\033[0m"


def card_top(title: str, color: str = DEFAULT_CARD_COLOR, width: int = CARD_WIDTH) -> str:
    t_len = visible_len(title)
    dashes = max(2, width - t_len)
    return f"{color}╭── {title} " + ("─" * (dashes - 2)) + f"╮{_ANSI_RESET}"


def card_div(color: str = DEFAULT_CARD_COLOR, width: int = CARD_WIDTH) -> str:
    return f"{color}│ {_ANSI_DIM}" + ("─" * width) + f"{_ANSI_RESET}{color} │{_ANSI_RESET}"


def card_bot(color: str = DEFAULT_CARD_COLOR, width: int = CARD_WIDTH) -> str:
    return f"{color}╰─" + ("─" * width) + f"─╯{_ANSI_RESET}"


def card_row(content: str, color: str = DEFAULT_CARD_COLOR, width: int = CARD_WIDTH) -> str:
    return f"{color}│{_ANSI_RESET} {pad_cjk(content, width)} {color}│{_ANSI_RESET}"


def _node_group_defs() -> list:
    """回傳節點分組順序與多語系標題定義"""
    return [
        ("workstation", t("status.grp_workstation", "▸ 控制台與端點 (Workstations)")),
        ("gateway", t("status.grp_gateway", "▸ 閘道與網路 (Gateways & Network)")),
        ("server", t("status.grp_server", "▸ 伺服器節點 (Servers)")),
        ("appliance", t("status.grp_appliance", "▸ 儲存與虛擬化 (Storage & Hypervisors)")),
    ]


def render_git_watch_section(git_data: dict, box: bool = False):
    """在中央看板高亮顯示 Git 防呆暫停 (HOLD) 與待拉取 (BEHIND) 倉庫"""
    items = (git_data or {}).get("items", [])
    if not items:
        return
    hold_items = git_data.get("hold_items", [])
    behind_items = git_data.get("behind_items", [])
    error_items = git_data.get("error_items", [])
    synced_count = git_data.get("synced_count", 0)

    if not hold_items and not behind_items and not error_items:
        print(f"\033[32m● Git 倉庫同步: {synced_count} 個受控倉庫皆為最新且工作區乾淨。\033[0m")
        return

    col = "\033[1;31m" if hold_items else "\033[1;33m"
    title = "📦 Git 倉庫同步與防呆警示 (Git Repos Sync & Guard)"
    if box:
        print()
        print(card_top(title, col))
        c1 = pad_cjk("節點", 12)
        c2 = pad_cjk("倉庫 / 分支", 22)
        c3 = pad_cjk("防呆 / 同步狀態", 22)
        c4 = pad_cjk("待處理細節", 26)
        print(card_row(f"\033[1m{c1} {c2} {c3} {c4}\033[0m", col))
        print(card_div(col))
    else:
        print(f"\n{col}{title}\033[0m")
        print(f"\033[2;33m{'─' * 86}\033[0m")

    for r in hold_items + behind_items + error_items:
        st = r.get("state", "")
        h = truncate_cjk(r.get("hostname", "?"), 12)
        repo_br = truncate_cjk(f"{r.get('name', '?')}:{r.get('branch', '?')}", 22)
        dirty = r.get("dirty_count", 0)
        ahead = r.get("ahead", 0)
        behind = r.get("behind", 0)

        if st in {"DIRTY_HOLD", "AHEAD_HOLD", "DIRTY_AHEAD_HOLD", "DIVERGED_HOLD", "PULL_ERR"}:
            badge = f"\033[1;31m⛔ {st}\033[0m"
            details = []
            if dirty:
                details.append(f"未commit:{dirty}")
            if ahead:
                details.append(f"未push:↑{ahead}")
            if behind:
                details.append(f"落後:↓{behind}")
            if r.get("error"):
                details.append(r["error"])
            detail_str = ", ".join(details) or "已停機防呆"
        elif st == "BEHIND":
            badge = f"\033[1;33m⬇ 待 pull (↓{behind})\033[0m"
            detail_str = "遠端有新 commit，請執行 git pull"
        else:
            badge = f"\033[33m⚠ {st}\033[0m"
            detail_str = r.get("error") or "遠端連線失敗"

        detail_str = truncate_cjk(detail_str, 26)
        row_txt = f"{pad_cjk(h, 12)} {pad_cjk(repo_br, 22)} {pad_cjk(badge, 22)} {pad_cjk(detail_str, 26)}"
        if box:
            print(card_row(row_txt, col))
        else:
            print(f"  {row_txt}")

    if box:
        print(card_bot(col))
    else:
        print(f"\033[2;33m{'─' * 86}\033[0m")

    if hold_items:
        names = ", ".join(f"{r['hostname']}:{r['name']}" for r in hold_items)
        print(f"\033[1;31m⛔ Git 防呆暫停 (HOLD): {names} 尚有未 commit 或未 push 內容，已停止自動更新！\033[0m")
    if behind_items:
        names = ", ".join(f"{r['hostname']}:{r['name']}(↓{r['behind']})" for r in behind_items)
        print(f"\033[1;33m⬇ Git 待拉取提醒: {names} 落後遠端，請適時執行 git pull。\033[0m")




def render_sync_drift_section(drift_data: dict):
    """顯示需要更新 SSH Key 或 Gitea Token 的節點警示"""
    if not drift_data:
        return
    ssh_drift = drift_data.get("ssh_drift", [])
    token_drift = drift_data.get("token_drift", [])
    if ssh_drift:
        names = ", ".join([f"{x['hostname']}({x['local']})" for x in ssh_drift])
        print(f"\033[1;33m⚠️  需更新 SSH Key (Secrets SHA 落後): {names} -> 請執行 `lab-ssh --sync-keys` 或派發 deploy-ssh-keys.yml\033[0m")
    if token_drift:
        names = ", ".join([f"{x['hostname']}({x['local']})" for x in token_drift])
        print(f"\033[1;33m⚠️  需更新 Token (.gitea_token 落後或缺失): {names} -> 請執行 `sync-ops-tools -n dev,servers -f`\033[0m")


def render_dashboard_borderless(tools_data: dict, keys_data: dict, nodes_data: dict, audit_data: dict, probe_elapsed: float = 0.0, git_data: dict = None, drift_data: dict = None):
    """極簡無外框表格模式 (Borderless Modern DevOps Table with i18n support)"""
    ver = tools_data["local_version"]
    ui_header(f"{t('status.header_title', 'OpenLabOps Cluster Status Dashboard (lab-status)')} v{ver}")

    # 1. 工具鏈狀態
    print(f"\033[1;36m{t('status.card_tools', '🛠️  工具鏈狀態 (Tools Health)')}\033[0m")
    print(f"\033[2;36m{'─' * 86}\033[0m")
    v_line = f"{t('status.local_version', '本地安裝版本')}  : v{tools_data['local_version']} ({t('status.remote_latest', '遠端最新')}: {tools_data['remote_version']} {tools_data['version_status']})"
    tot_l = tools_data["total_links"]
    ok_l = tools_data["ok_links"]
    if ok_l == tot_l:
        l_stat = f"\033[32m● {t('status.all_ok', 'ALL OK ({ok}/{total} 連結正常，零斷鏈)', ok=ok_l, total=tot_l)}\033[0m"
    else:
        l_stat = f"\033[31m▲ {t('status.abnormal', '異常 ({ok}/{total} 正常, 缺失: {missing})', ok=ok_l, total=tot_l, missing=','.join(tools_data['missing_links']))}\033[0m"

    tok_stat = f"\033[32m● {t('status.ready', '就緒')}\033[0m" if tools_data["token_loaded"] else f"\033[31m✖ {t('status.missing', '缺失')}\033[0m"
    print(f"  {v_line}")
    print(f"  {t('status.cli_symlinks', '系統 CLI 軟連結')}: {l_stat}")
    print(f"  {t('status.gitea_api', 'Gitea API 認證')} : {tok_stat} ({tools_data['token_status']}) [{GITEA_URL}]\n")

    # 2. SSH 金鑰狀態
    print(f"\033[1;35m{t('status.card_keys', '🔑 SSH 金鑰狀態與存活監控 (SSH Keys Status & Lifecycle)')}\033[0m")
    print(f"\033[2;35m{'─' * 86}\033[0m")
    c2_cols = [
        pad_cjk(t("status.col_managed_key", "受控金鑰"), 18),
        pad_cjk(t("status.col_key_type", "編碼類型"), 8),
        pad_cjk(t("status.col_comment", "Comment / 標籤"), 28),
        pad_cjk(t("status.col_age", "存活時長"), 12),
        pad_cjk(t("status.col_align_perm", "對齊與權限"), 16)
    ]
    print(f"\033[1m  {' '.join(c2_cols)}\033[0m")
    print(f"  \033[2m{'─' * 84}\033[0m")

    has_warning_keys = False
    for k in keys_data["keys"]:
        name = truncate_cjk(k["key_name"], 18)
        ktype = truncate_cjk(k["type"], 8)
        comment = truncate_cjk(k["comment"], 28)
        age = k["age_info"]
        if age["status"] in ("WARNING", "CRITICAL"):
            has_warning_keys = True

        align_badge = f"\033[32m● {t('status.aligned', 'ALIGNED')}\033[0m" if k["local_exists"] else f"\033[31m✖ {t('status.missing', '缺失')}\033[0m"
        perm_str = k["perm_str"] or "N/A"
        if not k["perm_ok"] and k["local_exists"]:
            perm_str = f"\033[31m{perm_str}\033[0m"

        r2_cols = [
            pad_cjk(name, 18),
            pad_cjk(ktype, 8),
            pad_cjk(comment, 28),
            pad_cjk(age["badge"], 12),
            pad_cjk(f"{align_badge} {perm_str}", 16)
        ]
        print(f"  {' '.join(r2_cols)}")

    print(f"  \033[2m{'─' * 84}\033[0m")
    if audit_data:
        s = audit_data.get("summary", {})
        tot_n = s.get("total_nodes", 0)
        ok_k = s.get("authorized_count", 0)
        res_k = s.get("residual_count", 0)
        rog_k = s.get("rogue_count", 0)
        if rog_k > 0:
            stat_badge = f"\033[1;31m{t('status.audit_rogue', '✖ 發現 {count} 個非法後門金鑰', count=rog_k)}\033[0m"
        elif res_k > 0:
            stat_badge = f"\033[33m{t('status.audit_residual', '▲ 發現 {count} 個舊版殘留', count=res_k)}\033[0m"
        else:
            stat_badge = f"\033[32m{t('status.audit_safe', '● 全網安全零入侵')}\033[0m"
        print(f"  🛡️ {t('status.audit_title', '活體零信任稽核')}: {tot_n} 節點 ● {ok_k} 合法 | ▲ {res_k} 殘留 | ✖ {rog_k} 非法 ({stat_badge})")
        if s.get("has_rogue_keys"):
            print(f"  \033[1;31m🚨 嚴重安全警報: 檢測到 {rog_k} 個非法未受控金鑰！執行 'lab-status -a' 排查！\033[0m")
    if has_warning_keys:
        print(f"  \033[33m⚠️ 注意: 部分金鑰存活已逾 90 天，建議執行 'lab-ssh' 啟動金鑰輪換！\033[0m")
    print()

    # 3. 伺服器各節點即時套件與系統更新現況
    elapsed_str = f" ({t('status.probe_elapsed', '全網活體探測耗時: {sec}s', sec=round(probe_elapsed, 2))})" if probe_elapsed > 0 else ""
    print(f"\033[1;32m{t('status.card_nodes', '🖥️  全網節點套件與系統更新現況 (Nodes & Live Updates)')}{elapsed_str}\033[0m")
    print(f"\033[2;32m{'─' * 86}\033[0m")
    c3_cols = [
        pad_cjk(t("status.col_node", "節點主機"), 10),
        pad_cjk(t("status.col_distro", "OS 發行版"), 18),
        pad_cjk(t("status.col_pkg_mgr", "套件管理"), 10),
        pad_cjk(t("status.col_update_status", "系統更新現況"), 16),
        pad_cjk(t("status.col_reboot", "重開狀態"), 11),
        pad_cjk(t("status.col_samples", "可升級套件摘要"), 16)
    ]
    print(f"\033[1m  {' '.join(c3_cols)}\033[0m")
    print(f"  \033[2m{'─' * 84}\033[0m")

    total_upg = 0
    reboot_pending_nodes = []
    all_nodes = nodes_data.get("nodes", [])
    rendered_groups = 0
    for grp_key, grp_label in _node_group_defs():
        grp_nodes = [n for n in all_nodes if n.get("group", "server") == grp_key]
        if not grp_nodes:
            continue
        if rendered_groups > 0:
            print(f"  \033[2m{'┄' * 84}\033[0m")
        print(f"  \033[1;36m{grp_label}\033[0m")
        rendered_groups += 1
        for n in grp_nodes:
            h = n["hostname"]
            h_display = truncate_cjk(h, 10)
            os_name = truncate_cjk(n["os"], 18)
            mgr = truncate_cjk(n.get("package_manager", "generic"), 10)
            status = n.get("status", "ONLINE")
            cnt = n.get("upg_count", 0)
            reboot_req = n.get("reboot_required", False)

            if reboot_req:
                reboot_pending_nodes.append(h)
                rb_badge = f"\033[1;33m{t('status.badge_reboot', '▲ 需重開機')}\033[0m"
            elif status == "ONLINE":
                rb_badge = f"\033[32m{t('status.badge_normal', '● 正常')}\033[0m"
            else:
                rb_badge = "-"

            if status == "PENDING":
                stat_badge = "\033[36m⏳ 讀取套件中...\033[0m"
                sample_str = "主機在線 (探測中)"
                rb_badge = "\033[2m...\033[0m"
            elif status != "ONLINE":
                if n.get("error_type") == "SSH_AUTH_FAIL":
                    stat_badge = f"\033[31m{t('status.badge_auth_fail', '✖ 認證失敗')}\033[0m"
                    sample_str = t("status.host_auth_fail", "金鑰拒絕")
                else:
                    stat_badge = f"\033[31m{t('status.badge_offline', '✖ 連線逾時')}\033[0m"
                    sample_str = t("status.host_offline", "主機離線")
            elif h == "Network":
                stat_badge = f"\033[32m{t('status.badge_up_to_date', '● 最新 (0 待更)')}\033[0m"
                sample_str = n.get("upg_samples", ["已更新"])[0]
            elif cnt > 0:
                total_upg += cnt
                stat_badge = f"\033[33m{t('status.badge_pending_updates', '▲ {count} 待更新', count=cnt)}\033[0m"
                sample_str = ", ".join(n.get("upg_samples", []))
            else:
                stat_badge = f"\033[32m{t('status.badge_up_to_date', '● 最新 (0 待更)')}\033[0m"
                sample_str = "-"

            sample_str = truncate_cjk(sample_str, 16)
            r3_cols = [
                pad_cjk(h_display, 10),
                pad_cjk(os_name, 18),
                pad_cjk(mgr, 10),
                pad_cjk(stat_badge, 16),
                pad_cjk(rb_badge, 11),
                pad_cjk(sample_str, 16)
            ]
            print(f"  {' '.join(r3_cols)}")

    print(f"\033[2;32m{'─' * 86}\033[0m")
    if reboot_pending_nodes:
        print(f"\n\033[1;33m{t('status.warn_reboot', '🔄 重開警示: 發現 {count} 台節點核心/關鍵模組已更新但尚未重啟 ({nodes})！請安排維護時間重啟。', count=len(reboot_pending_nodes), nodes=', '.join(reboot_pending_nodes))}\033[0m")
    if total_upg > 0:
        print(f"\033[33m{t('status.warn_updates', '📢 更新警示: 叢集共有 {count} 個套件待升級！執行 `lab-upgrade` 啟動維護升級。', count=total_upg)}\033[0m")
    elif not reboot_pending_nodes:
        print(f"\n\033[32m{t('status.cluster_healthy', '🎉 叢集健康: 全網伺服器套件皆為最新版本且運作正常。')}\033[0m")

    render_git_watch_section(git_data, box=False)
    render_sync_drift_section(drift_data)


def render_dashboard(tools_data: dict, keys_data: dict, nodes_data: dict, audit_data: dict, probe_elapsed: float = 0.0, borderless: bool = False, git_data: dict = None, drift_data: dict = None):
    """渲染全彩終端狀態儀表板 (支援精準對齊外框與極簡無框模式)"""
    if borderless:
        render_dashboard_borderless(tools_data, keys_data, nodes_data, audit_data, probe_elapsed, git_data=git_data, drift_data=drift_data)
        return

    ver = tools_data["local_version"]
    ui_header(f"{t('status.header_title', 'OpenLabOps Cluster Status Dashboard (lab-status)')} v{ver}")

    # 1. 工具鏈狀態卡片
    c1_col = "\033[1;36m"
    print(card_top(t("status.card_tools", "🛠️  工具鏈狀態 (Tools Health)"), c1_col))
    v_line = f"{t('status.local_version', '本地安裝版本')}  : v{tools_data['local_version']} ({t('status.remote_latest', '遠端最新')}: {tools_data['remote_version']} {tools_data['version_status']})"
    print(card_row(v_line, c1_col))

    tot_l = tools_data["total_links"]
    ok_l = tools_data["ok_links"]
    if ok_l == tot_l:
        l_stat = f"\033[32m● {t('status.all_ok', 'ALL OK ({ok}/{total} 連結正常，零斷鏈)', ok=ok_l, total=tot_l)}\033[0m"
    else:
        l_stat = f"\033[31m▲ {t('status.abnormal', '異常 ({ok}/{total} 正常, 缺失: {missing})', ok=ok_l, total=tot_l, missing=','.join(tools_data['missing_links']))}\033[0m"
    link_line = f"{t('status.cli_symlinks', '系統 CLI 軟連結')}: {l_stat}"
    print(card_row(link_line, c1_col))

    tok_stat = f"\033[32m● {t('status.ready', '就緒')}\033[0m" if tools_data["token_loaded"] else f"\033[31m✖ {t('status.missing', '缺失')}\033[0m"
    tok_line = f"{t('status.gitea_api', 'Gitea API 認證')} : {tok_stat} ({tools_data['token_status']}) [{GITEA_URL}]"
    print(card_row(tok_line, c1_col))
    print(card_bot(c1_col) + "\n")

    # 2. SSH 金鑰狀態與活體零信任稽核卡片
    c2_col = "\033[1;35m"
    print(card_top(t("status.card_keys", "🔑 SSH 金鑰狀態與存活監控 (SSH Keys Status & Lifecycle)"), c2_col))
    col1 = pad_cjk(t("status.col_managed_key", "受控金鑰"), 18)
    col2 = pad_cjk(t("status.col_key_type", "編碼類型"), 8)
    col3 = pad_cjk(t("status.col_comment", "Comment / 標籤"), 28)
    col4 = pad_cjk(t("status.col_age", "存活時長"), 12)
    col5 = pad_cjk(t("status.col_align_perm", "對齊與權限"), 16)
    print(card_row(f"\033[1m{col1} {col2} {col3} {col4} {col5}\033[0m", c2_col))
    print(card_div(c2_col))

    has_warning_keys = False
    for k in keys_data["keys"]:
        name = truncate_cjk(k["key_name"], 18)
        ktype = truncate_cjk(k["type"], 8)
        comment = truncate_cjk(k["comment"], 28)
        age = k["age_info"]
        if age["status"] in ("WARNING", "CRITICAL"):
            has_warning_keys = True

        if k["local_exists"]:
            align_badge = f"\033[32m● {t('status.aligned', 'ALIGNED')}\033[0m"
        else:
            align_badge = f"\033[31m✖ {t('status.missing', '缺失')}\033[0m"

        perm_str = k["perm_str"] or "N/A"
        if not k["perm_ok"] and k["local_exists"]:
            perm_str = f"\033[31m{perm_str}\033[0m"

        c1 = pad_cjk(name, 18)
        c2 = pad_cjk(ktype, 8)
        c3 = pad_cjk(comment, 28)
        c4 = pad_cjk(age["badge"], 12)
        c5 = pad_cjk(f"{align_badge} {perm_str}", 16)
        print(card_row(f"{c1} {c2} {c3} {c4} {c5}", c2_col))

    print(card_div(c2_col))

    # 活體 authorized_keys 零信任稽核數據
    if audit_data:
        s = audit_data.get("summary", {})
        tot_n = s.get("total_nodes", 0)
        ok_k = s.get("authorized_count", 0)
        res_k = s.get("residual_count", 0)
        rog_k = s.get("rogue_count", 0)

        if rog_k > 0:
            stat_badge = f"\033[1;31m{t('status.audit_rogue', '✖ 發現 {count} 個非法後門金鑰', count=rog_k)}\033[0m"
        elif res_k > 0:
            stat_badge = f"\033[33m{t('status.audit_residual', '▲ 發現 {count} 個舊版殘留', count=res_k)}\033[0m"
        else:
            stat_badge = f"\033[32m{t('status.audit_safe', '● 全網安全零入侵')}\033[0m"

        audit_line = f"🛡️ {t('status.audit_title', '活體零信任稽核')}: {tot_n} 節點 ● {ok_k} 合法 | ▲ {res_k} 殘留 | ✖ {rog_k} 非法 ({stat_badge})"
        print(card_row(audit_line, c2_col))

        if s.get("has_rogue_keys"):
            rog_warn = f"\033[1;31m🚨 嚴重安全警報: 檢測到 {rog_k} 個非法未受控金鑰！執行 'lab-status -a' 排查！\033[0m"
            print(card_row(rog_warn, c2_col))

    if has_warning_keys:
        warn_line = "\033[33m⚠️ 注意: 部分金鑰存活已逾 90 天，建議執行 'lab-ssh' 啟動金鑰輪換！\033[0m"
        print(card_row(warn_line, c2_col))

    print(card_bot(c2_col) + "\n")

    # 3. 伺服器各節點即時套件與系統更新現況卡片
    elapsed_str = f" ({t('status.probe_elapsed', '全網活體探測耗時: {sec}s', sec=round(probe_elapsed, 2))})" if probe_elapsed > 0 else ""
    c3_col = "\033[1;32m"
    print(card_top(f"{t('status.card_nodes', '🖥️  全網節點套件與系統更新現況 (Nodes & Live Updates)')}{elapsed_str}", c3_col))
    nc1 = pad_cjk(t("status.col_node", "節點主機"), 10)
    nc2 = pad_cjk(t("status.col_distro", "OS 發行版"), 18)
    nc3 = pad_cjk(t("status.col_pkg_mgr", "套件管理"), 10)
    nc4 = pad_cjk(t("status.col_update_status", "系統更新現況"), 16)
    nc5 = pad_cjk(t("status.col_reboot", "重開狀態"), 11)
    nc6 = pad_cjk(t("status.col_samples", "可升級套件摘要"), 16)
    print(card_row(f"\033[1m{nc1} {nc2} {nc3} {nc4} {nc5} {nc6}\033[0m", c3_col))
    print(card_div(c3_col))

    total_upg = 0
    reboot_pending_nodes = []
    all_nodes = nodes_data.get("nodes", [])
    rendered_groups = 0
    for grp_key, grp_label in _node_group_defs():
        grp_nodes = [n for n in all_nodes if n.get("group", "server") == grp_key]
        if not grp_nodes:
            continue
        if rendered_groups > 0:
            print(card_div(c3_col))
        print(card_row(f"\033[1;36m{grp_label}\033[0m", c3_col))
        rendered_groups += 1
        for n in grp_nodes:
            h = n["hostname"]
            h_display = truncate_cjk(h, 10)
            os_name = truncate_cjk(n["os"], 18)
            mgr = truncate_cjk(n.get("package_manager", "generic"), 10)
            status = n.get("status", "ONLINE")
            cnt = n.get("upg_count", 0)
            reboot_req = n.get("reboot_required", False)

            if reboot_req:
                reboot_pending_nodes.append(h)
                rb_badge = f"\033[1;33m{t('status.badge_reboot', '▲ 需重開機')}\033[0m"
            elif status == "ONLINE":
                rb_badge = f"\033[32m{t('status.badge_normal', '● 正常')}\033[0m"
            else:
                rb_badge = "-"

            if status == "PENDING":
                stat_badge = "\033[36m⏳ 讀取套件中...\033[0m"
                sample_str = "主機在線 (探測中)"
                rb_badge = "\033[2m...\033[0m"
            elif status != "ONLINE":
                if n.get("error_type") == "SSH_AUTH_FAIL":
                    stat_badge = f"\033[31m{t('status.badge_auth_fail', '✖ 認證失敗')}\033[0m"
                    sample_str = t("status.host_auth_fail", "金鑰拒絕")
                else:
                    stat_badge = f"\033[31m{t('status.badge_offline', '✖ 連線逾時')}\033[0m"
                    sample_str = t("status.host_offline", "主機離線")
            elif h == "Network":
                stat_badge = f"\033[32m{t('status.badge_up_to_date', '● 最新 (0 待更)')}\033[0m"
                sample_str = n.get("upg_samples", ["已更新"])[0]
            elif cnt > 0:
                total_upg += cnt
                stat_badge = f"\033[33m{t('status.badge_pending_updates', '▲ {count} 待更新', count=cnt)}\033[0m"
                sample_str = ", ".join(n.get("upg_samples", []))
            else:
                stat_badge = f"\033[32m{t('status.badge_up_to_date', '● 最新 (0 待更)')}\033[0m"
                sample_str = "-"

            sample_str = truncate_cjk(sample_str, 16)

            r1 = pad_cjk(h_display, 10)
            r2 = pad_cjk(os_name, 18)
            r3 = pad_cjk(mgr, 10)
            r4 = pad_cjk(stat_badge, 16)
            r5 = pad_cjk(rb_badge, 11)
            r6 = pad_cjk(sample_str, 16)
            print(card_row(f"{r1} {r2} {r3} {r4} {r5} {r6}", c3_col))

    print(card_bot(c3_col))

    if reboot_pending_nodes:
        print(f"\n\033[1;33m{t('status.warn_reboot', '🔄 重開警示: 發現 {count} 台節點核心/關鍵模組已更新但尚未重啟 ({nodes})！請安排維護時間重啟。', count=len(reboot_pending_nodes), nodes=', '.join(reboot_pending_nodes))}\033[0m")

    if total_upg > 0:
        print(f"\033[33m{t('status.warn_updates', '📢 更新警示: 叢集共有 {count} 個套件待升級！執行 `lab-upgrade` 啟動維護升級。', count=total_upg)}\033[0m")
    elif not reboot_pending_nodes:
        print(f"\n\033[32m{t('status.cluster_healthy', '🎉 叢集健康: 全網伺服器套件皆為最新版本且運作正常。')}\033[0m")

    render_git_watch_section(git_data, box=True)
    render_sync_drift_section(drift_data)


def render_debug_diagnostics(live_nodes_map: dict):
    """輸出各節點連線探測詳細診斷報告"""
    ui_header("🔍 節點探針診斷詳細報告 (Node Probe Diagnostics)")
    for hname, data in live_nodes_map.items():
        dbg = data.get("debug_info", {})
        status = data.get("status", "OFFLINE")
        err_type = dbg.get("error_type", "OK")
        elapsed = data.get("elapsed", 0.0)

        if status == "ONLINE":
            badge = "\033[32m● ONLINE (正常)\033[0m"
        else:
            badge = f"\033[31m✖ OFFLINE ({err_type})\033[0m"

        print(f"\n\033[1m[{hname}]\033[0m {badge} | 耗時: {elapsed:.2f}s | 方法: {dbg.get('method', 'unknown')}")
        if dbg.get("ssh_cmd"):
            print(f"  \033[36m指令\033[0m: {dbg['ssh_cmd']}")
        if dbg.get("returncode") is not None:
            print(f"  \033[33m傳回碼\033[0m: {dbg['returncode']}")
        if dbg.get("stderr"):
            print(f"  \033[31m錯誤輸出\033[0m: {dbg['stderr']}")
        if dbg.get("attempts"):
            print("  \033[35m嘗試歷程\033[0m:")
            for att in dbg["attempts"]:
                print(f"    - [{att.get('method')}] Target: {att.get('target')} -> Exit {att.get('code')} ({att.get('stderr')})")


def render_authorized_keys_audit(audit_data: dict):
    """輸出全網節點 authorized_keys 活體深度安全稽核報表"""
    ui_header("OpenLabOps Cluster Authorized Keys Live Security Audit Report")

    records = audit_data.get("records", [])
    summary = audit_data.get("summary", {})

    c1 = pad_cjk("節點主機", 14)
    c2 = pad_cjk("帳號", 8)
    c3 = pad_cjk("金鑰身分", 16)
    c4 = pad_cjk("公鑰 Comment / 標籤", 26)
    c5 = pad_cjk("來源 IP 限制", 22)
    c6 = pad_cjk("安全稽核狀態", 18)

    print(f"\033[1m{c1} {c2} {c3} {c4} {c5} {c6}\033[0m")
    print("─" * 110)

    for r in records:
        h = r["hostname"]
        if visible_len(h) > 14:
            h = h[:13] + "…"

        opts = r["options"]
        if visible_len(opts) > 22:
            opts = opts[:19] + "..."

        r1 = pad_cjk(h, 14)
        r2 = pad_cjk(r["account"], 8)
        r3 = pad_cjk(r["key_id"], 16)
        r4 = pad_cjk(r["comment"][:26], 26)
        r5 = pad_cjk(opts, 22)
        r6 = pad_cjk(r["badge"], 18)
        print(f"{r1} {r2} {r3} {r4} {r5} {r6}")

    print("─" * 110)
    print(f"稽核結果統計: 共 {summary['total_nodes']} 個節點, {summary['total_keys']} 筆授權金鑰 | "
          f"\033[32m● {summary['authorized_count']} 合法最新\033[0m | "
          f"\033[33m▲ {summary['residual_count']} 舊版殘留\033[0m | "
          f"\033[31m✖ {summary['rogue_count']} 非法金鑰\033[0m")

    if summary.get("has_rogue_keys"):
        print("\n\033[1;31m🚨 嚴重安全警報: 檢測到非法未受控之 SSH Key 登入許可！請立即登入該主機刪除未知金鑰！\033[0m")
    elif summary.get("residual_count", 0) > 0:
        print("\n\033[33m⚠️ 注意: 發現舊版殘留金鑰，建議執行 'lab-ssh' 啟動輪替清理工作流！\033[0m")
    else:
        print("\n\033[32m🎉 結論: 全網所有節點之 authorized_keys 完全受控，未發現任何未知或非法登入授權！\033[0m")


