# 套件管理劇本

OpenLabOps 將套件生命週期拆分為三支專責劇本：

- [`collect-package-list.yml`](../../../../ansible/playbooks/collect-package-list.yml) — 透過 `custom_package_facts.py` 採集已安裝套件清單。
- [`sync-package-inventory.yml`](../../../../ansible/playbooks/sync-package-inventory.yml) — 比對線上狀態與 `host_vars/`，預設唯讀（`apply_sync=false`）。
- [`check-and-upgrade-packages.yml`](../../../../ansible/playbooks/check-and-upgrade-packages.yml) — 探測可用更新並於確認後執行升級。
