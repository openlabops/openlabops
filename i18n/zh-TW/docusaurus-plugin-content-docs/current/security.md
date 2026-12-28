---
id: security
title: "安全規範與金鑰生命週期"
sidebar_position: 3
---

# 安全規範與金鑰生命週期

OpenLabOps 在控制端工作站、GitOps 聯邦與受控 Linux 節點群之間，全面落實零信任與零明文端點憑證安全模型。

## 1. 倉庫零憑證原則（`[INV-02]`）

* **嚴禁於版控存放任意明文憑證**：個人端點私鑰（`$hostname.key`）與 API Token 嚴禁進入版控倉庫，僅保留於發源地工作站。
* **原生 OpenSSH 整合**：控制端工具直接透過工作站 `~/.ssh/`、`~/.ssh/config` 與執行中的 `ssh-agent` 完成認證。
* **Token 爆炸半徑隔離**：Gitea Actions 自動化帳號（`ci-bot`）僅擁有 `openlab-configs` 遙測寫入權限，無法竄改 `openlab-operations` 內的 Ansible Playbook 或框架程式碼。

## 2. 標準金鑰角色與端點金鑰

內部框架與 Playbook 絕不寫死金鑰檔名，而是透過 `conf/openlab.manifest.yml` 對應三大語意角色：

| 角色 | 用途 | 預設身分檔名 | 輪替指令 |
| :--- | :--- | :--- | :--- |
| **`ansible`** | Gitea Act Runner 與 Ansible Playbook 使用的無狀態自動化金鑰 | `ansible.key` | `lab-ssh --rotate-ansible` |
| **`user`** | 系統管理員互動式登入使用的通用管理金鑰 | `id_user.key` | 由 `~/.ssh/` 管理 |
| **`git`** | GitOps 倉庫同步與版控使用的 SSH 部署/拉取金鑰 | `git.key` | `lab-ssh --rotate-git` |

### 工作站端點金鑰生命週期
* **產製與派發（`generate-host-ssh-key -H <hostname>`）**：於端點本機產生專屬 Ed25519 金鑰對（`<hostname>.key`），將公鑰註冊至 `openlab-secrets`，並透過 Gitea Actions 派發 `ansible/playbooks/deploy-endpoint-key.yml`。
* **即時撤銷（`revoke-host-ssh-key -H <hostname>`）**：透過 `ansible/playbooks/revoke-host-key.yml` 自全網節點的 `authorized_keys` 清除該端點公鑰，並自 `openlab-secrets` 移除（除非指定 `--keep-secrets`）。

## 3. 先持久化再移除的零停機金鑰輪替

為避免輪替期間（`lab-ssh --rotate-ansible` / `--rotate-all`）鎖死控制平面，Gitea Actions 工作流嚴格依序執行四階段持久化優先流程（`ansible/playbooks/rotate-ansible-keys.yml` 與 `ansible/roles/ssh_keys/tasks/rotate_stage1_add.yml`、`rotate_stage2_verify.yml`、`rotate_stage3_remove.yml`）：

```mermaid
sequenceDiagram
    participant C as 控制端 / Runner
    participant S as openlab-secrets
    participant N as 受控節點
    Note over C,N: 階段一 - 雙金鑰共存
    C->>N: 將新公鑰 (YYYYMMDDHHMM) 寫入 authorized_keys (保留舊鑰)
    Note over C,N: 階段二 - 連通性實機驗證
    C->>N: 使用新私鑰測試 SSH 握手連線
    Note over C,S: 階段三 - 刪舊鑰前先持久化
    C->>S: 提交並推送新金鑰對至 openlab-secrets
    Note over C,N: 階段四 - 撤銷舊公鑰
    C->>N: 僅在階段二與階段三皆成功後，方才移除舊公鑰
```

由於新金鑰對在刪除舊公鑰**之前**便已安全提交並推送到 `openlab-secrets`，即使輪替途中發生 Runner 當機也不會造成永久鎖死。

## 4. SSH 強化、IP 白名單釘選與後門稽核

* **來源 IP 釘選**：Playbook 為自動化金鑰強制保留 `from="..."` 來源子網限制。
* **SSHD 與 2FA 基線**：`ansible/roles/baseline/tasks/sshd.yml` 與 `sshd_2fa.yml`（由 `harden-ssh-2fa.yml` 派發）強制純金鑰登入、停用 root 密碼登入並支援選配 2FA。
* **活體後門偵測（`lab-status -a`）**：全面稽核各節點 `authorized_keys`，比對 `conf/openlab.manifest.yml` 與 `openlab-secrets` 指紋，任何未受控金鑰一律標記為 `ROGUE` 告警（絕不以未受信任的註解前綴降級放行）。
* **過期金鑰清理（`clean-authorized-keys`）**：支援僅預覽稽核（`--check`）與套用清理（`--apply`，或透過 `lab-ssh --clean-auth-keys`），內建 `@keep` 釘選保護與非空白名單防清空守衛。

## 5. 開機公鑰同步與門禁防護（`lab-boot-sync`）

在間歇在線的 `desktop` / `endpoint` 主機（`always_online: false`）上，`lab-boot-sync` 可避免離線錯過輪替後遭到鎖定；常態在線的 `dev` 主控站（`always_online: true`）則明確豁免門禁阻擋：

```mermaid
flowchart LR
    B["端點開機 / 啟動作業階段"] --> C{"lab-boot-sync --check<br/>本機 SHA == 遠端 openlab-secrets SHA?"}
    C -->|"一致"| U["寫入 /run/openlab/synced_ok<br/>解除門禁鎖定"]
    C -->|"過期 / 不符"| D["派發 Gitea Actions<br/>deploy-ssh-keys.yml"]
    D --> W["lab-boot-sync --wait<br/>輪詢等待收斂"]
    W -->|"成功"| U
    W -->|"逾時"| L["維持門禁鎖定<br/>警告操作員"]
```
