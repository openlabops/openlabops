# Package Information Management Specification

Explicitly installed packages are collected per node via [`ansible/library/custom_package_facts.py`](../../ansible/library/custom_package_facts.py) as pure JSON facts (`[INV-04]`) and compared against `ansible/host_vars/<hostname>.yml` via [`ansible/scripts/sync_host_package_vars.py`](../../ansible/scripts/sync_host_package_vars.py).

- Drift checks default to read-only (`apply_sync=false` in `sync-package-inventory.yml`).
- Package upgrades run through `lab-upgrade` or `check-and-upgrade-packages.yml` with explicit operator confirmation and reboot-required detection.
