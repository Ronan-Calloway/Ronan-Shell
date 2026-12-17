#!/bin/sh
set -eu

mode="${1:-manual}"
runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"
cache_dir="$HOME/.cache/ronan-shell"
scripts="$HOME/.config/ronan-shell/scripts"
mkdir -p "$runtime" "$cache_dir"

# Prevent concurrent lockscreen.sh launches from racing before hyprlock starts
exec 9>"$runtime/lockscreen.flock"
if ! flock -n 9; then
    exit 0
fi

# If triggered automatically by swayidle/before-sleep right after unlocking, skip re-lock
last_unlock_file="$runtime/lockscreen.last_unlock"
if [ "$mode" = "--auto" ] && [ -f "$last_unlock_file" ]; then
    last_ts=$(cat "$last_unlock_file" 2>/dev/null || echo 0)
    now_ts=$(date +%s)
    case "$last_ts" in
        ''|*[!0-9]*) last_ts=0 ;;
    esac
    if [ $((now_ts - last_ts)) -lt 10 ]; then
        exit 0
    fi
fi

if pgrep -u "$(id -u)" -x hyprlock >/dev/null 2>&1; then
    exit 0
fi

# Sync avatar, current wallpaper, and 2x Cyber HUD assets before locking
/usr/bin/python3 "$scripts/render-lock-hud.py" --prepare >/dev/null 2>&1 || true

if [ ! -f "$cache_dir/lock-wallpaper" ]; then
    wp=""
    if [ -f "$HOME/.config/ronan-shell/current-wallpaper" ]; then
        wp=$(cat "$HOME/.config/ronan-shell/current-wallpaper" 2>/dev/null || true)
    fi
    if [ -z "$wp" ] || [ ! -f "$wp" ]; then
        wp=/usr/share/backgrounds/mate/abstract/Arc-Colors-Transparent-Wallpaper.png
    fi
    if [ -f "$wp" ]; then
        cp -f "$wp" "$cache_dir/lock-wallpaper" 2>/dev/null || true
    fi
fi

if command -v hyprlock >/dev/null 2>&1; then
    hyprlock || true
    date +%s > "$last_unlock_file"
elif command -v swaylock >/dev/null 2>&1; then
    swaylock -f -c 282828 || true
    date +%s > "$last_unlock_file"
else
    command -v notify-send >/dev/null 2>&1 && notify-send "Lockscreen" "Install hyprlock terlebih dahulu: sudo pacman -S hyprlock swayidle"
    exit 1
fi
