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

    if [ -n "$wallpaper" ]; then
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

# Quickshell dashboard (Caelestia layout, Rayin RPG Golden Glass theme).
# Override: write "gtk" to ~/.config/ronan-shell/dashboard-backend to fall back to GTK.
dashboard_backend="${RONAN_DASHBOARD_BACKEND:-quickshell}"
if [ -f "$HOME/.config/ronan-shell/dashboard-backend" ]; then
    dashboard_backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/dashboard-backend" 2>/dev/null || printf 'quickshell')
fi
if [ "$dashboard_backend" = "quickshell" ]; then
    qs_dashboard="$HOME/.config/ronan-shell/quickshell/dashboard"
    if [ -f "$qs_dashboard/shell.qml" ] && [ -x /usr/bin/qs ]; then
        start qs-dashboard /usr/bin/qs -p "$qs_dashboard"
    fi
fi

# Quickshell Desktop Widgets.
widgets_backend="quickshell"
if [ -f "$HOME/.config/ronan-shell/widgets-backend" ]; then
    widgets_backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/widgets-backend" 2>/dev/null || printf 'quickshell')
fi
if [ "$enable_widgets" = "1" ] && [ "$widgets_backend" = "quickshell" ]; then
    qs_widgets="$HOME/.config/ronan-shell/quickshell/widgets"
    if [ -f "$qs_widgets/shell.qml" ] && [ -x /usr/bin/qs ]; then
        start qs-widgets /usr/bin/qs -p "$qs_widgets"
    fi
fi

# Quickshell Bottom Dock.
dock_backend="quickshell"
if [ -f "$HOME/.config/ronan-shell/dock-backend" ]; then
    dock_backend=$(tr -d '[:space:]' < "$HOME/.config/ronan-shell/dock-backend" 2>/dev/null || printf 'quickshell')
fi
if [ "$enable_dock" = "1" ] && [ "$dock_backend" = "quickshell" ]; then
    qs_dock="$HOME/.config/ronan-shell/quickshell/dock"
    if [ -f "$qs_dock/shell.qml" ] && [ -x /usr/bin/qs ]; then
        start qs-dock /usr/bin/qs -p "$qs_dock"
    fi
fi

# Quickshell Bar Popups (Volume & Wi-Fi).
qs_bar_popups="$HOME/.config/ronan-shell/quickshell/bar-popups"
if [ -f "$qs_bar_popups/shell.qml" ] && [ -x /usr/bin/qs ]; then
    start qs-bar-popups /usr/bin/qs -p "$qs_bar_popups"
fi

# Quickshell Floating Bento App Grid (Host, Hacking, Distrobox, BSD).
qs_app_grid="$HOME/.config/ronan-shell/quickshell/app-grid"
if [ -f "$qs_app_grid/shell.qml" ] && [ -x /usr/bin/qs ]; then
    start qs-app-grid /usr/bin/qs -p "$qs_app_grid"
fi

# Quickshell Minimalist Mod+Space Launcher.
qs_mini_launcher="$HOME/.config/ronan-shell/quickshell/mini-launcher"
if [ -f "$qs_mini_launcher/shell.qml" ] && [ -x /usr/bin/qs ]; then
    start qs-mini-launcher /usr/bin/qs -p "$qs_mini_launcher"
fi

# Zero-CPU Super/Mod tap listener for App Grid.
if [ -f "$scripts/super-tap-grid.py" ]; then
    start super-tap-grid /usr/bin/python3 "$scripts/super-tap-grid.py"
fi
