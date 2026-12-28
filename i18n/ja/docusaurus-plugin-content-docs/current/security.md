---
id: security
title: "セキュリティポリシーと鍵ライフサイクル"
sidebar_position: 3
---

# セキュリティポリシーと鍵ライフサイクル

OpenLabOps は管理ワークステーション、GitOps 連携、および管理対象 Linux フリート全体でゼロトラストおよび平文エンドポイント認証情報ゼロのセキュリティモデルを徹底します。

## 1. リポジトリ内認証情報ゼロ原則（`[INV-02]`）

* **Git 内に個人エンドポイント秘密鍵やトークンを保存しない**：エンドポイント秘密鍵（`$hostname.key`）や API トークンのリポジトリ保存は厳禁です。
* **ネイティブ OpenSSH 統合**：管理ツールはワークステーションの `~/.ssh/`、`~/.ssh/config`、稼働中の `ssh-agent` に認証を委譲します。
* **トークンのブラストラディウス隔離**：Gitea Actions 自動化ユーザー（`ci-bot`）は `openlab-configs` へのテレメトリ書き込み権限のみを持ち、`openlab-operations` 内の Ansible Playbook やフレームワークコードは改変できません。

## 2. 標準鍵ロールとエンドポイント鍵

フレームワーク内部コードや Playbook は鍵ファイル名をハードコードせず、`conf/openlab.manifest.yml` でマッピングされた 3つの意味的ロールを参照します：

| ロール | 用途 | 標準ファイル名 | ローテーションコマンド |
| :--- | :--- | :--- | :--- |
| **`ansible`** | Gitea Act Runner と Ansible Playbook が使用するステートレス自動化鍵 | `ansible.key` | `lab-ssh --rotate-ansible` |
| **`user`** | 人間の管理者による対話的ログイン用管理鍵 | `id_user.key` | `~/.ssh/` で管理 |
| **`git`** | GitOps リポジトリ同期用の SSH デプロイ/取得鍵 | `git.key` | `lab-ssh --rotate-git` |

### エンドポイント別ワークステーション鍵ライフサイクル
* **発行（`generate-host-ssh-key -H <hostname>`）**：エンドポイント端末上で専用の Ed25519 鍵ペア（`<hostname>.key`）を生成し、公開鍵を `openlab-secrets` に登録して Gitea Actions 経由で `ansible/playbooks/deploy-endpoint-key.yml` を実行します。
* **失効（`revoke-host-ssh-key -H <hostname>`）**：`ansible/playbooks/revoke-host-key.yml` を用いて全フリートの `authorized_keys` から当該公開鍵を即時削除し、`--keep-secrets` 指定時を除き `openlab-secrets` からも削除します。

## 3. 永続化優先ゼロダウンタイム鍵ローテーション

ローテーション中（`lab-ssh --rotate-ansible` / `--rotate-all`）の管理プレーンロックアウトを防ぐため、Gitea Actions ワークフローは永続化優先シーケンス（`ansible/playbooks/rotate-ansible-keys.yml` および `ansible/roles/ssh_keys/tasks/rotate_stage1_add.yml`、`rotate_stage2_verify.yml`、`rotate_stage3_remove.yml`）を実行します：

```mermaid
sequenceDiagram
    participant C as 管理端末 / Runner
    participant S as openlab-secrets
    participant N as 管理対象ノード
    Note over C,N: ステージ 1 - 二重鍵の共存
    C->>N: 新公開鍵 (YYYYMMDDHHMM) を authorized_keys に追記 (旧鍵は維持)
    Note over C,N: ステージ 2 - 接続性検証
    C->>N: 新秘密鍵を使用して SSH ハンドシェイクをテスト
    Note over C,S: ステージ 3 - 削除前の永続化
    C->>S: 新しい鍵ペアを openlab-secrets へコミット＆プッシュ
    Note over C,N: ステージ 4 - 旧鍵の削除
    C->>N: ステージ 2 と 3 の成功後にのみ旧公開鍵を削除
```

旧公開鍵の削除**前**に新しい鍵ペアが `openlab-secrets` へコミット＆プッシュされるため、ローテーション途中で Runner が障害停止しても永久ロックアウトにはなりません。

## 4. SSH 強化、IP ピニング、バックドア監査

* **送信元 IP ピニング**：自動化鍵の `authorized_keys` エントリでは `from="..."` 制限を維持します。
* **SSHD と 2FA ベースライン**：`ansible/roles/baseline/tasks/sshd.yml` および `sshd_2fa.yml`（`harden-ssh-2fa.yml` から起動）は鍵認証のみを許可し、root パスワードログインを無効化、任意で 2FA を構成します。
* **ライブバックドア検出（`lab-status -a`）**：全ノードの `authorized_keys` を監査し、SHA-256 フィンガープリントを `conf/openlab.manifest.yml` および `openlab-secrets` と照合して未承認鍵を即座に `ROGUE` として検出します（未検証のコメント文字列によるダウングレードは行いません）。
* **古い鍵のクリーンアップ（`clean-authorized-keys`）**：ドライラン監査（`--check`）および強制削除（`--apply` または `lab-ssh --clean-auth-keys`）に対応し、`@keep` 保護と空ホワイトリスト防止ガードを備えます。

## 5. 起動時公開鍵同期とロックアウトガード（`lab-boot-sync`）

間欠稼働の `desktop` / `endpoint` ホスト（`always_online: false`）では、`lab-boot-sync` によりオフライン後の鍵不整合ロックアウトを防止します。常時稼働の `dev` 管理端末（`always_online: true`）はロックアウト対象から明示的に除外されます：

```mermaid
flowchart LR
    B["エンドポイント起動 / セッション開始"] --> C{"lab-boot-sync --check<br/>ローカル SHA == リモート openlab-secrets SHA?"}
    C -->|"一致"| U["/run/openlab/synced_ok を書き込み<br/>セッションロック解除"]
    C -->|"不一致 / 古い"| D["Gitea Actions をディスパッチ<br/>deploy-ssh-keys.yml"]
    D --> W["lab-boot-sync --wait<br/>収束をポーリング"]
    W -->|"成功"| U
    W -->|"タイムアウト"| L["ロックアウトガードを維持<br/>管理者に警告"]
```
