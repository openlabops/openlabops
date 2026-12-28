# -*- coding: utf-8 -*-
"""
OpenLabOps - L0 節點分類原子規則模組 (classifier_core)
純函式、無狀態、零檔案 I/O、零 CLI 耦合。
"""

# 預定義已知網段別名 (嚴格對齊 schema/network.cue 與 manifest)
KNOWN_SUBNETS = {
    "192.168.1.0/24": "flat_lan",
    "172.28.0.0/16": "service_lan",
}

OS_FAMILY_SIGNATURES = (
    ("PhotonOS", ("photon",)),
    ("Linux", ("linux_bsd",)),
    ("ArchLinux", ("arch",)),
    ("Debian", ("debian", "ubuntu")),
    ("OracleLinux", ("oracle", "rhel", "centos", "rocky")),
    ("Alpine", ("alpine",)),
    ("Suse", ("suse",)),
)


def detect_node_type_and_category(hname, ip, data=None, manifest_meta=None):
    """
    依系統遙測事實與 Manifest 宣告自動辨識節點類別 (Appliance / Dev / Desktop / Server)，零寫死主機名 [INV-03]。
    """
    data = data or {}
    manifest_meta = manifest_meta or {}
    sys_info = data.get("system", {})
    node_type = str(data.get("node_type") or data.get("appliance_type") or "").lower()
    os_str = str(sys_info.get("os") or data.get("distribution") or "").lower()
    hypervisor_str = str(sys_info.get("hypervisor") or "").lower()
    existing_dist = data.get("distribution") or sys_info.get("distribution") or sys_info.get("os")
    existing_os_fam = data.get("os_family")
    m_cat = data.get("node_category") or manifest_meta.get("category")
    m_sub = manifest_meta.get("subgroup", "")
    m_roles = manifest_meta.get("roles", [])

    # 3. 本專案開發與控制台 (Dev Control Stations, always_online: True)
    if m_cat == "dev":
        dist = existing_dist or ("Arch Linux" if "arch" in hname.lower() else "Ubuntu 24.04 LTS")
        os_fam = existing_os_fam or ("ArchLinux" if "arch" in dist.lower() else "Debian")
        return {
            "node_category": "dev",
            "always_online": True,
            "is_immutable": False,
            "appliance_type": "none",
            "key_profile": "standard",
            "os_family": os_fam,
            "distribution": dist
        }

    # 4. 個人管理工作站 / 非常態在線桌面 (Desktops, always_online: False)
    if m_cat == "desktop":
        return {
            "node_category": "desktop",
            "always_online": False,
            "is_immutable": False,
            "appliance_type": "none",
            "key_profile": "standard",
            "os_family": existing_os_fam or "Linux",
            "distribution": existing_dist or "Linux Workstation"
        }

    # 5. 常規 Linux 伺服器 (Servers, always_online: True)
    if "gateways" in m_roles or m_sub == "linux_bsd":
        return {
            "node_category": "server",
            "always_online": True,
            "is_immutable": False,
            "appliance_type": "none",
            "key_profile": "standard",
            "os_family": "Linux",
            "distribution": sys_info.get("os") or existing_dist or "Generic Linux"
        }
    if m_sub == "photonos" or "photon" in os_str:
        return {
            "node_category": "server",
            "always_online": True,
            "is_immutable": False,
            "appliance_type": "none",
            "key_profile": "standard",
            "os_family": "PhotonOS",
            "distribution": existing_dist or "VMware Photon OS"
        }
    if m_sub in ("cloud", "remote") or "oracle" in os_str:
        return {
            "node_category": "server",
            "always_online": True,
            "is_immutable": False,
            "appliance_type": "none",
            "key_profile": "standard",
            "os_family": "OracleLinux",
            "distribution": existing_dist or "Oracle Linux 9"
        }

    dist_lower = (existing_dist or os_str or "").lower()
    os_f = existing_os_fam or "Linux"
    for os_family_name, tokens in OS_FAMILY_SIGNATURES:
        if any(tok in dist_lower for tok in tokens):
            os_f = os_family_name
            break

    return {
        "node_category": "server",
        "always_online": True,
        "is_immutable": False,
        "appliance_type": "none",
        "key_profile": "standard",
        "os_family": os_f,
        "distribution": existing_dist or os_f
    }


