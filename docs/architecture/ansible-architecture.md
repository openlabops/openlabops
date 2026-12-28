# Ansible IaC Architecture (`openlabops`)

OpenLabOps organizes Ansible automation around **7 stateless roles**, **23 playbooks**, dynamic JSON telemetry compilation, and centralized execution inside a **Gitea Act Runner**.

---

## 1. Core Principles

- **Zero Ansible on Endpoints**: Managed hosts and operator workstations run zero-dependency Python 3 CLI tools (`[INV-01]`). Central automation runs in the Gitea Act Runner container.
- **Pull Mode Exception (Isolated venv)**: On Pull-mode workstations, `scripts/install-pull-tool.sh` provisions a pinned full **`ansible==11.4.0`** inside `/usr/local/bin/openlab/venv` (never touching system Python) invoked by `lab-pull`.
- **Stateless Roles & No Monolithic `site.yml`**: Playbooks compose the 7 roles defined in [schema/roles.cue](../../schema/roles.cue) (`baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`, `ssh_keys`, `kde_profile`).
- **Dynamic Inventory Compilation**: `engine/classifier.py` compiles `conf/nodes/*.json` into `ansible/inventory/hosts.yml` using pure Python standard library (zero runtime CUE dependency).

---

## 2. Directory Layout

- `ansible/roles/` — 7 stateless roles
- `ansible/playbooks/` — 23 playbooks (see [playbooks-overview.md](../ansible/playbooks/playbooks-overview.md))
- `ansible/group_vars/` — shared group defaults (`all.yml`, `servers.yml`, distro groups)
- `ansible/host_vars/` — per-host overrides
- `ansible/scripts/` — audit, sync, and hook helper scripts

---

## 3. Verification & Safety

- All playbooks pass `ansible-playbook -i "localhost," --syntax-check` in `.github/workflows/ci.yml`.
- Workflow execution uses `http.extraheader` (no tokens in Git URLs), `Validate dispatch inputs` allowlist regexes, and controlled SSH host-key checking (`known_hosts` / `accept-new`).
