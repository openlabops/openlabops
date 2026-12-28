# 孵化器與 Day-0 初始化規格（`lab-init`）

`bin/lab-init`（由 `engine/initialize.py` 與 L1 模組 `engine/ops/init.py`、`engine/ops/deploy.py`、`engine/ops/fed.py` 驅動）負責從零建置新叢集：

1. 於 `/tmp/` 暫存工作區（`[INV-11]`）互動收集站點參數（或透過 `--manifest` 載入）。
2. 建立 Gitea 組織、四庫聯邦、`CI-Dispatchers` 團隊、`ci-bot` Token（`["write:repository", "read:organization"]`，以 `0600` 原子寫入）與組織層級 `MASTER_TOKEN` Secret。
3. 編譯模板並推送基線至下游聯邦倉庫。
4. Pull 模式工作站透過 `scripts/install-pull-tool.sh` 於 `/usr/local/bin/openlab/venv` 鎖定安裝完整版 `ansible==11.4.0`。
