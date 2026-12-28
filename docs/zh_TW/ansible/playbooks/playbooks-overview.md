# Playbooks 總覽（`ansible/playbooks/` 共 23 支）

以下為 `openlabops/ansible/playbooks/` 實際收錄之全部 **23 支 Playbook**。

| Playbook | 用途說明 |
| :--- | :--- |
| [backup-node.yml](../../../../ansible/playbooks/backup-node.yml) | 宣告式節點設定備份（支援 DR 演練）。 |
| [check-and-upgrade-packages.yml](../../../../ansible/playbooks/check-and-upgrade-packages.yml) | 跨發行版套件更新探測與升級。 |
| [clean-authorized-keys.yml](../../../../ansible/playbooks/clean-authorized-keys.yml) | 稽核並清理過期或未授權 `authorized_keys`。 |
| [collect-package-list.yml](../../../../ansible/playbooks/collect-package-list.yml) | 採集非純相依套件清冊至 CMDB。 |
| [converge-baseline.yml](../../../../ansible/playbooks/converge-baseline.yml) | 收斂基礎作業系統、SSH 與工具鏈狀態。 |
| [deploy-dotfiles.yml](../../../../ansible/playbooks/deploy-dotfiles.yml) | 部署 Shell、編輯器與 SSH Client 設定。 |
| [deploy-endpoint-key.yml](../../../../ansible/playbooks/deploy-endpoint-key.yml) | 分發端點工作站公鑰（`$hostname.pub`）。 |
| [deploy-host-key.yml](../../../../ansible/playbooks/deploy-host-key.yml) | 部署一般主機 SSH 公鑰。 |
| [deploy-node-ssh-keys.yml](../../../../ansible/playbooks/deploy-node-ssh-keys.yml) | 部署節點 SSH 金鑰材料。 |
| [deploy-ops-tools.yml](../../../../ansible/playbooks/deploy-ops-tools.yml) | 部署 `openlab-tools` CLI 並清理舊 `~/.gitea_token` 殘留（涵蓋 `ansible_user` 與 `target_account`）。 |
| [deploy-systemd-timers.yml](../../../../ansible/playbooks/deploy-systemd-timers.yml) | 部署排程 systemd timers。 |
| [desktop-kde-setup.yml](../../../../ansible/playbooks/desktop-kde-setup.yml) | 宣告式套用 `kde_profile`（Push / Pull 對稱模式）。 |
| [dev-environment.yml](../../../../ansible/playbooks/dev-environment.yml) | 開發者工作站一鍵初始化（`./bin/lab-dev-setup`）。 |
| [endpoint-setup.yml](../../../../ansible/playbooks/endpoint-setup.yml) | 端點初始化劇本。 |
| [fetch-node-configs.yml](../../../../ansible/playbooks/fetch-node-configs.yml) | 抓取節點 dotfiles 至 `openlab-configs`。 |
| [node-provisioning.yml](../../../../ansible/playbooks/node-provisioning.yml) | 多階段伺服器完整建置（`baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`）。 |
| [restore-node.yml](../../../../ansible/playbooks/restore-node.yml) | 災難復原回填（DR 演練 SHA-256 校驗）。 |
| [revoke-host-key.yml](../../../../ansible/playbooks/revoke-host-key.yml) | 吊銷並移除全網端點公鑰。 |
| [rotate-ansible-keys.yml](../../../../ansible/playbooks/rotate-ansible-keys.yml) | `ansible.key` 三階段零中斷輪換（`add_new_key`, `verify_new_key`, `remove_old_key`）。 |
| [setup-git-watch.yml](../../../../ansible/playbooks/setup-git-watch.yml) | 部署 `lab-git-watch` 漂移監控。 |
| [sync-package-inventory.yml](../../../../ansible/playbooks/sync-package-inventory.yml) | 比對套件漂移並可選回寫 `host_vars/`。 |
| [test-connectivity.yml](../../../../ansible/playbooks/test-connectivity.yml) | 網路與 SSH 連通性矩陣測試。 |
| [update-node-docs.yml](../../../../ansible/playbooks/update-node-docs.yml) | 採集遙測事實並更新節點 Markdown 手冊。 |
