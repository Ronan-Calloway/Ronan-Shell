# Ronan Shell

**Language:** **English** | [Bahasa Indonesia](README.id.md)

A custom Wayland desktop shell built for **Niri**, featuring a transparent Cyber-HUD widget suite, magnifying bottom dock, Command Deck launcher, Handheld Mode, dynamic themes, built-in notifications, and an optional experimental pure-Rust backend.

---

## Quick Start (`git clone` & Install)

```bash
git clone https://github.com/Ronan-Calloway/Ronan-Shell.git
cd Ronan-Shell
chmod +x install.sh switch-shell-backend.sh
./install.sh
```

During installation, `./install.sh` prompts for a backend:
- **`[1] Python (GTK3 + gtk-layer-shell)`** — **Recommended / Stable** (full feature set).
- **`[2] Rust (ronan-shell-rs)`** — **Experimental / WIP** (builds from source via `cargo build --release`; dock zoom animation, synced lyrics, Spotify-priority audio widget, handheld mode parity, and window struts are still incomplete or broken).

What `./install.sh` sets up:
- Copies `ronan-shell`, `niri`, `waybar`, `wofi`, and legacy `mako` configs into `~/.config` (existing dirs are backed up).
- Installs GTK 3/4 presets (`gtk/` → `~/.config/gtk-3.0/settings.ini` and `gtk-4.0/settings.ini`).
- Installs Wallswitch helpers, shared library, rofi theme, and a starter `~/.config/wallswitch/config.json`.
- Installs the Satty region screenshot helper to `~/.local/bin/screenshot-region-satty` plus its desktop entry.
- Builds the animated `Rune-Dragon-Pixel` XCursor theme from the bundled sprite sheet (needs Python `numpy` + `Pillow`).
- Masks `mako.service` at the user level (Python backend) so the built-in `ronan-notify` daemon can own `org.freedesktop.Notifications`; the experimental Rust backend leaves Mako available.
- Applies the default `rayin-rpg` theme (keeps your existing theme on reinstall) and enables `ronan-shell.service`.

Start or restart the shell service after installing:
```bash
systemctl --user restart ronan-shell.service
```

Switch backends anytime:
```bash
./switch-shell-backend.sh python   # Recommended
./switch-shell-backend.sh rust     # Experimental
```

