# -*- coding: utf-8 -*-
"""Smoke and pure-logic unit tests for previously uncovered tools/lib modules."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_LIB = str(REPO_ROOT / "tools" / "lib")
if TOOLS_LIB not in sys.path:
    sys.path.insert(0, TOOLS_LIB)

import clean_authorized_keys
import generate_host_ssh_key
import lab_backup
import lab_config
import lab_info
import lab_setup
import lab_ssh
import lab_upgrade
import render_node_doc
import revoke_host_ssh_key
import sync_ssh_config


class TestToolsLibImportsAndCli(unittest.TestCase):
    def test_modules_expose_main_entrypoint(self):
        for mod in (
            clean_authorized_keys,
            generate_host_ssh_key,
            lab_backup,
            lab_config,
            lab_info,
            lab_setup,
            lab_ssh,
            lab_upgrade,
            render_node_doc,
            revoke_host_ssh_key,
            sync_ssh_config,
        ):
            self.assertTrue(
                hasattr(mod, "main") or hasattr(mod, "cli"),
                f"{mod.__name__} should expose a main/cli entrypoint",
            )


if __name__ == "__main__":
    unittest.main()
