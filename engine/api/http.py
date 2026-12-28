# -*- coding: utf-8 -*-
"""
L2 零依賴標準庫 HTTP JSON API 薄殼 (engine/api/http.py)
專供未來 Web UI、自動化腳本與跨語言整合呼叫，完全複用 engine.api.cli.run_action()。
零外部套件、零業務邏輯、零 UI / ANSI 耦合。
詳細說明見 docs/code/api-cli.md。
"""

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from engine.api import cli as api_cli
from engine.api.resp import err_payload

READ_ONLY_ACTIONS = frozenset({"defaults", "net-detect", "push-subnets", "lockout", "nodes"})
WRITE_OR_PARAM_ACTIONS = frozenset({"preflight", "node-decomm", "fed-diff"})
ALL_ACTIONS = READ_ONLY_ACTIONS | WRITE_OR_PARAM_ACTIONS


def _params_to_argv(action: str, params: Dict[str, Any]) -> List[str]:
    argv = [action]
    for key, val in (params or {}).items():
        flag = "--" + str(key).replace("_", "-")
        if isinstance(val, bool):
            if val:
                argv.append(flag)
        elif val is not None and val != "":
            argv.extend([flag, str(val)])
    return argv


def dispatch_http_request(
    method: str,
    path: str,
    query_params: Optional[Dict[str, Any]] = None,
    body: Optional[Dict[str, Any]] = None,
) -> Tuple[int, Dict[str, Any]]:
    """
    純函式路由分派（方便單元測試，免開真實 socket）。
    回傳 (http_status_code, json_payload_dict)。
    """
    clean_path = path.rstrip("/") or "/"
    method_u = method.upper()

    if method_u == "GET" and clean_path == "/health":
        return 200, {"ok": True, "service": "engine-api", "data": {"status": "ok"}, "error": None}

    prefix = "/api/v1/"
    if not clean_path.startswith(prefix):
        return 404, err_payload(clean_path, f"Unknown endpoint: {clean_path}", code="NOT_FOUND")

    action = clean_path[len(prefix):]
    if action not in ALL_ACTIONS:
        return 404, err_payload(action, f"Unsupported action: {action}", code="UNKNOWN_ACTION")

    if method_u == "GET" and action not in READ_ONLY_ACTIONS:
        return 405, err_payload(action, f"Action '{action}' requires POST", code="METHOD_NOT_ALLOWED")

    if method_u not in ("GET", "POST"):
        return 405, err_payload(action, f"Unsupported HTTP method: {method_u}", code="METHOD_NOT_ALLOWED")

    params: Dict[str, Any] = {}
    if query_params:
        params.update(query_params)
    if body and isinstance(body, dict):
        params.update(body)

    try:
        argv = _params_to_argv(action, params)
        args = api_cli.build_parser().parse_args(argv)
    except SystemExit:
        return 400, err_payload(action, f"Invalid parameters for action '{action}'", code="BAD_REQUEST")

    payload = api_cli.run_action(args)
    status = 200 if payload.get("ok") else 400
    return status, payload


class EngineApiHandler(BaseHTTPRequestHandler):
    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        raw = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        qs = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
        status, payload = dispatch_http_request("GET", parsed.path, query_params=qs)
        self._send_json(status, payload)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0") or 0)
        body: Dict[str, Any] = {}
        if length > 0:
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except ValueError:
                self._send_json(400, err_payload(parsed.path, "Invalid JSON request body", code="INVALID_JSON"))
                return
        status, payload = dispatch_http_request("POST", parsed.path, body=body)
        self._send_json(status, payload)

    def log_message(self, format: str, *args: Any) -> None:
        return


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="engine-api-http", description="OpenLabOps L2 Zero-Dependency HTTP JSON Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args(argv)
    server = ThreadingHTTPServer((args.host, args.port), EngineApiHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
