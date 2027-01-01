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
sh "$(dirname "$0")/quickshell-ready.sh" "$target" quick-settings || exit $?
case "$arg" in
    mixer|--mixer|1)
        exec /usr/bin/qs -p "$target" ipc call quick-settings toggleMixer
        ;;
    *)
        exec /usr/bin/qs -p "$target" ipc call quick-settings toggle
        ;;
esac
