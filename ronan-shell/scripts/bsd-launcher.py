#!/usr/bin/python3
"""Hierarchical side-by-side FreeBSD (bsdctl) Apps launcher with real-time VM app sync & X11 backend."""
import os
import sys
import threading
import time

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _s.sendall(b"toggle bsd-launcher\n")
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
import bsd_common
import ronan_common


CSS = b"""
window#ronan-bsd-launcher {
  background-color: transparent;
}
window#ronan-bsd-launcher viewport,
window#ronan-bsd-launcher scrolledwindow {
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
}
.launcher-panel {
  background-color: rgba(18, 22, 30, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(251, 73, 52, 0.34);
  border-radius: 14px;
  padding: 10px;
}
.launcher-col {
  background-color: transparent;
  border-right: 1px solid rgba(235, 219, 178, 0.14);
  padding-right: 6px;
}
.launcher-heading {
  color: #fb4934;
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
  background-color: rgba(251, 73, 52, 0.18);
  color: #fb4934;
}
.launcher-arrow {
  color: #bdae93;
  font-weight: bold;
}
.launcher-search {
  background-color: rgba(24, 30, 42, 0.86);
  color: #ebdbb2;
  border: 1px solid rgba(251, 73, 52, 0.30);
  border-radius: 10px;
  padding: 6px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  caret-color: #fb4934;
}
.launcher-search:focus {
  border-color: #fb4934;
  background-color: rgba(24, 30, 42, 0.96);
}
.launcher-cat-tag {
  color: #bdae93;
  font-size: 10.5px;
}
.bsd-status-up {
  color: #b8bb26;
  font-size: 10px;
}
.bsd-status-down {
  color: #665c54;
  font-size: 10px;
}
.term-btn {
  color: #b8bb26;
  background-color: rgba(184, 187, 38, 0.12);
  border: 0;
  border-radius: 8px;
  padding: 6px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
}
.term-btn:hover {
  background-color: rgba(184, 187, 38, 0.24);
}
.act-btn {
  color: #ebdbb2;
  background-color: rgba(24, 30, 42, 0.82);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 8px;
  padding: 5px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 600;
}
.act-btn:hover {
  background-color: rgba(251, 73, 52, 0.18);
  color: #fb4934;
}
.sync-pill {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  padding: 0 4px;
}
"""


