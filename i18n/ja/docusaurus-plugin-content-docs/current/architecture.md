---
id: architecture
title: システムアーキテクチャ
sidebar_position: 2
---

# システムアーキテクチャ

OpenLabOps は**ゼロ依存・宣言的 Homelab 運用フレームワーク（Operations Framework）**であり、2つの直交する分離原則に基づいています：

1. **3層 SSOT 分離**（`core` / `site` / `node`）を、権限境界が分離された 4 つの GitOps リポジトリへ展開。
2. **4層コードレイヤー構造**（`L0 / L1 / L2 / L3`）により、純粋関数・業務ロジック・ゼロ UI API・最小権限の人間向け UI を厳格に分離。

```mermaid
flowchart TB
    subgraph Layers["4層コードアーキテクチャ (L0 -> L3)"]
        L3["L3 ロール別 UI 入口<br/>engine/ui/{node,console,admin,wiz}.py<br/>tools/lib/status_ui.py"]
        L2["L2 ゼロ UI ヘッドレス API / CLI<br/>engine/api/{cli,resp}.py (JSON + CUE)"]
        L1["L1 オーケストレーション層<br/>engine/ops/{base,node,init,fed,ssh_pty,deploy,rotate,probe,sync}.py"]
        L0["L0 原子コア層 (純粋標準ライブラリ)<br/>engine/core/*_core.py + tools/lib/core/*_core.py"]
        L3 --> L2 --> L1 --> L0
    end

    subgraph Federation["4リポジトリ GitOps 連携"]
        OPS["openlab-operations<br/>Playbooks + フレームワーク (ci-bot: RO)"]
        WF["openlab-workflows<br/>CI/CD + Runner ディスパッチ"]
        CFG["openlab-configs<br/>CMDB + ノード事実"]
        SEC["openlab-secrets<br/>公開鍵 + 暗号化 Vault"]
    end

    subgraph Fleet["管理対象 Flat LAN フリート (192.168.1.0/24)"]
        N1["サーバーノード<br/>Arch / Debian / Ubuntu / Oracle"]
        N2["開発・デスクトップ端末<br/>起動時同期ガード"]
        N3["軽量・コンテナノード<br/>Alpine / Photon / Docker"]
    end

    L1 -->|"hosts.yml をコンパイル"| OPS
    L1 -->|"ワークフロー起動 (ci-bot)"| WF
    WF -->|"読み取り専用チェックアウト"| OPS
    WF -->|"テレメトリ書き込み"| CFG
    WF -->|"鍵ポリシーを参照"| SEC
    WF -->|"SSH 経由で Ansible 実行"| Fleet
```

## 1. リポジトリ構造

```text
openlabops/
├── bin/                        # コントロールプレーン入口 (lab-init, lab-node, lab-apply, lab-diff, lab-test)
├── engine/
│   ├── core/                   # L0 純粋関数コア (classifier_core, compiler_core, onboard_core, text_core)
│   ├── ops/                    # L1 オーケストレーション (base, node, init, fed, ssh_pty, deploy, rotate, probe, sync)
│   ├── api/                    # L2 ゼロ UI ヘッドレス JSON API / CLI (resp, cli)
│   ├── ui/                     # L3 最小権限ロール UI / ウィザード (node, console, admin, wiz)
│   └── *.py / bootstrap_probe.sh  # 互換 CLI 入口 (initialize, onboard, compiler, classifier, discover)
├── schema/
│   ├── l0_atoms.cue            # L0 プリミティブ型契約
│   ├── l1_domain.cue           # L1 ドメイン契約
│   ├── l2_cli.cue              # L2 JSON API / CLI 出力契約
│   └── *.cue                   # 不変 SSOT 契約 (invariants, network, roles, keys, nodes)
├── conf/                       # SSOT マニフェストと動的ノード分類 (nodes/*.json)
├── ansible/                    # ステートレスなプレイブック、ロール、group_vars
├── tools/                      # ゼロ依存エンドポイント・運用 CLI (bin/lab-* & lib/{core/*,status_ui.py})
├── workflows/                  # Gitea Actions ワークフローとコンポジットアクション
├── templates/                  # 下流リポジトリ展開テンプレート (ansible, configs, workflows)
├── lang/                       # 多言語 i18n 辞書 (en_US.json, zh_TW.json, ja_JP.json)
└── tests/                      # ユニットテスト (test_core_units, test_ops_modules, test_api_l2, test_ui_roles) と Docker サンドボックス
```

