# Template Compiler & Neutral Roles Specification

`engine/compiler.py` renders neutral templates (`templates/`) with site-specific parameters from `conf/openlab.manifest.yml` to produce downstream Ansible configs, manifests, and workflows.

- **7 Neutral Roles** (`schema/roles.cue`): `baseline`, `users`, `dotfiles`, `tools`, `docker_runtime`, `ssh_keys`, `kde_profile`.
- **No Monolithic `site.yml`**: Playbooks compose only the roles required for a given lifecycle task.
- **L2 Contracts** (`schema/l2_cli.cue`): Standardizes JSON outputs including `#EngineApiResponse`, `#PullOutput`, and `#ExportOutput`.
