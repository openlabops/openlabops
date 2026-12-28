# `gitea_api.py` — Zero-Dependency Gitea REST API Client

`tools/lib/core/gitea_api.py` wraps `urllib.request` to dispatch Gitea Actions workflows using the restricted `ci-bot` token stored at `/usr/local/etc/openlab/.gitea_token` (`0600`, scopes `["write:repository", "read:organization"]`).
