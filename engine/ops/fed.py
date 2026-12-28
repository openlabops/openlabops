# -*- coding: utf-8 -*-
"""
L1 聯邦倉儲建置模組 (engine/ops/fed.py)
收斂 initialize.py 之 Gitea 組織/機器人 Token/MASTER_TOKEN/4-Repo 聯邦建置與基線推送邏輯。
零 UI、零 ANSI、零 argparse [L1 邊界規範]；訊息透過可選 `emit` callback 傳出。
詳細說明見 docs/code/ops-fed.md。
"""

import base64
import json
import logging
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable, Dict, Optional

from engine.ops.base import (
    OPS_DIR,
    get_default_cluster_name,
    get_default_gitea_host,
    get_default_gitea_url,
    get_default_operator_user,
    get_default_repo_prefix,
    get_nodes_dir,
    get_work_dir,
)
from engine.ops.init import ensure_gitea_organization, gitea_urlopen

FEDERATION_REPO_TYPES = ["operations", "workflows", "configs", "secrets"]


def _default_emit(emit: Optional[Callable[[str], None]], msg: str) -> None:
    if emit:
        emit(msg)


def _write_atomic_secret(secret_path: Path, secret_val: str) -> None:
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(secret_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        os.write(fd, (secret_val.strip() + "\n").encode("utf-8"))
    finally:
        os.close(fd)


def provision_gitea_ci_bot(
    base_url: str,
    auth_str: str,
    gitea_user: str,
    gitea_password: str,
    org_name: str,
    repo_prefix: str,
    *,
    ops_dir: Optional[Path] = None,
    tools_config_path: Optional[Path] = None,
    emit: Optional[Callable[[str], None]] = None,
):
    """
    透過 Gitea REST API 自動簽發具備 Write 權限之自動化 Token，並加入組織與團隊。
    落地至 /usr/local/bin/{repo_prefix}/.gitea_token (0600)。
    """
    base = ops_dir or OPS_DIR
    bot_user = "ci-bot"
    parsed_g_host = urllib.parse.urlparse(base_url).hostname or "openlab.local"
    bot_email = f"ci-bot@{parsed_g_host}"
    bot_password = f"ci_bot_{secrets.token_hex(16)}"

    # 解析真實 username（保留 API 探測確認）
    try:
        user_req = urllib.request.Request(
            f"{base_url}/api/v1/user",
            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
        )
        with gitea_urlopen(user_req, timeout=5, ops_dir=base) as resp:
            if resp.status == 200:
                json.loads(resp.read().decode("utf-8"))
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 86, _exc)

    # 1. 建立或確認 ci-bot 使用者
    create_user_payload = json.dumps({
        "source_id": 0,
        "login_name": bot_user,
        "username": bot_user,
        "email": bot_email,
        "password": bot_password,
        "must_change_password": False,
        "visibility": "private",
    }).encode("utf-8")

    user_req = urllib.request.Request(
        f"{base_url}/api/v1/admin/users",
        data=create_user_payload,
        headers={
            "Authorization": f"Basic {auth_str}",
            "Content-Type": "application/json",
            "User-Agent": "OpenLabOps-Init",
        },
        method="POST",
    )
    try:
        with gitea_urlopen(user_req, timeout=5, ops_dir=base):
            pass
    except urllib.error.HTTPError as e:
        if e.code == 409:
            try:
                patch_payload = json.dumps({"password": bot_password, "login_name": bot_user, "source_id": 0}).encode("utf-8")
                patch_req = urllib.request.Request(
                    f"{base_url}/api/v1/admin/users/{bot_user}",
                    data=patch_payload,
                    headers={
                        "Authorization": f"Basic {auth_str}",
                        "Content-Type": "application/json",
                        "User-Agent": "OpenLabOps-Init",
                    },
                    method="PATCH",
                )
                with gitea_urlopen(patch_req, timeout=5, ops_dir=base):
                    pass
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 129, _exc)
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 131, _exc)

    # 2. 加入組織並自 Owners 移除
    try:
        org_member_req = urllib.request.Request(
            f"{base_url}/api/v1/orgs/{org_name}/members/{bot_user}",
            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
            method="PUT",
        )
        with gitea_urlopen(org_member_req, timeout=5, ops_dir=base):
            pass
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 143, _exc)

    try:
        teams_req = urllib.request.Request(
            f"{base_url}/api/v1/orgs/{org_name}/teams",
            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
        )
        with gitea_urlopen(teams_req, timeout=5, ops_dir=base) as t_resp:
            if t_resp.status == 200:
                teams = json.loads(t_resp.read().decode("utf-8"))
                for tm in teams:
                    if tm.get("name") in ("Owners", "owners"):
                        owners_id = tm.get("id")
                        del_owner_req = urllib.request.Request(
                            f"{base_url}/api/v1/teams/{owners_id}/members/{bot_user}",
                            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
                            method="DELETE",
                        )
                        try:
                            with gitea_urlopen(del_owner_req, timeout=5, ops_dir=base):
                                pass
                        except Exception as _exc:
                            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 165, _exc)
                        break
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 168, _exc)

    bot_team_id = None
    try:
        teams_req = urllib.request.Request(
            f"{base_url}/api/v1/orgs/{org_name}/teams",
            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
        )
        with gitea_urlopen(teams_req, timeout=5, ops_dir=base) as t_resp:
            if t_resp.status == 200:
                teams = json.loads(t_resp.read().decode("utf-8"))
                for tm in teams:
                    if tm.get("name") in ("CI-Dispatchers", "ci-dispatchers"):
                        bot_team_id = tm.get("id")
                        break

        if not bot_team_id:
            create_team_payload = json.dumps({
                "name": "CI-Dispatchers",
                "description": "Automated workflow dispatchers (Isolated strictly to workflows repository)",
                "permission": "write",
                "can_create_org_repo": False,
                "includes_all_repositories": False,
            }).encode("utf-8")
            create_team_req = urllib.request.Request(
                f"{base_url}/api/v1/orgs/{org_name}/teams",
                data=create_team_payload,
                headers={"Authorization": f"Basic {auth_str}", "Content-Type": "application/json", "User-Agent": "OpenLabOps-Init"},
                method="POST",
            )
            with gitea_urlopen(create_team_req, timeout=5, ops_dir=base) as ct_resp:
                if ct_resp.status in (200, 201):
                    bot_team_id = json.loads(ct_resp.read().decode("utf-8")).get("id")

        if bot_team_id:
            workflows_repo = f"{repo_prefix}-workflows"
            add_repo_req = urllib.request.Request(
                f"{base_url}/api/v1/teams/{bot_team_id}/repos/{org_name}/{workflows_repo}",
                headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
                method="PUT",
            )
            try:
                with gitea_urlopen(add_repo_req, timeout=5, ops_dir=base):
                    pass
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 213, _exc)

            add_team_req = urllib.request.Request(
                f"{base_url}/api/v1/teams/{bot_team_id}/members/{bot_user}",
                headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
                method="PUT",
            )
            with gitea_urlopen(add_team_req, timeout=5, ops_dir=base):
                pass
    except Exception as exc:
        logging.getLogger(__name__).debug("Failed adding %s to team %s: %s", bot_user, team_id, exc)

    # 3. 簽發 ci-bot 專用受限 Token（最小權限：Gitea Actions dispatch 需 write:repository，讀取組織團隊需 read:organization）
    token_name = f"{repo_prefix}-ci-token-{int(time.time())}"
    token_payload = json.dumps({"name": token_name, "scopes": ["write:repository", "read:organization"]}).encode("utf-8")

    ci_token = ""
    admin_token_req = urllib.request.Request(
        f"{base_url}/api/v1/admin/users/{bot_user}/tokens",
        data=token_payload,
        headers={
            "Authorization": f"Basic {auth_str}",
            "Content-Type": "application/json",
            "User-Agent": "OpenLabOps-Init",
        },
        method="POST",
    )
    try:
        with gitea_urlopen(admin_token_req, timeout=5, ops_dir=base) as resp:
            if resp.status in (200, 201):
                data = json.loads(resp.read().decode("utf-8"))
                ci_token = data.get("sha1", data.get("token", ""))
    except Exception as exc:
        logging.getLogger(__name__).debug("Admin token minting for %s failed, falling back to user auth: %s", bot_user, exc)

    if not ci_token:
        bot_auth = base64.b64encode(f"{bot_user}:{bot_password}".encode("utf-8")).decode("ascii")
        bot_token_req = urllib.request.Request(
            f"{base_url}/api/v1/users/{bot_user}/tokens",
            data=token_payload,
            headers={
                "Authorization": f"Basic {bot_auth}",
                "Content-Type": "application/json",
                "User-Agent": "OpenLabOps-Init",
            },
            method="POST",
        )
        try:
            with gitea_urlopen(bot_token_req, timeout=5, ops_dir=base) as resp:
                if resp.status in (200, 201):
                    data = json.loads(resp.read().decode("utf-8"))
                    ci_token = data.get("sha1", data.get("token", ""))
        except Exception as exc:
            logging.getLogger(__name__).warning("User token minting for %s failed: %s", bot_user, exc)

    # 4. 自動寫入本機 Token 檔案 (0600, atomic os.open)
    if ci_token:
        sys_token_file = Path(f"/usr/local/bin/{repo_prefix}/.gitea_token")
        try:
            _write_atomic_secret(sys_token_file, ci_token)
        except Exception:
            try:
                import pwd
                cur_user = pwd.getpwuid(os.getuid()).pw_name
                subprocess.run(["sudo", "mkdir", "-p", str(sys_token_file.parent)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                subprocess.run(
                    ["sudo", "install", "-m", "0600", "-o", cur_user, "/dev/null", str(sys_token_file)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                fd = os.open(str(sys_token_file), os.O_WRONLY | os.O_TRUNC, 0o600)
                with os.fdopen(fd, "w", encoding="utf-8") as fh:
                    fh.write(ci_token.strip() + "\n")
            except Exception as e:
                _default_emit(emit, f"    [!] Warning: Could not write {sys_token_file}: {e}")

        for u_path in [Path.home() / ".gitea_url", Path(f"/usr/local/bin/{repo_prefix}/.gitea_url")]:
            try:
                u_path.parent.mkdir(parents=True, exist_ok=True)
                u_path.write_text(base_url.strip() + "\n", encoding="utf-8")
                u_path.chmod(0o644)
            except OSError as exc:
                logging.getLogger(__name__).debug("Could not write Gitea URL file %s: %s", u_path, exc)

        tools_cfg = tools_config_path
        if tools_cfg and tools_cfg.exists():
            try:
                cfg_data = json.loads(tools_cfg.read_text(encoding="utf-8"))
                g_cfg = cfg_data.setdefault("gitea", {})
                g_cfg["url"] = base_url.strip()
                g_cfg["owner"] = org_name
                g_repos = g_cfg.setdefault("repos", {})
                g_repos["workflows"] = f"{repo_prefix}-workflows"
                g_repos["configs"] = f"{repo_prefix}-configs"
                g_repos["secrets"] = f"{repo_prefix}-secrets"
                tools_cfg.write_text(json.dumps(cfg_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            except (OSError, ValueError) as exc:
                logging.getLogger(__name__).warning("Could not update tools config %s: %s", tools_cfg, exc)

        return True, ci_token

    return False, "Failed to provision token"


def provision_gitea_master_token(
    base_url: str,
    auth_str: str,
    gitea_user: str,
    org_name: str,
    repo_prefix: str,
    *,
    ops_dir: Optional[Path] = None,
):
    """
    為 Gitea 管理員帳號簽發最高權限 MASTER_TOKEN，並登記至組織層級 Actions Secrets。
    嚴禁落地本機。
    """
    base = ops_dir or OPS_DIR
    actual_username = gitea_user
    try:
        user_req = urllib.request.Request(
            f"{base_url}/api/v1/user",
            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
        )
        with gitea_urlopen(user_req, timeout=5, ops_dir=base) as resp:
            if resp.status == 200:
                u_data = json.loads(resp.read().decode("utf-8"))
                actual_username = u_data.get("username", u_data.get("login", gitea_user))
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 343, _exc)

    token_name = f"{repo_prefix}-master-token-{int(time.time())}"
    token_payload = json.dumps({"name": token_name, "scopes": ["all"]}).encode("utf-8")

    master_token = ""
    req = urllib.request.Request(
        f"{base_url}/api/v1/users/{actual_username}/tokens",
        data=token_payload,
        headers={
            "Authorization": f"Basic {auth_str}",
            "Content-Type": "application/json",
            "User-Agent": "OpenLabOps-Init",
        },
        method="POST",
    )
    try:
        with gitea_urlopen(req, timeout=5, ops_dir=base) as resp:
            if resp.status in (200, 201):
                data = json.loads(resp.read().decode("utf-8"))
                master_token = data.get("sha1", data.get("token", ""))
    except Exception as e:
        return False, str(e)

    if master_token:
        secret_payload = json.dumps({"data": master_token}).encode("utf-8")
        secret_req = urllib.request.Request(
            f"{base_url}/api/v1/orgs/{org_name}/actions/secrets/MASTER_TOKEN",
            data=secret_payload,
            headers={
                "Authorization": f"Basic {auth_str}",
                "Content-Type": "application/json",
                "User-Agent": "OpenLabOps-Init",
            },
            method="PUT",
        )
        try:
            with gitea_urlopen(secret_req, timeout=5, ops_dir=base):
                pass
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 383, _exc)

        parsed_b = urllib.parse.urlparse(base_url)
        ghost = parsed_b.netloc or parsed_b.hostname or get_default_gitea_host(base)

        for var_k, var_v in [("GITEA_HOST", ghost), ("ORG_NAME", org_name)]:
            s_req = urllib.request.Request(
                f"{base_url}/api/v1/orgs/{org_name}/actions/secrets/{var_k}",
                data=json.dumps({"data": var_v}).encode("utf-8"),
                headers={"Authorization": f"Basic {auth_str}", "Content-Type": "application/json", "User-Agent": "OpenLabOps-Init"},
                method="PUT",
            )
            try:
                with gitea_urlopen(s_req, timeout=5, ops_dir=base):
                    pass
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 399, _exc)
            var_req = urllib.request.Request(
                f"{base_url}/api/v1/orgs/{org_name}/actions/variables/{var_k}",
                data=json.dumps({"value": var_v}).encode("utf-8"),
                headers={"Authorization": f"Basic {auth_str}", "Content-Type": "application/json", "User-Agent": "OpenLabOps-Init"},
                method="PUT",
            )
            try:
                with gitea_urlopen(var_req, timeout=5, ops_dir=base):
                    pass
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 410, _exc)

        return True, "MASTER_TOKEN registered"

    return False, "Failed to generate master token"


def provision_gitea_federation_repos(
    gitea_url: str,
    gitea_user: str,
    gitea_password: str,
    org_name: str,
    repo_prefix: str,
    *,
    ops_dir: Optional[Path] = None,
    tools_config_path: Optional[Path] = None,
    emit: Optional[Callable[[str], None]] = None,
):
    """
    透過 Gitea REST API 在指定組織下自動建立 4 大下游聯邦倉庫，並配置 ci-bot / MASTER_TOKEN / Actions Variables。
    回傳結構化 dict（含 created_repos、bot_ok、bot_token、master_ok、master_msg、org_msg）。
    """
    base = ops_dir or OPS_DIR
    auth_str = base64.b64encode(f"{gitea_user}:{gitea_password}".encode("utf-8")).decode("ascii")
    base_url = gitea_url.rstrip("/")
    created_repos = []

    _, org_msg = ensure_gitea_organization(base_url, auth_str, org_name, ops_dir=base)
    _default_emit(emit, f"  • Ensuring Gitea Organization '{org_name}'... [{org_msg}]")

    for r_type in FEDERATION_REPO_TYPES:
        repo_name = f"{repo_prefix}-{r_type}"
        payload = json.dumps({
            "name": repo_name,
            "private": True,
            "description": f"OpenLabOps Federation Component: {r_type.upper()}",
            "auto_init": False,
        }).encode("utf-8")

        req = urllib.request.Request(
            f"{base_url}/api/v1/orgs/{org_name}/repos",
            data=payload,
            headers={
                "Authorization": f"Basic {auth_str}",
                "Content-Type": "application/json",
                "User-Agent": "OpenLabOps-Init",
            },
            method="POST",
        )
        repo_status = None
        try:
            with gitea_urlopen(req, timeout=5, ops_dir=base) as resp:
                if resp.status in (200, 201):
                    repo_status = f"{org_name}/{repo_name} (Created)"
        except urllib.error.HTTPError as e:
            if e.code == 409:
                repo_status = f"{org_name}/{repo_name} (Already Exists)"
            else:
                repo_status = f"{org_name}/{repo_name} (HTTP {e.code})"
        except Exception as e:
            repo_status = f"{org_name}/{repo_name} (Error: {e})"

        created_repos.append(repo_status or f"{org_name}/{repo_name} (Pending)")

    bot_ok, bot_token = provision_gitea_ci_bot(
        base_url, auth_str, gitea_user, gitea_password, org_name, repo_prefix,
        ops_dir=base, tools_config_path=tools_config_path, emit=emit,
    )
    master_ok, master_msg = provision_gitea_master_token(
        base_url, auth_str, gitea_user, org_name, repo_prefix, ops_dir=base,
    )

    gitea_host_val = base_url.replace("http://", "").replace("https://", "").rstrip("/")
    for var_name, var_val in [("GIT_HOST", gitea_host_val), ("ORG_NAME", org_name)]:
        var_url = f"{base_url}/api/v1/orgs/{org_name}/actions/variables/{var_name}"
        var_payload = json.dumps({"name": var_name, "value": var_val}).encode("utf-8")
        for method in ("PUT", "POST"):
            try:
                vreq = urllib.request.Request(
                    var_url,
                    data=var_payload,
                    headers={
                        "Authorization": f"Basic {auth_str}",
                        "Content-Type": "application/json",
                        "User-Agent": "OpenLabOps-Init",
                    },
                    method=method,
                )
                with gitea_urlopen(vreq, timeout=5, ops_dir=base) as resp:
                    if resp.status in (200, 201, 204):
                        break
            except urllib.error.HTTPError as he:
                if he.code in (400, 404, 409) and method == "PUT":
                    continue
                break
            except Exception:
                break

    return {
        "org_msg": org_msg,
        "created_repos": created_repos,
        "bot_ok": bot_ok,
        "bot_token": bot_token if bot_ok else None,
        "bot_msg": bot_token,
        "master_ok": master_ok,
        "master_msg": master_msg,
    }


def push_federation_baselines_to_gitea(
    cluster_config: dict,
    org_name: str,
    repo_prefix: str,
    *,
    ops_dir: Optional[Path] = None,
    emit: Optional[Callable[[str], None]] = None,
) -> list:
    """透過本機 OpenSSH / HTTP 將各聯邦組件之正式基線 Git Push 至 Gitea 組織倉庫。"""
    base = ops_dir or OPS_DIR
    gitea_url = cluster_config.get("gitea_url", get_default_gitea_url(base))
    parsed_host = urllib.parse.urlparse(gitea_url).hostname or get_default_gitea_host(base)
    gitea_host = cluster_config.get("gitea_host", parsed_host)
    gitea_ssh_port = str(cluster_config.get("gitea_ssh_port", 22))

    _default_emit(emit, f"\n  • Pushing Initial Federation Baselines directly to Gitea ({org_name}/{repo_prefix}-*)...")

    components = {
        "operations": [
            ("ansible", "ansible"),
            ("tools", "tools"),
            ("bin", "bin"),
            ("engine", "engine"),
            ("schema", "schema"),
            ("conf", "conf"),
            ("lang", "lang"),
        ],
        "workflows": [
            ("workflows/.gitea", ".gitea"),
        ],
        "configs": [],
        "secrets": [],
    }

    results = []
    for c_name, mappings in components.items():
        remote_repo = f"{repo_prefix}-{c_name}"
        if gitea_ssh_port != "22":
            remote_url = f"ssh://git@{gitea_host}:{gitea_ssh_port}/{org_name}/{remote_repo}.git"
        else:
            remote_url = f"git@{gitea_host}:{org_name}/{remote_repo}.git"

        parsed_u = urllib.parse.urlparse(gitea_url)
        if cluster_config.get("gitea_user") and cluster_config.get("gitea_password"):
            user = cluster_config["gitea_user"]
            pw = cluster_config["gitea_password"]
            auth_http_url = f"{parsed_u.scheme}://{user}:{pw}@{parsed_u.netloc}/{org_name}/{remote_repo}.git"
        else:
            auth_http_url = f"{gitea_url.rstrip('/')}/{org_name}/{remote_repo}.git"

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            for src_rel, dest_rel in mappings:
                src_path = base / src_rel
                dest_path = tmp_path / dest_rel
                if src_path.exists():
                    if src_path.is_dir():
                        shutil.copytree(src_path, dest_path, dirs_exist_ok=True, ignore_dangling_symlinks=True)
                    else:
                        dest_path.parent.mkdir(parents=True, exist_ok=True)
                        shutil.copy2(src_path, dest_path)

            readme = tmp_path / "README.md"
            if not readme.exists():
                readme.write_text(
                    f"# {cluster_config.get('cluster_name', 'OpenLabOps')} Federation: {c_name.upper()}\n\n"
                    f"Production federation component managed by OpenLabOps Master Operations Hub.\n",
                    encoding="utf-8",
                )

            try:
                subprocess.run(["git", "init", "-b", "main"], cwd=tmp_dir, capture_output=True, check=True)
                admin_u = cluster_config.get("admin_user", "admin")
                domain_h = cluster_config.get("domain", "local")
                c_display = cluster_config.get("cluster_name", "OpenLab")
                subprocess.run(["git", "config", "user.name", f"{c_display} Master"], cwd=tmp_dir, capture_output=True, check=True)
                subprocess.run(["git", "config", "user.email", f"{admin_u}@{domain_h}.local"], cwd=tmp_dir, capture_output=True, check=True)
                subprocess.run(["git", "add", "."], cwd=tmp_dir, capture_output=True, check=True)
                subprocess.run(["git", "commit", "-m", f"chore(federation): initialize {remote_repo} production baseline"], cwd=tmp_dir, capture_output=True, check=True)

                p_res = subprocess.run(["git", "push", remote_url, "main:main", "--force"], cwd=tmp_dir, capture_output=True, text=True, timeout=20)
                if p_res.returncode != 0:
                    p_res = subprocess.run(["git", "push", auth_http_url, "main:main", "--force"], cwd=tmp_dir, capture_output=True, text=True, timeout=20)
                if p_res.returncode == 0:
                    _default_emit(emit, f"    [✓] Baseline Pushed -> {org_name}/{remote_repo} (main)")
                    results.append({"repo": f"{org_name}/{remote_repo}", "ok": True, "msg": "pushed"})
                else:
                    msg = p_res.stderr.strip()
                    _default_emit(emit, f"    [!] Push to {remote_repo} note: {msg}")
                    results.append({"repo": f"{org_name}/{remote_repo}", "ok": False, "msg": msg})
            except Exception as e:
                _default_emit(emit, f"    [!] Push to {remote_repo} failed: {e}")
                results.append({"repo": f"{org_name}/{remote_repo}", "ok": False, "msg": str(e)})

    return results


def push_fresh_configs_and_secrets_to_gitea(
    cluster_config: dict,
    org_name: str,
    repo_prefix: Optional[str] = None,
    *,
    ops_dir: Optional[Path] = None,
    emit: Optional[Callable[[str], None]] = None,
) -> list:
    """Day-0 初次執行後，將探測產生的全新 node-information 與 secrets 推送到 Gitea。"""
    base = ops_dir or OPS_DIR
    repo_prefix = repo_prefix or get_default_repo_prefix(base)
    gitea_url = cluster_config.get("gitea_url", get_default_gitea_url(base, with_port=True))
    parsed_u = urllib.parse.urlparse(gitea_url)
    gitea_host = parsed_u.hostname or get_default_gitea_host(base)
    gitea_ssh_port = str(cluster_config.get("gitea_ssh_port", "22"))
    cluster_name = cluster_config.get("cluster_name", get_default_cluster_name(base))

    compiled_tmp_obj = tempfile.TemporaryDirectory()
    compiled_base = Path(compiled_tmp_obj.name)
    wd = get_work_dir()
    manifest_cand = (wd / "conf" / f"{repo_prefix}.manifest.yml") if wd else (base / "conf" / f"{repo_prefix}.manifest.yml")
    if not manifest_cand.exists():
        manifest_cand = base / "conf" / f"{repo_prefix}.manifest.yml"
    if not manifest_cand.exists():
        manifest_cand = base / "conf" / "openlab.manifest.yml"
    if manifest_cand.exists() and (base / "engine" / "compiler.py").exists():
        subprocess.run(
            [
                sys.executable, str(base / "engine" / "compiler.py"),
                "--manifest", str(manifest_cand),
                "--apply", "--create-dest-dirs",
                "--base-dir", str(compiled_base),
                "--dest-prefix", f"{repo_prefix}-",
            ],
            cwd=str(base),
            capture_output=True,
            text=True,
        )

    results = []
    for c_name in ["configs", "secrets"]:
        remote_repo = f"{repo_prefix}-{c_name}"
        if gitea_ssh_port != "22":
            remote_url = f"ssh://git@{gitea_host}:{gitea_ssh_port}/{org_name}/{remote_repo}.git"
        else:
            remote_url = f"git@{gitea_host}:{org_name}/{remote_repo}.git"

        if cluster_config.get("gitea_user") and cluster_config.get("gitea_password"):
            user = cluster_config["gitea_user"]
            pw = cluster_config["gitea_password"]
            auth_http_url = f"{parsed_u.scheme}://{user}:{pw}@{parsed_u.netloc}/{org_name}/{remote_repo}.git"
        else:
            auth_http_url = f"{gitea_url.rstrip('/')}/{org_name}/{remote_repo}.git"

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_path = Path(tmp_dir)

            if c_name == "configs":
                (tmp_path / "README.md").write_text(
                    f"# {cluster_name} Sensory Ground Truth & Configuration CMDB\n\n"
                    f"Live audited node telemetry facts and declarative configuration baseline.\n"
                    f"Generated on-the-fly by {cluster_name} Master Operations Engine.\n",
                    encoding="utf-8",
                )

                node_info_dir = tmp_path / "node-information"
                node_info_dir.mkdir(parents=True, exist_ok=True)
                nodes_dir = get_nodes_dir(base)
                if nodes_dir.exists():
                    for nf in sorted(nodes_dir.glob("*.json")):
                        if nf.name in ("current.json", "archive") or nf.name.startswith("."):
                            continue
                        hname = nf.stem[5:] if nf.stem.startswith("node_") else nf.stem
                        shutil.copy2(nf, node_info_dir / f"node_{hname}.json")

                conf_dest = tmp_path / "conf"
                conf_dest.mkdir(parents=True, exist_ok=True)
                if (base / "conf").exists():
                    for f in (base / "conf").iterdir():
                        if f.is_file() and f.suffix in (".yml", ".yaml", ".json"):
                            shutil.copy2(f, conf_dest / f.name)
                if wd and (wd / "conf").exists():
                    for f in (wd / "conf").iterdir():
                        if f.is_file() and f.suffix in (".yml", ".yaml", ".json"):
                            shutil.copy2(f, conf_dest / f.name)

                if (base / "schema").exists():
                    shutil.copytree(base / "schema", tmp_path / "schema", dirs_exist_ok=True)

                if (base / "AGENTS.md").exists():
                    shutil.copy2(base / "AGENTS.md", tmp_path / "AGENTS.md")

                compiled_cfg_dir = compiled_base / f"{repo_prefix}-configs"
                if compiled_cfg_dir.exists():
                    for sub in ("ssh-config", "conf"):
                        if (compiled_cfg_dir / sub).exists():
                            shutil.copytree(compiled_cfg_dir / sub, tmp_path / sub, dirs_exist_ok=True)

                commit_msg = "feat(cmdb): push freshly discovered node telemetry facts (v1)"
            else:
                (tmp_path / "README.md").write_text(
                    f"# {cluster_name} Secrets & SSH Key Store\n\n"
                    f"Zero-Trust SSH managed keys (private keys *.key and public keys *.pub) and endpoint access configurations.\n"
                    f"Centralized key vault for Ansible automation and cluster node management.\n",
                    encoding="utf-8",
                )

                ssh_key_dir = tmp_path / "ssh-key"
                ssh_key_dir.mkdir(parents=True, exist_ok=True)
                ssh_dir = Path.home() / ".ssh"
                allowed_priv_keys = {
                    f"{cluster_config.get('ansible_user', 'ansible')}.key",
                    cluster_config.get("keys", {}).get("ansible", ""),
                    cluster_config.get("keys", {}).get("user", ""),
                    cluster_config.get("keys", {}).get("git", ""),
                    "ansible.key", "id_user.key", "git.key", "ansible.key",
                    "ansible.key", "id_user.key", "git.key",
                }
                if ssh_dir.exists():
                    for kf in sorted(list(ssh_dir.glob("*.key")) + list(ssh_dir.glob("*.pub"))):
                        if kf.suffix == ".key" and kf.name not in allowed_priv_keys:
                            continue
                        shutil.copy2(kf, ssh_key_dir / kf.name)

                ssh_cfg_dir = tmp_path / "ssh-config"
                ssh_cfg_dir.mkdir(parents=True, exist_ok=True)
                candidate_configs = [
                    compiled_base / f"{repo_prefix}-secrets" / "ssh-config" / "config",
                    compiled_base / f"{repo_prefix}-configs" / "ssh-config" / "openlab" / "config",
                    compiled_base / f"{repo_prefix}-configs" / "ssh-config" / "config",
                    base.parent / f"{repo_prefix}-secrets" / "ssh-config" / "config",
                    base.parent / f"{repo_prefix}-configs" / "ssh-config" / "openlab" / "config",
                    base.parent / f"{repo_prefix}-configs" / "ssh-config" / "config",
                ]
                for cc in candidate_configs:
                    if cc.exists():
                        shutil.copy2(cc, ssh_cfg_dir / "config")
                        break

                if (base / "docs" / "security").exists():
                    shutil.copytree(base / "docs" / "security", tmp_path / "docs" / "security", dirs_exist_ok=True)

                commit_msg = "feat(secrets): push initial public keys and ssh config (v1)"

            try:
                subprocess.run(["git", "init", "-b", "main"], cwd=tmp_dir, capture_output=True, check=True)
                admin_u = cluster_config.get("admin_user", "admin")
                domain_h = cluster_config.get("domain", "local")
                c_display = cluster_config.get("cluster_name", "OpenLab")
                subprocess.run(["git", "config", "user.name", f"{c_display} Master"], cwd=tmp_dir, capture_output=True, check=True)
                subprocess.run(["git", "config", "user.email", f"{admin_u}@{domain_h}.local"], cwd=tmp_dir, capture_output=True, check=True)
                subprocess.run(["git", "add", "."], cwd=tmp_dir, capture_output=True, check=True)
                subprocess.run(["git", "commit", "-m", commit_msg], cwd=tmp_dir, capture_output=True, check=True)

                p_res = subprocess.run(["git", "push", remote_url, "main:main", "--force"], cwd=tmp_dir, capture_output=True, text=True, timeout=20)
                if p_res.returncode != 0:
                    p_res = subprocess.run(["git", "push", auth_http_url, "main:main", "--force"], cwd=tmp_dir, capture_output=True, text=True, timeout=20)
                if p_res.returncode == 0:
                    _default_emit(emit, f"    [✓] Fresh State Pushed -> {org_name}/{remote_repo} (main)")
                    results.append({"repo": f"{org_name}/{remote_repo}", "ok": True, "msg": "pushed"})
                else:
                    msg = p_res.stderr.strip()
                    _default_emit(emit, f"    [!] Push to {remote_repo} note: {msg}")
                    results.append({"repo": f"{org_name}/{remote_repo}", "ok": False, "msg": msg})
            except Exception as e:
                _default_emit(emit, f"    [!] Push to {remote_repo} failed: {e}")
                results.append({"repo": f"{org_name}/{remote_repo}", "ok": False, "msg": str(e)})

    compiled_tmp_obj.cleanup()
    return results


def fetch_gitea_runner_token(
    cluster_config: Dict[str, Any],
    ops_dir: Optional[Path] = None,
) -> str:
    """
    透過 Gitea Admin / Org API 自動取得 Runner Registration Token（純 L1，零 ANSI）。
    若無法取得則回傳空字串。
    """
    base = ops_dir or OPS_DIR
    g_url = cluster_config.get("gitea_url", get_default_gitea_url(base, with_port=True)).rstrip("/")
    u = cluster_config.get("gitea_user", get_default_operator_user(base))
    p = cluster_config.get("gitea_password", "labtest123")
    auth_str = base64.b64encode(f"{u}:{p}".encode("utf-8")).decode("ascii")
    endpoints = [
        f"{g_url}/api/v1/admin/runners/registration-token",
        f"{g_url}/api/v1/orgs/{cluster_config.get('org', 'OpenLabOps')}/runners/registration-token",
    ]
    for ep in endpoints:
        t_req = urllib.request.Request(
            ep,
            headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
        )
        try:
            with gitea_urlopen(t_req, timeout=4, ops_dir=base) as t_resp:
                if t_resp.status in (200, 201):
                    t_data = json.loads(t_resp.read().decode("utf-8"))
                    token = t_data.get("token", "")
                    if token:
                        return str(token)
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "engine/ops/fed.py", 819, _exc)
    return ""
