# -*- coding: utf-8 -*-
"""
L1 叢集引導模組 (engine/ops/init.py)
收斂 initialize.py 特有之 Day-0 HTTP/Token 驗證與統一 Gitea 請求轉呼。
零 UI、零 ANSI、零 argparse [L1 邊界規範]。
詳細說明見 docs/code/ops-init.md。
"""

import json
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Optional, Tuple

from engine.ops.base import OPS_DIR, get_default_gitea_url


class GiteaResponse:
    """輕量相容回應物件，統一由 core.gitea_api.gitea_http_request 取得內容。"""

    def __init__(self, status: int, body: bytes):
        self.status = status
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def gitea_urlopen(
    req: urllib.request.Request,
    timeout: int = 5,
    ops_dir: Optional[Path] = None,
) -> GiteaResponse:
    """統一轉呼 core.gitea_api.gitea_http_request，避免散落直接 urlopen。"""
    lib_dir = str((ops_dir or OPS_DIR) / "tools" / "lib")
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    from core.gitea_api import gitea_http_request
    status, body = gitea_http_request(
        req.full_url,
        method=req.get_method(),
        headers=dict(req.header_items()),
        data=req.data,
        timeout=timeout,
    )
    return GiteaResponse(status, body)


def validate_github_token(token: str, ops_dir: Optional[Path] = None) -> Tuple[bool, str]:
    """驗證 GitHub PAT 有效性並取得登入身分（100% Python 標準庫）。"""
    if not token:
        return False, "Empty token"
    req = urllib.request.Request(
        "https://api.github.com/user",
        headers={
            "Authorization": f"Bearer {token}",
            "User-Agent": "OpenLabOps-Operations-Engine",
            "Accept": "application/vnd.github.v3+json",
        },
    )
    try:
        with gitea_urlopen(req, timeout=5, ops_dir=ops_dir) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return True, data.get("login", "unknown")
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}: {e.reason}"
    except Exception as e:
        return False, str(e)


def ensure_gitea_organization(
    base_url: str,
    auth_str: str,
    org_name: str,
    ops_dir: Optional[Path] = None,
) -> Tuple[bool, str]:
    """確保 Gitea 組織存在，若不存在則透過 REST API 建立（冪等安全）。"""
    check_req = urllib.request.Request(
        f"{base_url}/api/v1/orgs/{org_name}",
        headers={"Authorization": f"Basic {auth_str}", "User-Agent": "OpenLabOps-Init"},
    )
    try:
        with gitea_urlopen(check_req, timeout=5, ops_dir=ops_dir) as resp:
            if resp.status == 200:
                return True, "Already Exists"
    except urllib.error.HTTPError as e:
        if e.code != 404:
            return False, f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)

    payload = json.dumps({
        "username": org_name,
        "visibility": "public",
        "description": "OpenLabOps Private Cloud Infrastructure Organization",
        "repo_admin_change_team_access": True,
    }).encode("utf-8")
    create_req = urllib.request.Request(
        f"{base_url}/api/v1/orgs",
        data=payload,
        headers={
            "Authorization": f"Basic {auth_str}",
            "Content-Type": "application/json",
            "User-Agent": "OpenLabOps-Init",
        },
        method="POST",
    )
    try:
        with gitea_urlopen(create_req, timeout=5, ops_dir=ops_dir) as resp:
            if resp.status in (200, 201):
                return True, "Created"
    except urllib.error.HTTPError as e:
        if e.code == 409:
            return True, "Already Exists"
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)

    return False, "Failed to create organization"


def provision_github_secret_to_gitea(
    gitea_url: str,
    gitea_user: str,
    gitea_password: str,
    org_or_user: str,
    token: str,
    ops_dir: Optional[Path] = None,
) -> Tuple[bool, str]:
    """透過 Gitea REST API 將 GH_TOKEN 登記為組織或個人 Action Secret。"""
    import base64

    auth_str = base64.b64encode(f"{gitea_user}:{gitea_password}".encode("utf-8")).decode("ascii")
    payload = json.dumps({"data": token}).encode("utf-8")
    endpoints = [
        f"{gitea_url.rstrip('/')}/api/v1/orgs/{org_or_user}/actions/secrets/GH_TOKEN",
        f"{gitea_url.rstrip('/')}/api/v1/user/actions/secrets/GH_TOKEN",
    ]
    for ep in endpoints:
        req = urllib.request.Request(
            ep,
            data=payload,
            headers={
                "Authorization": f"Basic {auth_str}",
                "Content-Type": "application/json",
                "User-Agent": "OpenLabOps-Init",
            },
            method="PUT",
        )
        try:
            with gitea_urlopen(req, timeout=5, ops_dir=ops_dir) as resp:
                if resp.status in (200, 201, 204):
                    return True, ep
        except (urllib.error.URLError, OSError):
            continue
    return False, "Failed to connect to Gitea Actions Secrets API"


