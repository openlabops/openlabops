# -*- coding: utf-8 -*-
"""
Unit tests for L2 Zero-UI API layer:
- engine/api/resp.py
- engine/api/cli.py
"""

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.api import cli, resp


class TestApiL2(unittest.TestCase):
    def _invoke(self, argv):
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = cli.main(argv)
        raw = buf.getvalue().strip()
        self.assertNotIn("\033[", raw, "L2 JSON output must not contain ANSI escape codes")
        return rc, json.loads(raw)

    def test_resp_helpers(self):
        ok = resp.ok_payload("ping", {"alive": True})
        self.assertTrue(ok["ok"])
        self.assertIsNone(ok["error"])
        err = resp.err_payload("ping", "boom", code="FAIL")
        self.assertFalse(err["ok"])
        self.assertEqual(err["error"]["code"], "FAIL")

    def test_defaults_action(self):
        rc, data = self._invoke(["defaults"])
        self.assertEqual(rc, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(data["action"], "defaults")
        self.assertIn("target_user", data["data"])
        self.assertIn("nodes_dir", data["data"])

    def test_push_subnets_action(self):
        rc, data = self._invoke(["push-subnets"])
        self.assertEqual(rc, 0)
        self.assertTrue(data["ok"])
        expected = ["192.168.1.0/24"] if cli.base.is_openlab_mode(REPO_ROOT) else ["192.168.1.0/24", "10.140.0.0/24"]
        self.assertEqual(data["data"]["push_subnets"], expected)

    def test_net_detect_action(self):
        with mock.patch.object(cli.init, "detect_local_network_context", return_value=("10.0.0.0/24", "10.0.0.1")):
            rc, data = self._invoke(["net-detect"])
            self.assertEqual(rc, 0)
            self.assertEqual(data["data"], {"subnet": "10.0.0.0/24", "gateway": "10.0.0.1"})

    def test_preflight_action(self):
        fake_res = {"openssh_ok": True, "docker_needed": False, "gitea_ok": True}
        with mock.patch.object(cli.init, "run_environment_preflight_checks", return_value=fake_res):
            rc, data = self._invoke(["preflight"])
            self.assertEqual(rc, 0)
            self.assertTrue(data["data"]["openssh_ok"])

    def test_node_decomm_dry_run_and_failure(self):
        rc, data = self._invoke(["node-decomm", "--node", "srv1", "--dry-run"])
        self.assertEqual(rc, 0)
        self.assertTrue(data["data"]["dry_run"])

        with mock.patch.object(cli.node, "decommission_node", return_value=False):
            rc, data = self._invoke(["node-decomm", "--node", "missing"])
            self.assertEqual(rc, 1)
            self.assertFalse(data["ok"])
            self.assertEqual(data["error"]["code"], "DECOMM_FAILED")

    def test_lockout_action(self):
        rc, data = self._invoke(["lockout", "--tool", "api-test", "--readonly"])
        self.assertEqual(rc, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(data["action"], "lockout")
        self.assertFalse(data["data"]["locked"])
        self.assertTrue(data["data"]["allowed"])
        self.assertEqual(data["data"]["tool"], "api-test")

    def test_nodes_action(self):
        rc, data = self._invoke(["nodes"])
        self.assertEqual(rc, 0)
        self.assertTrue(data["ok"])
        self.assertEqual(data["action"], "nodes")
        self.assertIsInstance(data["data"], dict)

    def test_http_dispatch_routes(self):
        from engine.api import http as api_http

        code, health = api_http.dispatch_http_request("GET", "/health")
        self.assertEqual(code, 200)
        self.assertTrue(health["ok"])

        code, defs = api_http.dispatch_http_request("GET", "/api/v1/defaults")
        self.assertEqual(code, 200)
        self.assertEqual(defs["action"], "defaults")

        code, deny = api_http.dispatch_http_request("GET", "/api/v1/node-decomm")
        self.assertEqual(code, 405)
        self.assertEqual(deny["error"]["code"], "METHOD_NOT_ALLOWED")

        code, ok_dry = api_http.dispatch_http_request(
            "POST",
            "/api/v1/node-decomm",
            body={"node": "srv1", "dry_run": True},
        )
        self.assertEqual(code, 200)
        self.assertTrue(ok_dry["data"]["dry_run"])

        code, nf = api_http.dispatch_http_request("GET", "/api/v1/unknown")
        self.assertEqual(code, 404)
        self.assertEqual(nf["error"]["code"], "UNKNOWN_ACTION")

        code, unauth = api_http.dispatch_http_request(
            "GET",
            "/api/v1/defaults",
            expected_token="secret-tok",
            auth_token="wrong",
        )
        self.assertEqual(code, 401)
        self.assertEqual(unauth["error"]["code"], "UNAUTHORIZED")

        code, authed = api_http.dispatch_http_request(
            "GET",
            "/api/v1/defaults",
            expected_token="secret-tok",
            auth_token="secret-tok",
        )
        self.assertEqual(code, 200)
        self.assertTrue(authed["ok"])

        code, forb = api_http.dispatch_http_request(
            "POST",
            "/api/v1/fed-diff",
            body={"base_dir": "/etc", "prefix1": "a", "prefix2": "b"},
        )
        self.assertEqual(code, 403)
        self.assertEqual(forb["error"]["code"], "FORBIDDEN_PATH")

        self.assertFalse(api_http._is_valid_host_header("evil.example.com:8787"))
        self.assertTrue(api_http._is_valid_host_header("127.0.0.1:8787"))
        self.assertTrue(api_http._is_valid_host_header("localhost:8787"))

    def test_node_target_user_validation(self):
        self.assertTrue(cli.node.is_safe_username("labadmin"))
        self.assertFalse(cli.node.is_safe_username("-oProxyCommand=id"))
        self.assertFalse(cli.node.is_safe_username("../../etc/passwd"))
        self.assertFalse(cli.node.revoke_remote_management_key("srv1", target_user="-oProxyCommand=id"))
        logs = []
        self.assertFalse(cli.node.decommission_node("srv1", target_user="../../etc", callback=logs.append))
        self.assertTrue(any("Invalid target username" in m for m in logs))


if __name__ == "__main__":
    unittest.main()
