# Ansible Roles 模組化規格書

本規格書定義 `openlabops/ansible/roles/` 內之 **7 大無狀態角色**，全數與 [schema/roles.cue](../../../schema/roles.cue) 保持一致。

---

## 1. 設計原則

- **無狀態角色（Stateless Roles）**：角色僅定義任務邏輯與安全預設值（`defaults/main.yml`），站點參數由 Manifest、`group_vars/` 或 `--extra-vars` 注入。
- **發行版自適應（Distro-Aware）**：支援 Arch Linux、Debian/Ubuntu、Oracle Linux/RHEL、Alpine Linux、VMware Photon OS 與 openSUSE。
- **嚴格冪等性**：透過 `stat`、`when`、`creates` 與 Handlers 確保重複執行安全。

---

## 2. 7 大標準角色

| 角色名稱 | 路徑 | 職責說明 | 支援目標 |
| :--- | :--- | :--- | :--- |
| **`baseline`** | `ansible/roles/baseline/` | 跨發行版 Python 自舉、基礎套件、時區、sshd 強化與選配 2FA | `dev`, `servers`, `desktops` |
| **`users`** | `ansible/roles/users/` | 宣告式帳號、`visudo` 驗證 sudoers、含 `from="..."` 之 `authorized_keys` | `dev`, `servers`, `desktops` |
| **`dotfiles`** | `ansible/roles/dotfiles/` | Shell、編輯器與 SSH Client 設定 | `dev`, `servers`, `desktops` |
| **`tools`** | `ansible/roles/tools/` | 部署 CLI 工具鏈至 `/usr/local/bin/openlab/` 與全域軟連結 | `dev`, `servers`, `desktops` |
| **`docker_runtime`** | `ansible/roles/docker_runtime/` | Docker Compose 目錄與 post-push 重載 Hook | `servers`, `dev` |
| **`ssh_keys`** | `ansible/roles/ssh_keys/` | 持久化優先三階段金鑰輪換（`add_new_key` → `verify_new_key` → `remove_old_key`） | `dev`, `servers`, `desktops` |
| **`kde_profile`** | `ansible/roles/kde_profile/` | Push / Pull 對稱 KDE Plasma 宣告式設定對齊（`kwriteconfig6`, `layout.js`, `konsole`） | `desktops` |

---

## 3. 語法驗證

`ansible/playbooks/` 全部 **23 支 Playbook** 均納入 CI 驗證（`.github/workflows/ci.yml`）：

```bash
ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i "localhost," --syntax-check ansible/playbooks/*.yml
```
