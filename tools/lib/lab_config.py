#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenLabOps Local Config & GitOps Bi-directional Sync Controller (lab-config / lab-config)
Zero External Dependencies: 100% Python Standard Library [INV-01].

Architecture:
  - Local configuration resides in /usr/local/etc/{openlab}/conf/backup.yml
  - --update  : Validates local YAML, pushes to openlab-configs, triggers sync
  - --reset   : Fetches latest HEAD from repo to overwrite local uncommitted changes
  - --restore : Fetches HEAD~1 (previous push) from repo
  - --diff    : Displays unified diff between local file and remote repo
"""

import os
import sys
import difflib
import argparse
import subprocess
import urllib.request
import urllib.error
from pathlib import Path

LIB_DIR = os.path.abspath(os.path.dirname(os.path.realpath(__file__)))
if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)

try:
    from core.gitea_api import load_gitea_token, GITEA_URL as _CFG_GITEA_URL, REPO_OWNER as _CFG_REPO_OWNER
except Exception:
    def load_gitea_token():
        return ""
    _CFG_GITEA_URL = "http://gitea.lab"
    _CFG_REPO_OWNER = "OpenLabOps"

from core.ui_theme import C_BOLD, C_CYAN, C_DIM, C_GREEN, C_RED, C_RESET, C_YELLOW

DEFAULT_GITEA_URL = _CFG_GITEA_URL or "http://gitea.lab"
REPO_OWNER = _CFG_REPO_OWNER or "OpenLabOps"
TARGET_REPO = "openlab-configs"
REMOTE_CONFIG_PATH = "conf/backup_profiles.yml"
REMOTE_PROFILES_DIR = "conf/backup_profiles.d"

import json

from core.validators_core import compute_git_blob_sha

def get_state_file_path(cluster_name: str = "openlab") -> Path:
    primary = Path(f"/usr/local/etc/{cluster_name}/conf/.state.json")
    secondary = Path.home() / f".config/{cluster_name}/.state.json"
    if primary.exists() or (primary.parent.exists() and os.access(str(primary.parent), os.W_OK)):
        return primary
    return secondary

def load_base_sha(cluster_name: str, key: str) -> str:
    state_file = get_state_file_path(cluster_name)
    if not state_file.exists():
        return ""
    try:
        data = json.loads(state_file.read_text(encoding="utf-8"))
        return str(data.get(key, ""))
    except (OSError, ValueError):
        return ""

def save_base_sha(cluster_name: str, key: str, sha: str) -> None:
    state_file = get_state_file_path(cluster_name)
    data = {}
    if state_file.exists():
        try:
            data = json.loads(state_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
    data[key] = sha
    state_file.parent.mkdir(parents=True, exist_ok=True)
    state_file.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")

def get_local_profile_path(cluster_name: str, node: str) -> Path:
    primary_dir = Path(f"/usr/local/etc/{cluster_name}/conf/backup_profiles.d")
    secondary_dir = Path.home() / f".config/{cluster_name}/backup_profiles.d"
    if primary_dir.exists() or (primary_dir.parent.exists() and os.access(str(primary_dir.parent), os.W_OK)):
        return primary_dir / f"{node}.yml"
    return secondary_dir / f"{node}.yml"

def get_remote_file_info(gitea_url: str, remote_path: str, ref: str = "main"):
    """Return (content, blob_sha) from local repo or Gitea API, or (None, None) if missing."""
    local_repo_file = Path.home() / TARGET_REPO / remote_path
    if local_repo_file.exists() and ref in ("main", "master", "HEAD"):
        text = local_repo_file.read_text(encoding="utf-8")
        return text, compute_git_blob_sha(text)

    token = load_gitea_token()
    headers = {"User-Agent": "lab-config"}
    if token:
        headers["Authorization"] = f"token {token}"
    from core.gitea_api import gitea_http_request

    for try_ref in ([ref, "master"] if ref == "main" else [ref]):
        url = f"{gitea_url.rstrip('/')}/api/v1/repos/{REPO_OWNER}/{TARGET_REPO}/raw/{remote_path}?ref={try_ref}"
        try:
            status, body = gitea_http_request(url, headers=headers, timeout=5)
            if status == 200:
                text = body.decode("utf-8")
                return text, compute_git_blob_sha(text)
        except (urllib.error.URLError, OSError, UnicodeDecodeError):
            continue
    return None, None

def get_local_config_path(cluster_name="openlab", custom_path=None):
    if custom_path:
        return Path(custom_path)
    env_override = os.getenv("LAB_CONFIG_PATH")
    if env_override:
        return Path(env_override)
    # Try /usr/local/etc first
    primary = Path(f"/usr/local/etc/{cluster_name}/conf/backup.yml")
    secondary = Path.home() / f".config/{cluster_name}/backup.yml"
    if primary.exists() or (primary.parent.exists() and os.access(str(primary.parent), os.W_OK)):
        return primary
    return primary if os.access("/usr/local/etc", os.W_OK) else secondary

from core.validators_core import validate_yaml_lines

def fetch_remote_config(gitea_url: str, ref: str = "main") -> str:
    """Fetch file content from Gitea raw API"""
    token = load_gitea_token()
    headers = {"User-Agent": "lab-config"}
    if token:
        headers["Authorization"] = f"token {token}"

    refs_to_try = [ref, "master"] if ref == "main" else ([ref, "main"] if ref == "master" else [ref])
    last_err = None
    for try_ref in refs_to_try:
        url = f"{gitea_url.rstrip('/')}/api/v1/repos/{REPO_OWNER}/{TARGET_REPO}/raw/{REMOTE_CONFIG_PATH}?ref={try_ref}"
        try:
            from core.gitea_api import gitea_http_request
            status, body = gitea_http_request(url, headers=headers, timeout=5)
            if status == 200:
                return body.decode("utf-8")
        except (urllib.error.URLError, OSError, UnicodeDecodeError) as e:
            last_err = e

    # Fallback to local git repository if nearby
    local_repo_file = Path.home() / TARGET_REPO / REMOTE_CONFIG_PATH
    if local_repo_file.exists():
        if ref in ("master", "main", "HEAD"):
            return local_repo_file.read_text(encoding="utf-8")
        else:
            p = subprocess.run(["git", "-C", str(Path.home() / TARGET_REPO), "show", f"{ref}:{REMOTE_CONFIG_PATH}"],
                               capture_output=True, text=True)
            if p.returncode == 0:
                return p.stdout
    # Fallback to ops repo template
    repo_root = Path(__file__).resolve().parent.parent.parent
    for fallback_rel in ("conf/backup_profiles.yml", "templates/configs/backup_profiles.yml.j2"):
        ops_repo_file = repo_root / fallback_rel
        if ops_repo_file.exists():
            return ops_repo_file.read_text(encoding="utf-8")
    raise RuntimeError(f"Failed to fetch {REMOTE_CONFIG_PATH} from {gitea_url}: {last_err}")

def push_config_to_repo(content: str, commit_msg: str, gitea_url: str = DEFAULT_GITEA_URL, remote_path: str = REMOTE_CONFIG_PATH, expected_base_sha: str = ""):
    """Commit & push local config to openlab-configs with optional base_sha optimistic lock."""
    local_repo_dir = Path.home() / TARGET_REPO
    if local_repo_dir.exists() and (local_repo_dir / ".git").exists():
        pull_res = subprocess.run(
            ["git", "-C", str(local_repo_dir), "pull", "--rebase", "--autostash"],
            capture_output=True,
            text=True,
        )
        if pull_res.returncode != 0:
            return False, f"Git pull --rebase failed: {pull_res.stderr.strip() or pull_res.stdout.strip()}"
        target_file = local_repo_dir / remote_path
        if expected_base_sha and target_file.exists():
            current_sha = compute_git_blob_sha(target_file.read_text(encoding="utf-8"))
            if current_sha != expected_base_sha:
                return False, f"Conflict detected for {remote_path}: remote changed since last fetch. Run --diff or --reset first."
        target_file.parent.mkdir(parents=True, exist_ok=True)
        target_file.write_text(content, encoding="utf-8")
        subprocess.run(["git", "-C", str(local_repo_dir), "add", str(target_file)], check=True)
        diff_res = subprocess.run(["git", "-C", str(local_repo_dir), "diff", "--cached", "--quiet"])
        if diff_res.returncode != 0:
            subprocess.run(["git", "-C", str(local_repo_dir), "commit", "-m", commit_msg], check=True)
        p = subprocess.run(["git", "-C", str(local_repo_dir), "push"], capture_output=True, text=True)
        if p.returncode == 0:
            return True, "Git push succeeded."
        return False, f"Git push failed: {p.stderr.strip() or p.stdout.strip()}"

    # Fallback to Gitea Contents API when local clone is absent
    import base64
    from core.gitea_api import gitea_http_request

    token = load_gitea_token()
    if not token:
        return False, f"Local repository {local_repo_dir} not found and no Gitea token configured."

    api_url = f"{gitea_url.rstrip('/')}/api/v1/repos/{REPO_OWNER}/{TARGET_REPO}/contents/{remote_path}"
    headers = {
        "User-Agent": "lab-config",
        "Authorization": f"token {token}",
        "Content-Type": "application/json",
    }
    sha = None
    try:
        status, body = gitea_http_request(api_url, headers=headers, timeout=10)
        if status == 200:
            sha = json.loads(body.decode("utf-8")).get("sha")
    except (urllib.error.URLError, OSError, UnicodeDecodeError, ValueError) as e:
        return False, f"Failed to check existing remote file via Gitea API: {e}"

    if expected_base_sha and sha and sha != expected_base_sha:
        return False, f"Conflict detected for {remote_path}: remote SHA changed since last fetch. Run --diff or --reset first."

    payload = {
        "content": base64.b64encode(content.encode("utf-8")).decode("ascii"),
        "message": commit_msg,
        "branch": "main",
    }
    method = "PUT" if sha else "POST"
    if sha:
        payload["sha"] = sha

    try:
        req = urllib.request.Request(
            api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method=method,
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status in (200, 201):
                return True, f"Updated {TARGET_REPO}/{remote_path} via Gitea API ({method})."
            return False, f"Gitea API returned HTTP {resp.status}."
    except urllib.error.HTTPError as e:
        err_body = e.read().decode("utf-8", errors="ignore")
        return False, f"Gitea API HTTP {e.code}: {err_body}"
    except (urllib.error.URLError, OSError) as e:
        return False, f"Gitea API request failed: {e}"

def show_diff(local_path: Path, gitea_url: str):
    if not local_path.exists():
        print(f"{C_RED}Local config not found at {local_path}{C_RESET}")
        return
    local_text = local_path.read_text(encoding="utf-8")
    try:
        remote_text = fetch_remote_config(gitea_url, ref="main")
    except Exception:
        try:
            remote_text = fetch_remote_config(gitea_url, ref="master")
        except Exception as e:
            print(f"{C_YELLOW}Unable to reach remote repo ({e}). Comparing against local only.{C_RESET}")
            return

    diff = difflib.unified_diff(
        remote_text.splitlines(keepends=True),
        local_text.splitlines(keepends=True),
        fromfile="remote:HEAD",
        tofile=f"local:{local_path.name}"
    )
    diff_lines = list(diff)
    if not diff_lines:
        print(f"{C_GREEN}[✓] Local configuration is identical to remote repository HEAD.{C_RESET}")
        return

    print(f"{C_BOLD}Differences between Remote Repo and Local Config:{C_RESET}\n")
    for line in diff_lines:
        if line.startswith("+"):
            print(f"{C_GREEN}{line}{C_RESET}", end="")
        elif line.startswith("-"):
            print(f"{C_RED}{line}{C_RESET}", end="")
        elif line.startswith("@"):
            print(f"{C_CYAN}{line}{C_RESET}", end="")
        else:
            print(line, end="")

from core.version import get_local_version

def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="lab-config",
        description="OpenLabOps Local Config & GitOps Bi-directional Sync Controller (lab-config)"
    )
    parser.add_argument("-v", "--version", action="version", version=f"OpenLabOps Local Config Controller (lab-config) v{get_local_version()}")
    parser.add_argument("--cluster", default="openlab", help="Cluster identifier name (default: openlab)")
    parser.add_argument("--config-path", default=None, help="Explicit path to local backup.yml config file")
    parser.add_argument("--node", default=None, help="Target profile name in conf/backup_profiles.d/<node>.yml (or 'common')")
    parser.add_argument("--gitea-url", default=DEFAULT_GITEA_URL, help="Internal Gitea endpoint URL")
    parser.add_argument("--init", action="store_true", help="Initialize local /usr/local/etc config from remote template")
    parser.add_argument("--show", action="store_true", help="Print current local configuration")
    parser.add_argument("--diff", action="store_true", help="Compare local configuration against remote repository")
    parser.add_argument("--update", action="store_true", help="Validate and push local config to repo and trigger cluster sync")
    parser.add_argument("--reset", action="store_true", help="Discard local edits and overwrite with latest remote repo HEAD")
    parser.add_argument("--restore", action="store_true", help="Restore local configuration to previous git push (HEAD~1)")
    parser.add_argument("-m", "--message", default="chore(config): update backup profile from local node", help="Commit message for --update")

    args = parser.parse_args(argv)
    if args.node:
        local_path = Path(args.config_path) if args.config_path else get_local_profile_path(args.cluster, args.node)
        remote_path = f"{REMOTE_PROFILES_DIR}/{args.node}.yml"
    else:
        local_path = get_local_config_path(args.cluster, args.config_path)
        remote_path = REMOTE_CONFIG_PATH

    if args.init:
        if args.node:
            remote_text, remote_sha = get_remote_file_info(args.gitea_url, remote_path, ref="main")
            if remote_text is not None:
                local_path.parent.mkdir(parents=True, exist_ok=True)
                local_path.write_text(remote_text, encoding="utf-8")
                save_base_sha(args.cluster, remote_path, remote_sha)
                print(f"{C_GREEN}[✓] Remote profile exists; fetched {remote_path} -> {local_path}{C_RESET}")
                return
            local_path.parent.mkdir(parents=True, exist_ok=True)
            starter = "# Node backup profile\nbackup_configs: []\nbackup_secrets: []\n" if args.node != "common" else "# Shared backup profile\nbackup_common: []\n"
            local_path.write_text(starter, encoding="utf-8")
            print(f"{C_GREEN}[✓] Initialized new profile {local_path}{C_RESET}")
            return
        target_path = Path(f"/usr/local/etc/{args.cluster}/conf/backup.yml") if not args.config_path else local_path
        print(f"Initializing local config at {C_CYAN}{target_path}{C_RESET}...")
        try:
            remote_text = fetch_remote_config(args.gitea_url, ref="main")
        except Exception:
            # Fallback to template in openlabops
            repo_root = Path(__file__).resolve().parent.parent.parent
            remote_text = "version: '1.0.0'\nprofiles: {}\n"
            for fallback_rel in ("conf/backup_profiles.yml", "templates/configs/backup_profiles.yml.j2"):
                ops_cfg = repo_root / fallback_rel
                if ops_cfg.exists():
                    remote_text = ops_cfg.read_text(encoding="utf-8")
                    break

        try:
            target_path.parent.mkdir(parents=True, exist_ok=True)
            target_path.write_text(remote_text, encoding="utf-8")
            local_path = target_path
        except PermissionError:
            res = subprocess.run(["sudo", "-n", "mkdir", "-p", str(target_path.parent)], capture_output=True)
            if res.returncode == 0:
                p = subprocess.Popen(["sudo", "-n", "tee", str(target_path)], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
                p.communicate(remote_text.encode("utf-8"))
                curr_user = os.getenv("USER", "labadmin")
                subprocess.run(["sudo", "-n", "chown", "-R", f"{curr_user}:{curr_user}", str(target_path.parent)])
                subprocess.run(["sudo", "-n", "chmod", "664", str(target_path)])
                local_path = target_path
            else:
                local_path.parent.mkdir(parents=True, exist_ok=True)
                local_path.write_text(remote_text, encoding="utf-8")

        print(f"{C_GREEN}[✓] Successfully initialized {local_path}{C_RESET}")
        return

    if args.show:
        if not local_path.exists():
            print(f"{C_RED}Config file does not exist at {local_path}. Run --init first.{C_RESET}")
            sys.exit(1)
        print(f"{C_BOLD}=== {local_path} ==={C_RESET}")
        print(local_path.read_text(encoding="utf-8"))
        return

    if args.diff:
        if args.node:
            if not local_path.exists():
                print(f"{C_RED}Local profile not found at {local_path}. Run --init --node {args.node} first.{C_RESET}")
                sys.exit(1)
            local_text = local_path.read_text(encoding="utf-8")
            remote_text, _ = get_remote_file_info(args.gitea_url, remote_path, ref="main")
            remote_text = remote_text or ""
            diff_lines = list(difflib.unified_diff(
                remote_text.splitlines(keepends=True),
                local_text.splitlines(keepends=True),
                fromfile=f"remote:{remote_path}",
                tofile=f"local:{local_path.name}",
            ))
            if not diff_lines:
                print(f"{C_GREEN}[✓] {remote_path} matches remote HEAD.{C_RESET}")
            else:
                for line in diff_lines:
                    print(line, end="")
            return
        show_diff(local_path, args.gitea_url)
        return

    if args.reset:
        print(f"Resetting {local_path} from remote repository HEAD...")
        remote_text = fetch_remote_config(args.gitea_url, ref="master")
        local_path.write_text(remote_text, encoding="utf-8")
        print(f"{C_GREEN}[✓] Reset complete. Local config now matches remote HEAD.{C_RESET}")
        return

    if args.restore:
        print(f"Restoring {local_path} to previous version (HEAD~1)...")
        prev_text = fetch_remote_config(args.gitea_url, ref="HEAD~1")
        local_path.write_text(prev_text, encoding="utf-8")
        print(f"{C_GREEN}[✓] Restore complete. Local config rolled back to HEAD~1.{C_RESET}")
        return

    if args.update:
        if not local_path.exists():
            print(f"{C_RED}Config file {local_path} not found. Run --init first.{C_RESET}")
            sys.exit(1)
        content = local_path.read_text(encoding="utf-8")
        ok, msg = validate_yaml_lines(content)
        if not ok:
            print(f"{C_RED}[✗] Local YAML validation failed: {msg}{C_RESET}")
            sys.exit(1)
        print(f"  {C_GREEN}[✓] Local YAML validation passed.{C_RESET}")

        base_sha = load_base_sha(args.cluster, remote_path)
        print(f"  • Pushing local configuration changes to repository ({TARGET_REPO}/{remote_path})...")
        p_ok, p_msg = push_config_to_repo(content, args.message, args.gitea_url, remote_path=remote_path, expected_base_sha=base_sha)
        if p_ok:
            save_base_sha(args.cluster, remote_path, compute_git_blob_sha(content))
            print(f"  {C_GREEN}[✓] Configuration synced to repository: {p_msg}{C_RESET}")
            print(f"  {C_CYAN}[•] Node sync triggered: Playbooks dynamically ingest updated backup targets.{C_RESET}")
        else:
            print(f"  {C_RED}[✗] Push failed: {p_msg}{C_RESET}")
            sys.exit(1)
        return

    parser.print_help()

if __name__ == "__main__":
    main()
