#!/bin/sh
set -eu

mode=${1:-}
case "$mode" in
    rust|python) ;;
    *)
        echo "Usage: $0 <rust|python>"
        exit 1
        ;;
esac

printf '%s\n' "$mode" > "$HOME/.config/ronan-shell/backend"
echo "Switched Ronan Shell backend to: $mode"
systemctl --user restart ronan-shell.service
