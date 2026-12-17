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
for logf in waybar.log swaybg.log ronan-daemon.log ronan-shell-rs.log ronan-popups.log ronan-dock.log ronan-notify.log osd.log desktop-widgets.log right-edge-drawer.log swayidle.log plugins.log init.log; do
    : > "$runtime/$logf"
done

# Sync circular avatar and read startup enable flags from shell-settings.json.
/usr/bin/python3 -c 'import sys; sys.path.insert(0, "'"$scripts"'"); import ronan_common; ronan_common.sync_avatar_cache()' >>"$runtime/init.log" 2>&1 || true

enable_bar=1
enable_dock=1
enable_widgets=1
flags=$(/usr/bin/python3 -c 'import sys; sys.path.insert(0, "'"$scripts"'"); import shell_config; c = shell_config.load_settings(); print(int(bool(c.get("bar", {}).get("enabled", True))), int(bool(c.get("dock", {}).get("enabled", True))), int(bool(c.get("widgets", {}).get("enabled", True))))' 2>/dev/null || printf '1 1 1')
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

    start ronan-daemon /usr/bin/python3 "$scripts/ronan-daemon.py"
    start ronan-popups /usr/bin/python3 "$scripts/ronan-popups.py"
    /usr/bin/python3 "$scripts/plugin_manager.py" --start-enabled >>"$runtime/plugins.log" 2>&1 || true
fi

if command -v swayidle >/dev/null 2>&1; then
    start swayidle swayidle \
        timeout 300 "$scripts/lockscreen.sh --auto" \
        timeout 600 'niri msg action power-off-monitors' \
        resume 'niri msg action power-on-monitors' \
        before-sleep "$scripts/lockscreen.sh --auto"
fi
