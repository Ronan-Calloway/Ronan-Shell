#!/usr/bin/python3
"""Ronan Shell Fly-Pie Settings: modular editor for radial categories, OS apps, and custom actions."""
import os
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fly_pie_store
import ronan_common


CSS = b"""
window#ronan-fly-pie-settings {
  background-color: transparent;
}
.fp-win {
  background-color: rgba(32, 35, 36, 0.94);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.36);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
  border-radius: 24px;
  padding: 16px 18px 18px 18px;
}
.fp-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
  font-weight: bold;
}
.fp-sub {
  color: #bdae93;
  font-size: 11px;
}
.fp-sec {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
  letter-spacing: 0.8px;
}
.fp-pane {
  background-color: rgba(40, 40, 40, 0.64);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 18px;
  padding: 12px;
}
.fp-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.85);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  padding: 5px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: 600;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.fp-btn:hover {
  background-color: rgba(254, 128, 25, 0.24);
  border-color: #fe8019;
  color: #fabd2f;
}
.fp-btn.primary {
  background-color: #fe8019;
  color: #282828;
  border-color: #fe8019;
  font-weight: bold;
}
.fp-btn.primary:hover {
  background-color: #fabd2f;
  border-color: #fabd2f;
  color: #282828;
}
.fp-icon-btn {
  color: #bdae93;
  background-color: rgba(60, 56, 54, 0.72);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 99px;
  min-width: 23px;
  min-height: 23px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.fp-icon-btn:hover {
  background-color: rgba(254, 128, 25, 0.24);
  border-color: rgba(254, 128, 25, 0.45);
  color: #ebdbb2;
}
.fp-icon-btn.danger:hover {
  background-color: rgba(251, 73, 52, 0.24);
  border-color: rgba(251, 73, 52, 0.45);
  color: #fb4934;
}
.fp-cat-row {
  background-color: rgba(60, 56, 54, 0.48);
  border: 1px solid rgba(235, 219, 178, 0.08);
  border-radius: 13px;
  padding: 6px 8px;
}
.fp-cat-row.selected {
  background-color: rgba(254, 128, 25, 0.20);
  border-color: rgba(254, 128, 25, 0.65);
}
.fp-item-row {
  background-color: rgba(60, 56, 54, 0.44);
  border: 1px solid rgba(235, 219, 178, 0.08);
  border-radius: 13px;
  padding: 6px 9px;
}
.fp-item-row:hover {
  background-color: rgba(80, 73, 69, 0.58);
}
.fp-cat-name {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
}
.fp-badge {
  background-color: rgba(32, 35, 36, 0.65);
  color: #bdae93;
  border-radius: 99px;
  padding: 1px 6px;
  font-size: 10px;
}
entry.fp-entry {
  background-color: rgba(32, 35, 36, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.30);
  border-radius: 10px;
  padding: 6px 10px;
  font-size: 12px;
}
entry.fp-entry:focus {
  border-color: #fe8019;
}
.fp-swatch {
  min-width: 24px;
  min-height: 24px;
  border-radius: 99px;
  border: 2px solid transparent;
  padding: 0;
}
.fp-swatch.active {
  border-color: #ffffff;
}
.fp-glyph-pick {
  background-color: rgba(60, 56, 54, 0.72);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 10px;
  min-width: 34px;
  min-height: 32px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
}
.fp-glyph-pick.active {
  background-color: rgba(254, 128, 25, 0.28);
  border-color: #fe8019;
  color: #fabd2f;
}
scale.fp-scale trough {
  background-color: rgba(32, 35, 36, 0.85);
  min-height: 8px;
  border-radius: 99px;
}
scale.fp-scale highlight {
  background: linear-gradient(90deg, #d79921, #fe8019);
  border-radius: 99px;
  min-height: 8px;
}
scale.fp-scale slider {
  background-color: #ebdbb2;
  border: 2px solid #fe8019;
  border-radius: 99px;
  min-width: 14px;
  min-height: 14px;
}
.fp-dimmer {
  background-color: rgba(29, 32, 33, 0.72);
  border-radius: 24px;
}
.fp-modal {
  background-color: rgba(40, 40, 40, 0.98);
  border: 1px solid rgba(254, 128, 25, 0.45);
  border-radius: 20px;
  padding: 16px;
}
scrollbar slider {
  background-color: rgba(189, 174, 147, 0.28);
  border-radius: 99px;
  min-width: 5px;
}
"""


