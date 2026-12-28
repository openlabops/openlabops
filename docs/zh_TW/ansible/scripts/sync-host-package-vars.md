# 主機套件變數同步腳本（`sync_host_package_vars.py`）

[`ansible/scripts/sync_host_package_vars.py`](../../../../ansible/scripts/sync_host_package_vars.py) 比對節點實測套件事實與宣告式 `ansible/host_vars/<hostname>.yml` 檔案。

- 由 [`sync-package-inventory.yml`](../../../../ansible/playbooks/sync-package-inventory.yml) 呼叫。
- 預設唯讀輸出漂移報表；僅於明確傳入 `apply_sync=true` 時才寫入檔案。
