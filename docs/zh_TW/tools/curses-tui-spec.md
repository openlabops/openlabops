# Curses TUI 規格

OpenLabOps 終端儀表板採用 Python 內建 `curses` 模組（`tools/lib/core/ui_curses.py`，零外部依賴 `[INV-01]`），並於非 TTY 環境自動回退。
