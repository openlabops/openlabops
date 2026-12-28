# Dotfiles Deployment (`deploy-dotfiles.yml`)

[`ansible/playbooks/deploy-dotfiles.yml`](../../../ansible/playbooks/deploy-dotfiles.yml) applies the stateless `dotfiles` role across target hosts to synchronize shell, editor, and SSH client configurations.

- Companion fetch playbook: [`ansible/playbooks/fetch-node-configs.yml`](../../../ansible/playbooks/fetch-node-configs.yml).
- For declarative KDE Plasma profiles, see [`ansible/playbooks/desktop-kde-setup.yml`](../../../ansible/playbooks/desktop-kde-setup.yml) (`kde_profile` role).
