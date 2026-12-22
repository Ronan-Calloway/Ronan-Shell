#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
SYSTEMD_USER_DIR="$CONFIG_DIR/systemd/user"
BACKUP_STAMP="$(date +%Y%m%d-%H%M%S)"
BACKEND=""

usage() {
  cat <<'EOF'
Ronan Shell Installer (English)

Usage:
  ./install.sh [--backend python|rust]

Options:
  --backend python|rust   Select shell backend non-interactively.
  -h, --help              Show this help message.
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --backend)
      BACKEND="${2:-}"
      shift 2
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown option: $1" >&2
      usage
      exit 1
      ;;
  esac
done

echo "============================================================"
echo "  Ronan Shell Installer"
echo "============================================================"
echo ""

if [[ -z "$BACKEND" ]]; then
  echo "Choose which Ronan Shell backend you want to install:"
  echo "  [1] Python (GTK3 + gtk-layer-shell)  [Recommended / Stable]"
  echo "  [2] Rust   (ronan-shell-rs)          [EXPERIMENTAL / WIP]"
  echo ""
  echo "  WARNING for [2] Rust:"
  echo "  The pure-Rust backend is still in an experimental stage."
  echo "  Several features are incomplete or broken compared to the"
  echo "  Python backend (dock zoom animation, synced lyrics, Spotify"
  echo "  priority audio widget, handheld mode, window struts, etc.)."
  echo ""
  read -rp "Enter choice [1/2] (default: 1): " choice
  case "${choice:-1}" in
    1|python|py) BACKEND="python" ;;
    2|rust|rs)   BACKEND="rust" ;;
    *)
      echo "Invalid selection: $choice" >&2
      exit 1
      ;;
  esac
fi

if [[ "$BACKEND" != "python" && "$BACKEND" != "rust" ]]; then
  echo "Invalid backend '$BACKEND'. Expected 'python' or 'rust'." >&2
  exit 1
fi

if [[ "$BACKEND" == "rust" ]]; then
  echo ""
  echo "[!] WARNING: You selected the EXPERIMENTAL Rust backend."
  echo "    Expect missing or broken features. You can switch back anytime with:"
  echo "    $REPO_DIR/switch-shell-backend.sh python"
  echo ""
  if ! command -v cargo >/dev/null 2>&1; then
    echo "Error: 'cargo' is required to build ronan-shell-rs." >&2
    exit 1
  fi
fi

