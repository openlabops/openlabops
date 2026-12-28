---
id: lab-init
title: "Day-0 初期化 (lab-init)"
sidebar_position: 1
---

# `lab-init` — Day-0 初期化コマンダー

**エントリーポイント：** `bin/lab-init` → **エンジン：** `engine/initialize.py`

`lab-init` は OpenLabOps の対話型 Day-0 クラスターブートストラッパー（`archinstall` 着想）です。サイト意図の収集を案内し、4リポジトリの Gitea 連携を構築し、一時ブートストラップ鍵で対象ホストをオンボードした後、サブネット制限付きの恒久 SSH 鍵へローテーションして運用ツール群をデプロイします。

## コマンド構文

```bash
lab-init [--lang {zh_TW,en_US,ja_JP}] [--manifest FILE] [--legacy-key FILE]
         [--non-interactive] [--with-gitea-runner]
         [--skip-nodes HOSTS] [--include-appliances] [--include-endpoints]
```

## オプション一覧

| オプション | 説明 |
| :--- | :--- |
| `--lang {zh_TW,en_US,ja_JP}` | セットアップウィザードと展開クラスターの言語/ロケール。 |
| `--manifest FILE` | 宣言型 Day-0 オンボーディングマニフェスト（対話入力をスキップ）。 |
| `--legacy-key FILE` | 混在環境での初期オンボーディング用レガシー SSH 秘密鍵パス。 |
| `--non-interactive` | 対話型 TUI/CLI プロンプトなしの無人自動実行モード。 |
| `--with-gitea-runner` | Gitea Act Runner コンテナ（`ansible-core`）を構成・ビルド。 |
| `--skip-nodes HOSTS` | Day-0 オンボーディングでスキップするホスト名（カンマ区切り）。 |
| `--include-appliances` | アプライアンスノードを Day-0 オンボーディング対象に含める。 |
| `--include-endpoints` | エンドポイントワークステーションを Day-0 オンボーディング対象に含める。 |

## 6ステップ実行ライフサイクル

```mermaid
flowchart LR
    S1["1. サイト意図<br/>(TUI / Manifest)"] --> S2["2. Gitea & 4リポジトリ<br/>(連携構築)"]
    S2 --> S3["3. 一時鍵生成<br/>(/tmp/lab_bootstrap_keys)"]
    S3 --> S4["4. ノード登録<br/>(PTY + プローブ)"]
    S4 --> S5["5. 鍵引継ぎ &<br/>リポジトリ Push"]
    S5 --> S6["6. 完了ダッシュボード<br/>(残留ゼロ)"]
```

1. **隔離された `/tmp` ワークスペース（`LAB_INIT_WORK_DIR`）**：
   起動時に一時ワークスペース（`/tmp/lab_init_work_*`、終了時に自動削除）を作成します。エクスポートされたマニフェスト（`conf/<prefix>.manifest.yml`）、プローブ事実（`conf/nodes/*.json`）、コンパイル済み `hosts.yml`、`tools.config.json` などすべての中間生成物は `/tmp` 内に書き込まれ、親リポジトリを汚染しません。
2. **Gitea & 4リポジトリ連携のプロビジョニング**：
   対象の Gitea Organization、`ci-bot` サービスアカウント＋トークン、および 4つの下流リポジトリ（`<prefix>-operations`、`<prefix>-workflows`、`<prefix>-configs`、`<prefix>-secrets`）を作成し初期コミットを配置します。
3. **一時ブートストラップ鍵（`/tmp/lab_bootstrap_keys/`）**：
   初期探索プローブが任意の経路で接続できるよう、`from="..."` 制限のない一時 Ed25519 鍵ペアを `/tmp` に生成します（`~/.ssh/` には置きません、`[INV-02]`）。
4. **動的ノードオンボーディング**：
   選択した各ホストに対して `ephemeral_pubkey` 付きで `onboard_node()`（`engine/onboard.py`）を呼び出し、`/tmp` ワークスペース上で `engine/classifier.py --apply` を実行して `current.json` と `ansible/inventory/hosts.yml` を生成します。
5. **恒久鍵への引継ぎとリポジトリ Push**：
   * **公開鍵/秘密鍵の整合性保証**：`ssh-keygen -y -P "" -f` で `~/.ssh/<ansible_user>.key` から権威ある公開鍵を直接導出し、不一致や古い `*.key.pub` があればローテーション前に自動修復します。
   * **3段階ゼロダウンタイムローテーション**：`from="<allowed_subnets>"` 制限付きで恒久公開鍵を注入し、`BatchMode=yes` 接続を検証した上で一時鍵を削除します。
   * **レート制限耐性（`_run_ssh_with_backoff`）**：`kex_exchange_identification`、`Connection reset by peer`、`Connection timed out` など一時的な SSH ハンドシェイク失敗を指数バックオフで自動リトライし、`MaxStartups` やファイアウォール制限の誘発を回避します。
   * **コンパイル & Push**：`/tmp` 内でテンプレートをコンパイルし、最新の `node-information/node_*.json`・マニフェスト・公開鍵を Gitea `configs` / `secrets` へプッシュして、`deploy-ops-tools.yml` により `lab-*` CLI 群を配布します。
6. **完了ダッシュボード**：
   クラスター概要、マスク済み `ci-bot` トークン配置先（`/usr/local/bin/<prefix>/.gitea_token`、権限 `0600`）、有効な `from="..."` CIDR 制限を表示し、ローカル残留ゼロを確認します。
