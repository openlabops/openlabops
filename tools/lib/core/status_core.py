# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 狀態摘要聚合純函式模組 (status_core)
重用 core.ui_theme 之終端寬度與對齊純函式，避免重複實作 [INV-01]。
零 ANSI 色彩常數與卡片框線渲染（已遷至 L3: status_ui.py）。
"""

import re

from core.ui_theme import pad_cjk, str_width as visible_len, truncate_cjk

ANSI_REGEX = re.compile(r'\x1b\[[0-9;]*m')
CARD_WIDTH = 86

__all__ = [
    "ANSI_REGEX",
    "CARD_WIDTH",
    "collect_git_watch_summary",
    "pad_cjk",
    "truncate_cjk",
    "visible_len",
]


def collect_git_watch_summary(live_nodes_map: dict) -> dict:
    """彙整全網節點 Git 倉庫即時同步與防呆 (HOLD) 狀態"""
    hold_states = {"DIRTY_HOLD", "AHEAD_HOLD", "DIRTY_AHEAD_HOLD", "DIVERGED_HOLD", "PULL_ERR"}
    items = []
    hold_items = []
    behind_items = []
    error_items = []
    synced_count = 0

    for hname, node_info in (live_nodes_map or {}).items():
        for repo in node_info.get("git_repos", []) or []:
            entry = dict(repo)
            entry["hostname"] = hname
            items.append(entry)
            st = entry.get("state", "SYNCED")
            if st in hold_states:
                hold_items.append(entry)
            elif st == "BEHIND":
                behind_items.append(entry)
            elif st == "FETCH_ERR":
                error_items.append(entry)
            else:
                synced_count += 1

    return {
        "items": items,
        "hold_items": hold_items,
        "behind_items": behind_items,
        "error_items": error_items,
        "synced_count": synced_count,
    }
