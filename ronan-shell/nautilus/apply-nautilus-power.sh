#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
SRC_NAUTILUS="${REPO_ROOT}/ronan-shell/nautilus"
SRC_SCRIPTS="${REPO_ROOT}/ronan-shell/scripts"
SRC_SYSTEMD="${REPO_ROOT}/ronan-shell/systemd"

DST_SCRIPTS_DIR="${HOME}/.local/share/nautilus/scripts"
DST_NAUTILUS_CFG="${HOME}/.config/nautilus"
DST_TEMPLATES="${HOME}/Templates"
DST_RONAN_SCRIPTS="${HOME}/.config/ronan-shell/scripts"
DST_SYSTEMD_USER="${HOME}/.config/systemd/user"
BOOKMARKS_FILE="${HOME}/.config/gtk-3.0/bookmarks"

echo "[1/6] Syncing helper scripts & systemd unit..."
mkdir -p "$DST_RONAN_SCRIPTS" "$DST_SYSTEMD_USER" "$DST_NAUTILUS_CFG" "$DST_TEMPLATES"
install -m 755 "${SRC_SCRIPTS}/nautilus_common.sh" "${DST_RONAN_SCRIPTS}/nautilus_common.sh"
install -m 755 "${SRC_SCRIPTS}/freebsd-nautilus-mount.py" "${DST_RONAN_SCRIPTS}/freebsd-nautilus-mount.py"
install -m 644 "${SRC_SYSTEMD}/ronan-freebsd-automount.service" "${DST_SYSTEMD_USER}/ronan-freebsd-automount.service"

echo "[2/6] Syncing Nautilus scripts, accelerators & templates..."
mkdir -p "$DST_SCRIPTS_DIR"
if command -v rsync >/dev/null 2>&1; then
    rsync -a --delete "${SRC_NAUTILUS}/scripts/" "${DST_SCRIPTS_DIR}/"
else
    find "$DST_SCRIPTS_DIR" -mindepth 1 -delete
    cp -a "${SRC_NAUTILUS}/scripts/." "${DST_SCRIPTS_DIR}/"
fi
find "$DST_SCRIPTS_DIR" -type f -exec chmod +x {} +

install -m 644 "${SRC_NAUTILUS}/scripts-accels" "${DST_NAUTILUS_CFG}/scripts-accels"
cp -a "${SRC_NAUTILUS}/templates/." "${DST_TEMPLATES}/"
chmod +x "${DST_TEMPLATES}/Bash Script.sh" "${DST_TEMPLATES}/Python Script.py"

echo "[3/6] Applying Nautilus & GTK FileChooser power settings..."
gsettings set org.gnome.nautilus.preferences show-create-link true
gsettings set org.gnome.nautilus.preferences show-delete-permanently true
gsettings set org.gnome.nautilus.preferences recursive-search 'always'
gsettings set org.gnome.nautilus.preferences show-directory-item-counts 'always'
gsettings set org.gnome.nautilus.preferences show-image-thumbnails 'always'
gsettings set org.gnome.nautilus.preferences thumbnail-limit 100
gsettings set org.gnome.nautilus.preferences date-time-format 'detailed'
gsettings set org.gnome.nautilus.list-view use-tree-view true
gsettings set org.gnome.nautilus.list-view default-visible-columns "['name', 'size', 'type', 'permissions', 'date_modified']"
gsettings set org.gnome.nautilus.icon-view captions "['size', 'date_modified', 'none']"
gsettings set org.gtk.gtk4.Settings.FileChooser sort-directories-first true
gsettings set org.gtk.Settings.FileChooser sort-directories-first true

echo "[4/6] Updating GTK bookmarks idempotently (preserving existing entries)..."
python3 - "$BOOKMARKS_FILE" "$HOME" <<'PY'
import pathlib
import sys

bm_path = pathlib.Path(sys.argv[1])
home = sys.argv[2]
bm_path.parent.mkdir(parents=True, exist_ok=True)

existing_lines = []
if bm_path.is_file():
    existing_lines = [line.rstrip("\n") for line in bm_path.read_text(encoding="utf-8").splitlines() if line.strip()]

existing_uris = {line.split(" ", 1)[0].strip() for line in existing_lines}

desired = [
    ("sftp://ronancalloway@127.0.0.1:2222/", "FreeBSD (/)"),
    ("sftp://ronancalloway@127.0.0.1:2222/home/ronancalloway", "FreeBSD Home"),
    (f"file://{home}/FreeBSD", "FreeBSD Shared"),
]

for uri, label in desired:
    if uri not in existing_uris:
        existing_lines.append(f"{uri} {label}")
        existing_uris.add(uri)

bm_path.write_text("\n".join(existing_lines) + "\n", encoding="utf-8")
PY

echo "[5/6] Preparing ~/FreeBSD mountpoints & enabling auto-mount daemon..."
python3 "${DST_RONAN_SCRIPTS}/freebsd-nautilus-mount.py" status >/dev/null
systemctl --user daemon-reload
systemctl --user enable --now ronan-freebsd-automount.service
systemctl --user restart ronan-freebsd-automount.service

echo "[6/6] Quitting existing Nautilus instance cleanly..."
nautilus -q >/dev/null 2>&1 || true
echo "Done! Nautilus Power Suite & FreeBSD integration applied."

