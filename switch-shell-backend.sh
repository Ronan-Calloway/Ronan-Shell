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

SYSTEMD_USER_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
mkdir -p "$SYSTEMD_USER_DIR"

if [ "$mode" = "python" ]; then
    # Built-in ronan-notify owns org.freedesktop.Notifications.
    systemctl --user stop mako.service >/dev/null 2>&1 || true
    ln -sfn /dev/null "$SYSTEMD_USER_DIR/mako.service"
    echo "Masked mako.service for the Python notification daemon."
else
    # The experimental Rust backend has no notification daemon; use Mako.
    if [ -L "$SYSTEMD_USER_DIR/mako.service" ] && [ "$(readlink "$SYSTEMD_USER_DIR/mako.service")" = "/dev/null" ]; then
        rm -f "$SYSTEMD_USER_DIR/mako.service"
        echo "Unmasked mako.service for the Rust backend."
    fi
fi

systemctl --user daemon-reload || true
printf '%s\n' "$mode" > "$HOME/.config/ronan-shell/backend"
echo "Switched Ronan Shell backend to: $mode"
systemctl --user restart ronan-shell.service
