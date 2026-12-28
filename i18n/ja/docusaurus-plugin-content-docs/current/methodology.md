---
id: methodology
title: Antigravity Vibe Coding と AI SRE
sidebar_position: 5
---

# Antigravity Vibe Coding と AI 支援運用（AI SRE）

**OpenLabOps** は設計段階から **Google Antigravity (AGY) Vibe Coding** によって構築されました。人間のアーキテクトが不変条件（Invariants）と設計意図を定義し、AI コーディングエージェントが厳格なガードレール内で実装・テスト・検証を実行する構造化された協業ワークフローです。

---

## 1. 人間と AI の協業モデル

従来の「Vibe Coding」は、インフラプロジェクトにおいて依存関係の肥大化、規約のドリフト、テストの省略により破綻しがちです。OpenLabOps は次の 3つの仕組みでこれを解決します：

### A. 機械強制されるエンジニアリング契約（`AGENTS.md`）
その場限りのチャットプロンプトではなく、すべてのアーキテクチャ規則が `AGENTS.md` に交渉不可の不変条件として明文化されています：
* **外部依存ゼロ（`[INV-01]`）**：100% Python 3 標準ライブラリのみでの実装を強制。
* **平文エンドポイント認証情報ゼロ（`[INV-02]`）**：AI による秘密鍵やハードコードされたトークンの生成・コミットを禁止。
* **本番ツール実機検証（`[INV-09]`）**：テストにおけるモックバイパスや例外の握りつぶしを禁止し、実 Docker/Dagger サンドボックスでの検証を義務付け。

### B. 仕様優先 3段階パイプライン（`[INV-10]`）

```mermaid
flowchart LR
    I["1. 設計意図<br/>要件とアーキテクチャ決定"] -->|"文書化"| D["2. 正式仕様<br/>docs/ + AGENTS.md + schema/*.cue<br/>cue vet 検証"]
    D -->|"実装"| C["3. コード & Playbook<br/>engine/ + tools/ + ansible/"]
    C -->|"検証"| T["4. 実サンドボックス<br/>unittest + Dagger DinD + DR 演習"]
```

1. **設計意図の定義**：コード変更前にアーキテクチャ要件とセキュリティ境界を明確化します。
2. **仕様とスキーマの整合**：AI はまず正式な `docs/`、`AGENTS.md`、`schema/*.cue` を更新します（`cue vet ./schema/` で検証）。
3. **実装と実機検証**：仕様整合が完了した後にのみ Python/Ansible コードを編集し、単体テスト・CUE・Dagger E2E テストを実行します。

---

## 2. ハード境界内での安全な AI SRE 運用

OpenLabOps はアーキテクチャレベルでセキュリティ境界とブラストラディウス隔離を強制しているため、無制限の root 権限や SSH 秘密鍵を渡すことなく AI SRE エージェントを安全に運用へ組み込めます。

### ハード境界内の AI SRE 実践ワークフロー

1. **フリート健全性とセキュリティのトリアージ（読み取り専用）**：
   * `lab-status --json` — 全管理ノードの構造化 JSON テレメトリ（`lab-git-watch` の HOLD 状態を含む）を取得。
   * `lab-status -a` — 全ノードの `authorized_keys` フィンガープリントをライブ監査し、未承認鍵を検出。
   * `node-information/node_<hostname>.json` — 変更提案前にメモリ、ディスク、稼働コンテナ、待ち受けポートを確認。
2. **CI/CD 障害の原因診断**：
   * `lab-tools --plain inspect-run <ID>` — TTY や Runner への直接 SSH なしで Gitea Actions の実行ログ全体を取得。
3. **監査付き修復ディスパッチ**：
   * AI SRE エージェントは `ci-bot` トークンを用いて、`lab-setup -s <step>`、`lab-upgrade`、`lab-ssh --rotate-ansible` などの事前承認済み GitOps ワークフローを起動します。
   * `ci-bot` は `openlab-operations` を変更する権限を**物理的に持たない**ため、AI SRE が Ansible Playbook を書き換えたり `openlab-secrets` を持ち出したりすることは不可能です。
4. **適用前スキーマガードレール**：
   * AI が提案するマニフェストやネットワーク変更は、`lab-diff` / `lab-apply` で下流設定をレンダリングする前に必ず `cue vet ./schema/` を通過しなければならず、`lab-boot-sync` と永続化優先の鍵ローテーションにより人間の管理者がロックアウトされることを防ぎます。
