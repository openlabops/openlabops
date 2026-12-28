# `engine/api/` — L2 零 UI Headless API / CLI 契約層

- **層級**：L2（Headless API / CLI Contract Layer）
- **定位**：跨進程穩定契約邊界，專供 **AI Agent、CI Workflow、自動化腳本、Web 前端與 L3 UI** 呼叫。
- **邊界規範**：**零 UI、零 `input()`、零 ANSI 色彩、零 `curses`/`BSDDialog`**；一律輸出單一 JSON 物件 `{ok, action, data, error}` 與標準 exit code（`0` 成功 / `1` 失敗）。

## 檔案清單

| 檔案 | 用途 |
| :--- | :--- |
| `engine/api/resp.py` | 統一 JSON 回應封裝（`ok_payload`、`err_payload`、`emit_json`） |
| `engine/api/cli.py` | Headless CLI 入口（參數解析 → `engine.ops.*` → JSON 輸出） |
| `engine/api/http.py` | 零依賴標準庫 HTTP JSON API 薄殼（`ThreadingHTTPServer`，預設 `127.0.0.1:8787`） |

## HTTP API 安全契約（`engine/api/http.py`）

- **Bearer Token 認證**：除 `GET /health` 外，所有 `/api/v1/*` 端點強制驗證 `Authorization: Bearer <token>`（來源：`--token-file`、`LAB_API_TOKEN` 或自動產生一次性 Token 寫入 `0600` 暫存檔，採 `hmac.compare_digest` 比對）。
- **Host Header 防護**：僅允許 `127.0.0.1`、`localhost` 與 `[::1]`（防範 DNS Rebinding / CSRF）。
- **Request Body 上限**：`Content-Length` 須為非負整數且 `<= 1 MiB`（`1048576` bytes），超限回傳 `413 PAYLOAD_TOO_LARGE`。
- **路徑邊界限制**：`fed-diff` 的 `base_dir` 須位於允許的工作區根目錄內（預設專案父目錄或 `LAB_API_ALLOWED_ROOT`）。

## 呼叫範例

```bash
python3 -m engine.api.cli defaults
python3 -m engine.api.cli push-subnets
python3 -m engine.api.cli node-decomm --node srv1 --dry-run
```
