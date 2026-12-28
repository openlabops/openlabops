# CI/CD Workflows & SSH Key Mapping

This document maps Gitea Actions secrets and canonical SSH key roles to the actual workflows in `openlabops/.gitea/workflows/`.

For key role contracts and permissions, see [ssh-keys-spec.md](ssh-keys-spec.md).

---

## 1. Gitea Actions Secrets Matrix

| Secret Name | Purpose | Used By | Scope / Blast Radius |
| :--- | :--- | :--- | :--- |
| **`BOT_TOKEN`** | Restricted `ci-bot` API token for dispatching workflows in `openlab-workflows` | `deploy-ops-tools.yml`, `deploy-host-key.yml`, `rotate-*-keys.yml`, `pull-docker-compose.yml` | Scoped to **`["write:repository", "read:organization"]`**; isolated to `openlab-workflows` via `CI-Dispatchers` team (`openlab-secrets`, `openlab-operations`, `openlab-configs` return `404`). |
| **`GH_TOKEN`** | Optional GitHub PAT for syncing GitHub SSH keys | `rotate-git-keys.yml` | Least-privilege `admin:public_key` only. |
| **`MASTER_TOKEN`** | Organization-level Gitea admin token (**never written to endpoints**) | Runner-side cross-repo checkout and key-rotation APIs | Full Admin inside Gitea Actions Secrets only. |

---

## 2. Persistence-First Key Rotation Sequence

```mermaid
sequenceDiagram
    autonumber
    participant Runner as Gitea Actions Runner
    participant Secrets as openlab-secrets
    participant Target as Managed Linux Nodes
    participant Tmp as /tmp/ssh_rotation

    Runner->>Tmp: 1. Generate new Ed25519 keypair (0600)
    Runner->>Secrets: 2. Checkout via http.extraheader and load old key
    Runner->>Target: 3. Stage 1 (add_new_key): Append new pubkey with from="..."
    Runner->>Target: 4. Stage 2 (verify_new_key): Verify SSH with new key
    alt All nodes succeed
        Runner->>Secrets: 5. Persist new keypair [skip ci]
        Runner->>Target: 6. Stage 3 (remove_old_key): Remove deprecated pubkey
    else Any node fails
        Runner->>Runner: Abort and keep old key (zero lockout)
    end
```

---

## 3. Canonical Key Roles in OpenLabOps

1. **`ansible` (`ansible.key`)**: Automation key used by Gitea Act Runner to connect to the `ansible` account on managed nodes. Constrained by `from="..."` matching actual push Runner source IP(s) (`push_source_ips`).
2. **`user` (`id_user.key`)**: Interactive operator key for the `labadmin` account on standard Linux nodes.
3. **`git` (`git.key`)**: SSH deploy/fetch key for GitOps repository operations.
4. **Per-Endpoint Keys (`$hostname.pub`)**: Distributed to `labadmin` via `deploy-endpoint-key.yml` / `deploy-host-key.yml` and revoked via `revoke-host-key.yml`. Never written to the `ansible` automation account.
