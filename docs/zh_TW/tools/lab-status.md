# `lab-status` — 叢集健康度與安全稽核儀表板

`tools/bin/lab-status`（`tools/lib/lab_status.py` + `tools/lib/status_ui.py`）顯示節點健康度、金鑰年齡、`authorized_keys` 後門稽核與 Git 漂移狀態；支援對齊 `#StatusOutput` 之 `--json` 輸出。
