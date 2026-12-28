# 套件資訊管理規格

各節點明確安裝之套件由 [`ansible/library/custom_package_facts.py`](../../../ansible/library/custom_package_facts.py) 採集為純 JSON 事實（`[INV-04]`），並由 [`ansible/scripts/sync_host_package_vars.py`](../../../ansible/scripts/sync_host_package_vars.py) 比對 `ansible/host_vars/<hostname>.yml`。

- 漂移檢查預設唯讀（`sync-package-inventory.yml` 中 `apply_sync=false`）。
- 套件升級透過 `lab-upgrade` 或 `check-and-upgrade-packages.yml` 執行，並於完成後提醒需重開機節點（不擅自重啟）。
