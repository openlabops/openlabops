# -*- coding: utf-8 -*-
# OpenLabOps Tools Central Configuration Loader
# Zero-dependency standard library loader for tools.config.json

import logging
import os
import re
import sys
import json
import ipaddress
from pathlib import Path

LIB_CORE_DIR = Path(__file__).resolve().parent
TOOLS_ROOT = LIB_CORE_DIR.parent.parent
DEFAULT_CONF_PATH = TOOLS_ROOT / "conf" / "tools.config.json"

_config = None

def load_config() -> dict:
    global _config
    if _config is not None:
        return _config

    conf_path = os.environ.get("TOOLS_CONFIG", str(DEFAULT_CONF_PATH))
    if os.path.exists(conf_path):
        try:
            with open(conf_path, "r", encoding="utf-8") as f:
                _config = json.load(f)
        except Exception:
            _config = {}
    else:
        _config = {}

    # Environment variable overrides
    if "GITEA_URL" in os.environ:
        _config.setdefault("gitea", {})["url"] = os.environ["GITEA_URL"]
    if "REPO_OWNER" in os.environ:
        _config.setdefault("gitea", {})["owner"] = os.environ["REPO_OWNER"]
    if "TOKEN_FILE" in os.environ:
        _config.setdefault("gitea", {})["token_file"] = os.environ["TOKEN_FILE"]

    return _config

def is_openlab() -> bool:
    """判斷當前執行環境是否為 OpenLabOps 開源模式"""
    if os.environ.get("LAB_MODE") == "1" or os.environ.get("GITEA_REPO_PREFIX") == "openlab":
        return True
    if any("lab-" in arg for arg in sys.argv):
        return True
    tools_dir = str(TOOLS_ROOT).lower()
    if "openlab" in tools_dir:
        return True
    if (TOOLS_ROOT.parent / "conf" / "openlab.manifest.yml").exists():
        return True
    if (TOOLS_ROOT.parent / "tests" / "conf" / "openlab.manifest.test.yml").exists():
        return True
    return False


def get_gitea_url() -> str:
    # 1. Environment variable override
    if "GITEA_URL" in os.environ and os.environ["GITEA_URL"].strip():
        return os.environ["GITEA_URL"].strip().rstrip("/")

    # 2. Local token/url persistent file
    url_candidates = [
        Path.home() / ".gitea_url",
        Path("/usr/local/bin/openlab/.gitea_url"),
        Path("/usr/local/bin/openlab/.gitea_url"),
    ]
    for uc in url_candidates:
        if uc.exists():
            try:
                u = uc.read_text(encoding="utf-8").strip()
                if u:
                    return u.rstrip("/")
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 76, _exc)

    # 3. Explicit configuration from tools.config.json
    cfg_url = load_config().get("gitea", {}).get("url")
    if cfg_url and cfg_url.strip() and cfg_url.strip() != "http://gitea.lab":
        return cfg_url.strip().rstrip("/")

    # 4. Declarative Manifest SSOT (openlab.manifest.yml or openlab.manifest.yml)
    if is_openlab():
        manifest_candidates = [
            TOOLS_ROOT.parent / "conf" / "openlab.manifest.yml",
            TOOLS_ROOT.parent / "tests" / "conf" / "openlab.manifest.test.yml",
            Path("/etc/openlab/openlab.manifest.yml"),
        ]
    else:
        manifest_candidates = [
            TOOLS_ROOT.parent / "conf" / "openlab.manifest.yml",
            TOOLS_ROOT.parent / "tests" / "conf" / "openlab.manifest.test.yml",
            Path("/etc/openlab/openlab.manifest.yml"),
        ]
    for mc in manifest_candidates:
        if mc.exists():
            try:
                lines = mc.read_text(encoding="utf-8").splitlines()
                in_gp = False
                gp_host, gp_port = "", ""
                for line in lines:
                    stripped = line.strip()
                    if stripped.startswith("git_platform:"):
                        in_gp = True
                        continue
                    if in_gp:
                        if line and not line[0].isspace():
                            in_gp = False
                        elif stripped.startswith("host:"):
                            gp_host = stripped.split(":", 1)[1].strip().strip('"\'')
                        elif stripped.startswith("http_port:"):
                            gp_port = stripped.split(":", 1)[1].strip().strip('"\'')
                        elif stripped.startswith("url:"):
                            return stripped.split(":", 1)[1].strip().strip('"\'').rstrip("/")
                    elif stripped.startswith("gitea_url:"):
                        return stripped.split(":", 1)[1].strip().strip('"\'').rstrip("/")
                if gp_host:
                    port_str = f":{gp_port}" if gp_port and gp_port not in ("80", "443") else ""
                    return f"http://{gp_host}{port_str}"
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 122, _exc)

    return cfg_url or "http://gitea.lab"


