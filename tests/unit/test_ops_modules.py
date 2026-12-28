# -*- coding: utf-8 -*-
"""
Unit tests for extracted compact modules:
- engine/ops/base.py
- engine/ops/node.py
- engine/ops/init.py
- engine/ops/fed.py
- engine/ui/wiz.py

100% Python Standard Library (unittest + unittest.mock).
"""

import json
import os
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from engine.ops import base, fed, init, node
from engine.ui import wiz


class _FakeResp:
    def __init__(self, status: int, payload=None, raw: bytes = b""):
        self.status = status
        if payload is not None:
            self._body = json.dumps(payload).encode("utf-8")
        else:
            self._body = raw

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TestOpsBase(unittest.TestCase):
    def test_paths_respect_env_overrides(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.dict(os.environ, {"LAB_INIT_WORK_DIR": td}, clear=False):
                os.environ.pop("LAB_NODES_DIR", None)
                os.environ.pop("LAB_NODES_DIR", None)
                self.assertEqual(base.get_work_dir(), Path(td))
                self.assertEqual(base.get_nodes_dir(), Path(td) / "conf" / "nodes")
                self.assertEqual(base.get_inventory_dir(), Path(td) / "ansible" / "inventory")

            with mock.patch.dict(os.environ, {"LAB_NODES_DIR": str(Path(td) / "custom_nodes")}, clear=False):
                self.assertEqual(base.get_nodes_dir(), Path(td) / "custom_nodes")

    def test_defaults_openlab_vs_openlab(self):
        with mock.patch.object(base, "is_openlab_mode", return_value=False):
            self.assertEqual(base.get_default_target_user(), "lab")
            self.assertEqual(base.get_default_operator_user(), "labadmin")
            self.assertEqual(base.get_default_cluster_domain(), "lab")
        with mock.patch.object(base, "is_openlab_mode", return_value=True):
            self.assertEqual(base.get_default_target_user(), "ansible")
            self.assertEqual(base.get_default_operator_user(), "labadmin")
            self.assertEqual(base.get_default_cluster_domain(), "lab")

    def test_normalize_openlab_node_facts(self):
        with mock.patch.object(base, "is_openlab_mode", return_value=False):
            out = base.normalize_openlab_node_facts("srv1", "192.168.1.50", {"os_family": "Debian"})
            self.assertEqual(out["hostname"], "srv1")
            self.assertEqual(out["primary_ip"], "192.168.1.50")


class TestOpsNode(unittest.TestCase):
    def test_get_push_allowed_subnets_excludes_pull_ranges(self):
        cidrs = node.get_push_allowed_subnets(REPO_ROOT)
        expected = "192.168.1.0/24" if base.is_openlab_mode(REPO_ROOT) else "192.168.1.0/24,10.140.0.0/24"
        self.assertEqual(cidrs, expected)
        self.assertNotIn("192.168.2.0/24", cidrs)
        self.assertNotIn("10.150.0.0/24", cidrs)

    def test_revoke_remote_management_key(self):
        with tempfile.TemporaryDirectory() as td:
            ssh_dir = Path(td) / ".ssh"
            ssh_dir.mkdir()
            (ssh_dir / "ansible.pub").write_text("ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAITEST lab@host\n", encoding="utf-8")
            fake_proc = mock.Mock(returncode=0, stdout="===REVOKE_SUCCESS===\n", stderr="")
            with mock.patch.object(Path, "home", return_value=Path(td)), \
                 mock.patch.object(node.subprocess, "run", return_value=fake_proc) as run_mock:
                self.assertTrue(node.revoke_remote_management_key("192.168.1.50", target_user="lab"))
                self.assertTrue(run_mock.called)

    def test_decommission_node_invalid_and_archive(self):
        logs = []
        self.assertFalse(node.decommission_node("bad;host", callback=logs.append, ops_dir=REPO_ROOT))

        with tempfile.TemporaryDirectory() as td:
            nodes_dir = Path(td) / "conf" / "nodes"
            nodes_dir.mkdir(parents=True)
            nf = nodes_dir / "srvtest.json"
            nf.write_text(json.dumps({"hostname": "srvtest", "primary_ip": "192.168.1.77"}), encoding="utf-8")
            with mock.patch.object(node, "get_nodes_dir", return_value=nodes_dir), \
                 mock.patch.object(node.subprocess, "run") as run_mock:
                ok = node.decommission_node("srvtest", no_revoke=True, purge=False, callback=logs.append, ops_dir=REPO_ROOT)
                self.assertTrue(ok)
                self.assertFalse(nf.exists())
                archived = list((nodes_dir / "archive").glob("srvtest_*.json"))
                self.assertEqual(len(archived), 1)
                self.assertTrue(run_mock.called)


class TestOpsInit(unittest.TestCase):
    def test_validate_github_token(self):
        ok, msg = init.validate_github_token("")
        self.assertFalse(ok)
        self.assertEqual(msg, "Empty token")

        with mock.patch.object(init, "gitea_urlopen", return_value=_FakeResp(200, {"login": "octocat"})):
            ok, login = init.validate_github_token("ghp_dummy")
            self.assertTrue(ok)
            self.assertEqual(login, "octocat")

        err = urllib.error.HTTPError("https://api.github.com/user", 401, "Unauthorized", {}, None)
        with mock.patch.object(init, "gitea_urlopen", side_effect=err):
            ok, msg = init.validate_github_token("bad")
            self.assertFalse(ok)
            self.assertIn("401", msg)

    def test_ensure_gitea_organization(self):
        with mock.patch.object(init, "gitea_urlopen", return_value=_FakeResp(200, {"username": "Org"})):
            self.assertEqual(init.ensure_gitea_organization("http://g", "auth", "Org"), (True, "Already Exists"))

        not_found = urllib.error.HTTPError("http://g", 404, "Not Found", {}, None)
        with mock.patch.object(init, "gitea_urlopen", side_effect=[not_found, _FakeResp(201, {"id": 1})]):
            self.assertEqual(init.ensure_gitea_organization("http://g", "auth", "Org"), (True, "Created"))

    def test_provision_github_secret_to_gitea(self):
        with mock.patch.object(init, "gitea_urlopen", return_value=_FakeResp(204)):
            ok, ep = init.provision_github_secret_to_gitea("http://g", "u", "p", "Org", "tok")
            self.assertTrue(ok)
            self.assertIn("/orgs/Org/actions/secrets/GH_TOKEN", ep)

    def test_detect_local_network_context(self):
        route_res = mock.Mock(returncode=0, stdout="default via 192.168.1.254 dev eth0\n")
        addr_res = mock.Mock(returncode=0, stdout="2: eth0 inet 192.168.1.11/24 brd 192.168.1.255 scope global eth0\n")
        with mock.patch("subprocess.run", side_effect=[route_res, addr_res]):
            subnet, gw = init.detect_local_network_context()
            self.assertEqual(subnet, "192.168.1.0/24")
            self.assertEqual(gw, "192.168.1.254")

    def test_run_environment_preflight_checks(self):
        cfg = {
            "docker_host": "localhost",
            "gitea_auto_provision": False,
            "gitea_url": "http://gitea.local",
            "github_enabled": True,
            "github_owner": "demo",
        }
        with mock.patch("shutil.which", return_value="/usr/bin/ssh"), \
             mock.patch.object(init, "gitea_urlopen", return_value=_FakeResp(200, {"version": "1.22"})):
            res = init.run_environment_preflight_checks(cfg, ops_dir=REPO_ROOT)
            self.assertTrue(res["openssh_ok"])
            self.assertFalse(res["docker_needed"])
            self.assertEqual(res["gitea_mode"], "existing")
            self.assertTrue(res["gitea_ok"])
            self.assertTrue(res["github_enabled"])
            self.assertEqual(res["github_owner"], "demo")

    def test_generate_ephemeral_key_pair(self):
        with tempfile.TemporaryDirectory() as td:
            kdir = Path(td) / "ephem"
            key_path, pub_text = init.generate_ephemeral_key_pair(kdir)
            self.assertTrue(key_path.exists())
            self.assertTrue(pub_text.startswith("ssh-ed25519 "))


class TestOpsFed(unittest.TestCase):
    def test_provision_gitea_master_token(self):
        responses = [
            _FakeResp(200, {"username": "adminreal"}),  # GET /user
            _FakeResp(201, {"sha1": "mastertok123"}),   # POST /users/adminreal/tokens
            _FakeResp(204),                              # PUT MASTER_TOKEN
            _FakeResp(204),                              # PUT secret GITEA_HOST
            _FakeResp(204),                              # PUT var GITEA_HOST
            _FakeResp(204),                              # PUT secret ORG_NAME
            _FakeResp(204),                              # PUT var ORG_NAME
        ]
        with mock.patch.object(fed, "gitea_urlopen", side_effect=responses) as mock_open:
            ok, msg = fed.provision_gitea_master_token("http://gitea.local", "auth", "admin@example.com", "Org", "lab")
            self.assertTrue(ok)
            self.assertEqual(msg, "MASTER_TOKEN registered")
            token_call_url = mock_open.call_args_list[1][0][0].full_url
            self.assertIn("/api/v1/users/adminreal/tokens", token_call_url)

    def test_provision_gitea_federation_repos_returns_structured_dict(self):
        with mock.patch.object(fed, "ensure_gitea_organization", return_value=(True, "Created")), \
             mock.patch.object(fed, "provision_gitea_ci_bot", return_value=(True, "bottok")), \
             mock.patch.object(fed, "provision_gitea_master_token", return_value=(True, "MASTER_TOKEN registered")), \
             mock.patch.object(fed, "gitea_urlopen", return_value=_FakeResp(201, {"id": 1})):
            logs = []
            res = fed.provision_gitea_federation_repos(
                "http://gitea.local", "u", "p", "Org", "lab", ops_dir=REPO_ROOT, emit=logs.append
            )
            self.assertEqual(len(res["created_repos"]), 4)
            self.assertTrue(res["bot_ok"])
            self.assertEqual(res["bot_token"], "bottok")
            self.assertTrue(res["master_ok"])

    def test_push_federation_baselines_to_gitea(self):
        ok_proc = mock.Mock(returncode=0, stdout="", stderr="")
        with mock.patch.object(fed.subprocess, "run", return_value=ok_proc), \
             mock.patch.object(fed.shutil, "copytree"):
            logs = []
            results = fed.push_federation_baselines_to_gitea(
                {"gitea_url": "http://gitea.local", "admin_user": "a", "domain": "d", "cluster_name": "Lab"},
                "Org",
                "lab",
                ops_dir=REPO_ROOT,
                emit=logs.append,
            )
            self.assertEqual(len(results), 4)
            self.assertTrue(all(r["ok"] for r in results))


class TestUiWiz(unittest.TestCase):
    def test_prompt_node_rescue_dialog_non_interactive(self):
        tgt = {"ip": "192.168.1.10", "name": "n1"}
        self.assertEqual(wiz.prompt_node_rescue_dialog(tgt, "timeout", non_interactive=True), "skip")

    def test_prompt_node_rescue_dialog_retry_and_skip(self):
        fake_dlg = mock.Mock()
        fake_dlg.form.return_value = (
            {"user": "root", "key_file": "~/.ssh/custom.key", "password": "", "port": "2222", "role": "server"},
            "Retry Node",
        )
        tgt = {"ip": "192.168.1.10", "name": "n1"}
        choice = wiz.prompt_node_rescue_dialog(tgt, "auth failed", dialog=fake_dlg)
        self.assertEqual(choice, "retry")
        self.assertEqual(tgt["user"], "root")
        self.assertEqual(tgt["ssh_port"], 2222)
        self.assertEqual(tgt["scenario"], "key_auth")

        fake_dlg.form.return_value = ({}, "Skip Node")
        self.assertEqual(wiz.prompt_node_rescue_dialog(tgt, "auth failed", dialog=fake_dlg), "skip")


class TestOpsDeployAndSshPty(unittest.TestCase):
    def test_export_site_manifest_pure_l1(self):
        from engine.ops import deploy
        events = []
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "test.manifest.yml"
            res = deploy.export_site_manifest(
                {
                    "cluster_name": "TestLab",
                    "domain": "test.local",
                    "admin_user": "admin",
                    "ansible_user": "ansible",
                    "repo_prefix": "openlab",
                    "gitea_url": "http://192.168.1.90:3000",
                    "lang": "en_US",
                },
                output_path=out,
                ops_dir=REPO_ROOT,
                callback=lambda lvl, msg: events.append((lvl, msg)),
            )
            self.assertEqual(res, out)
            content = out.read_text(encoding="utf-8")
            self.assertIn('name: "TestLab"', content)
            self.assertIn('ansible: "ansible.key"', content)
            self.assertEqual(events[0][0], "ok")
            self.assertNotIn("\033[", events[0][1])

    def test_deploy_compose_service_missing_file(self):
        from engine.ops import deploy
        events = []
        with tempfile.TemporaryDirectory() as tmp:
            ok = deploy.deploy_compose_service(
                "demo",
                Path(tmp),
                {"docker_host": "localhost"},
                callback=lambda lvl, msg: events.append((lvl, msg)),
            )
            self.assertFalse(ok)
            self.assertEqual(events[0][0], "err")

    def test_parse_day0_manifest_flat(self):
        from engine.ops import ssh_pty
        with tempfile.TemporaryDirectory() as tmp:
            mf = Path(tmp) / "day0.yml"
            mf.write_text(
                "domain: test.local\ntargets:\n  - name: srv1\n    ip: 10.0.0.10\n",
                encoding="utf-8",
            )
            meta, targets = ssh_pty.parse_day0_manifest(mf, ops_dir=REPO_ROOT)
            self.assertEqual(meta.get("domain"), "test.local")
            self.assertEqual(len(targets), 1)
            self.assertEqual(targets[0]["name"], "srv1")

    def test_compute_federation_diff_pure_l1(self):
        from engine.ops import sync
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / "a-operations").mkdir()
            (base / "b-operations").mkdir()
            (base / "a-operations" / "same.txt").write_text("ok", encoding="utf-8")
            (base / "b-operations" / "same.txt").write_text("ok", encoding="utf-8")
            (base / "a-operations" / "diff.txt").write_text("v1", encoding="utf-8")
            (base / "b-operations" / "diff.txt").write_text("v2", encoding="utf-8")
            (base / "a-operations" / "new.txt").write_text("new", encoding="utf-8")
            (base / "b-operations" / "old.txt").write_text("old", encoding="utf-8")

            rep = sync.compute_federation_diff(base, "a-", "b-")
            self.assertEqual(
                rep["summary"],
                {"identical": 1, "modified": 1, "new_in_first": 1, "only_in_second": 1},
            )

    def test_sync_directory_tree_pure_l1(self):
        from engine.ops import sync
        events = []
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            dst = Path(tmp) / "dst"
            src.mkdir()
            (src / "a.txt").write_text("hello", encoding="utf-8")
            (dst / "stale.txt").parent.mkdir(parents=True)
            (dst / "stale.txt").write_text("old", encoding="utf-8")

            count = sync.sync_directory_tree(
                src,
                dst,
                apply=True,
                delete_stale=True,
                on_event=lambda kind, rel: events.append((kind, rel)),
            )
            self.assertEqual(count, 1)
            self.assertTrue((dst / "a.txt").exists())
            self.assertFalse((dst / "stale.txt").exists())
            self.assertIn(("copied", "a.txt"), events)
            self.assertIn(("removed_stale", "stale.txt"), events)


if __name__ == "__main__":
    unittest.main()
