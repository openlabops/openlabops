# SSH Keys & Secure Connectivity Specification (`ssh-keys-spec.md`)

This document defines the canonical SSH key roles, file permissions, source IP pinning, and boot-sync lockout guard for OpenLabOps.

Canonical contracts are defined in [conf/core.manifest.yml](../../conf/core.manifest.yml), [schema/keys.cue](../../schema/keys.cue), and [schema/network.cue](../../schema/network.cue).

---

## 1. Security Principles

1. **Dedicated Automation Account**: Only the `ansible` role key (`ansible.pub`) may be installed into the automation account's `authorized_keys`. Never install personal endpoint keys there.
2. **Endpoint Keys Target `labadmin`**: Per-endpoint public keys (`$hostname.pub`) are deployed exclusively to the operator account (`labadmin`).
3. **Zero Private Keys in Repository (`[INV-02]`)**: Private keys (`*.key`) remain on their origin host (`~/.ssh/`) or in the dedicated Secrets repo managed by Actions—never in `openlabops`.
4. **Strict File Permissions**: `~/.ssh` = `0700`, private keys (`*.key`) = `0600`, public keys (`*.pub`) = `0644`.
5. **Source IP Pinning (`push_subnets` ≠ `push_source_ips`)**: `push_subnets` defines managed target CIDRs; `push_source_ips` defines the actual automation Runner origin IP(s) placed inside `from="..."`.

---

## 2. Canonical Key Roles

| Role | Manifest Key | Default Algorithm | Target Account | Responsibility |
| :--- | :--- | :--- | :--- | :--- |
| **`ansible`** | `keys.ansible` (`ansible.key`) | Ed25519 | `ansible` | Stateless automation via Gitea Act Runner |
| **`user`** | `keys.user` (`id_user.key`) | Ed25519 | `labadmin` | Interactive operator login |
| **`git`** | `keys.git` (`git.key`) | Ed25519 | `git` | GitOps repository fetch/push (incl. `lab-pull` / `lab-export`) |

---

## 3. Key Comment Tagging Convention

Generated keys include a timestamped comment (`YYYYMMDDHHMM`):
- `lab-ansible-YYYYMMDDHHMM`
- `openlab-YYYYMMDDHHMM`
- `git-openlab-YYYYMMDDHHMM`
- `$hostname-client-YYYYMMDDHHMM`

---

## 4. Boot Sync & Lockout Guard (`lab-boot-sync`)

1. Nodes compare `/etc/openlab/last_synced_commit` against the remote `openlab-secrets` commit SHA.
2. On mismatch, the node dispatches `deploy-ssh-keys.yml` using its restricted `ci-bot` token (`["write:repository", "read:organization"]`).
3. Until convergence writes `/run/openlab/synced_ok` (`tmpfs`), `lab-*` remote operations remain guarded on intermittent endpoints (`always_online: false`).
