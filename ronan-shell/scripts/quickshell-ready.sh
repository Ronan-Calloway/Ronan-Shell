#!/bin/sh
# Ensure the requested configuration has an IPC server before sending an action.
set -eu
config=$1
handler=${2:-}

ready() {
    if [ -n "$handler" ]; then
        timeout 1s /usr/bin/qs -p "$config" ipc call "$handler" isOpen >/dev/null 2>&1
    else
        timeout 1s /usr/bin/qs -p "$config" ipc show >/dev/null 2>&1
    fi
}

ready && exit 0
systemd_unit=ronan-quickshell.service
if [ "$config" = "$HOME/.config/ronan-shell/quickshell" ] &&
    [ "$(systemctl --user show "$systemd_unit" -p LoadState --value 2>/dev/null)" = loaded ]; then
    # Concurrent shortcut calls share a single systemd job.
    systemctl --user start --no-block "$systemd_unit"
else
    /usr/bin/qs --no-duplicate --daemonize -p "$config" >/dev/null 2>&1 &
fi

attempt=0
while [ "$attempt" -lt 35 ]; do
    ready && exit 0
    sleep 0.1
    attempt=$((attempt + 1))
done
printf 'Quickshell IPC is unavailable for %s\n' "$config" >&2
exit 1
