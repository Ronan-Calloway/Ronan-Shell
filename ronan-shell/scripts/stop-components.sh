#!/bin/sh
# Only terminate Ronan Shell components, never user applications.
runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"
mkdir -p "$runtime"
: > "$runtime/dock.stop"

if [ -f "$runtime/pids" ]; then
    while read -r _name pid; do
        [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
    done < "$runtime/pids"
fi

if [ -f "$runtime/swaybg.pid" ]; then
    pid=$(cat "$runtime/swaybg.pid" 2>/dev/null || true)
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
fi

if [ -f "$runtime/daemon.pid" ]; then
    pid=$(cat "$runtime/daemon.pid" 2>/dev/null || true)
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
    rm -f "$runtime/daemon.pid"
fi
rm -f "$runtime/daemon.sock"

if [ -f "$runtime/popups.pid" ]; then
    pid=$(cat "$runtime/popups.pid" 2>/dev/null || true)
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
    rm -f "$runtime/popups.pid"
fi
rm -f "$runtime/popups.sock"

if [ -f "$runtime/dock.pid" ]; then
    pid=$(cat "$runtime/dock.pid" 2>/dev/null || true)
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
fi

for script in ronan-daemon.py ronan-popups.py ronan-dock.py launcher.py kali-launcher.py cyber-launcher.py db-launcher.py nix-launcher.py app-grid.py center-popup.py quick-settings.py wifi-popup.py bluetooth-popup.py fly-pie.py fly-pie-settings.py ronan-settings.py osd.py ronan-notify.py hermes-companion.py desktop-widgets.py super-tap-grid.py; do
    pkill -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/$script" 2>/dev/null || true
done
pkill -u "$(id -u)" -f "ronan-shell/scripts/start-components\\.sh" 2>/dev/null || true

cgroup=$(systemctl --user show ronan-shell.service -p ControlGroup --value 2>/dev/null || true)
if [ -n "$cgroup" ] && [ -r "/sys/fs/cgroup$cgroup/cgroup.procs" ]; then
    while read -r pid; do
        comm=$(cat "/proc/$pid/comm" 2>/dev/null || true)
        case "$comm" in
            waybar|mako|swaybg|nwg-dock|swayidle|ronan-shell-rs|qs|quickshell)
                kill "$pid" 2>/dev/null || true
                ;;
        esac
    done < "/sys/fs/cgroup$cgroup/cgroup.procs"
fi

pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell($|/)' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell($|/)' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/dashboard' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/dashboard' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/widgets' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/widgets' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/dock' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/dock' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/bar-popups' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/bar-popups' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/menus' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/menus' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/quick-settings' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/quick-settings' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/app-grid' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/app-grid' 2>/dev/null || true
pkill -u "$(id -u)" -f 'quickshell.*ronan-shell/quickshell/mini-launcher' 2>/dev/null || true
pkill -u "$(id -u)" -f 'qs .*-p .*ronan-shell/quickshell/mini-launcher' 2>/dev/null || true
pkill -u "$(id -u)" -x ronan-shell-rs 2>/dev/null || true
pkill -u "$(id -u)" -x swaybg 2>/dev/null || true
pkill -u "$(id -u)" -x mpvpaper 2>/dev/null || true
pkill -u "$(id -u)" -x waybar 2>/dev/null || true
backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/backend" 2>/dev/null || printf 'python')
if [ "$backend" != "rust" ]; then
    pkill -u "$(id -u)" -x mako 2>/dev/null || true
fi
pkill -u "$(id -u)" -x swayidle 2>/dev/null || true
/usr/bin/python3 "$HOME/.config/ronan-shell/scripts/plugin_manager.py" --stop-all 2>/dev/null || true
