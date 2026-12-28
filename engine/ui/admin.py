# -*- coding: utf-8 -*-
"""
L3 角色入口：admin（node + full - pull set）
僅呼叫 L2 零 UI 契約層 (engine.api.cli)，不含任何業務邏輯或直接 I/O。
未來 Web UI 可直接沿用同一套 L2 契約。
"""

import argparse
import sys
from typing import List, Optional, Tuple

from engine.api import cli as api_cli
from engine.ui.node import ALLOWED_ACTIONS as NODE_ACTIONS

ADMIN_ONLY_ACTIONS: Tuple[str, ...] = ("preflight", "node-decomm")
ALLOWED_ACTIONS: Tuple[str, ...] = NODE_ACTIONS + ADMIN_ONLY_ACTIONS


def run_admin_action(action: str, extra_args: Optional[List[str]] = None) -> dict:
    """執行 admin 角色允許之 L2 動作（node + full - pull set）。"""
    if action not in ALLOWED_ACTIONS:
        return {
            "ok": False,
            "action": action,
            "data": None,
            "error": {
                "code": "FORBIDDEN_ROLE_ACTION",
                "message": f"Action '{action}' is not allowed for L3 role 'admin'.",
            },
        }
    argv = [action] + (list(extra_args) if extra_args else [])
    args = api_cli.build_parser().parse_args(argv)
    return api_cli.run_action(args)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="lab-ui-admin", description="L3 Admin Role Interface (node + full - pull set)")
    parser.add_argument("action", choices=ALLOWED_ACTIONS)
    args, rest = parser.parse_known_args(argv)
    payload = run_admin_action(args.action, rest)
    return api_cli.emit_json(payload)


if __name__ == "__main__":
    sys.exit(main())
