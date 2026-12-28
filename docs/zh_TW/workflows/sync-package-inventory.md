# `sync-package-inventory.yml` — 手動套件清冊 IaC 同步工作流

[`workflows/.gitea/workflows/sync-package-inventory.yml`](../../../workflows/.gitea/workflows/sync-package-inventory.yml) 為比對套件漂移並可選回寫 `host_vars` 的**純手動** CI/CD 通道。

---

## 1. 安全原則

- **僅限手動 `workflow_dispatch`**：不設排程，亦不因 Push 自動觸發。
- **預設唯讀**：`apply_sync` 預設 `false`（僅輸出漂移報表，不寫入 Git）。
- **輸入驗證**：執行 Ansible 前先由 `Validate dispatch inputs` 以正則白名單驗證 `target_hosts`。

---

## 2. 輸入參數

| 參數 | 類型 | 預設值 | 說明 |
| :--- | :---: | :--- | :--- |
| `target_hosts` | string | `servers` | 目標群組或單一節點（例如 `servers`, `srv-node1`）。 |
| `apply_sync` | boolean | `false` | 設為 `true` 時才將現況回寫至 `host_vars/` 與清冊。 |

---

## 3. 執行流程

```mermaid
flowchart TD
    Trigger["手動 workflow_dispatch"] --> Validate["Validate dispatch inputs"]
    Validate --> Clone["檢出倉庫（http.extraheader）"]
    Clone --> Key["注入 ansible.key（0600）"]
    Key --> Playbook["執行 Ansible sync-package-inventory.yml"]
    Playbook --> Check{"apply_sync == true?"}
    Check -->|否（預設）| Report["僅輸出漂移報表（0 寫入）"]
    Check -->|是| Commit["提交並推送更新"]
```

---

## 4. 使用方式

1. **Gitea Web UI**：進入 `OpenLabOps/openlab-workflows` → **Actions** → **Manual Sync Package Inventory & IaC Drift Check** → **Run workflow**。
2. **CLI**：執行 `lab-tools sync-iac srv-node1`。
