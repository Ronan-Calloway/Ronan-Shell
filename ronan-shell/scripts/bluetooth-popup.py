#!/usr/bin/python3
"""Ronan Shell Bluetooth Manager Popup: scan, pair, trust, connect/disconnect, battery & forget."""
import concurrent.futures
import os
import re
import shutil
import subprocess
import sys
import threading

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _s.sendall(b"toggle bluetooth-popup\n")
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
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


CSS = b"""
window#ronan-bluetooth-popup {
  background-color: transparent;
}
.bt-popup {
  background-color: rgba(32, 35, 36, 0.92);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.34);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
  border-radius: 24px;
  padding: 16px 18px 18px 18px;
}
.bt-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
  font-weight: bold;
}
.bt-subtitle {
  color: #bdae93;
  font-size: 11px;
}
.bt-section {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
  letter-spacing: 0.8px;
}
.bt-count-badge {
  background-color: rgba(254, 128, 25, 0.22);
  color: #fe8019;
  border-radius: 99px;
  padding: 1px 7px;
  font-size: 10px;
  font-weight: bold;
}
.circle-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.82);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  min-width: 30px;
  min-height: 30px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  transition: background-color 120ms ease, color 120ms ease, border-color 120ms ease;
}
.circle-btn:hover {
  background-color: rgba(254, 128, 25, 0.28);
  border-color: #fe8019;
  color: #fabd2f;
}
.circle-btn:disabled {
  opacity: 0.45;
}
switch.bt-switch {
  background-color: rgba(60, 56, 54, 0.90);
  border: 1px solid rgba(235, 219, 178, 0.16);
  border-radius: 99px;
  min-width: 44px;
  min-height: 24px;
}
switch.bt-switch:checked {
  background-color: #fe8019;
  border-color: #fe8019;
}
switch.bt-switch slider {
  background-color: #ebdbb2;
  border-radius: 99px;
  min-width: 18px;
  min-height: 18px;
  margin: 2px;
}
switch.bt-switch:checked slider {
  background-color: #282828;
}
.status-banner {
  background-color: rgba(60, 56, 54, 0.85);
  border: 1px solid rgba(131, 165, 152, 0.35);
  border-radius: 12px;
  padding: 6px 10px;
  color: #83a598;
  font-size: 11px;
  font-weight: 600;
}
.status-banner.status-ok {
  border-color: rgba(184, 187, 38, 0.40);
  color: #b8bb26;
}
.status-banner.status-err {
  border-color: rgba(251, 73, 52, 0.45);
  color: #fb4934;
}
.hero-card {
  background-color: rgba(60, 56, 54, 0.72);
  border: 1px solid rgba(254, 128, 25, 0.32);
  border-radius: 18px;
  padding: 12px 13px;
}
.hero-name {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  font-weight: bold;
}
.hero-icon {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 18px;
}
.connected-pill {
  background-color: rgba(184, 187, 38, 0.18);
  color: #b8bb26;
  border: 1px solid rgba(184, 187, 38, 0.32);
  border-radius: 99px;
  padding: 1px 7px;
  font-size: 9.5px;
  font-weight: bold;
}
.bat-pill {
  background-color: rgba(131, 165, 152, 0.16);
  color: #83a598;
  border: 1px solid rgba(131, 165, 152, 0.28);
  border-radius: 99px;
  padding: 1px 7px;
  font-size: 9.5px;
  font-weight: bold;
}
.action-pill {
  color: #ebdbb2;
  background-color: rgba(40, 40, 40, 0.72);
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 99px;
  padding: 4px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: 600;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.action-pill:hover {
  background-color: rgba(254, 128, 25, 0.22);
  border-color: rgba(254, 128, 25, 0.45);
  color: #fabd2f;
}
.action-pill.danger:hover {
  background-color: rgba(251, 73, 52, 0.22);
  border-color: rgba(251, 73, 52, 0.48);
  color: #fb4934;
}
.dev-row {
  background-color: rgba(60, 56, 54, 0.54);
  border: 1px solid rgba(235, 219, 178, 0.09);
  border-radius: 14px;
  padding: 8px 10px;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.dev-row:hover {
  background-color: rgba(80, 73, 69, 0.68);
  border-color: rgba(254, 128, 25, 0.24);
}
.dev-name {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
}
.dev-meta {
  color: #bdae93;
  font-size: 10px;
}
.dev-icon {
  color: #83a598;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
}
.dev-connect-btn {
  background-color: rgba(254, 128, 25, 0.20);
  color: #fe8019;
  border: 1px solid rgba(254, 128, 25, 0.32);
  border-radius: 99px;
  padding: 3px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
}
.dev-connect-btn:hover {
  background-color: #fe8019;
  color: #282828;
}
.mini-icon-btn {
  color: #bdae93;
  background-color: rgba(40, 40, 40, 0.55);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 99px;
  min-width: 26px;
  min-height: 26px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
}
.mini-icon-btn:hover {
  background-color: rgba(251, 73, 52, 0.22);
  border-color: rgba(251, 73, 52, 0.45);
  color: #fb4934;
}
.bt-empty {
  color: #bdae93;
  font-size: 11.5px;
  padding: 16px 8px;
}
scrollbar slider {
  background-color: rgba(189, 174, 147, 0.28);
  border-radius: 99px;
  min-width: 5px;
}
"""


