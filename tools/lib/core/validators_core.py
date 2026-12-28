# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 通用輸入與語法驗證純函式模組 (validators_core)
100% Python 標準庫，無狀態、零檔案 I/O、零網路耦合 [INV-01]。
"""


import hashlib


def compute_git_blob_sha(content: str) -> str:
    """計算 Git Blob SHA-1 雜湊（樂觀併發控制用，純 L0 函式）。"""
    data = content.encode("utf-8")
    header = f"blob {len(data)}\0".encode("ascii")
    return hashlib.sha1(header + data).hexdigest()


def validate_yaml_lines(content: str) -> tuple[bool, str]:
    """Lightweight standard library line-based YAML syntax validation"""
    lines = content.splitlines()
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        # Check basic key: value indentation or list
        if "\t" in line:
            return False, f"Line {idx}: Tabs are forbidden in YAML indentation."
        if ":" in line:
            parts = line.split(":", 1)
            key = parts[0].strip()
            if not key:
                return False, f"Line {idx}: Missing key before colon."
    return True, "Valid YAML syntax"


def validate_key_name(key_name: str) -> str:
    """驗證 SSH 金鑰檔名安全性，避免路徑穿越或選項注入。"""
    if not key_name or "/" in key_name or "\\" in key_name or ".." in key_name or key_name.startswith("-"):
        raise ValueError(f"Unsafe key name: {key_name!r}")
    return key_name
