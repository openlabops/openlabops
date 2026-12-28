---
id: lab-status-and-ssh
title: "クラスター状態と SSH ライフサイクル"
sidebar_position: 5
---

# クラスター状態 & SSH ライフサイクル CLI

これらのツールは `tools/bin/` に配置され、外部 Python 依存ゼロ（`[INV-01]`）で動作します。リモート Ansible 処理は `tools/lib/core/gitea_api.py` 経由で Gitea Actions へディスパッチされます。

---

## `lab-status`

**エンジン：** `tools/lib/lab_status.py`

リアルタイムクラスター健全性プローブ、SSH 鍵ステータス確認、および `authorized_keys` バックドア監査ツール。

```bash
lab-status [-q] [-k] [-a] [-n] [-d] [-p HOST] [-b | -t] [--json]
```

* `-q, --quick`：ローカルホストのみプローブ（リモートフリートをスキップ）。
* `-k, --keys-only`：管理対象 SSH 秘密鍵 / Agent 鍵ステータスのみ表示。
* `-a, --audit-keys`：全ノードの `authorized_keys` をディープ監査し、マニフェストおよび secrets のフィンガープリントと照合して未承認鍵を検出。
* `-n, --nodes-only`：サーバーノードとパッケージ更新状態のみ表示。
* `-p, --probe HOST`：単一ホストを詳細診断付きでプローブ（`-d` で STDERR/終了コードを表示）。
* `-b` / `-t` / `--json`：ボックスカード UI、プレーンテーブル（デフォルト）、構造化 JSON 出力を切り替え。

---

## `lab-ssh`

**エンジン：** `tools/lib/lab_ssh.py`

一元的な SSH ライフサイクル管理および永続化優先ゼロダウンタイム鍵ローテーションディスパッチャー。

```bash
lab-ssh [-a | --rotate-all] [--rotate-ansible] [--rotate-storage] [--rotate-git]
        [-t TARGET] [-g [HOSTNAME]] [--sync-keys] [--sync-config]
        [--clean-auth-keys] [--apply] [--revoke HOSTNAME]
```

* `--rotate-ansible` / `--rotate-git` / `--rotate-all`：Gitea Actions ワークフロー（`rotate-ansible-keys.yml`、`rotate-git-keys.yml`）を起動し、永続化優先のゼロダウンタイムローテーションを実行（新公開鍵追加 → 新秘密鍵検証 → Secrets へ永続化 → 旧公開鍵削除）。
* `-g [HOSTNAME]`：エンドポイント用 Ed25519 鍵ペアを生成し公開鍵を配布。
* `--sync-keys` / `--sync-config`：管理鍵および標準化された `~/.ssh/config` ホストエイリアスを同期。
* `--clean-auth-keys [--apply]`：全フリートの `authorized_keys` を監査（デフォルトはドライラン、`--apply` で古い/未承認エントリを削除）。
* `--revoke HOSTNAME`：廃止されたエンドポイントの公開鍵をフリート全体から一括失効。

---

## `lab-git-watch`

**エントリーポイント：** `bin/lab-git-watch`（`tools/bin/lab-git-watch`） → **エンジン：** `tools/lib/lab_git_watch.py`

軽量な Git 同期ウォッチャーおよび未コミット/未プッシュ保護ガードタイマー（`setup-git-watch.yml` 経由で展開）。

```bash
lab-git-watch [--pull] [--fetch-only] [--no-fetch] [--json] [-q | --quiet] [PATH ...]
```

* すべての Git コマンドを `GIT_OPTIONAL_LOCKS=0` と `GIT_TERMINAL_PROMPT=0` 付きで実行し、バックグラウンドチェックが開発者の作業リポジトリをロックしたりプロンプトで停止したりするのを防止。
* **HOLD ガード**：未コミット変更（`dirty_count > 0`）または未プッシュコミット（`ahead > 0`）を検知すると、`DIRTY_HOLD`、`AHEAD_HOLD`、`DIRTY_AHEAD_HOLD`、または `DIVERGED_HOLD` 状態となり、`--pull`（`git pull --ff-only`）を拒否します。
* 状態キャッシュ（`git-watch-cache.json`）を書き出し、`live_probe.py` 経由で収集して `lab-status` ダッシュボードにハイライト表示します。

---

## `clean-authorized-keys`

**エントリーポイント：** `tools/bin/clean-authorized-keys` → **エンジン：** `tools/lib/clean_authorized_keys.py`

リモート `authorized_keys` ファイルを監査・整理するスタンドアロンツール（`clean-authorized-keys.yml` をディスパッチ）。

```bash
clean-authorized-keys [-t TARGET] [-c | --check] [--apply] [-y | --yes]
```

---

## `lab-boot-sync`

**エントリーポイント：** `bin/lab-boot-sync`（`tools/bin/lab-boot-sync`） → **エンジン：** `tools/lib/lab_boot_sync.py` & `tools/lib/core/lockout.py`

エンドポイント起動時公開鍵同期ツールおよびロックアウト防止ガード（`always_online: false` の間欠稼働 `desktop` / `endpoint` ノードで有効。常時稼働の `dev` 管理端末は対象外）。

```bash
lab-boot-sync [-c | --check] [-f | --force] [-w | --wait] [--timeout SEC]
              [--target-host HOST] [--target-user USER]
```

* ローカル状態とリモート `openlab-secrets` のコミット SHA を比較します。
* ズレがある場合は `deploy-ssh-keys.yml` を起動し、収束を待機（`-w`）して `/run/openlab/synced_ok` を書き込むことで、`tools/lib/core/lockout.py` のロックアウトガードを安全に解除します。
