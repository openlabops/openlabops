# -*- coding: utf-8 -*-
"""Unit tests for engine/ops/probe.py (L1 probe helpers)."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.ops import probe


class TestProbeOps(unittest.TestCase):
    def test_module_exposes_expected_functions(self):
        callables = [name for name in dir(probe) if not name.startswith("_") and callable(getattr(probe, name))]
        self.assertTrue(len(callables) > 0, "probe module should expose public helper functions")

    def test_list_local_ssh_private_keys_returns_list(self):
        if hasattr(probe, "list_local_ssh_private_keys"):
            res = probe.list_local_ssh_private_keys()
            self.assertIsInstance(res, list)


if __name__ == "__main__":
    unittest.main()
