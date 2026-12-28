# -*- coding: utf-8 -*-
"""
L1 共用引導核心 (engine/ops/base.py)
收斂 onboard.py 與 initialize.py 共用之路徑解析、模式判斷與預設身分邏輯。
零 UI、零 ANSI、零 argparse [L1 邊界規範]。
詳細說明見 docs/code/ops-base.md。
"""

import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional

from engine.core.onboard_core import normalize_node_facts as _normalize_node_facts

OPS_DIR = Path(__file__).resolve().parent.parent.parent
CONF_NODES_DIR = OPS_DIR / "conf" / "nodes"
INVENTORY_DIR = OPS_DIR / "ansible" / "inventory"


def get_work_dir() -> Optional[Path]:
    """讀取環境變數指定之隔離工作目錄（未設定則回傳 None）。"""
    val = os.environ.get("LAB_INIT_WORK_DIR") or os.environ.get("LAB_INIT_WORK_DIR")
    return Path(val) if val else None


def get_nodes_dir(ops_dir: Optional[Path] = None) -> Path:
    """解析受控節點事實目錄 (conf/nodes)。"""
    env_dir = os.environ.get("LAB_NODES_DIR") or os.environ.get("LAB_NODES_DIR")
    if env_dir:
        return Path(env_dir)
    wd = get_work_dir()
    if wd:
        return wd / "conf" / "nodes"
    return ((ops_dir or OPS_DIR) / "conf" / "nodes")


def get_inventory_dir(ops_dir: Optional[Path] = None) -> Path:
    """解析 Ansible Inventory 目錄。"""
    wd = get_work_dir()
    if wd:
        return wd / "ansible" / "inventory"
    return ((ops_dir or OPS_DIR) / "ansible" / "inventory")


def is_openlab_mode(ops_dir: Optional[Path] = None) -> bool:
    """判斷當前執行環境是否為 OpenLabOps 開源模式。"""
    base = ops_dir or OPS_DIR
    return (
        "openlab" in base.name.lower()
        or ((base / "conf" / "openlab.manifest.yml").exists())
        or ((base / "tests" / "conf" / "openlab.manifest.test.yml").exists())
        or any("lab-" in arg for arg in sys.argv)
        or os.getenv("LAB_MODE") == "1"
    )


def get_default_target_user(ops_dir: Optional[Path] = None) -> str:
    return "ansible" if is_openlab_mode(ops_dir) else "lab"


def get_default_operator_user(ops_dir: Optional[Path] = None) -> str:
    return "labadmin" if is_openlab_mode(ops_dir) else "labadmin"


def get_default_cluster_domain(ops_dir: Optional[Path] = None) -> str:
    return "lab" if is_openlab_mode(ops_dir) else "lab"


def get_default_cluster_name(ops_dir: Optional[Path] = None) -> str:
    return "OpenLab" if is_openlab_mode(ops_dir) else "OpenLabOps"


def get_default_repo_prefix(ops_dir: Optional[Path] = None) -> str:
    return "openlab" if is_openlab_mode(ops_dir) else "openlab"


def get_default_gitea_host(ops_dir: Optional[Path] = None) -> str:
    return f"gitea.{get_default_cluster_domain(ops_dir)}"


def get_default_gitea_url(ops_dir: Optional[Path] = None, with_port: bool = False) -> str:
    host = get_default_gitea_host(ops_dir)
    return f"http://{host}:3000" if with_port else f"http://{host}"


def normalize_openlab_node_facts(
    hname: str,
    pip: str,
    node_facts: Dict[str, Any],
    ops_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """正規化節點事實，確保符合 schema/nodes.cue 契約。"""
    openlab = is_openlab_mode(ops_dir)
    default_cidr = "192.168.1.0/24" if openlab else "192.168.1.0/24"
    return _normalize_node_facts(
        hname,
        pip,
        node_facts,
        openlab_mode=openlab,
        default_cidr=default_cidr,
        cluster_domain=get_default_cluster_domain(ops_dir),
    )
