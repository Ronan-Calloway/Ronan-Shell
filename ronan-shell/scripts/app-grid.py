#!/usr/bin/python3
"""Fullscreen macOS/GNOME/Android-style App Grid with menu categories & app folders."""
import os
import sys
import uuid

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common
import ronan_theme

_ICON_CACHE = {}


def _is_cyber_hud():
    return ronan_theme.get_theme().get("ui_style") == "cyber-hud"


def _make_cached_icon(gicon, size=52):
    key = (gicon.to_string() if gicon else "application-x-executable", size)
    pix = _ICON_CACHE.get(key)
    if pix is None and gicon is not None:
        theme = Gtk.IconTheme.get_default()
        try:
            info = theme.lookup_by_gicon(gicon, size, Gtk.IconLookupFlags.FORCE_SIZE)
            if info is not None:
                pix = info.load_icon()
        except GLib.Error:
            pix = None
        if pix is not None:
            _ICON_CACHE[key] = pix
    if pix is not None:
        return Gtk.Image.new_from_pixbuf(pix)
    img = Gtk.Image.new_from_gicon(gicon or Gio.ThemedIcon.new("application-x-executable"), Gtk.IconSize.DIALOG)
    img.set_pixel_size(size)
    return img


CSS = b"""
window#ronan-app-grid {
  background-color: transparent;
}
.launchpad-bg {
  background-color: rgba(29, 32, 33, 0.78);
  color: #ebdbb2;
  padding: 26px 42px 24px 42px;
}
.lp-title {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 17px;
  font-weight: bold;
}
.lp-count {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
}
.lp-search {
  background-color: rgba(60, 56, 54, 0.72);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.30);
  border-radius: 99px;
  padding: 9px 18px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  caret-color: #fe8019;
}
.lp-search:focus {
  border-color: #fe8019;
  background-color: rgba(60, 56, 54, 0.90);
}
.lp-action-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.72);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  padding: 6px 14px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: 600;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.lp-action-btn:hover {
  background-color: rgba(254, 128, 25, 0.24);
  border-color: #fe8019;
  color: #fabd2f;
}
.cat-pill {
  color: #bdae93;
  background-color: rgba(60, 56, 54, 0.50);
  border: 1px solid rgba(235, 219, 178, 0.08);
  border-radius: 99px;
  padding: 5px 14px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 600;
  transition: background-color 150ms ease, color 150ms ease, border-color 150ms ease;
}
.cat-pill:hover {
  background-color: rgba(254, 128, 25, 0.18);
  color: #ebdbb2;
}
.cat-pill.active {
  background-color: #fe8019;
  border-color: #fe8019;
  color: #282828;
}
scrollbar {
  background-color: transparent;
  border: none;
}
scrollbar trough {
  background-color: transparent;
  border: none;
}
scrollbar slider {
  background-color: rgba(254, 128, 25, 0.30);
  border-radius: 99px;
  min-width: 5px;
  min-height: 5px;
  margin: 2px;
}
scrollbar slider:hover {
  background-color: rgba(254, 128, 25, 0.65);
}
.grid-tile {
  background: transparent;
  border: 2px solid transparent;
  box-shadow: none;
  border-radius: 18px;
  padding: 10px 6px;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.grid-tile:hover,
.grid-tile:focus {
  background-color: rgba(235, 219, 178, 0.10);
  border-color: rgba(254, 128, 25, 0.28);
}
.grid-tile.dragging {
  background-color: rgba(254, 128, 25, 0.26);
  border-color: #fe8019;
}
.grid-tile.drop-target {
  background-color: rgba(184, 187, 38, 0.22);
  border-color: #b8bb26;
}
.folder-box {
  background-color: rgba(60, 56, 54, 0.68);
  border: 1px solid rgba(254, 128, 25, 0.28);
  border-radius: 18px;
  padding: 8px;
  min-width: 64px;
  min-height: 64px;
}
.folder-box.category-folder {
  background-color: rgba(60, 56, 54, 0.56);
  border-color: rgba(142, 192, 124, 0.30);
}
.grid-tile-label {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 500;
}
.folder-count-lbl {
  color: #bdae93;
  font-size: 10px;
}
.folder-dimmer {
  background-color: rgba(29, 32, 33, 0.62);
}
.folder-modal {
  background-color: rgba(40, 40, 40, 0.94);
  border: 1px solid rgba(254, 128, 25, 0.40);
  box-shadow: 0 18px 48px rgba(0, 0, 0, 0.55);
  border-radius: 24px;
  padding: 20px 24px;
}
.folder-modal-title {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 17px;
  font-weight: bold;
}
.prompt-card {
  background-color: rgba(40, 40, 40, 0.96);
  border: 1px solid rgba(254, 128, 25, 0.45);
  border-radius: 18px;
  padding: 18px 20px;
}
menu {
  background-color: rgba(40, 40, 40, 0.96);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.35);
  border-radius: 10px;
  padding: 4px;
}
menuitem {
  padding: 6px 12px;
  border-radius: 6px;
  color: #ebdbb2;
}
menuitem:hover {
  background-color: rgba(254, 128, 25, 0.25);
  color: #fabd2f;
}
"""