def _device_glyph(icon_hint, name=""):
    low = f"{icon_hint or ''} {name or ''}".lower()
    if any(k in low for k in ("headset", "headphone", "earbud", "buds", "airpod", "tws", "audio-")):
        return "󰋋"
    if "speaker" in low:
        return "󰓃"
    if "mouse" in low:
        return "󰍽"
    if "keyboard" in low:
        return "󰌌"
    if any(k in low for k in ("gaming", "gamepad", "joystick", "controller", "xbox", "dualsense")):
        return "󰊗"
    if "phone" in low:
        return "󰏲"
    if "computer" in low:
        return "󰌢"
    return "󰂯"


def _probe_device_info(mac, fallback_name):
    out = ronan_common.run_output("bluetoothctl", "info", mac, timeout=2.0)
    info = {
        "mac": mac,
        "name": fallback_name or mac,
        "connected": False,
        "paired": False,
        "trusted": False,
        "icon": "",
        "battery": None,
    }
    for raw in out.splitlines():
        line = raw.strip()
        if line.startswith("Name:") or line.startswith("Alias:"):
            val = line.split(":", 1)[1].strip()
            if val and (line.startswith("Alias:") or info["name"] == mac):
                info["name"] = val
        elif line.startswith("Connected:"):
            info["connected"] = line.split(":", 1)[1].strip().lower() == "yes"
        elif line.startswith("Paired:"):
            info["paired"] = line.split(":", 1)[1].strip().lower() == "yes"
        elif line.startswith("Trusted:"):
            info["trusted"] = line.split(":", 1)[1].strip().lower() == "yes"
        elif line.startswith("Icon:"):
            info["icon"] = line.split(":", 1)[1].strip()
        elif line.startswith("Battery Percentage:"):
            m = re.search(r"\((\d+)\)\s*$", line)
            if m:
                try:
                    info["battery"] = int(m.group(1))
                except ValueError:
                    pass
    info["glyph"] = _device_glyph(info["icon"], info["name"])
    return info


def probe_bt_state():
    if not shutil.which("bluetoothctl"):
        return {"available": False, "powered": False, "discovering": False, "devices": []}

    show_out = ronan_common.run_output("bluetoothctl", "show", timeout=2.5)
    if not show_out or "No default controller" in show_out:
        return {"available": False, "powered": False, "discovering": False, "devices": []}

    powered = "Powered: yes" in show_out
    discovering = "Discovering: yes" in show_out

    dev_out = ronan_common.run_output("bluetoothctl", "devices", timeout=2.5)
    raw_devs = []
    seen = set()
    for line in dev_out.splitlines():
        m = re.match(r"^Device\s+([0-9A-Fa-f:]{17})\s*(.*)$", line.strip())
        if not m:
            continue
        mac = m.group(1).upper()
        name = m.group(2).strip() or mac
        if mac not in seen:
            seen.add(mac)
            raw_devs.append((mac, name))

    devices = []
    if raw_devs and powered:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            devices = list(pool.map(lambda item: _probe_device_info(item[0], item[1]), raw_devs))
    elif raw_devs:
        for mac, name in raw_devs:
            devices.append(
                {
                    "mac": mac,
                    "name": name,
                    "connected": False,
                    "paired": True,
                    "trusted": False,
                    "icon": "",
                    "battery": None,
                    "glyph": _device_glyph("", name),
                }
            )

    # Filter nameless raw MAC spam when unpaired unless it's the only identifier
    devices.sort(key=lambda d: (not d["connected"], not d["paired"], d["name"].lower()))
    return {
        "available": True,
        "powered": powered,
        "discovering": discovering,
        "devices": devices,
    }


