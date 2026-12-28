#!/usr/bin/env bash
# ==============================================================================
# OpenLabOps Pull Mode Tool Installer (scripts/install-pull-tool.sh)
# Usage:
#   curl -fsSL <URL>/install-pull-tool.sh | sudo bash
#
# Installs isolated pinned full `ansible` into /usr/local/bin/openlab/venv
# (never touches system Python) and links lab-pull / lab-export into
# /usr/local/bin/. Safe to re-run (idempotent).
# ==============================================================================
set -euo pipefail

PREFIX="${LAB_PREFIX:-openlab}"
ANSIBLE_VERSION="${ANSIBLE_VERSION:-11.4.0}"
INSTALL_ROOT="/usr/local/bin/${PREFIX}"
VENV_DIR="${INSTALL_ROOT}/venv"
BIN_DIR="/usr/local/bin"

require_cmd() {
    if ! command -v "$1" >/dev/null 2>&1; then
        echo "[ERROR] Missing required command: $1" >&2
        exit 1
    fi
}

require_cmd python3
require_cmd git
require_cmd ssh

if [ "$(id -u)" -ne 0 ]; then
    echo "[ERROR] Please run as root (e.g. sudo bash)." >&2
    exit 1
fi

mkdir -p "${INSTALL_ROOT}"

if [ ! -x "${VENV_DIR}/bin/ansible-playbook" ]; then
    echo "[*] Creating isolated venv at ${VENV_DIR}..."
    python3 -m venv "${VENV_DIR}"
    echo "[*] Installing pinned full ansible==${ANSIBLE_VERSION} inside ${VENV_DIR}..."
    "${VENV_DIR}/bin/pip" install --upgrade pip
    "${VENV_DIR}/bin/pip" install "ansible==${ANSIBLE_VERSION}"
else
    echo "[OK] Existing venv detected at ${VENV_DIR}; skipping reinstall."
fi

for tool in lab-pull lab-export; do
    src="${INSTALL_ROOT}/bin/${tool}"
    dst="${BIN_DIR}/${tool}"
    if [ -e "${src}" ]; then
        ln -sfn "${src}" "${dst}"
        chmod +x "${src}"
        echo "[OK] Linked ${dst} -> ${src}"
    else
        echo "[WARN] ${src} not found yet; sync tools repo to complete linking."
    fi
done

echo "[✓] Pull tool bootstrap complete (${VENV_DIR})."
