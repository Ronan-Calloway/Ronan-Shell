#!/bin/sh
# Toggle / show the native Quickshell Quick Settings panel.
# Usage: quickshell-quick-settings-toggle.sh [mixer]
config="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell/quick-settings"
arg="${1:-}"
if [ ! -f "$config/shell.qml" ] || [ ! -x /usr/bin/qs ]; then
    if [ "$arg" = "mixer" ] || [ "$arg" = "--mixer" ]; then
        exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/quick-settings.py" --standalone --mixer
    fi
    exec /usr/bin/python3 "$HOME/.config/ronan-shell/scripts/quick-settings.py" --standalone
fi
if ! pgrep -u "$(id -u)" -f "qs -p $config" >/dev/null 2>&1; then
    nohup /usr/bin/qs -p "$config" >/dev/null 2>&1 &
    sleep 0.45
fi
# Wait (briefly) for Quickshell IPC to become ready after a cold start.
i=0
while [ "$i" -lt 18 ]; do
    if /usr/bin/qs -p "$config" ipc call quick-settings isOpen >/dev/null 2>&1; then
        break
    fi
    sleep 0.1
    i=$((i + 1))
done
case "$arg" in
    mixer|--mixer|1)
        exec /usr/bin/qs -p "$config" ipc call quick-settings toggleMixer
        ;;
    *)
        exec /usr/bin/qs -p "$config" ipc call quick-settings toggle
        ;;
esac
