# CI/CD 機密變數與 Token 權限邊界規格（`action-secrets-spec.md`）

本規格定義 OpenLabOps 的 Gitea Actions Secrets、最小權限 `ci-bot` Token scopes、端點存放路徑與內網 HTTP 威脅模型。

---

## 1. 雙層 Token 架構

| Secret / Token | 存放位置 | 帳號 | 權限 / Scopes | 爆炸半徑 |
| :--- | :--- | :--- | :--- | :--- |
| **`MASTER_TOKEN`** | **僅存於** Gitea 組織 Actions Secrets（嚴禁落地至端點） | 組織管理員（`labadmin`） | Full Admin（`all`） | 僅供 Runner 內跨庫檢出與金鑰輪替 API 使用 |
| **`BOT_TOKEN` / `.gitea_token`** | `/usr/local/etc/openlab/.gitea_token`（`0600`） | `ci-bot`（`is_admin=False`） | **`["write:repository", "read:organization"]`** | 僅屬 `CI-Dispatchers` 團隊（`all_repos=False`，僅限 `openlab-workflows`）；存取 `secrets` / `operations` / `configs` 一律回傳 **`404`**。 |
| **`GH_TOKEN`** | Gitea 組織 Actions Secrets | 操作者 GitHub 帳號 | `admin:public_key` | 可選：同步 GitHub SSH 公鑰（`rotate-git-keys.yml`） |

> 說明：Gitea **無**獨立之 `workflow` / `actions` PAT scope；透過 REST API 觸發 `workflow_dispatch` 需具備 `write:repository`。

---

## 2. Token 存放路徑與舊殘留清理

- **正式路徑**：`/usr/local/etc/openlab/.gitea_token`（權限 `0600`，原子寫入避免 `0644` 競態）。
- **舊路徑清理**：`~/.gitea_token` 與 `/usr/local/bin/openlab/.gitea_token` 已廢棄，並由 `ansible/playbooks/deploy-ops-tools.yml` 自動清除（涵蓋 `ansible_user` 與 `target_account`）。
- **禁止 Token 寫入 Git URL**：`.gitea/actions/checkout-federation` 改採 `git -c http.extraheader="Authorization: Basic ..."` 傳遞，避免寫入 URL 或 `.git/config`。

---

## 3. 內網 HTTP 威脅模型

當內部 Gitea 運行於受控 LAN / WireGuard 內網並使用 HTTP（`http://gitea.lab`）時：
1. 本機檔案由 Linux `0600` 權限保護。
2. 網路存取受限於內網與 VPN 邊界。
3. 最關鍵之防線在於 **`ci-bot` 爆炸半徑已實體隔離於 `openlab-workflows`**——即使外洩也無法讀取 `openlab-secrets`、`openlab-operations` 或 `openlab-configs`。

---

## 4. 驗證檢查指令

```bash
# 1. 驗證身分（預期 login=ci-bot, is_admin=false）
curl -s -H "Authorization: token <CI_TOKEN>" http://gitea.lab/api/v1/user

# 2. 驗證 workflows 庫權限（預期 200）
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: token <CI_TOKEN>" \
  http://gitea.lab/api/v1/repos/OpenLabOps/openlab-workflows

# 3. 驗證 secrets/operations/configs 隔離（預期 404）
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: token <CI_TOKEN>" \
  http://gitea.lab/api/v1/repos/OpenLabOps/openlab-secrets
```
