# -*- coding: utf-8 -*-
"""
L1 站點清單匯出與容器服務部署模組 (engine/ops/deploy.py)
從 engine/initialize.py 抽離，零 ANSI 色彩與零直接終端排版。
"""

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Tuple

from engine.ops.base import (
    OPS_DIR,
    get_default_cluster_domain,
    get_default_cluster_name,
    get_default_gitea_host,
    get_default_gitea_url,
    get_default_operator_user,
    get_default_repo_prefix,
    get_default_target_user,
    get_inventory_dir,
    get_work_dir,
)


def export_site_manifest(
    cluster_config: Dict[str, Any],
    output_path: Optional[Any] = None,
    ops_dir: Optional[Path] = None,
    work_dir: Optional[Path] = None,
    callback: Optional[Callable[[str, str], None]] = None,
) -> Optional[Path]:
    """
    Archinstall-Style Persistent Declaration Export [INV-03].
    Serializes session parameters into a declarative site YAML manifest.
    callback(level, message) 用於通知呼叫端結果，本函式零 ANSI。
    """
    base = ops_dir or OPS_DIR
    wd = work_dir if work_dir is not None else get_work_dir()
    repo_prefix = cluster_config.get("repo_prefix", get_default_repo_prefix(base))
    if output_path:
        out_file = Path(output_path)
    elif wd:
        out_file = wd / "conf" / f"{repo_prefix}.manifest.yml"
    else:
        out_file = base / "conf" / f"{repo_prefix}.manifest.yml"

    cur_lang = cluster_config.get("lang", "en_US" if "openlab" in base.name.lower() else "zh_TW")
    cur_loc = cluster_config.get("locale", f"{cur_lang}.UTF-8")
    c_name = cluster_config.get("cluster_name", get_default_cluster_name(base))
    domain = cluster_config.get("domain", get_default_cluster_domain(base))
    admin_u = cluster_config.get("admin_user", get_default_operator_user(base))
    ansible_u = cluster_config.get("ansible_user", get_default_target_user(base))

    g_url = cluster_config.get("gitea_url", get_default_gitea_url(base))
    g_org = cluster_config.get("org", c_name)

    g_host = get_default_gitea_host(base)
    g_port = 80
    if "://" in g_url:
        u_body = g_url.split("://", 1)[1].rstrip("/")
        if ":" in u_body:
            g_host, p_str = u_body.split(":", 1)
            try:
                g_port = int(p_str)
            except ValueError:
                g_port = 80
        else:
            g_host = u_body
            g_port = 443 if g_url.startswith("https") else 80

    tz = "UTC" if cur_lang == "zh_TW" else ("Asia/Cloud-Region-2" if cur_lang == "ja_JP" else "UTC")

    is_openlab = (
        "openlab" in repo_prefix.lower()
        or "openlab" in c_name.lower()
        or ansible_u == "ansible"
        or "openlab" in base.name.lower()
    )
    if is_openlab:
        ans_key = f"{ansible_u}.key"
        usr_key = "id_user.key"
        git_key = "git.key"
        gitea_ip = g_host if g_host.replace(".", "").isdigit() else "192.168.1.90"
    else:
        ans_key = "ansible.key"
        usr_key = "id_user.key"
        git_key = "git.key"
        gitea_ip = g_host if g_host.replace(".", "").isdigit() else "192.168.1.90"

    yaml_lines = [
        "# ==============================================================================",
        f"# {c_name} Site Configuration Manifest (conf/{repo_prefix}.manifest.yml)",
        "# USER-EDITABLE CLUSTER TOPOLOGY & SITE DECLARATION (Archinstall-Style Export)",
        "# Framework schema & repository definitions are governed by conf/core.manifest.yml.",
        "# ==============================================================================",
        "",
        "# 1. 叢集身份與環境宣告",
        "cluster:",
        f'  name: "{c_name}"',
        f'  domain: "{domain}"',
        f'  admin_user: "{admin_u}"',
        f'  ansible_user: "{ansible_u}"',
        f'  timezone: "{tz}"',
        f'  locale: "{cur_loc}"',
        f'  lang: "{cur_lang}"',
        "",
        "# 2. 本地 Gitea 與平臺實例定義",
        "git_platform:",
        f'  host: "{g_host}"',
        f'  ip: "{gitea_ip}"',
        "  ssh_port: 22",
        f"  http_port: {g_port}",
        f'  org: "{g_org}"',
        f'  repo_prefix: "{repo_prefix}"',
        "",
        "# 3. 三大核心語意金鑰實體宣告 (Canonical Keys Mapping)",
        "keys:",
        f'  ansible: "{ans_key}"                       # Ansible 自動化連線私鑰',
        f'  user: "{usr_key}"                     # 管理者通用私鑰',
        f'  git: "{git_key}"                  # 版本控制平台 Gitea/Git 存取私鑰',
        "",
        "# 4. 服務與擴充元件設定",
        "services:",
        f'  docker_host: "{cluster_config.get("docker_host", "localhost")}"',
        f'  gitea_auto_provision: {str(cluster_config.get("gitea_auto_provision", False)).lower()}',
        f'  with_gitea_runner: {str(cluster_config.get("with_gitea_runner", False)).lower()}',
        f'  with_agy_remote: {str(cluster_config.get("with_agy_remote", False)).lower()}',
        "",
        "extensions:",
        "  github:",
        f'    enabled: {str(cluster_config.get("github_enabled", False)).lower()}',
        f'    owner: "{cluster_config.get("github_owner", "")}"',
        "",
    ]

    try:
        out_file.parent.mkdir(parents=True, exist_ok=True)
        out_file.write_text("\n".join(yaml_lines) + "\n", encoding="utf-8")
        if callback:
            callback("ok", f"Site Manifest exported to: {out_file} (Archinstall-Style Persistent Declaration)")
        return out_file
    except Exception as e:
        if callback:
            callback("warn", f"Could not export site manifest: {e}")
        return None