## 2. 4層コードレイヤー構造（`L0 / L1 / L2 / L3`）

| レイヤー | ディレクトリ / モジュール | 責務と契約 |
| :--- | :--- | :--- |
| **L0（原子コア）** | `engine/core/*_core.py`、`tools/lib/core/*_core.py` | ステートレスな純粋関数。ファイル I/O・ネットワーク・ANSI/UI 依存ゼロ。 |
| **L1（オーケストレーション）** | `engine/ops/{base,node,init,fed,ssh_pty,deploy,rotate,probe,sync}.py`、`tools/lib/core/lockout.py` | L0 を組み合わせる業務ロジック。構造化 dict または例外を返し、`argparse` / `sys.exit()` / ANSI を含みません。 |
| **L2（ゼロ UI API / CLI）** | `engine/api/{resp,cli}.py` | AI エージェント、CI ワークフロー、フロントエンド向けの契約境界。純粋 JSON を出力します（`defaults`、`net-detect`、`push-subnets`、`preflight`、`node-decomm`、`lockout`、`nodes`、`fed-diff`）。 |
| **L3（ロール別 UI 入口）** | `engine/ui/{node,console,admin,wiz}.py`、`tools/lib/status_ui.py` | L2 のみを呼び出す最小権限ロール入口：`node`（読み取り専用基盤）、`console`（`node + pull set`）、`admin`（`node + full - pull set`）。 |

詳細は [4層コードレイヤー](./concepts/four-tier-layering.md) を参照してください。

## 3. 3層 SSOT 分離モデル

1. **Tier 1 (`core`)：不変フレームワーク仕様** (`conf/core.manifest.yml`, `schema/*.cue`)
2. **Tier 2 (`site`)：サイト宣言意図** (`conf/openlab.manifest.yml`、`engine/ops/deploy.py` で出力、`engine/ops/fed.py` でプッシュ)
3. **Tier 3 (`node`)：動的マシンテレメトリ** (`conf/nodes/*.json` と `node-information/node_<hostname>.json`、`OS_FAMILY_SIGNATURES` により `hosts.yml` へコンパイル)

## 4. 4リポジトリ連携とブラスト半径の隔離

| リポジトリ | 内容 | `ci-bot` 権限 |
| :--- | :--- | :--- |
| **`openlab-operations`** | Ansible プレイブック、ロール、フレームワーク、CLI ツール | **読み取り専用**（改変不可） |
| **`openlab-workflows`** | Gitea Actions ワークフロー＆コンポジットアクション | **読み取り / ディスパッチ** |
| **`openlab-configs`** | CMDB `node-information/node_*.json`、パッケージ一覧、Markdown マニュアル | **テレメトリ書き込み** |
| **`openlab-secrets`** | 公開鍵、エンドポイント鍵レジストリ、暗号化シークレット | **鍵ポリシー参照** |

## 5. ゼロ依存フレームワークと Gitea Act Runner 実行モデル

* **100% Python 標準ライブラリ (`[INV-01]`)**：`yaml_parser.py`、`gitea_api.py`（`urllib.request`）、`engine/ops/ssh_pty.py`（`pty`）、`ui_curses.py`（`curses`）により外部依存ゼロで動作します。
* **エンドポイント Ansible レス設計**：管理対象ノードには Python 3 と OpenSSH のみ必要です。Ansible プレイブックは **Gitea Act Runner** コンテナ上で一元実行されます。
* **Flat LAN とマルチディストリビューション対応**：`schema/network.cue` が Flat LAN（`192.168.1.0/24`）境界を強制し、`OS_FAMILY_SIGNATURES` により **Arch Linux**、**Debian**、**Ubuntu**、**Oracle Linux**、**Alpine Linux**、**VMware Photon OS**、**SUSE** をネイティブサポートします。
