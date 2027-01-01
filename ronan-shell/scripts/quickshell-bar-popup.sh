#!/bin/sh
# Toggle compact Quickshell bar popups (volume / wifi) via the unified host.
MODE="${1:-volume}"
RUNTIME="${XDG_RUNTIME_DIR:-/tmp}/ronan-shell"
HOST="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
mkdir -p "$RUNTIME" 2>/dev/null || true

target="$HOST"
[ -f "$HOST/shell.qml" ] || target="$HOST/bar-popups"
sh "$(dirname "$0")/quickshell-ready.sh" "$target" || exit $?

if timeout 1s /usr/bin/qs -p "$target" ipc call bar-popups toggle "$MODE" >/dev/null 2>&1; then
    exit 0
fi
printf '%s|%s\n' "$MODE" "$(date +%s%N)" > "$RUNTIME/qs-bar-popup.cmd"
