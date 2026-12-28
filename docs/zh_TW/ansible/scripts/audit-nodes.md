# Linux 節點審計腳本（`audit-node-linux.py`）

[`ansible/scripts/audit-node-linux.py`](../../../../ansible/scripts/audit-node-linux.py) 為零依賴 Python 3 遙測採集器，輸出 OS、CPU、記憶體、磁碟、Docker 與 SSH `authorized_keys` 結構化 JSON 事實。

- 由 [`update-node-docs.yml`](../../../../ansible/playbooks/update-node-docs.yml) 與 `lab-discover` 調度執行。
- 產出供 CMDB 節點記錄與 Markdown 手冊渲染（`render-node-doc`）使用。