def get_git_origin_info() -> tuple:
    """從當前或已知 Git 工作區的 origin remote URL 解析 (owner, repo)"""
    import subprocess
    import re
    sudo_user = os.environ.get("SUDO_USER", "")
    user_home = Path(f"/home/{sudo_user}") if sudo_user else Path.home()
    candidates = [
        Path.cwd(),
        TOOLS_ROOT.parent,
        user_home / "openlabops",
        user_home / "openlabops",
    ]
    for cand in candidates:
        if not (cand / ".git").exists():
            continue
        try:
            res = subprocess.run(["git", "config", "--get", "remote.origin.url"], cwd=str(cand), capture_output=True, text=True, timeout=2)
            if res.returncode == 0 and res.stdout.strip():
                url = res.stdout.strip()
                m = re.search(r'[:/]([a-zA-Z0-9_.-]+)/([a-zA-Z0-9_.-]+?)(?:\.git)?$', url)
                if m:
                    return m.group(1), m.group(2)
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 150, _exc)
    return "", ""


def get_manifest_path() -> Path:
    """獲取當前環境之 Tier 2 站點宣告檔路徑 (openlab.manifest.yml 或 openlab.manifest.yml)"""
    if is_openlab():
        candidates = [
            TOOLS_ROOT.parent / "conf" / "openlab.manifest.yml",
            TOOLS_ROOT.parent / "tests" / "conf" / "openlab.manifest.test.yml",
            Path("/etc/openlab/openlab.manifest.yml"),
            Path.home() / ".config" / "openlab" / "openlab.manifest.yml",
        ]
    else:
        candidates = [
            TOOLS_ROOT.parent / "conf" / "openlab.manifest.yml",
            TOOLS_ROOT.parent / "tests" / "conf" / "openlab.manifest.test.yml",
            Path("/etc/openlab/openlab.manifest.yml"),
            Path.home() / ".config" / "openlab" / "openlab.manifest.yml",
        ]
    for c in candidates:
        if c.exists():
            return c
    return candidates[0]


def get_manifest_value(section: str, key: str) -> str:
    """從 Tier 2 站點宣告檔中安全解析指定區塊與鍵值 (零第三方依賴純字串解析)"""
    p = get_manifest_path()
    if not p or not p.exists():
        return ""
    try:
        try:
            from core.yaml_parser import parse_scalar
        except ImportError:
            from .yaml_parser import parse_scalar
        lines = p.read_text(encoding="utf-8").splitlines()
        in_section = False
        target_sec = f"{section}:"
        target_key = f"{key}:"
        for line in lines:
            stripped = line.strip()
            if stripped.startswith(target_sec):
                in_section = True
                continue
            if in_section:
                if line and not line[0].isspace():
                    in_section = False
                elif stripped.startswith(target_key):
                    val = stripped.split(":", 1)[1]
                    res = parse_scalar(val)
                    return "" if res is None else str(res)
    except Exception as _exc:
        logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 203, _exc)
    return ""


def get_cluster_name() -> str:
    """取得叢集宣告名稱 (如 'OpenLabOps' 或 'OpenLab')"""
    env_c = os.environ.get("CLUSTER_NAME")
    if env_c and env_c.strip():
        return env_c.strip()
    val = get_manifest_value("cluster", "name")
    if val:
        return val
    cfg_name = load_config().get("cluster", {}).get("name")
    if cfg_name and cfg_name.strip():
        return cfg_name.strip()
    return "OpenLab" if is_openlab() else "OpenLabOps"


def get_admin_user() -> str:
    """取得站點系統管理員帳號 (由 lab-init 收集並落地於 manifest cluster.admin_user)"""
    env_u = os.environ.get("ADMIN_USER") or os.environ.get("GITEA_USER")
    if env_u and env_u.strip():
        return env_u.strip()
    val = get_manifest_value("cluster", "admin_user")
    if val:
        return val
    cfg_user = load_config().get("cluster", {}).get("admin_user") or load_config().get("gitea", {}).get("admin_user")
    if cfg_user and cfg_user.strip():
        return cfg_user.strip()
    try:
        import getpass
        return getpass.getuser()
    except Exception:
        return "admin" if is_openlab() else "labadmin"


