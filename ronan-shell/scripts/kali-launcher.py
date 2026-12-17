#!/usr/bin/python3
"""Standalone hierarchical Kali Linux tools & cybersec menu backed by XDG Kali categories."""
import os
import sys

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    for _sock_name, _cmd in (
        ("popups.sock", b"toggle kali-launcher\n"),
        ("daemon.sock", b"kali-launcher-toggle\n"),
    ):
        _sp = os.path.join(_rt, "ronan-shell", _sock_name)
        if os.path.exists(_sp):
            _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
            try:
                _s.settimeout(0.8)
                _s.connect(_sp)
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
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
KALI_RUN = os.path.join(SCRIPTS_DIR, "kali-run.sh")
KALI_LOGO = os.path.expanduser("~/.config/ronan-shell/assets/kali-logo.svg")
_KALI_LOGO_PIXBUF = None


def _get_kali_logo_pixbuf():
    global _KALI_LOGO_PIXBUF
    if _KALI_LOGO_PIXBUF is None and os.path.isfile(KALI_LOGO):
        try:
            _KALI_LOGO_PIXBUF = GdkPixbuf.Pixbuf.new_from_file_at_scale(KALI_LOGO, 20, 20, True)
        except GLib.Error:
            _KALI_LOGO_PIXBUF = None
    return _KALI_LOGO_PIXBUF

