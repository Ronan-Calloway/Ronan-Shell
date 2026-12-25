#!/bin/sh
# Toggle compact Quickshell Waybar popups (volume / wifi).
MODE="${1:-volume}"
RUNTIME="${XDG_RUNTIME_DIR:-/tmp}/ronan-shell"
mkdir -p "$RUNTIME" 2>/dev/null || true

if ! pgrep -u "$(id -u)" -f 'quickshell/bar-popups' >/dev/null 2>&1; then
    systemd-run --user --unit=ronan-qs-bar-popups-live /usr/bin/qs -p "$HOME/.config/ronan-shell/quickshell/bar-popups" >/dev/null 2>&1
    sleep 0.35
fi

printf '%s|%s\n' "$MODE" "$(date +%s%N)" > "$RUNTIME/qs-bar-popup.cmd"

