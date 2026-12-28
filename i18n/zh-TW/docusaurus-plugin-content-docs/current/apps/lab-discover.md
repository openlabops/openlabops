---
id: lab-discover
title: "感官探勘與分類器"
sidebar_position: 3
---

# `lab-discover` 與 `classifier.py` — 感官事實採集與庫存編譯

OpenLabOps 嚴格解耦**硬體與服務遙測（CMDB）**與 **Ansible 分類事實（Inventory）**。

---

## `lab-discover`

**進入點：** `bin/lab-discover` → **引擎：** `engine/discover.py`

`lab-discover` 為唯讀感官採集器，負責從受控主機收集實機硬體與運行期事實。

```bash
lab-discover [--out-dir DIR] [--node HOST] [--manifest FILE]
```

* 透過 SSH 在目標節點上執行 `engine/bootstrap_probe.sh`。
* 將結構化 CMDB 快照寫入 `node-information/node_<hostname>.json`，內容包含：
  * CPU 型號與核心數、記憶體總量、磁碟分割配置、網路介面與 CIDR。
  * 運行中的 Docker 容器工作負載與監聽中的 TCP/UDP 埠號。
  * 即時 `authorized_keys` 指紋供資安稽核使用。

---

## `engine/classifier.py`

純 Python 標準庫實作的庫存編譯器（`[INV-01]`，無需執行期 CUE 依賴）。

```bash
python3 engine/classifier.py [--diff | --apply] [--sync-tools]
```

* 讀取 `conf/nodes/*.json`（或在 `lab-init` 期間讀取 `$LAB_INIT_WORK_DIR/conf/nodes/`）中的節點分類 JSON。
* 依據作業系統發行版自動分類支援的系統（**Arch Linux**、**Debian**、**Ubuntu**、**Oracle Linux**、**Alpine Linux**、**VMware Photon OS** 與通用 systemd Linux）。
* 產出檔案：
  * `current.json` 快照（同步鏡像至 `tools/conf/current.json` 或 `/usr/local/bin/openlab/conf/current.json`）。
  * 預分類的 `ansible/inventory/hosts.yml`（依 OS 家族、角色與子網分組）。
* 當啟用 `LAB_INIT_WORK_DIR` 時，所有輸出皆留存於 `/tmp`，確保母體倉庫保持乾淨。
