---
id: lab-fleet-ops
title: "フリート構築・アップグレード・コンソール"
sidebar_position: 6
---

# フリート構築・アップグレード・設定・バックアップ CLI

---

## `lab-setup`

**エンジン：** `tools/lib/lab_setup.py`

サーバー構築と Setup Trigger タスクディスパッチャー。

```bash
lab-setup [-l | --list] [-p | --provision] [-t TARGET] [-a | --all] [-s STEP] [-m {gitea,local}]
```

* 登録済みのプロビジョニングステップ（`system_base_provisioning`、`pull_docker_compose` など）を一覧表示、または Gitea Actions（`-m gitea`、デフォルト）やローカル Ansible（`-m local`）経由で実行します。

---

## `lab-upgrade`

**エンジン：** `tools/lib/lab_upgrade.py`

マルチディストリビューション対応クラスターパッケージ更新ダッシュボード。

```bash
lab-upgrade [-s | --serial] [-f | --force] [hosts ...]
```

* 更新保留中のノードを自動選択（またはホストを明示指定）し、デフォルトの並列ダッシュボードまたは `-s` による順次ストリーミングログモードで更新を実行します（更新後の再起動要否を通知しますが、無断再起動は一切行いません）。

---

## `lab-tools`

**エンジン：** `tools/lib/lab_tools.py`

状態ダッシュボード、鍵ローテーション、Gitea Actions 実行診断（`inspect-run <ID>`）、エンドポイント鍵失効を統合した最上位 Curses TUI 運用コンソール（`tools/lib/core/ui_curses.py`）。非 TTY やスクリプト環境では `--plain` または `--no-tui` を指定します。

---

## `lab-backup`

**エンジン：** `tools/lib/lab_backup.py`

クラスターバックアップおよび共有設定ブロードキャストスイート。

```bash
lab-backup [-a | --all] [-g | --gateway] [-b | --broadcast] [-s SOURCE]
```

* `-g, --gateway`：ゲートウェイのファイアウォールおよび DNS 設定をバックアップ。
* `-b, --broadcast`：`-s SOURCE` からローカル共有設定を収集してフリート全体へ配信。
* `-a, --all`：ゲートウェイバックアップと共有設定ブロードキャストの双方を実行。

---

## `lab-config`

**エンジン：** `tools/lib/lab_config.py`

双方向 GitOps ローカル宣言設定コントローラー（`/usr/local/etc/openlab/conf/backup.yml`）。

```bash
lab-config [--init | --show | --diff | --update | --reset | --restore] [-m MESSAGE]
```

* `--init`：リモートテンプレートからローカル設定を初期化。
* `--show` / `--diff`：ローカル設定の表示、またはリモートリポジトリ `HEAD` との差分比較。
* `--update`：構文検証、コミット、プッシュを行いクラスター同期をトリガー。
* `--reset` / `--restore`：ローカル編集を破棄して `HEAD` へ戻す、または `HEAD~1` へロールバック。

---

## `lab-info`

**エンジン：** `tools/lib/lab_info.py`

CMDB ハードウェア＆パッケージテレメトリおよびドキュメント生成スイート。

```bash
lab-info [-a | --all] [-d | --dispatch-only] [-p | --pull-only] [-r | --render-only]
```

* Gitea Actions 監査ワークフローを起動（`-d`）し、更新された `openlab-configs` を pull（`-p`）して、`node-information/node_*.json` から Markdown ノードマニュアルを生成（`-r`）します。
