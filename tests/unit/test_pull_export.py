# -*- coding: utf-8 -*-
"""
Unit tests for symmetric Pull mode tools:
- tools/lib/core/export_core.py (L0 allowlist & exclusions)
- tools/lib/lab_export.py (L1/L2 export planning & copy)
- tools/lib/lab_pull.py (sparse-checkout command builder & dry-run)
"""

import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
TOOLS_LIB = str(REPO_ROOT / "tools" / "lib")
if TOOLS_LIB not in sys.path:
    sys.path.insert(0, TOOLS_LIB)

import lab_export
import lab_pull
from core import export_core


class TestPullAndExport(unittest.TestCase):
    def test_export_core_exclusions_and_profiles(self):
        self.assertTrue(export_core.is_export_path_excluded(".config/plasma-org.kde.plasma.desktop-appletsrc"))
        self.assertTrue(export_core.is_export_path_excluded(".config/plasmashellrc"))
        self.assertTrue(export_core.is_export_path_excluded(".cache/icon-cache.kcache"))
        self.assertTrue(export_core.is_export_path_excluded(".config/foo.lock"))
        self.assertFalse(export_core.is_export_path_excluded(".config/kdeglobals"))

        kde_list = export_core.resolve_profile_allowlist("kde")
        self.assertIn(".config/kdeglobals", kde_list)
        self.assertIn(".config/kglobalshortcutsrc", kde_list)
        with self.assertRaises(ValueError):
            export_core.resolve_profile_allowlist("unknown")

    def test_lab_export_dry_run_and_apply(self):
        with tempfile.TemporaryDirectory() as tmp:
            fake_home = Path(tmp) / "home"
            out_dir = Path(tmp) / "export"
            (fake_home / ".config").mkdir(parents=True)
            (fake_home / ".config" / "kdeglobals").write_text("[General]\nColorScheme=BreezeDark\n", encoding="utf-8")
            (fake_home / ".config" / "plasmashellrc").write_text("ignored", encoding="utf-8")

            dry = lab_export.run_export("kde", out_dir, home_dir=fake_home, dry_run=True)
            self.assertTrue(dry["ok"])
            self.assertFalse(out_dir.exists())
            self.assertEqual(dry["summary"]["copy_count"], 1)

            real = lab_export.run_export("kde", out_dir, home_dir=fake_home, dry_run=False)
            self.assertTrue(real["ok"])
            self.assertTrue((out_dir / ".config" / "kdeglobals").exists())
            self.assertFalse((out_dir / ".config" / "plasmashellrc").exists())

    def test_lab_pull_sparse_checkout_and_dry_run(self):
        cmds = lab_pull.build_sparse_clone_commands(
            "gitea.lab:OpenLabOps/openlab-operations.git",
            Path("/tmp/r"),
            branch="main",
            sparse_paths=("ansible/playbooks", "ansible/roles"),
        )
        self.assertEqual(len(cmds), 4)
        self.assertIn("--depth", cmds[0])
        self.assertIn("--filter=blob:none", cmds[0])
        self.assertEqual(cmds[2], ["git", "-C", "/tmp/r", "sparse-checkout", "set", "--", "ansible/playbooks", "ansible/roles"])

        dry = lab_pull.execute_pull(
            repo_url="gitea.lab:OpenLabOps/openlab-operations.git",
            playbook_rel="ansible/playbooks/desktop-kde-setup.yml",
            key_path=Path("/tmp/git-test.key"),
            dry_run=True,
        )
        self.assertTrue(dry["ok"])
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["venv"], "/usr/local/bin/openlab/venv")

        trav = lab_pull.execute_pull(
            repo_url="gitea.lab:OpenLabOps/openlab-operations.git",
            playbook_rel="../../tmp/evil.yml",
            key_path=Path("/tmp/git-test.key"),
            dry_run=True,
        )
        self.assertFalse(trav["ok"])

        flag_inj = lab_pull.execute_pull(
            repo_url="--upload-pack=id",
            playbook_rel="ansible/playbooks/desktop-kde-setup.yml",
            key_path=Path("/tmp/git-test.key"),
            dry_run=True,
        )
        self.assertFalse(flag_inj["ok"])

        with self.assertRaises(ValueError):
            lab_pull.build_sparse_clone_commands(
                "gitea.lab:OpenLabOps/openlab-operations.git",
                Path("/tmp/r"),
                sparse_paths=("../escape",),
            )


if __name__ == "__main__":
    unittest.main()
