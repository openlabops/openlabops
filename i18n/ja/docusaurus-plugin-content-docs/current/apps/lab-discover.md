---
id: lab-discover
title: "テレメトリ収集と分類器"
sidebar_position: 3
---

# `lab-discover` & `classifier.py` — センシング収集とインベントリコンパイル

OpenLabOps は**ハードウェア/サービステレメトリ（CMDB）**と **Ansible 分類事実（Inventory）**を厳格に分離します。

---

## `lab-discover`

**エントリーポイント：** `bin/lab-discover` → **エンジン：** `engine/discover.py`

`lab-discover` は管理対象ホストから実機のハードウェア・ランタイム事実を収集する読み取り専用のセンシングプローブです。

```bash
lab-discover [--out-dir DIR] [--node HOST] [--manifest FILE]
```

* SSH 経由で対象ノード上にて `engine/bootstrap_probe.sh` を実行します。
* 構造化 CMDB スナップショットを `node-information/node_<hostname>.json` に保存します：
  * CPU モデル/コア数、総 RAM、ディスク構成、ネットワークインターフェースと CIDR。
  * 稼働中の Docker コンテナワークロードと待ち受け TCP/UDP ポート。
  * セキュリティ監査用のライブ `authorized_keys` フィンガープリント。

---

## `engine/classifier.py`

Pure Python 標準ライブラリによるインベントリコンパイラです（`[INV-01]`、実行時 CUE 依存ゼロ）。

```bash
python3 engine/classifier.py [--diff | --apply] [--sync-tools]
```

* `conf/nodes/*.json`（`lab-init` 中は `$LAB_INIT_WORK_DIR/conf/nodes/`）から分類 JSON を読み込みます。
* サポート対象ディストリビューション（**Arch Linux**、**Debian**、**Ubuntu**、**Oracle Linux**、**Alpine Linux**、**VMware Photon OS**、汎用 systemd Linux）を自動分類します。
* 次の成果物を生成します：
  * `current.json` スナップショット（`tools/conf/current.json` または `/usr/local/bin/openlab/conf/current.json` にもミラーリング）。
  * OS ファミリー・ロール・サブネット別に分類済みの `ansible/inventory/hosts.yml`。
* `LAB_INIT_WORK_DIR` が有効な間、すべての出力は `/tmp` 内に留まり親リポジトリをクリーンに保ちます。