class BsdLauncher(Gtk.Window):
    def __init__(self, on_close, auto_refresh=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")
        self._on_close = on_close
        self._alive = True
        self._search_timer = None
        self._last_refresh_at = 0.0
        self._instances = bsd_common.load_cached_instances()
        self._vm_apps = {vm["name"]: bsd_common.load_cached_apps(vm["name"]) for vm in self._instances}
        self._selected_vm = None
        self._selected_cat = None
        self._columns = []
        self._first_search_entry = None

        self.set_name("ronan-bsd-launcher")
        self.set_title("Ronan Shell FreeBSD Apps")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-bsd-launcher")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, 260)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._on_destroy)

        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geom = monitor.get_geometry()
        self.max_width = max(320, geom.width - 300)
        self.max_height = max(220, geom.height - 160)

        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel.get_style_context().add_class("launcher-panel")
        self.anim_widget = self.panel
        self.add(self.anim_widget)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search FreeBSD apps (X11 seamless)...")
        self.search.get_style_context().add_class("launcher-search")
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)
        top_bar.pack_start(self.search, True, True, 0)

        self.sync_btn = Gtk.Button(label="↻")
        self.sync_btn.set_tooltip_text("Rescan installed FreeBSD apps now")
        self.sync_btn.get_style_context().add_class("act-btn")
        self.sync_btn.connect("clicked", lambda *_: self._refresh_live_async(force=True))
        top_bar.pack_end(self.sync_btn, False, False, 0)
        self.panel.pack_start(top_bar, False, False, 0)

        self.horizontal = Gtk.ScrolledWindow()
        self.horizontal.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.horizontal.set_propagate_natural_width(True)
        self.horizontal.set_propagate_natural_height(True)
        self.horizontal.set_max_content_width(self.max_width)
        self.horizontal.set_max_content_height(self.max_height + 48)
        self.panel.pack_start(self.horizontal, True, True, 0)

        self.column_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.horizontal.add(self.column_box)

        self.search_scroll = Gtk.ScrolledWindow()
        self.search_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.search_scroll.set_size_request(380, -1)
        self.search_scroll.set_max_content_height(self.max_height + 24)
        self.search_scroll.set_propagate_natural_height(True)
        self.search_scroll.set_no_show_all(True)
        self.search_results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.search_scroll.add(self.search_results)
        self.panel.pack_start(self.search_scroll, True, True, 0)

        cached_apps = sum(len(self._vm_apps.get(vm["name"], [])) for vm in self._instances)
        lbl_txt = (
            f"Cached: {cached_apps} apps across {len(self._instances)} VM · Click ↻ to rescan"
            if self._instances
            else "No cached FreeBSD instances — scanning..."
        )
        self.sync_lbl = Gtk.Label(label=lbl_txt, xalign=0)
        self.sync_lbl.get_style_context().add_class("sync-pill")
        self.panel.pack_start(self.sync_lbl, False, False, 0)

        self._rebuild_columns(auto_expand=True)
        if not self._instances:
            GLib.idle_add(lambda: (self._refresh_live_async(force=False), False)[1])
        if auto_refresh:
            GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def _cancel_search_timer(self):
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None

    def _on_destroy(self, *_args):
        self._alive = False
        self._cancel_search_timer()

    def on_open(self):
        self._cancel_search_timer()
        fresh_inst = bsd_common.load_cached_instances()
        fresh_apps = {vm["name"]: bsd_common.load_cached_apps(vm["name"]) for vm in fresh_inst}
        changed = (fresh_inst != self._instances) or (fresh_apps != self._vm_apps) or (not self._columns)
        self._instances = fresh_inst
        self._vm_apps = fresh_apps
        if self.search.get_text():
            self.search.set_text("")
        else:
            self.search_scroll.hide()
            self.horizontal.show()
            if changed:
                self._rebuild_columns(auto_expand=True)
        if not self._instances:
            GLib.idle_add(lambda: (self._refresh_live_async(force=False), False)[1])
        self.resize(1, 1)
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def on_close_hide(self):
        self._cancel_search_timer()

    def _refresh_live_async(self, force=False):
        now = time.monotonic()
        if not force and now - self._last_refresh_at < 30:
            return False
        self._last_refresh_at = now
        if self._alive:
            self.sync_lbl.set_text("Scanning FreeBSD instances in real time...")

        def worker():
            fresh_vms = bsd_common.list_bsd_instances()
            updated_apps = dict(self._vm_apps)
            total_apps = 0
            for vm in fresh_vms:
                vname = vm["name"]
                if vm.get("running"):
                    scanned = bsd_common.scan_bsd_apps_live(vname)
                    if scanned is not None:
                        updated_apps[vname] = scanned
                elif vname not in updated_apps:
                    updated_apps[vname] = bsd_common.load_cached_apps(vname)
                total_apps += len(updated_apps.get(vname, []))

            def apply_ui():
                if not self._alive:
                    return False
                changed = (fresh_vms != self._instances) or (updated_apps != self._vm_apps)
                self._instances = fresh_vms
                self._vm_apps = updated_apps
                running_cnt = sum(1 for v in fresh_vms if v.get("running"))
                self.sync_lbl.set_text(
                    f"Live sync: {total_apps} apps across {len(fresh_vms)} VM ({running_cnt} running) · X11 seamless"
                )
                if changed or not self._columns:
                    if self.search.get_text().strip():
                        self._on_search_changed(self.search)
                    else:
                        self._rebuild_columns(auto_expand=True)
                for vm in fresh_vms:
                    if vm.get("running"):
                        vname = vm["name"]
                        bsd_common.sync_missing_icons_async(
                            vname,
                            self._vm_apps.get(vname, []),
                            on_done=lambda: GLib.idle_add(self._on_icons_synced),
                        )
                return False

            GLib.idle_add(apply_ui)

        threading.Thread(target=worker, daemon=True).start()

    def _on_icons_synced(self):
        if not self._alive:
            return False
        if self.search.get_text().strip():
            self._on_search_changed(self.search)
        else:
            self._rebuild_columns(auto_expand=True)
        return False

    def _clear_columns(self):
        while self._columns:
            self._columns.pop()[1].destroy()

    def _rebuild_columns(self, auto_expand=False):
        self._clear_columns()
        self._add_root_column()
        if auto_expand and self._instances:
            target_name = self._selected_vm or next(
                (v["name"] for v in self._instances if v.get("default")),
                self._instances[0]["name"],
            )
            vm_obj = next((v for v in self._instances if v["name"] == target_name), self._instances[0])
            row_btn = next((b for b, v in self._columns[0][2] if v["name"] == vm_obj["name"]), None)
            if row_btn is not None:
                self._select_vm(row_btn, vm_obj, restore_cat=self._selected_cat)

    def _add_root_column(self):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.get_style_context().add_class("launcher-col")
        col.set_size_request(215, -1)

        hdr = Gtk.Label(label="  FreeBSD VMs", xalign=0)
        hdr.get_style_context().add_class("launcher-heading")
        col.pack_start(hdr, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(self.max_height)
        scroll.set_propagate_natural_height(True)
        col.pack_start(scroll, True, True, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(rows)

        buttons = []
        if not self._instances:
            lbl = Gtk.Label(label="No FreeBSD instances\n(run bsdctl create)", xalign=0)
            lbl.get_style_context().add_class("launcher-cat-tag")
            rows.pack_start(lbl, False, False, 6)
        else:
            for vm in self._instances:
                btn = Gtk.Button()
                btn.get_style_context().add_class("launcher-row")
                box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

                ico = Gtk.Label(label="")
                box.pack_start(ico, False, False, 0)

                title = f"{vm['name']}*" if vm.get("default") else vm["name"]
                tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
                lbl = Gtk.Label(label=title, xalign=0)
                sub = Gtk.Label(label=f"{len(self._vm_apps.get(vm['name'], []))} apps · {vm.get('ssh', '')}", xalign=0)
                sub.get_style_context().add_class("launcher-cat-tag")
                tbox.pack_start(lbl, False, False, 0)
                tbox.pack_start(sub, False, False, 0)
                box.pack_start(tbox, True, True, 0)

                dot = Gtk.Label(label="●" if vm.get("running") else "○")
                dot.get_style_context().add_class("bsd-status-up" if vm.get("running") else "bsd-status-down")
                box.pack_end(dot, False, False, 0)

                arr = Gtk.Label(label="›")
                arr.get_style_context().add_class("launcher-arrow")
                box.pack_end(arr, False, False, 0)

                btn.add(box)
                btn.connect("clicked", lambda b, v=vm: self._select_vm(b, v))
                btn.connect("enter-notify-event", lambda b, _e, v=vm: (self._select_vm(b, v), False)[1])
                rows.pack_start(btn, False, False, 0)
                buttons.append((btn, vm))

        self.column_box.pack_start(col, False, False, 0)
        self._columns.append(("root", col, buttons))
        col.show_all()
        self.resize(1, 1)

    def _select_vm(self, btn, vm, restore_cat=None):
        vname = vm["name"]
        key = f"vm:{vname}"
        if len(self._columns) > 1 and self._columns[1][0] == key and restore_cat is None:
            return
        self._selected_vm = vname
        while len(self._columns) > 1:
            self._columns.pop()[1].destroy()
        for other, _ in self._columns[0][2]:
            other.get_style_context().remove_class("selected")
        btn.get_style_context().add_class("selected")

        apps = self._vm_apps.get(vname, [])
        by_cat = {}
        for a in apps:
            by_cat.setdefault(a.get("category", "Other"), []).append(a)
        subdirs = [{"name": cat, "apps": sorted(by_cat[cat], key=lambda x: x["name"].lower())} for cat in sorted(by_cat.keys())]
        if apps:
            subdirs.insert(0, {"name": "All Apps", "apps": sorted(apps, key=lambda x: x["name"].lower())})

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        col.get_style_context().add_class("launcher-col")
        col.set_size_request(238, -1)

        state_txt = "Running" if vm.get("running") else "Stopped"
        hdr = Gtk.Label(label=f"  {vname} ({state_txt})", xalign=0)
        hdr.get_style_context().add_class("launcher-heading")
        col.pack_start(hdr, False, False, 0)

        tbtn = Gtk.Button(label=f"󰞷  Open {vname} Terminal")
        tbtn.get_style_context().add_class("term-btn")
        tbtn.connect("clicked", lambda *_: (bsd_common.open_bsd_terminal(vname), self._on_close()))
        col.pack_start(tbtn, False, False, 0)

        p_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        pbtn = Gtk.Button(label="󰐥  Stop VM" if vm.get("running") else "󰐥  Start VM")
        pbtn.get_style_context().add_class("act-btn")
        pbtn.connect("clicked", lambda *_: self._toggle_power(vname, vm.get("running", False)))
        p_row.pack_start(pbtn, True, True, 0)

        grid_btn = Gtk.Button(label="󰀻  Grid")
        grid_btn.get_style_context().add_class("act-btn")
        grid_btn.connect("clicked", self._open_bsd_grid)
        p_row.pack_start(grid_btn, False, False, 0)
        col.pack_start(p_row, False, False, 2)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(self.max_height - 70)
        scroll.set_propagate_natural_height(True)
        col.pack_start(scroll, True, True, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(rows)

        buttons = []
        if not subdirs:
            empty = Gtk.Label(
                label="VM stopped — click Start VM or Rescan" if not vm.get("running") else "No .desktop apps found",
                xalign=0,
            )
            empty.get_style_context().add_class("launcher-cat-tag")
            rows.pack_start(empty, False, False, 8)
        else:
            for sub in subdirs:
                b = self._make_cat_row(sub["name"], len(sub["apps"]))
                b.connect("clicked", lambda btn_w, s=sub: self._select_category(btn_w, vname, s))
                b.connect("enter-notify-event", lambda btn_w, _e, s=sub: (self._select_category(btn_w, vname, s), False)[1])
                rows.pack_start(b, False, False, 0)
                buttons.append((b, sub))

        self.column_box.pack_start(col, False, False, 0)
        self._columns.append((key, col, buttons))
        col.show_all()

        if subdirs:
            target_cat = restore_cat or subdirs[0]["name"]
            match = next(((b, s) for b, s in buttons if s["name"] == target_cat), buttons[0])
            self._select_category(match[0], vname, match[1])
        self.resize(1, 1)
        GLib.idle_add(self._scroll_right)

    def _select_category(self, btn, vm_name, sub):
        key = f"cat:{vm_name}:{sub['name']}"
        if len(self._columns) > 2 and self._columns[2][0] == key:
            return
        self._selected_cat = sub["name"]
        while len(self._columns) > 2:
            self._columns.pop()[1].destroy()
        for other, _ in self._columns[1][2]:
            other.get_style_context().remove_class("selected")
        btn.get_style_context().add_class("selected")

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.get_style_context().add_class("launcher-col")
        col.set_size_request(264, -1)

        hdr = Gtk.Label(label=f"{sub['name']} ({len(sub['apps'])})", xalign=0)
        hdr.get_style_context().add_class("launcher-heading")
        col.pack_start(hdr, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(self.max_height)
        scroll.set_propagate_natural_height(True)
        col.pack_start(scroll, True, True, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(rows)

        buttons = []
        for app in sub["apps"]:
            b = self._make_app_row(app)
            b.connect("clicked", lambda *_, a=app, v=vm_name: self._launch(v, a))
            rows.pack_start(b, False, False, 0)
            buttons.append((b, app))

        self.column_box.pack_start(col, False, False, 0)
        self._columns.append((key, col, buttons))
        col.show_all()
        self.resize(1, 1)
        GLib.idle_add(self._scroll_right)

    def _make_cat_row(self, label_text, count):
        btn = Gtk.Button()
        btn.get_style_context().add_class("launcher-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ico_map = {
            "All Apps": "view-app-grid-symbolic",
            "Security": "security-high-symbolic",
            "Development": "applications-development-symbolic",
            "Network": "applications-internet-symbolic",
            "System": "applications-system-symbolic",
            "Graphics": "applications-graphics-symbolic",
            "Multimedia": "applications-multimedia-symbolic",
            "Office": "applications-office-symbolic",
            "Settings": "preferences-system-symbolic",
            "Utilities": "applications-utilities-symbolic",
        }
        img = ronan_common.make_app_icon(fallback_name=ico_map.get(label_text, "folder-symbolic"), size=18)
        box.pack_start(img, False, False, 0)

        lbl = Gtk.Label(label=label_text, xalign=0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(lbl, True, True, 0)

        cnt = Gtk.Label(label=str(count))
        cnt.get_style_context().add_class("launcher-cat-tag")
        box.pack_end(cnt, False, False, 0)

        arr = Gtk.Label(label="›")
        arr.get_style_context().add_class("launcher-arrow")
        box.pack_end(arr, False, False, 0)
        btn.add(box)
        return btn

    def _make_app_row(self, app):
        btn = Gtk.Button()
        btn.get_style_context().add_class("launcher-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        img = bsd_common.make_bsd_app_icon(app.get("icon"), size=20, terminal=app.get("terminal", False))
        box.pack_start(img, False, False, 0)

        lbl = Gtk.Label(label=app["name"], xalign=0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(lbl, True, True, 0)

        tag = Gtk.Label(label="TTY" if app.get("terminal") else "X11")
        tag.get_style_context().add_class("launcher-cat-tag")
        box.pack_end(tag, False, False, 0)
        btn.add(box)
        return btn

    def _toggle_power(self, vname, running):
        self.sync_lbl.set_text(f"{'Stopping' if running else 'Starting'} FreeBSD VM '{vname}'...")
        bsd_common.start_or_stop_vm(vname, running, on_done=lambda: GLib.idle_add(self._refresh_live_async, True))

    def _open_bsd_grid(self, *_):
        grid = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bsd-app-grid.py")
        ronan_common.launch_detached(["/usr/bin/python3", grid])
        self._on_close()

    def _launch(self, vm_name, app):
        bsd_common.launch_bsd_app(vm_name, app)
        self._on_close()

    def _scroll_right(self):
        if not self._alive or not self.get_visible():
            return False
        adj = self.horizontal.get_hadjustment()
        if adj is not None:
            adj.set_value(adj.get_upper())
        return False

    def _on_search_changed(self, entry):
        self._cancel_search_timer()
        q = entry.get_text().strip().lower()
        if not q:
            self._apply_search("")
            return
        self._search_timer = GLib.timeout_add(50, self._apply_search_debounced)

    def _apply_search_debounced(self):
        self._search_timer = None
        if self._alive and self.get_visible():
            self._apply_search(self.search.get_text().strip().lower())
        return False

    def _apply_search(self, q):
        if not q:
            self.search_scroll.hide()
            self.horizontal.show()
            self._first_search_entry = None
            self.resize(1, 1)
            return

        self.horizontal.hide()
        self.search_scroll.show()
        for child in self.search_results.get_children():
            self.search_results.remove(child)

        matches = []
        for vm in self._instances:
            vname = vm["name"]
            for a in self._vm_apps.get(vname, []):
                hay = f"{a['name']} {a.get('exec', '')} {a.get('category', '')} {vname}".lower()
                if q in hay:
                    matches.append((vname, a))

        self._first_search_entry = matches[0] if matches else None
        for vname, app in matches[:35]:
            btn = Gtk.Button()
            btn.get_style_context().add_class("launcher-row")
            box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            img = bsd_common.make_bsd_app_icon(app.get("icon"), size=20, terminal=app.get("terminal", False))
            box.pack_start(img, False, False, 0)
            lbl = Gtk.Label(label=app["name"], xalign=0)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            box.pack_start(lbl, True, True, 0)
            sub = Gtk.Label(label=f"{vname} · {app.get('category', 'Other')}")
            sub.get_style_context().add_class("launcher-cat-tag")
            box.pack_end(sub, False, False, 0)
            btn.add(box)
            btn.connect("clicked", lambda *_, v=vname, a=app: self._launch(v, a))
            self.search_results.pack_start(btn, False, False, 0)

        if not matches:
            empty = Gtk.Label(label="No matching FreeBSD applications", xalign=0)
            empty.get_style_context().add_class("launcher-cat-tag")
            self.search_results.pack_start(empty, False, False, 8)

        self.search_results.show_all()
        self.resize(1, 1)

    def _on_search_activate(self, _entry):
        if self._first_search_entry is not None:
            vname, app = self._first_search_entry
            self._launch(vname, app)

    def _key_press(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False


def main():
    lock = ronan_common.acquire_popup_lock("bsd-launcher")
    if lock is None:
        return 0

    ronan_common.load_themed_css(CSS)

    closed = {"done": False}
    windows = {}

    def destroy_all():
        for w in windows.values():
            try:
                w.destroy()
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

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    win = BsdLauncher(close_all)
    windows["backdrop"] = backdrop
    windows["win"] = win
    win.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    win.show_all()
    win.present()
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

