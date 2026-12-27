#!/bin/sh
# Toggle Quickshell Minimalist Mod+Space Launcher.
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
target="$host"
if [ ! -f "$host/shell.qml" ]; then
    target="$host/mini-launcher"
fi
if ! pgrep -u "$(id -u)" -f "^/usr/bin/qs -p $target\$" >/dev/null 2>&1; then
    if command -v systemd-run >/dev/null 2>&1; then
        systemctl --user reset-failed ronan-qs-host-live.service 2>/dev/null || true
        systemd-run --user --unit=ronan-qs-host-live /usr/bin/qs -p "$target" >/dev/null 2>&1
    else
        nohup /usr/bin/qs -p "$target" >/dev/null 2>&1 &
    fi
    i=0
    while [ "$i" -lt 25 ]; do
        if /usr/bin/qs -p "$target" ipc call minilauncher isOpen >/dev/null 2>&1; then
            break
        fi
        sleep 0.1
        i=$((i + 1))
    done
fi
exec /usr/bin/qs -p "$target" ipc call minilauncher toggle

