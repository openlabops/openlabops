# -*- coding: utf-8 -*-
"""
Unit tests for L3 role entrypoints (least-privilege action sets):
- engine/ui/node.py (read-only base)
- engine/ui/console.py (node + pull set)
- engine/ui/admin.py (node + full - pull set)
"""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.ui import admin, console, node


class TestUiRoles(unittest.TestCase):
    def test_role_action_sets_least_privilege(self):
        node_set = set(node.ALLOWED_ACTIONS)
        console_set = set(console.ALLOWED_ACTIONS)
        admin_set = set(admin.ALLOWED_ACTIONS)

        # Both console and admin include read-only node base
        self.assertTrue(node_set.issubset(console_set))
        self.assertTrue(node_set.issubset(admin_set))

        # pull set (net-detect, push-subnets) is exclusive to console (not in admin)
        pull_set = console_set - node_set
        self.assertTrue(pull_set)
        self.assertTrue(pull_set.isdisjoint(admin_set - node_set))

    def test_node_role_allows_defaults_and_blocks_decomm(self):
        ok_res = node.run_node_action("defaults")
        self.assertTrue(ok_res["ok"])
        deny_res = node.run_node_action("node-decomm", ["--node", "srv1", "--dry-run"])
        self.assertFalse(deny_res["ok"])
        self.assertEqual(deny_res["error"]["code"], "FORBIDDEN_ROLE_ACTION")

    def test_console_role_blocks_admin_action(self):
        deny_res = console.run_console_action("node-decomm", ["--node", "srv1", "--dry-run"])
        self.assertFalse(deny_res["ok"])
        self.assertEqual(deny_res["error"]["code"], "FORBIDDEN_ROLE_ACTION")

    def test_admin_role_allows_dry_run_decomm_and_blocks_pull_action(self):
        ok_res = admin.run_admin_action("node-decomm", ["--node", "srv1", "--dry-run"])
        self.assertTrue(ok_res["ok"])
        self.assertTrue(ok_res["data"]["dry_run"])
        deny_res = admin.run_admin_action("push-subnets")
        self.assertFalse(deny_res["ok"])
        self.assertEqual(deny_res["error"]["code"], "FORBIDDEN_ROLE_ACTION")


if __name__ == "__main__":
    unittest.main()
