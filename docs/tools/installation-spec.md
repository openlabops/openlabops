# Toolchain Installation Specification

- **Standard Push Endpoints**: Zero external Python dependencies (`[INV-01]`), installed via `scripts/install.sh` or `ansible/playbooks/deploy-ops-tools.yml`.
- **Symmetric Pull Endpoints**: Run `scripts/install-pull-tool.sh` to create `/usr/local/bin/openlab/venv` with pinned full **`ansible==11.4.0`** and link `lab-pull` and `lab-export` into `/usr/local/bin/`.
