# Dotfiles 部署劇本（`deploy-dotfiles.yml`）

[`ansible/playbooks/deploy-dotfiles.yml`](../../../../ansible/playbooks/deploy-dotfiles.yml) 套用無狀態 `dotfiles` 角色，於目標主機同步 Shell、編輯器與 SSH Client 設定。

- 搭配反向抓取劇本：[`ansible/playbooks/fetch-node-configs.yml`](../../../../ansible/playbooks/fetch-node-configs.yml)。
- KDE Plasma 宣告式桌面設定請參見 [`ansible/playbooks/desktop-kde-setup.yml`](../../../../ansible/playbooks/desktop-kde-setup.yml)（`kde_profile` 角色）。
