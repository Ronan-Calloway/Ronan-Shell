#!/bin/sh
# Toggle Quickshell Minimalist Mod+Space Launcher.
config="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell/mini-launcher"
if ! pgrep -u "$(id -u)" -f "qs -p $config" >/dev/null 2>&1; then
    if command -v systemd-run >/dev/null 2>&1; then
        systemctl --user reset-failed ronan-qs-mini-launcher-live.service 2>/dev/null || true
        systemd-run --user --unit=ronan-qs-mini-launcher-live /usr/bin/qs -p "$config" >/dev/null 2>&1
    else
        nohup /usr/bin/qs -p "$config" >/dev/null 2>&1 &
    fi
    i=0
    while [ "$i" -lt 20 ]; do
        if /usr/bin/qs -p "$config" ipc call minilauncher isOpen >/dev/null 2>&1; then
            break
        fi
        sleep 0.1
        i=$((i + 1))
    done
fi
exec /usr/bin/qs -p "$config" ipc call minilauncher toggle

