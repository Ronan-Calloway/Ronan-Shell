#!/bin/sh
# Toggle modern Quickshell hierarchical popup menus (Apps, DB, Nix, BSD, Kali).
kind="${1:-launcher}"
config="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell/menus"
if ! pgrep -u "$(id -u)" -f "qs -p $config" >/dev/null 2>&1; then
    nohup /usr/bin/qs -p "$config" >/dev/null 2>&1 &
    sleep 0.45
fi
exec /usr/bin/qs -p "$config" ipc call menus toggle "$kind"

