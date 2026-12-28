# Incubator & Day-0 Initialization Specification (`lab-init`)

`bin/lab-init` (backed by `engine/initialize.py` and L1 modules `engine/ops/init.py`, `engine/ops/deploy.py`, `engine/ops/fed.py`) bootstraps a fresh cluster from a clean slate:

1. Collects site parameters interactively (or loads `--manifest`) inside an ephemeral `/tmp/` workspace (`[INV-11]`).
2. Provisions Gitea organization, 4-repo federation, `CI-Dispatchers` team, `ci-bot` token (`["write:repository", "read:organization"]`, written atomically with mode `0600`), and org-level `MASTER_TOKEN` secret.
3. Compiles templates and pushes initial baselines to the downstream federation.
4. For Pull-mode workstations, installs pinned full `ansible==11.4.0` into `/usr/local/bin/openlab/venv` via `scripts/install-pull-tool.sh`.
