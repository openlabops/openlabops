---
id: lab-dev-and-helpers
title: "開発環境・テスト・ヘルパー群"
sidebar_position: 7
---

# 開発環境構築・テストフレームワーク・ヘルパースクリプト

---

## `lab-dev-setup`

**スクリプト：** `bin/lab-dev-setup`

`ansible/playbooks/dev-environment.yml` を呼び出す宣言型ワークステーションブートストラッパーです。`ansible`、`cue`、`docker` を整備し、`ansible` が未導入の場合は `.venv` を自動作成して `ansible-core` をインストールします。

```bash
lab-dev-setup [--check | -c] [--force | -f]
```

---

## `lab-test`

**スクリプト：** `bin/lab-test`

統合サンドボックスおよび受け入れテストオーケストレーター。

```bash
lab-test [-m | --manual] [-a | --auto] [-g | --dagger] [--dr [TARGET]]
         [-s | --status] [-r | --reset] [-d | --down]
         [-G | --gitea-mode {standalone,dind,external,local}]
         [--gitea-url URL] [--lang {zh_TW,en_US,ja_JP}]
```

* `-m, --manual`：`mock-console`、`mock-gitea`、マルチディストロコンテナを起動し、`mock-console` の対話シェルへ接続。
* `-a, --auto`：完全自動 E2E 受け入れテスト（構築 → オンボード → ツール検証 → DR 演習 → 破棄）。
* `-g, --dagger`：Dagger DinD 検証パイプライン（`tests/e2e/test_dagger.py`）を実行。
* `--dr [TARGET]`：SHA-256 ディザスタリカバリ演習（`tests/sandbox/dr_drill.sh`）を実行。
* `-G, --gitea-mode`：Gitea モード（`standalone`、`dind`、`external`、`local`）を選択。`external` 指定時は `--gitea-url URL` を併用します。

---

## `lab-man`

**スクリプト：** `tools/bin/lab-man`（`bin/lab-man` シンボリックリンク）

すべての `lab-*` コマンド用の組み込みターミナルマニュアルビューア（`lab-man status`、`lab-man init` など）。

---

## スタンドアロンヘルパースクリプト（`tools/bin/`）

| スクリプト | エンジン | 用途 |
| :--- | :--- | :--- |
| **`lab-git-watch`** | `tools/lib/lab_git_watch.py` | 軽量 `GIT_OPTIONAL_LOCKS=0` ウォッチャー＆ dirty/ahead `HOLD` ガード（`--pull`、`--fetch-only`、`--json`、`-q`）。 |
| **`clean-authorized-keys`** | `tools/lib/clean_authorized_keys.py` | 各ノードの古い/未承認 `authorized_keys` を監査・整理（`-t`、`-c`、`--apply`、`-y`）。 |
| **`sync-ops-tools`** | `tools/lib/sync_ops_tools.py` | バージョンを確認し、対象ノードへ `openlabops` CLI ツール群を配布/更新（`-c`、`-f`、`-l`）。 |
| **`sync-ssh-config`** | `tools/lib/sync_ssh_config.py` | 標準 `~/.ssh/config` ホストエイリアスをレンダリング・同期（`-p openlab \| endpoint`）。 |
| **`sync-ssh-keys`** | `tools/lib/sync_ssh_keys.py` | Gitea Runner 経由で管理対象 SSH 鍵を配布し `0600` 権限を強制適用（`-n`、`-u`、`-k`）。 |
| **`generate-host-ssh-key`** | `tools/lib/generate_host_ssh_key.py` | エンドポイント端末用 Ed25519 鍵ペアを生成（`-H HOSTNAME`）し公開鍵配布を起動。 |
| **`revoke-host-ssh-key`** | `tools/lib/revoke_host_ssh_key.py` | 全ノードから特定エンドポイントの公開鍵を失効（`-H HOSTNAME`、`--keep-secrets`、`-l`、`-y`）。 |
| **`render-node-doc`** | `tools/lib/render_node_doc.py` | `node_*.json` CMDB テレメトリを可読性の高い Markdown マニュアルへ変換（`-o` / `-d`）。 |
