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

  if [[ ! -e "$src" ]]; then
    return 0
  fi
  if [[ -L "$dst" && "$(readlink -f "$dst")" == "$(readlink -f "$src")" ]]; then
    echo "[ok] $dst already linked to repo"
    return 0
  fi
  if [[ -e "$dst" || -L "$dst" ]]; then
    local bak="${dst}.bak-${BACKUP_STAMP}"
    echo "[backup] Moving existing $dst -> $bak"
    mv "$dst" "$bak"
  fi
  mkdir -p "$(dirname "$dst")"
  cp -a "$src" "$dst"
  echo "[installed] $dst"
}

mkdir -p "$CONFIG_DIR" "$SYSTEMD_USER_DIR"

for component in ronan-shell niri waybar wofi mako; do
  install_dir "$component"
done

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

if command -v python3 >/dev/null 2>&1 && [[ -f "$CONFIG_DIR/ronan-shell/scripts/ronan_theme.py" ]]; then
  echo "[theme] Applying default theme: moonlit-pack"
  python3 - "$CONFIG_DIR/ronan-shell/scripts" <<'PY' || true
import sys
sys.path.insert(0, sys.argv[1])
import ronan_theme
ronan_theme.apply_theme("moonlit-pack", notify=False)
PY
fi

if command -v systemctl >/dev/null 2>&1; then
  systemctl --user daemon-reload || true
  systemctl --user enable ronan-shell.service || true
  echo "[systemd] Enabled ronan-shell.service (start with: systemctl --user restart ronan-shell.service)"
fi

echo ""
echo "Installation complete!"
echo "Switch backends anytime with: ./switch-shell-backend.sh [python|rust]"
