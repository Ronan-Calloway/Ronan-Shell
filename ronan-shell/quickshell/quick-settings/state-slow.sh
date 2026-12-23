#!/bin/sh
# Slow state probe (NetworkManager / BlueTooth / media helpers).
# Runs only while the panel is open. Prints key=value lines.
uid="$(id -u)"

have_nm=0; command -v nmcli >/dev/null 2>&1 && have_nm=1
have_bt=0; command -v bluetoothctl >/dev/null 2>&1 && have_bt=1
have_mmcli=0; command -v mmcli >/dev/null 2>&1 && have_mmcli=1
have_pl=0; command -v playerctl >/dev/null 2>&1 && have_pl=1

wifi=""; conn=""; ssid=""; active=""; devs=""; vpns=""; hs=0
if [ "$have_nm" = 1 ]; then
    wifi="$(nmcli radio wifi 2>/dev/null)"
    conn="$(nmcli networking connectivity 2>/dev/null)"
    active="$(nmcli -t -f NAME,TYPE connection show --active 2>/dev/null)"
    devs="$(nmcli -t -f TYPE device 2>/dev/null | tr '\n' '|')"
    vpns="$(nmcli -t -f NAME,TYPE connection show 2>/dev/null | grep -E ':(vpn|wireguard)$' | cut -d: -f1 | tr '\n' '|')"
    ssid="$(printf '%s\n' "$active" | sed -n 's/^\(.*\):802-11-wireless$/\1/p' | head -1)"
    if printf '%s\n' "$active" | grep -q '^Hotspot:'; then
        hs=1
    fi
fi

bt_on=0; bt_dev=""
if [ "$have_bt" = 1 ]; then
    if bluetoothctl show 2>/dev/null | grep -q "Powered: yes"; then
        bt_on=1
        bt_dev="$(bluetoothctl devices Connected 2>/dev/null | sed -n 's/^Device [0-9A-Fa-f:]* //p' | head -1)"
    fi
fi

has_modem=0
if [ "$have_mmcli" = 1 ] && mmcli -L 2>/dev/null | grep -q "Modem"; then
    has_modem=1
fi

nl_name=""; nl_path=""; rec_name=""; rec_path=""
for n in wlsunset gammastep; do
    p="$(command -v "$n" 2>/dev/null || true)"
    [ -n "$p" ] || p="$HOME/.local/bin/$n"
    if [ -x "$p" ]; then
        nl_name="$n"
        nl_path="$p"
        break
    fi
done
for n in wf-recorder wl-screenrec; do
    p="$(command -v "$n" 2>/dev/null || true)"
    [ -n "$p" ] || p="$HOME/.local/bin/$n"
    if [ -x "$p" ]; then
        rec_name="$n"
        rec_path="$p"
        break
    fi
done
nl_on=0; rec_on=0
[ -n "$nl_name" ] && pgrep -u "$uid" -x "$nl_name" >/dev/null 2>&1 && nl_on=1
[ -n "$rec_name" ] && pgrep -u "$uid" -x "$rec_name" >/dev/null 2>&1 && rec_on=1

has_iio=0
for d in /sys/bus/iio/devices/*; do
    [ -f "$d/in_accel_x_raw" ] && has_iio=1 && break
done
has_nfc=0
[ -d /sys/class/nfc ] && [ -n "$(ls -A /sys/class/nfc 2>/dev/null)" ] && has_nfc=1
has_torch=0
for d in /sys/class/leds/*; do
    n="$(basename "$d" 2>/dev/null | tr 'A-Z' 'a-z')"
    case "$n" in *torch*|*flash*) has_torch=1; break;; esac
done

active_flat="$(printf '%s\n' "$active" | sed '/^$/d' | tr '\n' '|')"
printf 'have_nm=%s\nhave_bt=%s\nhave_pl=%s\n' "$have_nm" "$have_bt" "$have_pl"
printf 'wifi=%s\nconn=%s\nssid=%s\nactive=%s\ndevs=%s\nvpns=%s\nhs=%s\n' "$wifi" "$conn" "$ssid" "$active_flat" "$devs" "$vpns" "$hs"
printf 'bt_on=%s\nbt_dev=%s\nhas_modem=%s\nnl_on=%s\nnl_name=%s\nnl_path=%s\nrec_on=%s\nrec_name=%s\nrec_path=%s\n' \
    "$bt_on" "$bt_dev" "$has_modem" "$nl_on" "$nl_name" "$nl_path" "$rec_on" "$rec_name" "$rec_path"
printf 'has_iio=%s\nhas_nfc=%s\nhas_torch=%s\n' "$has_iio" "$has_nfc" "$has_torch"
