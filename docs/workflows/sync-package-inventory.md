# `sync-package-inventory.yml` — Manual Package IaC Sync Workflow

[`workflows/.gitea/workflows/sync-package-inventory.yml`](../../workflows/.gitea/workflows/sync-package-inventory.yml) is the **manual-only** CI/CD workflow for auditing package drift and optionally syncing observed packages back to `host_vars`.

---

## 1. Safety Principles

- **Manual `workflow_dispatch` only**: No cron schedule and no automatic push trigger.
- **Read-only by default**: `apply_sync` defaults to `false` (reports drift only; makes zero Git commits).
- **Input validation**: `target_hosts` is validated against an allowlist regex in `Validate dispatch inputs` before invoking Ansible.

---

## 2. Inputs

| Input | Type | Default | Description |
| :--- | :---: | :--- | :--- |
| `target_hosts` | string | `servers` | Target host group or single node (e.g., `servers`, `srv-node1`). |
| `apply_sync` | boolean | `false` | When `true`, commits observed state back to `host_vars/` and inventory configs. |

---

## 3. Execution Flow

```mermaid
flowchart TD
    Trigger["Manual workflow_dispatch"] --> Validate["Validate dispatch inputs"]
    Validate --> Clone["Checkout repos (http.extraheader)"]
    Clone --> Key["Inject ansible.key (0600)"]
    Key --> Playbook["Run Ansible sync-package-inventory.yml"]
    Playbook --> Check{"apply_sync == true?"}
    Check -->|No (default)| Report["Log drift report only (0 writes)"]
    Check -->|Yes| Commit["Commit & push updates"]
```

---

## 4. Usage

1. **Gitea Web UI**: Open `OpenLabOps/openlab-workflows` → **Actions** → **Manual Sync Package Inventory & IaC Drift Check** → **Run workflow**.
2. **CLI**: Run `lab-tools sync-iac srv-node1`.
