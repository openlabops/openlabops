# Playbook Parameterized Abstraction Specification

All playbooks and reusable composite actions avoid hardcoded site hostnames, domains, IPs, or key filenames:

- Canonical key roles (`ansible`, `user`, `git`) are mapped in `conf/openlab.manifest.yml` and validated by `schema/keys.cue`.
- Network CIDRs and `push_subnets` / `push_source_ips` boundaries are validated by `schema/network.cue`.
- Gitea Actions inputs are validated via `Validate dispatch inputs` allowlist regexes before being passed to Ansible.
