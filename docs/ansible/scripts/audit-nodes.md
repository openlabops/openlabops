# Linux Node Audit Script (`audit-node-linux.py`)

[`ansible/scripts/audit-node-linux.py`](../../../ansible/scripts/audit-node-linux.py) is a zero-dependency Python 3 telemetry collector that gathers OS, CPU, memory, disk, Docker, and SSH `authorized_keys` facts as structured JSON.

- Executed via [`update-node-docs.yml`](../../../ansible/playbooks/update-node-docs.yml) and `lab-discover`.
- Output feeds CMDB node records and Markdown manual rendering (`render-node-doc`).