def classify_node(hname, data=None, manifest_meta=None):
    """
    封裝對齊：依遙測事實識別單一節點之屬性與分類特徵 [INV-03, INV-04]
    """
    data = data or {}
    ip = data.get("primary_ip") or data.get("ansible_host") or ""
    return detect_node_type_and_category(hname, ip, data=data, manifest_meta=manifest_meta)


def classify_nodes(nodes, dynamic_subnets=None):
    """
    對節點進行多維預分類（純函式，零檔案 I/O）：
    1. Distro groups: 僅包含 node_category == 'server' 之可變伺服器 (隔離韌體與 hypervisors)
    2. Subnet groups: 依網路拓撲分組 (service_lan, wg_lan, openlab_mesh, etc.)
    3. Capability groups: 依運行能力分組 (docker_hosts, gateways)
    4. Appliances: 依設備類別分組 (storage, hypervisors, etc.)
    5. Endpoints: 工作站端點
    """
    dyn_subnets = dynamic_subnets or {}
    classified = {
        "all_hosts": {},
        "distros": {},
        "subnets": {},
        "capabilities": {
            "docker_hosts": [],
            "gateways": []
        },
        "dev": [],
        "servers": [],
        "desktops": [],
        "appliances": {
            
            "hypervisors": []
        },
        "endpoints": []
    }

    for n in nodes:
        name = n["hostname"]
        ip = n.get("primary_ip", "")
        if not ip:
            continue

        classified["all_hosts"][name] = ip

        cat = n.get("node_category", "server")
        app_t = n.get("appliance_type", "none")

        if cat == "dev":
            classified["dev"].append(name)
            os_f = n.get("os_family", "Linux").lower()
            grp = "archlinux" if "arch" in os_f else "debian"
            if grp not in classified["distros"]:
                classified["distros"][grp] = []
            if name not in classified["distros"][grp]:
                classified["distros"][grp].append(name)

        elif cat in ("desktop", "endpoint"):
            classified["desktops"].append(name)
            classified["endpoints"].append(name)

        elif cat == "server":
            classified["servers"].append(name)
            os_f = n.get("os_family", "Linux").lower()
            if "photon" in os_f:
                grp = "photonos"
            elif "linux_bsd" in os_f:
                grp = "linux_bsd"
            elif "arch" in os_f:
                grp = "archlinux"
            elif "debian" in os_f or "ubuntu" in os_f:
                grp = "debian"
            elif "oracle" in os_f or "redhat" in os_f or "rhel" in os_f or "rocky" in os_f:
                grp = "rhel"
            elif "alpine" in os_f:
                grp = "alpine"
            elif "suse" in os_f:
                grp = "suse"
            else:
                grp = "linux_other"

            if grp not in classified["distros"]:
                classified["distros"][grp] = []
            classified["distros"][grp].append(name)

        # 2. Subnet 分類 (全體節點拓撲對齊)
        sub_cidr = n.get("subnet_cidr", "")
        sub_alias = dyn_subnets.get(sub_cidr) or KNOWN_SUBNETS.get(sub_cidr)
        if not sub_alias and sub_cidr:
            clean_sub = sub_cidr.split("/")[0].replace(".", "_")
            sub_alias = f"subnet_{clean_sub}"
        elif not sub_alias:
            sub_alias = "unknown_net"

        if sub_alias not in classified["subnets"]:
            classified["subnets"][sub_alias] = []
        classified["subnets"][sub_alias].append(name)

        # 3. Capabilities 分類
        caps = n.get("capabilities", {})
        if caps.get("has_docker"):
            classified["capabilities"]["docker_hosts"].append(name)
        if ".254" in ip or (n.get("hostname") or "").lower() == "gateway" or caps.get("is_gateway"):
            classified["capabilities"]["gateways"].append(name)

    return classified


