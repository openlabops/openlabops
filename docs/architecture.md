---
id: architecture
title: System Architecture
sidebar_position: 2
---

# System Architecture

OpenLabOps is a **Zero-Dependency Declarative Homelab Operations Framework** built around two orthogonal separation principles:

1. **Three-Tier SSOT Separation** (`core` / `site` / `node`) mapped across four blast-radius-isolated GitOps repositories.
2. **Four-Tier Code Layering** (`L0 / L1 / L2 / L3`) separating stateless pure functions, orchestration workflows, zero-UI JSON APIs, and least-privilege human UI roles.

```mermaid
flowchart TB
    subgraph Layers["Four-Tier Code Architecture (L0 -> L3)"]
        L3["L3 Human UI Roles<br/>engine/ui/{node,console,admin,wiz}.py<br/>tools/lib/status_ui.py"]
        L2["L2 Zero-UI Headless API / CLI<br/>engine/api/{cli,resp}.py (JSON + CUE)"]
        L1["L1 Orchestration / Business Logic<br/>engine/ops/{base,node,init,fed,ssh_pty,deploy,rotate,probe,sync}.py"]
        L0["L0 Atomic Core (Pure Stdlib)<br/>engine/core/*_core.py + tools/lib/core/*_core.py"]
        L3 --> L2 --> L1 --> L0
    end

    subgraph Federation["4-Repo GitOps Federation"]
        OPS["openlab-operations<br/>Playbooks + Framework (ci-bot: RO)"]
        WF["openlab-workflows<br/>CI/CD + Runner Dispatch"]
        CFG["openlab-configs<br/>CMDB + Node Facts"]
        SEC["openlab-secrets<br/>Public Keys + Encrypted Vault"]
    end

    subgraph Fleet["Managed Flat LAN Fleet (192.168.1.0/24)"]
        N1["Servers<br/>Arch / Debian / Ubuntu / Oracle"]
        N2["Workstations<br/>Boot Sync Guard"]
        N3["Lightweight / Containers<br/>Alpine / Photon / Docker"]
    end

    L1 -->|"Compile hosts.yml"| OPS
    L1 -->|"Dispatch Workflow (ci-bot)"| WF
    WF -->|"Read-Only Checkout"| OPS
    WF -->|"Write Telemetry"| CFG
    WF -->|"Read Key Policies"| SEC
    WF -->|"Ansible over SSH"| Fleet
```

## 1. Repository Topology

```text
openlabops/
├── bin/                        # Control-plane entrypoints (lab-init, lab-node, lab-apply, lab-diff, lab-test)
├── engine/
│   ├── core/                   # L0 pure atomic functions (classifier_core, compiler_core, onboard_core, text_core)
│   ├── ops/                    # L1 orchestration modules (base, node, init, fed, ssh_pty, deploy, rotate, probe, sync)
│   ├── api/                    # L2 zero-UI headless JSON API / CLI (resp, cli)
│   ├── ui/                     # L3 least-privilege role consoles & wizard UI (node, console, admin, wiz)
│   └── *.py / bootstrap_probe.sh  # Compatible CLI facades (initialize, onboard, compiler, classifier, discover)
├── schema/
│   ├── l0_atoms.cue            # L0 primitive validation types
│   ├── l1_domain.cue           # L1 domain structures
│   ├── l2_cli.cue              # L2 JSON API/CLI output contracts
│   └── *.cue                   # Immutable SSOT contracts (invariants, network, roles, keys, nodes)
├── conf/                       # SSOT manifests & dynamic node classification (nodes/*.json)
├── ansible/                    # Stateless playbooks, roles, group_vars, and custom fact modules
├── tools/                      # Zero-dependency endpoint & operator CLI (bin/lab-* & lib/{core/*,status_ui.py})
├── workflows/                  # Gitea Actions workflows & composite actions
├── templates/                  # Downstream federation templates (ansible, configs, workflows)
├── lang/                       # Multi-locale i18n dictionaries (en_US.json, zh_TW.json, ja_JP.json)
└── tests/                      # Unit tests (test_core_units, test_ops_modules, test_api_l2, test_ui_roles) & Docker sandbox
```

## 2. Four-Tier Code Layering (`L0 / L1 / L2 / L3`)

