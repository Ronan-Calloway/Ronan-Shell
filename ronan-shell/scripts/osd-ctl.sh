#!/bin/sh
set -eu

action="${1:-}"
runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"
fifo="$runtime/osd.fifo"
scripts="$HOME/.config/ronan-shell/scripts"

ensure_osd() {
    if [ -p "$fifo" ] && [ -f "$runtime/daemon.pid" ]; then
        dpid=$(cat "$runtime/daemon.pid" 2>/dev/null || true)
        if [ -n "${dpid:-}" ] && kill -0 "$dpid" 2>/dev/null; then
            return 0
        fi
    fi
    if ! pgrep -u "$(id -u)" -f "^/usr/bin/python3 .*/ronan-shell/scripts/osd\\.py" >/dev/null 2>&1; then
        mkdir -p "$runtime"
        /usr/bin/python3 "$scripts/osd.py" >/dev/null 2>&1 &
        # Wait briefly for FIFO creation on cold start
        i=0
        while [ ! -p "$fifo" ] && [ "$i" -lt 20 ]; do
            sleep 0.05
            i=$((i + 1))
        done
    fi
}

send_osd() {
    ensure_osd
    if [ -p "$fifo" ]; then
        printf '%s\n' "$1" > "$fifo" 2>/dev/null || true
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
        # Format: "Volume: 0.45" or "Volume: 0.45 [MUTED]"
        pct=$(printf '%s' "$out" | awk '{for(i=1;i<=NF;i++) if($i ~ /^[0-9.]+$/){printf "%d", ($i*100)+0.5; exit}}')
        muted=0
        case "$out" in
            *MUTED*) muted=1 ;;
        esac
        send_osd "volume ${pct:-0} $muted"
        ;;
    bri-*)
        pct=$(brightnessctl -m 2>/dev/null | awk -F, '{gsub(/%/, "", $4); print $4; exit}')
        send_osd "brightness ${pct:-0}"
        ;;
esac

