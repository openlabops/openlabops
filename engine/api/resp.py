# -*- coding: utf-8 -*-
"""
L2 統一 JSON 回應契約工具 (engine/api/resp.py)
專供 AI Agent、CI Workflow、自動化腳本、Web 前端與 L3 呼叫。
零 UI、零 ANSI、零互動輸入 [L2 邊界規範]。
"""

import json
import sys
from typing import Any, Dict, Optional


def ok_payload(action: str, data: Any = None) -> Dict[str, Any]:
    """建構標準成功回應 payload。"""
    return {
        "ok": True,
        "action": action,
        "data": {} if data is None else data,
        "error": None,
    }


def err_payload(action: str, message: str, code: str = "ERROR") -> Dict[str, Any]:
    """建構標準失敗回應 payload。"""
    return {
        "ok": False,
        "action": action,
        "data": None,
        "error": {"code": code, "message": message},
    }


def emit_json(payload: Dict[str, Any], exit_code: Optional[int] = None) -> int:
    """輸出純 JSON 至 stdout（無 ANSI 色彩）並回傳建議 exit code。"""
    sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
    sys.stdout.flush()
    if exit_code is not None:
        return exit_code
    return 0 if payload.get("ok") else 1
