# OpenLabOps Ansible IaC 文件總覽

本目錄說明 `openlabops/ansible/` 中所有無狀態 Roles、Playbooks、Inventory 編譯與輔助腳本。

---

## 1. Roles（`ansible/roles/` — 共 7 個）

全數與 `schema/roles.cue` 對齊：

- `baseline` — 跨發行版 Python 自舉、基礎套件、sshd 強化與選配 2FA
- `users` — 宣告式使用者帳號與 sudoers 驗證
- `dotfiles` — Shell、編輯器與 SSH Client 設定
- `tools` — 標準 CLI 工具鏈部署與軟連結
- `docker_runtime` — Docker Compose 執行期與 post-push 觸發
- `ssh_keys` — 三階段零中斷金鑰輪換
- `kde_profile` — Push / Pull 對稱之 KDE Plasma 宣告式桌面設定對齊

---

## 2. Playbooks（`ansible/playbooks/` — 共 23 支）

`backup-node.yml`、`check-and-upgrade-packages.yml`、`clean-authorized-keys.yml`、`collect-package-list.yml`、`converge-baseline.yml`、`deploy-dotfiles.yml`、`deploy-endpoint-key.yml`、`deploy-host-key.yml`、`deploy-node-ssh-keys.yml`、`deploy-ops-tools.yml`、`deploy-systemd-timers.yml`、`desktop-kde-setup.yml`、`dev-environment.yml`、`endpoint-setup.yml`、`fetch-node-configs.yml`、`node-provisioning.yml`、`restore-node.yml`、`revoke-host-key.yml`、`rotate-ansible-keys.yml`、`setup-git-watch.yml`、`sync-package-inventory.yml`、`test-connectivity.yml`、`update-node-docs.yml`。

---

## 3. 相關指引

- [Roles 模組化規格](roles-modularization-spec.md)
- [Inventory 拓撲](inventory.md)
- [自訂套件事實模組](custom-package-facts.md)
- [Playbooks 總覽](playbooks/playbooks-overview.md)
