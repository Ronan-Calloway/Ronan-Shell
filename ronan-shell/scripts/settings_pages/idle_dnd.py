#!/usr/bin/python3
"""Modular Settings Page: Swayidle screen/lock timers & live Do Not Disturb."""
import os
import signal
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

import ronan_common
import shell_config
from . import ui_helpers

DND_STATE_FILE = os.path.join(ronan_common.RUNTIME_DIR, "dnd.state")


def _read_dnd():
    if os.path.isfile(DND_STATE_FILE):
        try:
            with open(DND_STATE_FILE, "r", encoding="utf-8") as fh:
                return fh.read().strip() in ("1", "true", "on")
        except OSError:
            pass
    return False


def _write_dnd(on):
    os.makedirs(ronan_common.RUNTIME_DIR, exist_ok=True)
    with open(DND_STATE_FILE, "w", encoding="utf-8") as fh:
        fh.write("1\n" if on else "0\n")
    if not ronan_common.send_daemon_cmd("notify-dnd"):
        pid_file = os.path.join(ronan_common.RUNTIME_DIR, "notify.pid")
        if os.path.isfile(pid_file):
            try:
                with open(pid_file, "r", encoding="utf-8") as fh:
                    os.kill(int(fh.read().strip()), signal.SIGUSR1)
            except Exception:
                pass


class IdleDndPage:
    def __init__(self, app):
        self.app = app
        self.dnd_switch = None
        self.dnd_badge = None
        self.widget = self._build()

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()
        idle = self.app.cfg.setdefault("idle", {})
        lock_sec = int(idle.get("lock_timeout", 300))
        dpms_sec = int(idle.get("dpms_timeout", 600))
        before_sleep = bool(idle.get("lock_before_sleep", True))

        g1, c1 = ui_helpers.make_group("Idle & Screen Lock Timers (swayidle)")
        ui_helpers.add_row(
            c1,
            "Auto-Lock Timeout",
            ui_helpers.make_segmented(
                ((120, "2m"), (300, "5m"), (600, "10m"), (900, "15m"), (1800, "30m")),
                lock_sec,
                self._on_lock_timeout,
            ),
            "Triggers hyprlock automatically when idle",
        )
        ui_helpers.add_row(
            c1,
            "Monitor Power-Off Timeout",
            ui_helpers.make_segmented(
                ((300, "5m"), (600, "10m"), (900, "15m"), (1800, "30m"), (3600, "60m")),
                dpms_sec,
                self._on_dpms_timeout,
            ),
            "Turns off display panels via Niri DPMS after idle",
        )
        ui_helpers.add_row(
            c1,
            "Lock Before System Sleep",
            ui_helpers.make_switch(self.app, before_sleep, self._on_before_sleep),
            "Secures session automatically prior to suspend",
            last=True,
        )
        vbox.pack_start(g1, False, False, 0)

        dnd_on = _read_dnd()
        g2, c2 = ui_helpers.make_group("Notifications & Focus")
        self.dnd_badge = ui_helpers.make_badge("Silent (DND Active)" if dnd_on else "Normal", "warn" if dnd_on else "ok")
        ui_helpers.add_row(c2, "Notification Status", self.dnd_badge, "Synced live with ronan-notify & Quick Settings")
        self.dnd_switch = ui_helpers.make_switch(self.app, dnd_on, self._on_dnd)
        ui_helpers.add_row(
            c2,
            "Do Not Disturb",
            self.dnd_switch,
            "Suppresses incoming desktop popup notifications (including ZapFast)",
            last=True,
        )
        vbox.pack_start(g2, False, False, 0)

        g3, c3 = ui_helpers.make_group("Quick Actions")
        act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        act.pack_start(
            ui_helpers.make_action_btn("󰌾  Lock Screen Now", self._lock_now, primary=True),
            False,
            False,
            0,
        )
        act.pack_start(
            ui_helpers.make_action_btn("󰍹  Turn Off Monitors", self._dpms_off),
            False,
            False,
            0,
        )
        ui_helpers.add_row(c3, "Session & Display", act, "Immediate screen lock or DPMS sleep", last=True)
        vbox.pack_start(g3, False, False, 0)
        return sw

    def _apply_idle(self, msg):
        self.app._save()
        ok = shell_config.apply_idle_settings(self.app.cfg)
        self.app._flash_status(msg if ok else "Saved (swayidle not installed)")

    def _on_lock_timeout(self, val):
        self.app.cfg.setdefault("idle", {})["lock_timeout"] = int(val)
        self._apply_idle(f"Auto-lock: {int(val) // 60}m")

    def _on_dpms_timeout(self, val):
        self.app.cfg.setdefault("idle", {})["dpms_timeout"] = int(val)
        self._apply_idle(f"Screen-off: {int(val) // 60}m")

    def _on_before_sleep(self, active):
        self.app.cfg.setdefault("idle", {})["lock_before_sleep"] = bool(active)
        self._apply_idle("Lock before sleep updated")

    def _on_dnd(self, active):
        _write_dnd(bool(active))
        ctx = self.dnd_badge.get_style_context()
        ctx.remove_class("rs-badge-ok")
        ctx.remove_class("rs-badge-warn")
        self.dnd_badge.set_text("Silent (DND Active)" if active else "Normal")
        ctx.add_class("rs-badge-warn" if active else "rs-badge-ok")
        self.app._flash_status("Do Not Disturb ON" if active else "Do Not Disturb OFF")

    def _lock_now(self):
        lock_sh = os.path.join(shell_config.SCRIPTS_DIR, "lockscreen.sh")
        self.app._on_close()
        ronan_common.launch_detached([lock_sh])

    def _dpms_off(self):
        subprocess.Popen(["niri", "msg", "action", "power-off-monitors"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.app._flash_status("Monitors powered off")

    def on_enter(self):
        dnd_on = _read_dnd()
        self.app._updating = True
        try:
            self.dnd_switch.set_active(dnd_on)
            ctx = self.dnd_badge.get_style_context()
            ctx.remove_class("rs-badge-ok")
            ctx.remove_class("rs-badge-warn")
            self.dnd_badge.set_text("Silent (DND Active)" if dnd_on else "Normal")
            ctx.add_class("rs-badge-warn" if dnd_on else "rs-badge-ok")
        finally:
            self.app._updating = False

    def on_leave(self):
        pass

    def header_actions(self, box):
        pass


def create_page(app):
    return {
        "key": "idle_dnd",
        "title": "Idle, Lock & DND",
        "nav_label": "Idle & DND",
        "icon": "󰒲",
        "category": "Compositor & System",
        "subtitle": "Configure auto-lock, display power-off timers, and Do Not Disturb",
        "keywords": ["idle", "lock", "lockscreen", "sleep", "dpms", "swayidle", "dnd", "notifications", "do not disturb"],
        "controller": IdleDndPage(app),
    }

