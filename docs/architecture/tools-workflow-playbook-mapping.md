# Master Invocation Matrix: CLI / API → Workflows → Playbooks

High-level mapping between operator/automation entrypoints, Gitea Actions workflows (`.gitea/workflows/`), and Ansible playbooks (`ansible/playbooks/`).

| Entrypoint | Dispatch Mode | Workflow | Playbook |
| :--- | :--- | :--- | :--- |
| `lab-tools` / `lab-upgrade` | Gitea Dispatch / SSH | `deploy-ops-tools.yml` | `deploy-ops-tools.yml` |
| `lab-boot-sync` | Gitea Dispatch (`ci-bot`) | `deploy-ssh-keys.yml` | `deploy-node-ssh-keys.yml` |
| `generate-host-ssh-key` | Gitea Dispatch | `deploy-endpoint-key.yml` / `deploy-host-key.yml` | `deploy-endpoint-key.yml` / `deploy-host-key.yml` |
| `revoke-host-ssh-key` | Gitea Dispatch | `revoke-host-key.yml` | `revoke-host-key.yml` |
| `clean-authorized-keys` | Gitea Dispatch | `clean-authorized-keys.yml` | `clean-authorized-keys.yml` |
| `lab-ssh --rotate-ansible` | Gitea Dispatch | `rotate-ansible-keys.yml` | `rotate-ansible-keys.yml` |
| `lab-ssh --rotate-git` | Gitea Dispatch | `rotate-git-keys.yml` | — (Gitea/GitHub API) |
| `lab-git-watch` | Gitea Dispatch | `setup-git-watch.yml` | `setup-git-watch.yml` |
| `lab-tools sync-iac` | Manual Dispatch | `sync-package-inventory.yml` | `sync-package-inventory.yml` |
| `lab-pull` | Local Pull (`venv`) | — (outbound Git SSH) | `desktop-kde-setup.yml` (or target playbook) |
| `lab-export` | Local Export | — (allowlist copy) | — |
| `engine.api.cli` / `http.py` | Headless JSON / HTTP | — (L2 boundary) | Invokes L1 `engine/ops/*` |
