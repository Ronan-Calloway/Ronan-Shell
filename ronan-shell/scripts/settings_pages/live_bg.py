#!/usr/bin/python3
"""Modular Settings Page: GPU Live Wallpaper (ronan-live-bg) & Smart Auto-Pause monitor."""
import json
import os
import socket
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk

import ronan_common
from . import ui_helpers


def _query_live_bg_status():
    sock = os.path.join(ronan_common.RUNTIME_DIR, "daemon.sock")
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(0.8)
        s.connect(sock)
        s.sendall(b"status\n")
        raw = s.recv(4096).decode("utf-8", errors="replace").strip()
        s.close()
        if raw.startswith("ok "):
            return json.loads(raw[3:]).get("live_wallpaper")
    except Exception:
        pass
    return None


def _proc_stats(pattern):
    try:
        out = subprocess.check_output(["pgrep", "-f", pattern], text=True, stderr=subprocess.DEVNULL).strip()
        pid = out.splitlines()[0].strip()
        stat = subprocess.check_output(["ps", "-o", "%cpu=,rss=", "-p", pid], text=True, stderr=subprocess.DEVNULL).strip()
        parts = stat.split()
        cpu = float(parts[0])
        rss_mb = int(parts[1]) / 1024.0
        return pid, f"{cpu:.1f}% CPU / {rss_mb:.1f} MiB"
    except Exception:
        return None, "Stopped"


class LiveBgPage:
    def __init__(self, app):
        self.app = app
        self._poll_id = None
        self.state_badge = None
        self.reason_lbl = None
        self.live_stat_lbl = None
        self.sway_stat_lbl = None
        self.widget = self._build()

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()
        enabled = bool(self.app.cfg.get("appearance", {}).get("live_wallpaper", True))

        g1, c1 = ui_helpers.make_group("Native Wayland-EGL Shader Overlay")
        ui_helpers.add_row(
            c1,
            "Enable Live Wallpaper",
            ui_helpers.make_switch(self.app, enabled, self._on_toggle_live),
            "Runs GLES3 particles/aurora over Moonlit Cyber-HUD wallpaper",
        )
        self.state_badge = ui_helpers.make_badge("Checking...", "neutral")
        ui_helpers.add_row(c1, "Renderer State", self.state_badge, "Auto-pauses when occluded by large windows, locked, or low battery")

        self.reason_lbl = Gtk.Label(label="...", xalign=1)
        self.reason_lbl.get_style_context().add_class("rs-val-readout")
        ui_helpers.add_row(c1, "Auto-Pause Reason / Workspace", self.reason_lbl, "Evaluated live via Niri IPC", last=True)
        vbox.pack_start(g1, False, False, 0)

        g2, c2 = ui_helpers.make_group("Live Resource Footprint")
        self.live_stat_lbl = Gtk.Label(label="...", xalign=1)
        self.live_stat_lbl.get_style_context().add_class("rs-val-readout")
        ui_helpers.add_row(c2, "ronan-live-bg (GLES3)", self.live_stat_lbl, "Native C Wayland surface on BOTTOM layer")

        self.sway_stat_lbl = Gtk.Label(label="...", xalign=1)
        self.sway_stat_lbl.get_style_context().add_class("rs-val-readout")
        ui_helpers.add_row(c2, "swaybg (Backdrop)", self.sway_stat_lbl, "Base static image on BACKGROUND layer", last=True)
        vbox.pack_start(g2, False, False, 0)

        g3, c3 = ui_helpers.make_group("Actions")
        act_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        act_row.pack_start(ui_helpers.make_action_btn("󰑐  Restart Renderer", self._restart_renderer, primary=True), False, False, 0)
        act_row.pack_start(ui_helpers.make_action_btn("󰸉  Choose Wallpaper", lambda: self.app._switch_tab("wallpaper")), False, False, 0)
        ui_helpers.add_row(c3, "Live Controls", act_row, "Reload shader or open wallpaper gallery", last=True)
        vbox.pack_start(g3, False, False, 0)

        self.widget = sw
        self.widget.connect("destroy", lambda *_: self.on_leave())
        return sw

    def _on_toggle_live(self, active):
        self.app.cfg.setdefault("appearance", {})["live_wallpaper"] = bool(active)
        self.app._save()
        ronan_common.send_daemon_cmd("reload-theme")
        self._refresh_status()
        self.app._flash_status("Live wallpaper enabled" if active else "Live wallpaper paused/disabled")

    def _restart_renderer(self):
        subprocess.run(["pkill", "-x", "ronan-live-bg"], stderr=subprocess.DEVNULL)
        ronan_common.send_daemon_cmd("reload-theme")
        GLib.timeout_add(450, lambda: (self._refresh_status(), False)[1])
        self.app._flash_status("Live renderer restarted")

    def _refresh_status(self):
        st = _query_live_bg_status()
        if st is None:
            self.state_badge.set_text("Daemon Offline")
            self.reason_lbl.set_text("N/A")
        else:
            ctx = self.state_badge.get_style_context()
            ctx.remove_class("rs-badge-ok")
            ctx.remove_class("rs-badge-warn")
            if not st.get("enabled"):
                self.state_badge.set_text("Inactive / Disabled")
                ctx.add_class("rs-badge-warn")
            elif st.get("paused"):
                self.state_badge.set_text("Auto-Paused")
                ctx.add_class("rs-badge-warn")
            else:
                self.state_badge.set_text("Active Rendering")
                ctx.add_class("rs-badge-ok")
            self.reason_lbl.set_text(f"{st.get('reason', '?')} (WS {st.get('workspace_id', '?')})")

        _, live_str = _proc_stats(r"/ronan-live-bg$")
        _, sway_str = _proc_stats(r"^swaybg ")
        self.live_stat_lbl.set_text(live_str)
        self.sway_stat_lbl.set_text(sway_str)
        return True

    def on_enter(self):
        self._refresh_status()
        if self._poll_id is None:
            self._poll_id = GLib.timeout_add(2000, self._poll_tick)

    def _poll_tick(self):
        if not getattr(self.app, "_alive", False):
            self._poll_id = None
            return False
        self._refresh_status()
        return True

    def on_leave(self):
        if self._poll_id is not None:
            GLib.source_remove(self._poll_id)
            self._poll_id = None

    def header_actions(self, box):
        box.pack_start(ui_helpers.make_action_btn("󰑐  Refresh", self._refresh_status), False, False, 0)


def create_page(app):
    return {
        "key": "live_bg",
        "title": "Live Wallpaper",
        "nav_label": "Live Wallpaper",
        "icon": "󰐌",
        "category": "Appearance",
        "subtitle": "Control native GLES3 shader backdrop effects and Smart Auto-Pause telemetry",
        "keywords": ["live", "wallpaper", "shader", "particles", "gpu", "auto-pause", "animation"],
        "controller": LiveBgPage(app),
    }

