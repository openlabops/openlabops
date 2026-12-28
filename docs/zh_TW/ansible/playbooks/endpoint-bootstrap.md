# 端點自舉劇本（`endpoint-setup.yml`）

[`ansible/playbooks/endpoint-setup.yml`](../../../../ansible/playbooks/endpoint-setup.yml) 負責於端點工作站部署零依賴 `openlab-tools` CLI 工具鏈。

- 對稱式 **Pull 模式** 工作站請使用 `scripts/install-pull-tool.sh`（於 `/usr/local/bin/openlab/venv` 鎖定安裝完整版 `ansible==11.4.0`）搭配 `lab-pull` 與 `lab-export`。
- 開發機與 CI 沙箱初始化請使用 `./bin/lab-dev-setup`（[`ansible/playbooks/dev-environment.yml`](../../../../ansible/playbooks/dev-environment.yml)）。
