# 全網 SSH 金鑰定義與安全連線規範（`ssh-keys-spec.md`）

本文件定義 OpenLabOps 之標準 SSH 金鑰角色、檔案權限、來源 IP 鎖定與開機同步門禁機制。

權威合約定義於 [conf/core.manifest.yml](../../../conf/core.manifest.yml)、[schema/keys.cue](../../../schema/keys.cue) 與 [schema/network.cue](../../../schema/network.cue)。

---

## 1. 核心安全原則

1. **自動化帳號隔離**：僅允許 `ansible` 角色公鑰（`ansible.pub`）寫入自動化帳號之 `authorized_keys`，嚴禁混入個人端點公鑰。
2. **端點公鑰目標 `labadmin`**：各工作站端點公鑰（`$hostname.pub`）統一部署至操作者帳號（`labadmin`）。
3. **零私鑰入庫（`[INV-02]`）**：私鑰（`*.key`）僅留存於來源端 `~/.ssh/` 或受控 Secrets 倉庫，嚴禁存入 `openlabops`。
4. **強制檔案權限**：`~/.ssh` = `0700`、私鑰（`*.key`）= `0600`、公鑰（`*.pub`）= `0644`。
5. **來源 IP 鎖定邊界（`push_subnets` ≠ `push_source_ips`）**：`push_subnets` 代表被管理目標網段；`push_source_ips` 代表實際 Runner 發起來源 IP（寫入 `from="..."`）。

---

## 2. 標準金鑰角色

| 角色 | Manifest 鍵名 | 預設演算法 | 目標帳號 | 核心職責 |
| :--- | :--- | :--- | :--- | :--- |
| **`ansible`** | `keys.ansible` (`ansible.key`) | Ed25519 | `ansible` | Gitea Act Runner 無狀態自動化調度 |
| **`user`** | `keys.user` (`id_user.key`) | Ed25519 | `labadmin` | 維運人員互動登入 |
| **`git`** | `keys.git` (`git.key`) | Ed25519 | `git` | GitOps 倉庫拉取與推送（含 `lab-pull` / `lab-export`） |

---

## 3. 金鑰註解標籤規範

自動生成之金鑰註解皆附加時間戳記（`YYYYMMDDHHMM`）：
- `lab-ansible-YYYYMMDDHHMM`
- `openlab-YYYYMMDDHHMM`
- `git-openlab-YYYYMMDDHHMM`
- `$hostname-client-YYYYMMDDHHMM`

---

## 4. 開機同步與門禁機制（`lab-boot-sync`）

1. 節點比對本機 `/etc/openlab/last_synced_commit` 與遠端 `openlab-secrets` 最新 Commit SHA。
2. 若不一致，則以受限 `ci-bot` Token（`["write:repository", "read:organization"]`）派發 `deploy-ssh-keys.yml`。
3. 在收斂完成並寫入 `/run/openlab/synced_ok`（`tmpfs`）前，非恆常在線端點（`always_online: false`）之遠端 `lab-*` 操作將受到門禁阻斷。
