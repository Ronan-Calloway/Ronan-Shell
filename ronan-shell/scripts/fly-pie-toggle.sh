#!/bin/sh
# Fast Fly-Pie toggle: signal the resident daemon instead of spawning Python+GTK.
set -u

runtime="${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/ronan-shell"
pidfile="$runtime/fly-pie.pid"
scripts="$HOME/.config/ronan-shell/scripts"

valid_pid() {
    [ -f "$pidfile" ] || return 1
    pid=$(cat "$pidfile" 2>/dev/null) || return 1
    case "$pid" in
        ''|*[!0-9]*) return 1 ;;
    esac
    [ "$pid" -gt 1 ] 2>/dev/null || return 1
    [ -r "/proc/$pid/cmdline" ] || return 1
    tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q 'fly-pie\.py' || return 1
    printf '%s\n' "$pid"
}

if pid=$(valid_pid); then
    kill -USR1 "$pid" 2>/dev/null && exit 0
fi

[ -f "$pidfile" ] && rm -f "$pidfile" 2>/dev/null
mkdir -p "$runtime"

if command -v setsid >/dev/null 2>&1; then
    setsid /usr/bin/python3 "$scripts/fly-pie.py" --hidden >>"$runtime/fly-pie.log" 2>&1 < /dev/null &
else
    nohup /usr/bin/python3 "$scripts/fly-pie.py" --hidden >>"$runtime/fly-pie.log" 2>&1 < /dev/null &
fi

i=0
while [ "$i" -lt 120 ]; do
    if pid=$(valid_pid); then
        kill -USR1 "$pid" 2>/dev/null && exit 0
    fi
    sleep 0.05
    i=$((i + 1))
done
exit 0
