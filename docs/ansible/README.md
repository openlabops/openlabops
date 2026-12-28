# OpenLabOps Ansible IaC Documentation

This directory documents the stateless Ansible roles, playbooks, inventory compilation, and helper scripts shipped in `openlabops/ansible/`.

---

## 1. Roles (`ansible/roles/` — 7 Roles)

All roles match `schema/roles.cue`:

- `baseline` — Cross-distro Python bootstrap, base packages, sshd hardening, optional 2FA
- `users` — Declarative user accounts and sudoers validation
- `dotfiles` — Shells, editor configs, SSH client configuration
- `tools` — Standard CLI toolchain deployment and symlinks
- `docker_runtime` — Docker Compose runtime and post-push reload hook
- `ssh_keys` — Three-phase zero-downtime key rotation
- `kde_profile` — Symmetric Push/Pull KDE Plasma declarative profile alignment

---

## 2. Playbooks (`ansible/playbooks/` — 23 Playbooks)

`backup-node.yml`, `check-and-upgrade-packages.yml`, `clean-authorized-keys.yml`, `collect-package-list.yml`, `converge-baseline.yml`, `deploy-dotfiles.yml`, `deploy-endpoint-key.yml`, `deploy-host-key.yml`, `deploy-node-ssh-keys.yml`, `deploy-ops-tools.yml`, `deploy-systemd-timers.yml`, `desktop-kde-setup.yml`, `dev-environment.yml`, `endpoint-setup.yml`, `fetch-node-configs.yml`, `node-provisioning.yml`, `restore-node.yml`, `revoke-host-key.yml`, `rotate-ansible-keys.yml`, `setup-git-watch.yml`, `sync-package-inventory.yml`, `test-connectivity.yml`, `update-node-docs.yml`.

---

## 3. Related Guides

- [Roles Modularization Spec](roles-modularization-spec.md)
- [Inventory Topology](inventory.md)
- [Custom Package Facts](custom-package-facts.md)
- [Playbooks Overview](playbooks/playbooks-overview.md)
