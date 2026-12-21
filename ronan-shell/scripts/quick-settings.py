#!/usr/bin/python3
"""Ronan Shell Quick Settings: Android Material You shade with Catppuccin Mocha glass."""
import concurrent.futures
import datetime
import glob
import hashlib
import json
import os
import pwd
import shutil
import signal
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _cmd = b"toggle quick-settings:mixer\n" if "--mixer" in sys.argv else b"toggle quick-settings\n"
            _s.sendall(_cmd)
            if _s.recv(128).startswith(b"ok"):
                sys.exit(0)
        except OSError:
            pass
        finally:
            try:
                _s.close()
            except OSError:
                pass

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


CSS = b"""
window#ronan-quick-settings {
  background-color: transparent;
}
.qs-popup {
  background-color: rgba(32, 35, 36, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.34);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
  border-radius: 26px;
  padding: 16px 18px 18px 18px;
}
.android-clock {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 20px;
  font-weight: 800;
}
.android-date {
  color: #bdae93;
  font-size: 11.5px;
  font-weight: 600;
}
.battery-pill {
  background-color: rgba(60, 56, 54, 0.80);
  color: #b8bb26;
  border: 1px solid rgba(184, 187, 38, 0.25);
  border-radius: 99px;
  padding: 4px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}
.circle-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.80);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  min-width: 28px;
  min-height: 28px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  transition: background-color 120ms ease, color 120ms ease, border-color 120ms ease;
}
.circle-btn:hover {
  background-color: rgba(254, 128, 25, 0.28);
  border-color: #fe8019;
  color: #fabd2f;
}
.circle-btn.warn:hover {
  background-color: rgba(250, 189, 47, 0.22);
  border-color: #fabd2f;
  color: #fabd2f;
}
.circle-btn.danger:hover {
  background-color: rgba(251, 73, 52, 0.26);
  border-color: #fb4934;
  color: #fb4934;
}
.qs-profile-card {
  background-color: rgba(60, 56, 54, 0.58);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 20px;
  padding: 9px 12px;
}
.qs-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  font-weight: bold;
}
.qs-subtitle {
  color: #bdae93;
  font-size: 11px;
}
.qs-section {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  letter-spacing: 0.8px;
}
.notif-badge {
  background-color: rgba(254, 128, 25, 0.24);
  color: #fe8019;
  border-radius: 99px;
  padding: 1px 7px;
  font-size: 10.5px;
  font-weight: bold;
}
.qs-sliders-card {
  background-color: rgba(60, 56, 54, 0.56);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 20px;
  padding: 10px 12px;
}
scale.android-slider trough {
  background-color: rgba(40, 40, 40, 0.82);
  min-height: 24px;
  border-radius: 99px;
  border: 1px solid rgba(235, 219, 178, 0.08);
}
scale.android-slider highlight {
  background: linear-gradient(90deg, #d79921, #fe8019);
  min-height: 24px;
  border-radius: 99px;
}
scale.android-slider slider {
  background-color: #ebdbb2;
  border: 3px solid #fe8019;
  border-radius: 99px;
  min-width: 16px;
  min-height: 16px;
}
scale.android-slider.boosted highlight {
  background: linear-gradient(90deg, #fe8019, #fb4934);
}
scale.android-slider.boosted slider {
  border-color: #fb4934;
}
.vol-boost-pct {
  color: #fe8019;
  font-weight: bold;
}
.vol-expand-btn {
  min-width: 24px;
  min-height: 24px;
  font-size: 13px;
  font-weight: bold;
}
.mixer-card {
  background-color: rgba(60, 56, 54, 0.56);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 18px;
  padding: 10px 12px;
}
.mixer-app-name {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
}
.mixer-app-sub {
  color: #bdae93;
  font-size: 10px;
}
.mixer-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
  font-weight: bold;
}
.warn-dimmer {
  background-color: rgba(29, 32, 33, 0.72);
  border-radius: 26px;
}
.warn-card {
  background-color: rgba(40, 40, 40, 0.98);
  border: 1px solid rgba(250, 189, 47, 0.45);
  border-radius: 20px;
  padding: 18px 20px;
}
.warn-icon {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 28px;
}
.warn-title {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
  font-weight: bold;
}
.warn-continue {
  background-color: #fe8019;
  color: #282828;
  border: 0;
  border-radius: 99px;
  padding: 6px 16px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
}
.warn-continue:hover {
  background-color: #fb4934;
}
.qs-tile {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.72);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 18px;
  padding: 9px 11px;
  transition: background-color 120ms ease, color 120ms ease, border-color 120ms ease;
}
.qs-tile:hover {
  background-color: rgba(80, 73, 69, 0.88);
}
.qs-tile:checked,
.qs-tile.tile-active {
  background-color: #fe8019;
  color: #282828;
  border-color: #fe8019;
}
.qs-tile.tile-active.tile-warn,
.qs-tile.tile-warn {
  background-color: rgba(60, 56, 54, 0.90);
  color: #ebdbb2;
  border-color: rgba(250, 189, 47, 0.65);
}
.qs-tile.tile-warn .tile-icon-wrap {
  background-color: rgba(250, 189, 47, 0.22);
}
.qs-tile.tile-warn .tile-icon {
  color: #fabd2f;
}
.qs-tile:disabled,
.qs-tile.tile-unavailable {
  background-color: rgba(60, 56, 54, 0.28);
  color: rgba(189, 174, 147, 0.38);
  border-color: rgba(235, 219, 178, 0.05);
}
.qs-tile:disabled .tile-icon-wrap,
.qs-tile.tile-unavailable .tile-icon-wrap {
  background-color: rgba(235, 219, 178, 0.05);
}
.qs-pager-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.65);
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 99px;
  min-width: 28px;
  min-height: 20px;
  padding: 0 8px;
  font-size: 11px;
  font-weight: bold;
}
.qs-pager-btn:hover {
  background-color: rgba(254, 128, 25, 0.25);
  color: #fabd2f;
}
.qs-pager-btn:disabled {
  color: rgba(189, 174, 147, 0.32);
  background-color: rgba(60, 56, 54, 0.28);
}
.qs-page-dot {
  color: rgba(189, 174, 147, 0.38);
  font-size: 9px;
  padding: 0 3px;
}
.qs-page-dot.active {
  color: #fe8019;
}
.tile-icon-wrap {
  background-color: rgba(235, 219, 178, 0.12);
  border-radius: 99px;
  min-width: 30px;
  min-height: 30px;
}
.qs-tile:checked .tile-icon-wrap,
.qs-tile.tile-active .tile-icon-wrap {
  background-color: rgba(40, 40, 40, 0.16);
}
.tile-icon {
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
}
.tile-title {
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
}
.tile-sub {
  font-size: 10px;
  opacity: 0.82;
}
.media-mini-card {
  background-color: rgba(60, 56, 54, 0.68);
  border: 1px solid rgba(254, 128, 25, 0.20);
  border-radius: 20px;
  padding: 9px 12px;
}
.media-mini-btn {
  color: #ebdbb2;
  background-color: rgba(40, 40, 40, 0.55);
  border: 0;
  border-radius: 99px;
  min-width: 28px;
  min-height: 28px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
}
.media-mini-btn:hover {
  background-color: rgba(254, 128, 25, 0.30);
  color: #fabd2f;
}
.qs-pill-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.80);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  padding: 4px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
}
.qs-pill-btn:hover {
  background-color: rgba(254, 128, 25, 0.25);
  border-color: #fe8019;
}
.notif-card {
  background-color: rgba(60, 56, 54, 0.70);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 16px;
  padding: 9px 12px;
}
.notif-app {
  color: #fe8019;
  font-size: 10.5px;
  font-weight: bold;
}
.notif-summary {
  color: #ebdbb2;
  font-size: 12px;
  font-weight: bold;
}
.notif-body {
  color: #bdae93;
  font-size: 11px;
}
.notif-dismiss {
  color: #bdae93;
  background: transparent;
  border: 0;
  padding: 2px 6px;
  border-radius: 99px;
}
.notif-dismiss:hover {
  background-color: rgba(251, 73, 52, 0.25);
  color: #fb4934;
}
"""

POWER_MODES = ("power-saver", "balanced", "performance")
DISMISSED_FILE = os.path.join(ronan_common.RUNTIME_DIR, "dismissed-notifs.json")
NOTIF_HISTORY_FILE = os.path.join(ronan_common.RUNTIME_DIR, "notifications.json")
DND_STATE_FILE = os.path.join(ronan_common.RUNTIME_DIR, "dnd.state")
NOTIFY_PID_FILE = os.path.join(ronan_common.RUNTIME_DIR, "notify.pid")
ART_CACHE_DIR = os.path.join(ronan_common.RUNTIME_DIR, "art-cache")


def _load_dismissed_ids():
    if not os.path.isfile(DISMISSED_FILE):
        return set()
    try:
        with open(DISMISSED_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return set(data)
    except (OSError, json.JSONDecodeError):
        pass
    return set()


def _save_dismissed_ids(ids):
    ronan_common.ensure_dirs()
    with open(DISMISSED_FILE, "w", encoding="utf-8") as fh:
        json.dump(list(ids)[-200:], fh)


def _extract_mako_field(entry, key, default=""):
    val = entry.get(key, default)
    if isinstance(val, dict) and "data" in val:
        return val["data"]
    return val if val is not None else default


def _parse_mako_json(raw_json):
    if not raw_json:
        return []
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError:
        return []
    if isinstance(parsed, dict) and "data" in parsed:
        parsed = parsed["data"]
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], list):
        parsed = parsed[0]
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, dict)]