def get_ansible_user() -> str:
    """取得站點 Ansible 自動化運維主帳號 (由 lab-init 收集並落地於 manifest cluster.ansible_user)"""
    env_u = os.environ.get("ANSIBLE_USER")
    if env_u and env_u.strip():
        return env_u.strip()
    val = get_manifest_value("cluster", "ansible_user")
    if val:
        return val
    cfg_user = load_config().get("cluster", {}).get("ansible_user")
    if cfg_user and cfg_user.strip():
        return cfg_user.strip()
    return "ansible" if is_openlab() else "lab"


def get_repo_owner() -> str:
    """取得 Gitea 組織名稱 (由 lab-init 收集並落地於 manifest git_platform.org)"""
    # 1. Environment variable override
    env_owner = os.environ.get("GITEA_ORG") or os.environ.get("GITEA_OWNER") or os.environ.get("REPO_OWNER")
    if env_owner and env_owner.strip():
        return env_owner.strip()

    # 2. Declarative Manifest SSOT (git_platform.org)
    val = get_manifest_value("git_platform", "org")
    if val:
        return val

    # 3. tools.config.json
    cfg_owner = load_config().get("gitea", {}).get("owner")
    if cfg_owner and cfg_owner.strip():
        return cfg_owner.strip()

    # 4. Origin remote from current working tree (fallback only)
    git_owner, _ = get_git_origin_info()
    if git_owner and git_owner.lower() not in ("git", "github", "gitlab", "root"):
        return git_owner

    return get_cluster_name()


def get_token_file() -> str:
    prefix = get_cluster_prefix()
    etc_token = f"/usr/local/etc/{prefix}/.gitea_token"
    etc_user_token = f"/usr/local/etc/{prefix}/.gitea_token.{get_ansible_user()}"
    configured = load_config().get("gitea", {}).get("token_file", etc_token)
    for candidate in (
        configured,
        etc_token,
        etc_user_token,
        f"/usr/local/bin/{prefix}/.gitea_token",
        os.path.expanduser("~/.gitea_token"),
    ):
        if candidate and os.path.exists(candidate) and os.access(candidate, os.R_OK):
            return candidate
    return configured


def get_cluster_prefix() -> str:
    """取得當前集群/聯邦倉庫命名前綴 (由 lab-init 收集並落地於 manifest git_platform.repo_prefix)"""
    # 1. Environment variable override
    env_p = os.environ.get("GITEA_REPO_PREFIX") or os.environ.get("REPO_PREFIX")
    if env_p and env_p.strip():
        return env_p.strip()

    # 2. Declarative Manifest SSOT (git_platform.repo_prefix)
    val = get_manifest_value("git_platform", "repo_prefix")
    if val:
        return val

    # 3. Check tools.config.json repos
    wf_repo = load_config().get("gitea", {}).get("repos", {}).get("workflows", "")
    if wf_repo and "-" in wf_repo:
        return wf_repo.split("-")[0]

    # 4. Check installation directory name
    tools_dir_str = str(TOOLS_ROOT).lower()
    if "openlab" in tools_dir_str:
        return "openlab"

    # 5. Git origin info fallback
    _, git_repo = get_git_origin_info()
    if git_repo:
        if git_repo.startswith("openlab"):
            return "openlab"

    return "openlab"


def get_repo_name(key: str) -> str:
    # 1. Environment variable override
    env_repo = os.environ.get("GITEA_REPO")
    if env_repo:
        return env_repo.strip()

    # 2. If running inside operations repository itself and querying workflows/operations
    _, git_repo = get_git_origin_info()
    if key in ("workflows", "operations", "ops") and git_repo == "openlabops":
        return git_repo

    # 3. tools.config.json explicit mapping
    repos = load_config().get("gitea", {}).get("repos", {})
    if key in repos:
        return repos[key]

    # 4. Manifest / Cluster prefix
    prefix = get_cluster_prefix()
    if prefix:
        if key == "workflows":
            return f"{prefix}-workflows"
        elif key in ("operations", "ops"):
            return f"{prefix}-operations"
        elif key in ("configs", "cmdb"):
            return f"{prefix}-configs"
        elif key in ("secrets", "keys"):
            return f"{prefix}-secrets"
        elif key == "ansible":
            return f"{prefix}-ansible"
        elif key == "tools":
            return f"{prefix}-tools"

    return f"{get_cluster_prefix()}-{key}"

