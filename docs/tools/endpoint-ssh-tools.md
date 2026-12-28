# Endpoint SSH Key Utilities

- `tools/bin/generate-host-ssh-key` — Generates per-endpoint Ed25519 keypairs and registers public keys.
- `tools/bin/revoke-host-ssh-key` — Revokes endpoint public keys across the fleet.
- `tools/bin/clean-authorized-keys` — Audits and cleans unauthorized/stale `authorized_keys` entries.
- `tools/bin/sync-ssh-config` / `tools/bin/sync-ssh-keys` — Synchronizes SSH client config and keys.
