---
id: architecture
title: 系統架構
sidebar_position: 2
---

# 系統架構

OpenLabOps 是一套**零依賴宣告式 Homelab 維運框架（Operations Framework）**，建立於兩條正交的分離原則之上：

1. **三層 SSOT 分離**（`core` / `site` / `node`），映射至四個爆破半徑隔離的 GitOps 倉庫。
2. **四層程式碼分層**（`L0 / L1 / L2 / L3`），將純函式、業務編排、零 UI API 與最小權限人類角色介面徹底解耦。

```mermaid
flowchart TB
    subgraph Layers["四層程式碼架構 (L0 -> L3)"]
        L3["L3 人類角色介面<br/>engine/ui/{node,console,admin,wiz}.py<br/>tools/lib/status_ui.py"]
        L2["L2 零 UI Headless API / CLI<br/>engine/api/{cli,resp}.py (JSON + CUE)"]
        L1["L1 業務編排層<br/>engine/ops/{base,node,init,fed,ssh_pty,deploy,rotate,probe,sync}.py"]
        L0["L0 原子核心層 (純標準庫)<br/>engine/core/*_core.py + tools/lib/core/*_core.py"]
        L3 --> L2 --> L1 --> L0
    end

    subgraph Federation["四庫聯邦 GitOps 架構"]
        OPS["openlab-operations<br/>Playbooks + 框架核心 (ci-bot: 唯讀)"]
        WF["openlab-workflows<br/>CI/CD + Runner 派發"]
        CFG["openlab-configs<br/>CMDB + 節點事實"]
        SEC["openlab-secrets<br/>公鑰 + 加密保險庫"]
    end

    subgraph Fleet["受管 Flat LAN 集群 (192.168.1.0/24)"]
        N1["伺服器節點<br/>Arch / Debian / Ubuntu / Oracle"]
        N2["開發與桌面工作站<br/>開機同步防護"]
        N3["容器與輕量節點<br/>Alpine / Photon / Docker"]
    end

    L1 -->|"編譯 hosts.yml"| OPS
    L1 -->|"派發工作流 (ci-bot)"| WF
    WF -->|"唯讀檢出"| OPS
    WF -->|"寫入遙測"| CFG
    WF -->|"讀取金鑰策略"| SEC
    WF -->|"透過 SSH 執行 Ansible"| Fleet
```

## 1. 倉庫目錄拓撲

```text
openlabops/
├── bin/                        # 控制平面入口指令 (lab-init, lab-node, lab-apply, lab-diff, lab-test)
├── engine/
│   ├── core/                   # L0 原子純函式 (classifier_core, compiler_core, onboard_core, text_core)
│   ├── ops/                    # L1 領域編排模組 (base, node, init, fed, ssh_pty, deploy, rotate, probe, sync)
│   ├── api/                    # L2 零 UI Headless JSON API / CLI (resp, cli)
│   ├── ui/                     # L3 最小權限角色介面與精靈 UI (node, console, admin, wiz)
│   └── *.py / bootstrap_probe.sh  # 相容 CLI 入口 (initialize, onboard, compiler, classifier, discover)
├── schema/
│   ├── l0_atoms.cue            # L0 原子型別契約
│   ├── l1_domain.cue           # L1 領域模型契約
│   ├── l2_cli.cue              # L2 JSON API / CLI 輸出契約
│   └── *.cue                   # 不可變動 SSOT 合約 (invariants, network, roles, keys, nodes)
├── conf/                       # 單一真實來源 Manifest 與動態節點分類 (nodes/*.json)
├── ansible/                    # 無狀態劇本、Roles、group_vars 與自訂 fact 模組
├── tools/                      # 零依賴端點與維運 CLI (bin/lab-* 與 lib/{core/*,status_ui.py})
├── workflows/                  # Gitea Actions 工作流與複合式 Actions
├── templates/                  # 下游聯邦渲染範本 (ansible, configs, workflows)
├── lang/                       # 多語系字典檔 (en_US.json, zh_TW.json, ja_JP.json)
└── tests/                      # 單元測試 (test_core_units, test_ops_modules, test_api_l2, test_ui_roles) 與 Docker 沙箱
```

## 2. 四層程式碼分層（`L0 / L1 / L2 / L3`）

