# Toolchain Roadmap (TODO)

- Expand pure-logic unit tests for the 11 CLI modules currently covered by `tests/unit/test_tools_lib_smoke.py`.
- Replace remaining silent `except Exception: pass` handlers in `gitea_api.py`, `config.py`, and `lab_node.py`.
- Move `ui_theme.py`, `ui_menu.py`, and `ui_curses.py` out of `tools/lib/core/` into the L3 UI layer.
