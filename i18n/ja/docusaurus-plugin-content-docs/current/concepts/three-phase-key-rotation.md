---
id: three-phase-key-rotation
title: "ゼロダウンタイム永続化優先鍵ローテーション"
sidebar_position: 3
---

# ゼロダウンタイム永続化優先 SSH 鍵ローテーション

OpenLabOps は稼働中の SSH 鍵を破壊的な単一ステップで置き換えることは決してありません。Day-0 引継ぎ（`lab-init`）と Day-2 ローテーション（`lab-ssh --rotate-*`）の双方で、厳格な「旧鍵削除前に新鍵を永続化」するプロトコルに従います：

```mermaid
sequenceDiagram
    participant C as 管理端末 / Runner
    participant S as openlab-secrets
    participant N as 管理対象ノード
    Note over C,N: ステージ 1 - 新旧鍵の共存
    C->>N: from="<subnets>" 制限付きの新公開鍵 (YYYYMMDDHHMM) を authorized_keys に追記
    Note over C,N: ステージ 2 - 接続性の実機検証
    C->>N: 新秘密鍵で BatchMode=yes の SSH ログインを検証
    Note over C,S: ステージ 3 - 旧鍵削除前の永続化
    C->>S: 新しい鍵ペアを openlab-secrets へコミット＆プッシュ
    Note over C,N: ステージ 4 - 旧公開鍵の失効と同期
    C->>N: 旧/一時公開鍵を削除し、Runner の ~/.ssh 鍵を再同期
```

## 主な保護メカニズム

1. **秘密鍵からの権威ある公開鍵導出（`ssh-keygen -y`）**：
   鍵の注入または検証の前に、`initialize.py` と `onboard.py` は `ssh-keygen -y -P "" -f <key>` を用いて秘密鍵から直接公開鍵を導出します。既存の `*.key.pub` が古い、または不一致の場合は自動的に再生成し、OpenSSH `identity_sign` エラーを防止します。
2. **旧鍵削除前の Secrets リポジトリ永続化**：
   Day-2 CI ローテーション（`rotate-ansible-keys.yml`、`rotate-git-keys.yml`）では、旧公開鍵を削除する**前**に新しい鍵ペアを `openlab-secrets` へコミット＆プッシュし、後続の配布前に Runner 上の `~/.ssh/<ansible.key>` を新鍵へ更新します。
3. **タイムスタンプ付きコメント（`YYYYMMDDHHMM`）とサブネット制限 `from="..."`（`[INV-05]`）**：
   ローテーションで生成される鍵コメントには `YYYYMMDDHHMM` を付与し、恒久管理鍵には `from="192.168.1.0/24"`（または設定済み内部サブネット）を強制するため、秘密鍵が流出しても未承認ネットワークからは利用できません。
4. **厳格な `BatchMode=yes` 非対話検証**：
   新しい秘密鍵による非対話 `BatchMode=yes` 接続検証が成功した後にのみ旧公開鍵を削除するため、SSH ロックアウトを確実に防ぎます。
