# Package Management Playbooks

OpenLabOps splits package lifecycle management into three focused playbooks:

- [`collect-package-list.yml`](../../../ansible/playbooks/collect-package-list.yml) — Collects installed packages via `custom_package_facts.py`.
- [`sync-package-inventory.yml`](../../../ansible/playbooks/sync-package-inventory.yml) — Compares live state against `host_vars/`; read-only drift check by default (`apply_sync=false`).
- [`check-and-upgrade-packages.yml`](../../../ansible/playbooks/check-and-upgrade-packages.yml) — Checks available updates and performs operator-confirmed upgrades.
