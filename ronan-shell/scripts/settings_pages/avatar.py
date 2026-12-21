#!/usr/bin/python3
"""Modular Settings Page: User Avatar & PlasmaLogin Format (Portrait / Square)."""
import os

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GdkPixbuf, Gtk

import avatar_manager
from . import ui_helpers

FORMAT_OPTIONS = (
    ("portrait", "Portrait 70:88 (PlasmaLogin)"),
    ("square", "Square 1:1 (Standard)"),
)

ANCHOR_OPTIONS = (
    ("top", "Top (Keep Head/Ears)"),
    ("center", "Center"),
    ("bottom", "Bottom"),
)


class AvatarPage:
    def __init__(self, app):
        self.app = app
        self._fmt_combo = None
        self._anchor_combo = None
        self._path_lbl = None
        self._preview_img = None
        self._status_lbl = None
        self.widget = self._build()

    def _avatar_cfg(self):
        return self.app.cfg.setdefault("avatar", {
            "source_path": os.path.expanduser("~/.face"),
            "format": "portrait",
            "anchor": "top",
        })

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()
        cfg = self._avatar_cfg()

        g1, c1 = ui_helpers.make_group("Profile Avatar & PlasmaLogin")

        preview_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=16)
        preview_box.set_margin_bottom(8)
        self._preview_img = Gtk.Image()
        preview_box.pack_start(self._preview_img, False, False, 0)

        info_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info_box.set_valign(Gtk.Align.CENTER)
        self._path_lbl = Gtk.Label(xalign=0)
        self._path_lbl.set_line_wrap(True)
        self._status_lbl = Gtk.Label(xalign=0)
        self._status_lbl.get_style_context().add_class("dim-label")
        info_box.pack_start(self._path_lbl, False, False, 0)
        info_box.pack_start(self._status_lbl, False, False, 0)
        preview_box.pack_start(info_box, True, True, 0)
        c1.pack_start(preview_box, False, False, 0)

        choose_btn = ui_helpers.make_action_btn("Choose Image...", lambda: self._choose_image())
        ui_helpers.add_row(c1, "Source Image", choose_btn, "Pick a portrait or square photo to use as avatar")

        self._fmt_combo = Gtk.ComboBoxText()
        for key, label in FORMAT_OPTIONS:
            self._fmt_combo.append(key, label)
        self._fmt_combo.set_active_id(cfg.get("format", "portrait"))
        self._fmt_combo.connect("changed", self._on_option_changed)
        ui_helpers.add_row(
            c1,
            "Aspect Format",
            self._fmt_combo,
            "Portrait 70:88 matches PlasmaLogin's arch frame without side-cropping",
        )

        self._anchor_combo = Gtk.ComboBoxText()
        for key, label in ANCHOR_OPTIONS:
            self._anchor_combo.append(key, label)
        self._anchor_combo.set_active_id(cfg.get("anchor", "top"))
        self._anchor_combo.connect("changed", self._on_option_changed)
        ui_helpers.add_row(c1, "Crop Anchor", self._anchor_combo, "Framing anchor when cropping to target ratio")

        apply_btn = ui_helpers.make_action_btn("Apply to ~/.face & PlasmaLogin", lambda: self._apply(), primary=True)
        ui_helpers.add_row(
            c1,
            "Sync Avatar",
            apply_btn,
            "Updates ~/.face and /var/lib/AccountsService/icons (prompts pkexec)",
            last=True,
        )
        vbox.pack_start(g1, False, False, 0)
        self._refresh_preview()
        return sw

    def _on_option_changed(self, _widget):
        if getattr(self.app, "_updating", False):
            return
        cfg = self._avatar_cfg()
        cfg["format"] = self._fmt_combo.get_active_id() or "portrait"
        cfg["anchor"] = self._anchor_combo.get_active_id() or "top"
        self.app._save()

    def _choose_image(self):
        dlg = Gtk.FileChooserDialog(
            title="Select Avatar Image",
            parent=self.app,
            action=Gtk.FileChooserAction.OPEN,
        )
        dlg.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        flt = Gtk.FileFilter()
        flt.set_name("Images (PNG, JPG, WebP)")
        for pat in ("*.png", "*.jpg", "*.jpeg", "*.webp"):
            flt.add_pattern(pat)
        dlg.add_filter(flt)

        if dlg.run() == Gtk.ResponseType.OK:
            path = dlg.get_filename()
            self._avatar_cfg()["source_path"] = path
            self.app._save()
            self._refresh_preview()
        dlg.destroy()

    def _apply(self):
        cfg = self._avatar_cfg()
        src = cfg.get("source_path") or os.path.expanduser("~/.face")
        fmt = self._fmt_combo.get_active_id() or "portrait"
        anchor = self._anchor_combo.get_active_id() or "top"
        try:
            res = avatar_manager.apply_avatar(src, fmt=fmt, anchor=anchor, sync_system=True, use_pkexec=True)
            self._refresh_preview()
            if res["system_synced"]:
                self._status_lbl.set_text(f"Applied {res['size'][0]}x{res['size'][1]} ({fmt}) to ~/.face & PlasmaLogin")
                self.app._flash_status("Avatar updated for PlasmaLogin")
            else:
                self._status_lbl.set_text(f"~/.face updated; system sync skipped: {res['system_message']}")
                self.app._flash_status("Updated ~/.face (system sync cancelled)")
        except Exception as exc:
            self._status_lbl.set_text(f"Error: {exc}")
            self.app._flash_status(f"Avatar error: {exc}")

    def _refresh_preview(self):
        cfg = self._avatar_cfg()
        src = cfg.get("source_path") or os.path.expanduser("~/.face")
        self._path_lbl.set_text(f"Source: {src}")
        show_path = os.path.expanduser("~/.face") if not os.path.isfile(src) else src
        if os.path.isfile(show_path):
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(show_path, 96, 120, True)
                self._preview_img.set_from_pixbuf(pb)
            except Exception:
                self._preview_img.clear()

    def on_enter(self):
        cfg = self._avatar_cfg()
        self.app._updating = True
        try:
            self._fmt_combo.set_active_id(cfg.get("format", "portrait"))
            self._anchor_combo.set_active_id(cfg.get("anchor", "top"))
            self._refresh_preview()
        finally:
            self.app._updating = False

    def on_leave(self):
        pass

    def header_actions(self, box):
        pass


def create_page(app):
    return {
        "key": "avatar",
        "title": "Avatar & PlasmaLogin",
        "nav_label": "Avatar",
        "icon": "󰀄",
        "category": "Appearance",
        "subtitle": "Set Portrait (70:88) or Square (1:1) user avatar for Ronan Shell & PlasmaLogin",
        "keywords": ["avatar", "face", "portrait", "plasmalogin", "profile", "icon"],
        "controller": AvatarPage(app),
    }

