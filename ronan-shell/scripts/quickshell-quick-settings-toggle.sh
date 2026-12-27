#!/bin/sh
# Toggle / show the native Quickshell Quick Settings panel via the unified host.
# Usage: quickshell-quick-settings-toggle.sh [mixer]
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
config="$host/quick-settings"
arg="${1:-}"
if [ -f "$host/shell.qml" ] && [ -x /usr/bin/qs ]; then
    target="$host"
elif [ -f "$config/shell.qml" ] && [ -x /usr/bin/qs ]; then
    target="$config"
else
    if [ "$arg" = "mixer" ] || [ "$arg" = "--mixer" ]; then
        exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/quick-settings.py" --standalone --mixer
    fi
    exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/quick-settings.py" --standalone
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
        if /usr/bin/qs -p "$target" ipc call quick-settings isOpen >/dev/null 2>&1; then
            break
        fi
        sleep 0.1
        i=$((i + 1))
    done
fi
case "$arg" in
    mixer|--mixer|1)
        exec /usr/bin/qs -p "$target" ipc call quick-settings toggleMixer
        ;;
    *)
        exec /usr/bin/qs -p "$target" ipc call quick-settings toggle
        ;;
esac