def get_path(key: str, default: str = "") -> str:
    val = load_config().get("paths", {}).get(key, default)
    if val and val.startswith("~"):
        return os.path.expanduser(val)
    return val

def get_cache_dir() -> Path:
    base = Path(os.environ.get("OPENLAB_CACHE_DIR", os.path.expanduser("~/.cache/openlab")))
    base.mkdir(parents=True, exist_ok=True)
    return base

def get_node_info_dir() -> Path:
    # 1. Environment variable override
    if "NODE_INFO_DIR" in os.environ:
        p = Path(os.environ["NODE_INFO_DIR"])
        if p.exists():
            return p
    # 2. Local openlabops conf/nodes (Master SSOT)
    ops_nodes = TOOLS_ROOT.parent / "conf" / "nodes"
    if ops_nodes.exists() and any(ops_nodes.glob("*.json")):
        return ops_nodes
    # 3. Local sibling clone (legacy dev mode fallback)
    dev_sibling = TOOLS_ROOT.parent.parent / "openlab-configs" / "node-information"
    if dev_sibling.exists():
        return dev_sibling
    # 4. Standard user cache
    cache_path = get_cache_dir() / "node-information"
    cache_path.mkdir(parents=True, exist_ok=True)
    return cache_path

def get_managed_keys() -> list:
    if is_openlab():
        return load_config().get("ssh", {}).get("managed_keys", [
            {"name": "ansible.key", "type": "ed25519", "desc": "Ansible 自動化金鑰"},
            {"name": "id_user.key", "type": "ed25519", "desc": "管理使用者金鑰"},
            {"name": "git.key", "type": "ed25519", "desc": "版控認證金鑰"},
        ])
    return load_config().get("ssh", {}).get("managed_keys", [
        {"name": "id_user.key", "type": "ed25519", "desc": "萬能管理金鑰"},
        
        {"name": "ansible.key", "type": "ed25519", "desc": "Ansible 自動化金鑰"},
        {"name": "git.key", "type": "ed25519", "desc": "版控認證金鑰"},
    ])

def get_endpoint_hosts() -> list:
    return load_config().get("ssh", {}).get("endpoint_hosts", ["workstation", "laptop"])

def _resolve_target_key_path(login_user: str) -> str:
    admin_u = get_admin_user()
    ansible_u = get_ansible_user()
    if login_user == admin_u:
        key_name = get_manifest_value("keys", "user") or "id_user.key"
    elif login_user == ansible_u:
        key_name = get_manifest_value("keys", "ansible") or "ansible.key"
    else:
        key_name = "ansible.key" if login_user == "root" else f"{login_user}.key"
    return f"~/.ssh/{key_name}"


def _norm_host_key(name: str) -> str:
    return str(name or "").strip().split(".")[0].lower().replace("_", "-")


def _is_valid_ip(val: str) -> bool:
    if not val or not isinstance(val, str):
        return False
    try:
        ipaddress.ip_address(val.strip())
        return True
    except ValueError:
        return False


def _extract_node_ip(n: dict, manifest_meta: dict = None) -> str:
    """從 CMDB 節點事實、Manifest 或網卡清單提取主要連線 IP"""
    for cand in (n.get("primary_ip"), n.get("ansible_host"), (manifest_meta or {}).get("ip")):
        if cand and str(cand).strip():
            return str(cand).strip()

    for vmk in n.get("vmkernel") or []:
        if isinstance(vmk, dict):
            vip = str(vmk.get("ip", "")).strip()
            if _is_valid_ip(vip) and not vip.startswith("127."):
                return vip

    for iface in n.get("network_interfaces") or []:
        if not isinstance(iface, dict):
            continue
        ifname = str(iface.get("name", "")).lower()
        if ifname == "lo" or ifname.startswith(("docker", "br-", "veth", "virbr")):
            continue
        raw_ips = []
        if iface.get("ip"):
            raw_ips.append(str(iface["ip"]))
        for item in iface.get("ips") or []:
            raw_ips.append(str(item))
        for raw in raw_ips:
            cand = raw.split("/")[0].split("(")[0].strip()
            if _is_valid_ip(cand) and not cand.startswith("127.") and not cand.startswith("172.17."):
                return cand

    return str(n.get("hostname", "")).strip()


