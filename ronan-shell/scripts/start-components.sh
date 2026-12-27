#!/bin/sh
set -eu

runtime="${XDG_RUNTIME_DIR:?}/ronan-shell"
scripts="$HOME/.config/ronan-shell/scripts"
rust_bin="$HOME/.local/bin/ronan-shell-rs"
if [ ! -x "$rust_bin" ] && [ -x "$HOME/Ronan-Shell-Workspace/ronan-shell-rs/target/release/ronan-shell-rs" ]; then
    rust_bin="$HOME/Ronan-Shell-Workspace/ronan-shell-rs/target/release/ronan-shell-rs"
fi
backend="python"
if [ -f "$HOME/.config/ronan-shell/backend" ]; then
    backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/backend" 2>/dev/null || printf 'python')
fi

mkdir -p "$runtime"
: > "$runtime/pids"
for logf in waybar.log swaybg.log ronan-daemon.log ronan-shell-rs.log ronan-popups.log ronan-dock.log ronan-notify.log osd.log desktop-widgets.log fly-pie.log swayidle.log plugins.log init.log qs-dashboard.log; do
    : > "$runtime/$logf"
done

# Sync the avatar and read startup settings in one Python process; importing the
# GTK-backed shell modules twice adds several seconds before the bar can launch.
flags=$(/usr/bin/python3 -c '
import sys
sys.path.insert(0, "'"$scripts"'")
import ronan_common
import shell_config
try:
    ronan_common.sync_avatar_cache()
except Exception:
    pass
cfg = shell_config.load_settings()
try:
    idle_started = shell_config.apply_idle_settings(cfg)
    print("idle:", "started" if idle_started else "swayidle unavailable", file=sys.stderr)
except Exception as exc:
    print(f"idle setup failed: {exc}", file=sys.stderr)
print(int(bool(cfg.get("bar", {}).get("enabled", True))), int(bool(cfg.get("dock", {}).get("enabled", True))), int(bool(cfg.get("widgets", {}).get("enabled", True))))
' 2>>"$runtime/init.log" || printf '1 1 1')
enable_bar=1
enable_dock=1
enable_widgets=1
set -- $flags
enable_bar=${1:-1}
enable_dock=${2:-1}
enable_widgets=${3:-1}

start() {
    name=$1
    shift
    "$@" >>"$runtime/$name.log" 2>&1 &
    printf '%s %s\n' "$name" "$!" >> "$runtime/pids"
}

if [ "$backend" = "rust" ] && [ -x "$rust_bin" ]; then
    start ronan-shell-rs "$rust_bin"
    start ronan-popups /usr/bin/python3 "$scripts/ronan-popups.py"
    /usr/bin/python3 "$scripts/plugin_manager.py" --start-enabled >>"$runtime/plugins.log" 2>&1 || true
else
    if [ "$enable_bar" = "1" ]; then
        start waybar waybar
    fi

    wallpaper=""
    if [ -f "$HOME/.config/ronan-shell/current-wallpaper" ]; then
        candidate=$(cat "$HOME/.config/ronan-shell/current-wallpaper" 2>/dev/null || true)
        if [ -n "$candidate" ] && [ -f "$candidate" ]; then
            wallpaper=$candidate
        fi
    fi
    if [ -z "$wallpaper" ] && [ -f "$HOME/Pictures/wallpaper.png" ]; then
        wallpaper="$HOME/Pictures/wallpaper.png"
    fi
    if [ -z "$wallpaper" ] && [ -f /usr/share/backgrounds/mate/abstract/Arc-Colors-Transparent-Wallpaper.png ]; then
        wallpaper=/usr/share/backgrounds/mate/abstract/Arc-Colors-Transparent-Wallpaper.png
    fi

    video_wp=""
    if [ -f "$HOME/.config/ronan-shell/current-video-wallpaper" ]; then
        vcandidate=$(cat "$HOME/.config/ronan-shell/current-video-wallpaper" 2>/dev/null || true)
        if [ -n "$vcandidate" ] && [ -f "$vcandidate" ]; then
            video_wp=$vcandidate
        fi
    fi

    if [ -n "$video_wp" ] && command -v mpvpaper >/dev/null 2>&1; then
        start mpvpaper mpvpaper -p -o "no-audio loop-file=inf hwdec=vaapi profile=fast panscan=1.0" "*" "$video_wp"
    elif [ -n "$wallpaper" ]; then
        start swaybg swaybg -i "$wallpaper" -m fill
    else
        start swaybg swaybg -c '#1e1e2e'
    fi

    if [ "$enable_dock" = "1" ]; then
        rm -f "$runtime/dock.stop"
    else
        : > "$runtime/dock.stop"
    fi

    # Stop Mako if active so the built-in ronan-notify can own org.freedesktop.Notifications.
    if pgrep -u "$(id -u)" -x mako >/dev/null 2>&1; then
        pkill -u "$(id -u)" -x mako 2>/dev/null || true
        sleep 0.2
    fi
    start ronan-daemon /usr/bin/python3 "$scripts/ronan-daemon.py"
    start ronan-popups /usr/bin/python3 "$scripts/ronan-popups.py"
    /usr/bin/python3 "$scripts/plugin_manager.py" --start-enabled >>"$runtime/plugins.log" 2>&1 || true
fi

# Unified Quickshell Host (dock, widgets, dashboard, bar-popups, menus, quick-settings, app-grid, mini-launcher).
# Runs all QML modules in ONE process to save ~350-400 MiB RAM vs 8 separate qs instances.
dashboard_backend="${RONAN_DASHBOARD_BACKEND:-quickshell}"
if [ -f "$HOME/.config/ronan-shell/dashboard-backend" ]; then
    dashboard_backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/dashboard-backend" 2>/dev/null || printf 'quickshell')
fi
widgets_backend="quickshell"
if [ -f "$HOME/.config/ronan-shell/widgets-backend" ]; then
    widgets_backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/widgets-backend" 2>/dev/null || printf 'quickshell')
fi
dock_backend="quickshell"
if [ -f "$HOME/.config/ronan-shell/dock-backend" ]; then
    dock_backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/dock-backend" 2>/dev/null || printf 'quickshell')
fi

enable_qs_dashboard=0
enable_qs_widgets=0
enable_qs_dock=0
[ "$dashboard_backend" = "quickshell" ] && enable_qs_dashboard=1
[ "$enable_widgets" = "1" ] && [ "$widgets_backend" = "quickshell" ] && enable_qs_widgets=1
[ "$enable_dock" = "1" ] && [ "$dock_backend" = "quickshell" ] && enable_qs_dock=1

qs_host="$HOME/.config/ronan-shell/quickshell"
if [ -f "$qs_host/shell.qml" ] && [ -x /usr/bin/qs ]; then
    start qs-host env \
        RONAN_QS_ENABLE_DASHBOARD="$enable_qs_dashboard" \
        RONAN_QS_ENABLE_WIDGETS="$enable_qs_widgets" \
        RONAN_QS_ENABLE_DOCK="$enable_qs_dock" \
        /usr/bin/qs -p "$qs_host"
else
    # Fallback: standalone per-module launches if unified shell.qml is absent
    [ "$enable_qs_dashboard" = "1" ] && [ -f "$qs_host/dashboard/shell.qml" ] && start qs-dashboard /usr/bin/qs -p "$qs_host/dashboard"
    [ "$enable_qs_widgets" = "1" ] && [ -f "$qs_host/widgets/shell.qml" ] && start qs-widgets /usr/bin/qs -p "$qs_host/widgets"
    [ "$enable_qs_dock" = "1" ] && [ -f "$qs_host/dock/shell.qml" ] && start qs-dock /usr/bin/qs -p "$qs_host/dock"
    [ -f "$qs_host/bar-popups/shell.qml" ] && start qs-bar-popups /usr/bin/qs -p "$qs_host/bar-popups"
    [ -f "$qs_host/app-grid/shell.qml" ] && start qs-app-grid /usr/bin/qs -p "$qs_host/app-grid"
    [ -f "$qs_host/mini-launcher/shell.qml" ] && start qs-mini-launcher /usr/bin/qs -p "$qs_host/mini-launcher"
fi

# Zero-CPU Super/Mod tap listener for App Grid.
if [ -f "$scripts/super-tap-grid.py" ]; then
    start super-tap-grid /usr/bin/python3 "$scripts/super-tap-grid.py"
fi
