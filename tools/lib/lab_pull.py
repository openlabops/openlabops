# -*- coding: utf-8 -*-
"""
OpenLabOps Pull Mode Runner (tools/lib/lab_pull.py)
100% Python 標準庫；透過 /usr/local/bin/openlab/venv 內的 ansible-playbook
搭配 git-<hostname>.key 與 Git sparse-checkout (--depth 1 --filter=blob:none)
執行通用 Pull 對齊（不限 KDE），完成後更新 /run/<prefix>/synced_ok。
"""

import argparse
import json
import os
import shlex
import socket
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DEFAULT_PREFIX = os.environ.get("LAB_PREFIX", "openlab")
DEFAULT_VENV_DIR = Path(f"/usr/local/bin/{DEFAULT_PREFIX}/venv")
DEFAULT_SPARSE_PATHS = ("ansible/playbooks", "ansible/roles")


def get_default_git_key(hostname: Optional[str] = None, ssh_dir: Optional[Path] = None) -> Path:
    host = (hostname or socket.gethostname().split(".")[0]).lower()
    base = ssh_dir or (Path.home() / ".ssh")
    return base / f"git-{host}.key"


def check_key_permissions(key_path: Path) -> Tuple[bool, str]:
    if not key_path.exists():
        return False, f"Git SSH key not found: {key_path}"
    mode = stat.S_IMODE(key_path.stat().st_mode)
    if mode & 0o077:
        return False, f"Insecure permissions {oct(mode)} on {key_path} (expected 0o600)"
    return True, "ok"


def build_git_ssh_command(key_path: Path) -> str:
    return f"ssh -i {shlex.quote(str(key_path))} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"


def build_sparse_clone_commands(
    repo_url: str,
    dest_dir: Path,
    branch: str = "main",
    sparse_paths: Tuple[str, ...] = DEFAULT_SPARSE_PATHS,
    use_partial_filter: bool = True,
) -> List[List[str]]:
    """純函式：組裝 --depth 1 + --single-branch + sparse-checkout 指令序列。"""
    if not repo_url or repo_url.startswith("-"):
        raise ValueError(f"Invalid repo_url: {repo_url!r}")
    if not branch or branch.startswith("-"):
        raise ValueError(f"Invalid branch: {branch!r}")
    for sp in sparse_paths:
        if not sp or sp.startswith("-") or ".." in Path(sp).parts:
            raise ValueError(f"Invalid sparse path: {sp!r}")
    clone_cmd = ["git", "clone", "--depth", "1", "--single-branch", "--branch", branch]
    if use_partial_filter:
        clone_cmd.append("--filter=blob:none")
    clone_cmd.extend(["--no-checkout", "--", repo_url, str(dest_dir)])
    return [
        clone_cmd,
        ["git", "-C", str(dest_dir), "sparse-checkout", "init", "--cone"],
        ["git", "-C", str(dest_dir), "sparse-checkout", "set", "--", *sparse_paths],
        ["git", "-C", str(dest_dir), "checkout"],
    ]


def build_playbook_command(
    playbook_path: Path,
    venv_dir: Path = DEFAULT_VENV_DIR,
    extra_vars: Optional[Dict[str, str]] = None,
    check_mode: bool = False,
) -> List[str]:
    ansible_pb = venv_dir / "bin" / "ansible-playbook"
    cmd = [str(ansible_pb), "-i", "localhost,", "-c", "local", str(playbook_path)]
    if check_mode:
        cmd.append("--check")
    if extra_vars:
        cmd.extend(["-e", json.dumps(extra_vars, ensure_ascii=False)])
    return cmd


def mark_synced_ok(prefix: str = DEFAULT_PREFIX) -> Tuple[bool, str]:
    stamp = Path(f"/run/{prefix}/synced_ok")
    try:
        stamp.parent.mkdir(parents=True, exist_ok=True)
        stamp.write_text("pull_ok\n", encoding="utf-8")
        return True, str(stamp)
    except OSError as exc:
        return False, str(exc)


