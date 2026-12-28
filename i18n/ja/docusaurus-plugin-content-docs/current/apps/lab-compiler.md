---
id: lab-compiler
title: "マニフェストコンパイラ (lab-diff & lab-apply)"
sidebar_position: 4
---

# `lab-diff` & `lab-apply` — 宣言型マニフェストコンパイラ

**エントリーポイント：** `bin/lab-diff`、`bin/lab-apply` → **エンジン：** `engine/compiler.py`

マニフェストコンパイラはサイトマニフェスト（`conf/openlab.manifest.yml` または `--manifest FILE`）に基づいて `templates/` 配下の Jinja2 スタイルテンプレートをレンダリングし、下流の連携リポジトリへ同期します。

## `lab-diff`

ファイルを一切書き込まず、ドライランモードでレンダリング結果と現在の下流連携リポジトリの差分を比較します。

```bash
lab-diff [--manifest FILE] [--dest-prefix PREFIX] [--base-dir DIR]
```

## `lab-apply`

`bin/lab-apply` は内部で `engine/compiler.py --apply` を直接呼び出し、`group_vars/all.yml`、`ansible/inventory/hosts.yml`、`ssh-config`、`backup_profiles.yml`、Gitea Actions ワークフローをレンダリングして下流ターゲットディレクトリへ書き込みます。変更を書き込まずにドライラン比較のみ行う場合は `lab-diff` を使用してください。

```bash
lab-apply [--manifest FILE] [--site NAME] [--dest-prefix PREFIX]
          [--base-dir DIR] [--create-dest-dirs] [--ops-internal]
          [--full-federation] [--ssh-config-only]
```

| オプション | 説明 |
| :--- | :--- |
| `--manifest FILE` | サイト YAML マニフェストのパス。 |
| `--site NAME` | サイトオーバーレイ名（デフォルトはマニフェストの cluster 名から自動検出）。 |
| `--dest-prefix PREFIX` | 下流リポジトリのプレフィックス（例：`openlab-`）。 |
| `--base-dir DIR` | `<prefix>operations`、`<prefix>configs`、`<prefix>secrets`、`<prefix>workflows` を格納する親ディレクトリ。 |
| `--create-dest-dirs` | 下流ターゲットディレクトリが未作成の場合に自動作成。 |
| `--ops-internal` | レンダリング結果を内部リポジトリパスへも直接反映（`lab-init` 中は `/tmp` 出力のためスキップ）。 |
| `--full-federation` | テンプレート以外の全コアコードおよびオーバーレイを下流リポジトリへ同期。 |
| `--ssh-config-only` | `ssh_config.j2` のみを configs および secrets リポジトリへレンダリング。 |
