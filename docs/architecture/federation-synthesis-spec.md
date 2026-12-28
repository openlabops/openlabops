# Federation Synthesis & OpenLabOps Distillation Specification

OpenLabOps is distilled from the private upstream hub with a **zero-leakage sanitization gate** (`[INV-12]`):

- No private hostnames, domains, subnets, usernames, public IPs, or keys may appear in `openlabops`.
- Specialized appliance firmware code is excluded rather than renamed with pseudo-tags.
- Generated downstream repositories follow the 4-repo federation (`openlab-operations`, `openlab-workflows`, `openlab-configs`, `openlab-secrets`).
- `ci-bot` uses least-privilege scopes `["write:repository", "read:organization"]` and is restricted via `CI-Dispatchers` to `openlab-workflows` only (`404` on the other three repos).
