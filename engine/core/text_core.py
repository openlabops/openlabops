# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 終端文字寬度與自動換行純函式模組 (text_core)
重用 tools/lib/core/ui_theme.py，避免重複實作 ANSI/CJK 寬度邏輯。
"""

import sys
from pathlib import Path
from typing import List

_LIB_DIR = str(Path(__file__).resolve().parent.parent.parent / "tools" / "lib")
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)

from core.ui_theme import char_width, str_width, strip_ansi


def slice_to_width(s: str, max_w: int) -> str:
    """Slice a string so its terminal display width does not exceed max_w."""
    clean = strip_ansi(s)
    cur_w = 0
    res = []
    for c in clean:
        cw = char_width(c)
        if cur_w + cw > max_w:
            break
        res.append(c)
        cur_w += cw
    return "".join(res)


def pad_to_width(s: str, target_w: int) -> str:
    """Pad or slice string to exactly target_w display columns."""
    clean = strip_ansi(s)
    cur_w = str_width(clean)
    if cur_w > target_w:
        return slice_to_width(clean, target_w)
    return clean + (" " * (target_w - cur_w))


def wrap_text(text: str, max_w: int) -> List[str]:
    """
    Wrap text into lines that do not exceed max_w display columns.
    Splits by \\n first, then wraps long lines without breaking CJK words or overflowing.
    """
    raw_lines = strip_ansi(text).split("\n")
    wrapped = []
    for r_line in raw_lines:
        if not r_line:
            wrapped.append("")
            continue
        cur_line = []
        cur_w = 0
        for word in r_line.split(" "):
            w_w = str_width(word)
            if cur_w == 0:
                if w_w <= max_w:
                    cur_line.append(word)
                    cur_w += w_w
                else:
                    for ch in word:
                        cw = char_width(ch)
                        if cur_w + cw > max_w:
                            wrapped.append("".join(cur_line))
                            cur_line = [ch]
                            cur_w = cw
                        else:
                            cur_line.append(ch)
                            cur_w += cw
            elif cur_w + 1 + w_w <= max_w:
                cur_line.append(" " + word)
                cur_w += 1 + w_w
            else:
                wrapped.append("".join(cur_line))
                if w_w <= max_w:
                    cur_line = [word]
                    cur_w = w_w
                else:
                    cur_line = []
                    cur_w = 0
                    for ch in word:
                        cw = char_width(ch)
                        if cur_w + cw > max_w:
                            wrapped.append("".join(cur_line))
                            cur_line = [ch]
                            cur_w = cw
                        else:
                            cur_line.append(ch)
                            cur_w += cw
        if cur_line:
            wrapped.append("".join(cur_line))
    return wrapped
