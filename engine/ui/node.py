# -*- coding: utf-8 -*-
"""
L3 角色入口：node（最小權限唯讀基底）
僅呼叫 L2 零 UI 契約層 (engine.api.cli)，不含任何業務邏輯或直接 I/O。
"""

import argparse
import sys
from typing import List, Optional, Tuple

from engine.api import cli as api_cli

ALLOWED_ACTIONS: Tuple[str, ...] = ("defaults", "lockout", "nodes")


def run_node_action(action: str, extra_args: Optional[List[str]] = None) -> dict:
    """以最小權限執行 node 角色允許之唯讀 L2 動作。"""
    if action not in ALLOWED_ACTIONS:
        return {
            "ok": False,
            "action": action,
            "data": None,
            "error": {
                "code": "FORBIDDEN_ROLE_ACTION",
                "message": f"Action '{action}' is not allowed for L3 role 'node'.",
            },
        }
    argv = [action] + (list(extra_args) if extra_args else [])
    args = api_cli.build_parser().parse_args(argv)
    return api_cli.run_action(args)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="lab-ui-node", description="L3 Read-Only Node Role Console")
    parser.add_argument("action", choices=ALLOWED_ACTIONS)
    args, rest = parser.parse_known_args(argv)
    payload = run_node_action(args.action, rest)
    return api_cli.emit_json(payload)


if __name__ == "__main__":
    sys.exit(main())
