#!/usr/bin/env bash
set -euo pipefail

SRC_DAEMON="$HOME/.config/ronan-shell/scripts/ronan-power-daemon.py"
DST_BIN="/usr/local/bin/ronan-power-daemon"
UNIT_FILE="/etc/systemd/system/ronan-power.service"
CFG_PATH="$HOME/.config/ronan-shell/shell-settings.json"

install -m 0755 -o root -g root "$SRC_DAEMON" "$DST_BIN"

cat >"$UNIT_FILE" <<EOF
[Unit]
Description=Ronan Shell Hardware Performance & Extreme Battery Saver Daemon
After=multi-user.target

[Service]
Type=simple
RuntimeDirectory=ronan-power
RuntimeDirectoryMode=0755
ExecStart=/usr/bin/python3 /usr/local/bin/ronan-power-daemon --config ${CFG_PATH} --state /run/ronan-power/state.json
Restart=on-failure
RestartSec=3

[Install]
WantedBy=multi-user.target
EOF

chmod 0644 "$UNIT_FILE"
systemctl daemon-reload
systemctl enable ronan-power.service
systemctl restart ronan-power.service
systemctl is-active ronan-power.service
