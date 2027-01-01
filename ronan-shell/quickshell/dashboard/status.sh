#!/bin/sh
# Status data for the experimental Quickshell dashboard (branch experiment).
# Prints simple key=value lines. Missing values are left empty.
runtime="${XDG_RUNTIME_DIR:-/tmp}/ronan-shell"
mkdir -p "$runtime" 2>/dev/null || true

load=$(cut -d' ' -f1-3 /proc/loadavg 2>/dev/null)
cores=$(nproc 2>/dev/null)

# CPU usage since the previous poll (first poll has no value).
cpu_pct=""
prevfile="$runtime/qs-cpu.prev"
prev=""
[ -r "$prevfile" ] && read -r prev < "$prevfile"
if read -r _cpu u n s idle iow irq sirq st _rest < /proc/stat 2>/dev/null; then
    total=$((u + n + s + idle + iow + irq + sirq + st))
    idle_all=$((idle + iow))
    if [ -n "$prev" ]; then
        set -- $prev
        dt=$((total - $1))
        di=$((idle_all - $2))
        if [ "$dt" -gt 0 ]; then
            cpu_pct=$(( (100 * (dt - di)) / dt ))
        fi
    fi
    printf '%s %s\n' "$total" "$idle_all" > "$prevfile" 2>/dev/null || true
fi

# CPU package/core temperature (deg C)
cpu_temp=""
for tz in /sys/class/thermal/thermal_zone*/; do
    [ -r "${tz}type" ] && [ -r "${tz}temp" ] || continue
    tname=$(cat "${tz}type" 2>/dev/null)
    case "$tname" in
        x86_pkg_temp|k10temp|acpitz|coretemp|Tctl|Package*)
            raw=$(cat "${tz}temp" 2>/dev/null)
            if [ -n "$raw" ] && [ "$raw" -gt 0 ] 2>/dev/null; then
                cpu_temp=$((raw / 1000))
                break
            fi
            ;;
    esac
done
if [ -z "$cpu_temp" ]; then
    for hw in /sys/class/hwmon/hwmon*/temp1_input; do
        [ -r "$hw" ] || continue
        raw=$(cat "$hw" 2>/dev/null)
        if [ -n "$raw" ] && [ "$raw" -gt 0 ] 2>/dev/null; then
            cpu_temp=$((raw / 1000))
            break
        fi
    done
fi

cpu_model=$(awk -F: '/^model name/ {gsub(/^[ \t]+/, "", $2); print $2; exit}' /proc/cpuinfo 2>/dev/null)

mem_total=$(awk '/^MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null)
mem_avail=$(awk '/^MemAvailable:/ {print $2}' /proc/meminfo 2>/dev/null)
swap_total=$(awk '/^SwapTotal:/ {print $2}' /proc/meminfo 2>/dev/null)
swap_free=$(awk '/^SwapFree:/ {print $2}' /proc/meminfo 2>/dev/null)
uptime=$(cut -d' ' -f1 /proc/uptime 2>/dev/null | cut -d. -f1)
disk=$(df -P / 2>/dev/null | awk 'NR==2 {print $3 "|" $2 "|" $5}')
kernel=$(uname -r 2>/dev/null)

# Primary network interface + local IP
net_iface=""
net_ip=""
if command -v ip >/dev/null 2>&1; then
    net_iface=$(ip route show default 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="dev"){print $(i+1); exit}}')
    if [ -n "$net_iface" ]; then
        net_ip=$(ip -4 addr show dev "$net_iface" 2>/dev/null | awk '/inet / {print $2; exit}' | cut -d/ -f1)
    fi
fi

battery=""
battery_status=""
for d in /sys/class/power_supply/BAT*/; do
    [ -r "$d/capacity" ] || continue
    battery=$(cat "$d/capacity" 2>/dev/null)
    battery_status=$(cat "$d/status" 2>/dev/null)
    break
done

os_name=""
if [ -r /etc/os-release ]; then
    os_name=$( . /etc/os-release 2>/dev/null; printf '%s' "${PRETTY_NAME:-}" )
fi

weather_temp=""
weather_feels=""
weather_desc=""
weather_loc=""
weather_humidity=""
weather_wind=""
weather_uv=""
weather_pressure=""
weather_sunrise=""
weather_sunset=""
weather_aqi=""
weather_forecast=""
weather_cache="$HOME/.cache/ronan-shell/weather-golden.json"
if [ -r "$weather_cache" ] && command -v jq >/dev/null 2>&1; then
    weather_temp=$(jq -r '.temp_c // empty' "$weather_cache" 2>/dev/null)
    weather_feels=$(jq -r '.feels_c // empty' "$weather_cache" 2>/dev/null)
    weather_desc=$(jq -r '.desc // empty' "$weather_cache" 2>/dev/null)
    weather_loc=$(jq -r '.location // empty' "$weather_cache" 2>/dev/null)
    weather_humidity=$(jq -r '.humidity // empty' "$weather_cache" 2>/dev/null)
    weather_wind=$(jq -r '.wind // empty' "$weather_cache" 2>/dev/null)
    weather_uv=$(jq -r '.uv // empty' "$weather_cache" 2>/dev/null)
    weather_pressure=$(jq -r '.pressure // empty' "$weather_cache" 2>/dev/null)
    weather_sunrise=$(jq -r '.sunrise // empty' "$weather_cache" 2>/dev/null)
    weather_sunset=$(jq -r '.sunset // empty' "$weather_cache" 2>/dev/null)
    weather_aqi=$(jq -r '.aqi // empty' "$weather_cache" 2>/dev/null)
    weather_forecast=$(jq -r '[.forecast[:5][] | "\(.label)|\(.min)|\(.max)|\(.code)"] | join(";")' "$weather_cache" 2>/dev/null)