def execute_pull(
    repo_url: str,
    playbook_rel: str,
    branch: str = "main",
    key_path: Optional[Path] = None,
    venv_dir: Path = DEFAULT_VENV_DIR,
    sparse_paths: Tuple[str, ...] = DEFAULT_SPARSE_PATHS,
    target_user: Optional[str] = None,
    check_mode: bool = False,
    dry_run: bool = False,
) -> Dict[str, object]:
    resolved_key = key_path or get_default_git_key()
    env = os.environ.copy()
    env["GIT_SSH_COMMAND"] = build_git_ssh_command(resolved_key)
    extra_vars: Dict[str, str] = {}
    if target_user:
        extra_vars["target_user"] = target_user

    pb_rel_path = Path(playbook_rel)
    if pb_rel_path.is_absolute() or ".." in pb_rel_path.parts or playbook_rel.startswith("-"):
        return {"ok": False, "error": f"Invalid playbook path (traversal rejected): {playbook_rel}"}

    try:
        clone_cmds = build_sparse_clone_commands(repo_url, Path("<TMP_REPO>"), branch=branch, sparse_paths=sparse_paths)
    except ValueError as exc:
        return {"ok": False, "error": str(exc)}
    pb_cmd = build_playbook_command(Path("<TMP_REPO>") / playbook_rel, venv_dir=venv_dir, extra_vars=extra_vars, check_mode=check_mode)

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "repo": repo_url,
            "branch": branch,
            "playbook": playbook_rel,
            "key": str(resolved_key),
            "venv": str(venv_dir),
            "sparse_paths": list(sparse_paths),
            "git_commands": clone_cmds,
            "ansible_command": pb_cmd,
        }

    ok_key, key_msg = check_key_permissions(resolved_key)
    if not ok_key:
        return {"ok": False, "error": key_msg}

    ansible_pb = venv_dir / "bin" / "ansible-playbook"
    if not ansible_pb.exists():
        return {"ok": False, "error": f"ansible-playbook not found in {venv_dir}; run scripts/install-pull-tool.sh first"}

    with tempfile.TemporaryDirectory(prefix="lab_pull_") as tmp:
        repo_dir = Path(tmp) / "repo"
        for cmd in build_sparse_clone_commands(repo_url, repo_dir, branch=branch, sparse_paths=sparse_paths):
            res = subprocess.run(cmd, env=env, capture_output=True, text=True)
            if res.returncode != 0:
                return {"ok": False, "error": res.stderr.strip() or res.stdout.strip(), "step": " ".join(cmd)}

        pb_full = (repo_dir / playbook_rel).resolve()
        if not pb_full.is_relative_to(repo_dir.resolve()):
            return {"ok": False, "error": f"Playbook escapes repository root: {playbook_rel}"}
        if not pb_full.exists():
            return {"ok": False, "error": f"Playbook not found after sparse checkout: {playbook_rel}"}

        run_cmd = build_playbook_command(pb_full, venv_dir=venv_dir, extra_vars=extra_vars, check_mode=check_mode)
        pb_res = subprocess.run(run_cmd, capture_output=True, text=True)
        if pb_res.returncode != 0:
            return {"ok": False, "error": pb_res.stderr.strip() or pb_res.stdout.strip(), "step": "ansible-playbook"}

    stamp_ok, stamp_info = mark_synced_ok(DEFAULT_PREFIX)
    return {"ok": True, "dry_run": False, "playbook": playbook_rel, "synced_stamp": stamp_info, "stamp_written": stamp_ok}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="lab-pull", description="OpenLabOps Pull Mode Runner (sparse-checkout + /usr/local/bin/openlab/venv)")
    parser.add_argument("--repo", required=True, help="Git SSH repo URL (e.g. gitea.lab:OpenLabOps/openlab-operations.git)")
    parser.add_argument("--playbook", default="ansible/playbooks/desktop-kde-setup.yml", help="Playbook path relative to repo root")
    parser.add_argument("--branch", default="main")
    parser.add_argument("--key", default=None, help="Git SSH private key (default: ~/.ssh/git-<hostname>.key)")
    parser.add_argument("--target-user", default=None, help="Desktop user for become_user tasks")
    parser.add_argument("--sparse-paths", nargs="+", default=list(DEFAULT_SPARSE_PATHS))
    parser.add_argument("--check", action="store_true", help="Run ansible-playbook in --check mode")
    parser.add_argument("--dry-run", action="store_true", help="Print planned commands without executing")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    result = execute_pull(
        repo_url=args.repo,
        playbook_rel=args.playbook,
        branch=args.branch,
        key_path=Path(args.key) if args.key else None,
        sparse_paths=tuple(args.sparse_paths),
        target_user=args.target_user,
        check_mode=args.check,
        dry_run=args.dry_run,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    elif result.get("ok"):
        if result.get("dry_run"):
            print(f"[DRY-RUN] repo={result['repo']} playbook={result['playbook']} sparse={result['sparse_paths']}")
        else:
            print(f"[OK] Pull converged: {result['playbook']} (stamp={result.get('synced_stamp')})")
    else:
        sys.stderr.write(f"[ERROR] {result.get('error')}\n")
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    sys.exit(main())
