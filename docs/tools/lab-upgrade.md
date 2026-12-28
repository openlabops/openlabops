# `lab-upgrade` — Multi-Node Package Upgrade Runner

`tools/bin/lab-upgrade` (`tools/lib/lab_upgrade.py` + `tools/lib/core/upgrade_core.py`) performs parallel or serial native package upgrades across managed nodes, aggregates errors, and alerts on reboot requirements without auto-rebooting.
