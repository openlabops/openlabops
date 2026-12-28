# Code + Config 分離規劃書

OpenLabOps 將不可變框架程式碼與站點宣告、動態節點事實徹底解耦（`[INV-03]`）：

- **Tier 1（`core`）**：`conf/core.manifest.yml` 與 `schema/*.cue` — 不可變合約、四庫聯邦架構與標準金鑰角色。
- **Tier 2（`site`）**：`conf/openlab.manifest.yml` — 站點專屬參數，由 `lab-init` 互動收集或透過 `--manifest` 載入。
- **Tier 3（`node`）**：`conf/nodes/*.json` — 探針採集之動態事實，由 `engine/classifier.py` 動態編譯至 `ansible/inventory/hosts.yml`。

下游四庫實體隔離爆炸半徑：`openlab-operations`（劇本與工具）、`openlab-workflows`（CI/CD 派發，`ci-bot` 僅限此庫）、`openlab-configs`（CMDB 遙測）與 `openlab-secrets`（金鑰與機密）。
