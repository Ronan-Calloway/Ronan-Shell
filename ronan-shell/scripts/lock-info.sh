#!/bin/sh
set -eu

mode="${1:-status}"

case "$mode" in
  sys)
    kver=$(uname -r | cut -d- -f1)
    up=$(awk '{s=int($1); d=int(s/86400); h=int((s%86400)/3600); m=int((s%3600)/60); if(d>0) printf "%dd %dh", d, h; else if(h>0) printf "%dh %dm", h, m; else printf "%dm", m}' /proc/uptime 2>/dev/null || echo "?")
    printf "Kernel %s  ·  up %s\n" "$kver" "$up"
    ;;
  metrics)
    temp="?"
    for target in coretemp k10temp zenpower amdgpu acpitz; do
      for p in /sys/class/hwmon/hwmon*/name; do
        [ -r "$p" ] || continue
        name=$(cat "$p" 2>/dev/null || true)
        if [ "$name" = "$target" ]; then
          tfile="${p%/name}/temp1_input"
          if [ -r "$tfile" ]; then
            raw=$(cat "$tfile" 2>/dev/null || echo 0)
            temp="$((raw / 1000))°C"
            break 2
          fi
        fi
      done
    done
    ram=$(awk '/MemTotal:/{t=$2} /MemAvailable:/{a=$2} END{if(t>0) printf "%d", (t-a)*100/t; else print 0}' /proc/meminfo 2>/dev/null || echo 0)
    printf "󰔏 %s  ·  󰍛 RAM %s%%\n" "$temp" "$ram"
    ;;
  status)
    ssid=$(iwgetid -r 2>/dev/null || true)
    if [ -n "$ssid" ]; then
      if [ "${#ssid}" -gt 14 ]; then
        ssid="$(printf '%.13s' "$ssid")…"
      fi
      net="󰖩 $ssid"
    else
      net="󰖪 Offline"
    fi
    cap=$(cat /sys/class/power_supply/BAT*/capacity 2>/dev/null | head -n1 || true)
    st=$(cat /sys/class/power_supply/BAT*/status 2>/dev/null | head -n1 || true)
    if [ -n "$cap" ]; then
      if [ "$st" = "Charging" ]; then
        bat="󰂄 ${cap}%"
      else
        bat="󰁹 ${cap}%"
      fi
      printf "%s  ·  %s\n" "$net" "$bat"
    else
      printf "%s\n" "$net"
    fi
    ;;
esac
