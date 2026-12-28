# Gitea Actions 工作流與 Composite Actions 指南

本文件規範 `openlabops` 全網 CI/CD 自動化之 **Code / Config 分離架構**、可重用 **Composite Actions**（`.gitea/actions/`）、安全硬化規則，以及 `.gitea/workflows/` 目前實際收錄之 **20 支工作流**。

---

## 1. 架構核心：Code 與 Config 解耦

- **Code（可重用邏輯）**：環境初始化、聯邦倉庫檢出、SSH 鑑權注入、Ansible 執行、Git 提交推送與金鑰生成，全數封裝於 `.gitea/actions/`。
- **Config（宣告式工作流）**：`.gitea/workflows/*.yml` 僅定義觸發條件、Runner 標籤（`runs-on: ansible`）、輸入驗證與參數注入。

---

## 2. Composite Actions 模組庫（`.gitea/actions/`）

| Action 名稱 | 路徑 | 用途說明 |
| :--- | :--- | :--- |
| **`setup-environment`** | `./.gitea/actions/setup-environment` | 安裝基礎工具鏈（`git`, `openssh-client`, `ansible`, `rsync`, `python3`）並收緊 `~/.ssh` 權限。 |
| **`checkout-federation`** | `./.gitea/actions/checkout-federation` | 使用 **`git -c http.extraheader="Authorization: Basic ..."`** 淺層檢出聯邦倉庫，避免 Token 寫入 URL 或 `.git/config`（相容內網 HTTP Gitea）。 |
| **`setup-ssh-auth`** | `./.gitea/actions/setup-ssh-auth` | 自 Secrets 庫提取管理私鑰至 `~/.ssh` 並賦予 `0600` 權限（符合 `[INV-02]`）。 |
| **`run-ansible-playbook`** | `./.gitea/actions/run-ansible-playbook` | 標準化 `ansible-playbook` 執行器；若有 `known_hosts` 或 `ANSIBLE_HOST_KEY_CHECKING` 則依設定啟用驗證，否則預設 `StrictHostKeyChecking=accept-new`。 |
| **`git-sync-commit`** | `./.gitea/actions/git-sync-commit` | 冪等性提交並推送（無變更則略過，自動附加 `[skip ci]`）。 |
| **`generate-key-pair`** | `./.gitea/actions/generate-key-pair` | 生成 `ed25519`（預設）或 `rsa` 金鑰對並設為 `0600`。 |
| **`execute-federation-playbook`** | `./.gitea/actions/execute-federation-playbook` | 一站式整合 Action，串接環境準備、倉庫檢出、SSH 注入與 Playbook 執行。 |

---

## 3. 安全硬化規則

1. **禁止 Token 寫入 Git URL / `.git/config`**：`checkout-federation` 一律使用 `http.extraheader`。
2. **派發輸入參數驗證**：凡接受 `workflow_dispatch` 輸入（`target_hosts`, `endpoint_name`, `hostname`, `action`, `limit`, `source_branch`, `admin_2fa_state`）之工作流，均前置執行 `Validate dispatch inputs` 正則白名單檢查並阻擋 `..`。
3. **受控 SSH 主機金鑰檢查**：`run-ansible-playbook` 不再寫死 `ANSIBLE_HOST_KEY_CHECKING="False"`。
4. **最小權限 `ci-bot` Token**：scopes 收斂至 `["write:repository", "read:organization"]`（Gitea 無獨立 `workflow` PAT scope，派發 Actions 需 `write:repository`），並透過 `CI-Dispatchers` 團隊實體隔離於 `openlab-workflows`。

---

## 4. 實際工作流矩陣（`.gitea/workflows/` 共 20 支）

| 工作流檔案 | 用途說明 |
| :--- | :--- |
| `clean-authorized-keys.yml` | 稽核並清理 `authorized_keys` 中過期或未授權公鑰。 |
| `deploy-endpoint-key.yml` | 分發端點工作站公鑰（`$hostname.pub`）。 |
| `deploy-host-key.yml` | 儲存並部署一般主機 SSH 公鑰。 |
| `deploy-ops-tools.yml` | 部署 `openlab-tools` CLI 並清理舊路徑 `.gitea_token`。 |
| `deploy-ssh-keys.yml` | 分發宣告式 SSH 公鑰至受控節點。 |
| `fetch-node-inventory.yml` | 採集節點遙測事實至庫存與設定檔。 |
| `harden-ssh-2fa.yml` | 管理 SSH 2FA 強化狀態。 |
| `pull-docker-compose.yml` | 拉取並滾動重啟 Docker Compose 服務。 |
| `register-node-fact.yml` | 註冊或更新單一節點 JSON 事實檔。 |
| `revoke-host-key.yml` | 吊銷並可選清除主機公鑰記錄。 |
| `rotate-ansible-keys.yml` | `ansible.key` 三階段零中斷輪換。 |
| `rotate-git-keys.yml` | 輪換 Git/Gitea 部署或使用者 SSH 金鑰。 |
| `setup-git-watch.yml` | 部署 `lab-git-watch` 自動化監控。 |
| `sync-federation.yml` | 自來源分支同步聯邦倉庫。 |
| `sync-node-config.yml` | 同步節點組態與 dotfiles。 |
| `sync-package-inventory.yml` | 手動套件清冊漂移比對與同步（預設 `apply_sync=false`）。 |
| `sync-workflow.yml` | 同步工作流與 Actions 至 `openlab-workflows`。 |
| `system-base-setup.yml` | 執行基礎作業系統與帳號初始化。 |
| `test-connectivity.yml` | 全網網路與 SSH 連通性矩陣檢測。 |
| `update-node-docs.yml` | 依節點事實生成或更新 Markdown 手冊。 |

---

## 5. 參數化預設值

- Gitea 主機：`${{ vars.GIT_HOST || 'gitea.lab' }}`
- 組織名稱：`${{ vars.ORG_NAME || 'OpenLabOps' }}`
- 權杖回退：`${{ secrets.MASTER_TOKEN || secrets.BOT_TOKEN }}`
