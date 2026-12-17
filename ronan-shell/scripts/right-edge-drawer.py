#!/usr/bin/python3
"""Right Edge Drawer (PC <-> Handheld Mode) with click-and-drag open/close gesture."""
import glob
import os
import signal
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

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
CTL_SCRIPT = os.path.join(SCRIPTS_DIR, "handheld-ctl.sh")
HANDHELD_FLAG = os.path.join(ronan_common.RUNTIME_DIR, "handheld.active")

CSS = b"""
window#ronan-edge-handle,
window#ronan-edge-drawer {
  background-color: transparent;
}
.edge-handle-pill {
  background-color: rgba(254, 128, 25, 0.36);
  border: 1px solid rgba(235, 219, 178, 0.25);
  border-radius: 99px;
}
.edge-handle-pill:hover {
  background-color: rgba(142, 192, 124, 0.72);
}
.edge-panel {
  background-color: rgba(32, 35, 36, 0.86);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.34);
  border-radius: 20px 0px 0px 20px;
  padding: 16px;
}
.edge-title {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  font-weight: bold;
}
.edge-hint {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.mode-card {
  background-color: rgba(60, 56, 54, 0.72);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 14px;
  padding: 12px 14px;
}
.mode-card:hover {
  background-color: rgba(80, 73, 69, 0.88);
  border-color: rgba(142, 192, 124, 0.42);
}
.mode-card.active-pc {
  background-color: rgba(131, 165, 152, 0.22);
  border: 1px solid rgba(131, 165, 152, 0.65);
  color: #83a598;
}
.mode-card.active-hh {
  background-color: rgba(184, 187, 38, 0.20);
  border: 1px solid rgba(184, 187, 38, 0.65);
  color: #b8bb26;
}
.mode-icon {
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 28px;
}
.mode-name {
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  font-weight: bold;
}
.mode-sub {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.pad-status {
  background-color: rgba(60, 56, 54, 0.55);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 10px;
  padding: 6px 10px;
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
}
"""


