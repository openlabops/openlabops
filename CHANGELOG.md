# Changelog

All notable changes to OpenLabOps will be documented in this file.

## [1.2.0] - 2026-12-28

### Added & Changed
- **Strict L0 / L1 / L2 / L3 Four-Tier Layering**:
  - **L0 (`engine/core/*_core.py`, `tools/lib/core/*_core.py`)**: Pure stateless atomic modules including `classifier_core.py` (`OS_FAMILY_SIGNATURES`), `compiler_core.py`, `onboard_core.py`, `text_core.py`, `status_core.py` (zero ANSI), `upgrade_core.py` (`build_remote_upgrade_command`), `validators_core.py` (`compute_git_blob_sha`), and `export_core.py`.
  - **L1 (`engine/ops/`)**: 9 pure orchestration modules (`base`, `node`, `init`, `fed`, `ssh_pty`, `deploy`, `rotate`, `probe`, `sync`) with zero ANSI, zero UI, and zero `argparse`.
  - **L2 (`engine/api/`)**: Zero-UI headless JSON API (`resp.py`, `cli.py` with 8 subcommands) plus zero-dependency stdlib HTTP JSON server (`http.py`: `/health`, `/api/v1/<action>`).
  - **L3 (`engine/ui/`, `tools/lib/status_ui.py`)**: Least-privilege role consoles (`node`, `console`, `admin`) invoking L2 only, plus shared `wiz.py`.
- **Symmetric Pull Mode & KDE Profile**:
  - Added `tools/lib/lab_pull.py` (sparse-checkout `--depth 1 --filter=blob:none` + isolated venv + `synced_ok`), `tools/lib/lab_export.py` (allowlisted config export), `ansible/roles/kde_profile/`, and `ansible/playbooks/desktop-kde-setup.yml`.
- **Schema & Verification**:
  - Added layered CUE schemas (`schema/l0_atoms.cue`, `schema/l1_domain.cue`, `schema/l2_cli.cue`) and unit test suites (`test_ops_modules.py`, `test_api_l2.py`, `test_ui_roles.py`, `test_pull_export.py`) — 77/77 passing under Docker (`sandbox-mock-debian`).

### Fixed
- Fixed Python 3.11 eager-annotation imports (`Path`, `Any`, `Dict`) in `engine/ui/wiz.py` and `engine/ops/fed.py`.
- Fixed `is_openlab_mode()` in distilled `engine/ops/base.py` so repo-directory-independent detection works cleanly in Docker/CI.

## [1.0.4] - 2026-11-26

### Fixed
- **CMDB Node Facts OS & Package Manager Classification (`config.py`, `gitea_api.py`)**: Parse nested `system.os` and `network_interfaces` fields from CMDB audit JSON files instead of falling back to `Linux / apt`; default unknown package managers to `generic`.
- **IP & Hostname Normalization Deduplication (`config.py`, `gitea_api.py`)**: Deduplicate and merge duplicate node entries sharing the same normalized shortname or resolved IP without losing classification or hardware fields.
- **Live Telemetry Self-Correction (`live_probe.py`)**: Return live-detected `os` and `package_manager` from both Python and POSIX shell probes so `lab-status` always displays verified Ground Truth.
- **Key Rotation Persistence & Tool Hardening**: Enforce secrets-push-before-old-key-removal ordering in `rotate-*-keys.yml.j2`, atomic `0o600` writes and path-traversal validation in `sync_ssh_keys.py`, fail-closed `git status` checks in `lab_git_watch.py`, and distillation integrity checks in `engine/compiler.py`.

### Changed
- Bumped OpenLabOps release version SSOT (`VERSION`, `tools/VERSION`, `FALLBACK_VERSION`) to `1.0.4`.

## [1.0.0] - 2026-11-17

### Changed
- Aligned `scripts/install.sh` with the system-wide installation specification (`/usr/local/bin/openlab` + `/usr/local/bin/` symlinks) and strict root/sudo privilege enforcement
- Updated version SSOT (`VERSION`, `tools/VERSION`, `FALLBACK_VERSION`) to `1.0.0`
- Replaced `StrictHostKeyChecking=no` with `StrictHostKeyChecking=accept-new` in GitHub audit probe and Git key rotation workflow templates
- Updated `bin/lab-test --kvm` stub to exit non-zero with an explicit unsupported notice instead of silently succeeding
- Masked `ci-bot` token in `engine/initialize.py` terminal output and aligned storage path display to `/usr/local/bin/openlab/.gitea_token (mode 0600)`
- Enforced non-zero exit (`2`) on unknown commands/flags in `lab-tools`

### Added
- Standardized `-v` / `--version` and `prog` CLI metadata across all `bin/*` and `tools/bin/*` entrypoints
- Full i18n coverage (`en_US` default, `zh_TW`, `ja_JP`) for `lab-node`, `lab-boot-sync`, `lab-man`, and `lab-test`
- SemVer pre-release parsing and unit tests in `tools/lib/core/version.py` and `tests/unit/test_core_units.py`
- CUE schema validation and CLI `--version` / `--help` smoke checks in `.github/workflows/ci.yml`

### Fixed
- Fixed remote version lookup in `tools/lib/core/version.py` to probe both `openlab-operations` and `openlabops`
- Added SHA256 verification for `act_runner` binary and non-root `runner` user (`0750` permissions) in `extensions/containers/gitea-runner/Dockerfile`
- Fixed 84 broken relative links in `docs/zh_TW/`
- Deduplicated token lookup and install path logic in `ansible/scripts/post-push-trigger.sh` and `tools/lib/sync_ops_tools.py`

## [0.4.0] - 2026-11-16

### Added
- Zero-dependency Python standard library CLI toolchain (`bin/lab-*` & `tools/bin/lab-*`)
- Flat LAN (`192.168.1.0/24` example) schema validation via CUE (`schema/*.cue`)
- Three-tier manifest & node telemetry architecture (`conf/core.manifest.yml`, `conf/openlab.manifest.yml`, `conf/nodes/*.json`)
- Boot-time key sync service (`lab-boot-sync`) and lockout guard (`tools/lib/core/lockout.py`)
- Internationalization dictionaries (`lang/en_US.json`, `lang/zh_TW.json`, `lang/ja_JP.json`) with `en_US` as default locale
- GitHub Actions CI workflow (`.github/workflows/ci.yml`)

### Fixed
- Default locale aligned to `en_US` for OpenLabOps (`tools/lib/core/i18n.py`, `engine/initialize.py`, `tools/conf/tools.config.json`)
- Deduplicated repeated placeholder CIDRs across playbooks and documentation
- Fixed `lab-man` manual directory fallback resolution
