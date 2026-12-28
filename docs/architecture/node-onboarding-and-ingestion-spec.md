# Node Onboarding & Ingestion Specification (`lab-node`)

`bin/lab-node` (`engine/onboard.py`, `engine/ops/node.py`, `engine/ops/ssh_pty.py`) performs interactive or headless node onboarding and decommissioning:

- Validates target hostnames (`is_safe_hostname`) and usernames (`is_safe_username`, `^[a-z_][a-z0-9_-]{0,31}$`) before invoking OpenSSH with `--`.
- Probes live OS and capability facts into `conf/nodes/<hostname>.json` (validated against `#NodesSnapshot` in `schema/nodes.cue`).
- Compiles updated inventory dynamically via `engine/classifier.py`.
- Supports safe decommissioning (`engine/api/cli.py node-decomm --dry-run`) without leaking L1 `print()` output.
