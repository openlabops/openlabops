# Ansible IaC 架構總覽（`openlabops`）

OpenLabOps 的 Ansible 自動化以 **7 大無狀態 Roles**、**23 支 Playbooks**、動態 JSON 遙測編譯與集中式 **Gitea Act Runner** 執行為核心。

---

## 1. 核心原則

- **端點零 Ansible 依賴（Push 模式）**：受控節點與工作站僅需零依賴 Python 3 CLI 工具（`[INV-01]`）；中央自動化一律於 Gitea Act Runner 容器內執行。
- **Pull 模式隔離例外**：Pull 端點由 `scripts/install-pull-tool.sh` 於 `/usr/local/bin/openlab/venv` 一次性安裝鎖定版本之完整版 **`ansible==11.4.0`**（不動系統 Python），供 `lab-pull` 呼叫。
- **無狀態 Roles 與禁止單體 `site.yml`**：劇本組合定義於 [schema/roles.cue](../../../schema/roles.cue) 之 7 大角色（`baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`, `ssh_keys`, `kde_profile`）。
- **動態 Inventory 編譯**：`engine/classifier.py` 以純 Python 標準庫將 `conf/nodes/*.json` 編譯至 `ansible/inventory/hosts.yml`（執行期零 CUE 依賴）。

---

## 2. 目錄配置

- `ansible/roles/` — 7 個無狀態角色
- `ansible/playbooks/` — 23 支劇本（詳見 [playbooks-overview.md](../ansible/playbooks/playbooks-overview.md)）
- `ansible/group_vars/` — 群組共享變數（`all.yml`, `servers.yml`, 各 distro 群組）
- `ansible/host_vars/` — 主機專屬覆寫
- `ansible/scripts/` — 稽核、同步與 Hook 輔助腳本

---

## 3. 驗證與安全邊界

- 所有劇本於 `.github/workflows/ci.yml` 通過 `ansible-playbook -i "localhost," --syntax-check`。
- Workflow 執行使用 `http.extraheader`（Token 不入 Git URL）、`Validate dispatch inputs` 正則白名單與受控 SSH 主機金鑰檢查（`known_hosts` / `accept-new`）。
