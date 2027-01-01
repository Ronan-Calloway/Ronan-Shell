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

sh "$(dirname "$0")/quickshell-ready.sh" "$target" settings || exit $?

if [ -n "$tab" ]; then
    exec /usr/bin/qs -p "$target" ipc call settings toggleTab "$tab"
fi
exec /usr/bin/qs -p "$target" ipc call settings toggle
