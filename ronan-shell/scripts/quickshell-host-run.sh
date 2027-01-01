#!/bin/sh
# Run in the foreground so systemd supervises the actual Quickshell process.
set -eu
config="$HOME/.config/ronan-shell"

backend() {
    if [ -r "$config/$1-backend" ]; then
        tr -d '[:space:]' < "$config/$1-backend"
    else
        printf '%s' "${2:-quickshell}"
    fi
}

# Read persisted bar, dock, and widgets preferences on every restart.
flags=$(/usr/bin/python3 - "$config/shell-settings.json" <<'PY'
import json
import sys

try:
    with open(sys.argv[1], encoding="utf-8") as settings:
        config = json.load(settings)
except (OSError, ValueError):
    config = {}
if not isinstance(config, dict):
    config = {}

def enabled(name):
    section = config.get(name)
    return int(not isinstance(section, dict) or bool(section.get("enabled", True)))

print(enabled("bar"), enabled("dock"), enabled("widgets"))
PY
)
set -- $flags
RONAN_QS_ENABLE_BAR=0
RONAN_QS_ENABLE_NOTIFICATIONS=0
RONAN_QS_ENABLE_OSD=0
RONAN_QS_ENABLE_DASHBOARD=0
RONAN_QS_ENABLE_DOCK=0
RONAN_QS_ENABLE_WIDGETS=0
[ "$1" = 1 ] && [ "$(backend bar quickshell)" = quickshell ] && RONAN_QS_ENABLE_BAR=1
[ "$(backend notifications quickshell)" = quickshell ] && RONAN_QS_ENABLE_NOTIFICATIONS=1
[ "$(backend osd quickshell)" = quickshell ] && RONAN_QS_ENABLE_OSD=1
[ "$(backend dashboard "${RONAN_DASHBOARD_BACKEND:-quickshell}")" = quickshell ] && RONAN_QS_ENABLE_DASHBOARD=1
[ "$2" = 1 ] && [ "$(backend dock quickshell)" = quickshell ] && RONAN_QS_ENABLE_DOCK=1
[ "$3" = 1 ] && [ "$(backend widgets quickshell)" = quickshell ] && RONAN_QS_ENABLE_WIDGETS=1
export RONAN_QS_ENABLE_BAR RONAN_QS_ENABLE_NOTIFICATIONS RONAN_QS_ENABLE_OSD
export RONAN_QS_ENABLE_DASHBOARD RONAN_QS_ENABLE_DOCK RONAN_QS_ENABLE_WIDGETS
exec /usr/bin/qs --no-duplicate -p "$config/quickshell"
