#!/bin/sh
set -eu

runtime="${XDG_RUNTIME_DIR:?}/ronan-shell"
config="$HOME/.config/ronan-shell"
scripts="$config/scripts"
rust_bin="$HOME/.local/bin/ronan-shell-rs"
if [ ! -x "$rust_bin" ] && [ -x "$HOME/Ronan-Shell-Workspace/ronan-shell-rs/target/release/ronan-shell-rs" ]; then
    rust_bin="$HOME/Ronan-Shell-Workspace/ronan-shell-rs/target/release/ronan-shell-rs"
fi

read_backend() {
    if [ -f "$config/$1-backend" ]; then
        tr -d '[:space:]' < "$config/$1-backend" 2>/dev/null || printf '%s' "$2"
    else
        printf '%s' "$2"
    fi
}

backend="python"
if [ -f "$config/backend" ]; then
    backend=$(tr -d '[:space:]' < "$config/backend" 2>/dev/null || printf 'python')
fi

bar_backend=$(read_backend bar quickshell)
notifications_backend=$(read_backend notifications quickshell)
osd_backend=$(read_backend osd quickshell)
dashboard_backend=$(read_backend dashboard "${RONAN_DASHBOARD_BACKEND:-quickshell}")
widgets_backend=$(read_backend widgets quickshell)
dock_backend=$(read_backend dock quickshell)
popups_backend=$(read_backend popups quickshell)

mkdir -p "$runtime"
: > "$runtime/pids"
for logf in waybar.log swaybg.log ronan-daemon.log ronan-shell-rs.log ronan-popups.log ronan-dock.log ronan-notify.log osd.log desktop-widgets.log fly-pie.log swayidle.log plugins.log init.log qs-dashboard.log; do
    : > "$runtime/$logf"
done

# Sync avatar cache (mtime-guarded) and configure swayidle in one fast Python call.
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
print(
    int(bool(cfg.get("bar", {}).get("enabled", True))),
    int(bool(cfg.get("dock", {}).get("enabled", True))),
    int(bool(cfg.get("widgets", {}).get("enabled", True))),
    int(bool(cfg.get("appearance", {}).get("live_wallpaper", False))),
)
' 2>>"$runtime/init.log" || printf '1 1 1 0')
enable_bar=1
enable_dock=1
enable_widgets=1
enable_live_wp=0
set -- $flags
enable_bar=${1:-1}
enable_dock=${2:-1}
enable_widgets=${3:-1}
enable_live_wp=${4:-0}

start() {
    name=$1
    shift
    "$@" >>"$runtime/$name.log" 2>&1 &
    printf '%s %s\n' "$name" "$!" >> "$runtime/pids"
}

if [ "$backend" = "rust" ] && [ -x "$rust_bin" ]; then
    start ronan-shell-rs "$rust_bin"
    [ "$popups_backend" != "quickshell" ] && start ronan-popups /usr/bin/python3 "$scripts/ronan-popups.py"
    /usr/bin/python3 "$scripts/plugin_manager.py" --start-enabled >>"$runtime/plugins.log" 2>&1 || true
else
    # Only run Waybar if explicitly configured to waybar backend; otherwise native Quickshell TopBar handles it.
    if [ "$enable_bar" = "1" ] && [ "$bar_backend" != "quickshell" ]; then
        start waybar waybar
    else
        pkill -u "$(id -u)" -x waybar 2>/dev/null || true
    fi

    wallpaper=""
    if [ -f "$config/current-wallpaper" ]; then
        candidate=$(cat "$config/current-wallpaper" 2>/dev/null || true)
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
    if [ -f "$config/current-video-wallpaper" ]; then
        vcandidate=$(cat "$config/current-video-wallpaper" 2>/dev/null || true)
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

    # Stop Mako so Quickshell NotificationServer (or legacy ronan-notify) owns org.freedesktop.Notifications cleanly.
    if pgrep -u "$(id -u)" -x mako >/dev/null 2>&1; then
        pkill -u "$(id -u)" -x mako 2>/dev/null || true
        sleep 0.15
    fi

    # Only start legacy GTK daemons when a component explicitly opts out of Quickshell.
    need_gtk_daemon=0
    [ "$notifications_backend" != "quickshell" ] && need_gtk_daemon=1
    [ "$osd_backend" != "quickshell" ] && need_gtk_daemon=1
    [ "$enable_widgets" = "1" ] && [ "$widgets_backend" != "quickshell" ] && need_gtk_daemon=1
    [ "$enable_dock" = "1" ] && [ "$dock_backend" != "quickshell" ] && need_gtk_daemon=1
    [ "$enable_live_wp" = "1" ] && need_gtk_daemon=1

    if [ "$need_gtk_daemon" = "1" ]; then
        start ronan-daemon /usr/bin/python3 "$scripts/ronan-daemon.py"
    fi
    if [ "$popups_backend" != "quickshell" ]; then
        start ronan-popups /usr/bin/python3 "$scripts/ronan-popups.py"
    fi
    /usr/bin/python3 "$scripts/plugin_manager.py" --start-enabled >>"$runtime/plugins.log" 2>&1 || true
fi

# Unified Quickshell Host (supervised by ronan-quickshell.service when installed).
enable_qs_bar=0
enable_qs_notifications=0
enable_qs_osd=0
enable_qs_dashboard=0
enable_qs_widgets=0
enable_qs_dock=0
[ "$enable_bar" = "1" ] && [ "$bar_backend" = "quickshell" ] && enable_qs_bar=1
[ "$notifications_backend" = "quickshell" ] && enable_qs_notifications=1
[ "$osd_backend" = "quickshell" ] && enable_qs_osd=1
[ "$dashboard_backend" = "quickshell" ] && enable_qs_dashboard=1
[ "$enable_widgets" = "1" ] && [ "$widgets_backend" = "quickshell" ] && enable_qs_widgets=1
[ "$enable_dock" = "1" ] && [ "$dock_backend" = "quickshell" ] && enable_qs_dock=1

qs_host="$config/quickshell"
if [ -f "$qs_host/shell.qml" ] && [ -x /usr/bin/qs ]; then
    if [ "$(systemctl --user show ronan-quickshell.service -p LoadState --value 2>/dev/null)" != loaded ]; then
        start qs-host env \
            RONAN_QS_ENABLE_BAR="$enable_qs_bar" \
            RONAN_QS_ENABLE_NOTIFICATIONS="$enable_qs_notifications" \
            RONAN_QS_ENABLE_OSD="$enable_qs_osd" \
            RONAN_QS_ENABLE_DASHBOARD="$enable_qs_dashboard" \
            RONAN_QS_ENABLE_WIDGETS="$enable_qs_widgets" \
            RONAN_QS_ENABLE_DOCK="$enable_qs_dock" \
            /usr/bin/qs --no-duplicate -p "$qs_host"
    fi
fi

# Zero-CPU Super/Mod tap listener for App Grid.
if [ -f "$scripts/super-tap-grid.py" ]; then
    start super-tap-grid /usr/bin/python3 "$scripts/super-tap-grid.py"
fi
