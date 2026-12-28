---
id: boot-sync-and-lockout
title: "期限切れ鍵の起動時自動同期とロックアウト保護"
sidebar_position: 4
---

# 起動時自動同期とロックアウト保護ガード

ワークステーションやノート PC などの間欠稼働ノード（`always_online: false`）は、電源オフ中にクラスター全体の SSH 鍵ローテーションを逃すことがあります。再起動時、ローカルの `authorized_keys` には古い公開鍵が残っています。

OpenLabOps は HTTP 経由で秘密鍵を配布することなく（`[INV-02]`）、この問題を自動解決します：

```mermaid
sequenceDiagram
    participant N as 間欠稼働ノード
    participant G as Gitea (openlab-secrets & Actions)
    N->>G: /etc/<prefix>/last_synced_commit と secrets HEAD SHA を比較
    alt SHA 一致 (Fast Path)
        N->>N: /run/<prefix>/synced_ok を作成 (ロック解除)
    else SHA 相違 (ローテーション未適用)
        N->>G: deploy-ssh-keys.yml を起動 (source_commit_sha, deploy_client_keys=false)
        G->>N: source_commit_sha の履歴鍵で認証ログイン
        G->>N: 最新公開鍵を配布、旧鍵を削除、last_synced_commit を更新
        N->>N: /run/<prefix>/synced_ok を作成 (ロック解除)
    end
```

## メカニズム詳細

1. **Secrets Git SHA インデックス（`tools/lib/lab_boot_sync.py`）**：
   * 各ノードは `/etc/<prefix>/last_synced_commit` を保持します。
   * 起動時（または `lab-boot-sync` 実行時）、ノードは Gitea API 経由で `<prefix>-secrets` の最新 `HEAD` コミット SHA を照会します。
2. **高速パス vs. ロールフォワード同期**：
   * **SHA 一致**：鍵は最新であるため、直ちに `/run/<prefix>/synced_ok` を作成します。
   * **SHA 期限切れ**：`lab-boot-sync` が `target_hosts`、`source_commit_sha`、`deploy_client_keys=false` を指定して `deploy-ssh-keys.yml` をディスパッチします。Gitea Act Runner は `source_commit_sha` 時点の旧鍵でログインし、最新の公開鍵を注入・旧鍵をパージして `/etc/<prefix>/last_synced_commit` を更新します。
3. **ロックアウトガード（`tools/lib/core/lockout.py`）**：
   * 間欠稼働ノードでは `/run/<prefix>/synced_ok` が存在するまで `lab-*` 自動化コマンドをロックし、古い認証情報での誤操作を防ぎます。
   * 常時稼働の管理コンソール（`always_online: true`）はこのロックアウトの対象外です。
