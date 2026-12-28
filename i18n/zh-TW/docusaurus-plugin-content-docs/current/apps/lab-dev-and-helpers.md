---
id: lab-dev-and-helpers
title: "開發環境、測試與輔助工具"
sidebar_position: 7
---

# 開發環境設定、測試框架與獨立輔助工具

---

## `lab-dev-setup`

**腳本：** `bin/lab-dev-setup`

宣告式開發工作站引導器，呼叫 `ansible/playbooks/dev-environment.yml`。確保 `ansible`、`cue` 與 `docker` 就緒；若缺乏 `ansible`，會自動建立 `.venv` 並安裝 `ansible-core`。

```bash
lab-dev-setup [--check | -c] [--force | -f]
```

---

## `lab-test`

**腳本：** `bin/lab-test`

統一沙箱與自動化驗收測試調度器。

```bash
lab-test [-m | --manual] [-a | --auto] [-g | --dagger] [--dr [TARGET]]
         [-s | --status] [-r | --reset] [-d | --down]
         [-G | --gitea-mode {standalone,dind,external,local}]
         [--gitea-url URL] [--lang {zh_TW,en_US,ja_JP}]
```

* `-m, --manual`：啟動 `mock-console`、`mock-gitea` 與多發行版節點容器，並開啟 `mock-console` 互動式終端供手動測試。
* `-a, --auto`：無人值守全自動 E2E 驗收（建置 → Day-0 納管 → 工具驗證 → 災難復原演練 → 銷毀）。
* `-g, --dagger`：執行 Dagger DinD 隔離驗證流水線（`tests/e2e/test_dagger.py`）。
* `--dr [TARGET]`：執行 SHA-256 災難復原混沌破壞與還原演練（`tests/sandbox/dr_drill.sh`）。
* `-G, --gitea-mode`：切換測試用 Gitea 模式（`standalone`、`dind`、`external`、`local`）；`external` 模式可搭配 `--gitea-url URL`。

---

## `lab-man`

**腳本：** `tools/bin/lab-man`（`bin/lab-man` 軟連結）

內建終端互動式指令手冊瀏覽器，可隨時查閱任一 `lab-*` 指令說明（例如 `lab-man status`、`lab-man init`）。

---

## 獨立輔助腳本（`tools/bin/`）

| 腳本 | 引擎 | 用途說明 |
| :--- | :--- | :--- |
| **`lab-git-watch`** | `tools/lib/lab_git_watch.py` | 輕量級 `GIT_OPTIONAL_LOCKS=0` Git 監控與 dirty/ahead `HOLD` 防呆工具（`--pull`、`--fetch-only`、`--json`、`-q`）。 |
| **`clean-authorized-keys`** | `tools/lib/clean_authorized_keys.py` | 稽核並清理各節點過期或未授權 `authorized_keys`（`-t`、`-c`、`--apply`、`-y`）。 |
| **`sync-ops-tools`** | `tools/lib/sync_ops_tools.py` | 檢查版本並向目標節點部署/升級 `openlabops` 工具鏈（`-c`、`-f`、`-l`）。 |
| **`sync-ssh-config`** | `tools/lib/sync_ssh_config.py` | 渲染並同步標準化 `~/.ssh/config` 主機別名（`-p openlab \| endpoint`）。 |
| **`sync-ssh-keys`** | `tools/lib/sync_ssh_keys.py` | 透過 Gitea Runner 部署受控 SSH 金鑰並強制修正 `0600` 權限（`-n`、`-u`、`-k`）。 |
| **`generate-host-ssh-key`** | `tools/lib/generate_host_ssh_key.py` | 為端點工作站產生 Ed25519 金鑰對（`-H HOSTNAME`）並派發公鑰部署。 |
| **`revoke-host-ssh-key`** | `tools/lib/revoke_host_ssh_key.py` | 全網撤銷指定端點公鑰（`-H HOSTNAME`、`--keep-secrets`、`-l`、`-y`）。 |
| **`render-node-doc`** | `tools/lib/render_node_doc.py` | 將 `node_*.json` CMDB 遙測轉換為可讀性高的 Markdown 巡檢手冊（`-o` / `-d`）。 |
