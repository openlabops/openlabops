---
id: lab-node
title: "ノード管理 (lab-node)"
sidebar_position: 2
---

# `lab-node` — 動的ノード登録とインベントリ管理

**エントリーポイント：** `bin/lab-node` → `tools/bin/lab-node` → **エンジン：** `tools/lib/lab_node.py` & `engine/onboard.py`

`lab-node` はノードの動的オンボーディング、削除、一覧表示、インベントリ再同期を担当します。ネイティブ PTY による対話的 SSH 認証を処理し、インベントリファイルへ生テレメトリを混入させることなく OS 分類事実を抽出します。

## コマンド構文

```bash
lab-node {add,remove,list,sync} [OPTIONS]
```

## サブコマンドとオプション

* **`add [IP/Host]`**：
  `execute_pty_ssh()` で対象ホストに接続し、`engine/bootstrap_probe.sh` をストリーミング実行して OS ファミリー・ディストリビューション・ロールを抽出し、`conf/nodes/<hostname>.json` を生成して `ansible/inventory/hosts.yml` を再コンパイルします。
  * `-u, --user USER`：初期ログインユーザー（デフォルト：`root`）。
  * `-p, --port PORT`：SSH ポート番号（デフォルト：`22`）。
  * `-a, --automation-user USER`：作成する自動化ユーザー（デフォルト：設定済み `ansible_user`）。
  * `-k, --key FILE`：初期接続用 SSH 秘密鍵パス（空欄でパスワード認証）。
  * `-P, --password PASS`：初期 SSH / Sudo パスワード（任意）。
  * `-c, --category {dev,server,desktop,appliance}`：ノードカテゴリを指定。
  * `--always-online` / `--intermittent`：常時オンライン（24/7）または間欠稼働（Desktop/ノートPC）を明示指定。
  * `--appliance-type TYPE`：組み込み/アプライアンス種別を指定（例：`storage`、`kvm`）。
* **`remove <target>`**：
  対象ノード（ホスト名または IP）の管理を解除し、分類ファイルをアーカイブ/削除してインベントリスナップショットを再コンパイルします。
  * `-f, --force`：対話確認なしで強制削除。
  * `--purge`：ノードの Facts とバックアップを完全削除（デフォルトはアーカイブ保存）。
  * `--no-revoke`：リモートの `authorized_keys` からの公開鍵削除をスキップ。
* **`list`**：
  現在管理中の全ノード、プライマリ IP、割り当てロールを表示します。
* **`sync [--dry-run]`**：
  ローカルのノード定義をリモート連携リポジトリへ同期し、`current.json` と `ansible/inventory/hosts.yml` を再計算します（`--dry-run` はプッシュせず差分プレビューのみ実行）。

## 鍵選択優先度と PTY 実行（`engine/onboard.py`）

`onboard_node()` は Day-0（`lab-init`）と Day-2（`lab-node add`）の両ワークフローに対応します：

1. **一時鍵 vs. 恒久鍵の優先順位**：
   * **Day-0（`ephemeral_pubkey` 指定時）**：制御マシン上に `~/.ssh/<target_user>.key` が既に存在していても、一時ブートストラップ鍵（`ephemeral_pubkey` + `/tmp/lab_bootstrap_keys/id_ed25519`）を最優先で使用します。その後、`lab-init` ステップ 5 で恒久鍵へローテーションします。
   * **Day-2（`ephemeral_pubkey is None`）**：既存の恒久鍵（`~/.ssh/<target_user>.key`）を使用し、`ssh-keygen -y -P "" -f` で公開鍵を動的に導出します（導出失敗時のみ `.pub` ファイルへフォールバック）。
2. **PTY 対話シミュレーション（`execute_pty_ssh`）**：
   Python 標準の `pty` モジュールで実際の制御端末（TTY）を確保し、`sshpass` や `pexpect` なしで SSH パスワード・sudo パスワード・ホスト鍵確認プロンプトを処理します（`[INV-01]`）。
3. **保存パスの解決（`_get_nodes_dir()`）**：
   * `LAB_NODES_DIR` または `LAB_INIT_WORK_DIR` 設定時（`lab-init` 実行中）は `/tmp/.../conf/nodes/` に出力されます。
   * 単独の Day-2 操作時は `conf/nodes/<hostname>.json` に永続化されます。
