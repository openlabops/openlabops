---
id: lab-node
title: "節點動態納管 (lab-node)"
sidebar_position: 2
---

# `lab-node` — 動態節點納管與庫存同步

**進入點：** `bin/lab-node` → `tools/bin/lab-node` → **引擎：** `tools/lib/lab_node.py` 與 `engine/onboard.py`

`lab-node` 負責節點的動態納管、下架移除、清單查詢與庫存重算同步。它使用原生 PTY 處理互動式 SSH 認證並萃取 OS 分類事實，同時確保硬體細節不混入 Ansible Inventory。

## 指令語法

```bash
lab-node {add,remove,list,sync} [OPTIONS]
```

## 子指令與參數選項

* **`add [IP/Host]`**：
  透過 `execute_pty_ssh()` 連線目標主機，串流執行 `engine/bootstrap_probe.sh`，萃取 OS 發行版與角色事實，寫入 `conf/nodes/<hostname>.json` 並重編 `ansible/inventory/hosts.yml`。
  * `-u, --user USER`：初始登入帳號（預設：`root`）。
  * `-p, --port PORT`：SSH 埠號（預設：`22`）。
  * `-a, --automation-user USER`：要建立的自動化帳號（預設為宣告之 `ansible_user`）。
  * `-k, --key FILE`：初始 SSH 私鑰路徑（留空則採密碼登入）。
  * `-P, --password PASS`：初始 SSH / Sudo 密碼（選填）。
  * `-c, --category {dev,server,desktop,appliance}`：指定節點類別。
  * `--always-online` / `--intermittent`：明確標註為 7/24 常態在線或間歇在線（工作站/筆電）。
  * `--appliance-type TYPE`：指定嵌入式或專用設備類型（如 `storage`、`kvm`）。
* **`remove <target>`**：
  將指定節點（主機名稱或 IP）下架，封存或清除分類檔並重編庫存快照。
  * `-f, --force`：強制移除而不要求互動確認。
  * `--purge`：徹底刪除節點事實與備份（預設為封存）。
  * `--no-revoke`：略過自遠端 `authorized_keys` 撤銷公鑰。
* **`list`**：
  列出所有受控節點、主要 IP 與指派角色。
* **`sync [--dry-run]`**：
  將本機節點定義同步至遠端聯邦倉庫並重算 `current.json` 與 `ansible/inventory/hosts.yml`（`--dry-run` 僅預覽差異而不推送）。

## 金鑰優先序與 PTY 執行機制（`engine/onboard.py`）

`onboard_node()` 同時支援 Day-0（`lab-init`）與 Day-2（`lab-node add`）兩種工作流：

1. **臨時金鑰 vs. 永久金鑰優先序**：
   * **Day-0（傳入 `ephemeral_pubkey`）**：一律優先使用臨時引導金鑰（`ephemeral_pubkey` + `/tmp/lab_bootstrap_keys/id_ed25519`），即便控制機 `~/.ssh/<target_user>.key` 已存在亦然；隨後在 `lab-init` 第 5 步輪替為永久金鑰。
   * **Day-2（`ephemeral_pubkey is None`）**：使用既有永久金鑰（`~/.ssh/<target_user>.key`），並透過 `ssh-keygen -y -P "" -f` 即時推導公鑰（僅在推導失敗時才回退讀取 `.pub`）。
2. **PTY 人機互動模擬（`execute_pty_ssh`）**：
   透過 Python 內建 `pty` 模組配置真實控制終端機（TTY），處理 SSH 密碼、sudo 密碼與主機金鑰確認提示，不需 `sshpass` 或 `pexpect`（`[INV-01]`）。
3. **儲存路徑解析（`_get_nodes_dir()`）**：
   * 當設定 `LAB_NODES_DIR` 或 `LAB_INIT_WORK_DIR`（`lab-init` 期間）時，節點 JSON 寫入 `/tmp/.../conf/nodes/`。
   * 獨立執行 Day-2 操作時，節點 JSON 寫入 `conf/nodes/<hostname>.json`。
