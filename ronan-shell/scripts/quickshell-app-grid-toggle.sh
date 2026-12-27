#!/bin/sh
# Toggle Quickshell Floating Bento App Grid drawer on a target tab (home|hacking|distrobox|bsd).
tab="${1:-home}"
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
config="$host/app-grid"
if [ -f "$host/shell.qml" ] && [ -x /usr/bin/qs ]; then
    target="$host"
elif [ -f "$config/shell.qml" ] && [ -x /usr/bin/qs ]; then
    target="$config"
else
    if [ "$tab" = "bsd" ]; then
        exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/bsd-app-grid.py"
    fi
    exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/app-grid.py"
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
        if /usr/bin/qs -p "$target" ipc call appgrid isOpen >/dev/null 2>&1; then
            break
        fi
        sleep 0.1
        i=$((i + 1))
    done
fi

exec /usr/bin/qs -p "$target" ipc call appgrid toggle "$tab"

