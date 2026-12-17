#!/bin/sh
set -eu

runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"
scripts="$HOME/.config/ronan-shell/scripts"
mkdir -p "$runtime"

cmd="${1:-status}"

is_active() {
    [ -f "$runtime/handheld.active" ]
}

stop_pid_file() {
    f="$1"
    if [ -f "$f" ]; then
        pid=$(cat "$f" 2>/dev/null || true)
        [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
        rm -f "$f"
    fi
}

launch_home() {
    stop_pid_file "$runtime/handheld-home.pid"
    setsid /usr/bin/python3 "$scripts/handheld-home.py" >>"$runtime/handheld-home.log" 2>&1 &
    printf '%s\n' "$!" > "$runtime/handheld-home.pid"
}

case "$cmd" in
    status)
        if is_active; then
            echo "handheld"
        else
            echo "pc"
        fi
        ;;
    enter)
        if is_active; then
            exec "$0" home
        fi
        : > "$runtime/handheld.active"
        : > "$runtime/dock.stop"
        rm -f "$runtime/gamepad-desktop.pause" "$runtime/gamepad-desktop.manual-pause"

        # Stop PC Waybar & Dock cleanly (leave user windows untouched)
        pkill -u "$(id -u)" -x waybar 2>/dev/null || true
        /usr/bin/python3 -c "import sys; sys.path.insert(0, '$scripts'); import ronan_common; ronan_common.send_daemon_cmd('dock-disable')" >/dev/null 2>&1 || true
        stop_pid_file "$runtime/dock.pid"
        pkill -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/ronan-dock.py" 2>/dev/null || true
        stop_pid_file "$runtime/handheld-hud.pid"
        pkill -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/handheld-hud.py" 2>/dev/null || true

        # Start Gamepad-to-Desktop mapper
        stop_pid_file "$runtime/gamepad-desktop.pid"
        if [ -x "$HOME/.local/bin/gamepad-desktop" ]; then
            setsid "$HOME/.local/bin/gamepad-desktop" >>"$runtime/gamepad-desktop.log" 2>&1 &
            printf '%s\n' "$!" > "$runtime/gamepad-desktop.pid"
        fi

        # Launch Fullscreen Handheld Console Home
        launch_home
        ;;
    home)
        if [ -f "$runtime/handheld-home.pid" ]; then
            pid=$(cat "$runtime/handheld-home.pid" 2>/dev/null || true)
            if [ -n "${pid:-}" ] && kill -0 "$pid" 2>/dev/null; then
                kill -USR1 "$pid" 2>/dev/null || true
                exit 0
            fi
        fi
        launch_home
        ;;
    exit)
        rm -f "$runtime/handheld.active" "$runtime/handheld-home.visible" "$runtime/gamepad-desktop.pause" "$runtime/gamepad-desktop.manual-pause" "$runtime/dock.stop"
        stop_pid_file "$runtime/handheld-home.pid"
        stop_pid_file "$runtime/handheld-hud.pid"
        stop_pid_file "$runtime/gamepad-desktop.pid"
        pkill -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/handheld-home.py" 2>/dev/null || true
        pkill -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/handheld-hud.py" 2>/dev/null || true
        pkill -u "$(id -u)" -x gamepad-desktop 2>/dev/null || true

        if command -v steam >/dev/null 2>&1 && pgrep -u "$(id -u)" -x steam >/dev/null 2>&1; then
            setsid steam steam://close/bigpicture >/dev/null 2>&1 &
        fi

        # Restore PC Waybar + Dock + Right Edge Handle cleanly
        systemctl --user restart ronan-shell.service >/dev/null 2>&1 || true
        ;;
    toggle)
        if is_active; then
            exec "$0" exit
        else
            exec "$0" enter
        fi
        ;;
esac
