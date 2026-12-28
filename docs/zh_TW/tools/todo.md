# 工具鏈演進路線圖（TODO）

- 為目前由 `tests/unit/test_tools_lib_smoke.py` 覆蓋之 11 支 CLI 模組補齊純邏輯單元測試。
- 持續清理 `gitea_api.py`、`config.py` 與 `lab_node.py` 中剩餘之靜默 `except Exception: pass`。
- 將 `ui_theme.py`、`ui_menu.py`、`ui_curses.py` 自 `tools/lib/core/` 遷至 L3 UI 層。
