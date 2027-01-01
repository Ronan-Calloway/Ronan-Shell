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

sh "$(dirname "$0")/quickshell-ready.sh" "$target" appgrid || exit $?

exec /usr/bin/qs -p "$target" ipc call appgrid toggle "$tab"

