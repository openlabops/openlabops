# CLI Tools & Four-Tier Layering Architecture

The OpenLabOps control plane and CLI toolchain follow strict **zero-dependency Python 3 standard library** (`[INV-01]`) and **L0 / L1 / L2 / L3 layering** (`[INV-14]`).

---

## 1. Layer Boundaries

| Layer | Location | Contract |
| :--- | :--- | :--- |
| **L0 (Atomic Core)** | `engine/core/*_core.py`, `tools/lib/core/{export_core,pull_core,status_core,upgrade_core,validators_core}.py` | Pure stateless functions; zero I/O, network, ANSI, or CLI coupling. |
| **L1 (Orchestration)** | `engine/ops/*.py`, `tools/lib/core/lockout.py` | Composes L0; returns structured dicts or raises; zero `argparse`, `sys.exit()`, or `print()`. |
| **L2 (Headless API / CLI)** | `engine/api/{resp,cli,http}.py` | Emits CUE-validated JSON (`schema/l2_cli.cue`); zero UI/`input()`/ANSI. `http.py` enforces Bearer token auth, `Host` check, `1 MiB` body cap, and `base_dir` scoping. |
| **L3 (Human UI)** | `engine/ui/{node,console,admin,wiz}.py`, `tools/lib/status_ui.py` | Role-scoped terminal/TUI presentation (`node`, `console`, `admin`). |

---

## 2. Pull & Export Tools (`lab-pull` / `lab-export`)

- `tools/lib/core/pull_core.py` (L0) & `tools/lib/lab_pull.py`: Sparse shallow clone (`--depth 1 --filter=blob:none`), rejects playbook traversal (`..`/absolute paths) and Git flag injection (`--`), passes extra vars as JSON.
- `tools/lib/core/export_core.py` (L0) & `tools/lib/lab_export.py`: Unified allowlist exporter; ignores symlinks and excluded subpaths during directory copy.
- `scripts/install-pull-tool.sh`: Provisions `/usr/local/bin/openlab/venv` with pinned full `ansible==11.4.0`.

---

## 3. Verification

- Static/contract checks: `python3 -m compileall`, `bash -n`, `cue vet ./schema/`, `cue vet -d '#NodesSnapshot' ./schema/ conf/nodes/current.json`.
- Unit tests: `python3 -m unittest discover -s tests/unit -t .` (`84` tests passing in `openlabops`).
