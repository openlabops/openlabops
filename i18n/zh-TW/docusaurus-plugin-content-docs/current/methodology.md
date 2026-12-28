---
id: methodology
title: "Antigravity Vibe Coding 與 AI SRE"
sidebar_position: 5
---

# Antigravity Vibe Coding 與 AI 輔助維運（AI SRE）

**OpenLabOps** 從零開始即透過 **Google Antigravity (AGY) Vibe Coding** 建構——這套結構化人機協作工程流程由架構師定義不可變條款與設計意圖，並由 AI 程式代理人在嚴格護欄內完成實作、測試與驗證。

---

## 1. 人機協作模型

傳統「Vibe Coding」在基礎架構專案常因套件膨脹、規範漂移與跳過測試而失控。OpenLabOps 透過三大機制徹底解決：

### A. 機器強制執行的工程契約（`AGENTS.md`）
所有架構規則不再仰賴口頭提示，而是直接編纂於 `AGENTS.md` 作為不可妥協的不變量：
* **零外部依賴（`[INV-01]`）**：強制 AI 僅能使用 100% Python 3 標準庫撰寫程式碼。
* **倉庫零明文端點憑證（`[INV-02]`）**：禁止 AI 在程式碼中寫死或提交敏感密鑰與 Token。
* **生產工具真實驗證（`[INV-09]`）**：禁止造假測試或靜默吞錯；所有變更必須驅動真實 Docker/Dagger 沙箱通過驗收。

### B. 規格優先三階段管線（`[INV-10]`）

```mermaid
flowchart LR
    I["1. 設計意圖<br/>需求與架構決策"] -->|"文件化"| D["2. 正式規格<br/>docs/ + AGENTS.md + schema/*.cue<br/>cue vet 驗證"]
    D -->|"實作"| C["3. 程式碼與 Playbook<br/>engine/ + tools/ + ansible/"]
    C -->|"驗證"| T["4. 真實沙箱<br/>unittest + Dagger DinD + DR 演練"]
```

1. **設計意圖收斂**：於動手改碼前先明確界定架構需求與安全邊界。
2. **規格與 Schema 對齊**：AI 必須先更新 `docs/`、`AGENTS.md` 與 `schema/*.cue`（並通過 `cue vet ./schema/` 檢查）。
3. **實作與實機驗證**：規格對齊後才修改 Python/Ansible 程式碼，並跑完單元測試、CUE 與 Dagger E2E 驗證。

---

## 2. 在硬邊界內安全賦能 AI SRE 代理人

由於 OpenLabOps 在架構層級強制執行了爆炸半徑與安全邊界，您可以安全地引入 AI SRE 助理協助日常維運，而不需交出不受控的 root 權限或端點私鑰。

### 硬邊界內的 AI SRE 實戰工作流

1. **全網健康度與資安分診（唯讀）**：
   * `lab-status --json` — 取得所有受控節點的結構化 JSON 健康遙測（含 `lab-git-watch` HOLD 防呆狀態）。
   * `lab-status -a` — 即時稽核全網 `authorized_keys` 指紋，偵測未授權金鑰。
   * `node-information/node_<hostname>.json` — 檢視實機記憶體、磁碟、運行中容器與監聽埠號後再研擬處置方案。
2. **CI/CD 失敗根因診斷**：
   * `lab-tools --plain inspect-run <ID>` — 不需 TTY 或直接 SSH 登入 Runner，即可拉取完整的 Gitea Actions 失敗日誌。
3. **受稽核的修復派發**：
   * AI SRE 代理人可透過 `lab-setup -s <step>`、`lab-upgrade` 或 `lab-ssh --rotate-ansible`（使用 `ci-bot` Token）觸發預先核准的 GitOps 工作流。
   * 由於 `ci-bot` **在物理權限上無法修改** `openlab-operations`，AI SRE 無法竄改 Ansible Playbook 或竊取 `openlab-secrets`。
4. **上線前 Schema 防呆護欄**：
   * AI 提出的任何宣告檔或網路變更，必須先通過 `cue vet ./schema/` 才能經由 `lab-diff` / `lab-apply` 編譯下游組態；而 `lab-boot-sync` 與先持久化金鑰輪替則確保人類管理員永不被鎖在門外。
