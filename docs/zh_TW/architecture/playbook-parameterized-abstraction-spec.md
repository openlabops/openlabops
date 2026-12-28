# 劇本參數抽象化規格

所有 Playbook 與可重用 Composite Actions 禁止寫死站點主機名稱、網域、IP 或實體金鑰檔名：

- 標準金鑰角色（`ansible`, `user`, `git`）於 `conf/openlab.manifest.yml` 映射並由 `schema/keys.cue` 校驗。
- 網段 CIDR 與 `push_subnets` / `push_source_ips` 邊界由 `schema/network.cue` 校驗。
- Gitea Actions 輸入參數於傳入 Ansible 前一律經 `Validate dispatch inputs` 正則白名單驗證。
