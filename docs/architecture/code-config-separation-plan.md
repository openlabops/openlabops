# Code + Config Separation Plan

OpenLabOps separates immutable framework code from site-specific intent and dynamic node facts (`[INV-03]`):

- **Tier 1 (`core`)**: `conf/core.manifest.yml` and `schema/*.cue` — immutable contracts, 4-repo federation model, and canonical key roles.
- **Tier 2 (`site`)**: `conf/openlab.manifest.yml` — site-specific parameters collected interactively by `lab-init` or provided via `--manifest`.
- **Tier 3 (`node`)**: `conf/nodes/*.json` — live telemetry facts compiled dynamically into `ansible/inventory/hosts.yml` by `engine/classifier.py`.

Downstream repositories isolate blast radius: `openlab-operations` (playbooks/tools), `openlab-workflows` (CI/CD dispatch, `ci-bot` only), `openlab-configs` (CMDB telemetry), and `openlab-secrets` (keys/secrets).