| Layer | Modules | Contract |
| :--- | :--- | :--- |
| **L0 (Atomic Core)** | `engine/core/*_core.py`, `tools/lib/core/*_core.py` | Stateless pure functions. Zero file I/O, zero network, zero ANSI/UI coupling. |
| **L1 (Orchestration)** | `engine/ops/{base,node,init,fed,ssh_pty,deploy,rotate,probe,sync}.py`, `tools/lib/core/lockout.py` | Business workflows composing L0. Returns structured dicts or raises exceptions; zero `argparse`, `sys.exit()`, or ANSI. |
| **L2 (Headless API / CLI)** | `engine/api/{resp,cli}.py` | Zero-UI contract boundary for AI agents, CI workflows, and frontends. Emits pure JSON (`defaults`, `net-detect`, `push-subnets`, `preflight`, `node-decomm`, `lockout`, `nodes`, `fed-diff`). |
| **L3 (Human UI Roles)** | `engine/ui/{node,console,admin,wiz}.py`, `tools/lib/status_ui.py` | Least-privilege role entrypoints invoking L2 only: `node` (read-only base), `console` (`node + pull set`), `admin` (`node + full - pull set`). |

See [Four-Tier Code Layering](./concepts/four-tier-layering.md) for the full module matrix and boundary rules.

## 3. Three-Tier SSOT Separation Model

1. **Tier 1 (`core`): Immutable Framework Specification**
   * Stored in `conf/core.manifest.yml` and `schema/*.cue`.
   * Defines the 4-repository federation topology, canonical key roles (`ansible`, `user`, `git`), security baselines, and CUE validation rules.
2. **Tier 2 (`site`): Site-Specific Declarative Intent**
   * Defined by `conf/openlab.manifest.yml` (or passed via `--manifest`).
   * Captures cluster name, domain, Flat LAN subnet (`192.168.1.0/24`), gateway, admin/ansible usernames, and Gitea endpoint. Generated interactively by `lab-init` inside an isolated `/tmp/lab_init_work_*` workspace (`LAB_INIT_WORK_DIR`), compiled cleanly via `engine/ops/deploy.py`, and pushed via `engine/ops/fed.py`.
3. **Tier 3 (`node`): Dynamic Machine Telemetry Facts**
   * **Inventory Classification (`conf/nodes/*.json`)**: Stores only classification attributes (`os_family`, `distribution`, `role`, `capabilities`). Never stores hardware telemetry (`mac_address`, `cpu_cores`, `memory_mb`).
   * **CMDB Hardware Telemetry (`node-information/node_<hostname>.json`)**: Probed independently by `lab-discover` (`engine/bootstrap_probe.sh`), recording RAM, CPU, disks, Docker containers, listening ports, and `authorized_keys` fingerprints.
   * **Dynamic Compilation**: `engine/classifier.py` + `engine/core/classifier_core.py` (`OS_FAMILY_SIGNATURES`) compile `conf/nodes/*.json` directly into `ansible/inventory/hosts.yml` using pure Python stdlib—zero runtime CUE dependency.

## 4. Four-Repository GitOps Federation & Blast-Radius Isolation

| Repository | Contents | `ci-bot` Permission |
| :--- | :--- | :--- |
| **`openlab-operations`** | Ansible playbooks, roles, framework engine, CLI tools | **Read-Only** (physically barred from mutation) |
| **`openlab-workflows`** | Gitea Actions workflows & composite actions | **Read / Dispatch** |
| **`openlab-configs`** | CMDB `node-information/node_*.json`, package lists, Markdown node manuals | **Write Telemetry** |
| **`openlab-secrets`** | Public keys, endpoint key registries, encrypted secrets | **Read Key Policies** |

## 5. Zero-Dependency Framework & Gitea Act Runner Model

* **100% Python Standard Library (`[INV-01]`)**: Built-in `tools/lib/core/yaml_parser.py` handles YAML parsing without `pyyaml`; `gitea_api.py` uses `urllib.request` without `requests`; `engine/ops/ssh_pty.py` handles PTY SSH without `pexpect`/`paramiko`; `ui_curses.py` uses built-in `curses`.
* **Zero Ansible on Endpoints**: Managed hosts and operator workstations only require Python 3 and OpenSSH. All Ansible playbooks execute centrally inside the **Gitea Act Runner** container (`ansible-core` pre-installed), triggered via `gitea_api.gitea_dispatch()`.
* **Flat LAN & Multi-Distro Support**: `schema/network.cue` enforces standard Flat LAN (`192.168.1.0/24`) boundaries, while `OS_FAMILY_SIGNATURES` natively classifies **Arch Linux**, **Debian**, **Ubuntu**, **Oracle Linux**, **Alpine Linux**, **VMware Photon OS**, and **SUSE** hosts.
