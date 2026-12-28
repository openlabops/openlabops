# Gitea Actions Workflows & Composite Actions Guide

This guide documents the **Code/Config separation** model, reusable **Composite Actions** (`.gitea/actions/`), security hardening rules, and all **20 workflows** currently shipped in `openlabops/.gitea/workflows/`.

---

## 1. Architecture: Code / Config Separation

- **Code (Reusable Logic)**: Environment setup, federation checkout, SSH auth injection, Ansible execution, Git commit/push, and key generation are encapsulated in `.gitea/actions/`.
- **Config (Declarative Workflows)**: Files in `.gitea/workflows/*.yml` declare only triggers, runner labels (`runs-on: ansible`), input validation, and action parameters.

---

## 2. Composite Actions (`.gitea/actions/`)

| Action | Path | Purpose |
| :--- | :--- | :--- |
| **`setup-environment`** | `./.gitea/actions/setup-environment` | Installs base toolchain (`git`, `openssh-client`, `ansible`, `rsync`, `python3`) and locks down `~/.ssh` permissions. |
| **`checkout-federation`** | `./.gitea/actions/checkout-federation` | Shallow-clones federation repos using **`git -c http.extraheader="Authorization: Basic ..."`** so tokens are never written to URLs or `.git/config` (compatible with internal HTTP Gitea). |
| **`setup-ssh-auth`** | `./.gitea/actions/setup-ssh-auth` | Injects required private keys from Secrets repo into `~/.ssh` with mode `0600` (`[INV-02]`). |
| **`run-ansible-playbook`** | `./.gitea/actions/run-ansible-playbook` | Standardized `ansible-playbook` runner. Enables host-key checking when `known_hosts` or `ANSIBLE_HOST_KEY_CHECKING` is set; otherwise defaults to `StrictHostKeyChecking=accept-new`. |
| **`git-sync-commit`** | `./.gitea/actions/git-sync-commit` | Idempotent commit & push (skips if no changes, appends `[skip ci]`). |
| **`generate-key-pair`** | `./.gitea/actions/generate-key-pair` | Generates `ed25519` (default) or `rsa` key pairs with mode `0600`. |
| **`execute-federation-playbook`** | `./.gitea/actions/execute-federation-playbook` | One-step wrapper composing environment setup, checkout, SSH auth, and playbook execution. |

---

## 3. Security Hardening Rules

1. **No Tokens in Git URLs / `.git/config`**: `checkout-federation` uses `http.extraheader` instead of `http://oauth2:<token>@host/...`.
2. **Dispatch Input Validation**: Workflows accepting `workflow_dispatch` inputs (`target_hosts`, `endpoint_name`, `hostname`, `action`, `limit`, `source_branch`, `admin_2fa_state`) run a `Validate dispatch inputs` step with strict allowlist regexes and reject `..`.
3. **Controlled SSH Host Key Checking**: `run-ansible-playbook` no longer hardcodes `ANSIBLE_HOST_KEY_CHECKING="False"`.
4. **Least-Privilege `ci-bot` Token**: Scoped to `["write:repository", "read:organization"]` (Gitea has no standalone `workflow` PAT scope; `write:repository` is required for Actions dispatch) and isolated to `openlab-workflows` via the `CI-Dispatchers` team.

---

## 4. Actual Workflows Matrix (20 Workflows in `.gitea/workflows/`)

| Workflow File | Purpose |
| :--- | :--- |
| `clean-authorized-keys.yml` | Audit and clean stale/unauthorized entries in `authorized_keys`. |
| `deploy-endpoint-key.yml` | Deploy an endpoint workstation public key (`$hostname.pub`). |
| `deploy-host-key.yml` | Save and deploy a generic host SSH public key. |
| `deploy-ops-tools.yml` | Deploy `openlab-tools` CLI and clean legacy `.gitea_token` paths. |
| `deploy-ssh-keys.yml` | Distribute declarative SSH public keys across managed nodes. |
| `fetch-node-inventory.yml` | Collect node telemetry facts into inventory/configs. |
| `harden-ssh-2fa.yml` | Manage SSH 2FA hardening state. |
| `pull-docker-compose.yml` | Pull and reload Docker Compose stacks. |
| `register-node-fact.yml` | Register or update a single node JSON fact record. |
| `revoke-host-key.yml` | Revoke and optionally purge a host public key. |
| `rotate-ansible-keys.yml` | Three-phase zero-downtime rotation for `ansible.key`. |
| `rotate-git-keys.yml` | Rotate Git/Gitea deploy/user SSH keys. |
| `setup-git-watch.yml` | Deploy `lab-git-watch` automation. |
| `sync-federation.yml` | Synchronize federation repositories from source branch. |
| `sync-node-config.yml` | Synchronize node configurations and dotfiles. |
| `sync-package-inventory.yml` | Manual drift check / sync for package inventory (`apply_sync=false` default). |
| `sync-workflow.yml` | Synchronize workflows and actions into `openlab-workflows`. |
| `system-base-setup.yml` | Run baseline OS and account provisioning. |
| `test-connectivity.yml` | Network & SSH connectivity matrix check. |
| `update-node-docs.yml` | Generate/update node Markdown documentation from facts. |

---

## 5. Parameterization Defaults

- Gitea Host: `${{ vars.GIT_HOST || 'gitea.lab' }}`
- Organization: `${{ vars.ORG_NAME || 'OpenLabOps' }}`
- Token Fallback: `${{ secrets.MASTER_TOKEN || secrets.BOT_TOKEN }}`