_LAST_BT_STATE = None


class BluetoothPopup(Gtk.Window):
    def __init__(self, on_close, auto_refresh=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._alive = True
        self._updating = True
        self._scanning = False
        self._state = (
            dict(_LAST_BT_STATE)
            if isinstance(_LAST_BT_STATE, dict)
            else {"available": True, "powered": True, "discovering": False, "devices": []}
        )
        self._status_timer = None

        self.set_name("ronan-bluetooth-popup")
        self.set_title("Ronan Shell Bluetooth")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-bluetooth-popup")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 14)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._on_destroy)
        self._build_ui()
        self._updating = False
        if _LAST_BT_STATE is not None:
            self._apply_state(_LAST_BT_STATE)
        if auto_refresh:
            GLib.idle_add(self._refresh_async)

    def on_open(self):
        self._set_status("")
        GLib.idle_add(self._refresh_async)

    def on_close_hide(self):
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None

    def _on_destroy(self, *_args):
        self._alive = False
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None

    def _key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_size_request(392, -1)
        root.get_style_context().add_class("bt-popup")
        self.anim_widget = ronan_common.setup_popup_anim(root)
        self.add(self.anim_widget)

        # 1. Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        t_lbl = Gtk.Label(label="󰂯  Bluetooth", xalign=0)
        t_lbl.get_style_context().add_class("bt-title")
        self.sub_lbl = Gtk.Label(label="Checking adapter...", xalign=0)
        self.sub_lbl.get_style_context().add_class("bt-subtitle")
        title_col.pack_start(t_lbl, False, False, 0)
        title_col.pack_start(self.sub_lbl, False, False, 0)
        hdr.pack_start(title_col, True, True, 0)

        self.scan_btn = Gtk.Button(label="󰑐")
        self.scan_btn.set_tooltip_text("Scan perangkat Bluetooth (10 detik)")
        self.scan_btn.set_valign(Gtk.Align.CENTER)
        self.scan_btn.get_style_context().add_class("circle-btn")
        self.scan_btn.connect("clicked", lambda *_: self._start_scan())
        hdr.pack_start(self.scan_btn, False, False, 0)

        self.power_sw = Gtk.Switch()
        self.power_sw.set_valign(Gtk.Align.CENTER)
        self.power_sw.get_style_context().add_class("bt-switch")
        self.power_sw.connect("notify::active", self._on_power_toggled)
        hdr.pack_start(self.power_sw, False, False, 0)

        cls_btn = Gtk.Button(label="✕")
        cls_btn.set_tooltip_text("Close")
        cls_btn.set_valign(Gtk.Align.CENTER)
        cls_btn.get_style_context().add_class("circle-btn")
        cls_btn.connect("clicked", lambda *_: self._on_close())
        hdr.pack_start(cls_btn, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # 2. Status Banner
        self.status_lbl = Gtk.Label(label="", xalign=0)
        self.status_lbl.set_line_wrap(True)
        self.status_lbl.get_style_context().add_class("status-banner")
        self.status_lbl.set_no_show_all(True)
        root.pack_start(self.status_lbl, False, False, 0)

        # 3. Scrollable Device Container
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_max_content_height(460)
        self.scroll.set_propagate_natural_height(True)
        self.content_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.scroll.add(self.content_box)
        root.pack_start(self.scroll, True, True, 0)

    def _set_status(self, msg, kind="info", auto_clear_ms=0):
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None
        if not msg:
            self.status_lbl.hide()
            return
        ctx = self.status_lbl.get_style_context()
        ctx.remove_class("status-ok")
        ctx.remove_class("status-err")
        if kind == "ok":
            ctx.add_class("status-ok")
        elif kind == "err":
            ctx.add_class("status-err")
        self.status_lbl.set_text(msg)
        self.status_lbl.show()
        if auto_clear_ms > 0:
            self._status_timer = GLib.timeout_add(auto_clear_ms, self._clear_status_cb)

    def _clear_status_cb(self):
        self._status_timer = None
        if self._alive:
            self.status_lbl.hide()
        return False

    def _refresh_async(self):
        def worker():
            st = probe_bt_state()
            GLib.idle_add(self._apply_state, st)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _apply_state(self, st):
        global _LAST_BT_STATE
        _LAST_BT_STATE = st
        if not self._alive:
            return False
        self._state = st
        self._updating = True
        self.power_sw.set_sensitive(st["available"])
        self.power_sw.set_active(st["powered"])
        self.scan_btn.set_sensitive(st["available"] and st["powered"] and not self._scanning)
        self._updating = False
        self._render_state()
        return False

    def _render_state(self):
        for child in self.content_box.get_children():
            self.content_box.remove(child)

        st = self._state
        if not st["available"]:
            self.sub_lbl.set_text("No Bluetooth adapter detected")
            lbl = Gtk.Label(label="Controller Bluetooth tidak ditemukan")
            lbl.get_style_context().add_class("bt-empty")
            self.content_box.pack_start(lbl, False, False, 0)
            self.content_box.show_all()
            self.resize(1, 1)
            return

        if not st["powered"]:
            self.sub_lbl.set_text("Bluetooth is turned off")
            lbl = Gtk.Label(label="Nyalakan toggle di kanan atas untuk memindai perangkat")
            lbl.get_style_context().add_class("bt-empty")
            self.content_box.pack_start(lbl, False, False, 0)
            self.content_box.show_all()
            self.resize(1, 1)
            return

        devices = st["devices"]
        connected = [d for d in devices if d["connected"]]
        paired = [d for d in devices if not d["connected"] and d["paired"]]
        available = [d for d in devices if not d["connected"] and not d["paired"]]

        scan_note = " · Scanning..." if self._scanning or st["discovering"] else ""
        if connected:
            self.sub_lbl.set_text(f"{len(connected)} connected{scan_note}")
        else:
            self.sub_lbl.set_text(f"{len(paired)} paired · {len(available)} nearby{scan_note}")

        if connected:
            for dev in connected:
                self.content_box.pack_start(self._build_hero_card(dev), False, False, 0)

        if paired:
            self._add_section_header("PAIRED DEVICES", len(paired))
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            for dev in paired:
                box.pack_start(self._build_device_row(dev, is_paired=True), False, False, 0)
            self.content_box.pack_start(box, False, False, 0)

        self._add_section_header("AVAILABLE DEVICES", len(available))
        if available:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            for dev in available:
                box.pack_start(self._build_device_row(dev, is_paired=False), False, False, 0)
            self.content_box.pack_start(box, False, False, 0)
        else:
            hint = "Scanning perangkat sekitar..." if self._scanning else "Klik tombol 󰑐 Scan di kanan atas untuk mencari perangkat baru"
            lbl = Gtk.Label(label=hint, xalign=0)
            lbl.get_style_context().add_class("bt-empty")
            self.content_box.pack_start(lbl, False, False, 0)

        self.content_box.show_all()
        self.resize(1, 1)

    def _add_section_header(self, title, count):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        lbl = Gtk.Label(label=title, xalign=0)
        lbl.get_style_context().add_class("bt-section")
        row.pack_start(lbl, False, False, 0)
        badge = Gtk.Label(label=str(count))
        badge.get_style_context().add_class("bt-count-badge")
        row.pack_start(badge, False, False, 0)
        self.content_box.pack_start(row, False, False, 0)

    def _build_hero_card(self, dev):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        card.get_style_context().add_class("hero-card")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ico = Gtk.Label(label=dev["glyph"])
        ico.get_style_context().add_class("hero-icon")
        top.pack_start(ico, False, False, 0)

        name_lbl = Gtk.Label(label=dev["name"], xalign=0)
        name_lbl.get_style_context().add_class("hero-name")
        name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        top.pack_start(name_lbl, True, True, 0)

        if dev.get("battery") is not None:
            bat_pill = Gtk.Label(label=f"󰥈 {dev['battery']}%")
            bat_pill.get_style_context().add_class("bat-pill")
            bat_pill.set_valign(Gtk.Align.CENTER)
            top.pack_start(bat_pill, False, False, 0)

        conn_pill = Gtk.Label(label="Connected")
        conn_pill.get_style_context().add_class("connected-pill")
        conn_pill.set_valign(Gtk.Align.CENTER)
        top.pack_start(conn_pill, False, False, 0)
        card.pack_start(top, False, False, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        mac_lbl = Gtk.Label(label=dev["mac"], xalign=0)
        mac_lbl.get_style_context().add_class("dev-meta")
        actions.pack_start(mac_lbl, True, True, 0)

        fgt_btn = Gtk.Button(label="󰆴 Forget")
        fgt_btn.set_tooltip_text("Hapus pairing perangkat ini")
        fgt_btn.get_style_context().add_class("action-pill")
        fgt_btn.get_style_context().add_class("danger")
        fgt_btn.connect("clicked", lambda *_, d=dev: self._run_dev_action("remove", d))
        actions.pack_end(fgt_btn, False, False, 0)

        disc_btn = Gtk.Button(label="󰂲 Disconnect")
        disc_btn.get_style_context().add_class("action-pill")
        disc_btn.get_style_context().add_class("danger")
        disc_btn.connect("clicked", lambda *_, d=dev: self._run_dev_action("disconnect", d))
        actions.pack_end(disc_btn, False, False, 0)
        card.pack_start(actions, False, False, 0)
        return card

    def _build_device_row(self, dev, is_paired):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        row.get_style_context().add_class("dev-row")

        ico = Gtk.Label(label=dev["glyph"])
        ico.get_style_context().add_class("dev-icon")
        ico.set_size_request(22, -1)
        row.pack_start(ico, False, False, 0)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        name_lbl = Gtk.Label(label=dev["name"], xalign=0)
        name_lbl.get_style_context().add_class("dev-name")
        name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        col.pack_start(name_lbl, False, False, 0)

        meta_parts = [dev["mac"]]
        if is_paired:
            meta_parts.append("Paired")
        if dev.get("battery") is not None:
            meta_parts.append(f"Bat {dev['battery']}%")
        meta_lbl = Gtk.Label(label=" · ".join(meta_parts), xalign=0)
        meta_lbl.get_style_context().add_class("dev-meta")
        meta_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        col.pack_start(meta_lbl, False, False, 0)
        row.pack_start(col, True, True, 0)

        if is_paired:
            fgt_btn = Gtk.Button(label="󰆴")
            fgt_btn.get_style_context().add_class("mini-icon-btn")
            fgt_btn.set_valign(Gtk.Align.CENTER)
            fgt_btn.set_tooltip_text("Lupakan perangkat (Remove)")
            fgt_btn.connect("clicked", lambda *_, d=dev: self._run_dev_action("remove", d))
            row.pack_start(fgt_btn, False, False, 0)

            conn_btn = Gtk.Button(label="Connect")
            conn_btn.get_style_context().add_class("dev-connect-btn")
            conn_btn.set_valign(Gtk.Align.CENTER)
            conn_btn.connect("clicked", lambda *_, d=dev: self._run_dev_action("connect", d))
            row.pack_start(conn_btn, False, False, 0)
        else:
            pair_btn = Gtk.Button(label="Pair & Connect")
            pair_btn.get_style_context().add_class("dev-connect-btn")
            pair_btn.set_valign(Gtk.Align.CENTER)
            pair_btn.connect("clicked", lambda *_, d=dev: self._run_dev_action("pair_connect", d))
            row.pack_start(pair_btn, False, False, 0)
        return row

    def _on_power_toggled(self, sw, _pspec):
        if self._updating:
            return
        on = sw.get_active()
        self._set_status("Turning Bluetooth " + ("on..." if on else "off..."))

        def worker():
            subprocess.run(["bluetoothctl", "power", "on" if on else "off"], text=True, capture_output=True, timeout=5.0)
            st = probe_bt_state()
            GLib.idle_add(self._after_action, st, "Bluetooth " + ("aktif" if on else "nonaktif"), True)

        threading.Thread(target=worker, daemon=True).start()

    def _start_scan(self):
        if self._scanning or not self._state.get("powered"):
            return
        self._scanning = True
        self.scan_btn.set_sensitive(False)
        self._set_status("Memindai perangkat Bluetooth sekitar (10s)...")
        self._render_state()

        def worker():
            proc = None
            try:
                proc = subprocess.Popen(
                    ["bluetoothctl", "--timeout", "10", "scan", "on"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                for _ in range(5):
                    if not self._alive:
                        break
                    proc.poll()
                    GLib.idle_add(self._apply_state, probe_bt_state())
                    if proc.returncode is not None:
                        break
                    threading.Event().wait(2.0)
                if proc is not None and proc.poll() is None:
                    proc.wait(timeout=4)
            except (OSError, subprocess.SubprocessError):
                pass
            finally:
                if proc is not None and proc.poll() is None:
                    try:
                        proc.terminate()
                    except Exception:
                        pass

            def finish():
                if not self._alive:
                    return False
                self._scanning = False
                st = probe_bt_state()
                self._after_action(st, "Pemindaian selesai", True)
                return False

            GLib.idle_add(finish)

        threading.Thread(target=worker, daemon=True).start()

    def _run_dev_action(self, action, dev):
        mac = dev["mac"]
        name = dev["name"]
        label_map = {
            "connect": f"Menghubungkan ke {name}...",
            "disconnect": f"Memutus {name}...",
            "remove": f"Melupakan {name}...",
            "pair_connect": f"Pairing & menghubungkan {name}...",
        }
        self._set_status(label_map.get(action, "Memproses..."))

        def worker():
            ok = False
            err_msg = ""
            if action == "connect":
                res = subprocess.run(["bluetoothctl", "connect", mac], text=True, capture_output=True, timeout=15.0)
                ok = res.returncode == 0
                err_msg = (res.stderr or res.stdout).strip()
            elif action == "disconnect":
                res = subprocess.run(["bluetoothctl", "disconnect", mac], text=True, capture_output=True, timeout=10.0)
                ok = res.returncode == 0
                err_msg = (res.stderr or res.stdout).strip()
            elif action == "remove":
                res = subprocess.run(["bluetoothctl", "remove", mac], text=True, capture_output=True, timeout=10.0)
                ok = res.returncode == 0
                err_msg = (res.stderr or res.stdout).strip()
            elif action == "pair_connect":
                subprocess.run(["bluetoothctl", "trust", mac], text=True, capture_output=True, timeout=6.0)
                res_p = subprocess.run(["bluetoothctl", "pair", mac], text=True, capture_output=True, timeout=15.0)
                res_c = subprocess.run(["bluetoothctl", "connect", mac], text=True, capture_output=True, timeout=15.0)
                ok = res_c.returncode == 0
                err_msg = (res_c.stderr or res_c.stdout or res_p.stderr or res_p.stdout).strip()

            st = probe_bt_state()
            done_msg = {
                "connect": f"Terhubung ke {name}",
                "disconnect": f"Terputus dari {name}",
                "remove": f"Perangkat {name} dilupakan",
                "pair_connect": f"Terhubung ke {name}",
            }.get(action, "Selesai")
            GLib.idle_add(self._after_action, st, done_msg if ok else (err_msg or f"Gagal memproses {name}"), ok)

        threading.Thread(target=worker, daemon=True).start()

    def _after_action(self, st, msg, ok):
        if not self._alive:
            return False
        self._set_status(msg, kind="ok" if ok else "err", auto_clear_ms=2800 if ok else 4500)
        self._apply_state(st)
        return False


def main():
    lock = ronan_common.acquire_popup_lock("bluetooth-popup")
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
                windows["popup"], windows["popup"].anim_widget, destroy_all, 110
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    popup = BluetoothPopup(close_all)
    windows["backdrop"] = backdrop
    windows["popup"] = popup
    popup.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(popup, popup.anim_widget, 130)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

