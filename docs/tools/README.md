# OpenLabOps Python CLI Toolchain (`tools/`)

Zero-dependency Python 3 standard-library CLI tools (`[INV-01]`).

---

## 1. Entrypoints (`tools/bin/` — 21 Commands)

| Command | Purpose |
| :--- | :--- |
| `lab-tools`, `lab-status`, `lab-info`, `lab-man` | Cluster console, health/audit dashboard, node detail viewer, manual browser |
| `lab-ssh`, `lab-node`, `lab-setup`, `lab-config` | SSH selector, dynamic node onboarding, setup wizard, local config sync |
| `lab-backup`, `lab-upgrade`, `lab-boot-sync`, `lab-git-watch` | Config backup, multi-node package upgrades, boot key sync guard, git drift watch |
| `lab-pull`, `lab-export` | Symmetric Pull mode runner (uses pinned full `ansible==11.4.0` in `/usr/local/bin/openlab/venv`) and allowlist exporter |
| `clean-authorized-keys`, `generate-host-ssh-key`, `revoke-host-ssh-key`, `render-node-doc`, `sync-ops-tools`, `sync-ssh-config`, `sync-ssh-keys` | Key lifecycle, doc rendering, and synchronization utilities |

---

## 2. Core Libraries (`tools/lib/core/`)

- **L0 Pure Functions**: `export_core.py`, `pull_core.py`, `status_core.py`, `upgrade_core.py`, `validators_core.py`
- **Shared Core Utilities**: `config.py`, `gitea_api.py`, `i18n.py`, `live_probe.py`, `lockout.py`, `version.py`, `yaml_parser.py`
- **UI Helpers**: `ui_curses.py`, `ui_menu.py`, `ui_theme.py`
