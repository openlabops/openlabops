# -*- coding: utf-8 -*-
"""
L2 零依賴標準庫 HTTP JSON API 薄殼 (engine/api/http.py)
專供未來 Web UI、自動化腳本與跨語言整合呼叫，完全複用 engine.api.cli.run_action()。
零外部套件、零業務邏輯、零 UI / ANSI 耦合。
詳細說明見 docs/code/api-cli.md。
"""

import argparse
import hmac
import json
import os
import secrets
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlparse

from engine.api import cli as api_cli
from engine.api.resp import err_payload

READ_ONLY_ACTIONS = frozenset({"defaults", "net-detect", "push-subnets", "lockout", "nodes"})
WRITE_OR_PARAM_ACTIONS = frozenset({"preflight", "node-decomm", "fed-diff"})
ALL_ACTIONS = READ_ONLY_ACTIONS | WRITE_OR_PARAM_ACTIONS
MAX_REQUEST_BODY_BYTES = 1024 * 1024  # 1 MiB
ALLOWED_HOSTS = frozenset({"127.0.0.1", "localhost", "::1", "[::1]"})


def _get_allowed_root() -> Path:
    env_root = os.environ.get("LAB_API_ALLOWED_ROOT")
    if env_root:
        return Path(env_root).resolve()
    parent = api_cli.OPS_DIR.parent.resolve()
    # Avoid widening allowed root to filesystem root when mounted at /work, /app, etc.
    if parent == Path(parent.anchor):
        return api_cli.OPS_DIR.resolve()
    return parent


def _is_valid_host_header(host_header: Optional[str]) -> bool:
    if not host_header:
        return True
    raw = host_header.strip().lower()
    if raw.startswith("["):
        host = raw.split("]", 1)[0] + "]"
    else:
        host = raw.split(":", 1)[0]
    return host in ALLOWED_HOSTS


def _extract_bearer_token(auth_header: Optional[str]) -> str:
    if not auth_header:
        return ""
    parts = auth_header.strip().split(None, 1)
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return ""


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
    auth_token: Optional[str] = None,
    expected_token: Optional[str] = None,
) -> Tuple[int, Dict[str, Any]]:
    """
    純函式路由分派（方便單元測試，免開真實 socket）。
    回傳 (http_status_code, json_payload_dict)。
    """
    clean_path = path.rstrip("/") or "/"
    method_u = method.upper()

    if method_u == "GET" and clean_path == "/health":
        return 200, {"ok": True, "service": "engine-api", "data": {"status": "ok"}, "error": None}

    if expected_token is not None:
        if not auth_token or not hmac.compare_digest(auth_token, expected_token):
            return 401, err_payload(clean_path, "Missing or invalid Bearer token", code="UNAUTHORIZED")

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

    if action == "fed-diff" and params.get("base_dir"):
        allowed_root = _get_allowed_root()
        try:
            requested = Path(str(params["base_dir"])).resolve()
            if not requested.is_relative_to(allowed_root):
                return 403, err_payload(action, "base_dir is outside allowed workspace root", code="FORBIDDEN_PATH")
        except (OSError, ValueError):
            return 400, err_payload(action, "Invalid base_dir path", code="BAD_REQUEST")

    try:
        argv = _params_to_argv(action, params)
        args = api_cli.build_parser().parse_args(argv)
    except SystemExit:
        return 400, err_payload(action, f"Invalid parameters for action '{action}'", code="BAD_REQUEST")

    payload = api_cli.run_action(args)
    status = 200 if payload.get("ok") else 400
    return status, payload


class EngineApiHandler(BaseHTTPRequestHandler):
    expected_token: Optional[str] = None

    def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
        raw = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def _check_host(self) -> bool:
        if not _is_valid_host_header(self.headers.get("Host")):
            self._send_json(403, err_payload(self.path, "Invalid Host header", code="FORBIDDEN_HOST"))
            return False
        return True

    def do_GET(self) -> None:
        if not self._check_host():
            return
        parsed = urlparse(self.path)
        qs = {k: v[0] for k, v in parse_qs(parsed.query).items() if v}
        token = _extract_bearer_token(self.headers.get("Authorization"))
        status, payload = dispatch_http_request(
            "GET",
            parsed.path,
            query_params=qs,
            auth_token=token,
            expected_token=self.expected_token,
        )
        self._send_json(status, payload)

    def do_POST(self) -> None:
        if not self._check_host():
            return
        parsed = urlparse(self.path)
        raw_len = self.headers.get("Content-Length", "0") or "0"
        try:
            length = int(raw_len)
        except ValueError:
            self._send_json(400, err_payload(parsed.path, "Invalid Content-Length header", code="BAD_REQUEST"))
            return
        if length < 0:
            self._send_json(400, err_payload(parsed.path, "Negative Content-Length header", code="BAD_REQUEST"))
            return
        if length > MAX_REQUEST_BODY_BYTES:
            self._send_json(413, err_payload(parsed.path, f"Request body exceeds {MAX_REQUEST_BODY_BYTES} bytes", code="PAYLOAD_TOO_LARGE"))
            return
        body: Dict[str, Any] = {}
        if length > 0:
            try:
                body = json.loads(self.rfile.read(length).decode("utf-8"))
            except ValueError:
                self._send_json(400, err_payload(parsed.path, "Invalid JSON request body", code="INVALID_JSON"))
                return
            if not isinstance(body, dict):
                self._send_json(400, err_payload(parsed.path, "JSON body must be an object", code="INVALID_JSON"))
                return
        token = _extract_bearer_token(self.headers.get("Authorization"))
        status, payload = dispatch_http_request(
            "POST",
            parsed.path,
            body=body,
            auth_token=token,
            expected_token=self.expected_token,
        )
        self._send_json(status, payload)

    def log_message(self, format: str, *args: Any) -> None:
        return


def _resolve_server_token(token_file: Optional[str] = None) -> Tuple[str, Optional[Path]]:
    env_tok = (os.environ.get("LAB_API_TOKEN") or "").strip()
    if env_tok:
        return env_tok, None
    if token_file:
        tf = Path(token_file)
        if tf.exists():
            return tf.read_text(encoding="utf-8").strip(), tf
    generated = secrets.token_urlsafe(32)
    out_path = Path(token_file) if token_file else Path(f"/tmp/engine-api-{os.getpid()}.token")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(out_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(generated + "\n")
    return generated, out_path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="engine-api-http", description="OpenLabOps L2 Zero-Dependency HTTP JSON Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8787)
    parser.add_argument("--token-file", default=None, help="Path to 0600 Bearer token file (auto-generated if omitted)")
    args = parser.parse_args(argv)
    token, written_path = _resolve_server_token(args.token_file)
    EngineApiHandler.expected_token = token
    if written_path:
        sys.stderr.write(f"[INFO] engine-api-http Bearer token written to {written_path} (0600)\n")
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
