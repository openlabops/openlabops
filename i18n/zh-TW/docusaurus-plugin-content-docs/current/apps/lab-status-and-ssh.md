---
id: lab-status-and-ssh
title: "叢集狀態與 SSH 生命週期"
sidebar_position: 5
---

# 叢集狀態與 SSH 生命週期 CLI

這組工具位於 `tools/bin/`，完全使用零外部依賴的 Python 標準庫執行（`[INV-01]`），遠端 Ansible 作業則透過 `tools/lib/core/gitea_api.py` 派發至 Gitea Actions 執行。

---

## `lab-status`

**引擎：** `tools/lib/lab_status.py`

即時叢集健康度探針、SSH 金鑰存活狀態檢查與 `authorized_keys` 後門稽核儀表板。

```bash
lab-status [-q] [-k] [-a] [-n] [-d] [-p HOST] [-b | -t] [--json]
```

* `-q, --quick`：僅探測本機（跳過遠端節點群）。
* `-k, --keys-only`：僅顯示受控 SSH 私鑰與 Agent 金鑰狀態。
* `-a, --audit-keys`：深度稽核所有節點的 `authorized_keys`，比對宣告檔與 secrets 指紋以偵測未授權金鑰。
* `-n, --nodes-only`：僅顯示伺服器節點與套件更新狀態。
* `-p, --probe HOST`：單獨探測指定主機並輸出診斷資訊（搭配 `-d` 顯示 STDERR 與退出碼）。
* `-b` / `-t` / `--json`：切換圓角方框儀表板、純文字表格（預設）或結構化 JSON 輸出。

---

## `lab-ssh`

**引擎：** `tools/lib/lab_ssh.py`

集中式 SSH 金鑰生命週期管理與持久化優先零停機輪替派發器。

```bash
lab-ssh [-a | --rotate-all] [--rotate-ansible] [--rotate-storage] [--rotate-git]
        [-t TARGET] [-g [HOSTNAME]] [--sync-keys] [--sync-config]
        [--clean-auth-keys] [--apply] [--revoke HOSTNAME]
```

* `--rotate-ansible` / `--rotate-git` / `--rotate-all`：派發 Gitea Actions 工作流（`rotate-ansible-keys.yml`、`rotate-git-keys.yml`）執行零停機金鑰輪替（先寫入新公鑰 → 驗證新私鑰 → 提交持久化至 Secrets → 移除舊公鑰）。
* `-g [HOSTNAME]`：產生端點專用 Ed25519 金鑰對並派發公鑰。
* `--sync-keys` / `--sync-config`：同步受控金鑰與標準化 `~/.ssh/config` 主機別名。
* `--clean-auth-keys [--apply]`：稽核全網節點的 `authorized_keys`（預設僅預覽；加上 `--apply` 實際清除過期或未授權條目）。
* `--revoke HOSTNAME`：全網撤銷已下架端點的公鑰。

---

## `lab-git-watch`

**進入點：** `bin/lab-git-watch`（`tools/bin/lab-git-watch`） → **引擎：** `tools/lib/lab_git_watch.py`

輕量級 Git 同步追蹤器與髒工作區 / 未推送防呆守護服務（透過 `setup-git-watch.yml` 部署）。

```bash
lab-git-watch [--pull] [--fetch-only] [--no-fetch] [--json] [-q | --quiet] [PATH ...]
```

* 所有 Git 指令皆強制帶入 `GIT_OPTIONAL_LOCKS=0` 與 `GIT_TERMINAL_PROMPT=0`，確保背景輪詢絕不鎖死開發者倉庫或卡在互動提示。
* **HOLD 防呆守衛**：只要偵測到未提交變更（`dirty_count > 0`）或尚未推送的本地提交（`ahead > 0`），立即進入 `DIRTY_HOLD`、`AHEAD_HOLD`、`DIRTY_AHEAD_HOLD` 或 `DIVERGED_HOLD` 狀態並拒絕執行 `--pull`（`git pull --ff-only`）。
* 定期將狀態快取寫入 `git-watch-cache.json`，由 `live_probe.py` 收集並於 `lab-status` 儀表板高亮顯示。

---

## `clean-authorized-keys`

**進入點：** `tools/bin/clean-authorized-keys` → **引擎：** `tools/lib/clean_authorized_keys.py`

獨立的遠端 `authorized_keys` 稽核與清理工具（派發 `clean-authorized-keys.yml`）。

```bash
clean-authorized-keys [-t TARGET] [-c | --check] [--apply] [-y | --yes]
```

---

## `lab-boot-sync`

**進入點：** `bin/lab-boot-sync`（`tools/bin/lab-boot-sync`） → **引擎：** `tools/lib/lab_boot_sync.py` 與 `tools/lib/core/lockout.py`

端點開機公鑰同步器與門禁防護守衛（僅作用於 `always_online: false` 之 `desktop` / `endpoint` 節點；`dev` 主控站自動豁免）。

```bash
lab-boot-sync [-c | --check] [-f | --force] [-w | --wait] [--timeout SEC]
              [--target-host HOST] [--target-user USER]
```

* 比對本機同步紀錄與遠端 `openlab-secrets` 最新 Commit SHA。
* 若版號過期，自動派發 `deploy-ssh-keys.yml`、輪詢等待收斂（`-w`），完成後寫入 `/run/openlab/synced_ok` 以安全解除 `tools/lib/core/lockout.py` 的門禁阻擋。
