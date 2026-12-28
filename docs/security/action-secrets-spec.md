# CI/CD Action Secrets & Token Boundaries (`action-secrets-spec.md`)

This specification defines the Gitea Actions Secrets, least-privilege `ci-bot` token scopes, token storage paths, and internal HTTP threat model for OpenLabOps.

---

## 1. Two-Tier Token Architecture

| Secret / Token | Storage Location | Account | Permissions / Scopes | Blast Radius |
| :--- | :--- | :--- | :--- | :--- |
| **`MASTER_TOKEN`** | Gitea Org Actions Secrets **only** (never on endpoints) | Org admin (`labadmin`) | Full Admin (`all`) | Cross-repo checkout and key-rotation APIs inside Runner only |
| **`BOT_TOKEN` / `.gitea_token`** | `/usr/local/etc/openlab/.gitea_token` (`0600`) | `ci-bot` (`is_admin=False`) | **`["write:repository", "read:organization"]`** | Member of `CI-Dispatchers` team (`all_repos=False`, `openlab-workflows` only). Returns **`404`** on `openlab-secrets`, `openlab-operations`, and `openlab-configs`. |
| **`GH_TOKEN`** | Gitea Org Actions Secrets | Operator GitHub account | `admin:public_key` | Optional GitHub SSH key sync (`rotate-git-keys.yml`) |

> Note: Gitea has **no** standalone `workflow` or `actions` PAT scope. Triggering `workflow_dispatch` via the REST API requires `write:repository`.

---

## 2. Token Storage & Legacy Path Cleanup

- **Canonical endpoint path**: `/usr/local/etc/openlab/.gitea_token` (mode `0600`, written atomically).
- **Deprecated paths**: `~/.gitea_token` and `/usr/local/bin/openlab/.gitea_token` are automatically removed by `ansible/playbooks/deploy-ops-tools.yml` (covering both `ansible_user` and `target_account`).
- **No tokens in Git URLs**: `.gitea/actions/checkout-federation` passes credentials via `git -c http.extraheader="Authorization: Basic ..."` so tokens are never written to URLs or `.git/config`.

---

## 3. Internal HTTP Threat Model

When Gitea runs on an isolated LAN/WireGuard network over plain HTTP (`http://gitea.lab`):
1. Filesystem access is restricted to `0600`.
2. Network reachability is constrained to LAN/VPN boundaries.
3. Most importantly, **`ci-bot` blast radius is physically isolated** to `openlab-workflows`—even if leaked, it cannot read `openlab-secrets`, `openlab-operations`, or `openlab-configs`.

---

## 4. Verification Checklist

```bash
# 1. Verify identity (expect login=ci-bot, is_admin=false)
curl -s -H "Authorization: token <CI_TOKEN>" http://gitea.lab/api/v1/user

# 2. Verify workflows repo access (expect 200)
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: token <CI_TOKEN>" \
  http://gitea.lab/api/v1/repos/OpenLabOps/openlab-workflows

# 3. Verify isolation on secrets/operations/configs (expect 404)
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "Authorization: token <CI_TOKEN>" \
  http://gitea.lab/api/v1/repos/OpenLabOps/openlab-secrets
```
