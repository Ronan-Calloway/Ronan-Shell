#!/usr/bin/python3
"""SteamOS-style compact Handheld HUD bar + auto-pause for gamepad desktop mapper."""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common

RUNTIME_DIR = ronan_common.RUNTIME_DIR
PAUSE_FILE = os.path.join(RUNTIME_DIR, "gamepad-desktop.pause")
MANUAL_PAUSE_FLAG = os.path.join(RUNTIME_DIR, "gamepad-desktop.manual-pause")
HOME_VISIBLE_FLAG = os.path.join(RUNTIME_DIR, "handheld-home.visible")
CTL_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "handheld-ctl.sh")

CSS = b"""
window#ronan-handheld-hud {
  background-color: transparent;
}
.hh-bar {
  background-color: rgba(32, 35, 36, 0.84);
  color: #ebdbb2;
  border: 1px solid rgba(184, 187, 38, 0.36);
  border-radius: 99px;
  padding: 5px 12px;
}
.hh-badge {
  background-color: rgba(184, 187, 38, 0.18);
  color: #b8bb26;
  border-radius: 99px;
  padding: 3px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
}
.hh-info {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
  padding: 0 6px;
}
.hh-btn {
  background-color: rgba(60, 56, 54, 0.82);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.16);
  border-radius: 99px;
  padding: 3px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}
.hh-btn:hover {
  background-color: rgba(131, 165, 152, 0.25);
  color: #83a598;
}
.hh-exit {
  background-color: rgba(251, 73, 52, 0.18);
  color: #fb4934;
  border-color: rgba(251, 73, 52, 0.35);
}
.hh-exit:hover {
  background-color: rgba(251, 73, 52, 0.30);
}
"""


def get_focused_app_id():
    try:
        res = subprocess.run(
            ["niri", "msg", "-j", "focused-window"],
            text=True,
            capture_output=True,
            timeout=1,
        )
        if res.returncode == 0 and res.stdout.strip():
            data = json.loads(res.stdout)
            if isinstance(data, dict):
                return (data.get("app_id") or "").lower(), (data.get("title") or "").lower()
    except Exception:
        pass
    return "", ""


class HandheldHUD(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("ronan-handheld-hud")
        ronan_common.setup_rgba_window(self)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-handheld-hud")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 8)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self.manual_mouse_off = False
        self._build_ui()
        self._tick()
        GLib.timeout_add(1500, self._tick)

    def _build_ui(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        bar.get_style_context().add_class("hh-bar")
        self.add(bar)

        badge = Gtk.Label(label="󰺵  HANDHELD")
        badge.get_style_context().add_class("hh-badge")
        bar.pack_start(badge, False, False, 0)

        home_btn = Gtk.Button(label="󰋜 Home")
        home_btn.get_style_context().add_class("hh-btn")
        home_btn.connect("clicked", lambda *_: subprocess.Popen([CTL_SCRIPT, "home"], start_new_session=True))
        bar.pack_start(home_btn, False, False, 0)

        self.info_lbl = Gtk.Label(label="...")
        self.info_lbl.get_style_context().add_class("hh-info")
        bar.pack_start(self.info_lbl, False, False, 0)

        self.mouse_btn = Gtk.Button(label="󰍽 PadMouse: ON")
        self.mouse_btn.get_style_context().add_class("hh-btn")
        self.mouse_btn.connect("clicked", self._toggle_mouse)
        bar.pack_start(self.mouse_btn, False, False, 0)

        steam_btn = Gtk.Button(label=" Steam")
        steam_btn.get_style_context().add_class("hh-btn")
        steam_btn.connect("clicked", self._open_steam_bp)
        bar.pack_start(steam_btn, False, False, 0)

        sober_btn = Gtk.Button(label="󰓷 Sober")
        sober_btn.get_style_context().add_class("hh-btn")
        sober_btn.connect("clicked", lambda *_: subprocess.Popen(["flatpak", "run", "org.vinegarhq.Sober"], start_new_session=True))
        bar.pack_start(sober_btn, False, False, 0)

        exit_btn = Gtk.Button(label="󰍹 PC Mode (Mod+Shift+G)")
        exit_btn.get_style_context().add_class("hh-btn")
        exit_btn.get_style_context().add_class("hh-exit")
        exit_btn.connect("clicked", lambda *_: subprocess.Popen([CTL_SCRIPT, "exit"], start_new_session=True))
        bar.pack_start(exit_btn, False, False, 0)

    def _open_steam_bp(self, *_):
        running = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", "steam"], capture_output=True).returncode == 0
        cmd = ["steam", "steam://open/bigpicture"] if running else ["steam", "-gamepadui"]
        subprocess.Popen(cmd, start_new_session=True)

    def _toggle_mouse(self, *_):
        self.manual_mouse_off = not self.manual_mouse_off
        if os.path.exists(MANUAL_PAUSE_FLAG):
            try:
                os.remove(MANUAL_PAUSE_FLAG)
            except OSError:
                pass
        self._tick()

    def _tick(self):
        # Update status text
        now = time.strftime("%H:%M")
        bat = ""
        for p in sorted(glob.glob("/sys/class/power_supply/BAT*/capacity")):
            try:
                bat = f" · 󰁹 {open(p).read().strip()}%"
                break
            except OSError:
                pass
        has_pad = bool(glob.glob("/dev/input/js*"))
        pad_txt = "󰊴 Pad" if has_pad else "No Pad"
        self.info_lbl.set_text(f"{now}{bat} · {pad_txt}")

        # Auto-pause gamepad-desktop when Handheld Home, Steam Big Picture, or a game is active
        app_id, title = get_focused_app_id()
        in_game = (
            app_id.startswith("steam_app_")
            or "sober" in app_id
            or "big picture" in title
            or "gamescope" in app_id
        )
        home_vis = os.path.exists(HOME_VISIBLE_FLAG)
        manual_off = self.manual_mouse_off or os.path.exists(MANUAL_PAUSE_FLAG)
        should_pause = manual_off or home_vis or in_game
        if should_pause:
            try:
                open(PAUSE_FILE, "w").close()
            except OSError:
                pass
            if manual_off:
                self.mouse_btn.set_label("󰍽 PadMouse: OFF")
            else:
                self.mouse_btn.set_label("󰍽 PadMouse: AUTO-PAUSE")
        else:
            try:
                if os.path.exists(PAUSE_FILE):
                    os.remove(PAUSE_FILE)
            except OSError:
                pass
            self.mouse_btn.set_label("󰍽 PadMouse: ON")
        return True


def main():
    ronan_common.load_themed_css(CSS)
    ronan_common.install_sigterm_quit(Gtk.main_quit)
    win = HandheldHUD()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()