fi

media_player=""
media_status=""
media_title=""
media_artist=""
media_album=""
media_art=""
media_pos=""
media_len=""
if [ "${1:-}" != "--skip-media" ] && command -v playerctl >/dev/null 2>&1; then
    # Block browser/YouTube players; prioritize special local MP3 & dedicated music apps
    chosen_player=""
    fallback_player=""
    for p in $(playerctl -l 2>/dev/null); do
        pl=$(printf '%s' "$p" | tr '[:upper:]' '[:lower:]')
        case "$pl" in
            *firefox*|*chromium*|*chrome*|*brave*|*vivaldi*|*zen*|*firedragon*|*librewolf*|*edge*|*opera*)
                continue
                ;;
        esac
        pst=$(playerctl -p "$p" status 2>/dev/null | head -n 1)
        ptit=$(playerctl -p "$p" metadata --format '{{title}}' 2>/dev/null | head -n 1)
        # Highest priority: special YOASOBI - Monster (Kaibutsu) track
        case "$ptit" in
            *"Monster (Kaibutsu)"*|*"YOASOBI - Monster"*)
                if [ "$pst" = "Playing" ]; then
                    chosen_player="$p"
                    break
                elif [ -z "$fallback_player" ]; then
                    fallback_player="$p"
                fi
                ;;
        esac
        if [ "$pst" = "Playing" ] && [ -z "$chosen_player" ]; then
            chosen_player="$p"
        elif [ -z "$fallback_player" ]; then
            fallback_player="$p"
        fi
    done
    [ -z "$chosen_player" ] && chosen_player="$fallback_player"
    if [ -n "$chosen_player" ]; then
        media_player="$chosen_player"
        media_status=$(playerctl -p "$chosen_player" status 2>/dev/null | head -n 1)
        media_title=$(playerctl -p "$chosen_player" metadata --format '{{title}}' 2>/dev/null | head -n 1)
        media_artist=$(playerctl -p "$chosen_player" metadata --format '{{artist}}' 2>/dev/null | head -n 1)
        media_album=$(playerctl -p "$chosen_player" metadata --format '{{album}}' 2>/dev/null | head -n 1)
        media_art=$(playerctl -p "$chosen_player" metadata --format '{{mpris:artUrl}}' 2>/dev/null | head -n 1)
        if [ -z "$media_art" ]; then
            case "$media_title" in
                *"Monster (Kaibutsu)"*|*"YOASOBI - Monster"*)
                    [ -f "$HOME/.config/ronan-shell/assets/monster-cover.jpg" ] && media_art="file://$HOME/.config/ronan-shell/assets/monster-cover.jpg"
                    ;;
            esac
        fi
        media_pos=$(playerctl -p "$chosen_player" position 2>/dev/null | head -n 1)
        media_len=$(playerctl -p "$chosen_player" metadata --format '{{mpris:length}}' 2>/dev/null | head -n 1)
    fi
fi

printf 'load=%s\n' "$load"
printf 'cores=%s\n' "$cores"
printf 'cpu=%s\n' "$cpu_pct"
printf 'cpu_temp=%s\n' "$cpu_temp"
printf 'cpu_model=%s\n' "$cpu_model"
printf 'mem_total=%s\n' "$mem_total"
printf 'mem_avail=%s\n' "$mem_avail"
printf 'swap_total=%s\n' "$swap_total"
printf 'swap_free=%s\n' "$swap_free"
printf 'uptime=%s\n' "$uptime"
printf 'disk=%s\n' "$disk"
printf 'kernel=%s\n' "$kernel"
printf 'net_iface=%s\n' "$net_iface"
printf 'net_ip=%s\n' "$net_ip"
printf 'battery=%s\n' "$battery"
printf 'battery_status=%s\n' "$battery_status"
printf 'os=%s\n' "$os_name"
printf 'weather_temp=%s\n' "$weather_temp"
printf 'weather_feels=%s\n' "$weather_feels"
printf 'weather_desc=%s\n' "$weather_desc"
printf 'weather_loc=%s\n' "$weather_loc"
printf 'weather_humidity=%s\n' "$weather_humidity"
printf 'weather_wind=%s\n' "$weather_wind"
printf 'weather_uv=%s\n' "$weather_uv"
printf 'weather_pressure=%s\n' "$weather_pressure"
printf 'weather_sunrise=%s\n' "$weather_sunrise"
printf 'weather_sunset=%s\n' "$weather_sunset"
printf 'weather_aqi=%s\n' "$weather_aqi"
printf 'weather_forecast=%s\n' "$weather_forecast"
printf 'media_player=%s\n' "$media_player"
printf 'media_status=%s\n' "$media_status"
printf 'media_title=%s\n' "$media_title"
printf 'media_artist=%s\n' "$media_artist"
printf 'media_album=%s\n' "$media_album"
printf 'media_art=%s\n' "$media_art"
printf 'media_pos=%s\n' "$media_pos"
printf 'media_len=%s\n' "$media_len"
