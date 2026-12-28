# Ansible Inventory & Variable Resolution Specification

Concrete hosts, IPs, and ports are **never hardcoded in Markdown**. The single source of truth is [conf/openlab.manifest.yml](../../conf/openlab.manifest.yml), combined with dynamic node facts collected into `conf/nodes/*.json` and compiled by [`engine/classifier.py`](../../engine/classifier.py).

---

## 1. Multi-Dimensional Inventory Hierarchy

```text
all
├── hosts (dynamically compiled from conf/nodes/*.json)
└── children
    ├── distros       (archlinux, debian, ubuntu, photonos, alpine, rhel, suse)
    ├── subnets       (flat_lan: 192.168.1.0/24; derived from schema/network.cue)
    ├── capabilities  (docker_hosts, python_hosts)
    ├── dev           (always_online control nodes)
    ├── servers       (always_online managed servers)
    └── desktops      (intermittent endpoints protected by lab-boot-sync)
```

---

## 2. Variable Resolution

- **`group_vars/`**: Shared group defaults (`all.yml`, `servers.yml`, distro groups).
- **`host_vars/`**: Per-host overrides (`host_vars/<hostname>.yml`), automatically taking precedence over `group_vars/`.

---

## 3. Source IP Pinning (`from="..."`)

Per [schema/network.cue](../../schema/network.cue):
- **`push_subnets`**: Managed target CIDRs (default `["192.168.1.0/24"]`).
- **`push_source_ips`**: Actual Push Runner origin IP(s) allowed in `authorized_keys` `from="..."` restrictions (do not equate with `push_subnets`).