class EdgeDrawerWindow(Gtk.Window):
    PANEL_WIDTH = 264
    ANIM_MS = 240.0

    def __init__(self, on_close):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.on_close = on_close
        self.drag_start_x = None
        self._anim_id = None
        self._closing = False
        self.set_name("ronan-edge-drawer")
        ronan_common.setup_rgba_window(self)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-edge-drawer")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, -self.PANEL_WIDTH)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)

        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.KEY_PRESS_MASK
        )
        self.connect("button-press-event", self._on_press)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("button-release-event", self._on_release)
        self.connect("key-press-event", self._on_key)
        self.connect("focus-out-event", lambda *_: self.close_drawer())

        self._build_ui()

    def _build_ui(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        panel.get_style_context().add_class("edge-panel")
        panel.set_size_request(256, -1)
        self.add(panel)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        title = Gtk.Label(label="Mode Switcher")
        title.get_style_context().add_class("edge-title")
        title.set_xalign(0)
        hdr.pack_start(title, True, True, 0)

        hint = Gtk.Label(label="→ geser tutup")
        hint.get_style_context().add_class("edge-hint")
        hdr.pack_end(hint, False, False, 0)
        panel.pack_start(hdr, False, False, 0)

        self.pc_btn = self._make_mode_card(
            "󰍹", "PC Mode", "Waybar + Dock + Desktop", lambda *_: self._switch_mode("exit")
        )
        panel.pack_start(self.pc_btn, False, False, 0)

        self.hh_btn = self._make_mode_card(
            "󰺵", "Handheld Mode", "Steam Big Picture + PadMouse", lambda *_: self._switch_mode("enter")
        )
        panel.pack_start(self.hh_btn, False, False, 0)

        self.pad_lbl = Gtk.Label(label="Checking controller...")
        self.pad_lbl.get_style_context().add_class("pad-status")
        self.pad_lbl.set_xalign(0)
        panel.pack_start(self.pad_lbl, False, False, 2)

        kb_hint = Gtk.Label(label="Shortcut keluar: Mod+Shift+G")
        kb_hint.get_style_context().add_class("edge-hint")
        kb_hint.set_xalign(0)
        panel.pack_start(kb_hint, False, False, 0)

        self.refresh_state()

    def _make_mode_card(self, icon_txt, title_txt, sub_txt, cb):
        btn = Gtk.Button()
        btn.get_style_context().add_class("mode-card")
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        ico = Gtk.Label(label=icon_txt)
        ico.get_style_context().add_class("mode-icon")
        ico.set_size_request(34, -1)
        row.pack_start(ico, False, False, 0)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        t = Gtk.Label(label=title_txt)
        t.get_style_context().add_class("mode-name")
        t.set_xalign(0)
        s = Gtk.Label(label=sub_txt)
        s.get_style_context().add_class("mode-sub")
        s.set_xalign(0)
        col.pack_start(t, False, False, 0)
        col.pack_start(s, False, False, 0)
        row.pack_start(col, True, True, 0)

        btn.add(row)
        btn.connect("clicked", cb)
        return btn

    def refresh_state(self):
        hh = os.path.exists(HANDHELD_FLAG)
        pc_ctx = self.pc_btn.get_style_context()
        hh_ctx = self.hh_btn.get_style_context()
        pc_ctx.remove_class("active-pc")
        hh_ctx.remove_class("active-hh")
        if hh:
            hh_ctx.add_class("active-hh")
        else:
            pc_ctx.add_class("active-pc")

        pads = glob.glob("/dev/input/js*")
        if pads:
            self.pad_lbl.set_text("󰊴  Controller Ready")
        else:
            self.pad_lbl.set_text("󰊵  No Controller Detected")

    def _switch_mode(self, action):
        subprocess.Popen([CTL_SCRIPT, action], start_new_session=True)
        self.close_drawer()

    def _on_press(self, _, event):
        if event.button == 1:
            self.drag_start_x = event.x_root
        return False

    def _on_motion(self, _, event):
        if self.drag_start_x is not None and (event.x_root - self.drag_start_x) >= 28:
            self.drag_start_x = None
            self.close_drawer()
            return True
        return False

    def _on_release(self, *_):
        self.drag_start_x = None
        return False

    def _on_key(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            self.close_drawer()
            return True
        return False

    def _cancel_anim(self):
        if self._anim_id is not None:
            GLib.source_remove(self._anim_id)
            self._anim_id = None

    def animate_open(self):
        self._cancel_anim()
        self._closing = False
        self.refresh_state()
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, -self.PANEL_WIDTH)
        self.set_opacity(0.0)
        self.show_all()
        self.present()

        t0 = time.monotonic()

        def step():
            p = min(1.0, (time.monotonic() - t0) * 1000.0 / self.ANIM_MS)
            ease = 1.0 - (1.0 - p) ** 3
            margin = int(round(-self.PANEL_WIDTH * (1.0 - ease)))
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, margin)
            self.set_opacity(ease)
            if p >= 1.0:
                self._anim_id = None
                return False
            return True

        self._anim_id = GLib.timeout_add(16, step)

    def close_drawer(self):
        if self._closing or not self.get_visible():
            return
        self._cancel_anim()
        self._closing = True
        t0 = time.monotonic()

        def step():
            p = min(1.0, (time.monotonic() - t0) * 1000.0 / 180.0)
            ease = p * p * (3.0 - 2.0 * p)
            margin = int(round(-self.PANEL_WIDTH * ease))
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, margin)
            self.set_opacity(max(0.0, 1.0 - ease))
            if p >= 1.0:
                self._anim_id = None
                self._closing = False
                self.hide()
                if self.on_close:
                    self.on_close()
                return False
            return True

        self._anim_id = GLib.timeout_add(16, step)


class EdgeHandleWindow(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("ronan-edge-handle")
        ronan_common.setup_rgba_window(self)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-edge-handle")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 2)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self.drag_start_x = None
        self.opened_by_drag = False
        self.drawer = None
        self.backdrop = None

        box = Gtk.EventBox()
        box.set_size_request(10, 148)
        pill = Gtk.Box()
        pill.get_style_context().add_class("edge-handle-pill")
        pill.set_size_request(6, 140)
        box.add(pill)
        self.add(box)

        box.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        box.connect("button-press-event", self._on_press)
        box.connect("motion-notify-event", self._on_motion)
        box.connect("button-release-event", self._on_release)

    def _on_press(self, _, event):
        if event.button == 1:
            self.drag_start_x = event.x_root
            self.opened_by_drag = False
        return True

    def _on_motion(self, _, event):
        if self.drag_start_x is not None and not self.opened_by_drag:
            if (self.drag_start_x - event.x_root) >= 16:
                self.opened_by_drag = True
                self.open_drawer()
        return True

    def _on_release(self, _, event):
        if event.button == 1 and not self.opened_by_drag:
            self.open_drawer()
        self.drag_start_x = None
        return True

    def open_drawer(self):
        if self.drawer is None:
            self.drawer = EdgeDrawerWindow(self._on_drawer_closed)
        self.drawer.animate_open()

    def _on_drawer_closed(self):
        pass


def main():
    ronan_common.ensure_dirs()
    with open(os.path.join(ronan_common.RUNTIME_DIR, "edge-drawer.pid"), "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    provider = ronan_common.load_themed_css(CSS)
    ronan_common.unix_signal_add(
        signal.SIGUSR2,
        lambda: (ronan_common.load_themed_css(CSS, provider=provider), True)[1],
    )
    ronan_common.install_sigterm_quit(Gtk.main_quit)
    win = EdgeHandleWindow()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()

