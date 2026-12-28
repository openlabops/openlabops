# -*- coding: utf-8 -*-
"""
L0 通用設定匯出白名單與過濾規則純函式 (tools/lib/core/export_core.py)
供 Push / Pull 兩種模式共用（lab-export 與 Ansible 匯出任務），
零檔案 I/O、零網路、零 ANSI / UI 耦合 [INV-01]。
"""

from typing import Dict, List, Tuple

# 明確排除的 KDE / 桌面暫存與解析度相依檔案
EXCLUDED_EXPORT_PATTERNS: Tuple[str, ...] = (
    "plasma-org.kde.plasma.desktop-appletsrc",
    "plasmashellrc",
    ".cache/",
    ".local/state/",
    ".lock",
)

# 各匯出 Profile 之預設白名單（相對於使用者 $HOME）
EXPORT_PROFILES: Dict[str, Tuple[str, ...]] = {
    "kde": (
        ".config/kdeglobals",
        ".config/konsolerc",
        ".config/kwinrc",
        ".config/kcminputrc",
        ".config/kglobalshortcutsrc",
        ".local/share/konsole",
        ".local/share/color-schemes",
    ),
    "dotfiles": (
        ".bashrc",
        ".zshrc",
        ".gitconfig",
        ".config/nvim",
    ),
}


def is_export_path_excluded(rel_path: str) -> bool:
    """判斷相對路徑是否屬於禁止跨機同步的暫存／解析度相依檔案。"""
    normalized = rel_path.replace("\\", "/").lstrip("/")
    for pattern in EXCLUDED_EXPORT_PATTERNS:
        if pattern.endswith(".lock") and normalized.endswith(".lock"):
            return True
        if pattern in normalized:
            return True
    return False


def resolve_profile_allowlist(profile: str) -> List[str]:
    """回傳指定匯出 Profile 經安全過濾後的白名單相對路徑清單。"""
    items = EXPORT_PROFILES.get(profile)
    if items is None:
        raise ValueError(f"Unknown export profile: {profile!r} (available: {', '.join(sorted(EXPORT_PROFILES))})")
    return [item for item in items if not is_export_path_excluded(item)]


def summarize_export_plan(entries: List[Dict[str, str]]) -> Dict[str, object]:
    """彙整匯出計畫摘要（純統計，零 I/O）。"""
    copied = [e["path"] for e in entries if e.get("action") == "copy"]
    skipped = [e["path"] for e in entries if e.get("action") == "skip"]
    excluded = [e["path"] for e in entries if e.get("action") == "exclude"]
    return {
        "total": len(entries),
        "copy_count": len(copied),
        "skip_count": len(skipped),
        "exclude_count": len(excluded),
        "copied": copied,
        "skipped": skipped,
        "excluded": excluded,
    }
