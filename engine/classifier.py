#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
OpenLabOps - Node Classification & Snapshot Aggregator Engine
Parses individual node JSON files in conf/nodes/*.json (or imports from CMDB),
aggregates them into conf/nodes/current.json (snapshot), and renders a
hierarchical, pre-classified inventory/hosts.yml based on:
1. Automatic signature identification of appliances & immutable hypervisors
2. OS Distro Groups for mutable servers (photonos, bsd, archlinux, debian, rhel, alpine, etc.)
3. Subnet / Network Groups (service_lan, wg_lan, openlab_mesh, user_lan, etc.)
4. Capabilities Groups (docker_hosts, gateways)
5. Strict isolation of appliances and endpoints from server/distro groups

Zero External Dependencies: 100% Python 3 standard library.
"""

import sys
import os
import json
import difflib
import argparse
from pathlib import Path

_REPO_ROOT_STR = str(Path(__file__).resolve().parent.parent)
if _REPO_ROOT_STR not in sys.path:
    sys.path.insert(0, _REPO_ROOT_STR)

from engine.core.classifier_core import (
    KNOWN_SUBNETS,
    classify_node,
    classify_nodes as _classify_nodes_core,
    detect_node_type_and_category,
    render_hosts_yaml as _render_hosts_yaml_core,
)

OPS_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = OPS_DIR.parent
INSTALLED_TOOLS_CONF_DIR = Path("/usr/local/bin/openlab/conf")
_INIT_WORK_DIR = os.environ.get("LAB_INIT_WORK_DIR") or os.environ.get("LAB_INIT_WORK_DIR")
if _INIT_WORK_DIR:
    _INIT_WORK_PATH = Path(_INIT_WORK_DIR)
    CONF_NODES_DIR = _INIT_WORK_PATH / "conf" / "nodes"
    CURRENT_SNAPSHOT_FILE = CONF_NODES_DIR / "current.json"
    DEFAULT_HOSTS_OUT = _INIT_WORK_PATH / "ansible" / "inventory" / "hosts.yml"
else:
    CONF_NODES_DIR = OPS_DIR / "conf" / "nodes"
    CURRENT_SNAPSHOT_FILE = CONF_NODES_DIR / "current.json"
    if (OPS_DIR.parent / "openlab-ansible").exists():
        DEFAULT_HOSTS_OUT = OPS_DIR.parent / "openlab-ansible" / "inventory" / "hosts.yml"
    else:
        DEFAULT_HOSTS_OUT = OPS_DIR / "ansible" / "inventory" / "hosts.yml"


def load_manifest_networks():
    """解析 Manifest 獲取宣告之網段別名對照表 (如 flat_lan, service_lan)"""
    manifest_path = OPS_DIR / "conf" / "openlab.manifest.yml"
    if not manifest_path.exists():
        return {}
    lib_dir = str(OPS_DIR / "tools" / "lib")
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    from core.yaml_parser import parse_yaml_file
    data = parse_yaml_file(manifest_path)
    nets = data.get("networks", {})
    mapping = {}
    if isinstance(nets, dict):
        for name, cidr in nets.items():
            if isinstance(cidr, str) and "/" in cidr and cidr not in mapping:
                mapping[cidr] = name
    return mapping


def load_manifest_metadata():
    """透過共用純標準庫 YAML 解析器 (core.yaml_parser) 獲取靜態節點之 IP、分類層級與子群組元數據"""
    manifest_path = OPS_DIR / "conf" / "openlab.manifest.yml"
    if not manifest_path.exists():
        return {}
    lib_dir = str(OPS_DIR / "tools" / "lib")
    if lib_dir not in sys.path:
        sys.path.insert(0, lib_dir)
    from core.yaml_parser import parse_yaml_file, extract_manifest_hosts_metadata
    return extract_manifest_hosts_metadata(parse_yaml_file(manifest_path))


def load_manifest_inventory():
    """解析 openlab.manifest.yml 獲取靜態節點與 IP 對齊清單"""
    return {k: v["ip"] for k, v in load_manifest_metadata().items()}


def get_manifest_cluster_domain():
    """獲取 Manifest 所定義之內部域名 (如 lab 或 lab)"""
    manifest_path = OPS_DIR / "conf" / "openlab.manifest.yml"
    if manifest_path.exists():
        lib_dir = str(OPS_DIR / "tools" / "lib")
        if lib_dir not in sys.path:
            sys.path.insert(0, lib_dir)
        from core.yaml_parser import parse_yaml_file
        data = parse_yaml_file(manifest_path)
        cluster = data.get("cluster", {})
        if isinstance(cluster, dict) and cluster.get("domain"):
            return cluster["domain"]
    return "lab"


def load_node_files(write_back=False):
    """
    動態載入 conf/nodes/ 下所有單一節點 JSON (100% Dynamic Facts SSOT)。
    節點清單完全由 conf/nodes/*.json 決定，絕不擅自注入未經納管之靜態節點。
    """
    CONF_NODES_DIR.mkdir(parents=True, exist_ok=True)
    cmdb_dir = BASE_DIR / "openlab-configs" / "node-information"
    manifest_meta_all = load_manifest_metadata()

    nodes = []
    seen = set()

    # 1. 嚴格以 conf/nodes/*.json 現存檔案為唯一真相源
    for nf in sorted(CONF_NODES_DIR.glob("*.json")):
        if nf.name in ("current.json", "archive") or nf.name.startswith("."):
            continue
        try:
            node_data = json.loads(nf.read_text(encoding="utf-8"))
            hname = node_data.get("hostname", nf.stem)
            if not hname or hname in seen:
                continue

            ip = node_data.get("primary_ip") or node_data.get("ansible_host") or ""
            m_meta = manifest_meta_all.get(hname, {"ip": ip, "path": ["servers"]})

            # 結合 CMDB 探測資訊富化 (若存在)
            candidates = [
                cmdb_dir / f"node_{hname}.json",
                cmdb_dir / f"node_{hname.replace('_', '-')}.json"
            ]
            cmdb_file = next((c for c in candidates if c.exists()), None)
            cmdb_data = {}
            if cmdb_file:
                try:
                    cmdb_data = json.loads(cmdb_file.read_text(encoding="utf-8"))
                except (OSError, json.JSONDecodeError) as e:
                    sys.stderr.write(f"Warning: Failed to read CMDB file {cmdb_file}: {e}\n")

            merged_for_detect = {**node_data, **cmdb_data}
            traits = detect_node_type_and_category(hname, ip, merged_for_detect, m_meta)

            has_docker = node_data.get("capabilities", {}).get("has_docker")
            if has_docker is None:
                has_docker = bool(cmdb_data.get("docker", {}).get("containers", []))

            prefix = ip.rsplit(".", 1)[0] if "." in ip else "192.168.1"
            subnet = f"{prefix}.0/24"

            cluster_domain = get_manifest_cluster_domain()
            node_obj = {
                "hostname": hname,
                "fqdn": node_data.get("fqdn", f"{hname}.{cluster_domain}"),
                "primary_ip": ip,
                "subnet_cidr": node_data.get("subnet_cidr", subnet),
                "node_category": node_data.get("node_category", traits["node_category"]),
                "always_online": node_data.get("always_online", traits.get("always_online", True)),
                "is_immutable": node_data.get("is_immutable", traits["is_immutable"]),
                "appliance_type": node_data.get("appliance_type", traits["appliance_type"]),
                "key_profile": node_data.get("key_profile", traits["key_profile"]),
                "os_family": node_data.get("os_family", traits["os_family"]),
                "distribution": node_data.get("distribution", traits["distribution"]),
                "capabilities": {
                    "has_docker": bool(has_docker),
                    "has_python": bool(node_data.get("capabilities", {}).get("has_python", not traits["is_immutable"] or traits["node_category"] in ("server", "dev")))
                }
            }

            nodes.append(node_obj)
            seen.add(hname)
        except Exception as e:
            sys.stderr.write(f"Warning: Failed to parse {nf}: {e}\n")

    return nodes

def classify_nodes(nodes):
    """封裝呼叫 L0 classifier_core.classify_nodes，並注入站點動態網段宣告。"""
    return _classify_nodes_core(nodes, dynamic_subnets=load_manifest_networks())


def render_hosts_yaml(classified):
    """封裝呼叫 L0 classifier_core.render_hosts_yaml，並帶入目前專案標籤。"""
    engine_label = (
        "OpenLabOps"
        if (OPS_DIR / "conf" / "openlab.manifest.yml").exists()
        and not (OPS_DIR / "conf" / "openlab.manifest.yml").exists()
        else "OpenLabOps"
    )
    return _render_hosts_yaml_core(classified, engine_label=engine_label)


def main():
    parser = argparse.ArgumentParser(description="OpenLabOps Classifier Engine")
    parser.add_argument("--diff", action="store_true", help="Compare generated hosts.yml with existing")
    parser.add_argument("--apply", action="store_true", help="Write snapshot and hosts.yml")
    parser.add_argument("--sync-tools", action="store_true", help="Sync snapshot to /usr/local/bin/openlab/conf/")
    args = parser.parse_args()

    nodes = load_node_files(write_back=args.apply)
    if not nodes:
        print("[!] No node JSON files found in conf/nodes/. Setting empty cluster baseline.")
        if args.apply:
            CURRENT_SNAPSHOT_FILE.write_text("[]\n", encoding="utf-8")
            tools_conf = OPS_DIR / "tools" / "conf" / "current.json"
            try:
                tools_conf.parent.mkdir(parents=True, exist_ok=True)
                tools_conf.write_text("[]\n", encoding="utf-8")
            except OSError as e:
                sys.stderr.write(f"Warning: Failed to reset tools snapshot {tools_conf}: {e}\n")
            if INSTALLED_TOOLS_CONF_DIR.exists():
                target_empty_conf = INSTALLED_TOOLS_CONF_DIR / "current.json"
                try:
                    target_empty_conf.write_text("[]\n", encoding="utf-8")
                except OSError as e:
                    sys.stderr.write(f"Warning: Failed to reset installed tools snapshot {target_empty_conf}: {e}\n")
            empty_inv = "---\nall:\n  hosts: {}\n  children:\n    servers:\n      hosts: {}\n"
            DEFAULT_HOSTS_OUT.parent.mkdir(parents=True, exist_ok=True)
            DEFAULT_HOSTS_OUT.write_text(empty_inv, encoding="utf-8")
            print("[✓] Written empty snapshot [] and clean inventory baseline.")
        sys.exit(0)

    print("=" * 65)
    print("  OpenLabOps / OpenLabOps Classifier & Ingestion Engine")
    print(f"  Loaded Nodes Count: {len(nodes)}")
    print("=" * 65)

    classified = classify_nodes(nodes)
    rendered_hosts = render_hosts_yaml(classified)

    # 1. 產生快照 current.json 內容
    snapshot_json = json.dumps(nodes, indent=2, ensure_ascii=False) + "\n"

    # 2. 比對或寫入 hosts.yml
    if DEFAULT_HOSTS_OUT.exists():
        existing_hosts = DEFAULT_HOSTS_OUT.read_text(encoding="utf-8")
        diff = list(difflib.unified_diff(
            existing_hosts.splitlines(keepends=True),
            rendered_hosts.splitlines(keepends=True),
            fromfile=f"current: {DEFAULT_HOSTS_OUT.name}",
            tofile="classified: hosts.yml",
            n=2
        ))
        if diff:
            print("\n[+] Diff detected against current hosts.yml:")
            for l in diff[:35]:
                if l.startswith("+"):
                    sys.stdout.write(f"\033[32m{l}\033[0m")
                elif l.startswith("-"):
                    sys.stdout.write(f"\033[31m{l}\033[0m")
                else:
                    sys.stdout.write(l)
            if len(diff) > 35:
                print(f"  ... ({len(diff)-35} more lines)")
        else:
            print("\n[✓] Generated hosts.yml is 100% IDENTICAL to current baseline.")
    else:
        print(f"\n[+] New hosts.yml will be created at {DEFAULT_HOSTS_OUT}")

    if args.apply:
        # 寫入 snapshot
        CURRENT_SNAPSHOT_FILE.write_text(snapshot_json, encoding="utf-8")
        print(f"\n[✓] Written current snapshot: {CURRENT_SNAPSHOT_FILE}")

        # 寫入 hosts.yml
        DEFAULT_HOSTS_OUT.parent.mkdir(parents=True, exist_ok=True)
        DEFAULT_HOSTS_OUT.write_text(rendered_hosts, encoding="utf-8")
        print(f"[✓] Written pre-classified inventory: {DEFAULT_HOSTS_OUT}")
        # 同步至 ansible / inventory / hosts.yml (僅非 Day-0 暫存模式才寫入 repo)
        if not _INIT_WORK_DIR:
            ans_mirror = OPS_DIR / "ansible" / "inventory" / "hosts.yml"
            ans_mirror.parent.mkdir(parents=True, exist_ok=True)
            ans_mirror.write_text(rendered_hosts, encoding="utf-8")

        # 發布至工具鏈端
        tools_conf = (Path(_INIT_WORK_DIR) / "tools" / "conf" / "current.json") if _INIT_WORK_DIR else (OPS_DIR / "tools" / "conf" / "current.json")
        try:
            tools_conf.parent.mkdir(parents=True, exist_ok=True)
            tools_conf.write_text(snapshot_json, encoding="utf-8")
        except OSError as e:
            sys.stderr.write(f"Warning: Failed to write tools snapshot {tools_conf}: {e}\n")

        if args.sync_tools or INSTALLED_TOOLS_CONF_DIR.exists():
            try:
                INSTALLED_TOOLS_CONF_DIR.mkdir(parents=True, exist_ok=True)
                target_installed_conf = INSTALLED_TOOLS_CONF_DIR / "current.json"
                target_installed_conf.write_text(snapshot_json, encoding="utf-8")
                print(f"[✓] Synced snapshot to tools suite: {target_installed_conf}")
            except (PermissionError, OSError) as e:
                print(f"[!] Note: Sudo / write access required to write to {INSTALLED_TOOLS_CONF_DIR}/current.json ({e})")

    print("\n" + "=" * 65)
    if not args.apply:
        print("[!] Dry-run complete. Run with --apply to write changes.")

if __name__ == "__main__":
    main()
