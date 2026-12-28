---
id: four-tier-layering
title: Four-Tier Code Layering (L0–L3)
sidebar_position: 7
---

# Four-Tier Code Layering (`L0 / L1 / L2 / L3`)

OpenLabOps enforces a strict four-tier layering contract across all Python modules and CUE schemas so that core logic, automation APIs, and human UIs remain independently testable and reusable.

## Layer Definitions & Boundary Rules

| Layer | Invocation | Allowed | Forbidden |
| :--- | :--- | :--- | :--- |
| **L0 (Atomic Core)** | In-process `import` | Pure stateless computation, parsing, normalization, validation | File I/O, network calls, ANSI escape codes, `argparse`, `sys.exit()` |
| **L1 (Orchestration)** | In-process `import` | Composing L0, SSH/PTY, Gitea API, Ansible dispatch; returns `dict` or raises | `argparse`, `sys.exit()`, ANSI colors, `input()` |
| **L2 (Headless API / CLI)** | Cross-process (`CLI` / future `HTTP`) | Argument validation → call L1 → emit CUE-validated JSON + exit code | Interactive prompts, `curses`, ANSI colors, business logic |
| **L3 (Integrated UI / Roles)** | Human operator | Menus, colors, cards, dialogs, role-based consoles calling L2 | Direct business calculations or raw backend coupling |

## Complete Module Map

### L0 — Atomic Core
* `engine/core/classifier_core.py` — `OS_FAMILY_SIGNATURES`, node classification, `hosts.yml` rendering
* `engine/core/compiler_core.py` — lightweight template rendering and allowlist rules
* `engine/core/onboard_core.py` — hostname validation and node fact normalization
* `engine/core/text_core.py` — pure CJK/width text wrapping helpers
* `tools/lib/core/status_core.py` — git watch summary aggregation (zero ANSI)
* `tools/lib/core/upgrade_core.py` — `REMOTE_UPGRADE_CMDS`, `build_remote_upgrade_command()`, stage summary parser
* `tools/lib/core/validators_core.py` — `compute_git_blob_sha()`, YAML line validation, safe key name checks
* `tools/lib/core/export_core.py` — allowlisted Push/Pull config export & KDE exclusion rules

### L1 — Orchestration (`engine/ops/`)
* `engine/ops/base.py` — runtime paths, `is_openlab_mode()`, centralized cluster defaults (`get_default_*`)
* `engine/ops/node.py` — Push-mode subnet resolution, key revocation, node decommissioning
* `engine/ops/init.py` — Gitea HTTP wrapper, PAT validation, preflight checks, ephemeral key generation
* `engine/ops/fed.py` — `ci-bot` / `MASTER_TOKEN`, 4-repo bootstrap, baseline push, `fetch_gitea_runner_token()`
* `engine/ops/ssh_pty.py` — zero-dependency `pty` SSH automation & `parse_day0_manifest()`
* `engine/ops/deploy.py` — `export_site_manifest()`, `deploy_compose_service()`, `deploy_ops_tools_and_configs()`
* `engine/ops/rotate.py` — three-phase permanent SSH key handover (`run_key_rotation_handover()`)
* `engine/ops/probe.py` — existing SSH key connectivity & passwordless `sudo` verification
* `engine/ops/sync.py` — `compute_federation_diff()`, `sync_directory_tree()`
* `tools/lib/core/lockout.py` — pure `get_lockout_report()` (opt-in enforcement)

### L2 — Zero-UI Headless API (`engine/api/`)
* `engine/api/resp.py` — uniform `ok_payload()`, `err_payload()`, `emit_json()` envelope
* `engine/api/cli.py` — JSON subcommands: `defaults`, `net-detect`, `push-subnets`, `preflight`, `node-decomm`, `lockout`, `nodes`, `fed-diff`
* `engine/api/http.py` — zero-dependency stdlib HTTP JSON wrapper (`/health`, `/api/v1/<action>`)
* `tools/lib/lab_pull.py` & `tools/lib/lab_export.py` — symmetric Pull runner (`sparse-checkout` + isolated venv) and allowlisted export CLI

### L3 — Least-Privilege Role UI (`engine/ui/` & `tools/lib/`)
* `engine/ui/node.py` — read-only base (`defaults`, `lockout`, `nodes`)
* `engine/ui/console.py` — `node + pull set` (`net-detect`, `push-subnets`)
* `engine/ui/admin.py` — `node + full - pull set` (`preflight`, `node-decomm`)
* `engine/ui/wiz.py` — shared wizard banner, prompts, and node rescue dialog
* `tools/lib/status_ui.py` — terminal card rendering (`card_top`, `card_row`, `card_div`, `card_bot`)