CSS = b"""
window#kali-launcher {
  background-color: transparent;
}
.kali-panel {
  background-color: transparent;
  border: none;
  border-radius: 0;
  padding: 0;
  box-shadow: none;
}
window#kali-launcher viewport,
window#kali-launcher scrolledwindow.launcher-transparent {
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
}
.launcher-top-card {
  background-color: rgba(18, 22, 30, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.34);
  border-radius: 12px;
  padding: 10px;
}
.kali-title {
  color: #fbf1c7;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  font-weight: bold;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}
.kali-action-btn {
  background-color: rgba(24, 30, 42, 0.82);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.28);
  border-radius: 8px;
  padding: 4px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
}
.kali-action-btn:hover {
  background-color: rgba(254, 128, 25, 0.22);
  color: #fabd2f;
}
.launcher-col,
.launcher-search-card {
  background-color: rgba(18, 22, 30, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.32);
  border-radius: 12px;
  padding: 8px 6px;
}
.launcher-heading {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
  padding: 6px 8px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}
.launcher-row {
  color: #ebdbb2;
  background: transparent;
  border: 0;
  box-shadow: none;
  border-radius: 8px;
  padding: 6px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}
.launcher-row:hover,
.launcher-row:focus,
.launcher-row.selected {
  background-color: rgba(254, 128, 25, 0.20);
  color: #fabd2f;
}
.launcher-arrow {
  color: #bdae93;
  font-weight: bold;
}
.launcher-search {
  background-color: rgba(24, 30, 42, 0.86);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.30);
  border-radius: 10px;
  padding: 6px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  caret-color: #fe8019;
}
.launcher-search:focus {
  border-color: #fe8019;
  background-color: rgba(24, 30, 42, 0.96);
}
.launcher-cat-tag {
  color: #bdae93;
  font-size: 10.5px;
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


def _find_kali_directory(tree):
    root = tree.get_root_directory()
    if root is None:
        return None
    for is_dir, item in ronan_common.iter_children(root):
        if is_dir and item is not None and (item.get_name() or "") == "Kali Linux":
            return item
    return None


def collect_apps(directory, path_parts=None, out=None, seen=None):
    """Collect deduplicated Kali search entries [(app_info, category_path, search_blob), ...]."""
    if path_parts is None:
        path_parts = []
    if out is None:
        out = []
    if seen is None:
        seen = set()
    for is_dir, item in ronan_common.iter_children(directory):
        if item is None:
            continue
        if is_dir:
            name = item.get_name() or ""
            collect_apps(item, path_parts + ([name] if name else []), out, seen)
        else:
            key = item.get_id() or (item.get_display_name() or item.get_name())
            if key in seen:
                continue
            seen.add(key)
            name = item.get_display_name() or item.get_name() or ""
            desc = item.get_description() or ""
            cat = " › ".join(path_parts)
            blob = f"{name} {desc} {cat} {key}".lower()
            out.append((item, cat, blob))
    return out


class KaliLauncher(Gtk.Window):
    def __init__(self, on_close, tree=None, precollected_apps=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")
        self._on_close = on_close
        self._context_menu = None
        self._hover_timer = None
        self._search_timer = None
        self.tree = tree if tree is not None else ronan_common.load_menu()
        self.kali_dir = _find_kali_directory(self.tree)
        self.columns = []

        self.set_name("kali-launcher")
        self.set_title("Kali Linux Tools")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-launcher")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, 10)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("button-press-event", self._on_window_click)
        self.connect("destroy", self._on_destroy)

        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geometry = monitor.get_geometry()
        self.max_width = max(320, geometry.width - 20)
        self.screen_height = geometry.height

        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel.get_style_context().add_class("kali-panel")
        self.panel.set_valign(Gtk.Align.START)
        self.panel.set_halign(Gtk.Align.START)
        self.anim_widget = self.panel
        self.add(self.anim_widget)

        avail_h = self._available_column_height()

        self.horizontal = Gtk.ScrolledWindow()
        self.horizontal.get_style_context().add_class("launcher-transparent")
        self.horizontal.set_shadow_type(Gtk.ShadowType.NONE)
        self.horizontal.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.horizontal.set_propagate_natural_width(True)
        self.horizontal.set_propagate_natural_height(True)
        self.horizontal.set_max_content_width(self.max_width)
        self.horizontal.set_max_content_height(avail_h)
        self.horizontal.set_valign(Gtk.Align.START)
        self.horizontal.set_halign(Gtk.Align.START)
        self.panel.pack_start(self.horizontal, False, False, 0)

        self.column_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.column_box.set_valign(Gtk.Align.START)
        self.column_box.set_halign(Gtk.Align.START)
        self.horizontal.add(self.column_box)

        # Build unified header & search bar for Column 0
        self.header_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.header_box.set_margin_bottom(4)
        pb = _get_kali_logo_pixbuf()
        if pb is not None:
            self.header_box.pack_start(Gtk.Image.new_from_pixbuf(pb), False, False, 0)
        ttl = Gtk.Label(label="Kali Linux Tools", xalign=0)
        ttl.get_style_context().add_class("kali-title")
        self.header_box.pack_start(ttl, True, True, 0)

        term_btn = Gtk.Button(label="󰆍  Terminal")
        term_btn.get_style_context().add_class("kali-action-btn")
        term_btn.connect("clicked", self._open_terminal)
        self.header_box.pack_start(term_btn, False, False, 0)

        sync_btn = Gtk.Button(label="󰑐  Sync Menu")
        sync_btn.get_style_context().add_class("kali-action-btn")
        sync_btn.connect("clicked", self._run_sync)
        self.header_box.pack_start(sync_btn, False, False, 0)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search Kali cybersec tools...")
        self.search.set_margin_bottom(4)
        self.search.get_style_context().add_class("launcher-search")
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)

        self.search_scroll = Gtk.ScrolledWindow()
        self.search_scroll.get_style_context().add_class("launcher-transparent")
        self.search_scroll.set_shadow_type(Gtk.ShadowType.NONE)
        self.search_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.search_scroll.set_max_content_height(max(200, avail_h - 116))
        self.search_scroll.set_propagate_natural_height(True)
        self.search_scroll.set_no_show_all(True)
        self.search_results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.search_scroll.add(self.search_results)

        self.root_col = None
        self.root_scroll = None
        self._all_apps = list(precollected_apps) if precollected_apps is not None else []
        self._first_search_app = None
        if self.kali_dir is not None:
            if precollected_apps is None:
                collect_apps(self.kali_dir, [], self._all_apps)
            self.add_column(self.kali_dir, 0)
        else:
            empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            empty_box.get_style_context().add_class("launcher-col")
            empty_box.set_size_request(320, -1)
            empty_box.set_valign(Gtk.Align.START)
            empty_box.set_halign(Gtk.Align.START)
            empty_box.pack_start(self.header_box, False, False, 0)
            empty_box.pack_start(self.search, False, False, 0)
            empty_lbl = Gtk.Label(
                label="Menu Kali belum di-sync.\nKlik 'Sync Menu' atau jalankan `kali-menu-sync` di terminal.",
                xalign=0.5,
            )
            empty_lbl.set_margin_top(16)
            empty_lbl.set_margin_bottom(16)
            empty_box.pack_start(empty_lbl, False, False, 0)
            self.root_col = empty_box
            self.column_box.pack_start(empty_box, False, False, 0)
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def _available_column_height(self):
        return max(260, self.screen_height - 40 - 14)

    def _open_terminal(self, *_args):
        ronan_common.launch_detached([KALI_RUN, "--shell"])
        self._on_close()

    def _run_sync(self, *_args):
        ronan_common.launch_detached(
            ["kitty", "--title", "Kali Menu Sync", "bash", "-lc", "kali-menu-sync; read -rp 'Press Enter...'"]
        )
        self._on_close()

    @staticmethod
    def _row(label, icon, arrow=False):
        button = Gtk.Button()
        button.get_style_context().add_class("launcher-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        image = ronan_common.make_cached_gicon_image(icon, size=16)
        box.pack_start(image, False, False, 0)
        text = Gtk.Label(label=label, xalign=0)
        text.set_ellipsize(Pango.EllipsizeMode.END)
        text.set_max_width_chars(36)
        box.pack_start(text, True, True, 0)
        if arrow:
            chev = Gtk.Label(label="›")
            chev.get_style_context().add_class("launcher-arrow")
            box.pack_end(chev, False, False, 0)
        button.add(box)
        return button

    def add_column(self, directory, depth, anchor_y=0):
        avail_h = self._available_column_height()
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        column.get_style_context().add_class("launcher-col")
        column.set_size_request(320 if depth == 0 else 200, -1)
        column.set_valign(Gtk.Align.START)
        column.set_halign(Gtk.Align.START)

        if depth == 0:
            self.root_col = column
            column.pack_start(self.header_box, False, False, 0)
            column.pack_start(self.search, False, False, 0)
        else:
            heading = Gtk.Label(label=directory.get_name() or "Kali Linux", xalign=0)
            heading.get_style_context().add_class("launcher-heading")
            heading.set_ellipsize(Pango.EllipsizeMode.END)
            heading.set_max_width_chars(36)
            column.pack_start(heading, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.get_style_context().add_class("launcher-transparent")
        scroll.set_shadow_type(Gtk.ShadowType.NONE)
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_propagate_natural_width(True)
        scroll.set_max_content_width(360)
        scroll.set_max_content_height(max(200, avail_h - (116 if depth == 0 else 46)))
        scroll.set_propagate_natural_height(True)
        column.pack_start(scroll, False, False, 0)

        if depth == 0:
            self.root_scroll = scroll
            column.pack_start(self.search_scroll, False, False, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(rows)

        entries = [(is_d, it) for is_d, it in ronan_common.iter_children(directory) if it is not None]
        entries.sort(key=lambda pair: 0 if pair[0] else 1)

        buttons = []
        for is_dir, item in entries:
            if is_dir:
                button = self._row(item.get_name(), item.get_icon(), True)
                button.connect("clicked", self._select, depth, item)
                button.connect("enter-notify-event", self._hover, depth, item)
                button.connect("leave-notify-event", self._on_row_leave)
            else:
                name = item.get_display_name() or item.get_name()
                button = self._row(name, item.get_icon(), False)
                button.connect("clicked", self._launch, item)
                button.connect("button-press-event", self._app_button_press, item)
            rows.pack_start(button, False, False, 0)
            buttons.append((button, is_dir, item))

        self.column_box.pack_start(column, False, False, 0)
        self.columns.append((directory, column, buttons))
        column.show_all()

        self.horizontal.set_max_content_height(avail_h)
        if depth > 0:
            _min_h, nat_h = column.get_preferred_height()
            col_h = min(nat_h, avail_h)
            top_offset = max(0, min(int(anchor_y) - 10, max(0, avail_h - col_h)))
            if top_offset > 0:
                column.set_margin_top(top_offset)
        self.resize(1, 1)

    def _cancel_hover_timer(self):
        if self._hover_timer is not None:
            GLib.source_remove(self._hover_timer)
            self._hover_timer = None

    def _cancel_search_timer(self):
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None

    def _on_row_leave(self, *_args):
        if len(_args) >= 2 and getattr(_args[1], "detail", None) == Gdk.NotifyType.INFERIOR:
            return False
        self._cancel_hover_timer()
        return False

    def _on_destroy(self, *_args):
        self._cancel_hover_timer()
        self._cancel_search_timer()

    def on_open(self):
        self._cancel_hover_timer()
        self._cancel_search_timer()
        while len(self.columns) > 1:
            self.columns.pop()[1].destroy()
        if self.columns:
            for other, _, _ in self.columns[0][2]:
                other.get_style_context().remove_class("selected")
        if self.search.get_text():
            self.search.set_text("")
        else:
            self.search_scroll.hide()
            if self.root_col is not None:
                self.root_col.set_size_request(320, -1)
            if self.root_scroll is not None:
                self.root_scroll.show()
        hadj = self.horizontal.get_hadjustment()
        if hadj is not None:
            hadj.set_value(0)
        if self.root_scroll is not None:
            vadj = self.root_scroll.get_vadjustment()
            if vadj is not None:
                vadj.set_value(0)
        self.resize(1, 1)
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def on_close_hide(self):
        self._cancel_hover_timer()
        self._cancel_search_timer()
        if self._context_menu is not None:
            try:
                self._context_menu.popdown()
            except Exception:
                pass
        while len(self.columns) > 1:
            self.columns.pop()[1].destroy()

    def _fire_hover(self, button, depth, directory):
        self._hover_timer = None
        if not self.get_visible() or not button.get_mapped():
            return False
        self._select(button, depth, directory)
        return False

    def _hover(self, button, _event, depth, directory):
        self._cancel_hover_timer()
        self._hover_timer = GLib.timeout_add(10, self._fire_hover, button, depth, directory)
        return False

    def _select(self, button, depth, directory):
        self._cancel_hover_timer()
        if (
            len(self.columns) > depth + 1
            and self.columns[depth + 1][0].get_menu_id() == directory.get_menu_id()
        ):
            return
        coords = button.translate_coordinates(self.column_box, 0, 0)
        if coords is not None:
            anchor_y = coords[1]
        else:
            idx = next((i for i, b in enumerate(self.columns[depth][2]) if b[0] is button), 0)
            anchor_y = idx * 32
        while len(self.columns) > depth + 1:
            self.columns.pop()[1].destroy()
        for other, _, _ in self.columns[depth][2]:
            other.get_style_context().remove_class("selected")
        button.get_style_context().add_class("selected")
        self.add_column(directory, depth + 1, anchor_y=anchor_y)
        GLib.idle_add(self._scroll_right)

    def _scroll_right(self):
        if not self.get_visible():
            return False
        adj = self.horizontal.get_hadjustment()
        if adj is not None:
            adj.set_value(max(0, adj.get_upper() - adj.get_page_size()))
        return False

    def _collect_apps(self, directory, path_parts, seen=None):
        collect_apps(directory, path_parts, self._all_apps, seen)

    def _on_search_changed(self, entry):
        self._cancel_hover_timer()
        self._cancel_search_timer()
        query = entry.get_text().strip().lower()
        if not query:
            self._apply_search("")
            return
        self._search_timer = GLib.timeout_add(50, self._apply_search_debounced)

    def _apply_search_debounced(self):
        self._search_timer = None
        if self.get_visible():
            self._apply_search(self.search.get_text().strip().lower())
        return False

    def _apply_search(self, query):
        for child in self.search_results.get_children():
            self.search_results.remove(child)
        self._first_search_app = None

        if not query:
            self.search_scroll.hide()
            if self.root_col is not None:
                self.root_col.set_size_request(320, -1)
            if self.root_scroll is not None:
                self.root_scroll.show()
            self.resize(1, 1)
            return

        while len(self.columns) > 1:
            self.columns.pop()[1].destroy()
        if self.columns:
            for other, _, _ in self.columns[0][2]:
                other.get_style_context().remove_class("selected")
        if self.root_scroll is not None:
            self.root_scroll.hide()
        if self.root_col is not None:
            self.root_col.set_size_request(360, -1)
        matches = [t for t in self._all_apps if query in t[2]][:45]
        if not matches:
            empty = Gtk.Label(label="No matching Kali tools", xalign=0.5)
            empty.get_style_context().add_class("launcher-cat-tag")
            empty.set_margin_top(16)
            empty.set_margin_bottom(16)
            self.search_results.pack_start(empty, False, False, 0)
        else:
            self._first_search_app = matches[0][0]
            for app, cat, _blob in matches:
                name = app.get_display_name() or app.get_name()
                btn = Gtk.Button()
                btn.get_style_context().add_class("launcher-row")
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                img = ronan_common.make_cached_gicon_image(app.get_icon(), size=18)
                row.pack_start(img, False, False, 0)
                lbl = Gtk.Label(label=name, xalign=0)
                lbl.set_ellipsize(Pango.EllipsizeMode.END)
                row.pack_start(lbl, True, True, 0)
                if cat:
                    cat_lbl = Gtk.Label(label=cat, xalign=1)
                    cat_lbl.set_ellipsize(Pango.EllipsizeMode.START)
                    cat_lbl.set_max_width_chars(24)
                    cat_lbl.get_style_context().add_class("launcher-cat-tag")
                    row.pack_end(cat_lbl, False, False, 0)
                btn.add(row)
                btn.connect("clicked", self._launch, app)
                btn.connect("button-press-event", self._app_button_press, app)
                self.search_results.pack_start(btn, False, False, 0)

        self.search_scroll.show()
        self.search_results.show_all()
        self.resize(1, 1)

    def _on_search_activate(self, _entry):
        if self._first_search_app is not None:
            self._launch(None, self._first_search_app)

    def _launch(self, _button, app):
        ronan_common.launch_desktop_app(app)
        self._on_close()

    def _app_button_press(self, button, event, app):
        if event.button != 3:
            return False
        app_id = app.get_id() if hasattr(app, "get_id") else None
        if not app_id:
            return True
        menu = Gtk.Menu()
        pins = ronan_common.load_pins()
        pinned = app_id in pins
        pin_item = Gtk.MenuItem(label="Unpin from Dock" if pinned else "Pin to Dock")
        pin_item.connect("activate", lambda *_: ronan_common.toggle_pin(app_id))
        menu.append(pin_item)

        launch_item = Gtk.MenuItem(label="Launch")
        launch_item.connect("activate", lambda *_: self._launch(button, app))
        menu.append(launch_item)

        menu.show_all()
        self._context_menu = menu
        menu.popup_at_pointer(event)
        return True

    def _on_window_click(self, _widget, event):
        if event.window is not self.get_window():
            return False
        cards = [col for _dir, col, _btns in self.columns]
        if not cards and self.root_col is not None:
            cards = [self.root_col]
        if not cards:
            return False
        any_real = False
        for card in cards:
            if not card.get_visible():
                continue
            coords = card.translate_coordinates(self, 0, 0)
            if coords is None:
                continue
            cx, cy = coords
            alloc = card.get_allocation()
            if alloc.width <= 1 or alloc.height <= 1:
                continue
            any_real = True
            if cx <= event.x <= cx + alloc.width and cy <= event.y <= cy + alloc.height:
                return False

        if not any_real:
            return False
        self._on_close()
        return True

    def _key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False


def main():
    lock = ronan_common.acquire_popup_lock("kali-launcher")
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

    try:
        backdrop = ronan_common.make_dismiss_backdrop(close_all)
        launcher = KaliLauncher(close_all)
    except (RuntimeError, GLib.Error) as err:
        print(f"kali-launcher: {err}", file=sys.stderr)
        lock.close()
        return 1

    windows["backdrop"] = backdrop
    windows["launcher"] = launcher
    launcher.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    launcher.show_all()
    launcher.present()
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
