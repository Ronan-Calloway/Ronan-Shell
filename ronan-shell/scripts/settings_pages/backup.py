#!/usr/bin/python3
"""Modular Settings Page: Rollback snapshots, manual backups & shell diagnostics."""
import datetime
import glob
import os
import shutil
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

import ronan_common
import shell_config
from . import ui_helpers

WORKSPACE_ROOT = os.path.expanduser("~/Ronan-Shell-Workspace")
BACKUP_ROOTS = (
    ("Cursor", os.path.join(WORKSPACE_ROOT, "cursor-backups")),
    ("Theme / Shell", os.path.join(WORKSPACE_ROOT, "theme-backups")),
)


def _discover_rollbacks():
    items = []
    for kind, root in BACKUP_ROOTS:
        if not os.path.isdir(root):
            continue
        for pat in ("rollback*.sh", "*/rollback*.sh"):
            for path in sorted(glob.glob(os.path.join(root, pat))):
                if not os.path.isfile(path):
                    continue
                st = os.stat(path)
                dt = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                parent = os.path.basename(os.path.dirname(path))
                items.append((kind, f"{parent}/{os.path.basename(path)}", dt, path))
    return items


def _check_proc(pattern):
    res = subprocess.run(["pgrep", "-f", pattern], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return res.returncode == 0


def _check_systemd_service(unit):
    res = subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit])
    return res.returncode == 0


