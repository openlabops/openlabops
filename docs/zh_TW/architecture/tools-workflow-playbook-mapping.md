# 全網調度對應總表：CLI / API → Workflows → Playbooks

操作與自動化入口、Gitea Actions 工作流（`.gitea/workflows/`）與 Ansible 劇本（`ansible/playbooks/`）之高階對應表。

| 入口工具 | 派發方式 | Workflow | Playbook |
| :--- | :--- | :--- | :--- |
| `lab-tools` / `lab-upgrade` | Gitea 派發 / SSH | `deploy-ops-tools.yml` | `deploy-ops-tools.yml` |
| `lab-boot-sync` | Gitea 派發（`ci-bot`） | `deploy-ssh-keys.yml` | `deploy-node-ssh-keys.yml` |
| `generate-host-ssh-key` | Gitea 派發 | `deploy-endpoint-key.yml` / `deploy-host-key.yml` | `deploy-endpoint-key.yml` / `deploy-host-key.yml` |
| `revoke-host-ssh-key` | Gitea 派發 | `revoke-host-key.yml` | `revoke-host-key.yml` |
| `clean-authorized-keys` | Gitea 派發 | `clean-authorized-keys.yml` | `clean-authorized-keys.yml` |
| `lab-ssh --rotate-ansible` | Gitea 派發 | `rotate-ansible-keys.yml` | `rotate-ansible-keys.yml` |
| `lab-ssh --rotate-git` | Gitea 派發 | `rotate-git-keys.yml` | —（Gitea/GitHub API） |
| `lab-git-watch` | Gitea 派發 | `setup-git-watch.yml` | `setup-git-watch.yml` |
| `lab-tools sync-iac` | 手動派發 | `sync-package-inventory.yml` | `sync-package-inventory.yml` |
| `lab-pull` | 本機 Pull（`venv`） | —（Outbound Git SSH） | `desktop-kde-setup.yml`（或指定劇本） |
| `lab-export` | 本機匯出 | —（白名單複製） | — |
| `engine.api.cli` / `http.py` | Headless JSON / HTTP | —（L2 邊界） | 呼叫 L1 `engine/ops/*` |
