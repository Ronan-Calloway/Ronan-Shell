#!/bin/sh
# Toggle compact Quickshell Waybar popups (volume / wifi).
MODE="${1:-volume}"
RUNTIME="${XDG_RUNTIME_DIR:-/tmp}/ronan-shell"
mkdir -p "$RUNTIME" 2>/dev/null || true

if ! systemctl --user is-active --quiet ronan-qs-bar-popups-live.service 2>/dev/null; then
    systemd-run --user --unit=ronan-qs-bar-popups-live /usr/bin/qs -p "$HOME/.config/ronan-shell/quickshell/bar-popups" >/dev/null 2>&1
    sleep 0.35
fi

printf '%s|%s\n' "$MODE" "$(date +%s%N)" > "$RUNTIME/qs-bar-popup.cmd"

