#!/bin/sh
# Toggle compact Quickshell Waybar popups (volume / wifi) via the unified host.
MODE="${1:-volume}"
RUNTIME="${XDG_RUNTIME_DIR:-/tmp}/ronan-shell"
HOST="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
mkdir -p "$RUNTIME" 2>/dev/null || true

if [ -f "$HOST/shell.qml" ]; then
    if ! pgrep -u "$(id -u)" -f "^/usr/bin/qs -p $HOST\$" >/dev/null 2>&1; then
        systemctl --user reset-failed ronan-qs-host-live.service 2>/dev/null || true
        systemd-run --user --unit=ronan-qs-host-live /usr/bin/qs -p "$HOST" >/dev/null 2>&1
        sleep 0.5
    fi
elif ! pgrep -u "$(id -u)" -f 'quickshell/bar-popups' >/dev/null 2>&1; then
    systemd-run --user --unit=ronan-qs-bar-popups-live /usr/bin/qs -p "$HOST/bar-popups" >/dev/null 2>&1
    sleep 0.35
fi

printf '%s|%s\n' "$MODE" "$(date +%s%N)" > "$RUNTIME/qs-bar-popup.cmd"

