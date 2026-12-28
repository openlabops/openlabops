---
id: three-phase-key-rotation
title: "零停機持久化金鑰輪替"
sidebar_position: 3
---

# 零停機持久化優先 SSH 金鑰輪替

OpenLabOps 絕不以單一破壞性步驟覆寫現有 SSH 金鑰。不論是 Day-0 交接（`lab-init`）或 Day-2 輪替（`lab-ssh --rotate-*`），皆遵循嚴格的「先持久化、再移除舊鑰」輪替協定：

```mermaid
sequenceDiagram
    participant C as 控制端 / Runner
    participant S as openlab-secrets
    participant N as 受控節點
    Note over C,N: 階段一 - 雙金鑰共存
    C->>N: 追加帶 from="<subnets>" 限制之新公鑰 (YYYYMMDDHHMM)
    Note over C,N: 階段二 - 連通性實機驗證
    C->>N: 使用新私鑰執行 BatchMode=yes SSH 登入驗證
    Note over C,S: 階段三 - 移除舊鑰前先持久化
    C->>S: 提交並推送新金鑰對至 openlab-secrets
    Note over C,N: 階段四 - 撤銷舊公鑰並更新本機憑證
    C->>N: 移除過期/臨時公鑰，並重新同步 Runner 本機 ~/.ssh 金鑰
```

## 關鍵安全機制

1. **由私鑰即時推導權威公鑰（`ssh-keygen -y`）**：
   在注入或驗證金鑰前，`initialize.py` 與 `onboard.py` 會直接透過 `ssh-keygen -y -P "" -f <key>` 從私鑰推導公鑰。若現有 `*.key.pub` 過期或不一致，系統會自動修復，杜絕 OpenSSH `identity_sign` 失敗。
2. **先持久化至 Secrets 再移除舊公鑰**：
   在 Day-2 CI 輪替流程（`rotate-ansible-keys.yml`、`rotate-git-keys.yml`）中，新金鑰對會**先**提交並推送到 `openlab-secrets`，確認無誤後才移除舊公鑰，並在後續派發前重新同步 Runner 的 `~/.ssh/<ansible.key>`。
3. **時間戳標籤（`YYYYMMDDHHMM`）與子網白名單限制（`[INV-05]`）**：
   輪替產出的金鑰註解統一附帶 `YYYYMMDDHHMM` 時間戳記，常駐管理金鑰強制加上 `from="192.168.1.0/24"`（或宣告之內部子網）來源 IP 限制，即使私鑰外流亦無法從未授權網段登入。
4. **嚴格 `BatchMode=yes` 非互動驗證**：
   唯有階段二使用新私鑰完成無密碼 `BatchMode=yes` 驗證後，才會執行舊公鑰移除，確保 SSH 連線絕不中斷鎖死。