# Large/specialized categories shown as Category Folders on the "All" home page
CATEGORY_FOLDER_NAMES = {"Kali Linux", "BlackArch", "Blue Team", "Ubuntu", "Wine"}


def build_menu_index(tree=None):
    """Build structured category tree and flat app lookup from XDG/Plasma menu."""
    tree = tree or ronan_common.load_menu()
    root = tree.get_root_directory()
    apps_by_id = {}
    all_apps = []
    seen_all = set()

    def walk_dir(directory, path_parts):
        node = {
            "name": directory.get_name() or "Category",
            "icon": directory.get_icon(),
            "path": path_parts,
            "subdirs": [],
            "apps": [],
        }
        for is_dir, item in ronan_common.iter_children(directory):
            if item is None:
                continue
            if is_dir:
                sub = walk_dir(item, path_parts + [item.get_name() or ""])
                if sub["apps"] or sub["subdirs"]:
                    node["subdirs"].append(sub)
            else:
                did = item.get_id() or (item.get_display_name() or item.get_name() or "")
                if not did:
                    continue
                apps_by_id.setdefault(did, item)
                node["apps"].append(item)
                if did not in seen_all:
                    seen_all.add(did)
                    all_apps.append((item, " › ".join(path_parts)))
        return node

    categories = []
    if root is not None:
        for is_dir, item in ronan_common.iter_children(root):
            if is_dir and item is not None:
                cat_node = walk_dir(item, [item.get_name() or ""])
                if cat_node["apps"] or cat_node["subdirs"]:
                    categories.append(cat_node)

    categories.sort(key=lambda c: 0 if c["name"] == "Kali Linux" else (1 if c["name"] == "BlackArch" else 2))

    # Fallback: include visible desktop apps not present in menu
    for app in Gio.AppInfo.get_all():
        if not app.should_show():
            continue
        did = app.get_id()
        if did and did not in apps_by_id:
            apps_by_id[did] = app
            if did not in seen_all:
                seen_all.add(did)
                all_apps.append((app, "Other"))

    all_apps.sort(key=lambda pair: (pair[0].get_display_name() or pair[0].get_name() or "").lower())
    return categories, apps_by_id, all_apps


def collect_node_apps(node, limit=None):
    result = list(node["apps"])
    for sub in node["subdirs"]:
        result.extend(collect_node_apps(sub))
        if limit and len(result) >= limit:
            break
    return result[:limit] if limit else result


