#!/bin/sh
# Toggle the Quickshell dashboard via the unified host.
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
target="$host"
[ -f "$host/shell.qml" ] || target="$host/dashboard"
sh "$(dirname "$0")/quickshell-ready.sh" "$target" dashboard || exit $?
exec /usr/bin/qs -p "$target" ipc call dashboard toggle
