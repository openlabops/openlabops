# 自訂套件事實模組（`custom_package_facts.py`）

[`ansible/library/custom_package_facts.py`](../../../ansible/library/custom_package_facts.py) 為零依賴 Python Ansible 模組，用於跨發行版採集明確安裝之套件並輸出結構化 JSON 事實。

- 供 [collect-package-list.yml](../../../ansible/playbooks/collect-package-list.yml) 與 [sync-package-inventory.yml](../../../ansible/playbooks/sync-package-inventory.yml) 呼叫。
- 支援原生套件管理器（`pacman`, `apt`, `dnf`, `apk`, `tdnf`, `zypper`），無外部 Python 套件相依（`[INV-01]`）。
