# 測試沙箱與 Dagger 環境規格

所有整合測試皆直接驅動正式生產工具（`[INV-09]`），並於 `/tmp/` 暫存工作區（`[INV-11]`）與獨立沙箱網域（`mock-gitea`, `gitea.mock`）內執行。

- **單元測試**：`python3 -m unittest discover -s tests/unit -t .`（`openlabops` 目前 **84 項通過**）。
- **CUE 契約驗證**：`cue vet ./schema/` 與 `cue vet -d '#NodesSnapshot' ./schema/ conf/nodes/current.json`。
- **Docker 沙箱（`lab-test`）**：`tests/sandbox/docker-compose.yml` 啟動 `mock-console`、`mock-gitea`、Act Runner 與多發行版目標（`arch`, `debian`, `alpine`, `photon`, `oracle`）。
- **Dagger E2E**：`tests/e2e/test_dagger.py`。
- **災難復原演練（DR Drill）**：`tests/sandbox/dr_drill.sh` 驗證備份 → 模擬抹除 → `restore-node.yml` 之 SHA-256 位元一致還原。
