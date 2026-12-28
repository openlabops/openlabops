---
id: lab-compiler
title: "Manifest Compiler (lab-diff & lab-apply)"
sidebar_position: 4
---

# `lab-diff` & `lab-apply` — Declarative Manifest Compiler

**Entrypoints:** `bin/lab-diff`, `bin/lab-apply` → **Layers:** `engine/compiler.py` (CLI facade), `engine/core/compiler_core.py` (L0), `engine/ops/sync.py` (L1), `engine/api/cli.py fed-diff` (L2 JSON)

The manifest compiler renders Jinja2-style templates from `templates/` against a site manifest (`conf/openlab.manifest.yml` or `--manifest FILE`) and synchronizes downstream federation repositories.

## `lab-diff`

Compares rendered templates against current downstream federation repositories in dry-run mode without writing any files.

```bash
lab-diff [--manifest FILE] [--dest-prefix PREFIX] [--base-dir DIR]
```

## `lab-apply`

`bin/lab-apply` invokes `engine/compiler.py --apply` directly—it renders and writes `group_vars/all.yml`, `ansible/inventory/hosts.yml`, `ssh-config`, `backup_profiles.yml`, and Gitea Actions workflows to the target downstream directory tree. To perform a dry-run comparison without writing files, use `lab-diff`.

```bash
lab-apply [--manifest FILE] [--site NAME] [--dest-prefix PREFIX]
          [--base-dir DIR] [--create-dest-dirs] [--ops-internal]
          [--full-federation] [--ssh-config-only]
```

| Flag | Description |
| :--- | :--- |
| `--manifest FILE` | Path to the site YAML manifest. |
| `--site NAME` | Site overlay name (default: auto-detected from manifest cluster name). |
| `--dest-prefix PREFIX` | Downstream repository prefix (e.g., `openlab-`). |
| `--base-dir DIR` | Target parent directory containing `<prefix>operations`, `<prefix>configs`, `<prefix>secrets`, `<prefix>workflows`. |
| `--create-dest-dirs` | Create target downstream directories if they do not yet exist. |
| `--ops-internal` | Apply rendered files directly into internal repository paths (skipped during `lab-init`, which compiles into `/tmp`). |
| `--full-federation` | Synchronize all non-template federation core code and overlays across downstream repositories. |
| `--ssh-config-only` | Only render `ssh_config.j2` targets into configs and secrets repositories. |
