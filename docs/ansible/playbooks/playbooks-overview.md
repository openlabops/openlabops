# Playbooks Overview (23 Playbooks in `ansible/playbooks/`)

Complete reference of all **23 playbooks** currently shipped in `openlabops/ansible/playbooks/`.

| Playbook | Purpose |
| :--- | :--- |
| [backup-node.yml](../../../ansible/playbooks/backup-node.yml) | Declarative node configuration backup (used in DR drills). |
| [check-and-upgrade-packages.yml](../../../ansible/playbooks/check-and-upgrade-packages.yml) | Cross-distro package update check and upgrade. |
| [clean-authorized-keys.yml](../../../ansible/playbooks/clean-authorized-keys.yml) | Audit and remove stale/unauthorized `authorized_keys` entries. |
| [collect-package-list.yml](../../../ansible/playbooks/collect-package-list.yml) | Collect non-dependency package lists into CMDB. |
| [converge-baseline.yml](../../../ansible/playbooks/converge-baseline.yml) | Converge baseline OS, SSH, and toolchain state. |
| [deploy-dotfiles.yml](../../../ansible/playbooks/deploy-dotfiles.yml) | Deploy shell, editor, and SSH client dotfiles. |
| [deploy-endpoint-key.yml](../../../ansible/playbooks/deploy-endpoint-key.yml) | Deploy endpoint workstation public keys (`$hostname.pub`). |
| [deploy-host-key.yml](../../../ansible/playbooks/deploy-host-key.yml) | Deploy a generic host SSH public key. |
| [deploy-node-ssh-keys.yml](../../../ansible/playbooks/deploy-node-ssh-keys.yml) | Deploy node SSH key material. |
| [deploy-ops-tools.yml](../../../ansible/playbooks/deploy-ops-tools.yml) | Deploy `openlab-tools` CLI and clean legacy `~/.gitea_token` paths (`ansible_user` & `target_account`). |
| [deploy-systemd-timers.yml](../../../ansible/playbooks/deploy-systemd-timers.yml) | Deploy scheduled systemd timers. |
| [desktop-kde-setup.yml](../../../ansible/playbooks/desktop-kde-setup.yml) | Apply `kde_profile` declaratively (symmetric Push/Pull mode). |
| [dev-environment.yml](../../../ansible/playbooks/dev-environment.yml) | One-click developer workstation bootstrap (`./bin/lab-dev-setup`). |
| [endpoint-setup.yml](../../../ansible/playbooks/endpoint-setup.yml) | Endpoint bootstrap playbook. |
| [fetch-node-configs.yml](../../../ansible/playbooks/fetch-node-configs.yml) | Fetch live node dotfiles into `openlab-configs`. |
| [node-provisioning.yml](../../../ansible/playbooks/node-provisioning.yml) | Full multi-phase server provisioning (`baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`). |
| [restore-node.yml](../../../ansible/playbooks/restore-node.yml) | Restore backed-up node configuration (SHA-256 verified in DR drills). |
| [revoke-host-key.yml](../../../ansible/playbooks/revoke-host-key.yml) | Revoke a host SSH public key across the fleet. |
| [rotate-ansible-keys.yml](../../../ansible/playbooks/rotate-ansible-keys.yml) | Three-phase zero-downtime rotation for `ansible.key` (`add_new_key`, `verify_new_key`, `remove_old_key`). |
| [setup-git-watch.yml](../../../ansible/playbooks/setup-git-watch.yml) | Deploy `lab-git-watch` drift monitoring. |
| [sync-package-inventory.yml](../../../ansible/playbooks/sync-package-inventory.yml) | Audit package drift and optionally sync back to `host_vars/`. |
| [test-connectivity.yml](../../../ansible/playbooks/test-connectivity.yml) | Network and SSH connectivity matrix test. |
| [update-node-docs.yml](../../../ansible/playbooks/update-node-docs.yml) | Collect live telemetry facts and update node Markdown manuals. |
