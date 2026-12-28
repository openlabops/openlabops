# Curses TUI Specification

OpenLabOps terminal dashboards use Python's built-in `curses` module (`tools/lib/core/ui_curses.py`, zero external dependencies `[INV-01]`) with automatic fallback on non-TTY terminals.
