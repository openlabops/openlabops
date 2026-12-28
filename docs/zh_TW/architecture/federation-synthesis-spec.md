# 聯邦合成與 OpenLabOps 蒸餾規格

OpenLabOps 自上游母體透過**零洩漏脫敏閘門**（`[INV-12]`）蒸餾產出：

- 嚴禁出現任何私有主機名稱、網域、子網段、使用者帳號、公網 IP 或金鑰檔名。
- 特化韌體設備程式碼採完全排除，禁止以假標籤替換。
- 下游產出遵循四庫聯邦架構（`openlab-operations`, `openlab-workflows`, `openlab-configs`, `openlab-secrets`）。
- `ci-bot` 僅具最小 scopes `["write:repository", "read:organization"]`，透過 `CI-Dispatchers` 實體隔離於 `openlab-workflows`（其餘三庫回傳 `404`）。
