---
id: lab-fleet-ops
title: "叢集部署、升級與主控台"
sidebar_position: 6
---

# 叢集部署、升級、組態與備份 CLI

---

## `lab-setup`

**引擎：** `tools/lib/lab_setup.py`

伺服器初始化配置與 Setup Trigger 任務派發器。

```bash
lab-setup [-l | --list] [-p | --provision] [-t TARGET] [-a | --all] [-s STEP] [-m {gitea,local}]
```

* 列出或透過 Gitea Actions（`-m gitea`，預設）或本機 Ansible（`-m local`）派發已註冊的配置步驟（`system_base_provisioning`、`pull_docker_compose` 等）。

---

## `lab-upgrade`

**引擎：** `tools/lib/lab_upgrade.py`

跨發行版叢集套件並行升級儀表板。

```bash
lab-upgrade [-s | --serial] [-f | --force] [hosts ...]
```

* 自動挑選有待升級套件的節點（或指定目標主機），預設以多節點並行儀表板升級，亦可加 `-s` 切換為循序單台串流日誌模式（升級後主動提醒是否需重開機，絕不擅自重開）。

---

## `lab-tools`

**引擎：** `tools/lib/lab_tools.py`

頂層 Curses TUI 維運主控台（`tools/lib/core/ui_curses.py`），整合狀態儀表板、金鑰輪替、Gitea Actions 執行診斷（`inspect-run <ID>`）與端點金鑰撤銷。於無 TTY 或腳本環境可傳入 `--plain` 或 `--no-tui`。

---

## `lab-backup`

**引擎：** `tools/lib/lab_backup.py`

叢集備份與共用組態全網廣播套件。

```bash
lab-backup [-a | --all] [-g | --gateway] [-b | --broadcast] [-s SOURCE]
```

* `-g, --gateway`：備份閘道防火牆與 DNS 組態。
* `-b, --broadcast`：從 `-s SOURCE` 採集本機共用組態並廣播同步至全網。
* `-a, --all`：依序執行閘道備份與共用組態廣播。

---

## `lab-config`

**引擎：** `tools/lib/lab_config.py`

雙向 GitOps 本機宣告組態控制器（`/usr/local/etc/openlab/conf/backup.yml`）。

```bash
lab-config [--init | --show | --diff | --update | --reset | --restore] [-m MESSAGE]
```

* `--init`：從遠端範本初始化本機組態。
* `--show` / `--diff`：檢視本機組態或與遠端倉庫 `HEAD` 比對差異。
* `--update`：驗證語法、提交、推送本機修改並觸發全網同步。
* `--reset` / `--restore`：捨棄本機修改重設回遠端 `HEAD`，或回滾至 `HEAD~1`。

---

## `lab-info`

**引擎：** `tools/lib/lab_info.py`

CMDB 硬體與套件遙測資料採集與文件渲染套件。

```bash
lab-info [-a | --all] [-d | --dispatch-only] [-p | --pull-only] [-r | --render-only]
```

* 派發 Gitea Actions 審計工作流（`-d`）、拉取更新後的 `openlab-configs`（`-p`），並依據 `node-information/node_*.json` 渲染 Markdown 節點手冊（`-r`）。
