# Endpoint Bootstrap (`endpoint-setup.yml`)

[`ansible/playbooks/endpoint-setup.yml`](../../../ansible/playbooks/endpoint-setup.yml) bootstraps managed endpoint workstations with the zero-dependency `openlab-tools` CLI toolchain.

- For symmetric **Pull mode** workstations, use `scripts/install-pull-tool.sh` (installs pinned full `ansible==11.4.0` inside `/usr/local/bin/openlab/venv`) together with `lab-pull` and `lab-export`.
- For developer workstations and CI sandboxes, use `./bin/lab-dev-setup` ([`ansible/playbooks/dev-environment.yml`](../../../ansible/playbooks/dev-environment.yml)).
