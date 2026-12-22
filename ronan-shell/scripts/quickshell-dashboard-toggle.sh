#!/bin/sh
# Toggle the experimental Quickshell dashboard (branch experiment).
# Auto-starts the Quickshell dashboard daemon if it is not yet running.
config="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell/dashboard"
if ! pgrep -u "$(id -u)" -f "qs -p $config" >/dev/null 2>&1; then
    nohup /usr/bin/qs -p "$config" >/dev/null 2>&1 &
    sleep 0.45
fi
exec /usr/bin/qs -p "$config" ipc call dashboard toggle
