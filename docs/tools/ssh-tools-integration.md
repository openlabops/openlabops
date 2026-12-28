# SSH Tools Integration Guide

OpenLabOps CLI tools delegate SSH authentication directly to native OpenSSH (`~/.ssh/`, `~/.ssh/config`, `ssh-agent`) and never embed private keys (`[INV-02]`). Endpoint keys target `labadmin`, while automation keys target `ansible` with `from="..."` restrictions.
