---
id: four-tier-layering
title: 四層程式碼分層（L0–L3）
sidebar_position: 7
---

# 四層程式碼分層（`L0 / L1 / L2 / L3`）

OpenLabOps 在所有 Python 模組與 CUE 契約中嚴格執行四層分層架構，確保核心運算、自動化 API 與人類操作介面可獨立開發與測試。

## 分層定義與邊界規則

| 層級 | 呼叫方式 | 允許事項 | 禁止事項 |
| :--- | :--- | :--- | :--- |
| **L0（原子核心）** | 同進程 `import` | 無狀態純函式計算、解析、正規化、驗證 | 檔案 I/O、網路呼叫、ANSI 色碼、`argparse`、`sys.exit()` |
| **L1（業務編排）** | 同進程 `import` | 組合 L0、SSH/PTY、Gitea API、Ansible 派發；回傳 `dict` 或拋例外 | `argparse`、`sys.exit()`、ANSI 色彩、`input()` |
| **L2（零 UI API / CLI）** | 跨進程（`CLI` / 未來 `HTTP`） | 參數驗證 → 呼叫 L1 → 輸出符合 CUE 的純 JSON + exit code | 互動提示、`curses`、ANSI 色彩、業務邏輯 |
| **L3（整合介面 / 角色）** | 人類操作 | 選單、卡片、對話框與呼叫 L2 的最小權限角色主控台 | 直接寫業務計算或硬連底層 |

## 完整模組清冊

### L0 — 原子核心
* `engine/core/classifier_core.py` — `OS_FAMILY_SIGNATURES`、節點分類、`hosts.yml` 渲染
* `engine/core/compiler_core.py` — 輕量模板引擎與白名單規則
* `engine/core/onboard_core.py` — 主機名稱驗證與節點事實正規化
* `engine/core/text_core.py` — 純 CJK/寬度斷行處理
* `tools/lib/core/status_core.py` — Git 同步摘要聚合（零 ANSI）
* `tools/lib/core/upgrade_core.py` — `REMOTE_UPGRADE_CMDS`、`build_remote_upgrade_command()`、升級階段解析
* `tools/lib/core/validators_core.py` — `compute_git_blob_sha()`、YAML 行級驗證、金鑰檔名安全檢查
* `tools/lib/core/export_core.py` — Push / Pull 共用白名單匯出與 KDE 排除規則

### L1 — 業務編排（`engine/ops/`）
* `engine/ops/base.py` — 執行期路徑、`is_openlab_mode()`、集中式預設值（`get_default_*`）
* `engine/ops/node.py` — Push 網段解析、遠端公鑰撤銷、節點除役
* `engine/ops/init.py` — Gitea HTTP 出口、PAT 驗證、環境前置檢查、臨時引導金鑰
* `engine/ops/fed.py` — `ci-bot` / `MASTER_TOKEN`、四庫聯邦建置、基線推送、`fetch_gitea_runner_token()`
* `engine/ops/ssh_pty.py` — 零相依 `pty` SSH 自動化與 `parse_day0_manifest()`
* `engine/ops/deploy.py` — `export_site_manifest()`、`deploy_compose_service()`、`deploy_ops_tools_and_configs()`
* `engine/ops/rotate.py` — 三階段正式金鑰輪換交接（`run_key_rotation_handover()`）
* `engine/ops/probe.py` — 既有 SSH 金鑰連通性與免密 `sudo` 探測
* `engine/ops/sync.py` — `compute_federation_diff()`、`sync_directory_tree()`
* `tools/lib/core/lockout.py` — 純 L1 `get_lockout_report()`（opt-in 門禁）

### L2 — 零 UI Headless API（`engine/api/`）
* `engine/api/resp.py` — 統一 `ok_payload()`、`err_payload()`、`emit_json()` 回應封裝
* `engine/api/cli.py` — 純 JSON 子命令：`defaults`、`net-detect`、`push-subnets`、`preflight`、`node-decomm`、`lockout`、`nodes`、`fed-diff`
* `engine/api/http.py` — 零依賴標準庫 HTTP JSON 薄殼（`/health`、`/api/v1/<action>`）
* `tools/lib/lab_pull.py` & `tools/lib/lab_export.py` — 對稱 Pull 執行器（`sparse-checkout` + 隔離 venv）與白名單匯出工具

### L3 — 最小權限角色介面（`engine/ui/` & `tools/lib/`）
* `engine/ui/node.py` — 唯讀基底（`defaults`、`lockout`、`nodes`）
* `engine/ui/console.py` — `node + pull set`（`net-detect`、`push-subnets`）
* `engine/ui/admin.py` — `node + full - pull set`（`preflight`、`node-decomm`）
* `engine/ui/wiz.py` — 共用精靈 Banner、提示與節點救援對話框
* `tools/lib/status_ui.py` — 終端卡片渲染（`card_top`、`card_row`、`card_div`、`card_bot`）