class FlyPieSettings(Gtk.Window):
    def __init__(self, on_close):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._alive = True
        self.cfg = fly_pie_store.load_config()
        self._selected_idx = 0 if self.cfg.get("categories") else -1
        self._os_apps_cache = None

        self.set_name("ronan-fly-pie-settings")
        self.set_title("Ronan Shell Fly-Pie Settings")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-fly-pie-settings")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", lambda *_: setattr(self, "_alive", False))

        self._build_ui()
        self._refresh_all()

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.modal_dimmer.get_visible():
                self.modal_dimmer.hide()
                return True
            self._on_close()
            return True
        return False

    def _save(self):
        fly_pie_store.save_config(self.cfg)
        fly_pie_store.signal_fly_pie()

    def _build_ui(self):
        self.overlay = Gtk.Overlay()
        self.anim_widget = ronan_common.setup_popup_anim(self.overlay)
        self.add(self.anim_widget)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_size_request(830, 540)
        root.get_style_context().add_class("fp-win")
        self.overlay.add(root)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        ttl = Gtk.Label(label="󰀻  Fly-Pie Modular Settings", xalign=0)
        ttl.get_style_context().add_class("fp-title")
        sub = Gtk.Label(label="Organize radial categories, pick OS apps, or add custom commands", xalign=0)
        sub.get_style_context().add_class("fp-sub")
        tbox.pack_start(ttl, False, False, 0)
        tbox.pack_start(sub, False, False, 0)
        hdr.pack_start(tbox, True, True, 0)

        preview_btn = Gtk.Button(label="󰐊  Launch Fly-Pie")
        preview_btn.get_style_context().add_class("fp-btn")
        preview_btn.get_style_context().add_class("primary")
        preview_btn.connect("clicked", self._launch_pie)
        hdr.pack_start(preview_btn, False, False, 0)

        close_btn = Gtk.Button(label="✕")
        close_btn.get_style_context().add_class("fp-icon-btn")
        close_btn.connect("clicked", lambda *_: self._on_close())
        hdr.pack_start(close_btn, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # Split columns
        cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        root.pack_start(cols, True, True, 0)

        # Left column: Categories + General Settings
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        left.set_size_request(336, -1)
        left.get_style_context().add_class("fp-pane")

        cat_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        cat_sec = Gtk.Label(label="CATEGORIES", xalign=0)
        cat_sec.get_style_context().add_class("fp-sec")
        cat_hdr.pack_start(cat_sec, True, True, 0)
        add_cat_btn = Gtk.Button(label="+ Category")
        add_cat_btn.get_style_context().add_class("fp-btn")
        add_cat_btn.connect("clicked", lambda *_: self._open_category_modal(None))
        cat_hdr.pack_end(add_cat_btn, False, False, 0)
        left.pack_start(cat_hdr, False, False, 0)

        cat_scroll = Gtk.ScrolledWindow()
        cat_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.cat_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cat_scroll.add(self.cat_list_box)
        left.pack_start(cat_scroll, True, True, 0)

        # General settings footer inside left pane
        gen = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        pers_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pers_lbl = Gtk.Label(label="Persistent:", xalign=0)
        pers_lbl.get_style_context().add_class("fp-sub")
        pers_row.pack_start(pers_lbl, True, True, 0)
        self.pers_btn = Gtk.Button(label="On")
        self.pers_btn.get_style_context().add_class("fp-btn")
        self.pers_btn.connect("clicked", self._toggle_persistent)
        pers_row.pack_end(self.pers_btn, False, False, 0)
        gen.pack_start(pers_row, False, False, 0)

        layer_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        layer_lbl = Gtk.Label(label="Layer:", xalign=0)
        layer_lbl.get_style_context().add_class("fp-sub")
        layer_row.pack_start(layer_lbl, True, True, 0)
        self.layer_btn = Gtk.Button(label="Desktop")
        self.layer_btn.get_style_context().add_class("fp-btn")
        self.layer_btn.connect("clicked", self._toggle_layer)
        layer_row.pack_end(self.layer_btn, False, False, 0)
        gen.pack_start(layer_row, False, False, 0)

        rad_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        rad_lbl = Gtk.Label(label="Radius:", xalign=0)
        rad_lbl.get_style_context().add_class("fp-sub")
        self.rad_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 105, 185, 2)
        self.rad_scale.set_draw_value(False)
        self.rad_scale.get_style_context().add_class("fp-scale")
        self.rad_scale.set_value(self.cfg.get("radius", 134))
        self.rad_scale.connect("value-changed", self._on_radius_changed)
        rad_row.pack_start(rad_lbl, False, False, 0)
        rad_row.pack_start(self.rad_scale, True, True, 0)
        gen.pack_start(rad_row, False, False, 0)

        reset_btn = Gtk.Button(label="󰑐  Reset Defaults")
        reset_btn.get_style_context().add_class("fp-btn")
        reset_btn.connect("clicked", self._reset_defaults)
        gen.pack_start(reset_btn, False, False, 0)
        left.pack_end(gen, False, False, 0)
        cols.pack_start(left, False, False, 0)

        # Right column: Items inside selected category
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.get_style_context().add_class("fp-pane")

        item_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.right_title = Gtk.Label(label="Items", xalign=0)
        self.right_title.get_style_context().add_class("fp-sec")
        item_hdr.pack_start(self.right_title, True, True, 0)

        self.add_app_btn = Gtk.Button(label="+ Add OS App")
        self.add_app_btn.get_style_context().add_class("fp-btn")
        self.add_app_btn.get_style_context().add_class("primary")
        self.add_app_btn.connect("clicked", lambda *_: self._open_app_picker())
        item_hdr.pack_start(self.add_app_btn, False, False, 0)

        self.add_cmd_btn = Gtk.Button(label="+ Command")
        self.add_cmd_btn.get_style_context().add_class("fp-btn")
        self.add_cmd_btn.connect("clicked", lambda *_: self._open_command_modal())
        item_hdr.pack_start(self.add_cmd_btn, False, False, 0)
        right.pack_start(item_hdr, False, False, 0)

        item_scroll = Gtk.ScrolledWindow()
        item_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.item_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        item_scroll.add(self.item_list_box)
        right.pack_start(item_scroll, True, True, 0)
        cols.pack_start(right, True, True, 0)

        # Modal overlay for Category Editor / OS App Picker / Command Editor
        self.modal_dimmer = Gtk.EventBox()
        self.modal_dimmer.get_style_context().add_class("fp-dimmer")
        self.modal_dimmer.set_no_show_all(True)
        self.modal_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.modal_holder.set_halign(Gtk.Align.CENTER)
        self.modal_holder.set_valign(Gtk.Align.CENTER)
        self.modal_dimmer.add(self.modal_holder)
        self.overlay.add_overlay(self.modal_dimmer)

    def _refresh_all(self):
        cats = self.cfg.get("categories", [])
        if self._selected_idx >= len(cats):
            self._selected_idx = len(cats) - 1

        self.pers_btn.set_label("On" if self.cfg.get("persistent", True) else "Off")
        self.layer_btn.set_label("Always on Top" if self.cfg.get("layer", "desktop") == "top" else "Desktop")
        self._render_categories()
        self._render_items()

    def _render_categories(self):
        for c in self.cat_list_box.get_children():
            self.cat_list_box.remove(c)
        cats = self.cfg.get("categories", [])
        for idx, cat in enumerate(cats):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
            row.get_style_context().add_class("fp-cat-row")
            if idx == self._selected_idx:
                row.get_style_context().add_class("selected")

            pick_btn = Gtk.Button()
            pick_btn.set_relief(Gtk.ReliefStyle.NONE)
            inner = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
            ico = Gtk.Label()
            ico.set_markup(
                f"<span foreground='{GLib.markup_escape_text(cat.get('color', '#fe8019'))}' font='13'>{GLib.markup_escape_text(cat.get('icon', '󰀻'))}</span>"
            )
            lbl = Gtk.Label(label=cat.get("name", "Category"), xalign=0)
            lbl.get_style_context().add_class("fp-cat-name")
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            cnt = Gtk.Label(label=str(len(cat.get("items", []))))
            cnt.get_style_context().add_class("fp-badge")
            inner.pack_start(ico, False, False, 0)
            inner.pack_start(lbl, True, True, 0)
            inner.pack_end(cnt, False, False, 0)
            pick_btn.add(inner)
            pick_btn.connect("clicked", self._select_category, idx)
            row.pack_start(pick_btn, True, True, 0)

            up_b = Gtk.Button(label="↑")
            up_b.get_style_context().add_class("fp-icon-btn")
            up_b.set_sensitive(idx > 0)
            up_b.connect("clicked", self._move_category, idx, -1)
            row.pack_start(up_b, False, False, 0)

            dn_b = Gtk.Button(label="↓")
            dn_b.get_style_context().add_class("fp-icon-btn")
            dn_b.set_sensitive(idx < len(cats) - 1)
            dn_b.connect("clicked", self._move_category, idx, 1)
            row.pack_start(dn_b, False, False, 0)

            ed_b = Gtk.Button(label="󰏫")
            ed_b.get_style_context().add_class("fp-icon-btn")
            ed_b.connect("clicked", lambda *_, i=idx: self._open_category_modal(i))
            row.pack_start(ed_b, False, False, 0)

            rm_b = Gtk.Button(label="✕")
            rm_b.get_style_context().add_class("fp-icon-btn")
            rm_b.get_style_context().add_class("danger")
            rm_b.connect("clicked", self._delete_category, idx)
            row.pack_start(rm_b, False, False, 0)

            self.cat_list_box.pack_start(row, False, False, 0)
        self.cat_list_box.show_all()

    def _render_items(self):
        for c in self.item_list_box.get_children():
            self.item_list_box.remove(c)
        cats = self.cfg.get("categories", [])
        valid = 0 <= self._selected_idx < len(cats)
        self.add_app_btn.set_sensitive(valid)
        self.add_cmd_btn.set_sensitive(valid)
        if not valid:
            self.right_title.set_text("SELECT OR ADD A CATEGORY")
            self.item_list_box.show_all()
            return

        cat = cats[self._selected_idx]
        items = cat.get("items", [])
        self.right_title.set_text(f"{cat.get('name', '').upper()} ({len(items)})")

        if not items:
            empty = Gtk.Label(label="Empty category — click '+ Add OS App' or '+ Command'", xalign=0.5)
            empty.get_style_context().add_class("fp-sub")
            empty.set_margin_top(40)
            self.item_list_box.pack_start(empty, False, False, 0)
            self.item_list_box.show_all()
            return

        for idx, item in enumerate(items):
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            row.get_style_context().add_class("fp-item-row")

            if item.get("type") == "app":
                app_info = fly_pie_store.resolve_app_info(item.get("desktop_id"))
                img = ronan_common.make_app_icon(app_info, item.get("desktop_id"), size=24)
                row.pack_start(img, False, False, 0)
                sub_text = item.get("desktop_id", "")
            else:
                ico = Gtk.Label(label=item.get("icon", "󰌌"))
                ico.set_size_request(24, 24)
                row.pack_start(ico, False, False, 0)
                sub_text = item.get("command", "")

            meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
            lbl = Gtk.Label(label=item.get("label", "Item"), xalign=0)
            lbl.get_style_context().add_class("fp-cat-name")
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            sub = Gtk.Label(label=sub_text, xalign=0)
            sub.get_style_context().add_class("fp-sub")
            sub.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
            meta.pack_start(lbl, False, False, 0)
            meta.pack_start(sub, False, False, 0)
            row.pack_start(meta, True, True, 0)

            up_b = Gtk.Button(label="↑")
            up_b.get_style_context().add_class("fp-icon-btn")
            up_b.set_sensitive(idx > 0)
            up_b.connect("clicked", self._move_item, idx, -1)
            row.pack_start(up_b, False, False, 0)

            dn_b = Gtk.Button(label="↓")
            dn_b.get_style_context().add_class("fp-icon-btn")
            dn_b.set_sensitive(idx < len(items) - 1)
            dn_b.connect("clicked", self._move_item, idx, 1)
            row.pack_start(dn_b, False, False, 0)

            rm_b = Gtk.Button(label="✕")
            rm_b.get_style_context().add_class("fp-icon-btn")
            rm_b.get_style_context().add_class("danger")
            rm_b.connect("clicked", self._remove_item, idx)
            row.pack_start(rm_b, False, False, 0)

            self.item_list_box.pack_start(row, False, False, 0)
        self.item_list_box.show_all()

    def _select_category(self, _btn, idx):
        self._selected_idx = idx
        self._refresh_all()

    def _move_category(self, _btn, idx, delta):
        cats = self.cfg["categories"]
        nxt = idx + delta
        if 0 <= nxt < len(cats):
            cats[idx], cats[nxt] = cats[nxt], cats[idx]
            if self._selected_idx == idx:
                self._selected_idx = nxt
            elif self._selected_idx == nxt:
                self._selected_idx = idx
            self._save()
            self._refresh_all()

    def _delete_category(self, _btn, idx):
        cats = self.cfg["categories"]
        if 0 <= idx < len(cats):
            cats.pop(idx)
            self._save()
            self._refresh_all()

    def _move_item(self, _btn, idx, delta):
        items = self.cfg["categories"][self._selected_idx]["items"]
        nxt = idx + delta
        if 0 <= nxt < len(items):
            items[idx], items[nxt] = items[nxt], items[idx]
            self._save()
            self._render_items()

    def _remove_item(self, _btn, idx):
        items = self.cfg["categories"][self._selected_idx]["items"]
        if 0 <= idx < len(items):
            items.pop(idx)
            self._save()
            self._refresh_all()
            self._render_categories()

    def _toggle_persistent(self, _btn):
        self.cfg["persistent"] = not bool(self.cfg.get("persistent", True))
        self._save()
        self._refresh_all()

    def _toggle_layer(self, _btn):
        cur = self.cfg.get("layer", "desktop")
        self.cfg["layer"] = "top" if cur == "desktop" else "desktop"
        self._save()
        self._refresh_all()

    def _on_radius_changed(self, scale):
        self.cfg["radius"] = int(round(scale.get_value()))
        self._save()

    def _reset_defaults(self, _btn):
        self.cfg = fly_pie_store.build_default_config()
        self._selected_idx = 0 if self.cfg.get("categories") else -1
        self.rad_scale.set_value(self.cfg.get("radius", 134))
        self._save()
        self._refresh_all()

    def _launch_pie(self, _btn):
        self._on_close()
        ronan_common.launch_detached(
            ["/usr/bin/python3", os.path.expanduser("~/.config/ronan-shell/scripts/fly-pie.py")]
        )

    def _show_modal(self, child):
        for c in self.modal_holder.get_children():
            self.modal_holder.remove(c)
        self.modal_holder.pack_start(child, False, False, 0)
        self.modal_holder.show_all()
        self.modal_dimmer.show()

    def _open_category_modal(self, edit_idx):
        editing = edit_idx is not None
        cat = (
            self.cfg["categories"][edit_idx]
            if editing
            else {"name": "", "icon": "󰏘", "color": "#fabd2f", "items": []}
        )
        state = {"icon": cat.get("icon", "󰏘"), "color": cat.get("color", "#fabd2f")}

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.set_size_request(400, -1)
        card.get_style_context().add_class("fp-modal")

        ttl = Gtk.Label(label="Edit Category" if editing else "New Category", xalign=0)
        ttl.get_style_context().add_class("fp-title")
        card.pack_start(ttl, False, False, 0)

        name_entry = Gtk.Entry()
        name_entry.get_style_context().add_class("fp-entry")
        name_entry.set_placeholder_text("Category name (e.g. Editing, 3D, Tools)")
        name_entry.set_text(cat.get("name", ""))
        card.pack_start(name_entry, False, False, 0)

        ico_lbl = Gtk.Label(label="ICON", xalign=0)
        ico_lbl.get_style_context().add_class("fp-sec")
        card.pack_start(ico_lbl, False, False, 0)

        ico_flow = Gtk.FlowBox()
        ico_flow.set_max_children_per_line(8)
        ico_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        ico_btns = {}

        def select_ico(glyph):
            state["icon"] = glyph
            for g, b in ico_btns.items():
                ctx = b.get_style_context()
                if g == glyph:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")

        for glyph, tip in fly_pie_store.ICON_CHOICES:
            b = Gtk.Button(label=glyph)
            b.set_tooltip_text(tip)
            b.get_style_context().add_class("fp-glyph-pick")
            if glyph == state["icon"]:
                b.get_style_context().add_class("active")
            b.connect("clicked", lambda *_, g=glyph: select_ico(g))
            ico_btns[glyph] = b
            ico_flow.add(b)
        card.pack_start(ico_flow, False, False, 0)

        col_lbl = Gtk.Label(label="ACCENT COLOR", xalign=0)
        col_lbl.get_style_context().add_class("fp-sec")
        card.pack_start(col_lbl, False, False, 0)

        col_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        swatch_btns = {}

        def select_col(hx):
            state["color"] = hx
            for h, b in swatch_btns.items():
                ctx = b.get_style_context()
                if h == hx:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")

        for cname, hx in fly_pie_store.CATPPUCCIN_SWATCHES:
            b = Gtk.Button()
            b.set_tooltip_text(cname)
            b.get_style_context().add_class("fp-swatch")
            if hx == state["color"]:
                b.get_style_context().add_class("active")
            prov = Gtk.CssProvider()
            prov.load_from_data(f"button {{ background-color: {hx}; }}".encode())
            b.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            b.connect("clicked", lambda *_, h=hx: select_col(h))
            swatch_btns[hx] = b
            col_row.pack_start(b, False, False, 0)
        card.pack_start(col_row, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = Gtk.Button(label="Cancel")
        cancel.get_style_context().add_class("fp-btn")
        cancel.connect("clicked", lambda *_: self.modal_dimmer.hide())

        def on_save(*_):
            nm = name_entry.get_text().strip()
            if not nm:
                return
            if editing:
                cat["name"] = nm
                cat["icon"] = state["icon"]
                cat["color"] = state["color"]
            else:
                self.cfg["categories"].append(
                    {
                        "id": fly_pie_store.slugify(nm),
                        "name": nm,
                        "icon": state["icon"],
                        "color": state["color"],
                        "items": [],
                    }
                )
                self._selected_idx = len(self.cfg["categories"]) - 1
            self._save()
            self.modal_dimmer.hide()
            self._refresh_all()

        save = Gtk.Button(label="Save")
        save.get_style_context().add_class("fp-btn")
        save.get_style_context().add_class("primary")
        save.connect("clicked", on_save)
        name_entry.connect("activate", on_save)

        btns.pack_end(save, False, False, 0)
        btns.pack_end(cancel, False, False, 0)
        card.pack_start(btns, False, False, 0)

        self._show_modal(card)
        GLib.idle_add(name_entry.grab_focus)

    def _open_app_picker(self):
        if self._os_apps_cache is None:
            self._os_apps_cache = fly_pie_store.list_os_apps()

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.set_size_request(520, 420)
        card.get_style_context().add_class("fp-modal")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ttl = Gtk.Label(label="Pick App from OS", xalign=0)
        ttl.get_style_context().add_class("fp-title")
        top.pack_start(ttl, True, True, 0)
        cls = Gtk.Button(label="✕")
        cls.get_style_context().add_class("fp-icon-btn")
        cls.connect("clicked", lambda *_: self.modal_dimmer.hide())
        top.pack_end(cls, False, False, 0)
        card.pack_start(top, False, False, 0)

        search = Gtk.Entry()
        search.get_style_context().add_class("fp-entry")
        search.set_placeholder_text("Search installed apps (Krita, GIMP, Kdenlive, Blender, OBS...)")
        card.pack_start(search, False, False, 0)

        filter_state = {"group": "Creative"}
        filt_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        filt_btns = {}

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        scroll.add(list_box)
        card.pack_start(scroll, True, True, 0)

        def matches_group(app, grp):
            cats = app["categories"].lower()
            if grp == "All":
                return not app["is_sec"]
            if grp == "Creative":
                return any(k in cats for k in ("graphics", "audio", "video", "photography", "3d"))
            if grp == "Dev":
                return any(k in cats for k in ("development", "ide", "texteditor", "terminal"))
            if grp == "Office":
                return any(k in cats for k in ("office", "viewer", "publishing"))
            if grp == "Web & Games":
                return any(k in cats for k in ("webbrowser", "instantmessaging", "game"))
            return True

        def rebuild(*_):
            for c in list_box.get_children():
                list_box.remove(c)
            q = search.get_text().strip().lower()
            grp = filter_state["group"]
            count = 0
            for app in self._os_apps_cache:
                if q:
                    if q not in app["name"].lower() and q not in app["desktop_id"].lower():
                        continue
                elif not matches_group(app, grp):
                    continue
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                row.get_style_context().add_class("fp-item-row")
                img = ronan_common.make_app_icon(app["app_info"], app["desktop_id"], size=22)
                row.pack_start(img, False, False, 0)

                col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
                nl = Gtk.Label(label=app["name"], xalign=0)
                nl.get_style_context().add_class("fp-cat-name")
                nl.set_ellipsize(Pango.EllipsizeMode.END)
                dl = Gtk.Label(label=app["desktop_id"], xalign=0)
                dl.get_style_context().add_class("fp-sub")
                dl.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
                col.pack_start(nl, False, False, 0)
                col.pack_start(dl, False, False, 0)
                row.pack_start(col, True, True, 0)

                add_b = Gtk.Button(label="+ Add")
                add_b.get_style_context().add_class("fp-btn")
                add_b.connect("clicked", lambda *_, a=app: add_selected(a))
                row.pack_end(add_b, False, False, 0)
                list_box.pack_start(row, False, False, 0)
                count += 1
                if count >= 60:
                    break
            list_box.show_all()

        def add_selected(app):
            items = self.cfg["categories"][self._selected_idx]["items"]
            items.append(
                {
                    "type": "app",
                    "desktop_id": app["desktop_id"],
                    "label": app["name"][:20],
                }
            )
            self._save()
            self.modal_dimmer.hide()
            self._refresh_all()

        def pick_group(grp):
            filter_state["group"] = grp
            for g, b in filt_btns.items():
                ctx = b.get_style_context()
                if g == grp:
                    ctx.add_class("primary")
                else:
                    ctx.remove_class("primary")
            rebuild()

        for g in ("Creative", "Dev", "Office", "Web & Games", "All"):
            b = Gtk.Button(label=g)
            b.get_style_context().add_class("fp-btn")
            if g == filter_state["group"]:
                b.get_style_context().add_class("primary")
            b.connect("clicked", lambda *_, grp=g: pick_group(grp))
            filt_btns[g] = b
            filt_row.pack_start(b, False, False, 0)
        card.pack_start(filt_row, False, False, 0)
        card.reorder_child(filt_row, 2)

        search.connect("changed", rebuild)
        rebuild()
        self._show_modal(card)
        GLib.idle_add(search.grab_focus)

    def _open_command_modal(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        card.set_size_request(400, -1)
        card.get_style_context().add_class("fp-modal")

        ttl = Gtk.Label(label="Add Custom Command", xalign=0)
        ttl.get_style_context().add_class("fp-title")
        card.pack_start(ttl, False, False, 0)

        lbl_e = Gtk.Entry()
        lbl_e.get_style_context().add_class("fp-entry")
        lbl_e.set_placeholder_text("Label (e.g. Color Picker, Render Folder)")
        card.pack_start(lbl_e, False, False, 0)

        cmd_e = Gtk.Entry()
        cmd_e.get_style_context().add_class("fp-entry")
        cmd_e.set_placeholder_text("Command (e.g. kitty -e btop)")
        card.pack_start(cmd_e, False, False, 0)

        ico_e = Gtk.Entry()
        ico_e.get_style_context().add_class("fp-entry")
        ico_e.set_placeholder_text("Nerd Font icon (default: 󰌌)")
        ico_e.set_text("󰌌")
        card.pack_start(ico_e, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = Gtk.Button(label="Cancel")
        cancel.get_style_context().add_class("fp-btn")
        cancel.connect("clicked", lambda *_: self.modal_dimmer.hide())

        def on_add(*_):
            lb = lbl_e.get_text().strip()
            cm = cmd_e.get_text().strip()
            ic = ico_e.get_text().strip() or "󰌌"
            if not lb or not cm:
                return
            self.cfg["categories"][self._selected_idx]["items"].append(
                {"type": "command", "label": lb, "command": cm, "icon": ic}
            )
            self._save()
            self.modal_dimmer.hide()
            self._refresh_all()

        add_b = Gtk.Button(label="Add")
        add_b.get_style_context().add_class("fp-btn")
        add_b.get_style_context().add_class("primary")
        add_b.connect("clicked", on_add)
        cmd_e.connect("activate", on_add)

        btns.pack_end(add_b, False, False, 0)
        btns.pack_end(cancel, False, False, 0)
        card.pack_start(btns, False, False, 0)

        self._show_modal(card)
        GLib.idle_add(lbl_e.grab_focus)


def main():
    lock = ronan_common.acquire_popup_lock("fly-pie-settings")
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
        if "win" in windows:
            ronan_common.animate_popup_close(
                windows["win"], windows["win"].anim_widget, destroy_all, 110
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    win = FlyPieSettings(close_all)
    windows["backdrop"] = backdrop
    windows["win"] = win
    win.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(win, win.anim_widget, 130)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