def deploy_compose_service(
    service_name: str,
    service_dir: Path,
    cluster_config: Dict[str, Any],
    env_vars: Optional[Dict[str, str]] = None,
    callback: Optional[Callable[[str, str], None]] = None,
) -> bool:
    """
    支援 Local 或 Remote Docker Host 部署容器服務（零 ANSI）。
    """
    d_host = cluster_config.get("docker_host", "localhost")
    d_user = cluster_config.get("docker_user", cluster_config.get("admin_user", "root"))
    d_port = str(cluster_config.get("docker_port", 22))

    compose_file = service_dir / "docker-compose.yml"
    if not compose_file.exists():
        if callback:
            callback("err", f"docker-compose.yml not found at {compose_file}")
        return False

    compose_content = compose_file.read_text(encoding="utf-8")

    if d_host in ("localhost", "127.0.0.1"):
        if callback:
            callback("info", f"Deploying {service_name} on local Docker host...")
        env = os.environ.copy()
        if env_vars:
            env.update(env_vars)
        subprocess.run(["docker", "compose", "-f", str(compose_file), "up", "-d"], env=env, check=False)
        if callback:
            callback("ok", f"{service_name} started on local Docker host.")
        return True

    if callback:
        callback("info", f"Deploying {service_name} to remote Docker host: {d_user}@{d_host}:{d_port}...")
    if not re.match(r"^[a-zA-Z0-9._-]+$", str(service_name)):
        if callback:
            callback("err", f"Invalid service name: {service_name}")
        return False
    remote_dir = f"/opt/{service_name}"
    q_remote_dir = shlex.quote(remote_dir)
    ssh_opts = ["ssh", "-o", "StrictHostKeyChecking=accept-new", "-p", d_port, f"{d_user}@{d_host}"]

    subprocess.run(ssh_opts + [f"mkdir -p {q_remote_dir}"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    p = subprocess.Popen(ssh_opts + [f"cat > {q_remote_dir}/docker-compose.yml"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    p.communicate(input=compose_content.encode("utf-8"))

    if env_vars:
        env_lines = "\n".join([f"{k}={v}" for k, v in env_vars.items()]) + "\n"
        p = subprocess.Popen(ssh_opts + [f"cat > {q_remote_dir}/.env"], stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        p.communicate(input=env_lines.encode("utf-8"))

    remote_cmd = f"cd {q_remote_dir} && (docker compose up -d || sudo docker compose up -d)"
    res = subprocess.run(ssh_opts + [remote_cmd], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if res.returncode == 0:
        if callback:
            callback("ok", f"{service_name} successfully deployed and running on remote Docker host ({d_host})!")
        return True
    if callback:
        callback("warn", f"Note: Remote docker compose output: {res.stderr.strip() or res.stdout.strip()}")
    return False


def deploy_ops_tools_and_configs(
    cluster_config: Dict[str, Any],
    repo_prefix: Optional[str] = None,
    target_hosts: Optional[str] = None,
    ops_dir: Optional[Path] = None,
    inventory_dir: Optional[Path] = None,
    tools_config_path: Optional[Path] = None,
) -> Tuple[bool, str]:
    """
    呼叫正式生產劇本 (deploy-ops-tools.yml) 部署維運工具鏈至目標節點，
    並固化 locale 設定（完全遵循 [INV-09] 生產工具標準，零 ANSI）。
    """
    base = ops_dir or OPS_DIR
    repo_prefix = repo_prefix or get_default_repo_prefix(base)
    inv_dir = inventory_dir or get_inventory_dir(base)
    playbook = base / "ansible" / "playbooks" / "deploy-ops-tools.yml"
    target = target_hosts or os.environ.get("LAB_TARGET_HOSTS", "localhost")
    ansible_u = cluster_config.get("ansible_user", get_default_target_user(base))
    ssh_home = Path(os.environ.get("LAB_SSH_HOME", str(Path.home() / ".ssh")))
    priv_key = ssh_home / f"{ansible_u}.key"
    target_loc = cluster_config.get("lang", "en_US" if "openlab" in base.name.lower() else "zh_TW")

    if target in ("localhost", "127.0.0.1"):
        cmd = [
            "ansible-playbook",
            "-i", "localhost,",
            "-c", "local",
            str(playbook),
            "-e", f"repo_prefix={repo_prefix}",
            "-e", f"ops_tools_install_dir=/usr/local/bin/{repo_prefix}",
            "-e", "target_hosts=localhost",
            "-e", f"target_locale={target_loc}",
        ]
    else:
        inv_file = inv_dir / "hosts.yml"
        if not inv_file.exists():
            inv_file = base / "ansible" / "inventory" / "hosts.yml"
        if not inv_file.exists():
            inv_file = base.parent / f"{repo_prefix}-ansible" / "inventory" / "hosts.yml"
        cmd = [
            "ansible-playbook",
            "-i", str(inv_file) if inv_file.exists() else "localhost,",
            str(playbook),
            "-e", f"repo_prefix={repo_prefix}",
            "-e", f"ops_tools_install_dir=/usr/local/bin/{repo_prefix}",
            "-e", f"target_hosts={target}",
            "-e", f"target_locale={target_loc}",
        ]
        if priv_key.exists():
            cmd.extend(["-u", ansible_u, "--private-key", str(priv_key)])
    res = subprocess.run(cmd, capture_output=True, text=True)

    if tools_config_path and tools_config_path.exists():
        try:
            cfg_data = json.loads(tools_config_path.read_text(encoding="utf-8"))
            cfg_data["default_locale"] = target_loc
            tools_config_path.write_text(json.dumps(cfg_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        except Exception:
            pass

    for loc_p in [
        Path.home() / ".config" / repo_prefix / "locale",
        Path.home() / ".config" / "openlab" / "locale",
        Path.home() / ".config" / "openlab" / "locale",
        Path(f"/usr/local/etc/{repo_prefix}/locale"),
    ]:
        try:
            loc_p.parent.mkdir(parents=True, exist_ok=True)
            loc_p.write_text(f"{target_loc}\n", encoding="utf-8")
        except Exception:
            pass

    for shrc_p in [Path.home() / ".bashrc", Path.home() / ".zshrc"]:
        if shrc_p.exists():
            try:
                s_txt = shrc_p.read_text(encoding="utf-8")
                if "export LAB_LANG=" in s_txt:
                    s_txt = re.sub(r'export LAB_LANG="?[^"\n]+"?', f'export LAB_LANG="{target_loc}"', s_txt)
                else:
                    s_txt += f'\nexport LAB_LANG="{target_loc}"\n'
                if "export LAB_LANG=" in s_txt:
                    s_txt = re.sub(r'export LAB_LANG="?[^"\n]+"?', f'export LAB_LANG="{target_loc}"', s_txt)
                else:
                    s_txt += f'export LAB_LANG="{target_loc}"\n'
                shrc_p.write_text(s_txt, encoding="utf-8")
            except Exception:
                pass

    try:
        env_f = Path("/etc/environment")
        if env_f.exists() and os.access(str(env_f), os.W_OK):
            e_txt = env_f.read_text(encoding="utf-8")
            if "LAB_LANG=" in e_txt:
                e_txt = re.sub(r'LAB_LANG="?[^"\n]+"?', f'LAB_LANG="{target_loc}"', e_txt)
            else:
                e_txt += f'\nLAB_LANG="{target_loc}"\n'
            if "LAB_LANG=" in e_txt:
                e_txt = re.sub(r'LAB_LANG="?[^"\n]+"?', f'LAB_LANG="{target_loc}"', e_txt)
            else:
                e_txt += f'LAB_LANG="{target_loc}"\n'
            env_f.write_text(e_txt, encoding="utf-8")
    except Exception:
        pass

    os.environ["LAB_LANG"] = target_loc
    os.environ["LAB_LANG"] = target_loc

    return res.returncode == 0, res.stdout or res.stderr
