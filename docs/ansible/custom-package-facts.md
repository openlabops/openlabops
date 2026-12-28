# Custom Package Facts Module (`custom_package_facts.py`)

[`ansible/library/custom_package_facts.py`](../../ansible/library/custom_package_facts.py) is a zero-dependency Python Ansible module that collects explicitly installed packages across Linux distributions into structured JSON facts.

- Used by [collect-package-list.yml](../../ansible/playbooks/collect-package-list.yml) and [sync-package-inventory.yml](../../ansible/playbooks/sync-package-inventory.yml).
- Supports native package managers (`pacman`, `apt`, `dnf`, `apk`, `tdnf`, `zypper`) without external Python dependencies (`[INV-01]`).
