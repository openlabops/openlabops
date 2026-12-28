# Testing Sandbox & Dagger Environment Specification

All integration tests drive actual production tools directly (`[INV-09]`) inside isolated ephemeral workspaces (`[INV-11]`) with decoupled sandbox domains (`mock-gitea`, `gitea.mock`).

- **Unit Tests**: `python3 -m unittest discover -s tests/unit -t .` (`84` tests passing in `openlabops`).
- **Schema Validation**: `cue vet ./schema/` and `cue vet -d '#NodesSnapshot' ./schema/ conf/nodes/current.json`.
- **Docker Sandbox (`lab-test`)**: `tests/sandbox/docker-compose.yml` boots `mock-console`, `mock-gitea`, Act Runner, and multi-distro targets (`arch`, `debian`, `alpine`, `photon`, `oracle`).
- **Dagger E2E**: `tests/e2e/test_dagger.py`.
- **DR Drill**: `tests/sandbox/dr_drill.sh` verifies backup → wipe → `restore-node.yml` with SHA-256 parity.