class AppGrid(Gtk.Window):
    def __init__(self, on_close, menu_index=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")
        self._on_close = on_close
        self._context_menu = None
        index = menu_index if menu_index is not None else build_menu_index()
        self._categories, self._apps_by_id, self._all_apps = index
        self._folders = ronan_common.load_grid_folders()
        self._daily_home_apps = None
        self._active_category = "All"
        self._nav_stack = []  # drill-down path of category/subdir nodes
        self._open_folder_id = None
        self._query = ""
        self._first_search_app = None
        self._cat_pills = {}
        self._drag_state = None
        self._drop_targets = []  # list of (kind, key, widget)
        self._alive = True
        self._render_gen = 0
        self._batch_timer = None
        self._pending_builders = []
        self._pending_idx = 0
        self._search_timer = None

        self.set_name("ronan-app-grid")
        self.set_title("Ronan Shell App Grid")
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-app-grid")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        for edge in (
            GtkLayerShell.Edge.TOP,
            GtkLayerShell.Edge.BOTTOM,
            GtkLayerShell.Edge.LEFT,
            GtkLayerShell.Edge.RIGHT,
        ):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._on_destroy)
        self._build_ui()
        self._render_grid()
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def _on_destroy(self, *_args):
        self._alive = False
        if self._batch_timer is not None:
            GLib.source_remove(self._batch_timer)
            self._batch_timer = None
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None

    def on_open(self):
        self._active_category = "All"
        self._nav_stack = []
        self._open_folder_id = None
        self._query = ""
        self._update_cat_pills()
        if self.modal_dimmer.get_visible():
            self._close_modal()
        if self.search.get_text():
            self.search.set_text("")
        else:
            self._render_grid()
        if self._batch_timer is None and self._pending_idx < len(self._pending_builders):
            self._batch_timer = GLib.timeout_add(40, self._append_tile_batch, self._render_gen)
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def on_close_hide(self):
        if self._batch_timer is not None:
            GLib.source_remove(self._batch_timer)
            self._batch_timer = None
        self._pending_builders = []
        self._pending_idx = 0
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None

    def _build_ui(self):
        self.overlay = Gtk.Overlay()
        self.add(self.overlay)

        # Fullscreen clickable background (empty area closes Launchpad)
        bg_click = Gtk.EventBox()
        bg_click.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        bg_click.connect("button-press-event", self._on_bg_press)
        self.overlay.add(bg_click)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        main_box.get_style_context().add_class("launchpad-bg")
        bg_click.add(main_box)

        # Top header bar: title/back + search + actions
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        left_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.back_btn = Gtk.Button(label="‹ Back")
        self.back_btn.get_style_context().add_class("lp-action-btn")
        self.back_btn.set_no_show_all(True)
        self.back_btn.connect("clicked", self._on_back)
        left_hdr.pack_start(self.back_btn, False, False, 0)

        self._base_title = "󰀻  SYS.APPS // LAUNCHPAD" if _is_cyber_hud() else "󰀻  Launchpad"
        self.title_lbl = Gtk.Label(label=self._base_title)
        self.title_lbl.get_style_context().add_class("lp-title")
        left_hdr.pack_start(self.title_lbl, False, False, 0)

        new_folder_btn = Gtk.Button(label="󰉗  + Folder")
        new_folder_btn.get_style_context().add_class("lp-action-btn")
        new_folder_btn.connect("clicked", lambda *_: self._prompt_folder_name())
        left_hdr.pack_start(new_folder_btn, False, False, 0)
        header.pack_start(left_hdr, False, False, 0)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search apps, tools, or folders...")
        self.search.set_size_request(420, -1)
        self.search.set_halign(Gtk.Align.CENTER)
        self.search.get_style_context().add_class("lp-search")
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)
        header.pack_start(self.search, True, False, 0)

        right_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.count_lbl = Gtk.Label()
        self.count_lbl.get_style_context().add_class("lp-count")
        right_hdr.pack_start(self.count_lbl, False, False, 0)

        close_btn = Gtk.Button(label="✕")
        close_btn.get_style_context().add_class("lp-action-btn")
        close_btn.connect("clicked", lambda *_: self._on_close())
        right_hdr.pack_end(close_btn, False, False, 0)
        header.pack_end(right_hdr, False, False, 0)
        main_box.pack_start(header, False, False, 0)

        # Category bar (wraps cleanly without horizontal scrollbar)
        cat_flow = Gtk.FlowBox()
        cat_flow.set_halign(Gtk.Align.CENTER)
        cat_flow.set_homogeneous(False)
        cat_flow.set_min_children_per_line(4)
        cat_flow.set_max_children_per_line(18)
        cat_flow.set_column_spacing(8)
        cat_flow.set_row_spacing(6)
        cat_flow.set_selection_mode(Gtk.SelectionMode.NONE)

        for cat_name in ["All"] + [c["name"] for c in self._categories]:
            pill = Gtk.Button(label=cat_name)
            pill.get_style_context().add_class("cat-pill")
            pill.connect("clicked", self._select_category, cat_name)
            child = Gtk.FlowBoxChild()
            child.set_can_focus(False)
            child.add(pill)
            cat_flow.add(child)
            self._cat_pills[cat_name] = pill
        main_box.pack_start(cat_flow, False, False, 0)
        self._update_cat_pills()

        # Main scrollable grid
        grid_scroll = Gtk.ScrolledWindow()
        grid_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        grid_scroll.set_kinetic_scrolling(True)
        grid_scroll.set_overlay_scrolling(True)
        self.grid_scroll = grid_scroll
        main_box.pack_start(grid_scroll, True, True, 0)

        self.flow = Gtk.FlowBox()
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_homogeneous(True)
        self.flow.set_min_children_per_line(5)
        self.flow.set_max_children_per_line(8)
        self.flow.set_column_spacing(16)
        self.flow.set_row_spacing(18)
        self.flow.set_margin_start(16)
        self.flow.set_margin_end(16)
        self.flow.set_margin_top(6)
        self.flow.set_margin_bottom(24)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        grid_scroll.add(self.flow)
        grid_scroll.get_vadjustment().connect("value-changed", self._on_grid_scroll)

        # Modal overlay for opened App Folder or New/Rename Folder prompt
        self.modal_dimmer = Gtk.EventBox()
        self.modal_dimmer.get_style_context().add_class("folder-dimmer")
        self.modal_dimmer.set_no_show_all(True)
        self.modal_dimmer.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        self.modal_dimmer.connect("button-press-event", self._on_modal_dimmer_click)
        self.overlay.add_overlay(self.modal_dimmer)

        self.modal_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.modal_holder.set_halign(Gtk.Align.CENTER)
        self.modal_holder.set_valign(Gtk.Align.CENTER)
        self.modal_dimmer.add(self.modal_holder)

    def _on_bg_press(self, _widget, event):
        if event.button == 1 and self._drag_state is None and not self.modal_dimmer.get_visible():
            self._on_close()
            return True
        return False

    def _on_modal_dimmer_click(self, _widget, event):
        # Close modal only if click was outside modal card
        children = self.modal_holder.get_children()
        if children:
            alloc = children[0].get_allocation()
            coords = self.modal_dimmer.translate_coordinates(children[0], int(event.x), int(event.y))
            if coords and 0 <= coords[0] <= alloc.width and 0 <= coords[1] <= alloc.height:
                return True
        self._close_modal()
        return True

    def _close_modal(self):
        self._open_folder_id = None
        for c in self.modal_holder.get_children():
            self.modal_holder.remove(c)
        self.modal_dimmer.hide()
        self.search.grab_focus()

    def _update_cat_pills(self):
        for name, pill in self._cat_pills.items():
            ctx = pill.get_style_context()
            if name == self._active_category:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _select_category(self, _btn, cat_name):
        self._active_category = cat_name
        self._nav_stack = []
        if cat_name != "All":
            node = next((c for c in self._categories if c["name"] == cat_name), None)
            if node is not None:
                self._nav_stack = [node]
        self._update_cat_pills()
        self._render_grid()

    def _on_back(self, _btn):
        if len(self._nav_stack) > 1:
            self._nav_stack.pop()
        else:
            self._nav_stack = []
            self._active_category = "All"
            self._update_cat_pills()
        self._render_grid()

    def _apps_in_custom_folders(self):
        grouped = set()
        for f in self._folders:
            grouped.update(f["apps"])
        return grouped

    def _make_folder_preview(self, apps, is_category=False):
        box = Gtk.Box()
        box.set_halign(Gtk.Align.CENTER)
        box.get_style_context().add_class("folder-box")
        if is_category:
            box.get_style_context().add_class("category-folder")

        mini_grid = Gtk.Grid()
        mini_grid.set_row_spacing(4)
        mini_grid.set_column_spacing(4)
        mini_grid.set_halign(Gtk.Align.CENTER)
        mini_grid.set_valign(Gtk.Align.CENTER)
        for idx in range(4):
            if idx < len(apps):
                gicon = apps[idx].get_icon() or Gio.ThemedIcon.new("application-x-executable")
                img = _make_cached_icon(gicon, size=20)
                mini_grid.attach(img, idx % 2, idx // 2, 1, 1)
            else:
                spacer = Gtk.Box()
                spacer.set_size_request(20, 20)
                mini_grid.attach(spacer, idx % 2, idx // 2, 1, 1)
        box.pack_start(mini_grid, True, True, 0)
        return box

    def _make_tile_button(self, icon_widget, title, subtext=None):
        btn = Gtk.Button()
        btn.get_style_context().add_class("grid-tile")

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        vbox.set_halign(Gtk.Align.CENTER)
        vbox.pack_start(icon_widget, False, False, 0)

        lbl = Gtk.Label(label=title)
        lbl.set_justify(Gtk.Justification.CENTER)
        lbl.set_line_wrap(True)
        lbl.set_lines(2)
        lbl.set_max_width_chars(13)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        lbl.get_style_context().add_class("grid-tile-label")
        vbox.pack_start(lbl, False, False, 0)

        if subtext:
            sub = Gtk.Label(label=subtext)
            sub.get_style_context().add_class("folder-count-lbl")
            vbox.pack_start(sub, False, False, 0)

        btn.add(vbox)
        return btn

    def _add_flow_tile(self, btn, drop_kind=None, drop_key=None):
        child = Gtk.FlowBoxChild()
        child.set_can_focus(False)
        child.add(btn)
        self.flow.add(child)
        child.show_all()
        if drop_kind is not None:
            self._drop_targets.append((drop_kind, drop_key, btn))

    def _render_grid(self):
        self._render_gen += 1
        gen = self._render_gen
        if self._batch_timer is not None:
            GLib.source_remove(self._batch_timer)
            self._batch_timer = None

        for child in self.flow.get_children():
            self.flow.remove(child)
        self._drop_targets = []
        self._first_search_app = None

        # Update header title & back button
        if self._nav_stack and not self._query:
            self.back_btn.show()
            self.title_lbl.set_text(" › ".join(n["name"] for n in self._nav_stack))
        else:
            self.back_btn.hide()
            self.title_lbl.set_text(self._base_title)

        builders = []
        unit = "items"

        # Mode 1: Search active
        if self._query:
            unit = "results"
            for folder in self._folders:
                if self._query in folder["name"].lower():
                    f_apps = [self._apps_by_id[a] for a in folder["apps"] if a in self._apps_by_id]

                    def _mk_sf(fl=folder, fa=f_apps):
                        btn = self._make_tile_button(
                            self._make_folder_preview(fa),
                            fl["name"],
                            f"{len(fa)} apps",
                        )
                        btn.connect("clicked", lambda _b, fid=fl["id"]: self._open_custom_folder(fid))
                        btn.connect("button-press-event", self._on_folder_press, fl)
                        self._add_flow_tile(btn)

                    builders.append(_mk_sf)

            matches = []
            for app, cat in self._all_apps:
                name = app.get_display_name() or app.get_name() or ""
                desc = app.get_description() or ""
                did = app.get_id() or ""
                if self._query in f"{name} {desc} {cat} {did}".lower():
                    matches.append((app, cat))
                if len(matches) >= 72:
                    break

            if matches:
                self._first_search_app = matches[0][0]
            for app, cat in matches:
                subt = cat.split(" › ")[0] if cat else None
                builders.append(lambda a=app, s=subt: self._add_app_tile(a, subtext=s))

        # Mode 2: Category or Subdirectory drill-down
        elif self._nav_stack:
            node = self._nav_stack[-1]
            for sub in node["subdirs"]:
                sub_apps = collect_node_apps(sub, limit=4)
                total_sub = len(collect_node_apps(sub))

                def _mk_sd(sn=sub, sa=sub_apps, ts=total_sub):
                    btn = self._make_tile_button(
                        self._make_folder_preview(sa, is_category=True),
                        sn["name"],
                        f"{ts} items",
                    )
                    btn.connect("clicked", self._drill_into, sn)
                    self._add_flow_tile(btn)

                builders.append(_mk_sd)
            for app in node["apps"]:
                builders.append(lambda a=app: self._add_app_tile(a))

        # Mode 3: "All" Home View (Custom Folders + Specialized Category Folders + Daily Apps)
        else:
            grouped_ids = self._apps_in_custom_folders()
            for folder in self._folders:
                f_apps = [self._apps_by_id[a] for a in folder["apps"] if a in self._apps_by_id]

                def _mk_cf(fl=folder, fa=f_apps):
                    btn = self._make_tile_button(
                        self._make_folder_preview(fa),
                        fl["name"],
                        f"{len(fa)} apps",
                    )
                    btn.connect("clicked", lambda _b, fid=fl["id"]: self._open_custom_folder(fid))
                    btn.connect("button-press-event", self._on_folder_press, fl)
                    self._add_flow_tile(btn, "folder", fl["id"])

                builders.append(_mk_cf)

            for cat_node in self._categories:
                if cat_node["name"] in CATEGORY_FOLDER_NAMES:
                    preview = collect_node_apps(cat_node, limit=4)
                    total_cat = len(collect_node_apps(cat_node))

                    def _mk_cat(cn=cat_node, pv=preview, tc=total_cat):
                        btn = self._make_tile_button(
                            self._make_folder_preview(pv, is_category=True),
                            cn["name"],
                            f"{tc} tools",
                        )
                        btn.connect("clicked", lambda _b, cname=cn["name"]: self._select_category(None, cname))
                        self._add_flow_tile(btn)

                    builders.append(_mk_cat)

            for app in self._get_daily_home_apps(grouped_ids):
                builders.append(lambda a=app: self._add_app_tile(a))

        self.count_lbl.set_text(f"{len(builders)} {unit}")
        self._schedule_tile_batches(builders, gen)

    def _schedule_tile_batches(self, builders, gen):
        self._pending_builders = builders
        self._pending_idx = 0
        first_chunk = min(8, len(builders))
        while self._pending_idx < first_chunk:
            builders[self._pending_idx]()
            self._pending_idx += 1
        self.flow.show_all()
        self._queue_visible_tile_batch(gen)

    def _get_daily_home_apps(self, grouped_ids):
        if self._daily_home_apps is None:
            seen = set()
            apps = []
            for cat_node in self._categories:
                if cat_node["name"] in CATEGORY_FOLDER_NAMES:
                    continue
                for app in collect_node_apps(cat_node):
                    did = app.get_id() or (app.get_display_name() or app.get_name())
                    if not did or did in seen:
                        continue
                    seen.add(did)
                    apps.append(app)
            apps.sort(key=lambda a: (a.get_display_name() or a.get_name() or "").lower())
            self._daily_home_apps = apps
        return [app for app in self._daily_home_apps if (app.get_id() or app.get_display_name() or app.get_name()) not in grouped_ids]

    def _queue_visible_tile_batch(self, gen):
        if self._pending_idx >= len(self._pending_builders) or self._batch_timer is not None:
            return
        adjustment = self.grid_scroll.get_vadjustment()
        remaining = adjustment.get_upper() - adjustment.get_value() - adjustment.get_page_size()
        if remaining <= max(500, adjustment.get_page_size() * 1.5):
            self._batch_timer = GLib.timeout_add(40, self._append_tile_batch, gen)

    def _on_grid_scroll(self, _adjustment):
        self._queue_visible_tile_batch(self._render_gen)

    def _append_tile_batch(self, gen):
        if not self._alive or gen != self._render_gen or not self.get_visible():
            self._batch_timer = None
            return False
        end = min(self._pending_idx + 4, len(self._pending_builders))
        while self._pending_idx < end:
            self._pending_builders[self._pending_idx]()
            self._pending_idx += 1
        self._batch_timer = None
        self._queue_visible_tile_batch(gen)
        return False

    def _add_app_tile(self, app, subtext=None):
        name = app.get_display_name() or app.get_name() or "App"
        gicon = app.get_icon() or Gio.ThemedIcon.new("application-x-executable")
        img = _make_cached_icon(gicon, size=52)
        btn = self._make_tile_button(img, name, subtext)
        btn.set_tooltip_text(app.get_description() or name)
        did = app.get_id() or ""

        btn.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.BUTTON1_MOTION_MASK
        )
        btn.connect("button-press-event", self._on_app_press, app, did)
        btn.connect("motion-notify-event", self._on_app_motion)
        btn.connect("button-release-event", self._on_app_release, app)
        self._add_flow_tile(btn, "app" if did else None, did if did else None)

    def _drill_into(self, _btn, sub_node):
        self._nav_stack.append(sub_node)
        self._render_grid()

    # ---- Drag-and-Drop to Merge Apps / Drop into Folders ----
    def _on_app_press(self, btn, event, app, desktop_id):
        if event.button == 1:
            if desktop_id:
                self._drag_state = {
                    "desktop_id": desktop_id,
                    "app": app,
                    "btn": btn,
                    "start_x": event.x_root,
                    "start_y": event.y_root,
                    "dragging": False,
                    "target": None,
                }
            return True
        if event.button == 3:
            self._show_app_menu(event, app)
            return True
        return False

    def _on_app_motion(self, btn, event):
        state = self._drag_state
        if state is None or state["btn"] is not btn:
            return False
        dx = event.x_root - state["start_x"]
        dy = event.y_root - state["start_y"]
        if not state["dragging"]:
            if (dx * dx + dy * dy) < 100:
                return False
            state["dragging"] = True
            btn.get_style_context().add_class("dragging")
            win = self.get_window()
            if win is not None:
                win.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "grabbing"))

        # Hit-test pointer against other tiles
        prev_target = state["target"]
        new_target = None
        for kind, key, tgt_btn in self._drop_targets:
            if tgt_btn is btn:
                continue
            coords = btn.translate_coordinates(tgt_btn, int(event.x), int(event.y))
            if not coords:
                continue
            alloc = tgt_btn.get_allocation()
            if 0 <= coords[0] <= alloc.width and 0 <= coords[1] <= alloc.height:
                new_target = (kind, key, tgt_btn)
                break

        if prev_target is not None and (new_target is None or prev_target[2] is not new_target[2]):
            prev_target[2].get_style_context().remove_class("drop-target")
        if new_target is not None:
            new_target[2].get_style_context().add_class("drop-target")
        state["target"] = new_target
        return True

    def _on_app_release(self, btn, event, app):
        if event.button != 1:
            return False
        state = self._drag_state
        self._drag_state = None
        btn.get_style_context().remove_class("dragging")
        win = self.get_window()
        if win is not None:
            win.set_cursor(None)
        if state is not None and state["target"] is not None:
            state["target"][2].get_style_context().remove_class("drop-target")

        if state is not None and state["dragging"]:
            tgt = state["target"]
            if tgt is not None:
                kind, key, _w = tgt
                src_id = state["desktop_id"]
                if kind == "folder":
                    self._add_app_to_folder(src_id, key)
                elif kind == "app" and key != src_id:
                    self._prompt_folder_name(initial_apps=[key, src_id])
            return True

        self._launch(app)
        return True

    # ---- Folder CRUD & Modal Overlay ----
    def _add_app_to_folder(self, desktop_id, folder_id):
        for f in self._folders:
            if f["id"] == folder_id:
                if desktop_id not in f["apps"]:
                    f["apps"].append(desktop_id)
                break
        ronan_common.save_grid_folders(self._folders)
        self._render_grid()

    def _remove_app_from_folder(self, desktop_id, folder_id):
        for f in self._folders:
            if f["id"] == folder_id:
                f["apps"] = [a for a in f["apps"] if a != desktop_id]
                break
        self._folders = [f for f in self._folders if f["apps"]]
        ronan_common.save_grid_folders(self._folders)
        if any(f["id"] == folder_id for f in self._folders):
            self._open_custom_folder(folder_id)
        else:
            self._close_modal()
        self._render_grid()

    def _dissolve_folder(self, folder_id):
        self._folders = [f for f in self._folders if f["id"] != folder_id]
        ronan_common.save_grid_folders(self._folders)
        self._close_modal()
        self._render_grid()

    def _open_custom_folder(self, folder_id):
        folder = next((f for f in self._folders if f["id"] == folder_id), None)
        if folder is None:
            return
        self._open_folder_id = folder_id
        for c in self.modal_holder.get_children():
            self.modal_holder.remove(c)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        card.set_size_request(520, -1)
        card.get_style_context().add_class("folder-modal")

        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        title_lbl = Gtk.Label(label=folder["name"], xalign=0)
        title_lbl.get_style_context().add_class("folder-modal-title")
        head.pack_start(title_lbl, True, True, 0)

        rename_btn = Gtk.Button(label="󰏫  Rename")
        rename_btn.get_style_context().add_class("lp-action-btn")
        rename_btn.connect("clicked", lambda *_: self._prompt_folder_name(rename_folder=folder))
        head.pack_end(rename_btn, False, False, 0)

        close_btn = Gtk.Button(label="✕")
        close_btn.get_style_context().add_class("lp-action-btn")
        close_btn.connect("clicked", lambda *_: self._close_modal())
        head.pack_end(close_btn, False, False, 0)
        card.pack_start(head, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(380)
        scroll.set_propagate_natural_height(True)

        flow = Gtk.FlowBox()
        flow.set_homogeneous(True)
        flow.set_min_children_per_line(4)
        flow.set_max_children_per_line(4)
        flow.set_column_spacing(12)
        flow.set_row_spacing(14)
        flow.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(flow)

        for did in folder["apps"]:
            app = self._apps_by_id.get(did)
            if app is None:
                continue
            name = app.get_display_name() or app.get_name() or did
            img = Gtk.Image.new_from_gicon(
                app.get_icon() or Gio.ThemedIcon.new("application-x-executable"),
                Gtk.IconSize.DIALOG,
            )
            img.set_pixel_size(50)
            btn = self._make_tile_button(img, name)
            btn.connect("clicked", lambda _b, a=app: self._launch(a))
            btn.connect("button-press-event", self._on_folder_app_press, app, folder_id)
            flow.add(btn)

        card.pack_start(scroll, True, True, 0)
        self.modal_holder.pack_start(card, False, False, 0)
        self.modal_dimmer.show_all()

    def _prompt_folder_name(self, initial_apps=None, rename_folder=None):
        for c in self.modal_holder.get_children():
            self.modal_holder.remove(c)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.set_size_request(340, -1)
        card.get_style_context().add_class("prompt-card")

        lbl = Gtk.Label(
            label="Rename Folder" if rename_folder else "New App Folder",
            xalign=0,
        )
        lbl.get_style_context().add_class("folder-modal-title")
        card.pack_start(lbl, False, False, 0)

        entry = Gtk.Entry()
        entry.get_style_context().add_class("lp-search")
        entry.set_text(rename_folder["name"] if rename_folder else "New Folder")
        entry.select_region(0, -1)
        card.pack_start(entry, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = Gtk.Button(label="Cancel")
        cancel.get_style_context().add_class("lp-action-btn")
        cancel.connect("clicked", lambda *_: self._close_modal())
        ok = Gtk.Button(label="Save" if rename_folder else "Create")
        ok.get_style_context().add_class("cat-pill")
        ok.get_style_context().add_class("active")

        def _commit(*_args):
            name = entry.get_text().strip() or "New Folder"
            if rename_folder is not None:
                rename_folder["name"] = name
                ronan_common.save_grid_folders(self._folders)
                fid = rename_folder["id"]
                self._render_grid()
                self._open_custom_folder(fid)
            else:
                new_f = {
                    "id": uuid.uuid4().hex[:8],
                    "name": name,
                    "apps": list(initial_apps or []),
                }
                self._folders.insert(0, new_f)
                ronan_common.save_grid_folders(self._folders)
                self._close_modal()
                self._render_grid()

        ok.connect("clicked", _commit)
        entry.connect("activate", _commit)
        btns.pack_end(ok, False, False, 0)
        btns.pack_end(cancel, False, False, 0)
        card.pack_start(btns, False, False, 0)

        self.modal_holder.pack_start(card, False, False, 0)
        self.modal_dimmer.show_all()
        entry.grab_focus()

    # ---- Context Menus & Search ----
    def _show_app_menu(self, event, app, in_folder_id=None):
        app_id = app.get_id() if hasattr(app, "get_id") else None
        menu = Gtk.Menu()

        launch_item = Gtk.MenuItem(label="Launch")
        launch_item.connect("activate", lambda *_: self._launch(app))
        menu.append(launch_item)

        if app_id:
            pinned = app_id in ronan_common.load_pins()
            pin_item = Gtk.MenuItem(label="Unpin from Dock" if pinned else "Pin to Dock")
            pin_item.connect("activate", lambda *_: ronan_common.toggle_pin(app_id))
            menu.append(pin_item)

            if in_folder_id is not None:
                rem = Gtk.MenuItem(label="Remove from Folder")
                rem.connect("activate", lambda *_: self._remove_app_from_folder(app_id, in_folder_id))
                menu.append(rem)
            else:
                sub = Gtk.Menu()
                for f in self._folders:
                    f_item = Gtk.MenuItem(label=f["name"])
                    f_item.connect("activate", lambda _w, fid=f["id"]: self._add_app_to_folder(app_id, fid))
                    sub.append(f_item)
                if self._folders:
                    sub.append(Gtk.SeparatorMenuItem())
                new_f = Gtk.MenuItem(label="+ New Folder...")
                new_f.connect("activate", lambda *_: self._prompt_folder_name(initial_apps=[app_id]))
                sub.append(new_f)

                move_item = Gtk.MenuItem(label="Add to Folder")
                move_item.set_submenu(sub)
                menu.append(move_item)

        menu.show_all()
        self._context_menu = menu
        menu.popup_at_pointer(event)

    def _on_folder_app_press(self, _btn, event, app, folder_id):
        if event.button == 3:
            self._show_app_menu(event, app, in_folder_id=folder_id)
            return True
        return False

    def _on_folder_press(self, _btn, event, folder):
        if event.button != 3:
            return False
        menu = Gtk.Menu()
        open_i = Gtk.MenuItem(label="Open Folder")
        open_i.connect("activate", lambda *_: self._open_custom_folder(folder["id"]))
        menu.append(open_i)

        ren_i = Gtk.MenuItem(label="Rename Folder...")
        ren_i.connect("activate", lambda *_: self._prompt_folder_name(rename_folder=folder))
        menu.append(ren_i)

        dis_i = Gtk.MenuItem(label="Ungroup Folder")
        dis_i.connect("activate", lambda *_: self._dissolve_folder(folder["id"]))
        menu.append(dis_i)

        menu.show_all()
        self._context_menu = menu
        menu.popup_at_pointer(event)
        return True

    def _on_search_changed(self, entry):
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None
        query = entry.get_text().strip().lower()

        def _apply_search():
            self._search_timer = None
            if self._alive:
                self._query = query
                self._render_grid()
            return False

        self._search_timer = GLib.timeout_add(65, _apply_search)

    def _on_search_activate(self, _entry):
        if self._first_search_app is not None:
            self._launch(self._first_search_app)

    def _launch(self, app):
        ronan_common.launch_desktop_app(app)
        self._on_close()

    def _key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.modal_dimmer.get_visible():
                self._close_modal()
            else:
                self._on_close()
            return True
        return False


def main():
    if "--standalone" not in sys.argv and ronan_common.send_popup_cmd("toggle app-grid", timeout=0.2):
        return 0

    lock = ronan_common.acquire_popup_lock("app-grid")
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
        destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    grid = AppGrid(close_all)
    windows["grid"] = grid
    grid.connect("destroy", lambda *_: destroy_all())

    grid.show_all()
    grid.present()
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
