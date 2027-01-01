#!/bin/sh
# Toggle Quickshell Minimalist Mod+Space Launcher.
host="${XDG_CONFIG_HOME:-$HOME/.config}/ronan-shell/quickshell"
target="$host"
if [ ! -f "$host/shell.qml" ]; then
    target="$host/mini-launcher"
fi
sh "$(dirname "$0")/quickshell-ready.sh" "$target" minilauncher || exit $?
exec /usr/bin/qs -p "$target" ipc call minilauncher toggle

