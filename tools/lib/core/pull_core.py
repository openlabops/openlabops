# -*- coding: utf-8 -*-
"""
L0 純函式：Pull 模式命令組裝與安全路徑校驗 (tools/lib/core/pull_core.py)
零檔案 I/O、零網路、零 CLI / ANSI 耦合，100% Python 標準庫。
"""

import json
import shlex
from pathlib import Path
from typing import Dict, List, Optional, Tuple

DEFAULT_SPARSE_PATHS: Tuple[str, ...] = ("ansible/playbooks", "ansible/roles")


def validate_playbook_relpath(playbook_rel: str) -> Optional[str]:
    """Return error message if invalid, otherwise None."""
    if not playbook_rel or playbook_rel.startswith("-"):
        return f"Invalid playbook path (traversal rejected): {playbook_rel}"
    p = Path(playbook_rel)
    if p.is_absolute() or ".." in p.parts:
        return f"Invalid playbook path (traversal rejected): {playbook_rel}"
    return None


def build_git_ssh_command(key_path: Path) -> str:
    return f"ssh -i {shlex.quote(str(key_path))} -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"


def build_sparse_clone_commands(
    repo_url: str,
    dest_dir: Path,
    branch: str = "main",
    sparse_paths: Tuple[str, ...] = DEFAULT_SPARSE_PATHS,
    use_partial_filter: bool = True,
) -> List[List[str]]:
    """Build --depth 1 + --single-branch + sparse-checkout command sequence."""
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
    venv_dir: Path,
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
