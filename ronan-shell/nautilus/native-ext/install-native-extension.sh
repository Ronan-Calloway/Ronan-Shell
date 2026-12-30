#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SO_FILE="${SCRIPT_DIR}/build/libnautilus-ronan-power.so"
DEST="/usr/lib/nautilus/extensions-4/libnautilus-ronan-power.so"

if [[ "${1:-}" == "--uninstall" ]]; then
    sudo rm -f "$DEST"
    nautilus -q >/dev/null 2>&1 || true
    echo "Removed $DEST and restarted Nautilus."
    exit 0
fi

make -C "$SCRIPT_DIR"
sudo install -Dm755 "$SO_FILE" "$DEST"
nautilus -q >/dev/null 2>&1 || true
echo "Installed $DEST and restarted Nautilus."

