# OpenLabOps Workflows Documentation Index

This directory documents the Gitea Actions CI/CD workflows, reusable composite actions, and automation hooks in `openlabops`.

---

## Documents

- **[Workflows & Composite Actions Guide](workflows-guide.md)**: Architecture, reusable actions in `.gitea/actions/`, security hardening (`http.extraheader`, controlled host-key checking, input validation), and the complete matrix of all **20 workflows** in `.gitea/workflows/`.
- **[Manual Package Inventory Sync](sync-package-inventory.md)**: Usage and safety rules for `sync-package-inventory.yml` (manual `workflow_dispatch`, read-only drift check by default).
- **[Git Post-Push Trigger Hook](post-push-trigger.md)**: Reference for `ansible/scripts/post-push-trigger.sh`.
- **[SSH Key Mapping Topology](../security/ssh-key-mapping.md)**: Key roles and workflow mappings.
