# 工具鏈安裝規格

- **標準 Push 端點**：零外部 Python 相依（`[INV-01]`），透過 `scripts/install.sh` 或 `ansible/playbooks/deploy-ops-tools.yml` 部署。
- **對稱式 Pull 端點**：執行 `scripts/install-pull-tool.sh` 於 `/usr/local/bin/openlab/venv` 鎖定安裝完整版 **`ansible==11.4.0`**，並連結 `lab-pull` 與 `lab-export` 至 `/usr/local/bin/`。