def _clean_os_label(raw: str, fallback: str = "Linux") -> str:
    """將冗長或嵌套的 OS 字串正規化為精簡展示標籤"""
    s = str(raw or "").strip()
    if not s or s.lower() == "linux":
        return fallback
    low = s.lower()
    if "photon" in low:
        return "Photon OS"
    if "arch" in low:
        return "Arch Linux"
    if "oracle" in low:
        return "Oracle Linux"
    if "ubuntu" in low:
        return "Ubuntu"
    if "debian" in low:
        return "Debian"
    if "alpine" in low:
        return "Alpine Linux"
    if "rocky" in low:
        return "Rocky Linux"
    if "alma" in low:
        return "AlmaLinux"
    if "fedora" in low:
        return "Fedora"
    if "suse" in low:
        return "openSUSE"
    return s


def _extract_node_classification(n: dict, manifest_meta: dict = None, static_override: dict = None) -> tuple:
    """
    綜合解析節點真實作業系統、套件管理員與設備型號 (os_display, pkg_mgr, app_type)。
    同時支援精簡 Inventory JSON (os_family/distribution) 與 CMDB 審計 JSON (system.os/node_type) 及 Manifest 群組。
    """
    os_fam = str(n.get("os_family", "")).strip()
    dist = str(n.get("distribution", "")).strip()
    app_type = str(n.get("appliance_type", "")).strip().lower() or "none"
    node_type = str(n.get("node_type", "")).strip().lower()
    sys_info = n.get("system") if isinstance(n.get("system"), dict) else {}
    sys_os = str(sys_info.get("os", "")).strip()
    sys_hv = str(sys_info.get("hypervisor", "")).strip()
    m_sub = str((manifest_meta or {}).get("subgroup", "")).strip().lower()
    m_kp = str((manifest_meta or {}).get("key_profile", "")).strip().lower()
    st_os = str((static_override or {}).get("os", "")).strip()
    st_mgr = str((static_override or {}).get("mgr", "")).strip()

    hint = f"{os_fam} {dist} {sys_os} {sys_hv} {node_type} {m_sub} {st_os}".lower()

    if "photon" in hint or m_sub == "photonos":
        return ("Photon OS", "tdnf", app_type)
    if "arch" in hint:
        return ("Arch Linux", "pacman", app_type)
    if any(x in hint for x in ("oracle", "rhel", "red hat", "rocky", "alma", "centos", "fedora")) or m_sub in ("oci", "oci_osaka"):
        lbl = _clean_os_label(dist or sys_os or st_os or os_fam, "Oracle Linux" if m_sub in ("oci", "oci_osaka") else "RHEL")
        return (lbl, "dnf", app_type)
    if "alpine" in hint:
        return ("Alpine Linux", "apk", app_type)
    if "ubuntu" in hint or "debian" in hint:
        return (_clean_os_label(dist or sys_os or st_os or os_fam, "Debian"), "apt", app_type)
    if "suse" in hint:
        return (_clean_os_label(dist or sys_os or st_os or os_fam, "openSUSE"), "zypper", app_type)

    if st_mgr and st_mgr not in ("apt", "generic"):
        return (_clean_os_label(dist or sys_os or st_os or os_fam, "Linux"), st_mgr, app_type)

    return (_clean_os_label(dist or sys_os or st_os or os_fam, "Linux"), "generic", app_type)


def _merge_node_records(base: dict, incoming: dict) -> dict:
    """合併同一實體節點的多筆來源紀錄 (保留分類與 CMDB 硬體/網卡資訊)"""
    merged = dict(base)
    for k, v in incoming.items():
        if v is None or v == "" or v == [] or v == {}:
            continue
        if k == "hostname":
            old_h = str(merged.get("hostname", "")).strip()
            new_h = str(v).strip()
            if not old_h or ("." in new_h and "." not in old_h) or (len(new_h) > len(old_h) and new_h.lower().startswith(old_h.lower())):
                merged["hostname"] = new_h
        elif k == "always_online":
            if v is False:
                merged[k] = False
            elif k not in merged:
                merged[k] = v
        elif k not in merged or merged[k] in (None, "", [], {}, "none", "Linux", "linux", "unknown"):
            merged[k] = v
        elif isinstance(v, dict) and isinstance(merged.get(k), dict):
            sub = dict(merged[k])
            for sk, sv in v.items():
                if sv not in (None, "", [], {}) and (sk not in sub or sub[sk] in (None, "", [], {})):
                    sub[sk] = sv
            merged[k] = sub
    return merged


