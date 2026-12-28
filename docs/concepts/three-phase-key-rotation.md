---
id: three-phase-key-rotation
title: "Three-Phase Zero-Downtime Key Rotation"
sidebar_position: 3
---

# Three-Phase Zero-Downtime SSH Key Rotation

OpenLabOps never replaces an active SSH key in a single destructive step. Both Day-0 handover (`lab-init`) and Day-2 rotation (`lab-ssh --rotate-*`) follow a strict persistence-first rotation protocol:

```mermaid
sequenceDiagram
    participant C as Control Station / Runner
    participant S as openlab-secrets
    participant N as Managed Nodes
    Note over C,N: Stage 1 - Dual-Key Coexistence
    C->>N: Append new public key (YYYYMMDDHHMM) with from="<subnets>"
    Note over C,N: Stage 2 - Connectivity Verification
    C->>N: Verify BatchMode=yes SSH login with new private key
    Note over C,S: Stage 3 - Persist Before Revocation
    C->>S: Commit and push new keypair to openlab-secrets
    Note over C,N: Stage 4 - Old Key Revocation & Sync
    C->>N: Remove deprecated/ephemeral public key & re-sync ~/.ssh key
```

## Key Safeguards

1. **Authoritative Public Key Derivation (`ssh-keygen -y`)**:
   Before injecting or verifying keys, `initialize.py` and `onboard.py` derive the public key directly from the private key via `ssh-keygen -y -P "" -f <key>`. If an existing `*.key.pub` file is stale or mismatched, it is automatically regenerated to prevent OpenSSH `identity_sign` failures.
2. **Persist to Secrets Before Removing Old Keys**:
   For Day-2 CI rotations (`rotate-ansible-keys.yml`, `rotate-git-keys.yml`), the new keypair is committed and pushed to `openlab-secrets` **before** removing the old public key, and the runner refreshes `~/.ssh/<ansible.key>` prior to post-rotation deployment.
3. **Timestamped Key Tagging (`YYYYMMDDHHMM`) & Subnet-Restricted `from="..."` (`[INV-05]`)**:
   Generated rotation keys include `YYYYMMDDHHMM` comments and permanent management keys enforce `from="192.168.1.0/24"` (or configured internal subnets) so stolen private keys cannot be used from unauthorized networks.
4. **Strict `BatchMode=yes` Verification**:
   Old key revocation only executes after non-interactive `BatchMode=yes` verification succeeds with the new private key, guaranteeing zero SSH lockout.
