# 端點 SSH 金鑰公用工具

- `tools/bin/generate-host-ssh-key` — 產生端點專屬 Ed25519 金鑰對並註冊公鑰。
- `tools/bin/revoke-host-ssh-key` — 自全網吊銷端點公鑰。
- `tools/bin/clean-authorized-keys` — 稽核並清理未授權或過期之 `authorized_keys`。
- `tools/bin/sync-ssh-config` / `tools/bin/sync-ssh-keys` — 同步 SSH Client 設定與金鑰。