> **Note:** Install the distro dependencies in the [Cross-Distro Dependencies](#cross-distro-dependencies) section before running `./install.sh`.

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

- **Waybar Top Bar**: Workspace indicator, clock, system monitor, network speed, Bluetooth, volume, battery, Quick Settings trigger, plus **auto-hiding optional pills** (`DB`, `Nix`, `BSD`, `Kali`, `Hermes`) powered by Waybar `exec-if` so they consume zero resources if unused.
- **Desktop Cyber-HUD Widgets**: Transparent left system/calendar/storage/network/topology HUD and right reactor/media/cava-visualizer/LRCLIB-synced-lyrics/process HUD.
- **Magnifying Bottom Dock**: Smooth hover magnification, running window indicators, pinned apps, and app grid trigger.
- **Command Deck & Wallswitch**: Unified app launcher (`Mod+Space`), full-screen app grid (`Mod+A`), and wallpaper/theme carousel (`Mod+Shift+T`). Wallswitch is installed by `install.sh` and configured in `~/.config/wallswitch/config.json`.
- **Handheld Mode**: Controller-friendly fullscreen SteamOS-like library UI (`Mod+Shift+G`).
- **Built-in Notifications & OSD**: `ronan-notify` (hosted by `ronan-daemon.py`) provides toasts, inline replies, DND, and notification history for the Notification & Calendar Center. `.config/mako/config` is kept only as legacy compatibility; `mako.service` is masked during install to avoid D-Bus ownership conflicts. The experimental Rust backend has no notification daemon, so `switch-shell-backend.sh rust` unmasks Mako, and switching back to Python re-masks it.
- **Quick Settings Extras**: Night Light (`wlsunset` or `gammastep`), Screen Record (`wf-recorder` or `wl-screenrec`, saved to `~/Videos/rec-<timestamp>.mp4`), DND, volume/brightness/media controls.
- **Screenshots & Satty**: Niri's built-in `Print`/`Ctrl+Print`/`Alt+Print` screenshot actions plus `screenshot-region-satty` (desktop entry **Screenshot with Satty**) for region capture, annotation, clipboard copy, and saving to `~/Pictures/Screenshots`.
- **Appearance, GTK & Cursor**: Installer writes GTK 3/4 `settings.ini`, builds the animated `Rune-Dragon-Pixel` cursor pack, and applies matching `kitty` + `fastfetch` (`RONAN SHELL` ASCII) configs. GTK presets reference `Colorful-Dark-Icons`, which is optional/external and falls back if not installed.
- **Config-Driven Idle & Lock**: Startup reads `idle.lock_timeout`, `idle.dpms_timeout`, and `idle.lock_before_sleep` from `~/.config/ronan-shell/shell-settings.json` (same path as Settings → Idle & DND) and applies them to `swayidle`.

---

## Keybindings (Niri)

All keybindings are defined in `niri/config.kdl`.

### Shell & Apps

| Shortcut | Action |
| :--- | :--- |
| `Mod + Space` | Command Deck (`cyber-launcher`) |
| `Mod + D` | Ronan App Menu |
| `Mod + A` | Full-Screen App Grid |
| `Mod + P` / `Alt + Space` | Radial Fly-Pie Wheel |
| `Mod + Shift + P` | Fly-Pie Settings |
| `Mod + N` | Notification & Calendar Center |
| `Mod + S` | Quick Settings Panel |
| `Mod + Shift + S` / `Mod + ,` | Ronan Shell Settings |
| `Mod + Shift + T` | Theme & Wallpaper Carousel (`wallswitch carousel`) |
| `Mod + Alt + T` | Open Themes Gallery in Ronan Settings |
| `Mod + T` / `Mod + Enter` | Open Terminal (`kitty`) |
| `Mod + E` | File Manager (`dolphin`) |
| `Mod + B` | Web Browser (`firefox`) |
| `Mod + Shift + G` | Toggle Handheld Gaming Mode |
| `Mod + Alt + L` / `XF86ScreenSaver` | Lock Screen (`hyprlock`, fallback `swaylock`) |
| `Mod + Shift + E` | Exit Niri Session |
| `Mod + Shift + /` | Show Niri Hotkey Overlay |

### Windows & Workspaces

| Shortcut | Action |
| :--- | :--- |
| `Mod + Q` | Close focused window |
| `Mod + O` | Toggle Overview |
| `Mod + Arrows` or `Mod + H/J/K/L` | Focus window/column (left/down/up/right) |
| `Mod + Shift + Arrows` or `Mod + Shift + H/J/K/L` | Move window/column (left/down/up/right) |
| `Mod + R` | Cycle column width preset |
| `Mod + F` | Maximize column |
| `Mod + Shift + F` / `F11` | Toggle fullscreen |
| `Mod + V` | Toggle floating window |
| `Mod + C` | Center column |
| `Mod + -` / `Mod + =` | Resize column width −10% / +10% |
| `Mod + Shift + -` / `Mod + Shift + =` | Resize window height −10% / +10% |
| `Mod + [` / `Mod + ]` | Consume / expel window in column |
| `Mod + W` | Toggle column split / tabbed stack |
| `Mod + 1` … `Mod + 9` | Switch to workspace 1–9 |
| `Mod + Shift + 1` … `Mod + Shift + 9` | Move column to workspace 1–9 |
| `Mod + Wheel Scroll` | Scroll workspaces down / up |

### Screenshots, Media & Hardware

| Shortcut | Action |
| :--- | :--- |
| `Print` | Area screenshot via Niri screenshot UI |
| `Ctrl + Print` | Screen screenshot |
| `Alt + Print` | Window screenshot |
| `XF86AudioRaiseVolume` / `LowerVolume` / `Mute` | Volume control + OSD (`osd-ctl.sh`) |
| `XF86MonBrightnessUp` / `Down` | Brightness control + OSD |
| `XF86AudioPlay` / `Next` / `Prev` | Media playback via `playerctl` |

> Satty region annotation is available from the app launcher (**Screenshot with Satty**) or by running `screenshot-region-satty`; it is not bound to a Niri key by default.

---

## Repository Structure

```text
.
├── install.sh                 # Interactive installer (Python / Rust) + config/cursor/GTK/wallswitch/Satty
├── switch-shell-backend.sh    # Switch between python and rust backends
├── ronan-shell.service        # Systemd user service unit
├── ronan-shell/               # Core Python shell scripts, assets (incl. cursor sheet), themes, settings
├── ronan-shell-rs/            # Experimental pure-Rust Wayland shell
├── niri/                      # Niri compositor configuration (keybinds, layers, blur rules)
├── waybar/                    # Waybar config (with exec-if auto-detection) & CSS
├── wofi/                      # Wofi styling
├── mako/                      # Legacy Mako config (service masked; ronan-notify is active daemon)
├── wallswitch/                # Wallswitch CLI, carousel, shared lib, rofi theme, config template
├── gtk/                       # GTK 3 / GTK 4 settings.ini presets
├── kitty/                     # Kitty terminal colorscheme & layout
├── fastfetch/                 # Fastfetch config & RONAN SHELL ASCII logo
└── docs/screenshots/          # README screenshots
```

---

## Cross-Distro Dependencies

Core runtime stack:
- **Compositor & desktop shell**: `niri`, `waybar`, `wofi`, `swaybg`, `swayidle`, `hyprlock` (or `swaylock` for lock fallback)
- **Python GTK stack**: `python3`, `PyGObject` (`gi`), `gtk3`, `gtk-layer-shell`, `gtk4` (Wallswitch carousel; `gtk4-layer-shell` optional for fullscreen overlay mode), `pycairo`, `Pillow`, `numpy` (cursor build)
- **Audio, media & hardware**: `cava`, `playerctl`, `wireplumber` (`wpctl`), `brightnessctl`
- **Screenshots & clipboard**: `grim`, `slurp`, `wl-clipboard` (`wl-copy`/`wl-paste`), `satty`
- **Quick Settings tools**: `wlsunset` (or `gammastep`) for Night Light, `wf-recorder` (or `wl-screenrec`) for Screen Record
- **Wallpaper tools**: `imagemagick` (`magick`) for Wallswitch thumbnails/backdrops; `rofi` optional for Wallswitch list picker
- **Terminal & font**: `kitty`, `fastfetch`, `JetBrainsMono Nerd Font`
- **Notifications**: built-in `ronan-notify` needs no external daemon; `mako` is **not** required and its service is masked. `notify-send` (`libnotify`) is optional for scripts.
- **Optional**: `cliphist` clipboard history, `rofi` app/wallpaper picker, `dolphin` (bound to `Mod+E`), `firefox` (bound to `Mod+B`), Rust toolchain (`rust`, `cargo`) only for the experimental backend.

### Arch Linux / CachyOS
```bash
sudo pacman -S --needed niri waybar wofi swaybg swayidle hyprlock \
  kitty fastfetch python python-gobject python-cairo python-pillow python-numpy \
  gtk3 gtk4 gtk-layer-shell cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard satty wlsunset wf-recorder imagemagick \
  ttf-jetbrains-mono-nerd
# Optional: rofi libnotify cliphist swaylock
# Optional for Rust backend:
sudo pacman -S --needed rust
```

### Fedora
```bash
sudo dnf install niri waybar wofi swaybg swayidle hyprlock \
  kitty fastfetch python3 python3-gobject python3-cairo python3-pillow python3-numpy \
  gtk3 gtk4 gtk-layer-shell cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard satty wlsunset wf-recorder ImageMagick
# Install JetBrainsMono Nerd Font manually to ~/.local/share/fonts or via COPR
# Optional: rofi libnotify cliphist swaylock
# Optional for Rust backend:
sudo dnf install rust cargo
```
*Some packages (e.g. `niri`, `satty`, `wlsunset`, `wf-recorder`) may require a newer Fedora release, COPR, or source build.*

### Ubuntu / Debian (24.04+ / Testing/Sid)
```bash
sudo apt update && sudo apt install -y niri waybar wofi swaybg swayidle \
  hyprlock kitty fastfetch python3 python3-gi python3-gi-cairo python3-pil python3-numpy \
  gir1.2-gtk-3.0 gir1.2-gtk-4.0 gir1.2-gtklayershell-0.1 \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard satty \
  wlsunset wf-recorder imagemagick rofi
# Optional: libnotify-bin cliphist swaylock
# Optional for Rust backend:
sudo apt install -y cargo rustc
```
*On older Ubuntu/Debian releases, `niri`, `fastfetch`, `satty`, `wlsunset`, `wf-recorder`, and `gtk-layer-shell` may need a newer release, PPA, or source build.*

### openSUSE Tumbleweed
```bash
sudo zypper install niri waybar wofi swaybg swayidle hyprlock kitty fastfetch \
  python3-gobject python3-gobject-Gdk python3-pycairo python3-Pillow python3-numpy \
  gtk3 gtk4 typelib-1_0-GtkLayerShell-0_1 cava playerctl wireplumber brightnessctl \
  grim slurp wl-clipboard satty wlsunset wf-recorder ImageMagick rofi
# Optional for Rust backend:
sudo zypper install rust cargo
```

### Void Linux
```bash
sudo xbps-install -S niri Waybar wofi swaybg swayidle hyprlock kitty fastfetch \
  python3 python3-gobject python3-cairo python3-Pillow python3-numpy gtk+3 gtk4 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  satty wlsunset wf-recorder ImageMagick rofi nerd-fonts-symbols-ttf
# Optional for Rust backend:
sudo xbps-install -S rust cargo
```

### Alpine Linux
```bash
sudo apk add niri waybar wofi swaybg swayidle hyprlock kitty fastfetch \
  python3 py3-gobject3 py3-cairo py3-pillow py3-numpy gtk+3.0 gtk4.0 gtk-layer-shell \
  cava playerctl wireplumber brightnessctl grim slurp wl-clipboard \
  satty wlsunset wf-recorder imagemagick rofi font-jetbrains-mono-nerd
# Optional for Rust backend:
sudo apk add rust cargo
```
*Some packages live in Alpine `community`/`testing`; enable those repositories if unavailable.*

### Gentoo
Ensure `wayland`, `X` (if needed), and `introspection` USE flags are enabled where applicable:
```bash
sudo emerge -av gui-wm/niri gui-apps/waybar gui-apps/wofi gui-apps/swaybg gui-apps/swayidle \
  x11-terms/kitty app-misc/fastfetch dev-python/pygobject dev-python/pycairo \
  dev-python/pillow dev-python/numpy gui-libs/gtk-layer-shell media-sound/cava \
  media-sound/playerctl media-video/wireplumber app-misc/brightnessctl \
  gui-apps/grim gui-apps/slurp gui-apps/wl-clipboard media-gfx/imagemagick \
  gui-apps/wlsunset gui-apps/wf-recorder x11-misc/rofi
# hyprlock / satty may be in overlays such as GURU; optional: gui-apps/mako
# Optional for Rust backend:
sudo emerge -av dev-lang/rust
```

### NixOS / Nix
Add packages to `environment.systemPackages` (or `home.packages`) and enable `programs.niri.enable = true;`:
```nix
environment.systemPackages = with pkgs; [
  waybar wofi swaybg swayidle hyprlock kitty fastfetch
  (python3.withPackages (ps: with ps; [ pygobject3 pycairo pillow numpy ]))
  gtk3 gtk4 gtk-layer-shell cava playerctl wireplumber brightnessctl
  grim slurp wl-clipboard satty wlsunset wf-recorder imagemagick rofi
  nerd-fonts.jetbrains-mono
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
  cat "$XDG_RUNTIME_DIR/ronan-shell/init.log"
  cat "$XDG_RUNTIME_DIR/ronan-shell/ronan-daemon.log"
  ```
- **`ValueError: Namespace GtkLayerShell not available`**
  The GObject introspection typelib for `gtk-layer-shell` is missing. Install the `gtk-layer-shell` / `gir1.2-gtklayershell-0.1` / `typelib-1_0-GtkLayerShell-0_1` package for your distro.
- **Notifications not showing / Mako conflict**
  The Python backend uses built-in `ronan-notify` under `ronan-shell.service`, and `./install.sh` masks `mako.service`. The Rust backend intentionally uses Mako instead. Check the bus owner with:
  ```bash
  busctl --user status org.freedesktop.Notifications
  systemctl --user is-enabled mako.service   # expect: masked
  ```
  If the owner is still `mako`, stop it with `systemctl --user stop mako.service` and restart `ronan-shell.service`. DND state lives in `$XDG_RUNTIME_DIR/ronan-shell/dnd.state`; history in `$XDG_RUNTIME_DIR/ronan-shell/notifications.json`.
- **Night Light or Screen Record tile says `Unavailable`**
  Install `wlsunset` or `gammastep` for Night Light, and `wf-recorder` or `wl-screenrec` for Screen Record, ensuring they are on the user session `PATH` (e.g. `~/.local/bin`). Recordings are written to `~/Videos/rec-<timestamp>.mp4`.
- **No wallpaper appears (`swaybg` black/gray screen) / Wallswitch empty**
  Theme presets point to wallpapers such as `~/Pictures/Wallpapers/07-skybound-duo.png` and `~/Pictures/moonlit-pack-4k.png`; large wallpaper assets are not bundled. Put images in `~/Pictures/Wallpapers` and pick one with Wallswitch (`Mod+Shift+T`), then pair/adjust themes in Ronan Settings. Check effective Wallswitch config with `wallswitch config`; edit `~/.config/wallswitch/config.json` if your wallpaper folder differs. `imagemagick` is needed for thumbnails/blur; `rofi` is optional for the list picker (the GTK4 carousel works without it).
- **Satty screenshot helper fails**
  Ensure `grim`, `slurp`, `satty`, and `wl-clipboard` (`wl-copy`) are installed. Run `screenshot-region-satty` from a terminal or choose **Screenshot with Satty** from the launcher. Logs and output: `~/.local/state/satty-screenshot.log`, saved images in `~/Pictures/Screenshots`. Niri's `Print` binds use Niri's native screenshot UI instead.
- **Cursor or GTK style missing**
  `./install.sh` rebuilds the `Rune-Dragon-Pixel` cursor from `ronan-shell/assets/rune-dragon-cursor-sheet.jpg`; it requires `python-numpy` and `python-pillow`. Rebuild manually with:
  ```bash
  python3 ~/.config/ronan-shell/scripts/build-rune-dragon-cursor.py
  ```
  GTK settings are written to `~/.config/gtk-3.0/settings.ini` and `~/.config/gtk-4.0/settings.ini`. The presets reference icon theme `Colorful-Dark-Icons`; install that pack or edit `gtk-icon-theme-name` if it is unavailable.
- **Idle timers / lock screen not matching Settings**
  Timeouts come from `~/.config/ronan-shell/shell-settings.json` (`idle.lock_timeout`, `idle.dpms_timeout`, `idle.lock_before_sleep`) on both login and Settings → Idle & DND changes. Ensure `swayidle` and `hyprlock` (or `swaylock`) are installed; check the running command with `pgrep -a swayidle`.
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
