---
id: lab-status-and-ssh
title: "Cluster Health & SSH Lifecycle"
sidebar_position: 5
---

# Cluster Health & SSH Lifecycle CLI

These tools live in `tools/bin/` and run with zero external Python dependencies (`[INV-01]`). Remote Ansible operations are dispatched to Gitea Actions via `tools/lib/core/gitea_api.py`.

---

## `lab-status`

**Engine:** `tools/lib/lab_status.py`

Real-time cluster health probe, SSH key status check, and `authorized_keys` backdoor auditor.

```bash
lab-status [-q] [-k] [-a] [-n] [-d] [-p HOST] [-b | -t] [--json]
```

* `-q, --quick`: Probe localhost only (skip remote fleet).
* `-k, --keys-only`: Display managed SSH private/agent key status only.
* `-a, --audit-keys`: Deep-audit `authorized_keys` across all nodes against known manifest/secrets fingerprints to detect unauthorized keys.
* `-n, --nodes-only`: Display server nodes and package status only.
* `-p, --probe HOST`: Probe a single host with full diagnostics (`-d` for STDERR/exit code).
* `-b` / `-t` / `--json`: Switch between Box Cards UI, plain table (default), or structured JSON.

---

## `lab-ssh`

**Engine:** `tools/lib/lab_ssh.py`

Central SSH lifecycle manager and 3-phase zero-downtime key rotation dispatcher.

```bash
lab-ssh [-a | --rotate-all] [--rotate-ansible] [--rotate-storage] [--rotate-git]
        [-t TARGET] [-g [HOSTNAME]] [--sync-keys] [--sync-config]
        [--clean-auth-keys] [--apply] [--revoke HOSTNAME]
```

* `--rotate-ansible` / `--rotate-git` / `--rotate-all`: Dispatches Gitea Actions workflows (`rotate-ansible-keys.yml`, `rotate-git-keys.yml`) for persistence-first zero-downtime key rotation.
* `-g [HOSTNAME]`: Generates a per-host endpoint Ed25519 keypair and deploys the public key.
* `--sync-keys` / `--sync-config`: Synchronizes managed keys and standardized `~/.ssh/config` host aliases.
* `--clean-auth-keys [--apply]`: Audits remote `authorized_keys` across the fleet (dry-run by default; pass `--apply` to purge stale/unauthorized entries).
* `--revoke HOSTNAME`: Globally revokes a decommissioned endpoint's public key across the fleet.

---

## `lab-git-watch`

**Entrypoint:** `bin/lab-git-watch` (`tools/bin/lab-git-watch`) → **Engine:** `tools/lib/lab_git_watch.py`

Lightweight Git synchronization watcher and dirty/ahead safeguard timer (provisioned via `setup-git-watch.yml`).

```bash
lab-git-watch [--pull] [--fetch-only] [--no-fetch] [--json] [-q | --quiet] [PATH ...]
```

* Runs Git operations with `GIT_OPTIONAL_LOCKS=0` and `GIT_TERMINAL_PROMPT=0` so background checks never lock user repositories or hang on prompts.
* **HOLD Safeguard**: If a repository has uncommitted changes (`dirty_count > 0`) or unpushed local commits (`ahead > 0`), it enters a `DIRTY_HOLD`, `AHEAD_HOLD`, `DIRTY_AHEAD_HOLD`, or `DIVERGED_HOLD` state and refuses `--pull` (`git pull --ff-only`).
* Writes a status cache (`git-watch-cache.json`) collected by `live_probe.py` and highlighted in the `lab-status` fleet dashboard.

---

## `clean-authorized-keys`

**Entrypoint:** `tools/bin/clean-authorized-keys` → **Engine:** `tools/lib/clean_authorized_keys.py`

Standalone auditor and cleaner for remote `authorized_keys` files (dispatches `clean-authorized-keys.yml`).

```bash
clean-authorized-keys [-t TARGET] [-c | --check] [--apply] [-y | --yes]
```

---

## `lab-boot-sync`

**Entrypoint:** `bin/lab-boot-sync` (`tools/bin/lab-boot-sync`) → **Engine:** `tools/lib/lab_boot_sync.py` & `tools/lib/core/lockout.py`

Endpoint boot public key synchronizer and lockout guard (active on intermittent `desktop`/`endpoint` nodes with `always_online: false`; exempts always-online `dev` stations).

```bash
lab-boot-sync [-c | --check] [-f | --force] [-w | --wait] [--timeout SEC]
              [--target-host HOST] [--target-user USER]
```

* Compares local state with remote `openlab-secrets` commit SHA.
* If stale, dispatches `deploy-ssh-keys.yml`, waits for convergence (`-w`), and writes `/run/openlab/synced_ok` so lockout guards (`tools/lib/core/lockout.py`) can unlock safely without locking out the operator.
