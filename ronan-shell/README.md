# Ronan Shell — Core Runtime

Core Python/GTK3 user-session shell for **Ronan Shell**, designed for Niri + Waybar + gtk-layer-shell. See the main [README](../README.md) for installation, dependencies, shortcuts, and troubleshooting.

## Contents

- `scripts/` — shell runtime and UI modules:
  - `start-components.sh` / `stop-components.sh` — component lifecycle launched by `ronan-shell.service` (Waybar, swaybg, Fly-Pie, swayidle, popups, and `ronan-daemon.py`).
  - `ronan-daemon.py` — hosts the notification daemon (`ronan-notify.py`), desktop widgets, dock, edge drawer, and OSD.
  - `ronan-notify.py` — built-in `org.freedesktop.Notifications` daemon with toasts, inline replies, DND, and notification history.
  - `quick-settings.py`, `center-popup.py`, `ronan-settings.py`, `settings_pages/` — Quick Settings, Notification & Calendar Center, and modular Settings UI (including idle/DPMS timers and DND).
  - `ronan_theme.py`, `theme-switch.py`, `shell_config.py`, `ronan_common.py` — theme application, settings persistence, wallpaper switching, and shared helpers.
  - `fly-pie.py`, `fly-pie-settings.py`, `fly_pie_store.py`, `fly-pie-toggle.sh` — radial Wheel launcher and its settings/persistence.
  - `lockscreen.sh`, `render-lock-hud.py`, `osd.py`, `osd-ctl.sh`, `handheld-*` — lockscreen HUD, OSD, and Handheld Mode.
  - `build-rune-dragon-cursor.py` + `curskin-to-xcursor.py` — builds the animated `Rune-Dragon-Pixel` XCursor theme from `assets/rune-dragon-cursor-sheet.jpg`.
  - `screenshot-region-satty` (+ `satty-region-screenshot.desktop`) — region screenshot → Satty annotate → clipboard + file helper installed to `~/.local/bin`.
- `assets/` — logos, UI images, and the Rune-Dragon cursor sprite sheet.
- `shell-settings.json`, `wallpaper-dirs.json`, `fly-pie.json`, `dock-pins.json`, `current-wallpaper`, `backend` — user-facing state/config copied to `~/.config/ronan-shell/`.
- `plugins/` and `plugins-state.json` — plugin metadata and enable state.

## Notifications

`ronan-notify.py` owns `org.freedesktop.Notifications` while hosted by `ronan-daemon.py`. `./install.sh` masks `mako.service` at the user level for the Python backend to avoid a second notification daemon claiming the bus name; the top-level `mako/` config is kept only for legacy compatibility. The experimental Rust backend has no notification daemon, so `switch-shell-backend.sh rust` unmasks Mako and `switch-shell-backend.sh python` masks it again. DND state and history are stored in `$XDG_RUNTIME_DIR/ronan-shell/` (`dnd.state`, `notifications.json`).

## Install / Update

Use the top-level installer so configs, GTK presets, Wallswitch, Satty helper, and the cursor theme are installed consistently:

```bash
cd ..
./install.sh
systemctl --user restart ronan-shell.service
```
