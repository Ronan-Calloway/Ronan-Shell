#!/bin/sh
# Toggle the Quickshell dashboard via the unified Quickshell host.
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
if [ -f "$host/shell.qml" ] && [ -x /usr/bin/qs ]; then
    if ! pgrep -u "$(id -u)" -f "^/usr/bin/qs -p $host\$" >/dev/null 2>&1; then
        if command -v systemd-run >/dev/null 2>&1; then
            systemctl --user reset-failed ronan-qs-host-live.service 2>/dev/null || true
            systemd-run --user --unit=ronan-qs-host-live /usr/bin/qs -p "$host" >/dev/null 2>&1
        else
            nohup /usr/bin/qs -p "$host" >/dev/null 2>&1 &
        fi
        i=0
        while [ "$i" -lt 25 ]; do
            if /usr/bin/qs -p "$host" ipc call dashboard isOpen >/dev/null 2>&1; then
                break
            fi
            sleep 0.1
            i=$((i + 1))
        done
    fi
    exec /usr/bin/qs -p "$host" ipc call dashboard toggle
fi
config="$host/dashboard"
if ! pgrep -u "$(id -u)" -f "qs -p $config" >/dev/null 2>&1; then
    nohup /usr/bin/qs -p "$config" >/dev/null 2>&1 &
    sleep 0.45
fi
exec /usr/bin/qs -p "$config" ipc call dashboard toggle
