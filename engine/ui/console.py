# -*- coding: utf-8 -*-
"""
L3 角色入口：console（node + pull set）
僅呼叫 L2 零 UI 契約層 (engine.api.cli)，不含任何業務邏輯或直接 I/O。
"""

import argparse
import sys
from typing import List, Optional, Tuple

from engine.api import cli as api_cli
from engine.ui.node import ALLOWED_ACTIONS as NODE_ACTIONS

PULL_ACTIONS: Tuple[str, ...] = ("net-detect", "push-subnets")
ALLOWED_ACTIONS: Tuple[str, ...] = NODE_ACTIONS + PULL_ACTIONS


def run_console_action(action: str, extra_args: Optional[List[str]] = None) -> dict:
    """執行 console 角色允許之 L2 動作（node 唯讀基底 + pull set）。"""
    if action not in ALLOWED_ACTIONS:
        return {
            "ok": False,
            "action": action,
            "data": None,
            "error": {
                "code": "FORBIDDEN_ROLE_ACTION",
                "message": f"Action '{action}' is not allowed for L3 role 'console'.",
            },
        }
    argv = [action] + (list(extra_args) if extra_args else [])
    args = api_cli.build_parser().parse_args(argv)
    return api_cli.run_action(args)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="lab-ui-console", description="L3 Console Role Interface (node + pull set)")
    parser.add_argument("action", choices=ALLOWED_ACTIONS)
    args, rest = parser.parse_known_args(argv)
    payload = run_console_action(args.action, rest)
    return api_cli.emit_json(payload)


if __name__ == "__main__":
    sys.exit(main())
