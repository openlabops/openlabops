# Ansible Roles Modularization Specification

This specification documents the **7 stateless Ansible roles** shipped in `openlabops/ansible/roles/` and formalized in [schema/roles.cue](../../schema/roles.cue).

---

## 1. Design Principles

- **Stateless Roles**: Roles define task logic and safe defaults (`defaults/main.yml`); site parameters are injected via manifests, `group_vars/`, or `--extra-vars`.
- **Distro-Aware**: Supports Arch Linux, Debian/Ubuntu, Oracle Linux/RHEL, Alpine Linux, VMware Photon OS, and openSUSE.
- **Strict Idempotency**: Tasks rely on `stat`, `when`, `creates`, and handlers.

---

## 2. The 7 Canonical Roles

| Role | Path | Responsibility | Supported Targets |
| :--- | :--- | :--- | :--- |
| **`baseline`** | `ansible/roles/baseline/` | Cross-distro Python bootstrap, base packages, timezone, SSH hardening, optional 2FA | `dev`, `servers`, `desktops` |
| **`users`** | `ansible/roles/users/` | Declarative accounts, `visudo`-validated sudoers, `authorized_keys` with `from="..."` | `dev`, `servers`, `desktops` |
| **`dotfiles`** | `ansible/roles/dotfiles/` | Shell configs, editor configs, SSH client config | `dev`, `servers`, `desktops` |
| **`tools`** | `ansible/roles/tools/` | CLI toolchain deployment to `/usr/local/bin/openlab/` and symlinks | `dev`, `servers`, `desktops` |
| **`docker_runtime`** | `ansible/roles/docker_runtime/` | Docker Compose runtime directory and post-push reload hook | `servers`, `dev` |
| **`ssh_keys`** | `ansible/roles/ssh_keys/` | Persistence-first three-phase key rotation (`add_new_key` → `verify_new_key` → `remove_old_key`) | `dev`, `servers`, `desktops` |
| **`kde_profile`** | `ansible/roles/kde_profile/` | Symmetric Push/Pull KDE Plasma declarative profile alignment (`kwriteconfig6`, `layout.js`, `konsole`) | `desktops` |

---

## 3. Syntax Verification

All **23 playbooks** in `ansible/playbooks/` are verified in CI (`.github/workflows/ci.yml`):

```bash
ANSIBLE_CONFIG=ansible/ansible.cfg ansible-playbook -i "localhost," --syntax-check ansible/playbooks/*.yml
```
