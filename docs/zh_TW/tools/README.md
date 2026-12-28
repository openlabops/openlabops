# OpenLabOps Python CLI 工具鏈（`tools/`）

100% Python 3 標準庫零外部依賴之 CLI 工具集（`[INV-01]`）。

---

## 1. 入口指令（`tools/bin/` — 共 21 支）

| 指令 | 用途說明 |
| :--- | :--- |
| `lab-tools`, `lab-status`, `lab-info`, `lab-man` | 叢集主控台、健康度與公鑰稽核儀表板、節點詳情、手冊瀏覽 |
| `lab-ssh`, `lab-node`, `lab-setup`, `lab-config` | SSH 連線選擇器、動態節點納管、初始化精靈、本機設定同步 |
| `lab-backup`, `lab-upgrade`, `lab-boot-sync`, `lab-git-watch` | 設定備份、多節點套件升級、開機金鑰門禁、Git 漂移監控 |
| `lab-pull`, `lab-export` | 對稱式 Pull 執行器（使用 `/usr/local/bin/openlab/venv` 內鎖定之完整版 `ansible==11.4.0`）與白名單匯出工具 |
| `clean-authorized-keys`, `generate-host-ssh-key`, `revoke-host-ssh-key`, `render-node-doc`, `sync-ops-tools`, `sync-ssh-config`, `sync-ssh-keys` | 金鑰生命週期、節點文件渲染與同步公用程式 |

---

## 2. 核心函式庫（`tools/lib/core/`）

- **L0 純函式**：`export_core.py`, `pull_core.py`, `status_core.py`, `upgrade_core.py`, `validators_core.py`
- **共用核心模組**：`config.py`, `gitea_api.py`, `i18n.py`, `live_probe.py`, `lockout.py`, `version.py`, `yaml_parser.py`
- **UI 輔助元件**：`ui_curses.py`, `ui_menu.py`, `ui_theme.py`
