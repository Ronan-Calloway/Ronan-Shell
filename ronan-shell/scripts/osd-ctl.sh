#!/bin/sh
set -eu

action="${1:-}"
config="$HOME/.config/ronan-shell"
runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"
fifo="$runtime/osd.fifo"
scripts="$config/scripts"
qs_host="$config/quickshell"

osd_backend="quickshell"
if [ -r "$config/osd-backend" ]; then
    osd_backend=$(tr -d '[:space:]' < "$config/osd-backend" 2>/dev/null || printf 'quickshell')
fi

ensure_gtk_osd() {
    if [ -p "$fifo" ] && [ -f "$runtime/daemon.pid" ]; then
        dpid=$(cat "$runtime/daemon.pid" 2>/dev/null || true)
        if [ -n "${dpid:-}" ] && kill -0 "$dpid" 2>/dev/null; then
            return 0
        fi
    fi
    if ! pgrep -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/osd\\.py" >/dev/null 2>&1; then
        mkdir -p "$runtime"
        /usr/bin/python3 "$scripts/osd.py" >/dev/null 2>&1 &
        i=0
        while [ ! -p "$fifo" ] && [ "$i" -lt 20 ]; do
            sleep 0.05
            i=$((i + 1))
        done
    fi
}

case "$action" in
    vol-up)
        wpctl set-volume -l 1.0 @DEFAULT_AUDIO_SINK@ 5%+
        ;;
    vol-down)
        wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-
        ;;
    vol-mute)
        wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle
        ;;
    bri-up)
        brightnessctl -q set +5%
        ;;
    bri-down)
        brightnessctl -q set 5%-
        ;;
    *)
        exit 1
        ;;
esac

case "$action" in
    vol-*)
        out=$(wpctl get-volume @DEFAULT_AUDIO_SINK@ 2>/dev/null || true)
        pct=$(printf '%s' "$out" | awk '{for(i=1;i<=NF;i++) if($i ~ /^[0-9.]+$/){printf "%d", ($i*100)+0.5; exit}}')
        muted_bool="false"
        muted_num=0
        case "$out" in
            *MUTED*) muted_bool="true"; muted_num=1 ;;
        esac
        if [ "$osd_backend" = "quickshell" ] && [ -x /usr/bin/qs ]; then
            timeout 1s /usr/bin/qs -p "$qs_host" ipc call osd showVolume "${pct:-0}" "$muted_bool" >/dev/null 2>&1 || true
        else
            ensure_gtk_osd
            [ -p "$fifo" ] && printf 'volume %s %s\n' "${pct:-0}" "$muted_num" > "$fifo" 2>/dev/null || true
        fi
        ;;
    bri-*)
        pct=$(brightnessctl -m 2>/dev/null | awk -F, '{gsub(/%/, "", $4); print $4; exit}')
        if [ "$osd_backend" = "quickshell" ] && [ -x /usr/bin/qs ]; then
            timeout 1s /usr/bin/qs -p "$qs_host" ipc call osd showBrightness "${pct:-0}" >/dev/null 2>&1 || true
        else
            ensure_gtk_osd
            [ -p "$fifo" ] && printf 'brightness %s\n' "${pct:-0}" > "$fifo" 2>/dev/null || true
        fi
        ;;
esac
