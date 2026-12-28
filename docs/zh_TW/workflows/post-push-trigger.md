# Git Post-Push Hook 腳本說明（`post-push-trigger.sh`）

本文件說明 [`ansible/scripts/post-push-trigger.sh`](../../../ansible/scripts/post-push-trigger.sh)，一個於推送後透過 Gitea REST API 觸發 Actions 工作流的 POSIX Shell Hook。

---

## 1. 概述

設計作為 `post-push` 或 `post-commit` Hook，預設派發 [`pull-docker-compose.yml`](../../../workflows/.gitea/workflows/pull-docker-compose.yml)。

---

## 2. 環境變數與 Token 位置

- `GITEA_URL`：Gitea 網址（預設：`http://gitea.lab`）
- `REPO_OWNER`：組織或擁有者（預設：`OpenLabOps`）
- `REPO_NAME`：工作流倉庫名稱（預設：`openlab-workflows`）
- `WORKFLOW_FILE`：欲觸發的工作流檔案（預設：`pull-docker-compose.yml`）
- `GITEA_TOKEN`：可選 API Token（建議使用僅具 `["write:repository", "read:organization"]` scopes 之 `ci-bot` Token）

### 建議 Token 存放位置
受限 `ci-bot` Token 應以 `0600` 權限存放於 `/usr/local/etc/openlab/.gitea_token`（或透過 `GITEA_TOKEN` 傳入）。舊路徑 `~/.gitea_token` 已廢棄，並會由 `deploy-ops-tools.yml` 自動清理。

---

## 3. 執行流程

```mermaid
flowchart TD
    Start["執行 post-push-trigger.sh"] --> CheckToken{"檢查 Gitea Token"}
    CheckToken -- "找不到" --> Fail["輸出錯誤並 exit 1"]
    CheckToken -- "找到" --> DispatchAPI["POST /api/v1/repos/{owner}/{repo}/actions/workflows/{workflow}/dispatches"]
    DispatchAPI --> CheckHTTP{"HTTP 狀態碼"}
    CheckHTTP -- "200 / 201 / 204" --> Success["派發成功"]
    CheckHTTP -- "其他" --> Warn["輸出 HTTP 狀態碼"]
```

---

## 4. 安裝與測試

```bash
ln -sf /path/to/ansible/scripts/post-push-trigger.sh .git/hooks/post-push
chmod +x .git/hooks/post-push

# 手動測試
WORKFLOW_FILE=pull-docker-compose.yml ./ansible/scripts/post-push-trigger.sh
```
