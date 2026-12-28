# 模板編譯器與中性角色規格

`engine/compiler.py` 讀取 `conf/openlab.manifest.yml` 之站點參數渲染 `templates/` 中性樣板，產出下游 Ansible 組態、宣告檔與工作流。

- **7 大中性角色**（`schema/roles.cue`）：`baseline`、`users`、`dotfiles`、`tools`、`docker_runtime`、`ssh_keys`、`kde_profile`。
- **禁止單體 `site.yml`**：Playbook 依任務生命週期組合所需角色。
- **L2 契約**（`schema/l2_cli.cue`）：統一規範 JSON 輸出，涵蓋 `#EngineApiResponse`、`#PullOutput` 與 `#ExportOutput`。
