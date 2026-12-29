#!/bin/sh
# Toggle / show the native Quickshell Ronan Shell Settings panel via the unified host.
# Usage: quickshell-settings-toggle.sh [tab]
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
config="$host/settings"
tab="${1:-}"

if [ -f "$host/shell.qml" ] && [ -x /usr/bin/qs ]; then
    target="$host"
elif [ -f "$config/shell.qml" ] && [ -x /usr/bin/qs ]; then
    target="$config"
else
    if [ -n "$tab" ]; then
        exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/ronan-settings.py" --standalone --tab "$tab"
    fi
    exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/ronan-settings.py" --standalone
fi

if ! pgrep -u "$(id -u)" -f "^/usr/bin/qs -p $target\$" >/dev/null 2>&1; then
    if command -v systemd-run >/dev/null 2>&1; then
        systemctl --user reset-failed ronan-qs-host-live.service 2>/dev/null || true
        systemd-run --user --unit=ronan-qs-host-live /usr/bin/qs -p "$target" >/dev/null 2>&1
    else
        nohup /usr/bin/qs -p "$target" >/dev/null 2>&1 &
    fi
    i=0
    while [ "$i" -lt 30 ]; do
        if /usr/bin/qs -p "$target" ipc call settings isOpen >/dev/null 2>&1; then
            break
        fi
        sleep 0.1
        i=$((i + 1))
    done
fi

if [ -n "$tab" ]; then
    exec /usr/bin/qs -p "$target" ipc call settings toggleTab "$tab"
fi
exec /usr/bin/qs -p "$target" ipc call settings toggle