def _build_manifest_meta_maps() -> tuple:
    """回傳 (meta_by_key, meta_by_ip) 供節點事實豐富化與 IP 對齊"""
    meta_by_key = {}
    meta_by_ip = {}
    manifest_path = get_manifest_path()
    if manifest_path and manifest_path.exists():
        try:
            from core.yaml_parser import parse_yaml_file, extract_manifest_hosts_metadata
            meta_map = extract_manifest_hosts_metadata(parse_yaml_file(manifest_path))
            for hname, m in meta_map.items():
                rec = dict(m)
                rec["manifest_name"] = hname
                meta_by_key[_norm_host_key(hname)] = rec
                fqdn = str(m.get("hostname_fqdn", "")).strip()
                if fqdn:
                    meta_by_key.setdefault(_norm_host_key(fqdn), rec)
                mip = str(m.get("ip", "")).strip()
                if mip:
                    meta_by_ip[mip] = rec
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 579, _exc)
    return meta_by_key, meta_by_ip


def get_cluster_targets(include_remote_cache: bool = True) -> list:
    meta_by_key, meta_by_ip = _build_manifest_meta_maps()
    static_targets = load_config().get("cluster_targets", [])
    if not static_targets and meta_by_key:
        seen_manifest = set()
        for m in meta_by_key.values():
            hname = m.get("manifest_name", "")
            if not hname or hname in seen_manifest:
                continue
            seen_manifest.add(hname)
            host_ip = m.get("ip") or hname
            os_lbl, mgr, app_type = _extract_node_classification({}, m)
            t_user = m.get("user") or get_ansible_user()
            k_name = m.get("key_name")
            k_path = f"~/.ssh/{k_name}" if k_name else _resolve_target_key_path(t_user)
            entry = {
                "name": hname,
                "host": host_ip,
                "os": os_lbl,
                "mgr": mgr,
                "pkg_manager": mgr,
                "role": m.get("category", "server"),
                "appliance_type": app_type if not is_openlab() else "none",
                "ssh_target": f"-i {k_path} {t_user}@{host_ip}",
                "target_user": t_user,
                "use_sudo": (t_user != "root"),
                "is_local": (hname == "control-node" or host_ip in ("127.0.0.1", "localhost")),
            }
            static_targets.append(entry)
    if not static_targets:
        static_targets = [
            {"name": "control-node", "host": "localhost", "os": "Linux", "mgr": "generic", "is_local": True},
        ]
    for st in static_targets:
        if not st.get("is_local") and "ssh_target" not in st:
            t_user = st.get("target_user") or get_ansible_user()
            k_path = _resolve_target_key_path(t_user)
            st["ssh_target"] = f"-i {k_path} {t_user}@{st.get('host', st.get('name', 'localhost'))}"
    static_by_name = {_norm_host_key(t["name"]): t for t in static_targets if "name" in t}
    static_by_ip = {str(t.get("host", "")).strip(): t for t in static_targets if _is_valid_ip(str(t.get("host", "")))}

    # 優先自目前專案 conf/nodes/*.json 即時動態載入目標清單，若無則與遠端聯邦快取比對同步
    nodes_dir = TOOLS_ROOT.parent / "conf" / "nodes"
    node_items = []
    if nodes_dir.exists():
        # 先讀各節點事實檔
        for nf in sorted(nodes_dir.glob("*.json")):
            if nf.name in ("current.json", "archive") or nf.name.startswith("."):
                continue
            try:
                data = json.loads(nf.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    node_items.append(data)
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 637, _exc)

    # 若無單獨節點事實檔，比對遠端與本機快取 (一樣不重抓，不一樣自動同步)
    if not node_items and include_remote_cache:
        try:
            from core.gitea_api import sync_remote_node_cache_if_needed
            synced_nodes, _, _ = sync_remote_node_cache_if_needed()
            if isinstance(synced_nodes, list) and synced_nodes:
                node_items = synced_nodes
        except Exception as _exc:
            logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 647, _exc)

    # 備援：讀本機 current.json
    if not node_items and nodes_dir.exists():
        cur_snap = nodes_dir / "current.json"
        if cur_snap.exists():
            try:
                data = json.loads(cur_snap.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    node_items = data
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 658, _exc)

    def _convert_node_items_to_targets(raw_items: list) -> list:
        deduped_items = {}
        ip_to_key = {}
        for n in raw_items:
            if not isinstance(n, dict):
                continue
            hname = str(n.get("hostname", "")).strip()
            if not hname:
                continue
            sk = _norm_host_key(hname)
            m_meta = meta_by_key.get(sk)
            raw_ip = _extract_node_ip(n, m_meta)
            if not m_meta and _is_valid_ip(raw_ip):
                m_meta = meta_by_ip.get(raw_ip)
            canon_key = _norm_host_key(m_meta["manifest_name"]) if m_meta and m_meta.get("manifest_name") else sk
            if _is_valid_ip(raw_ip) and raw_ip in ip_to_key:
                canon_key = ip_to_key[raw_ip]
            prev = deduped_items.get(canon_key)
            deduped_items[canon_key] = _merge_node_records(prev, n) if prev is not None else dict(n)
            if _is_valid_ip(raw_ip):
                ip_to_key[raw_ip] = canon_key

        targets = []
        for canon_key, n in deduped_items.items():
            hname = str(n.get("hostname", "")).strip()
            if not hname:
                continue
            sk = _norm_host_key(hname)
            m_meta = meta_by_key.get(canon_key) or meta_by_key.get(sk)
            host_ip = _extract_node_ip(n, m_meta)
            if not m_meta and _is_valid_ip(host_ip):
                m_meta = meta_by_ip.get(host_ip)
            if n.get("always_online") is False:
                continue
            if "always_online" not in n and m_meta and m_meta.get("category") == "desktop":
                continue

            st_override = static_by_name.get(sk) or static_by_name.get(canon_key) or static_by_ip.get(host_ip) or {}
            os_lbl, mgr, app_type = _extract_node_classification(n, m_meta, st_override)

            target_user = n.get("ansible_user") or n.get("target_user") or (m_meta or {}).get("user")
            if not target_user:
                target_user = "ansible" if is_openlab() else "lab"

            login_user = target_user
            key_path = _resolve_target_key_path(login_user)

            if st_override.get("ssh_target") and not is_openlab() and app_type not in ("storage", "kvm"):
                eff_ssh_target = st_override["ssh_target"]
                m_user = re.search(r"(\S+)@", eff_ssh_target)
                if m_user:
                    login_user = m_user.group(1)
            else:
                eff_ssh_target = f"-i {key_path} {login_user}@{host_ip}"
            eff_use_sudo = st_override["use_sudo"] if "use_sudo" in st_override else (login_user != "root")

            entry = {
                "name": hname,
                "host": host_ip,
                "os": os_lbl,
                "mgr": mgr,
                "pkg_manager": mgr,
                "role": n.get("node_category") or (m_meta or {}).get("category") or "server",
                "appliance_type": app_type if not is_openlab() else "none",
                "ssh_target": eff_ssh_target,
                "target_user": login_user,
                "use_sudo": eff_use_sudo,
                "is_local": (sk in ("control-node", "control-node") or host_ip in ("127.0.0.1", "localhost")),
            }
            targets.append(entry)
        return targets

    if node_items:
        dynamic_targets = _convert_node_items_to_targets(node_items)
        if dynamic_targets:
            return dynamic_targets

    # 備援：若未處於專案源碼庫環境（如獨立端點環境），則自快照路徑載入
    snapshot_candidates = [
        TOOLS_ROOT / "conf" / "current.json",
        Path("/usr/local/bin/openlab/conf/current.json"),
    ]
    for snap in snapshot_candidates:
        if snap.exists():
            try:
                nodes = json.loads(snap.read_text(encoding="utf-8"))
                if isinstance(nodes, list) and nodes:
                    dynamic_targets = _convert_node_items_to_targets(nodes)
                    if dynamic_targets:
                        return dynamic_targets
            except Exception as _exc:
                logging.getLogger(__name__).debug("Ignored %s at %s:%d: %s", type(_exc).__name__, "tools/lib/core/config.py", 751, _exc)

    return static_targets
