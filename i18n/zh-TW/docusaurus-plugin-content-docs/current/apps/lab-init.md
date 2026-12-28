---
id: lab-init
title: "Day-0 初始化精靈 (lab-init)"
sidebar_position: 1
---

# `lab-init` — Day-0 初始化指揮官

**進入點：** `bin/lab-init` → **引擎：** `engine/initialize.py`

`lab-init` 是 OpenLabOps 的互動式 Day-0 叢集引導程式（設計靈感源自 `archinstall`）。它引導操作員填寫站點宣告意圖、建置四庫 Gitea 聯邦、使用臨時引導金鑰納管目標主機、輪替為帶子網限制的永久 SSH 金鑰，並部署全套維運工具鏈。

## 指令語法

```bash
lab-init [--lang {zh_TW,en_US,ja_JP}] [--manifest FILE] [--legacy-key FILE]
         [--non-interactive] [--with-gitea-runner]
         [--skip-nodes HOSTS] [--include-appliances] [--include-endpoints]
```

## 參數選項

| 參數 | 說明 |
| :--- | :--- |
| `--lang {zh_TW,en_US,ja_JP}` | 設定精靈介面與部署叢集的語系。 |
| `--manifest FILE` | 宣告式 Day-0 納管清單（略過互動輸入）。 |
| `--legacy-key FILE` | 混合舊環境納管時使用的既有 SSH 私鑰路徑。 |
| `--non-interactive` | 無人值守全自動模式（不顯示互動式 TUI/CLI 提示）。 |
| `--with-gitea-runner` | 設定並建置 Gitea Act Runner 容器（`ansible-core`）。 |
| `--skip-nodes HOSTS` | Day-0 納管時跳過的主機名稱（逗號分隔）。 |
| `--include-appliances` | 將專用設備節點納入 Day-0 納管流程。 |
| `--include-endpoints` | 將個人工作站端點納入 Day-0 納管流程。 |

## 六步驟執行生命週期

```mermaid
flowchart LR
    S1["1. 站點宣告意圖<br/>(TUI / Manifest)"] --> S2["2. Gitea 與倉庫<br/>(四庫聯邦)"]
    S2 --> S3["3. 臨時引導金鑰<br/>(/tmp/lab_bootstrap_keys)"]
    S3 --> S4["4. 節點動態納管<br/>(PTY + 探針)"]
    S4 --> S5["5. 金鑰交接與<br/>聯邦推送"]
    S5 --> S6["6. 就緒儀表板<br/>(零殘留)"]
```

1. **隔離的 `/tmp` 工作區（`LAB_INIT_WORK_DIR`）**：
   啟動時自動建立臨時工作區（`/tmp/lab_init_work_*`，結束後自動清除）。所有 Day-0 中間產物——匯出的宣告檔（`conf/<prefix>.manifest.yml`）、節點事實（`conf/nodes/*.json`）、編譯後的 `hosts.yml` 與 `tools.config.json`——皆寫入 `/tmp`，絕不污染母體倉庫。
2. **Gitea 與四庫聯邦建立**：
   確保目標 Gitea 組織、`ci-bot` 服務帳號與 Token，以及四個下游倉庫（`<prefix>-operations`、`<prefix>-workflows`、`<prefix>-configs`、`<prefix>-secrets`）就緒並具備初始提交。
3. **臨時引導金鑰（`/tmp/lab_bootstrap_keys/`）**：
   於 `/tmp` 產生無 `from="..."` IP 限制的臨時 Ed25519 金鑰對（絕不污染 `~/.ssh/`），供初次探針連線跨路徑納管（`[INV-02]`）。
4. **動態節點納管**：
   為每個選定主機呼叫 `onboard_node()`（`engine/onboard.py`）傳入 `ephemeral_pubkey`，再於 `/tmp` 工作區內執行 `engine/classifier.py --apply` 產出 `current.json` 與 `ansible/inventory/hosts.yml`。
5. **永久金鑰交接與聯邦推送**：
   * **公私鑰一致性修復**：直接透過 `ssh-keygen -y -P "" -f` 從 `~/.ssh/<ansible_user>.key` 推導權威公鑰，在輪替前自動修復任何過期或不匹配的 `*.key.pub`。
   * **三階段零停機輪替**：注入帶 `from="<allowed_subnets>"` 限制的永久金鑰，通過 `BatchMode=yes` 連線驗證後，安全移除臨時引導金鑰。
   * **連線節流退避（`_run_ssh_with_backoff`）**：針對短暫 SSH 握手錯誤（`kex_exchange_identification`、`Connection reset by peer`、`Connection timed out`）自動指數退避重試，避免觸發 `MaxStartups` 或防火牆限流。
   * **編譯與推送**：於 `/tmp` 編譯下游模板，推送最新 `node-information/node_*.json`、宣告檔與公鑰至 Gitea `configs` / `secrets`，並透過 `deploy-ops-tools.yml` 部署 `lab-*` CLI 工具鏈。
6. **就緒儀表板**：
   印出叢集摘要、遮罩後的 `ci-bot` Token 路徑（`/usr/local/bin/<prefix>/.gitea_token`，權限 `0600`）、生效中的 `from="..."` CIDR 限制，並確認本機零殘留。
