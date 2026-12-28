# -*- coding: utf-8 -*-
"""Unit tests for shared pure-Python YAML parser edge cases."""

import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_LIB = str(REPO_ROOT / "tools" / "lib")
if TOOLS_LIB not in sys.path:
    sys.path.insert(0, TOOLS_LIB)

from core import yaml_parser


class TestYamlParserEdgeCases(unittest.TestCase):
    def test_quoted_commas_in_flow_list(self):
        parsed = yaml_parser.parse_scalar('["192.168.1.10,10.0.0.1", "plain"]')
        self.assertEqual(parsed, ["192.168.1.10,10.0.0.1", "plain"])

    def test_single_quoted_commas_in_flow_list(self):
        parsed = yaml_parser.parse_scalar("['a,b', 'c']")
        self.assertEqual(parsed, ["a,b", "c"])

    def test_escaped_double_quotes_and_float(self):
        self.assertEqual(yaml_parser.parse_scalar('"hello \\"world\\""'), 'hello "world"')
        self.assertAlmostEqual(yaml_parser.parse_scalar("3.14"), 3.14)
        self.assertEqual(yaml_parser.parse_scalar("192.168.1.1"), "192.168.1.1")


if __name__ == "__main__":
    unittest.main()