| 層級 | 目錄 / 模組 | 職責契約 |
| :--- | :--- | :--- |
| **L0（原子核心）** | `engine/core/*_core.py`、`tools/lib/core/*_core.py` | 無狀態純函式；零檔案 I/O、零網路、零 ANSI / UI 耦合。 |
| **L1（業務編排）** | `engine/ops/{base,node,init,fed,ssh_pty,deploy,rotate,probe,sync}.py`、`tools/lib/core/lockout.py` | 組合 L0 完成領域流程；回傳結構化 dict 或拋例外，不含 `argparse`、`sys.exit()` 與 ANSI。 |
| **L2（零 UI API / CLI）** | `engine/api/{resp,cli}.py` | 專供 AI Agent、CI 工作流與前端呼叫的契約邊界，輸出純 JSON（`defaults`、`net-detect`、`push-subnets`、`preflight`、`node-decomm`、`lockout`、`nodes`、`fed-diff`）。 |
| **L3（人類角色介面）** | `engine/ui/{node,console,admin,wiz}.py`、`tools/lib/status_ui.py` | 最小權限角色入口，僅呼叫 L2：`node`（唯讀基底）、`console`（`node + pull set`）、`admin`（`node + full - pull set`）。 |

完整模組清冊與邊界規則請見 [四層程式碼分層](./concepts/four-tier-layering.md)。

## 3. 三層 SSOT 分離模型

1. **Tier 1 (`core`)：不可變動之框架規格**
   * 定義於 `conf/core.manifest.yml` 與 `schema/*.cue`。
   * 規範四庫聯邦拓撲、三大標準金鑰角色（`ansible`、`user`、`git`）、安全基線與 CUE 約束規則。
2. **Tier 2 (`site`)：站點宣告式意圖**
   * 定義於 `conf/openlab.manifest.yml`（或透過 `--manifest` 傳入）。
   * 儲存集群名稱、網域、Flat LAN 子網（`192.168.1.0/24`）、閘道器、管理員與 Ansible 帳號及 Gitea 端點。預設由 `lab-init` 於隔離 `/tmp/lab_init_work_*` 工作區產生，由 `engine/ops/deploy.py` 匯出並交給 `engine/ops/fed.py` 推送。
3. **Tier 3 (`node`)：動態機器遙測事實**
   * **庫存分類 (`conf/nodes/*.json`)**：僅記錄分類屬性（`os_family`、`distribution`、`role`、`capabilities`），嚴禁寫入硬體遙測（`mac_address`、`cpu_cores`、`memory_mb`）。
   * **CMDB 硬體遙測 (`node-information/node_<hostname>.json`)**：由 `lab-discover`（`engine/bootstrap_probe.sh`）獨立探測，採集記憶體、CPU、磁碟、Docker 容器、監聽埠與 `authorized_keys` 指紋。
   * **動態編譯**：`engine/classifier.py` 搭配 `engine/core/classifier_core.py`（`OS_FAMILY_SIGNATURES`）以純 Python 標準庫編譯為 `ansible/inventory/hosts.yml`，執行期零 CUE 依賴。

## 4. 四庫聯邦與爆破半徑隔離

| 倉庫 | 內容 | `ci-bot` 權限 |
| :--- | :--- | :--- |
| **`openlab-operations`** | Ansible 劇本、Roles、框架核心與 CLI 工具 | **唯讀**（物理上禁止修改） |
| **`openlab-workflows`** | Gitea Actions 工作流與複合式 Actions | **讀取 / 派發** |
| **`openlab-configs`** | CMDB `node-information/node_*.json`、套件清單、Markdown 節點手冊 | **寫入遙測** |
| **`openlab-secrets`** | 公鑰、端點金鑰註冊表與加密機密 | **讀取金鑰策略** |

## 5. 零依賴框架與 Gitea Act Runner 中央執行架構

* **100% Python 標準函式庫 (`[INV-01]`)**：內建 `yaml_parser.py`（無需 `pyyaml`）、`gitea_api.py`（`urllib.request`，無需 `requests`）、`engine/ops/ssh_pty.py`（`pty`，無需 `pexpect`/`paramiko`）、`ui_curses.py`（內建 `curses`）。
* **端點零 Ansible 依賴**：受管節點與操作端僅需 Python 3 與 OpenSSH。所有 Ansible 劇本統一於 **Gitea Act Runner** 容器（內建 `ansible-core`）集中執行，並由 `gitea_api.gitea_dispatch()` 遠端派發。
* **Flat LAN 與多發行版支援**：`schema/network.cue` 強制驗證 Flat LAN（`192.168.1.0/24`）邊界，`OS_FAMILY_SIGNATURES` 原生支援 **Arch Linux**、**Debian**、**Ubuntu**、**Oracle Linux**、**Alpine Linux**、**VMware Photon OS** 與 **SUSE** 主機。
