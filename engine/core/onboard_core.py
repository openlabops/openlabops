# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 節點納管原子純函式模組 (onboard_core)
純函式、無狀態、零檔案 I/O、零環境變數耦合、零私有網段硬編碼。
"""

import re
from typing import Any, Dict

SAFE_HOST_RE = re.compile(r"^[a-zA-Z0-9._-]+$")
VALID_CATEGORIES = ("standard", "server", "desktop", "dev")


def is_safe_hostname(val: str) -> bool:
    """驗證主機名稱字元安全性，避免路徑穿越或非法字元。"""
    return bool(val and isinstance(val, str) and SAFE_HOST_RE.match(val) and ".." not in val)


def sanitize_hostname(val: str, fallback: str = "node") -> str:
    """將任意輸入字串正規化為安全主機名稱。"""
    if is_safe_hostname(val):
        return val
    cleaned = re.sub(r"[^a-zA-Z0-9._-]", "-", str(val or "")).strip(".-")
    return cleaned if is_safe_hostname(cleaned) else fallback


def normalize_node_facts(
    hname: str,
    pip: str,
    node_facts: Dict[str, Any],
    *,
    openlab_mode: bool = False,
    default_cidr: str = "192.168.1.0/24",
    cluster_domain: str = "lab",
) -> Dict[str, Any]:
    """將節點分類與能力欄位正規化為符合 schema/nodes.cue 之結構。"""
    safe_hname = sanitize_hostname(hname)
    raw_cat = str(node_facts.get("node_category", "server"))
    cat = raw_cat if (not openlab_mode or raw_cat in VALID_CATEGORIES) else "server"
    caps = node_facts.get("capabilities")
    if not isinstance(caps, dict):
        caps = {}
    subnet_cidr = f"{pip.rsplit('.', 1)[0]}.0/24" if "." in pip else str(node_facts.get("subnet_cidr") or default_cidr)
    return {
        "hostname": safe_hname,
        "fqdn": str(node_facts.get("fqdn") or f"{safe_hname}.{cluster_domain}"),
        "primary_ip": str(pip),
        "subnet_cidr": subnet_cidr,
        "node_class": "standard" if openlab_mode else str(node_facts.get("node_class", "standard")),
        "node_category": cat,
        "always_online": bool(node_facts.get("always_online", cat != "desktop")),
        "is_immutable": bool(node_facts.get("is_immutable", False)),
        "appliance_type": "none" if openlab_mode else str(node_facts.get("appliance_type", "none")),
        "key_profile": "standard" if openlab_mode else str(node_facts.get("key_profile", "standard")),
        "os_family": str(node_facts.get("os_family") or "Linux"),
        "distribution": str(node_facts.get("distribution") or "Linux"),
        "capabilities": {
            "has_docker": bool(caps.get("has_docker", False)),
            "has_python": bool(caps.get("has_python", True)),
        },
    }
