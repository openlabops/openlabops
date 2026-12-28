---
id: lab-compiler
title: "宣告編譯器 (lab-diff & lab-apply)"
sidebar_position: 4
---

# `lab-diff` 與 `lab-apply` — 宣告式模板編譯器

**進入點：** `bin/lab-diff`、`bin/lab-apply` → **引擎：** `engine/compiler.py`

宣告式編譯器會依據站點宣告檔（`conf/openlab.manifest.yml` 或 `--manifest FILE`）渲染 `templates/` 下的 Jinja2 風格模板，並同步至下游聯邦倉庫。

## `lab-diff`

以 dry-run 模式比對渲染結果與下游聯邦倉庫現況的差異，不寫入任何檔案。

```bash
lab-diff [--manifest FILE] [--dest-prefix PREFIX] [--base-dir DIR]
```

## `lab-apply`

`bin/lab-apply` 會直接帶入 `engine/compiler.py --apply`，渲染並寫入 `group_vars/all.yml`、`ansible/inventory/hosts.yml`、`ssh-config`、`backup_profiles.yml` 與 Gitea Actions 工作流至下游目標目錄樹。若只想執行 dry-run 差異比對而不寫入檔案，請改用 `lab-diff`。

```bash
lab-apply [--manifest FILE] [--site NAME] [--dest-prefix PREFIX]
          [--base-dir DIR] [--create-dest-dirs] [--ops-internal]
          [--full-federation] [--ssh-config-only]
```

| 參數 | 說明 |
| :--- | :--- |
| `--manifest FILE` | 指定站點 YAML 宣告檔路徑。 |
| `--site NAME` | 指定站點覆疊名稱（預設從宣告檔的 cluster 名稱自動偵測）。 |
| `--dest-prefix PREFIX` | 下游倉庫命名字首（例如 `openlab-`）。 |
| `--base-dir DIR` | 包含 `<prefix>operations`、`<prefix>configs`、`<prefix>secrets`、`<prefix>workflows` 的上層目錄。 |
| `--create-dest-dirs` | 若下游倉庫目錄尚未建立則自動建立。 |
| `--ops-internal` | 直接將渲染產物寫入內部倉庫路徑（`lab-init` 期間會略過此行為，改編譯至 `/tmp`）。 |
| `--full-federation` | 同步所有非模板聯邦核心程式碼與覆疊設定至下游倉庫。 |
| `--ssh-config-only` | 僅渲染 `ssh_config.j2` 至 configs 與 secrets 倉庫。 |