install_dir() {
  local name="$1"
  local src="$REPO_DIR/$name"
  local dst="$CONFIG_DIR/$name"
  local bak=""

  if [[ ! -e "$src" ]]; then
    return 0
  fi
  if [[ -L "$dst" && "$(readlink -f "$dst")" == "$(readlink -f "$src")" ]]; then
    echo "[ok] $dst already linked to repo"
    return 0
  fi
  if [[ -e "$dst" || -L "$dst" ]]; then
    bak="${dst}.bak-${BACKUP_STAMP}"
    echo "[backup] Moving existing $dst -> $bak"
    mv "$dst" "$bak"
  fi
  mkdir -p "$(dirname "$dst")"
  cp -a "$src" "$dst"
  # Never reset the user's saved shell state (theme, settings, wallpaper) on reinstall.
  if [[ "$name" == "ronan-shell" && -n "$bak" && -d "$bak" ]]; then
    for state_file in shell-settings.json current-wallpaper dock-pins.json fly-pie.json wallpaper-dirs.json plugins-state.json backend; do
      if [[ -f "$bak/$state_file" ]]; then
        cp -a "$bak/$state_file" "$dst/$state_file"
      fi
    done
    if [[ -d "$bak/themes" ]]; then
      mkdir -p "$dst/themes"
      for theme_file in "$bak"/themes/*.json; do
        [[ -f "$theme_file" ]] || continue
        base_name="$(basename "$theme_file")"
        if [[ ! -f "$dst/themes/$base_name" ]]; then
          cp -a "$theme_file" "$dst/themes/$base_name"
        fi
      done
    fi
  fi
  echo "[installed] $dst"
}

install_file() {
  local src="$1"
  local dst="$2"
  local mode="${3:-644}"
  local rewrite_path="${4:-0}"

  if [[ ! -f "$src" ]]; then
    return 0
  fi
  local tmp
  tmp="$(mktemp)"
  cp "$src" "$tmp"
  if [[ "$rewrite_path" == "1" ]]; then
    sed -i "s|/home/ronancalloway|$HOME|g" "$tmp"
  fi
  mkdir -p "$(dirname "$dst")"
  if [[ -f "$dst" ]] && ! cmp -s "$tmp" "$dst"; then
    local bak="${dst}.bak-${BACKUP_STAMP}"
    cp -a "$dst" "$bak"
    echo "[backup] $dst -> $bak"
  fi
  install -m "$mode" "$tmp" "$dst"
  rm -f "$tmp"
  echo "[installed] $dst"
}

mkdir -p "$CONFIG_DIR" "$SYSTEMD_USER_DIR"

for component in ronan-shell niri waybar wofi mako; do
  install_dir "$component"
done

# GTK 3/4 appearance presets (cursor, font, icon theme).
for gtk_ver in 3.0 4.0; do
  install_file "$REPO_DIR/gtk/gtk-$gtk_ver/settings.ini" "$CONFIG_DIR/gtk-$gtk_ver/settings.ini" 600 0
done

# Wallswitch wallpaper/theme carousel and CLI helpers.
if [[ -d "$REPO_DIR/wallswitch" ]]; then
  mkdir -p "$HOME/.local/bin" "$HOME/.local/lib/wallswitch" "$HOME/.local/share/wallswitch"
  for ws_script in wallswitch wallswitch-thumbs wallswitch-carousel; do
    install_file "$REPO_DIR/wallswitch/bin/$ws_script" "$HOME/.local/bin/$ws_script" 755 0
  done
  install_file "$REPO_DIR/wallswitch/lib/wallswitch/common.py" "$HOME/.local/lib/wallswitch/common.py" 644 0
  install_file "$REPO_DIR/wallswitch/share/wallswitch/rofi.rasi" "$HOME/.local/share/wallswitch/rofi.rasi" 644 0
  install_file "$REPO_DIR/wallswitch/share/wallswitch/config.example.json" "$HOME/.local/share/wallswitch/config.example.json" 644 0
  install_file "$REPO_DIR/wallswitch/config.json" "$CONFIG_DIR/wallswitch/config.json" 644 1
fi

# Satty region screenshot helper and launcher entry.
install_file "$REPO_DIR/ronan-shell/scripts/screenshot-region-satty" "$HOME/.local/bin/screenshot-region-satty" 755 0
install_file "$REPO_DIR/ronan-shell/scripts/satty-region-screenshot.desktop" "$HOME/.local/share/applications/satty-region-screenshot.desktop" 644 1

for cfg_file in \
  "$CONFIG_DIR/niri/config.kdl" \
  "$CONFIG_DIR/waybar/style.css" \
  "$CONFIG_DIR/ronan-shell/fly-pie.json" \
  "$CONFIG_DIR/ronan-shell/wallpaper-dirs.json" \
  "$CONFIG_DIR/ronan-shell/current-wallpaper"
do
  if [[ -f "$cfg_file" ]]; then
    sed -i "s|/home/ronancalloway|$HOME|g" "$cfg_file"
  fi
done

if [[ -f "$REPO_DIR/fastfetch/config.jsonc" ]]; then
  mkdir -p "$CONFIG_DIR/fastfetch"
  cp -a "$REPO_DIR/fastfetch/." "$CONFIG_DIR/fastfetch/"
  if [[ -f "$CONFIG_DIR/fastfetch/config.jsonc" ]]; then
    sed -i "s|/home/ronancalloway|$HOME|g" "$CONFIG_DIR/fastfetch/config.jsonc"
  fi
  echo "[installed] $CONFIG_DIR/fastfetch"
fi

if [[ -f "$REPO_DIR/kitty/kitty.conf" ]]; then
  mkdir -p "$CONFIG_DIR/kitty"
  cp -a "$REPO_DIR/kitty/kitty.conf" "$CONFIG_DIR/kitty/kitty.conf"
  echo "[installed] $CONFIG_DIR/kitty/kitty.conf"
fi

if [[ -f "$REPO_DIR/ronan-shell.service" ]]; then
  cp -f "$REPO_DIR/ronan-shell.service" "$SYSTEMD_USER_DIR/ronan-shell.service"
  echo "[installed] $SYSTEMD_USER_DIR/ronan-shell.service"
fi

if [[ "$BACKEND" == "rust" ]]; then
  echo "[build] Building ronan-shell-rs in release mode..."
  (cd "$REPO_DIR/ronan-shell-rs" && cargo build --release)
  mkdir -p "$HOME/.local/bin"
  cp -f "$REPO_DIR/ronan-shell-rs/target/release/ronan-shell-rs" "$HOME/.local/bin/ronan-shell-rs"
  echo "[installed] $HOME/.local/bin/ronan-shell-rs"
fi

mkdir -p "$CONFIG_DIR/ronan-shell"
printf '%s\n' "$BACKEND" > "$CONFIG_DIR/ronan-shell/backend"
echo "[config] Active backend set to: $BACKEND"

# Build the animated Rune-Dragon-Pixel XCursor theme from the bundled sprite sheet.
cursor_sheet="$CONFIG_DIR/ronan-shell/assets/rune-dragon-cursor-sheet.jpg"
cursor_builder="$CONFIG_DIR/ronan-shell/scripts/build-rune-dragon-cursor.py"
if command -v python3 >/dev/null 2>&1 && [[ -f "$cursor_sheet" && -f "$cursor_builder" ]]; then
  if python3 -c 'import numpy, PIL' >/dev/null 2>&1; then
    echo "[cursor] Building Rune-Dragon-Pixel animated cursor theme..."
    if python3 "$cursor_builder" >/dev/null; then
      echo "[cursor] Installed $HOME/.local/share/icons/Rune-Dragon-Pixel"
    else
      echo "[warn] Cursor build failed; rebuild with: python3 $cursor_builder" >&2
    fi
  else
    echo "[warn] Skipping cursor build (Python numpy + Pillow required)"
  fi
fi

if command -v python3 >/dev/null 2>&1 && [[ -f "$CONFIG_DIR/ronan-shell/scripts/ronan_theme.py" ]]; then
  python3 - "$CONFIG_DIR/ronan-shell/scripts" <<'PY' || true
import json, os, sys
sys.path.insert(0, sys.argv[1])
import ronan_theme
cfg_path = os.path.expanduser("~/.config/ronan-shell/shell-settings.json")
current = ""
try:
    with open(cfg_path, "r", encoding="utf-8") as fh:
        current = (json.load(fh).get("appearance") or {}).get("theme", "")
except (OSError, ValueError):
    pass
themes = {t["id"] for t in ronan_theme.list_themes()}
if current in themes:
    print(f"[theme] Keeping existing theme: {current}")
else:
    target = ronan_theme.DEFAULT_THEME_ID
    print(f"[theme] Applying default theme: {target}")
    ronan_theme.apply_theme(target, notify=False)
PY
fi

if command -v systemctl >/dev/null 2>&1; then
  if [[ "$BACKEND" == "python" ]]; then
    # ronan-notify owns org.freedesktop.Notifications; mask Mako to prevent D-Bus auto-start.
    systemctl --user stop mako.service >/dev/null 2>&1 || true
    ln -sfn /dev/null "$SYSTEMD_USER_DIR/mako.service"
    echo "[systemd] Masked mako.service (built-in ronan-notify owns notifications)"
  elif [[ -L "$SYSTEMD_USER_DIR/mako.service" && "$(readlink "$SYSTEMD_USER_DIR/mako.service")" == "/dev/null" ]]; then
    # The experimental Rust backend has no notification daemon; keep Mako available.
    rm -f "$SYSTEMD_USER_DIR/mako.service"
    echo "[systemd] Unmasked mako.service (Rust backend uses Mako for notifications)"
  fi
  systemctl --user daemon-reload || true
  systemctl --user enable ronan-shell.service || true
  echo "[systemd] Enabled ronan-shell.service (start with: systemctl --user restart ronan-shell.service)"
fi

echo ""
echo "Installation complete!"
echo "Switch backends anytime with: ./switch-shell-backend.sh [python|rust]"
