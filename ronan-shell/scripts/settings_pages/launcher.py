#!/usr/bin/python3
"""Modular Settings Page: Launchers, Fly-Pie radial menu, and environment integrations."""
import os

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

import ronan_common
import shell_config
from . import ui_helpers

LAUNCHERS = (
    ("Kali Tools Menu", "Hierarchical 01-15 Kali Linux pentest app & CLI menu", "kali-launcher.py", "Open Kali"),
    ("Fly-Pie Settings", "Configure radial categories, branching rings, and shortcuts", "fly-pie-settings.py", "Open Editor"),
    ("Full App Grid", "Visual full-screen launcher grid across installed apps", "app-grid.py", "Open Grid"),
    ("Cyber Launcher", "Quick-launch command & application palette", "cyber-launcher.py", "Open Palette"),
    ("Distrobox Apps", "Launch isolated apps across Ubuntu, BlueTeam, and OpenSUSE", "db-launcher.py", "Open DB"),
    ("Nix Apps", "Browse and run software installed in your Nix profile", "nix-launcher.py", "Open Nix"),
    ("FreeBSD VM Apps", "Browse and launch X11 GUI apps from bsdctl FreeBSD VM", "bsd-launcher.py", "Open BSD"),
)


class LauncherPage:
    def __init__(self, app):
        self.app = app
        self._bar_switches = {}
        self.widget = self._build()

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()
        bar = self.app.cfg.setdefault("bar", {})

        g1, c1 = ui_helpers.make_group("Bar Launcher Integrations")
        items = (
            ("show_db_apps", "Distrobox Bar Pill", "Show multi-distro icon badges on top bar"),
            ("show_nix_apps", "Nix Bar Pill", "Show Nix applications launcher on top bar"),
            ("show_bsd_apps", "FreeBSD Bar Pill", "Show bsdctl FreeBSD VM launcher on top bar"),
            ("show_kali_apps", "Kali Linux Bar Pill", "Show standalone Kali Linux pentest tools pill on top bar"),
        )
        for idx, (k, ttl, desc) in enumerate(items):
            ctrl = ui_helpers.make_switch(self.app, bar.get(k, True), lambda act, key=k: self._on_bar_toggle(key, act))
            self._bar_switches[k] = ctrl
            ui_helpers.add_row(c1, ttl, ctrl, desc, last=(idx == len(items) - 1))
        vbox.pack_start(g1, False, False, 0)

        g2, c2 = ui_helpers.make_group("Interactive Menus & Fly-Pie")
        available = [(t, d, sc, b) for t, d, sc, b in LAUNCHERS if os.path.isfile(os.path.join(shell_config.SCRIPTS_DIR, sc))]
        for idx, (ttl, desc, script, btn_lbl) in enumerate(available):
            btn = ui_helpers.make_action_btn(
                btn_lbl,
                lambda sc=script: self._launch_tool(sc),
                primary=(script == "fly-pie-settings.py"),
            )
            ui_helpers.add_row(c2, ttl, btn, desc, last=(idx == len(available) - 1))
        vbox.pack_start(g2, False, False, 0)
        return sw

    def _on_bar_toggle(self, key, active):
        self.app.cfg.setdefault("bar", {})[key] = bool(active)
        self.app._save()
        shell_config.apply_bar_settings(self.app.cfg)
        self.app._flash_status("Launcher bar modules updated")

    def _launch_tool(self, script_name):
        script_path = os.path.join(shell_config.SCRIPTS_DIR, script_name)
        if script_name != "fly-pie-settings.py":
            self.app._on_close()
        ronan_common.launch_detached(["/usr/bin/python3", script_path])

    def on_enter(self):
        bar = self.app.cfg.get("bar", {})
        self.app._updating = True
        try:
            for k, sw in self._bar_switches.items():
                sw.set_active(bool(bar.get(k, True)))
        finally:
            self.app._updating = False

    def on_leave(self):
        pass

    def header_actions(self, box):
        pass


def create_page(app):
    return {
        "key": "launcher",
        "title": "Launcher & Fly-Pie",
        "nav_label": "Launchers",
        "icon": "󰀻",
        "category": "Shell Layout",
        "subtitle": "Configure Fly-Pie radial menu, app grids, and Nix/Distrobox/BSD bar pills",
        "keywords": ["launcher", "fly-pie", "pie", "wofi", "app-grid", "menu", "distrobox", "nix", "bsd"],
        "controller": LauncherPage(app),
    }

