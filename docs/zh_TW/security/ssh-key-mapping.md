# CI/CD 工作流與金鑰對應拓撲

本文件定義 Gitea Actions Secrets 與標準 SSH 金鑰角色如何對應至 `openlabops/.gitea/workflows/` 內實際工作流。

完整金鑰合約與權限規格請參見 [ssh-keys-spec.md](ssh-keys-spec.md)。

---

## 1. Gitea Actions Secrets 清冊

| 秘密名稱 | 用途說明 | 使用工作流 | 權限範圍 / 爆炸半徑 |
| :--- | :--- | :--- | :--- |
| **`BOT_TOKEN`** | 受限 `ci-bot` API Token，用於在 `openlab-workflows` 觸發派發 | `deploy-ops-tools.yml`, `deploy-host-key.yml`, `rotate-*-keys.yml`, `pull-docker-compose.yml` | scopes 收斂為 **`["write:repository", "read:organization"]`**；由 `CI-Dispatchers` 團隊實體隔離於 `openlab-workflows`（`secrets` / `operations` / `configs` 均回傳 `404`）。 |
| **`GH_TOKEN`** | 可選之 GitHub PAT，用於同步 GitHub SSH 公鑰 | `rotate-git-keys.yml` | 僅具 `admin:public_key` 最小權限。 |
| **`MASTER_TOKEN`** | 組織層級管理員 Token（**嚴禁落地至端點**） | Runner 端跨倉庫檢出與金鑰輪替 API | 僅留存於 Gitea Actions Secrets 內部。 |

---

## 2. 持久化優先（Persistence-First）金鑰輪替流程

```mermaid
sequenceDiagram
    autonumber
    participant Runner as Gitea Actions Runner
    participant Secrets as openlab-secrets
    participant Target as 受控 Linux 節點
    participant Tmp as /tmp/ssh_rotation

    Runner->>Tmp: 1. 生成新 Ed25519 金鑰對（0600）
    Runner->>Secrets: 2. 透過 http.extraheader 檢出並載入舊私鑰
    Runner->>Target: 3. Stage 1 (add_new_key)：追加新公鑰（保留 from="..."）
    Runner->>Target: 4. Stage 2 (verify_new_key)：以新私鑰驗證 SSH
    alt 全部節點通過
        Runner->>Secrets: 5. 持久化提交新金鑰對 [skip ci]
        Runner->>Target: 6. Stage 3 (remove_old_key)：移除舊公鑰
    else 任一節點失敗
        Runner->>Runner: 中止流程並保留舊金鑰（零鎖死）
    end
```

---

## 3. OpenLabOps 標準金鑰角色

1. **`ansible`（`ansible.key`）**：僅供 Gitea Act Runner 連線至受控節點之 `ansible` 自動化帳號，並以 `from="..."` 鎖定實際 Runner 來源 IP（`push_source_ips`）。
2. **`user`（`id_user.key`）**：人類維運人員連線至標準 Linux 節點 `labadmin` 帳號之互動金鑰。
3. **`git`（`git.key`）**：GitOps 倉庫拉取與推送專用 SSH 金鑰。
4. **端點專屬金鑰（`$hostname.pub`）**：透過 `deploy-endpoint-key.yml` / `deploy-host-key.yml` 分發至 `labadmin` 帳號，並以 `revoke-host-key.yml` 吊銷；嚴禁寫入 `ansible` 自動化帳號。
