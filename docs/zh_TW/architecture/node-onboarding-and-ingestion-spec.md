# 節點動態納管與除役規格（`lab-node`）

`bin/lab-node`（`engine/onboard.py`、`engine/ops/node.py`、`engine/ops/ssh_pty.py`）負責互動或無頭節點納管與除役：

- 呼叫 OpenSSH（加 `--` 分隔符）前強制驗證主機名稱（`is_safe_hostname`）與帳號（`is_safe_username`，`^[a-z_][a-z0-9_-]{0,31}$`）。
- 探測線上 OS 與能力事實並寫入 `conf/nodes/<hostname>.json`（對齊 `schema/nodes.cue` 之 `#NodesSnapshot`）。
- 由 `engine/classifier.py` 動態編譯最新 Inventory。
- 支援安全除役（`engine/api/cli.py node-decomm --dry-run`），L1 零 `print()` 輸出。
