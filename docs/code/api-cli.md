# `engine/api/` — L2 Zero-UI Headless API / CLI Contract Layer

- **Layer**: L2 (Headless API / CLI Contract Layer)
- **Role**: Cross-process stable contract boundary for **AI Agents, CI Workflows, automation scripts, Web frontends, and L3 UI**.
- **Boundary Rules**: **Zero UI, zero `input()`, zero ANSI colors, zero `curses`/`BSDDialog`**; always emits a single JSON object `{ok, action, data, error}` with standard exit codes (`0` ok / `1` error).

## Files

| File | Purpose |
| :--- | :--- |
| `engine/api/resp.py` | Uniform JSON response helpers (`ok_payload`, `err_payload`, `emit_json`) |
| `engine/api/cli.py` | Headless CLI entry (arg parsing -> `engine.ops.*` -> JSON output) |
| `engine/api/http.py` | Zero-dependency stdlib HTTP JSON API wrapper (`ThreadingHTTPServer`, default `127.0.0.1:8787`) |

## HTTP API Security Contract (`engine/api/http.py`)

- **Bearer Token Auth**: All `/api/v1/*` endpoints (except `GET /health`) require `Authorization: Bearer <token>` (loaded from `--token-file`, `LAB_API_TOKEN`, or auto-generated to a `0600` temp file; compared via `hmac.compare_digest`).
- **Host Header Validation**: Allows `127.0.0.1`, `localhost`, and `[::1]` only (prevents DNS rebinding / CSRF).
- **Body Size Limit**: `Content-Length` must be a non-negative integer `<= 1 MiB` (`1048576` bytes); returns `413 PAYLOAD_TOO_LARGE` when exceeded.
- **Path Restriction**: `fed-diff` `base_dir` must resolve within the allowed workspace root (defaults to the repository parent directory or `LAB_API_ALLOWED_ROOT`).

## Usage

```bash
python3 -m engine.api.cli defaults
python3 -m engine.api.cli push-subnets
python3 -m engine.api.cli node-decomm --node srv1 --dry-run
```
