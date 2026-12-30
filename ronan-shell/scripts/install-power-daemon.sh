#!/usr/bin/env bash
set -euo pipefail

SRC_DAEMON="$HOME/.config/ronan-shell/scripts/ronan-power-daemon.py"
DST_BIN="/usr/local/bin/ronan-power-daemon"
LIMIT15_BIN="/usr/local/bin/limit15"
UNIT_FILE="/etc/systemd/system/ronan-power.service"
CFG_PATH="$HOME/.config/ronan-shell/shell-settings.json"

install -m 0755 -o root -g root "$SRC_DAEMON" "$DST_BIN"

cat >"$LIMIT15_BIN" <<'EOF'
#!/bin/bash
exec /usr/bin/ryzenadj \
  --stapm-limit=14000 \
  --fast-limit=18000 \
  --slow-limit=12000 \
  --tctl-temp=85
EOF
chmod 0755 "$LIMIT15_BIN"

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
