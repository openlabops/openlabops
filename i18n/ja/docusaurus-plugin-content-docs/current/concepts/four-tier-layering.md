---
id: four-tier-layering
title: 4層コードレイヤー構造（L0–L3）
sidebar_position: 7
---

# 4層コードレイヤー構造（`L0 / L1 / L2 / L3`）

OpenLabOps はすべての Python モジュールと CUE 契約において厳格な4層分離を適用し、コアロジック・自動化 API・人間向け UI を独立してテスト・再利用可能に保っています。

## レイヤー定義と境界ルール

| レイヤー | 呼び出し方式 | 許可事項 | 禁止事項 |
| :--- | :--- | :--- | :--- |
| **L0（原子コア）** | 同一プロセス `import` | ステートレスな純粋計算、解析、正規化、検証 | ファイル I/O、ネットワーク、ANSI 色、`argparse`、`sys.exit()` |
| **L1（オーケストレーション）** | 同一プロセス `import` | L0 の合成、SSH/PTY、Gitea API、Ansible 起動。`dict` または例外を返す | `argparse`、`sys.exit()`、ANSI 色、`input()` |
| **L2（ゼロ UI API / CLI）** | プロセス間（`CLI` / 将来の `HTTP`） | 引数検証 → L1 呼び出し → CUE 準拠 JSON + 終了コード出力 | 対話入力、`curses`、ANSI 色、業務ロジック |
| **L3（統合 UI / ロール）** | 人間による操作 | L2 を呼び出すメニュー・カード・ロール別コンソール | 業務計算・低レベル直接結合 |

## モジュール一覧

### L0 — 原子コア
* `engine/core/classifier_core.py` — `OS_FAMILY_SIGNATURES`、ノード分類、`hosts.yml` 描画
* `engine/core/compiler_core.py` — 軽量テンプレートエンジンと許可リスト
* `engine/core/onboard_core.py` — ホスト名検証とノード事実正規化
* `engine/core/text_core.py` — 純粋な CJK/表示幅折り返し処理
* `tools/lib/core/status_core.py` — Git 同期サマリ集計（ANSI ゼロ）
* `tools/lib/core/upgrade_core.py` — `REMOTE_UPGRADE_CMDS`、`build_remote_upgrade_command()`
* `tools/lib/core/validators_core.py` — `compute_git_blob_sha()`、YAML 行検証、鍵名検証
* `tools/lib/core/export_core.py` — Push / Pull 共通許可リストと KDE 除外ルール

### L1 — オーケストレーション（`engine/ops/`）
* `engine/ops/base.py` — パス解決、`is_openlab_mode()`、デフォルト値集約（`get_default_*`）
* `engine/ops/node.py` — Push サブネット解決、鍵失効、ノード除籍
* `engine/ops/init.py` — Gitea HTTP、PAT 検証、事前チェック、一時鍵生成
* `engine/ops/fed.py` — `ci-bot` / `MASTER_TOKEN`、4リポジトリ初期化、`fetch_gitea_runner_token()`
* `engine/ops/ssh_pty.py` — ゼロ依存 `pty` SSH 自動化と `parse_day0_manifest()`
* `engine/ops/deploy.py` — `export_site_manifest()`、`deploy_compose_service()`、`deploy_ops_tools_and_configs()`
* `engine/ops/rotate.py` — 3フェーズ鍵ローテーション引き継ぎ（`run_key_rotation_handover()`）
* `engine/ops/probe.py` — 既存 SSH 鍵疎通・パスワードレス `sudo` 検証
* `engine/ops/sync.py` — `compute_federation_diff()`、`sync_directory_tree()`
* `tools/lib/core/lockout.py` — 純粋 L1 `get_lockout_report()`（opt-in）

### L2 — ゼロ UI ヘッドレス API（`engine/api/`）
* `engine/api/resp.py` — 統一 `ok_payload()`、`err_payload()`、`emit_json()`
* `engine/api/cli.py` — 純粋 JSON サブコマンド：`defaults`、`net-detect`、`push-subnets`、`preflight`、`node-decomm`、`lockout`、`nodes`、`fed-diff`
* `engine/api/http.py` — ゼロ依存標準ライブラリ HTTP JSON ラッパー（`/health`、`/api/v1/<action>`）
* `tools/lib/lab_pull.py` & `tools/lib/lab_export.py` — 対称 Pull ランナー（`sparse-checkout` + 隔離 venv）と許可リストエクスポート CLI

### L3 — 最小権限ロール UI（`engine/ui/` & `tools/lib/`）
* `engine/ui/node.py` — 読み取り専用基盤（`defaults`、`lockout`、`nodes`）
* `engine/ui/console.py` — `node + pull set`（`net-detect`、`push-subnets`）
* `engine/ui/admin.py` — `node + full - pull set`（`preflight`、`node-decomm`）
* `engine/ui/wiz.py` — 共通ウィザード UI とノード救済ダイアログ
* `tools/lib/status_ui.py` — ターミナルカード描画（`card_top`、`card_row`、`card_div`、`card_bot`）
