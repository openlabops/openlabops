# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 套件升級日誌摘要純函式模組 (upgrade_core)
重用 core.ui_theme.strip_ansi，零檔案 I/O、零網路耦合 [INV-01]。
"""

import re

from core.ui_theme import strip_ansi


def extract_stage_summary(line: str) -> str:
    """從套件管理器輸出中提取精簡進度標籤 (最多 36 字元)"""
    clean = strip_ansi(line).strip()
    if not clean:
        return ""

    # DNF / TDNF / Yum 模式
    if "Downloading Packages" in clean:
        return "下載套件包中..."
    if "Running transaction" in clean or "Verifying" in clean:
        return "執行交易與套件驗證中..."
    if "Complete!" in clean or "done!" in clean:
        return "套件安裝與交易完成"

    for prefix in ("Upgrading:", "Installing:", "Upgrading", "Installing"):
        if clean.startswith(prefix):
            parts = clean[len(prefix):].strip().split()
            if parts:
                return f"安裝: {parts[0][:26]}"
            return f"處理: {prefix.rstrip(':')}"

    # Arch pacman / yay 模式
    if "downloading" in clean.lower():
        parts = clean.split()
        if parts:
            return f"下載: {parts[-1][:26]}"
    if "upgrading" in clean.lower() or "installing" in clean.lower():
        parts = clean.split()
        if parts:
            return f"安裝: {parts[-1][:26]}"

    # BSD pkg 模式
    if "Fetching" in clean:
        match = re.search(r'Fetching\s+([^\s]+)', clean)
        if match:
            return f"下載: {match.group(1)[:26]}"
    if "Extracting" in clean:
        match = re.search(r'Extracting\s+([^\s]+)', clean)
        if match:
            return f"解壓: {match.group(1)[:26]}"
    if "Upgrading" in clean:
        match = re.search(r'Upgrading\s+([^\s]+)', clean)
        if match:
            return f"更新: {match.group(1)[:26]}"
    if "Kernel updates have been installed" in clean or "again to finish" in clean:
        return "核心已更新 (待重開後跑第2階段)"
    if "Installing updates" in clean:
        return "安裝系統更新 (system-update)..."

    if len(clean) <= 36:
        return clean
    return clean[:33] + "..."


REMOTE_UPGRADE_CMDS = {
    "dnf": ("sudo dnf upgrade -y", "remote_dnf"),
    "yum": ("sudo dnf upgrade -y", "remote_dnf"),
    "apt": (
        "sudo DEBIAN_FRONTEND=noninteractive apt-get update && sudo DEBIAN_FRONTEND=noninteractive apt-get dist-upgrade -y",
        "remote_apt",
    ),
    "pacman": ("sudo pacman -Syu --noconfirm", "remote_pacman"),
    "apk": ("sudo apk update && sudo apk upgrade", "remote_apk"),
    "tdnf": ("sudo tdnf update -y", "remote_photon"),
}


def build_remote_upgrade_command(
    mgr: str,
    ssh_target_expr: str,
    hostname: str,
    is_openlab_mode: bool = False,
) -> tuple[str, str]:
    """純 L0：依套件管理器與連線字串組合遠端原生升級指令。"""
    if mgr in REMOTE_UPGRADE_CMDS:
        remote_body, mode = REMOTE_UPGRADE_CMDS[mgr]
        return f"ssh -o BatchMode=yes {ssh_target_expr} '{remote_body}'", mode
    if not is_openlab_mode and mgr == "pkg" and hostname.split(".")[0].lower() == "gateway":
        return (
            f"ssh -o BatchMode=yes {ssh_target_expr} \"sh -c 'if sudo system-update updatesready >/dev/null 2>&1; then sudo system-update install; fi; sudo pkg upgrade -y'\"",
            "remote_bsd",
        )
    return "", f"不支援自動升級或嵌入式系統: {hostname}"