def _read_dnd_state():
    if os.path.isfile(DND_STATE_FILE):
        try:
            with open(DND_STATE_FILE, "r", encoding="utf-8") as fh:
                return fh.read().strip() == "1"
        except OSError:
            pass
    if shutil.which("makoctl"):
        return "do-not-disturb" in ronan_common.run_output("makoctl", "mode").splitlines()
    return False


def load_mako_notifications():
    dismissed = _load_dismissed_ids()
    if os.path.isfile(NOTIF_HISTORY_FILE):
        try:
            with open(NOTIF_HISTORY_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                items = []
                for entry in data:
                    if not isinstance(entry, dict):
                        continue
                    nid = entry.get("id")
                    if nid is not None and nid in dismissed:
                        continue
                    items.append(
                        {
                            "id": nid,
                            "active": True,
                            "app": str(entry.get("app") or "Notification"),
                            "summary": str(entry.get("summary") or ""),
                            "body": str(entry.get("body") or ""),
                        }
                    )
                return items[:12]
        except (OSError, json.JSONDecodeError):
            pass
    if not shutil.which("makoctl"):
        return []
    active = _parse_mako_json(ronan_common.run_output("makoctl", "list", "-j"))
    history = _parse_mako_json(ronan_common.run_output("makoctl", "history", "-j"))
    items = []
    seen_ids = set()
    for is_active, batch in ((True, active), (False, history)):
        for entry in batch:
            nid = _extract_mako_field(entry, "id", None)
            if nid is not None and (nid in seen_ids or nid in dismissed):
                continue
            if nid is not None:
                seen_ids.add(nid)
            items.append(
                {
                    "id": nid,
                    "active": is_active,
                    "app": str(_extract_mako_field(entry, "app-name", "Notification")),
                    "summary": str(_extract_mako_field(entry, "summary", "")),
                    "body": str(_extract_mako_field(entry, "body", "")),
                }
            )
    return items[:12]


def read_battery():
    for bat in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        try:
            with open(os.path.join(bat, "capacity"), "r", encoding="utf-8") as fh:
                cap = int(fh.read().strip())
            with open(os.path.join(bat, "status"), "r", encoding="utf-8") as fh:
                status = fh.read().strip()
            icon = "󰂄" if status == "Charging" else ("󰁹" if cap >= 90 else "󰂀" if cap >= 50 else "󰁽")
            return f"{icon} {cap}%"
        except (OSError, ValueError):
            pass
    return ""


def read_uptime():
    try:
        with open("/proc/uptime", "r", encoding="utf-8") as fh:
            secs = int(float(fh.read().split()[0]))
        hours, rem = divmod(secs, 3600)
        mins = rem // 60
        if hours > 0:
            return f"up {hours}h {mins}m"
        return f"up {mins}m"
    except (OSError, ValueError):
        return "active"


def make_android_tile(icon, title, subtitle, toggle=True, available=True):
    btn = Gtk.ToggleButton() if toggle else Gtk.Button()
    btn.get_style_context().add_class("qs-tile")
    if not available:
        btn.get_style_context().add_class("tile-unavailable")
        btn.set_sensitive(False)

    row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
    icon_wrap = Gtk.Box()
    icon_wrap.get_style_context().add_class("tile-icon-wrap")
    icon_wrap.set_valign(Gtk.Align.CENTER)
    icon_lbl = Gtk.Label(label=icon)
    icon_lbl.get_style_context().add_class("tile-icon")
    icon_wrap.pack_start(icon_lbl, True, True, 0)
    row.pack_start(icon_wrap, False, False, 0)

    text_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
    text_col.set_valign(Gtk.Align.CENTER)
    t_lbl = Gtk.Label(label=title, xalign=0)
    t_lbl.get_style_context().add_class("tile-title")
    t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
    t_lbl.set_max_width_chars(12)
    s_lbl = Gtk.Label(label=subtitle, xalign=0)
    s_lbl.get_style_context().add_class("tile-sub")
    s_lbl.set_ellipsize(Pango.EllipsizeMode.END)
    s_lbl.set_max_width_chars(12)
    text_col.pack_start(t_lbl, False, False, 0)
    text_col.pack_start(s_lbl, False, False, 0)
    row.pack_start(text_col, True, True, 0)

    btn.add(row)
    return btn, icon_lbl, s_lbl


_LAST_QS_STATE = None


def _get_power_profile_fast():
    """Read active power profile over system D-Bus (<1ms) with powerprofilesctl fallback."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        res = bus.call_sync(
            "net.hadess.PowerProfiles",
            "/net/hadess/PowerProfiles",
            "org.freedesktop.DBus.Properties",
            "Get",
            GLib.Variant("(ss)", ("net.hadess.PowerProfiles", "ActiveProfile")),
            GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE,
            400,
            None,
        )
        val = res.unpack()[0]
        if isinstance(val, str) and val:
            return val
    except Exception:
        pass
    return ronan_common.run_output("/usr/bin/python3", "/usr/bin/powerprofilesctl", "get") or "balanced"


class QuickSettings(Gtk.Window):
    def __init__(self, on_close, initial_page="main", switch_popup=None, auto_refresh=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._switch_popup = switch_popup
        self._updating = True
        self._alive = True

        self.set_name("ronan-quick-settings")
        self.set_title("Ronan Shell Quick Settings")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-quick-settings")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 10)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._on_destroy)
        self._alive = True
        self._updating = True
        self._mixer_updating = False
        self._vpn_name = None
        self._wifi_on = False
        self._wifi_click_timer = None
        self._bt_on = False
        self._bt_click_timer = None
        self._initial_page = "mixer" if initial_page == "mixer" else "main"
        self._build_ui()
        if _LAST_QS_STATE is not None:
            self._apply_state(_LAST_QS_STATE)
        self._updating = False
        if auto_refresh:
            GLib.idle_add(self._start_async_refresh)
            if self._initial_page == "mixer":
                GLib.idle_add(self._refresh_audio_mixer)

    def on_open(self, initial_page="main"):
        self._alive = True
        self._initial_page = "mixer" if initial_page == "mixer" else "main"
        if hasattr(self, "vol_warn_dimmer") and self.vol_warn_dimmer.get_visible():
            self.vol_warn_dimmer.hide()
        self.main_stack.set_transition_duration(0)
        self.main_stack.set_visible_child_name(self._initial_page)
        GLib.idle_add(lambda: (self.main_stack.set_transition_duration(160), False)[1])
        self.tile_stack.set_transition_duration(0)
        self._set_tile_page(0)
        GLib.idle_add(lambda: (self.tile_stack.set_transition_duration(180), False)[1])
        now = datetime.datetime.now()
        self.clock_lbl.set_text(now.strftime("%H:%M"))
        self.date_lbl.set_text(now.strftime("%a, %b %-d"))
        bat_text = read_battery()
        if self.bat_pill is not None:
            if bat_text:
                self.bat_pill.set_text(bat_text)
                self.bat_pill.show()
            else:
                self.bat_pill.hide()
        self.session_lbl.set_text(f"Arch Linux · Niri · {read_uptime()}")
        GLib.idle_add(self._start_async_refresh)
        if self._initial_page == "mixer":
            GLib.idle_add(self._refresh_audio_mixer)

    def on_close_hide(self):
        if self._wifi_click_timer is not None:
            GLib.source_remove(self._wifi_click_timer)
            self._wifi_click_timer = None
        if self._bt_click_timer is not None:
            GLib.source_remove(self._bt_click_timer)
            self._bt_click_timer = None
        if hasattr(self, "vol_warn_dimmer") and self.vol_warn_dimmer.get_visible():
            self.vol_warn_dimmer.hide()

    def _key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if hasattr(self, "vol_warn_dimmer") and self.vol_warn_dimmer.get_visible():
                self.vol_warn_dimmer.hide()
                return True
            if hasattr(self, "main_stack") and self.main_stack.get_visible_child_name() == "mixer":
                self._close_audio_mixer()
                return True
            self._on_close()
            return True
        return False

    def _build_ui(self):
        self.overlay = Gtk.Overlay()
        self.anim_widget = ronan_common.setup_popup_anim(self.overlay)
        self.add(self.anim_widget)

        outer_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        outer_box.set_size_request(388, -1)
        outer_box.get_style_context().add_class("qs-popup")
        self.overlay.add(outer_box)

        self.main_stack = Gtk.Stack()
        self.main_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.main_stack.set_transition_duration(160)
        self.main_stack.set_homogeneous(False)
        outer_box.pack_start(self.main_stack, True, True, 0)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=11)
        self.main_stack.add_named(root, "main")

        # 1. Android Top Status Strip (Clock + Date + Battery + Power/Lock/Logout)
        now = datetime.datetime.now()
        status_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        clock_col = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.clock_lbl = Gtk.Label(label=now.strftime("%H:%M"), xalign=0)
        self.clock_lbl.get_style_context().add_class("android-clock")
        date_lbl = Gtk.Label(label=now.strftime("%a, %b %-d"), xalign=0)
        date_lbl.get_style_context().add_class("android-date")
        date_lbl.set_valign(Gtk.Align.CENTER)
        self.date_lbl = date_lbl
        clock_col.pack_start(self.clock_lbl, False, False, 0)
        clock_col.pack_start(date_lbl, False, False, 0)
        status_row.pack_start(clock_col, True, True, 0)

        bat_text = read_battery()
        self.bat_pill = Gtk.Label(label=bat_text)
        self.bat_pill.get_style_context().add_class("battery-pill")
        self.bat_pill.set_valign(Gtk.Align.CENTER)
        if not bat_text:
            self.bat_pill.set_no_show_all(True)
            self.bat_pill.hide()
        status_row.pack_start(self.bat_pill, False, False, 2)

        # Packed with pack_end right-to-left: Lock, Logout, Restart, Shutdown
        for icon, tip, cls, confirm_info, cmd in (
            (
                "󰐥",
                "Shut down",
                "danger",
                ("󰐥", "Shut Down System", "Power off your computer now?", "Shut Down"),
                ("systemctl", "poweroff"),
            ),
            (
                "󰜉",
                "Restart",
                "warn",
                ("󰜉", "Restart System", "Reboot your computer now?", "Restart"),
                ("systemctl", "reboot"),
            ),
            (
                "󰍃",
                "Logout Niri",
                "",
                ("󰍃", "Log Out Session", "Exit Niri and close your current session?", "Log Out"),
                ("niri", "msg", "action", "quit", "-s"),
            ),
            (
                "󰌾",
                "Lock screen",
                "",
                None,
                ("/bin/sh", os.path.expanduser("~/.config/ronan-shell/scripts/lockscreen.sh")),
            ),
        ):
            b = Gtk.Button(label=icon)
            b.set_tooltip_text(tip)
            b.get_style_context().add_class("circle-btn")
            if cls:
                b.get_style_context().add_class(cls)
            if confirm_info is None:
                b.connect("clicked", self._session_action, cmd)
            else:
                b.connect("clicked", self._confirm_power_action, confirm_info, cmd)
            status_row.pack_end(b, False, False, 0)
        root.pack_start(status_row, False, False, 0)

        # 2. Compact Profile Pill Card
        pw = pwd.getpwuid(os.getuid())
        full_name = (pw.pw_gecos.split(",")[0] or pw.pw_name).strip()
        prof = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        prof.get_style_context().add_class("qs-profile-card")

        avatar_path = ronan_common.get_account_avatar()
        surf = ronan_common.circular_surface(avatar_path, 52, device_scale=2) if avatar_path else None
        if surf is not None:
            prof.pack_start(Gtk.Image.new_from_surface(surf), False, False, 0)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        info_box.set_valign(Gtk.Align.CENTER)
        name_lbl = Gtk.Label(label=full_name, xalign=0)
        name_lbl.get_style_context().add_class("qs-title")
        session_lbl = Gtk.Label(label=f"Arch Linux · Niri · {read_uptime()}", xalign=0)
        session_lbl.get_style_context().add_class("qs-subtitle")
        self.session_lbl = session_lbl
        info_box.pack_start(name_lbl, False, False, 0)
        info_box.pack_start(session_lbl, False, False, 0)
        prof.pack_start(info_box, True, True, 0)

        cfg_btn = Gtk.Button(label="󰒓")
        cfg_btn.set_tooltip_text("Ronan Shell Settings")
        cfg_btn.set_valign(Gtk.Align.CENTER)
        cfg_btn.get_style_context().add_class("circle-btn")
        cfg_btn.connect("clicked", self._open_shell_settings)
        prof.pack_end(cfg_btn, False, False, 0)
        root.pack_start(prof, False, False, 0)

        # 3. Android Material You Pill Sliders (Volume + Brightness)
        sliders = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        sliders.get_style_context().add_class("qs-sliders-card")

        vol_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.mute_btn = Gtk.ToggleButton(label="󰕾")
        self.mute_btn.get_style_context().add_class("circle-btn")
        self.vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 1)
        self.vol_scale.add_mark(100, Gtk.PositionType.BOTTOM, None)
        self.vol_scale.get_style_context().add_class("android-slider")
        self.vol_scale.set_draw_value(False)
        self.vol_pct = Gtk.Label(label="--%", xalign=1)
        self.vol_pct.set_size_request(42, -1)
        self._boost_allowed = False
        self._pending_boost_val = 100

        self.mute_btn.connect("toggled", self._on_mute_toggled)
        self.vol_scale.connect("value-changed", self._on_volume_changed)
        if not shutil.which("wpctl"):
            self.mute_btn.set_sensitive(False)
            self.vol_scale.set_sensitive(False)

        self.vol_expand_btn = Gtk.Button(label="›")
        self.vol_expand_btn.set_tooltip_text("Audio Mixer (System & Aplikasi hingga 200%)")
        self.vol_expand_btn.set_valign(Gtk.Align.CENTER)
        self.vol_expand_btn.get_style_context().add_class("circle-btn")
        self.vol_expand_btn.get_style_context().add_class("vol-expand-btn")
        self.vol_expand_btn.connect("clicked", lambda *_: self._open_audio_mixer())

        vol_row.pack_start(self.mute_btn, False, False, 0)
        vol_row.pack_start(self.vol_scale, True, True, 0)
        vol_row.pack_end(self.vol_expand_btn, False, False, 0)
        vol_row.pack_end(self.vol_pct, False, False, 0)
        sliders.pack_start(vol_row, False, False, 0)

        bri_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        bri_icon = Gtk.Label(label="󰃠")
        bri_icon.set_size_request(32, -1)
        self.bri_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 1)
        self.bri_scale.get_style_context().add_class("android-slider")
        self.bri_scale.set_draw_value(False)
        self.bri_pct = Gtk.Label(label="--%", xalign=1)
        self.bri_pct.set_size_request(36, -1)
        self.bri_scale.connect("value-changed", self._on_brightness_changed)
        if not shutil.which("brightnessctl"):
            self.bri_scale.set_sensitive(False)

        bri_row.pack_start(bri_icon, False, False, 0)
        bri_row.pack_start(self.bri_scale, True, True, 0)
        bri_row.pack_end(self.bri_pct, False, False, 0)
        sliders.pack_start(bri_row, False, False, 0)
        root.pack_start(sliders, False, False, 0)

        # 4. Paginated Android Quick Tiles Grid (6 tiles per page + < ● ○ ○ > pager)
        self.tile_stack = Gtk.Stack()
        self.tile_stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.tile_stack.set_transition_duration(180)
        self._tile_page = 0
        self._tile_pages = 3

        def _new_grid():
            g = Gtk.Grid()
            g.set_column_spacing(8)
            g.set_row_spacing(8)
            g.set_column_homogeneous(True)
            return g

        # --- Page 1: Core Connectivity & Essentials ---
        grid1 = _new_grid()

        self.wifi_btn, self.wifi_icon, self.wifi_sub = make_android_tile("󰤨", "Wi-Fi", "...", toggle=False)
        self.wifi_btn.set_tooltip_text("Click: Toggle Wi-Fi · Double-click: Networks & QR")
        self.wifi_btn.connect("button-press-event", self._on_wifi_button_press)
        grid1.attach(self.wifi_btn, 0, 0, 1, 1)

        self.bt_btn, self.bt_icon, self.bt_sub = make_android_tile("󰂯", "Bluetooth", "...", toggle=False)
        self.bt_btn.set_tooltip_text("Click: Toggle Bluetooth · Double/Right-click: Scan & Devices")
        self.bt_btn.connect("button-press-event", self._on_bt_button_press)
        grid1.attach(self.bt_btn, 1, 0, 1, 1)

        self.dnd_btn, self.dnd_icon, self.dnd_sub = make_android_tile("󰂚", "Do Not Disturb", "Normal")
        self.dnd_btn.connect("toggled", self._on_dnd_toggled)
        grid1.attach(self.dnd_btn, 0, 1, 1, 1)

        self.mic_btn, self.mic_icon, self.mic_sub = make_android_tile("󰍬", "Microphone", "...")
        self.mic_btn.connect("toggled", self._on_mic_toggled)
        grid1.attach(self.mic_btn, 1, 1, 1, 1)

        self._power_mode = "balanced"
        self.pwr_btn, self.pwr_icon, self.pwr_sub = make_android_tile(
            self._power_icon(self._power_mode), "Power Mode", "Balanced", toggle=False
        )
        self.pwr_btn.connect("clicked", self._on_power_cycle)
        grid1.attach(self.pwr_btn, 0, 2, 1, 1)

        shot_btn, _si, _ss = make_android_tile("󰄀", "Screenshot", "Capture area", toggle=False)
        shot_btn.connect("clicked", self._on_screenshot)
        grid1.attach(shot_btn, 1, 2, 1, 1)
        self.tile_stack.add_named(grid1, "page0")

        # --- Page 2: Android Network, Display & System ---
        grid2 = _new_grid()

        self.air_btn, self.air_icon, self.air_sub = make_android_tile("󰀞", "Airplane Mode", "Off")
        self.air_btn.connect("toggled", self._on_airplane_toggled)
        grid2.attach(self.air_btn, 0, 0, 1, 1)

        self.hs_btn, self.hs_icon, self.hs_sub = make_android_tile("󰀃", "Hotspot", "Off")
        self.hs_btn.connect("toggled", self._on_hotspot_toggled)
        grid2.attach(self.hs_btn, 1, 0, 1, 1)

        awake_on = os.path.isfile(os.path.join(ronan_common.RUNTIME_DIR, "keep-awake.lock"))
        self.awake_btn, self.awake_icon, self.awake_sub = make_android_tile(
            "󰅶", "Keep Awake", "On" if awake_on else "Off"
        )
        self.awake_btn.set_active(awake_on)
        self.awake_btn.connect("toggled", self._on_awake_toggled)
        grid2.attach(self.awake_btn, 0, 1, 1, 1)

        has_gsettings = bool(shutil.which("gsettings"))
        self.dark_btn, self.dark_icon, self.dark_sub = make_android_tile(
            "󰔎", "Dark Theme", "On", available=has_gsettings
        )
        if has_gsettings:
            self.dark_btn.connect("toggled", self._on_dark_toggled)
        grid2.attach(self.dark_btn, 1, 1, 1, 1)

        nl_bin = shutil.which("wlsunset") or shutil.which("gammastep")
        self.nl_btn, self.nl_icon, self.nl_sub = make_android_tile(
            "󰖔", "Night Light", "Off" if nl_bin else "Unavailable", available=bool(nl_bin)
        )
        if nl_bin:
            self.nl_btn.connect("toggled", self._on_night_toggled, nl_bin)
        grid2.attach(self.nl_btn, 0, 2, 1, 1)

        rec_bin = shutil.which("wf-recorder") or shutil.which("wl-screenrec")
        self.rec_btn, self.rec_icon, self.rec_sub = make_android_tile(
            "󰑋", "Screen Record", "Ready" if rec_bin else "Unavailable", available=bool(rec_bin)
        )
        if rec_bin:
            self.rec_btn.connect("toggled", self._on_rec_toggled, rec_bin)
        grid2.attach(self.rec_btn, 1, 2, 1, 1)
        self.tile_stack.add_named(grid2, "page1")

        # --- Page 3: Android Hardware & Sensors (greyed out when unavailable on laptop) ---
        grid3 = _new_grid()

        self.vpn_btn, self.vpn_icon, self.vpn_sub = make_android_tile("󰖂", "VPN", "No VPN", available=False)
        self.vpn_btn.connect("toggled", self._on_vpn_toggled)
        grid3.attach(self.vpn_btn, 0, 0, 1, 1)

        self.mob_btn, self.mob_icon, self.mob_sub = make_android_tile("󰀂", "Mobile Data", "No SIM", available=False)
        grid3.attach(self.mob_btn, 1, 0, 1, 1)

        has_iio = os.path.isdir("/sys/bus/iio/devices") and any(
            os.path.isfile(os.path.join("/sys/bus/iio/devices", d, "in_accel_x_raw"))
            for d in os.listdir("/sys/bus/iio/devices")
        )
        rot_btn, _, _ = make_android_tile("󰑵", "Auto-Rotate", "On" if has_iio else "Unavailable", available=False)
        grid3.attach(rot_btn, 0, 1, 1, 1)

        has_nfc = os.path.isdir("/sys/class/nfc") and bool(os.listdir("/sys/class/nfc"))
        nfc_btn, _, _ = make_android_tile("󰍷", "NFC", "Ready" if has_nfc else "Unavailable", available=False)
        grid3.attach(nfc_btn, 1, 1, 1, 1)

        torch_leds = [
            l for l in (os.listdir("/sys/class/leds") if os.path.isdir("/sys/class/leds") else [])
            if "torch" in l.lower() or "flash" in l.lower()
        ]
        torch_btn, _, _ = make_android_tile("󰉋", "Flashlight", "Ready" if torch_leds else "Unavailable", available=False)
        grid3.attach(torch_btn, 0, 2, 1, 1)

        loc_btn, _, _ = make_android_tile("󰍎", "Location", "Unavailable", available=False)
        grid3.attach(loc_btn, 1, 2, 1, 1)
        self.tile_stack.add_named(grid3, "page2")

        root.pack_start(self.tile_stack, False, False, 0)

        # Pagination bar: ‹  ● ○ ○  ›
        pager = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pager.set_halign(Gtk.Align.CENTER)
        self.prev_page_btn = Gtk.Button(label="‹")
        self.prev_page_btn.set_tooltip_text("Menu sebelumnya")
        self.prev_page_btn.get_style_context().add_class("qs-pager-btn")
        self.prev_page_btn.connect("clicked", lambda *_: self._set_tile_page(self._tile_page - 1))
        pager.pack_start(self.prev_page_btn, False, False, 0)

        self._page_dots = []
        for idx in range(self._tile_pages):
            dot = Gtk.Label(label="●")
            dot.get_style_context().add_class("qs-page-dot")
            if idx == 0:
                dot.get_style_context().add_class("active")
            self._page_dots.append(dot)
            pager.pack_start(dot, False, False, 0)

        self.next_page_btn = Gtk.Button(label="›")
        self.next_page_btn.set_tooltip_text("Menu selanjutnya")
        self.next_page_btn.get_style_context().add_class("qs-pager-btn")
        self.next_page_btn.connect("clicked", lambda *_: self._set_tile_page(self._tile_page + 1))
        pager.pack_start(self.next_page_btn, False, False, 0)
        self.prev_page_btn.set_sensitive(False)
        root.pack_start(pager, False, False, 0)

        # 5. Android Media Mini-Card (populated asynchronously)
        self._media_slot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.pack_start(self._media_slot, False, False, 0)

        # 6. Notification Shade
        notif_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        n_lbl = Gtk.Label(label="NOTIFICATIONS", xalign=0)
        n_lbl.get_style_context().add_class("qs-section")
        notif_head.pack_start(n_lbl, False, False, 0)

        self.notif_badge = Gtk.Label(label="0")
        self.notif_badge.get_style_context().add_class("notif-badge")
        notif_head.pack_start(self.notif_badge, False, False, 0)

        clear_btn = Gtk.Button(label="Clear All")
        clear_btn.get_style_context().add_class("qs-pill-btn")
        clear_btn.connect("clicked", self._on_clear_notifs)
        notif_head.pack_end(clear_btn, False, False, 0)
        root.pack_start(notif_head, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(165)
        scroll.set_propagate_natural_height(True)
        self.notif_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.add(self.notif_box)
        root.pack_start(scroll, False, False, 0)
        self._render_notifications([])

        # 7. Expandable Audio Mixer page + High Volume Warning Modal Overlay
        mixer_page = self._build_mixer_view()
        self.main_stack.add_named(mixer_page, "mixer")
        self.main_stack.show_all()
        self.main_stack.set_visible_child_name(self._initial_page)
        self._build_volume_warning_overlay()

    def _build_mixer_view(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        back_btn = Gtk.Button(label="‹")
        back_btn.set_tooltip_text("Kembali ke Quick Settings")
        back_btn.get_style_context().add_class("circle-btn")
        back_btn.connect("clicked", lambda *_: self._close_audio_mixer())
        hdr.pack_start(back_btn, False, False, 0)

        ttl = Gtk.Label(label="Audio Mixer", xalign=0)
        ttl.get_style_context().add_class("mixer-title")
        hdr.pack_start(ttl, True, True, 0)

        ref_btn = Gtk.Button(label="󰑐")
        ref_btn.set_tooltip_text("Refresh aplikasi audio")
        ref_btn.get_style_context().add_class("circle-btn")
        ref_btn.connect("clicked", lambda *_: self._refresh_audio_mixer())
        hdr.pack_end(ref_btn, False, False, 0)
        box.pack_start(hdr, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(500)
        scroll.set_propagate_natural_height(True)

        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        scroll.add(inner)
        box.pack_start(scroll, True, True, 0)

        sys_lbl = Gtk.Label(label="SYSTEM AUDIO", xalign=0)
        sys_lbl.get_style_context().add_class("qs-section")
        inner.pack_start(sys_lbl, False, False, 0)

        self._mixer_sys_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._mixer_sys_card.get_style_context().add_class("mixer-card")
        inner.pack_start(self._mixer_sys_card, False, False, 0)

        app_lbl = Gtk.Label(label="APPLICATIONS", xalign=0)
        app_lbl.get_style_context().add_class("qs-section")
        inner.pack_start(app_lbl, False, False, 0)

        self._mixer_apps_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        inner.pack_start(self._mixer_apps_box, False, False, 0)
        return box

    def _start_async_refresh(self):
        def worker():
            # Phase 1: ultra-fast probes (<25ms) so sliders & media appear immediately
            fast = {}
            if shutil.which("wpctl"):
                fast["vol_out"] = ronan_common.run_output("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")
                fast["mic_out"] = ronan_common.run_output("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@")
            if shutil.which("brightnessctl"):
                fast["bri_cur"] = ronan_common.run_output("brightnessctl", "get")
                fast["bri_max"] = ronan_common.run_output("brightnessctl", "max")
            fast["bt_on"] = "Powered: yes" in ronan_common.run_output("bluetoothctl", "show")
            fast["bt_dev"] = ""
            if fast["bt_on"]:
                cdev = ronan_common.run_output("bluetoothctl", "devices", "Connected")
                for ln in cdev.splitlines():
                    parts = ln.strip().split(None, 2)
                    if len(parts) >= 3 and parts[0] == "Device":
                        fast["bt_dev"] = parts[2].strip()
                        break
            fast["dnd_active"] = _read_dnd_state()
            fast["dark_scheme"] = ronan_common.run_output("gsettings", "get", "org.gnome.desktop.interface", "color-scheme")
            fast["notifs"] = load_mako_notifications()
            if shutil.which("playerctl"):
                fast["media_raw"] = ronan_common.run_output("playerctl", "-p", "spotify", "metadata", "--format", "{{artist}}\t{{title}}\t{{mpris:artUrl}}")
                fast["media_status"] = ronan_common.run_output("playerctl", "-p", "spotify", "status")
            GLib.idle_add(self._apply_state, fast)

            # Phase 2: slower D-Bus probes (nmcli, mmcli) in parallel; power profile via fast D-Bus
            tasks = {
                "wifi_radio": ("nmcli", "radio", "wifi"),
                "active_conns": ("nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", "--active"),
                "devs": ("nmcli", "-t", "-f", "TYPE", "device"),
                "all_conns": ("nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"),
                "net_conn": ("nmcli", "networking", "connectivity"),
            }
            if shutil.which("mmcli"):
                tasks["mmcli"] = ("mmcli", "-L")
            nl_bin = shutil.which("wlsunset") or shutil.which("gammastep")
            if nl_bin:
                tasks["nl_pgrep"] = ("pgrep", "-x", os.path.basename(nl_bin))
            rec_bin = shutil.which("wf-recorder") or shutil.which("wl-screenrec")
            if rec_bin:
                tasks["rec_pgrep"] = ("pgrep", "-x", os.path.basename(rec_bin))

            res = {}
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
                f_pwr = ex.submit(_get_power_profile_fast)
                fut_map = {ex.submit(ronan_common.run_output, *cmd): k for k, cmd in tasks.items()}
                for fut, key in fut_map.items():
                    try:
                        res[key] = fut.result()
                    except Exception:
                        res[key] = ""
                try:
                    res["power_mode"] = f_pwr.result()
                except Exception:
                    res["power_mode"] = "balanced"

            st2 = dict(fast)
            st2.update({
                "wifi_on": res.get("wifi_radio", "").lower() == "enabled",
                "active_conns": res.get("active_conns", ""),
                "devs": res.get("devs", ""),
                "all_conns": res.get("all_conns", ""),
                "power_mode": res.get("power_mode", "") or "balanced",
                "nl_on": bool(res.get("nl_pgrep", "")),
                "rec_on": bool(res.get("rec_pgrep", "")),
                "has_modem": "Modem" in res.get("mmcli", ""),
                "net_conn": (res.get("net_conn", "") or "unknown").strip().lower(),
            })
            GLib.idle_add(self._apply_state, st2)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _apply_state(self, st):
        global _LAST_QS_STATE
        if isinstance(st, dict):
            if _LAST_QS_STATE is None:
                _LAST_QS_STATE = dict(st)
            else:
                _LAST_QS_STATE.update(st)
        if not self._alive:
            return False
        self._updating = True
        try:
            if "vol_out" in st:
                vol_out = st["vol_out"]
                muted = "[MUTED]" in vol_out
                self.mute_btn.set_active(muted)
                self.mute_btn.set_label("󰝟" if muted else "󰕾")
                parts = vol_out.split()
                try:
                    pct = int(round(float(parts[1]) * 100))
                except (IndexError, ValueError):
                    pct = 50
                pct = max(0, min(200, pct))
                if pct > 100:
                    self._boost_allowed = True
                self.vol_scale.set_value(pct)
                self._update_vol_style(pct)

            if "bri_cur" in st and "bri_max" in st:
                try:
                    pct_b = int(round(100 * int(st["bri_cur"]) / int(st["bri_max"])))
                    self.bri_scale.set_value(max(5, min(100, pct_b)))
                    self.bri_pct.set_text(f"{pct_b}%")
                except (ValueError, ZeroDivisionError):
                    self.bri_scale.set_sensitive(False)

            if "bt_on" in st:
                bt_on = st.get("bt_on", False)
                self._set_bt_visual(bt_on, st.get("bt_dev") or None)

            if "dnd_active" in st:
                dnd = st.get("dnd_active", False)
                self.dnd_btn.set_active(dnd)
                self.dnd_icon.set_text("󰂛" if dnd else "󰂚")
                self.dnd_sub.set_text("Silent" if dnd else "Normal")

            if "mic_out" in st:
                mic_muted = "[MUTED]" in st.get("mic_out", "")
                self.mic_btn.set_active(not mic_muted)
                self.mic_icon.set_text("󰍭" if mic_muted else "󰍬")
                self.mic_sub.set_text("Muted" if mic_muted else "Active")

            if "dark_scheme" in st:
                dark_scheme = st.get("dark_scheme", "")
                dark_on = "prefer-dark" in dark_scheme or not dark_scheme
                self.dark_btn.set_active(dark_on)
                self.dark_sub.set_text("On" if dark_on else "Off")

            if "media_raw" in st:
                self._render_media_mini_card(st.get("media_raw", ""), st.get("media_status", ""))
            if "notifs" in st:
                self._render_notifications(st.get("notifs", []))

            if "wifi_on" in st:
                wifi_on = st.get("wifi_on", False)
                active_conns = st.get("active_conns", "")
                active_names = {l.rsplit(":", 1)[0] for l in active_conns.splitlines() if ":" in l}
                ssid = ""
                if wifi_on:
                    for line in active_conns.splitlines():
                        if line.endswith(":802-11-wireless"):
                            ssid = line.rsplit(":", 1)[0]
                            break
                self._set_wifi_visual(wifi_on, ssid, st.get("net_conn", "full"))

                pm = st.get("power_mode", "balanced")
                if pm not in POWER_MODES:
                    pm = "balanced"
                self._power_mode = pm
                self.pwr_icon.set_text(self._power_icon(pm))
                self.pwr_sub.set_text(pm.replace("-", " ").title())
                pctx = self.pwr_btn.get_style_context()
                if pm == "performance":
                    pctx.add_class("tile-active")
                else:
                    pctx.remove_class("tile-active")

                bt_on = st.get("bt_on", self._bt_on)
                air = not wifi_on and not bt_on
                self.air_btn.set_active(air)
                self.air_icon.set_text("󰀝" if air else "󰀞")
                self.air_sub.set_text("On" if air else "Off")

                hotspot_on = "Hotspot" in active_names
                has_wifi_dev = "wifi" in st.get("devs", "")
                self.hs_btn.set_sensitive(has_wifi_dev)
                hctx = self.hs_btn.get_style_context()
                if has_wifi_dev:
                    hctx.remove_class("tile-unavailable")
                else:
                    hctx.add_class("tile-unavailable")
                self.hs_btn.set_active(hotspot_on)
                self.hs_sub.set_text("Active" if hotspot_on else ("Off" if has_wifi_dev else "Unavailable"))

                if self.nl_btn.get_sensitive():
                    nl_on = st.get("nl_on", False)
                    self.nl_btn.set_active(nl_on)
                    self.nl_sub.set_text("On" if nl_on else "Off")

                if self.rec_btn.get_sensitive():
                    rec_on = st.get("rec_on", False)
                    self.rec_btn.set_active(rec_on)
                    self.rec_sub.set_text("Recording" if rec_on else "Ready")

                vpn_names = [l.split(":")[0] for l in st.get("all_conns", "").splitlines() if ":vpn" in l or ":wireguard" in l]
                self._vpn_name = vpn_names[0] if vpn_names else None
                vpn_active = any(v in active_names for v in vpn_names)
                self.vpn_btn.set_sensitive(bool(vpn_names))
                vctx = self.vpn_btn.get_style_context()
                if vpn_names:
                    vctx.remove_class("tile-unavailable")
                else:
                    vctx.add_class("tile-unavailable")
                self.vpn_btn.set_active(vpn_active)
                self.vpn_sub.set_text(("Connected" if vpn_active else vpn_names[0][:14]) if vpn_names else "No VPN")

                if st.get("has_modem"):
                    self.mob_sub.set_text("Ready")
        finally:
            self._updating = False
        return False

    def _build_volume_warning_overlay(self):
        self._confirm_cb = None
        self.vol_warn_dimmer = Gtk.EventBox()
        self.vol_warn_dimmer.get_style_context().add_class("warn-dimmer")
        self.vol_warn_dimmer.set_no_show_all(True)

        holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        holder.set_halign(Gtk.Align.CENTER)
        holder.set_valign(Gtk.Align.CENTER)
        self.vol_warn_dimmer.add(holder)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.set_size_request(320, -1)
        card.get_style_context().add_class("warn-card")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self._confirm_ico = Gtk.Label(label="󰀦")
        self._confirm_ico.get_style_context().add_class("warn-icon")
        top.pack_start(self._confirm_ico, False, False, 0)
        self._confirm_ttl = Gtk.Label(label="High Volume Warning", xalign=0)
        self._confirm_ttl.get_style_context().add_class("warn-title")
        top.pack_start(self._confirm_ttl, True, True, 0)
        card.pack_start(top, False, False, 0)

        self._confirm_msg = Gtk.Label(label="", xalign=0)
        self._confirm_msg.set_line_wrap(True)
        self._confirm_msg.set_max_width_chars(38)
        self._confirm_msg.get_style_context().add_class("qs-subtitle")
        card.pack_start(self._confirm_msg, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.get_style_context().add_class("qs-pill-btn")
        cancel_btn.connect("clicked", lambda *_: self.vol_warn_dimmer.hide())

        self._confirm_btn = Gtk.Button(label="Continue")
        self._confirm_btn.get_style_context().add_class("warn-continue")
        self._confirm_btn.connect("clicked", self._on_confirm_clicked)

        btns.pack_end(self._confirm_btn, False, False, 0)
        btns.pack_end(cancel_btn, False, False, 0)
        card.pack_start(btns, False, False, 0)

        holder.pack_start(card, False, False, 0)
        holder.show_all()
        self.overlay.add_overlay(self.vol_warn_dimmer)

    def _show_confirm_modal(self, icon, title, msg, btn_label, on_confirm):
        self._confirm_ico.set_text(icon)
        self._confirm_ttl.set_text(title)
        self._confirm_msg.set_text(msg)
        self._confirm_btn.set_label(btn_label)
        self._confirm_cb = on_confirm
        GLib.idle_add(lambda: (self.vol_warn_dimmer.show(), False)[1])

    def _on_confirm_clicked(self, _btn):
        self.vol_warn_dimmer.hide()
        if self._confirm_cb is not None:
            cb = self._confirm_cb
            self._confirm_cb = None
            cb()

    def _render_media_mini_card(self, raw, status):
        for c in self._media_slot.get_children():
            self._media_slot.remove(c)
        if not raw:
            self._media_slot.hide()
            return
        parts = (raw.split("\t") + ["", "", ""])[:3]
        artist, title, art_url = [p.strip() for p in parts]

        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        card.get_style_context().add_class("media-mini-card")

        self._mini_art_box = Gtk.Box()
        self._mini_art_box.set_size_request(40, 40)
        self._mini_art_box.pack_start(Gtk.Label(label="󰎇"), True, True, 0)
        card.pack_start(self._mini_art_box, False, False, 0)
        self._load_mini_art(art_url)

        meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        meta.set_valign(Gtk.Align.CENTER)
        t_lbl = ronan_common.MarqueeLabel(title or "Media Playing", style_class="tile-title")
        a_lbl = ronan_common.MarqueeLabel(artist or "Unknown Artist", style_class="qs-subtitle")
        self._mini_title_lbl = t_lbl
        self._mini_artist_lbl = a_lbl
        meta.pack_start(t_lbl, False, False, 0)
        meta.pack_start(a_lbl, False, False, 0)
        card.pack_start(meta, True, True, 0)

        ctrls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        ctrls.set_valign(Gtk.Align.CENTER)
        self._mini_play_btn = None
        for icon, action in (
            ("󰒮", "previous"),
            ("󰏤" if status == "Playing" else "󰐊", "play-pause"),
            ("󰒭", "next"),
        ):
            b = Gtk.Button(label=icon)
            b.get_style_context().add_class("media-mini-btn")
            b.connect("clicked", self._on_mini_media, action)
            ctrls.pack_start(b, False, False, 0)
            if action == "play-pause":
                self._mini_play_btn = b
        card.pack_end(ctrls, False, False, 0)
        self._media_slot.pack_start(card, False, False, 0)
        self._media_slot.show_all()

    def _set_mini_art(self, path):
        if not self._alive:
            return False
        pix = ronan_common.rounded_pixbuf(path, 40, 40, radius=10)
        if pix is None:
            return False
        for c in self._mini_art_box.get_children():
            self._mini_art_box.remove(c)
        img = Gtk.Image.new_from_pixbuf(pix)
        self._mini_art_box.pack_start(img, True, True, 0)
        self._mini_art_box.show_all()
        return False

    def _load_mini_art(self, art_url):
        if not art_url:
            return
        if art_url.startswith("file://"):
            local_path = urllib.parse.unquote(urllib.parse.urlparse(art_url).path)
            if os.path.isfile(local_path):
                self._set_mini_art(local_path)
            return
        if art_url.startswith(("http://", "https://")):
            os.makedirs(ART_CACHE_DIR, exist_ok=True)
            ext = os.path.splitext(urllib.parse.urlparse(art_url).path)[1] or ".img"
            cache_file = os.path.join(
                ART_CACHE_DIR, hashlib.sha1(art_url.encode("utf-8")).hexdigest() + ext
            )
            if os.path.isfile(cache_file):
                self._set_mini_art(cache_file)
                return

            def dl():
                try:
                    req = urllib.request.Request(art_url, headers={"User-Agent": "ronan-shell/2.0"})
                    with urllib.request.urlopen(req, timeout=3.0) as resp:
                        data = resp.read()
                    with open(cache_file, "wb") as fh:
                        fh.write(data)
                    GLib.idle_add(self._set_mini_art, cache_file)
                except (OSError, urllib.error.URLError):
                    pass

            threading.Thread(target=dl, daemon=True).start()

    def _on_mini_media(self, _btn, action):
        ronan_common.launch_detached(["playerctl", "-p", "spotify", action])
        if action == "play-pause" and self._mini_play_btn is not None:
            cur = self._mini_play_btn.get_label()
            self._mini_play_btn.set_label("󰐊" if cur == "󰏤" else "󰏤")
        if action in ("previous", "next"):
            GLib.timeout_add(300, self._refresh_mini_media_async)

    def _refresh_mini_media_async(self):
        if not self._alive or not shutil.which("playerctl"):
            return False

        def worker():
            raw = ronan_common.run_output(
                "playerctl", "-p", "spotify", "metadata", "--format", "{{artist}}\t{{title}}\t{{mpris:artUrl}}"
            )
            status = ronan_common.run_output("playerctl", "-p", "spotify", "status")
            GLib.idle_add(lambda: (self._render_media_mini_card(raw, status) if self._alive else None, False)[1])

        threading.Thread(target=worker, daemon=True).start()
        return False

    @staticmethod
    def _power_icon(mode):
        if mode == "performance":
            return "󰓅"
        if mode == "power-saver":
            return "󰾆"
        return "󰾅"

    def _session_action(self, _btn, cmd):
        self._on_close()
        ronan_common.launch_detached(list(cmd))

    def _confirm_power_action(self, _btn, info, cmd):
        icon, title, msg, btn_lbl = info
        self._show_confirm_modal(
            icon,
            title,
            msg,
            btn_lbl,
            lambda: (self._on_close(), ronan_common.launch_detached(list(cmd))),
        )

    def _open_shell_settings(self, _btn):
        if self._switch_popup is not None:
            self._switch_popup("ronan-settings")
            return
        self._on_close()
        ronan_common.launch_detached(
            [os.path.expanduser("~/.config/ronan-shell/scripts/ronan-ctl"), "toggle", "ronan-settings"]
        )

    def _on_destroy(self, *_args):
        self._alive = False
        if self._wifi_click_timer is not None:
            GLib.source_remove(self._wifi_click_timer)
            self._wifi_click_timer = None
        if self._bt_click_timer is not None:
            GLib.source_remove(self._bt_click_timer)
            self._bt_click_timer = None

    def _set_wifi_visual(self, on, ssid=None, connectivity="full"):
        self._wifi_on = bool(on)
        ctx = self.wifi_btn.get_style_context()
        if self._wifi_on:
            ctx.add_class("tile-active")
        else:
            ctx.remove_class("tile-active")

        conn = (connectivity or "full").strip().lower()
        if self._wifi_on and ssid and conn in ("limited", "none"):
            ctx.add_class("tile-warn")
            self.wifi_icon.set_text("󰤩")
            self.wifi_sub.set_text(f"{ssid} · Tanpa internet")
        elif self._wifi_on and ssid and conn == "portal":
            ctx.add_class("tile-warn")
            self.wifi_icon.set_text("󰤩")
            self.wifi_sub.set_text(f"{ssid} · Perlu login")
        else:
            ctx.remove_class("tile-warn")
            self.wifi_icon.set_text("󰤨" if self._wifi_on else "󰤭")
            self.wifi_sub.set_text(ssid or ("On" if self._wifi_on else "Off"))

    def _on_wifi_button_press(self, _widget, event):
        if event.button == 3 or (event.button == 1 and event.type == Gdk.EventType._2BUTTON_PRESS):
            if self._wifi_click_timer is not None:
                GLib.source_remove(self._wifi_click_timer)
                self._wifi_click_timer = None
            self._open_wifi_popup()
            return True
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            if self._wifi_click_timer is None:
                self._wifi_click_timer = GLib.timeout_add(240, self._commit_wifi_toggle)
            return False
        return False

    def _commit_wifi_toggle(self):
        self._wifi_click_timer = None
        if not self._alive or self._updating:
            return False
        new_state = not self._wifi_on
        self._set_wifi_visual(new_state)
        ronan_common.launch_detached(["nmcli", "radio", "wifi", "on" if new_state else "off"])
        return False

    def _open_wifi_popup(self):
        if self._switch_popup is not None:
            self._switch_popup("wifi-popup")
            return
        self._on_close()
        if not ronan_common.send_popup_cmd("toggle wifi-popup"):
            ronan_common.launch_detached(
                ["/usr/bin/python3", os.path.expanduser("~/.config/ronan-shell/scripts/wifi-popup.py")]
            )

    def _set_bt_visual(self, on, dev_name=None):
        self._bt_on = bool(on)
        ctx = self.bt_btn.get_style_context()
        if self._bt_on:
            ctx.add_class("tile-active")
        else:
            ctx.remove_class("tile-active")
        self.bt_icon.set_text("󰂯" if self._bt_on else "󰂲")
        self.bt_sub.set_text(dev_name or ("On" if self._bt_on else "Off"))

    def _on_bt_button_press(self, _widget, event):
        if event.button == 3 or (event.button == 1 and event.type == Gdk.EventType._2BUTTON_PRESS):
            if self._bt_click_timer is not None:
                GLib.source_remove(self._bt_click_timer)
                self._bt_click_timer = None
            self._open_bt_popup()
            return True
        if event.button == 1 and event.type == Gdk.EventType.BUTTON_PRESS:
            if self._bt_click_timer is None:
                self._bt_click_timer = GLib.timeout_add(240, self._commit_bt_toggle)
            return False
        return False

    def _commit_bt_toggle(self):
        self._bt_click_timer = None
        if not self._alive or self._updating:
            return False
        new_state = not self._bt_on
        self._set_bt_visual(new_state)
        ronan_common.launch_detached(["bluetoothctl", "power", "on" if new_state else "off"])
        return False

    def _open_bt_popup(self):
        if self._switch_popup is not None:
            self._switch_popup("bluetooth-popup")
            return
        self._on_close()
        if not ronan_common.send_popup_cmd("toggle bluetooth-popup"):
            ronan_common.launch_detached(
                ["/usr/bin/python3", os.path.expanduser("~/.config/ronan-shell/scripts/bluetooth-popup.py")]
            )

    def _open_audio_mixer(self):
        self.main_stack.set_visible_child_name("mixer")
        self._refresh_audio_mixer()

    def _close_audio_mixer(self):
        self.main_stack.set_visible_child_name("main")

    @staticmethod
    def _parse_wpctl_vol(raw):
        muted = "[MUTED]" in (raw or "")
        pct = 50
        parts = (raw or "").split()
        if len(parts) >= 2:
            try:
                pct = max(0, min(200, int(round(float(parts[1]) * 100))))
            except ValueError:
                pass
        return pct, muted

    def _refresh_audio_mixer(self):
        def worker():
            out_raw = ronan_common.run_output("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@") if shutil.which("wpctl") else ""
            mic_raw = ronan_common.run_output("wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@") if shutil.which("wpctl") else ""
            sink_inputs = []
            if shutil.which("pactl"):
                raw_json = ronan_common.run_output("pactl", "--format=json", "list", "sink-inputs", timeout=2.5)
                if raw_json:
                    try:
                        parsed = json.loads(raw_json)
                        if isinstance(parsed, list):
                            sink_inputs = parsed
                    except json.JSONDecodeError:
                        pass
            GLib.idle_add(self._render_audio_mixer, out_raw, mic_raw, sink_inputs)

        threading.Thread(target=worker, daemon=True).start()

    def _make_mixer_slider_row(self, title, subtitle, icon_txt, pct, muted, on_mute, on_vol):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ico = Gtk.Label(label=icon_txt)
        top.pack_start(ico, False, False, 0)

        tcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        tl = Gtk.Label(label=title, xalign=0)
        tl.get_style_context().add_class("mixer-app-name")
        tl.set_ellipsize(Pango.EllipsizeMode.END)
        tl.set_max_width_chars(24)
        tcol.pack_start(tl, False, False, 0)
        if subtitle and subtitle != title:
            sl = ronan_common.MarqueeLabel(subtitle, style_class="mixer-app-sub")
            tcol.pack_start(sl, False, False, 0)
        top.pack_start(tcol, True, True, 0)

        pct_lbl = Gtk.Label(label=f"{pct}%", xalign=1)
        pct_lbl.set_size_request(42, -1)
        if pct > 100:
            pct_lbl.get_style_context().add_class("vol-boost-pct")
        top.pack_end(pct_lbl, False, False, 0)
        wrap.pack_start(top, False, False, 0)

        ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        mbtn = Gtk.ToggleButton(label="󰝟" if muted else icon_txt)
        mbtn.set_active(muted)
        mbtn.get_style_context().add_class("circle-btn")
        ctrl.pack_start(mbtn, False, False, 0)

        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 200, 1)
        sc.add_mark(100, Gtk.PositionType.BOTTOM, None)
        sc.get_style_context().add_class("android-slider")
        sc.set_draw_value(False)
        sc.set_value(max(0, min(200, pct)))
        if pct > 100:
            sc.get_style_context().add_class("boosted")
        ctrl.pack_start(sc, True, True, 0)
        wrap.pack_start(ctrl, False, False, 0)

        def _mute_cb(btn):
            if self._mixer_updating:
                return
            is_m = btn.get_active()
            btn.set_label("󰝟" if is_m else icon_txt)
            on_mute(is_m)

        def _val_cb(scale):
            if self._mixer_updating:
                return
            v = int(round(scale.get_value()))
            pct_lbl.set_text(f"{v}%")
            sctx = sc.get_style_context()
            pctx = pct_lbl.get_style_context()
            if v > 100:
                sctx.add_class("boosted")
                pctx.add_class("vol-boost-pct")
            else:
                sctx.remove_class("boosted")
                pctx.remove_class("vol-boost-pct")
            on_vol(v)

        mbtn.connect("toggled", _mute_cb)
        sc.connect("value-changed", _val_cb)
        return wrap

    def _render_audio_mixer(self, out_raw, mic_raw, sink_inputs):
        if not self._alive:
            return False
        self._mixer_updating = True
        try:
            for c in self._mixer_sys_card.get_children():
                self._mixer_sys_card.remove(c)
            for c in self._mixer_apps_box.get_children():
                self._mixer_apps_box.remove(c)

            out_pct, out_muted = self._parse_wpctl_vol(out_raw)
            mic_pct, mic_muted = self._parse_wpctl_vol(mic_raw)

            def _set_sys_out(v):
                if v > 100:
                    self._boost_allowed = True
                self._updating = True
                self.vol_scale.set_value(v)
                self._updating = False
                self._update_vol_style(v)
                ronan_common.launch_detached(["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@", f"{v / 100.0:.2f}"])

            def _mute_sys_out(is_m):
                self._updating = True
                self.mute_btn.set_active(is_m)
                self.mute_btn.set_label("󰝟" if is_m else "󰕾")
                self._updating = False
                ronan_common.launch_detached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1" if is_m else "0"])

            self._mixer_sys_card.pack_start(
                self._make_mixer_slider_row("System Output", "Default Speaker / Sink", "󰕾", out_pct, out_muted, _mute_sys_out, _set_sys_out),
                False,
                False,
                0,
            )

            self._mixer_sys_card.pack_start(
                self._make_mixer_slider_row(
                    "Microphone Input",
                    "Default Mic / Source",
                    "󰍬",
                    mic_pct,
                    mic_muted,
                    lambda is_m: ronan_common.launch_detached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "1" if is_m else "0"]),
                    lambda v: ronan_common.launch_detached(["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SOURCE@", f"{v / 100.0:.2f}"]),
                ),
                False,
                False,
                0,
            )

            if not sink_inputs:
                empty = Gtk.Label(label="Tidak ada aplikasi yang sedang memutar audio", xalign=0)
                empty.get_style_context().add_class("mixer-app-sub")
                card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                card.get_style_context().add_class("mixer-card")
                card.pack_start(empty, False, False, 0)
                self._mixer_apps_box.pack_start(card, False, False, 0)
            else:
                for si in sink_inputs:
                    idx = si.get("index")
                    if idx is None:
                        continue
                    props = si.get("properties") or {}
                    app_name = props.get("application.name") or props.get("node.name") or f"Stream #{idx}"
                    media_name = props.get("media.name") or ""
                    muted = bool(si.get("mute", False))
                    vol_dict = si.get("volume") or {}
                    pcts = []
                    for ch in vol_dict.values():
                        vp = str(ch.get("value_percent", "")).rstrip("%").strip()
                        if vp:
                            try:
                                pcts.append(int(round(float(vp))))
                            except ValueError:
                                pass
                    app_pct = max(0, min(200, int(round(sum(pcts) / len(pcts))) if pcts else 100))

                    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                    card.get_style_context().add_class("mixer-card")
                    card.pack_start(
                        self._make_mixer_slider_row(
                            app_name,
                            media_name,
                            "󰎇",
                            app_pct,
                            muted,
                            lambda is_m, sid=idx: ronan_common.launch_detached(["pactl", "set-sink-input-mute", str(sid), "1" if is_m else "0"]),
                            lambda v, sid=idx: ronan_common.launch_detached(["pactl", "set-sink-input-volume", str(sid), f"{v}%"]),
                        ),
                        False,
                        False,
                        0,
                    )
                    self._mixer_apps_box.pack_start(card, False, False, 0)

            self._mixer_sys_card.show_all()
            self._mixer_apps_box.show_all()
        finally:
            self._mixer_updating = False
        return False

    def _on_dnd_toggled(self, btn):
        if self._updating:
            return
        on = btn.get_active()
        self.dnd_icon.set_text("󰂛" if on else "󰂚")
        self.dnd_sub.set_text("Silent" if on else "Normal")
        ronan_common.ensure_dirs()
        with open(DND_STATE_FILE, "w", encoding="utf-8") as fh:
            fh.write("1" if on else "0")
        if not ronan_common.send_daemon_cmd("notify-dnd") and os.path.isfile(NOTIFY_PID_FILE):
            try:
                with open(NOTIFY_PID_FILE, "r", encoding="utf-8") as fh:
                    os.kill(int(fh.read().strip()), signal.SIGUSR1)
            except (OSError, ValueError):
                pass
        if shutil.which("makoctl"):
            ronan_common.run_output("makoctl", "mode", "-s" if on else "-r", "do-not-disturb")

    def _on_mic_toggled(self, btn):
        if self._updating:
            return
        active = btn.get_active()
        self.mic_icon.set_text("󰍬" if active else "󰍭")
        self.mic_sub.set_text("Active" if active else "Muted")
        ronan_common.launch_detached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SOURCE@", "toggle"])

    def _on_power_cycle(self, _btn):
        idx = (POWER_MODES.index(self._power_mode) + 1) % len(POWER_MODES)
        self._power_mode = POWER_MODES[idx]
        self.pwr_icon.set_text(self._power_icon(self._power_mode))
        self.pwr_sub.set_text(self._power_mode.replace("-", " ").title())
        ctx = self.pwr_btn.get_style_context()
        if self._power_mode == "performance":
            ctx.add_class("tile-active")
        else:
            ctx.remove_class("tile-active")
        ronan_common.launch_detached(
            ["/usr/bin/python3", "/usr/bin/powerprofilesctl", "set", self._power_mode]
        )

    def _on_screenshot(self, _btn):
        self._on_close()
        GLib.timeout_add(160, lambda: (ronan_common.niri_msg("action", "screenshot"), False)[1])

    def _on_mute_toggled(self, btn):
        if self._updating:
            return
        muted = btn.get_active()
        btn.set_label("󰝟" if muted else "󰕾")
        ronan_common.launch_detached(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])

    def _update_vol_style(self, val):
        self.vol_pct.set_text(f"{val}%")
        s_ctx = self.vol_scale.get_style_context()
        p_ctx = self.vol_pct.get_style_context()
        if val > 100:
            s_ctx.add_class("boosted")
            p_ctx.add_class("vol-boost-pct")
        else:
            s_ctx.remove_class("boosted")
            p_ctx.remove_class("vol-boost-pct")

    def _confirm_volume_boost(self, _btn):
        self._boost_allowed = True
        self.vol_warn_dimmer.hide()
        target = max(101, min(200, self._pending_boost_val))
        self._updating = True
        self.vol_scale.set_value(target)
        self._updating = False
        self._update_vol_style(target)
        ronan_common.launch_detached(
            ["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@", f"{target / 100.0:.2f}"]
        )

    def _on_volume_changed(self, scale):
        if self._updating:
            return
        val = int(round(scale.get_value()))
        if val > 100 and not self._boost_allowed:
            self._pending_boost_val = val
            self._updating = True
            scale.set_value(100)
            self._updating = False
            self._update_vol_style(100)
            ronan_common.launch_detached(
                ["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@", "1.00"]
            )
            self._show_confirm_modal(
                "󰀦",
                "High Volume Warning",
                "Raising volume above 100% (up to 200%) may cause audio distortion or damage hearing/speakers. Continue?",
                "Continue",
                lambda: self._confirm_volume_boost(None),
            )
            return

        self._update_vol_style(val)
        ronan_common.launch_detached(
            ["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@", f"{val / 100.0:.2f}"]
        )

    def _set_tile_page(self, idx):
        idx = max(0, min(self._tile_pages - 1, idx))
        self._tile_page = idx
        self.tile_stack.set_visible_child_name(f"page{idx}")
        self.prev_page_btn.set_sensitive(idx > 0)
        self.next_page_btn.set_sensitive(idx < self._tile_pages - 1)
        for i, dot in enumerate(self._page_dots):
            ctx = dot.get_style_context()
            if i == idx:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _on_airplane_toggled(self, btn):
        if self._updating:
            return
        on = btn.get_active()
        self.air_icon.set_text("󰀝" if on else "󰀞")
        self.air_sub.set_text("On" if on else "Off")
        ronan_common.launch_detached(["nmcli", "radio", "all", "off" if on else "on"])
        self._updating = True
        self._set_wifi_visual(not on)
        self._updating = False

    def _on_hotspot_toggled(self, btn):
        if self._updating:
            return
        on = btn.get_active()
        self.hs_sub.set_text("Active" if on else "Off")
        if on:
            ronan_common.launch_detached(["nmcli", "device", "wifi", "hotspot"])
        else:
            ronan_common.launch_detached(["nmcli", "connection", "down", "Hotspot"])

    def _on_awake_toggled(self, btn):
        if self._updating:
            return
        on = btn.get_active()
        lock = os.path.join(ronan_common.RUNTIME_DIR, "keep-awake.lock")
        self.awake_sub.set_text("On" if on else "Off")
        if on:
            ronan_common.ensure_dirs()
            open(lock, "w", encoding="utf-8").close()
            ronan_common.launch_detached(["pkill", "-u", str(os.getuid()), "-x", "swayidle"])
        else:
            if os.path.isfile(lock):
                os.remove(lock)
            ronan_common.launch_detached(["systemctl", "--user", "restart", "ronan-shell.service"])

    def _on_dark_toggled(self, btn):
        if self._updating:
            return
        on = btn.get_active()
        self.dark_sub.set_text("On" if on else "Off")
        ronan_common.launch_detached(
            ["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", "prefer-dark" if on else "default"]
        )

    def _on_night_toggled(self, btn, bin_path):
        if self._updating:
            return
        on = btn.get_active()
        self.nl_sub.set_text("On" if on else "Off")
        if on:
            if os.path.basename(bin_path) == "wlsunset":
                ronan_common.launch_detached([bin_path, "-t", "4500", "-T", "6500"])
            else:
                ronan_common.launch_detached([bin_path, "-P", "-r", "-O", "4500"])
        else:
            ronan_common.launch_detached(["pkill", "-u", str(os.getuid()), "-x", os.path.basename(bin_path)])

    def _on_rec_toggled(self, btn, bin_path):
        if self._updating:
            return
        on = btn.get_active()
        self.rec_sub.set_text("Recording" if on else "Ready")
        if on:
            out = os.path.expanduser(f"~/Videos/rec-{int(time.time())}.mp4")
            os.makedirs(os.path.dirname(out), exist_ok=True)
            ronan_common.launch_detached([bin_path, "-f", out])
        else:
            ronan_common.launch_detached(["pkill", "-INT", "-u", str(os.getuid()), "-x", os.path.basename(bin_path)])

    def _on_vpn_toggled(self, btn, vpn_name=None):
        if self._updating:
            return
        vpn_name = vpn_name or self._vpn_name
        if not vpn_name:
            return
        on = btn.get_active()
        self.vpn_sub.set_text("Connected" if on else vpn_name[:14])
        ronan_common.launch_detached(["nmcli", "connection", "up" if on else "down", vpn_name])

    def _on_brightness_changed(self, scale):
        if self._updating:
            return
        val = int(round(scale.get_value()))
        self.bri_pct.set_text(f"{val}%")
        ronan_common.launch_detached(["brightnessctl", "set", f"{val}%"])

    def _on_clear_notifs(self, _btn):
        dismissed = _load_dismissed_ids()
        for item in load_mako_notifications():
            if item["id"] is not None:
                dismissed.add(item["id"])
        _save_dismissed_ids(dismissed)
        if shutil.which("makoctl"):
            ronan_common.run_output("makoctl", "dismiss", "-a")
        self._populate_notifications()

    def _dismiss_one(self, _btn, item):
        nid = item.get("id")
        if nid is not None:
            dismissed = _load_dismissed_ids()
            dismissed.add(nid)
            _save_dismissed_ids(dismissed)
            if item.get("active") and shutil.which("makoctl"):
                ronan_common.run_output("makoctl", "dismiss", "-h", "-n", str(nid))
        self._populate_notifications()

    def _populate_notifications(self):
        self._render_notifications(load_mako_notifications())

    def _render_notifications(self, items):
        for child in self.notif_box.get_children():
            self.notif_box.remove(child)
        self.notif_badge.set_text(str(len(items)))
        if not items:
            empty = Gtk.Label(label="No notifications", xalign=0.5)
            empty.get_style_context().add_class("qs-subtitle")
            empty.set_margin_top(8)
            empty.set_margin_bottom(8)
            self.notif_box.pack_start(empty, False, False, 0)
            self.notif_box.show_all()
            return

        for item in items:
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.get_style_context().add_class("notif-card")

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            app_lbl = Gtk.Label(label=item["app"] or "Notification", xalign=0)
            app_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            app_lbl.set_max_width_chars(24)
            app_lbl.get_style_context().add_class("notif-app")
            top.pack_start(app_lbl, True, True, 0)
            if item["id"] is not None:
                xbtn = Gtk.Button(label="✕")
                xbtn.set_tooltip_text("Dismiss notification")
                xbtn.get_style_context().add_class("notif-dismiss")
                xbtn.connect("clicked", self._dismiss_one, item)
                top.pack_end(xbtn, False, False, 0)
            card.pack_start(top, False, False, 0)

            if item["summary"]:
                sum_lbl = Gtk.Label(label=item["summary"], xalign=0)
                sum_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                sum_lbl.set_max_width_chars(34)
                sum_lbl.get_style_context().add_class("notif-summary")
                card.pack_start(sum_lbl, False, False, 0)

            if item["body"]:
                body_lbl = Gtk.Label(label=item["body"], xalign=0)
                body_lbl.set_line_wrap(True)
                body_lbl.set_max_width_chars(36)
                body_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                body_lbl.set_lines(2)
                body_lbl.get_style_context().add_class("notif-body")
                card.pack_start(body_lbl, False, False, 0)

            self.notif_box.pack_start(card, False, False, 0)
        self.notif_box.show_all()


def main():
    import argparse

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--mixer", action="store_true")
    args, _unknown = parser.parse_known_args()

    lock = ronan_common.acquire_popup_lock("quick-settings")
    if lock is None:
        return 0

    ronan_common.load_themed_css(CSS)

    closed = {"done": False}
    windows = {}

    def destroy_all():
        for win in windows.values():
            try:
                win.destroy()
            except Exception:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    def close_all():
        if closed["done"]:
            return
        closed["done"] = True
        if "popup" in windows:
            ronan_common.animate_popup_close(
                windows["popup"], windows["popup"].anim_widget, destroy_all, 130
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    popup = QuickSettings(close_all, initial_page="mixer" if args.mixer else "main")
    windows["backdrop"] = backdrop
    windows["popup"] = popup
    popup.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(popup, popup.anim_widget, 160)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
