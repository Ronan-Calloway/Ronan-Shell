#!/usr/bin/env bash
set -euo pipefail

mkdir -p /etc/pacman.d/hooks

cat >/etc/pacman.d/hooks/99-ronan-menu-sync.hook <<'EOF'
[Trigger]
Operation = Install
Operation = Upgrade
Operation = Remove
Type = Path
Target = usr/share/applications/*.desktop
Target = usr/share/desktop-directories/*.directory

[Action]
Description = Syncing Ronan Shell application menu cache...
When = PostTransaction
Exec = /usr/bin/su -s /bin/sh "${SUDO_USER:-$USER}" -c '$HOME/.config/ronan-shell/scripts/ronan-ctl popups reload-menus >/dev/null 2>&1 || true'
EOF

chmod 0644 /etc/pacman.d/hooks/99-ronan-menu-sync.hook
echo "Installed /etc/pacman.d/hooks/99-ronan-menu-sync.hook"