class BackupPage:
    def __init__(self, app):
        self.app = app
        self.diag_badges = {}
        self.rollback_card = None
        self.widget = self._build()

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()

        g1, c1 = ui_helpers.make_group("Live Service Diagnostics")
        services = (
            ("systemd", "ronan-shell.service", "User Systemd Service"),
            ("proc", r"/ronan-daemon\.py", "Ronan Shell Daemon"),
            ("proc", r"^waybar$", "Waybar Top Bar"),
            ("proc", r"^swaybg ", "Swaybg Static Backdrop"),
            ("proc", r"/ronan-live-bg$", "Live GLES3 Wallpaper"),
            ("proc", r"^swayidle ", "Swayidle Lock/DPMS Daemon"),
        )
        for idx, (kind, target, label) in enumerate(services):
            badge = ui_helpers.make_badge("Checking...", "neutral")
            self.diag_badges[(kind, target)] = badge
            ui_helpers.add_row(c1, label, badge, target, last=(idx == len(services) - 1))
        vbox.pack_start(g1, False, False, 0)

        g2, c2 = ui_helpers.make_group("Snapshots & Maintenance")
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        btn_row.pack_start(ui_helpers.make_action_btn("󰆓  Create Snapshot", self._create_snapshot, primary=True), False, False, 0)
        btn_row.pack_start(ui_helpers.make_action_btn("󰑐  Restart Shell Service", self._restart_service), False, False, 0)
        btn_row.pack_start(ui_helpers.make_action_btn("󰄬  Validate Niri", self._validate_niri), False, False, 0)
        ui_helpers.add_row(
            c2,
            "Quick Maintenance",
            btn_row,
            "Snapshot saves shell-settings.json, Niri & cursor configs to theme-backups/",
            last=True,
        )
        vbox.pack_start(g2, False, False, 0)

        g3, c3 = ui_helpers.make_group("Available Rollback Scripts")
        self.rollback_card = c3
        vbox.pack_start(g3, False, False, 0)

        return sw

    def _refresh_all(self):
        for (kind, target), badge in self.diag_badges.items():
            ok = _check_systemd_service(target) if kind == "systemd" else _check_proc(target)
            ctx = badge.get_style_context()
            ctx.remove_class("rs-badge-ok")
            ctx.remove_class("rs-badge-warn")
            badge.set_text("Running" if ok else "Stopped")
            ctx.add_class("rs-badge-ok" if ok else "rs-badge-warn")

        for ch in self.rollback_card.get_children():
            self.rollback_card.remove(ch)
        rollbacks = _discover_rollbacks()
        if not rollbacks:
            ui_helpers.add_row(self.rollback_card, "No rollback scripts found", Gtk.Label(label="—"), last=True)
        else:
            for idx, (kind, label, dt, path) in enumerate(rollbacks):
                btn = ui_helpers.make_action_btn("Rollback", lambda p=path, l=label: self._confirm_rollback(p, l), danger=True)
                ui_helpers.add_row(
                    self.rollback_card,
                    f"[{kind}] {label}",
                    btn,
                    f"Modified {dt} — {path}",
                    last=(idx == len(rollbacks) - 1),
                )
        self.rollback_card.show_all()

    def _confirm_rollback(self, script_path, label):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.set_size_request(440, -1)
        card.get_style_context().add_class("rs-modal")

        ttl = Gtk.Label(label="Confirm Rollback", xalign=0)
        ttl.get_style_context().add_class("rs-page-title")
        msg = Gtk.Label(label=f"Run rollback script `{label}`?\nThis will revert configuration files to that snapshot.", xalign=0)
        msg.set_line_wrap(True)
        msg.get_style_context().add_class("rs-row-desc")
        card.pack_start(ttl, False, False, 0)
        card.pack_start(msg, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = ui_helpers.make_action_btn("Cancel", lambda: self.app.modal_dimmer.hide())

        def run_rb():
            self.app.modal_dimmer.hide()
            res = subprocess.run(["/bin/sh", script_path], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            if res.returncode == 0:
                self.app.cfg = shell_config.load_settings()
                self.app._flash_status(f"Rolled back: {os.path.basename(script_path)}")
            else:
                err = (res.stderr or res.stdout or "Failed").strip()
                self.app._flash_status(f"Rollback error: {err[:42]}")

        confirm = ui_helpers.make_action_btn("Run Rollback", run_rb, danger=True)
        btns.pack_end(confirm, False, False, 0)
        btns.pack_end(cancel, False, False, 0)
        card.pack_start(btns, False, False, 0)
        self.app._show_modal(card)

    def _create_snapshot(self):
        stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
        dest = os.path.join(WORKSPACE_ROOT, "theme-backups", f"manual-snapshot-{stamp}")
        os.makedirs(dest, exist_ok=True)
        sources = (
            os.path.join(ronan_common.CONFIG_DIR, "shell-settings.json"),
            os.path.expanduser("~/.config/niri/config.kdl"),
            os.path.expanduser("~/.config/gtk-3.0/settings.ini"),
            os.path.expanduser("~/.config/gtk-4.0/settings.ini"),
            os.path.expanduser("~/.gtkrc-2.0"),
            os.path.expanduser("~/.config/kcminputrc"),
        )
        copied = 0
        for i, src in enumerate(sources):
            if os.path.isfile(src):
                base = os.path.basename(src)
                if base == "settings.ini":
                    base = "gtk3-settings.ini" if "gtk-3.0" in src else "gtk4-settings.ini"
                shutil.copy2(src, os.path.join(dest, base))
                copied += 1
        self.app._flash_status(f"Snapshot saved ({copied} files)")
        self._refresh_all()

    def _restart_service(self):
        subprocess.Popen(["systemctl", "--user", "restart", "ronan-shell.service"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.app._flash_status("Restarting ronan-shell.service...")

    def _validate_niri(self):
        res = subprocess.run(["niri", "validate"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        self.app._flash_status("Niri config valid!" if res.returncode == 0 else "Niri config INVALID!")

    def on_enter(self):
        self._refresh_all()

    def on_leave(self):
        pass

    def header_actions(self, box):
        box.pack_start(
            ui_helpers.make_action_btn("󰉋  Backups", lambda: ronan_common.launch_detached(["xdg-open", WORKSPACE_ROOT])),
            False,
            False,
            0,
        )
        box.pack_start(ui_helpers.make_action_btn("󰑐  Refresh", self._refresh_all), False, False, 0)


def create_page(app):
    return {
        "key": "backup",
        "title": "Backup & Recovery",
        "nav_label": "Backup & Diag",
        "icon": "󰁯",
        "category": "Recovery & Extensions",
        "subtitle": "Create config snapshots, trigger rollbacks, and inspect live daemon health",
        "keywords": ["backup", "rollback", "restore", "snapshot", "service", "diagnostics", "restart", "repair"],
        "controller": BackupPage(app),
    }

