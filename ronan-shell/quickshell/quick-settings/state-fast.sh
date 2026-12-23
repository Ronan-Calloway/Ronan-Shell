#!/bin/sh
# Fast state probe (<30 ms) for the native Quickshell quick settings panel.
# Prints key=value lines consumed by shell.qml.
RT="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"

have_wpctl=0; command -v wpctl >/dev/null 2>&1 && have_wpctl=1
have_bri=0; command -v brightnessctl >/dev/null 2>&1 && have_bri=1
have_gs=0; command -v gsettings >/dev/null 2>&1 && have_gs=1
have_pp=0; command -v powerprofilesctl >/dev/null 2>&1 && have_pp=1

vol=""; mic=""
if [ "$have_wpctl" = 1 ]; then
    vol="$(wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null)"
    mic="$(wpctl get-volume @DEFAULT_AUDIO_SOURCE@ 2>/dev/null)"
fi

bri=""; bmax=""
if [ "$have_bri" = 1 ]; then
    bri="$(brightnessctl get 2>/dev/null)"
    bmax="$(brightnessctl max 2>/dev/null)"
fi

dnd=0
if [ -f "$RT/dnd.state" ]; then
    [ "$(cat "$RT/dnd.state" 2>/dev/null)" = "1" ] && dnd=1
elif command -v makoctl >/dev/null 2>&1; then
    makoctl mode 2>/dev/null | grep -q "do-not-disturb" && dnd=1
fi

dark=""
if [ "$have_gs" = 1 ]; then
    dark="$(gsettings get org.gnome.desktop.interface color-scheme 2>/dev/null | tr -d "'")"
fi

pwr=""
if [ "$have_pp" = 1 ]; then
    pwr="$(powerprofilesctl get 2>/dev/null)"
fi

cap=""; bstat=""
for b in /sys/class/power_supply/BAT*; do
    [ -f "$b/capacity" ] || continue
    cap="$(cat "$b/capacity" 2>/dev/null)"
    bstat="$(cat "$b/status" 2>/dev/null)"
    break
done

up="$(cut -d. -f1 /proc/uptime 2>/dev/null)"
name="$(getent passwd "$(id -u)" 2>/dev/null | cut -d: -f5 | cut -d, -f1)"
[ -n "$name" ] || name="$(id -un 2>/dev/null)"
uid="$(id -u)"
awake=0
[ -f "$RT/keep-awake.lock" ] && awake=1

printf 'have_wpctl=%s\nhave_bri=%s\nhave_gs=%s\nhave_pp=%s\n' "$have_wpctl" "$have_bri" "$have_gs" "$have_pp"
printf 'vol=%s\nmic=%s\nbri=%s\nbmax=%s\ndnd=%s\ndark=%s\npwr=%s\n' "$vol" "$mic" "$bri" "$bmax" "$dnd" "$dark" "$pwr"
printf 'bat_cap=%s\nbat_status=%s\nuptime=%s\nname=%s\nuid=%s\nawake=%s\n' "$cap" "$bstat" "$up" "$name" "$uid" "$awake"
