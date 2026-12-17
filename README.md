# Ronan Shell

**Language:** **English** | [Bahasa Indonesia](README.id.md)

A custom Wayland desktop shell built for **Niri**, featuring a transparent Cyber-HUD widget suite, magnifying bottom dock, Command Deck launcher, Handheld Mode, dynamic themes, and an optional experimental pure-Rust backend.

---

## Quick Start (`git clone` & Install)

```bash
git clone https://github.com/Ronan-Calloway/Ronan-Shell.git
cd Ronan-Shell
chmod +x install.sh switch-shell-backend.sh
./install.sh
```

During installation, `./install.sh` will prompt you to choose a backend:
- **`[1] Python (GTK3 + gtk-layer-shell)`** — **Recommended / Stable** (full feature set).
- **`[2] Rust (ronan-shell-rs)`** — **Experimental / WIP** (builds from source via `cargo build --release`; several features such as dock zoom animation, synced lyrics, Spotify-priority audio widget, handheld mode parity, and window struts are still incomplete or broken).

Start or restart the shell service after installing:
```bash
systemctl --user restart ronan-shell.service
```

Switch backends anytime:
```bash
./switch-shell-backend.sh python   # Recommended
./switch-shell-backend.sh rust     # Experimental
```

> **Note:** Make sure your distro dependencies (listed in the [Cross-Distro Dependencies](#cross-distro-dependencies) section below) are installed before running `./install.sh`.

---

## Screenshots

| Desktop & Cyber-HUD | Command Deck (`SYS.LAUNCH`) |
| :---: | :---: |
| ![Desktop HUD](docs/screenshots/01-desktop-hud.jpg) | ![Command Deck](docs/screenshots/02-command-deck.jpg) |

| Handheld Mode (SteamOS-style UI) |
| :---: |
| ![Handheld Mode](docs/screenshots/03-handheld-mode.jpg) |

---

## Features

- **Waybar Top Bar**: Workspace indicator, clock, system monitor, network speed, Bluetooth, volume, battery, Quick Settings trigger, plus **auto-hiding optional pills** (`DB`, `Nix`, `BSD`, `Kali`, `Hermes`) powered by Waybar `exec-if` so they consume zero resources if you don't use them.
- **Desktop Cyber-HUD Widgets**: Transparent left system/calendar/storage/network/topology HUD and right reactor/media/cava-visualizer/LRCLIB-synced-lyrics/process HUD.
- **Magnifying Bottom Dock**: Smooth hover magnification, running window indicators, pinned apps, and app grid trigger.
- **Command Deck & Wallswitch**: Unified app launcher with live desktop preview and wallpaper carousel (`Mod+Space`, `Mod+Shift+T`).
- **Handheld Mode**: Controller-friendly fullscreen SteamOS-like library UI (`Mod+Shift+G`).
- **Popups, Notifications & OSD**: Integrated Control Center, Quick Settings, volume/brightness OSD, and Mako notifications.
- **Terminal Setup**: Matching `kitty.conf` palette and clean `RONAN SHELL` ASCII logo for `fastfetch`.

---

## Keybindings (Niri)

| Shortcut | Action |
| :--- | :--- |
| `Mod + Space` | Command Deck (`cyber-launcher`) |
| `Mod + D` | Ronan App Menu |
| `Mod + A` | Full-Screen App Grid |
| `Mod + P` / `Alt + Space` | Radial Fly-Pie Wheel |
| `Mod + N` | Notification & Calendar Center |
| `Mod + S` | Quick Settings Panel |
| `Mod + Shift + S` / `Mod + ,` | Ronan Shell Settings |
| `Mod + Shift + T` | Wallpaper & Theme Carousel (`wallswitch`) |
| `Mod + Shift + G` | Toggle Handheld Gaming Mode |
| `Mod + Alt + L` | Lock Screen |

---

## Repository Structure

```text
.
├── install.sh                 # English interactive installer (Python / Rust)
├── switch-shell-backend.sh    # Switch between python and rust backends
├── ronan-shell.service        # Systemd user service unit
├── ronan-shell/               # Core Python shell scripts, assets, themes
├── ronan-shell-rs/            # Experimental pure-Rust Wayland shell
├── niri/                      # Niri compositor configuration
├── waybar/                    # Waybar config (with exec-if auto-detection) & CSS
├── wofi/                      # Wofi styling
├── mako/                      # Notification daemon config
├── kitty/                     # Kitty terminal colorscheme & layout
├── fastfetch/                 # Fastfetch config & RONAN SHELL ASCII logo
└── docs/screenshots/          # README screenshots
```

---

## Cross-Distro Dependencies

Core runtime stack required across all distributions:
- **Compositor & Wayland tools**: `niri`, `waybar`, `wofi`, `mako`, `swaybg`, `swayidle`
- **Python GTK3 stack**: `python3`, `PyGObject` (`gi`), `gtk3`, `gtk-layer-shell`, `pycairo`, `Pillow`
- **Audio, Media & Hardware**: `cava`, `playerctl`, `wireplumber` (`wpctl`), `brightnessctl`, `grim`, `slurp`, `wl-clipboard`
- **Terminal & Font**: `kitty`, `fastfetch`, `JetBrainsMono Nerd Font`
- **Optional (only if choosing Rust backend)**: `rust`, `cargo` (`wayland-client` / build toolchain)

### Arch Linux / CachyOS
```bash
sudo pacman -S --needed niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python python-gobject python-cairo python-pillow gtk3 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  ttf-jetbrains-mono-nerd
# Optional for Rust backend:
sudo pacman -S --needed rust
```

### Fedora
```bash
sudo dnf install niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python3 python3-gobject python3-cairo python3-pillow gtk3 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard
# Install JetBrainsMono Nerd Font manually to ~/.local/share/fonts or via COPR
# Optional for Rust backend:
sudo dnf install rust cargo
```

### Ubuntu / Debian (24.04+ / Testing/Sid)
```bash
sudo apt update && sudo apt install -y waybar wofi mako-notifier swaybg swayidle kitty \
  python3 python3-gi python3-gi-cairo python3-pil gir1.2-gtk-3.0 gir1.2-gtklayershell-0.1 \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard
# Note: On older Ubuntu/Debian releases, niri and fastfetch may need to be built from source
# or installed via PPA / GitHub releases.
# Optional for Rust backend:
sudo apt install -y cargo rustc
```

### openSUSE Tumbleweed
```bash
sudo zypper install niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python3-gobject python3-gobject-Gdk python3-pycairo python3-Pillow \
  gtk3 typelib-1_0-GtkLayerShell-0_1 cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard
# Optional for Rust backend:
sudo zypper install rust cargo
```

### Void Linux
```bash
sudo xbps-install -S niri Waybar wofi mako swaybg swayidle kitty fastfetch \
  python3 python3-gobject python3-cairo python3-Pillow gtk+3 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  nerd-fonts-symbols-ttf
# Optional for Rust backend:
sudo xbps-install -S rust cargo
```

### Alpine Linux
```bash
sudo apk add niri waybar wofi mako swaybg swayidle kitty fastfetch \
  python3 py3-gobject3 py3-cairo py3-pillow gtk+3.0 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  font-jetbrains-mono-nerd
# Optional for Rust backend:
sudo apk add rust cargo
```

### Gentoo
Ensure `wayland`, `X` (if needed), and `introspection` USE flags are enabled where applicable:
```bash
sudo emerge -av gui-wm/niri gui-apps/waybar gui-apps/wofi gui-apps/mako \
  gui-apps/swaybg gui-apps/swayidle x11-terms/kitty app-misc/fastfetch \
  dev-python/pygobject dev-python/pycairo dev-python/pillow \
  gui-libs/gtk-layer-shell media-sound/cava media-sound/playerctl \
  media-video/wireplumber app-misc/brightnessctl gui-apps/grim gui-apps/slurp \
  gui-apps/wl-clipboard
# Optional for Rust backend:
sudo emerge -av dev-lang/rust
```

### NixOS / Nix
Add the packages to `environment.systemPackages` (or `home.packages`) and enable `programs.niri.enable = true;`:
```nix
environment.systemPackages = with pkgs; [
  waybar wofi mako swaybg swayidle kitty fastfetch
  (python3.withPackages (ps: with ps; [ pygobject3 pycairo pillow ]))
  gtk3 gtk-layer-shell cava playerctl wireplumber brightnessctl
  grim slurp wl-clipboard nerd-fonts.jetbrains-mono
];
```
*(Remember to include `gobject-introspection` / `wrapGAppsHook` in your shell environment so `GtkLayerShell` typelibs are discoverable.)*

---

## Troubleshooting

- **Shell doesn't start / widgets missing after login**
  Check service status and logs:
  ```bash
  systemctl --user status ronan-shell.service
  ls -la "$XDG_RUNTIME_DIR/ronan-shell/"
  cat "$XDG_RUNTIME_DIR/ronan-shell/ronan-daemon.log"
  ```
- **`ValueError: Namespace GtkLayerShell not available`**
  The GObject introspection typelib for `gtk-layer-shell` is missing. Install the `gtk-layer-shell` / `gir1.2-gtklayershell-0.1` / `typelib-1_0-GtkLayerShell-0_1` package for your distro.
- **No wallpaper appears (`swaybg` black/gray screen)**
  Default theme paths point to `~/Pictures/Wallpapers/...`. Place your wallpapers there or open Command Deck (`Mod+Space` -> `WALLPAPERS`) / `wallswitch` (`Mod+Shift+T`) to select an existing image.
- **Top bar icons `DB`, `Nix`, `BSD`, `Kali`, or `Hermes` are missing**
  This is intentional. Waybar uses `exec-if` to auto-hide those modules (and skip spawning their scripts) when `distrobox`, `nix`, `bsdctl`, Kali desktop entries, or `~/.hermes` are not present on your system.
- **Audio visualizer (`cava`) or synced lyrics not updating**
  Make sure `cava` and `playerctl` are installed and an MPRIS-compatible media player (such as Spotify or Firefox) is running.
- **Issues with the experimental Rust backend (`ronan-shell-rs`)**
  Switch back to the stable Python backend anytime:
  ```bash
  ./switch-shell-backend.sh python
  ```

---

## License

Licensed under the **GNU General Public License v3.0 or later** (`GPL-3.0-or-later`). See [LICENSE](LICENSE) for details.