def render_hosts_yaml(classified, engine_label="OpenLabOps"):
    """產出符合 Ansible 規範之標準 hosts.yml（純函式，零檔案 I/O）"""
    lines = [
        "---",
        "# ==============================================================================",
        "# Ansible Inventory: hosts.yml",
        f"# Auto-generated by {engine_label} Classifier Engine",
        "# Pre-classification: Distros, Subnets, and Capability Groups",
        "# Strict Appliance & Immutable Hypervisor Isolation Applied",
        "# ==============================================================================",
        "all:",
        "  hosts:"
    ]

    # 全體獨立主機映射
    for name, ip in sorted(classified["all_hosts"].items()):
        lines.append(f"    {name}:")
        lines.append(f"      ansible_host: {ip}")
        if name == "localhost" or ip == "127.0.0.1":
            lines.append("      ansible_connection: local")

    lines.append("")
    lines.append("  children:")

    # 1. Distros (僅限常態伺服器)
    lines.append("    # ==========================================================================")
    lines.append("    # 1. 作業系統分類群組 (僅限常態伺服器 servers，隔離嵌入式與 Hypervisors)")
    lines.append("    # ==========================================================================")
    lines.append("    distros:")
    lines.append("      children:")
    for grp, hlist in sorted(classified["distros"].items()):
        lines.append(f"        {grp}:")
        lines.append("          hosts:")
        for h in sorted(hlist):
            lines.append(f"            {h}:")

    # 2. Subnets
    lines.append("")
    lines.append("    # ==========================================================================")
    lines.append("    # 2. 網路拓撲與服務網段群組 (Subnet & Network Groups)")
    lines.append("    # ==========================================================================")
    lines.append("    subnets:")
    lines.append("      children:")
    for grp, hlist in sorted(classified["subnets"].items()):
        lines.append(f"        {grp}:")
        lines.append("          hosts:")
        for h in sorted(hlist):
            lines.append(f"            {h}:")

    # 3. Capabilities
    lines.append("")
    lines.append("    # ==========================================================================")
    lines.append("    # 3. 節點運行能力群組 (Capability Groups: docker, gateways)")
    lines.append("    # ==========================================================================")
    lines.append("    capabilities:")
    lines.append("      children:")
    for grp, hlist in sorted(classified["capabilities"].items()):
        if hlist:
            lines.append(f"        {grp}:")
            lines.append("          hosts:")
            for h in sorted(hlist):
                lines.append(f"            {h}:")

    # 4. 相容性群組 (Role & Appliance Compatibility Groups)
    lines.append("")
    lines.append("    # ==========================================================================")
    lines.append("    # 4. 角色與設備相容群組 (Role & Appliance Compatibility Groups)")
    lines.append("    # ==========================================================================")
    if classified["dev"]:
        lines.append("    dev:")
        lines.append("      hosts:")
        for h in sorted(classified["dev"]):
            lines.append(f"        {h}:")

    lines.append("    servers:")
    lines.append("      children:")
    lines.append("        distros:")

    lines.append("    appliances:")
    lines.append("      children:")
    for app_grp, hlist in sorted(classified["appliances"].items()):
        if hlist:
            lines.append(f"        {app_grp}:")
            lines.append("          hosts:")
            for h in sorted(hlist):
                lines.append(f"            {h}:")

    if classified["desktops"]:
        lines.append("    desktops:")
        lines.append("      hosts:")
        for h in sorted(classified["desktops"]):
            lines.append(f"        {h}:")

    if classified["endpoints"]:
        lines.append("    endpoints:")
        lines.append("      children:")
        if classified["desktops"]:
            lines.append("        desktops:")
        else:
            lines.append("      hosts:")
            for h in sorted(classified["endpoints"]):
                lines.append(f"        {h}:")

    lines.append("")
    return "\n".join(lines) + "\n"
