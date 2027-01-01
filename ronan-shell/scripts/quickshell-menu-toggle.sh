#!/bin/sh
# Toggle modern Quickshell hierarchical popup menus (Apps, DB, Nix, BSD, Kali).
kind="${1:-launcher}"
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
target="$host"
if [ ! -f "$host/shell.qml" ]; then
    target="$host/menus"
fi
sh "$(dirname "$0")/quickshell-ready.sh" "$target" menus || exit $?
exec /usr/bin/qs -p "$target" ipc call menus toggle "$kind"

