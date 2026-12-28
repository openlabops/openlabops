# OpenLabOps Workflows 文件導覽

本目錄集中說明 `openlabops` 的 Gitea Actions CI/CD 工作流、可重用 Composite Actions 與自動化 Hook。

---

## 文件清單

- **[工作流與 Composite Actions 指南](workflows-guide.md)**：架構設計、`.gitea/actions/` 可重用動作、安全硬化（`http.extraheader`、受控主機金鑰檢查、輸入正則驗證）以及 `.gitea/workflows/` 全部 **20 支工作流** 完整對照表。
- **[套件清單手動比對與同步](sync-package-inventory.md)**：`sync-package-inventory.yml` 的使用方式與安全原則（純手動 `workflow_dispatch`，預設唯讀漂移比對）。
- **[Git Post-Push Trigger Hook](post-push-trigger.md)**：`ansible/scripts/post-push-trigger.sh` 使用說明。
- **[SSH 金鑰對應拓撲](../security/ssh-key-mapping.md)**：金鑰角色與工作流對應關係。
