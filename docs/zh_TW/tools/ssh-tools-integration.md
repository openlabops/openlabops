# SSH 工具整合指南

OpenLabOps CLI 工具直接委派原生 OpenSSH（`~/.ssh/`、`~/.ssh/config`、`ssh-agent`）處理驗證，嚴禁內嵌私鑰（`[INV-02]`）。端點公鑰部署至 `labadmin`，自動化金鑰部署至 `ansible` 並保留 `from="..."` 限制。
