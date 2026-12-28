# Host Package Vars Sync Script (`sync_host_package_vars.py`)

[`ansible/scripts/sync_host_package_vars.py`](../../../ansible/scripts/sync_host_package_vars.py) reconciles observed package facts against declarative `ansible/host_vars/<hostname>.yml` files.

- Invoked by [`sync-package-inventory.yml`](../../../ansible/playbooks/sync-package-inventory.yml).
- Defaults to dry-run / read-only drift reporting; writes occur only when `apply_sync=true` is explicitly passed.
