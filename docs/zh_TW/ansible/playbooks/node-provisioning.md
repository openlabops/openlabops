# 新節點佈署劇本（`node-provisioning.yml`）

[`ansible/playbooks/node-provisioning.yml`](../../../../ansible/playbooks/node-provisioning.yml) 對新納管之 Linux 伺服器執行多階段初始化（`baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`）。

- 自動化帳號之 `authorized_keys` 保留 `from="..."` 來源 IP 限制。
- 所有任務皆符合冪等性，由編譯後庫存驅動（`conf/nodes/*.json` → `ansible/inventory/hosts.yml`）。