def detect_local_network_context() -> Tuple[str, str]:
    """純標準庫自動探測本機預設網段與 Gateway IP。"""
    import subprocess

    default_subnet = "192.168.1.0/24"
    default_gw = "192.168.1.1"
    try:
        res = subprocess.run(["ip", "route", "show", "default"], capture_output=True, text=True, timeout=2)
        if res.returncode == 0 and res.stdout.strip():
            parts = res.stdout.strip().split()
            if "via" in parts:
                gw_idx = parts.index("via") + 1
                if gw_idx < len(parts):
                    default_gw = parts[gw_idx]
            if "dev" in parts:
                dev_idx = parts.index("dev") + 1
                if dev_idx < len(parts):
                    dev_name = parts[dev_idx]
                    addr_res = subprocess.run(["ip", "-o", "-f", "inet", "addr", "show", dev_name], capture_output=True, text=True, timeout=2)
                    if addr_res.returncode == 0 and addr_res.stdout.strip():
                        for token in addr_res.stdout.split():
                            if "/" in token and not token.startswith("brd"):
                                ip_part, mask_part = token.split("/", 1)
                                octets = ip_part.split(".")
                                if len(octets) == 4 and mask_part == "24":
                                    default_subnet = f"{octets[0]}.{octets[1]}.{octets[2]}.0/24"
                                elif len(octets) == 4:
                                    default_subnet = token
                                break
    except (subprocess.SubprocessError, OSError):
        pass
    return default_subnet, default_gw


def run_environment_preflight_checks(
    cluster_config: dict,
    ops_dir: Optional[Path] = None,
) -> dict:
    """
    L1 環境前置檢查（零 UI / 零 ANSI），回傳結構化檢查結果 dict：
    - openssh: bool
    - docker_needed: bool, docker_host: str, docker_ok: bool|None
    - gitea_mode: "provision"|"existing", gitea_url: str, gitea_ok: bool|None
    - github_enabled: bool, github_owner: str
    """
    import shutil
    import subprocess

    has_ssh = shutil.which("ssh") is not None
    has_keygen = shutil.which("ssh-keygen") is not None

    d_host = cluster_config.get("docker_host", "localhost")
    needs_docker = bool(
        cluster_config.get("gitea_auto_provision")
        or cluster_config.get("with_gitea_runner")
        or cluster_config.get("with_agy_remote")
    )
    docker_ok: Optional[bool] = None
    docker_rc: Optional[int] = None
    if needs_docker:
        if d_host in ("localhost", "127.0.0.1"):
            if shutil.which("docker") is not None:
                try:
                    docker_ok = subprocess.run(["docker", "info"], capture_output=True).returncode == 0
                except (subprocess.SubprocessError, OSError):
                    docker_ok = False
            else:
                docker_ok = False
        else:
            d_user = cluster_config.get("docker_user", "root")
            d_port = str(cluster_config.get("docker_port", 22))
            res = subprocess.run(
                ["ssh", "-o", "StrictHostKeyChecking=accept-new", "-o", "ConnectTimeout=3",
                 "-p", d_port, f"{d_user}@{d_host}", "docker info || sudo docker info"],
                capture_output=True, text=True,
            )
            docker_rc = res.returncode
            docker_ok = res.returncode == 0

    g_url = cluster_config.get("gitea_url", get_default_gitea_url(ops_dir or OPS_DIR, with_port=True))
    gitea_mode = "provision" if cluster_config.get("gitea_auto_provision") else "existing"
    gitea_ok: Optional[bool] = None
    if gitea_mode == "existing":
        try:
            req = urllib.request.Request(f"{g_url.rstrip('/')}/api/v1/version", headers={"User-Agent": "lab-init"})
            with gitea_urlopen(req, timeout=3, ops_dir=ops_dir):
                gitea_ok = True
        except Exception:
            gitea_ok = False

    return {
        "openssh_ok": bool(has_ssh and has_keygen),
        "docker_needed": needs_docker,
        "docker_host": d_host,
        "docker_ok": docker_ok,
        "docker_rc": docker_rc,
        "gitea_mode": gitea_mode,
        "gitea_url": g_url,
        "gitea_ok": gitea_ok,
        "github_enabled": bool(cluster_config.get("github_enabled")),
        "github_owner": str(cluster_config.get("github_owner") or ""),
    }


def generate_ephemeral_key_pair(temp_dir: Optional[Path] = None) -> Tuple[Path, str]:
    """於臨時隔離目錄生成無密碼 Ed25519 引導金鑰對（零 UI / 零 ANSI，遵守 INV-02）。"""
    import atexit
    import shutil
    import subprocess

    target_dir = temp_dir or Path("/tmp/lab_bootstrap_keys")
    target_dir.mkdir(parents=True, mode=0o700, exist_ok=True)
    atexit.register(lambda: shutil.rmtree(str(target_dir), ignore_errors=True))
    temp_key = target_dir / "id_ed25519"
    temp_pub = target_dir / "id_ed25519.pub"

    if not temp_key.exists():
        subprocess.run(
            ["ssh-keygen", "-t", "ed25519", "-N", "", "-f", str(temp_key), "-C", "ephemeral-bootstrap@openlab"],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    return temp_key, temp_pub.read_text(encoding="utf-8").strip()
