# `gitea_api.py` — 零依賴 Gitea REST API 客戶端

`tools/lib/core/gitea_api.py` 透過 `urllib.request` 搭配 `/usr/local/etc/openlab/.gitea_token`（`0600`，scopes `["write:repository", "read:organization"]`）派發 Gitea Actions 工作流。
