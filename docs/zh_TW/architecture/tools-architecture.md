# CLI 工具與 L0–L3 四層架構

OpenLabOps 控制平面與 CLI 工具鏈嚴格遵循 **100% Python 標準庫零依賴**（`[INV-01]`）與 **L0 / L1 / L2 / L3 四層架構**（`[INV-14]`）。

---

## 1. 分層邊界

| 層級 | 位置 | 合約要求 |
| :--- | :--- | :--- |
| **L0（原子核心）** | `engine/core/*_core.py`, `tools/lib/core/{export_core,pull_core,status_core,upgrade_core,validators_core}.py` | 無狀態純函式；零 I/O、零網路、零 ANSI、零 CLI 耦合。 |
| **L1（領域編排）** | `engine/ops/*.py`, `tools/lib/core/lockout.py` | 組合呼叫 L0；回傳 dict 或拋例外；零 `argparse`、`sys.exit()` 或 `print()`。 |
| **L2（Headless API / CLI）** | `engine/api/{resp,cli,http}.py` | 輸出對齊 `schema/l2_cli.cue` 之 JSON；零 UI/`input()`/ANSI。`http.py` 強制 Bearer 認證、`Host` 檢查、`1 MiB` 上限與 `base_dir` 白名單。 |
| **L3（人類互動 UI）** | `engine/ui/{node,console,admin,wiz}.py`, `tools/lib/status_ui.py` | 依最小權限角色區分介面（`node`, `console`, `admin`）。 |

---

## 2. Pull 與匯出工具（`lab-pull` / `lab-export`）

- `tools/lib/core/pull_core.py`（L0）與 `tools/lib/lab_pull.py`：稀疏淺層 clone（`--depth 1 --filter=blob:none`），阻擋 playbook 路徑穿越與 Git flag 注入（`--`），extra vars 改用 JSON 傳遞。
- `tools/lib/core/export_core.py`（L0）與 `tools/lib/lab_export.py`：統一白名單匯出工具，目錄複製時忽略 symlink 與排除路徑。
- `scripts/install-pull-tool.sh`：於 `/usr/local/bin/openlab/venv` 安裝鎖定版本之完整版 `ansible==11.4.0`。

---

## 3. 驗證基準

- 靜態與契約檢查：`python3 -m compileall`、`bash -n`、`cue vet ./schema/`、`cue vet -d '#NodesSnapshot' ./schema/ conf/nodes/current.json`。
- 單元測試：`python3 -m unittest discover -s tests/unit -t .`（`openlabops` 目前 **84 項通過**）。
