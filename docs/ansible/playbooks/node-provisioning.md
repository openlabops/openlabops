# Node Provisioning (`node-provisioning.yml`)

[`ansible/playbooks/node-provisioning.yml`](../../../ansible/playbooks/node-provisioning.yml) executes multi-phase provisioning for newly onboarded Linux servers (`baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`).

- Preserves source IP pinning (`from="..."`) on automation `authorized_keys`.
- All tasks are idempotent and driven by compiled inventory (`conf/nodes/*.json` → `ansible/inventory/hosts.yml`).
