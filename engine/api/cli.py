# -*- coding: utf-8 -*-
"""
L2 統一 Headless API / CLI 入口 (engine/api/cli.py)
零 UI、零 ANSI、零 input()；只負責參數解析 -> 呼叫 L1 (engine.ops.*) -> 輸出 JSON 與 exit code。
詳細說明見 docs/code/api-cli.md。
"""

import argparse
import sys
from pathlib import Path
from typing import List, Optional

OPS_DIR = Path(__file__).resolve().parent.parent.parent
if str(OPS_DIR) not in sys.path:
    sys.path.insert(0, str(OPS_DIR))

from engine.api.resp import emit_json, err_payload, ok_payload
from engine.ops import base, init, node


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="engine-api",
        description="OpenLabOps L2 Zero-UI Headless API / CLI (JSON output only)",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("defaults", help="Return cluster runtime defaults and paths")
    sub.add_parser("net-detect", help="Detect local default subnet and gateway IP")
    sub.add_parser("push-subnets", help="Return Push-mode managed target subnets")
    p_lock = sub.add_parser("lockout", help="Return structured boot-sync lockout status report")
    p_lock.add_argument("--tool", default="", help="Caller tool name for audit context")
    p_lock.add_argument("--readonly", action="store_true", help="Evaluate in read-only mode")
    sub.add_parser("nodes", help="Return structured managed nodes snapshot")

    p_pre = sub.add_parser("preflight", help="Run structured environment preflight checks")
    p_pre.add_argument("--docker-host", default="localhost")
    p_pre.add_argument("--gitea-url", default=base.get_default_gitea_url(OPS_DIR, with_port=True))
    p_pre.add_argument("--gitea-auto-provision", action="store_true")
    p_pre.add_argument("--github-enabled", action="store_true")
    p_pre.add_argument("--github-owner", default="")

    p_dec = sub.add_parser("node-decomm", help="Decommission a node (supports --dry-run)")
    p_dec.add_argument("--node", required=True, help="Target hostname or IP")
    p_dec.add_argument("--target-user", default=None)
    p_dec.add_argument("--purge", action="store_true")
    p_dec.add_argument("--no-revoke", action="store_true")
    p_dec.add_argument("--dry-run", action="store_true")

    p_diff = sub.add_parser("fed-diff", help="Compute structured diff between two federation repo trees")
    p_diff.add_argument("--base-dir", required=True)
    p_diff.add_argument("--prefix1", required=True)
    p_diff.add_argument("--prefix2", required=True)

    return parser


def run_action(args: argparse.Namespace) -> dict:
    """執行對應 L1 動作並回傳標準 L2 JSON dict（不直接呼叫 sys.exit）。"""
    action = args.action
    try:
        if action == "defaults":
            return ok_payload(
                action,
                {
                    "openlab_mode": base.is_openlab_mode(OPS_DIR),
                    "target_user": base.get_default_target_user(OPS_DIR),
                    "operator_user": base.get_default_operator_user(OPS_DIR),
                    "cluster_domain": base.get_default_cluster_domain(OPS_DIR),
                    "nodes_dir": str(base.get_nodes_dir(OPS_DIR)),
                    "inventory_dir": str(base.get_inventory_dir(OPS_DIR)),
                },
            )
        if action == "net-detect":
            subnet, gw = init.detect_local_network_context()
            return ok_payload(action, {"subnet": subnet, "gateway": gw})
        if action == "push-subnets":
            cidrs_str = node.get_push_allowed_subnets(OPS_DIR)
            cidrs = [c.strip() for c in cidrs_str.split(",") if c.strip()]
            return ok_payload(action, {"push_subnets": cidrs})
        if action == "lockout":
            tools_lib = str(OPS_DIR / "tools" / "lib")
            if tools_lib not in sys.path:
                sys.path.insert(0, tools_lib)
            from core.lockout import get_lockout_report
            return ok_payload(action, get_lockout_report(tool_name=args.tool, allow_readonly=args.readonly))
        if action == "nodes":
            tools_lib = str(OPS_DIR / "tools" / "lib")
            if tools_lib not in sys.path:
                sys.path.insert(0, tools_lib)
            import lab_node
            return ok_payload(action, lab_node.fetch_nodes_snapshot())
        if action == "preflight":
            cfg = {
                "docker_host": args.docker_host,
                "gitea_url": args.gitea_url,
                "gitea_auto_provision": args.gitea_auto_provision,
                "github_enabled": args.github_enabled,
                "github_owner": args.github_owner,
            }
            res = init.run_environment_preflight_checks(cfg, ops_dir=OPS_DIR)
            return ok_payload(action, res)
        if action == "node-decomm":
            if args.dry_run:
                return ok_payload(
                    action,
                    {
                        "dry_run": True,
                        "node": args.node,
                        "purge": bool(args.purge),
                        "no_revoke": bool(args.no_revoke),
                    },
                )
            logs: List[str] = []
            ok = node.decommission_node(
                args.node,
                target_user=args.target_user,
                purge=args.purge,
                no_revoke=args.no_revoke,
                callback=logs.append,
                ops_dir=OPS_DIR,
            )
            if ok:
                return ok_payload(action, {"node": args.node, "logs": logs})
            return err_payload(action, "; ".join(logs) or f"Failed to decommission node '{args.node}'", code="DECOMM_FAILED")
        if action == "fed-diff":
            from engine.ops.sync import compute_federation_diff
            return ok_payload(action, compute_federation_diff(Path(args.base_dir), args.prefix1, args.prefix2))
        return err_payload(str(action), f"Unsupported action: {action}", code="UNKNOWN_ACTION")
    except Exception as e:
        return err_payload(str(action), str(e), code="EXCEPTION")


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    payload = run_action(args)
    return emit_json(payload)


if __name__ == "__main__":
    sys.exit(main())
