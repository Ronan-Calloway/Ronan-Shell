#!/usr/bin/python3
"""Fullscreen macOS/GNOME-style App Grid dedicated to FreeBSD (bsdctl) applications via X11 backend."""
import os
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bsd_common
import ronan_common


CSS = b"""
window#ronan-bsd-app-grid {
  background-color: transparent;
}
.launchpad-bg {
  background-color: rgba(29, 32, 33, 0.80);
  color: #ebdbb2;
  padding: 26px 42px 24px 42px;
}
.lp-title {
  color: #fb4934;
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
  border: 1px solid rgba(251, 73, 52, 0.30);
  border-radius: 99px;
  padding: 9px 18px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  caret-color: #fb4934;
}
.lp-search:focus {
  border-color: #fb4934;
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
  background-color: rgba(251, 73, 52, 0.22);
  border-color: #fb4934;
  color: #fb4934;
}
.bsd-status-pill {
  color: #b8bb26;
  background-color: rgba(184, 187, 38, 0.12);
  border: 1px solid rgba(184, 187, 38, 0.30);
  border-radius: 99px;
  padding: 5px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 600;
}
.bsd-status-pill.stopped {
  color: #bdae93;
  background-color: rgba(102, 92, 84, 0.25);
  border-color: rgba(189, 174, 147, 0.22);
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
  background-color: rgba(251, 73, 52, 0.16);
  color: #ebdbb2;
}
.cat-pill.active {
  background-color: #fb4934;
  border-color: #fb4934;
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
  background-color: rgba(251, 73, 52, 0.30);
  border-radius: 99px;
  min-width: 5px;
  min-height: 5px;
  margin: 2px;
}
scrollbar slider:hover {
  background-color: rgba(251, 73, 52, 0.65);
}
.grid-tile {
  background: transparent;
  border: 2px solid transparent;
  box-shadow: none;
  border-radius: 18px;
  padding: 12px 8px;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.grid-tile:hover,
.grid-tile:focus {
  background-color: rgba(251, 73, 52, 0.12);
  border-color: rgba(251, 73, 52, 0.35);
}
.grid-tile-label {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 500;
}
.grid-tile-sub {
  color: #928374;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 9.5px;
}
"""


class BsdAppGrid(Gtk.Window):
    def __init__(self, on_close):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")
        self._on_close = on_close
        self._alive = True
        self._instances = bsd_common.load_cached_instances()
        self._vm_apps = {vm["name"]: bsd_common.load_cached_apps(vm["name"]) for vm in self._instances}
        self._active_vm = self._pick_default_vm()
        self._active_category = "All"
        self._query = ""
        self._first_app = None
        self._cat_pills = {}
        self._vm_pills = {}

        self.set_name("ronan-bsd-app-grid")
        self.set_title("FreeBSD App Grid")
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-bsd-app-grid")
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
        self.connect("destroy", lambda *_: setattr(self, "_alive", False))
        self._build_ui()
        self._rebuild_pills()
        self._render_grid()
        GLib.idle_add(lambda: (self._refresh_live_async(), False)[1])
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def _pick_default_vm(self):
        if not self._instances:
            return "default"
        for vm in self._instances:
            if vm.get("default"):
                return vm["name"]
        return self._instances[0]["name"]

    def _build_ui(self):
        self.overlay = Gtk.Overlay()
        self.anim_widget = ronan_common.setup_popup_anim(self.overlay)
        self.add(self.anim_widget)

        bg_click = Gtk.EventBox()
        bg_click.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        bg_click.connect("button-press-event", self._on_bg_press)
        self.overlay.add(bg_click)

        main_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        main_box.get_style_context().add_class("launchpad-bg")
        bg_click.add(main_box)

        # Header Row
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        title_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        bsd_ico = ronan_common.make_app_icon(fallback_name="distributor-logo-freebsd", size=24)
        title_box.pack_start(bsd_ico, False, False, 0)
        title_lbl = Gtk.Label(label="FreeBSD App Grid")
        title_lbl.get_style_context().add_class("lp-title")
        title_box.pack_start(title_lbl, False, False, 0)
        self.count_lbl = Gtk.Label(label="")
        self.count_lbl.get_style_context().add_class("lp-count")
        title_box.pack_start(self.count_lbl, False, False, 0)
        header.pack_start(title_box, False, False, 0)

        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search FreeBSD applications (X11 seamless)...")
        self.search.get_style_context().add_class("lp-search")
        self.search.set_size_request(380, -1)
        self.search.set_halign(Gtk.Align.CENTER)
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)
        header.pack_start(self.search, True, True, 0)

        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.vm_status_pill = Gtk.Label(label="Syncing...")
        self.vm_status_pill.get_style_context().add_class("bsd-status-pill")
        actions.pack_start(self.vm_status_pill, False, False, 0)

        rescan_btn = Gtk.Button(label="↻ Rescan")
        rescan_btn.get_style_context().add_class("lp-action-btn")
        rescan_btn.connect("clicked", lambda *_: self._refresh_live_async())
        actions.pack_start(rescan_btn, False, False, 0)

        shell_btn = Gtk.Button(label="󰞷 Shell")
        shell_btn.get_style_context().add_class("lp-action-btn")
        shell_btn.connect("clicked", lambda *_: (bsd_common.open_bsd_terminal(self._active_vm), self._on_close()))
        actions.pack_start(shell_btn, False, False, 0)

        close_btn = Gtk.Button(label="✕")
        close_btn.get_style_context().add_class("lp-action-btn")
        close_btn.connect("clicked", lambda *_: self._on_close())
        actions.pack_start(close_btn, False, False, 0)
        header.pack_end(actions, False, False, 0)
        main_box.pack_start(header, False, False, 0)

        # Instance + Category Filter Pill Bars
        self.cat_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.cat_bar.set_halign(Gtk.Align.CENTER)
        main_box.pack_start(self.cat_bar, False, False, 0)

        # Scrolled FlowBox Grid
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        main_box.pack_start(scroll, True, True, 0)

        self.flow = Gtk.FlowBox()
        self.flow.set_valign(Gtk.Align.START)
        self.flow.set_halign(Gtk.Align.CENTER)
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_max_children_per_line(7)
        self.flow.set_min_children_per_line(3)
        self.flow.set_row_spacing(18)
        self.flow.set_column_spacing(22)
        self.flow.set_homogeneous(True)
        scroll.add(self.flow)

    def _current_apps(self):
        return list(self._vm_apps.get(self._active_vm, []))

    def _rebuild_pills(self):
        for child in self.cat_bar.get_children():
            self.cat_bar.remove(child)
        self._cat_pills.clear()
        self._vm_pills.clear()

        if len(self._instances) > 1:
            for vm in self._instances:
                vn = vm["name"]
                b = Gtk.Button(label=f" {vn}")
                b.get_style_context().add_class("cat-pill")
                if vn == self._active_vm:
                    b.get_style_context().add_class("active")
                b.connect("clicked", lambda *_, name=vn: self._select_vm(name))
                self._vm_pills[vn] = b
                self.cat_bar.pack_start(b, False, False, 0)

        apps = self._current_apps()
        cats = ["All"] + sorted({a.get("category", "Other") for a in apps if a.get("category")})
        if self._active_category not in cats:
            self._active_category = "All"

        for cat in cats:
            b = Gtk.Button(label=cat)
            b.get_style_context().add_class("cat-pill")
            if cat == self._active_category:
                b.get_style_context().add_class("active")
            b.connect("clicked", lambda *_, c=cat: self._select_category(c))
            self._cat_pills[cat] = b
            self.cat_bar.pack_start(b, False, False, 0)
        self.cat_bar.show_all()

        vm_obj = next((v for v in self._instances if v["name"] == self._active_vm), None)
        sctx = self.vm_status_pill.get_style_context()
        sctx.remove_class("stopped")
        if vm_obj and vm_obj.get("running"):
            self.vm_status_pill.set_text(f"● {self._active_vm} · Running")
        else:
            self.vm_status_pill.set_text(f"○ {self._active_vm} · Stopped")
            sctx.add_class("stopped")

    def _select_vm(self, vm_name):
        self._active_vm = vm_name
        self._active_category = "All"
        self._rebuild_pills()
        self._render_grid()

    def _select_category(self, cat):
        self._active_category = cat
        for c, b in self._cat_pills.items():
            ctx = b.get_style_context()
            if c == cat:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        self._render_grid()

    def _refresh_live_async(self):
        def worker():
            fresh_vms = bsd_common.list_bsd_instances()
            updated_apps = dict(self._vm_apps)
            for vm in fresh_vms:
                vname = vm["name"]
                if vm.get("running"):
                    scanned = bsd_common.scan_bsd_apps_live(vname)
                    if scanned is not None:
                        updated_apps[vname] = scanned
                elif vname not in updated_apps:
                    updated_apps[vname] = bsd_common.load_cached_apps(vname)

            def apply_ui():
                if not self._alive:
                    return False
                changed = (fresh_vms != self._instances) or (updated_apps != self._vm_apps)
                self._instances = fresh_vms
                self._vm_apps = updated_apps
                if not any(v["name"] == self._active_vm for v in fresh_vms):
                    self._active_vm = self._pick_default_vm()
                if changed or not self.flow.get_children():
                    self._rebuild_pills()
                    self._render_grid()
                else:
                    self._rebuild_pills()
                for vm in fresh_vms:
                    if vm.get("running"):
                        bsd_common.sync_missing_icons_async(
                            vm["name"],
                            updated_apps.get(vm["name"], []),
                            on_done=lambda: GLib.idle_add(self._render_grid),
                        )
                return False

            GLib.idle_add(apply_ui)

        threading.Thread(target=worker, daemon=True).start()

    def _render_grid(self):
        if not self._alive:
            return False
        for child in self.flow.get_children():
            self.flow.remove(child)

        apps = self._current_apps()
        q = self._query.strip().lower()
        filtered = []
        for a in apps:
            if self._active_category != "All" and a.get("category", "Other") != self._active_category:
                continue
            if q:
                hay = f"{a['name']} {a.get('exec', '')} {a.get('category', '')}".lower()
                if q not in hay:
                    continue
            filtered.append(a)

        self._first_app = filtered[0] if filtered else None
        self.count_lbl.set_text(f"{len(filtered)} apps · X11 seamless")

        if not filtered:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            msg = "Searching / scanning FreeBSD VM..." if not apps else "No matching FreeBSD applications"
            lbl = Gtk.Label(label=msg)
            lbl.get_style_context().add_class("lp-count")
            box.pack_start(lbl, False, False, 16)
            self.flow.add(box)
            self.flow.show_all()
            return False

        for app in filtered:
            btn = Gtk.Button()
            btn.get_style_context().add_class("grid-tile")
            btn.set_size_request(132, 128)
            btn.set_tooltip_text(f"{app['name']}\n{app.get('exec', '')}\nLaunch in {self._active_vm} (X11)")

            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            vbox.set_valign(Gtk.Align.CENTER)
            ico = bsd_common.make_bsd_app_icon(app.get("icon"), size=56, terminal=app.get("terminal", False))
            vbox.pack_start(ico, False, False, 0)

            lbl = Gtk.Label(label=app["name"])
            lbl.get_style_context().add_class("grid-tile-label")
            lbl.set_max_width_chars(15)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            lbl.set_justify(Gtk.Justification.CENTER)
            vbox.pack_start(lbl, False, False, 0)

            sub = Gtk.Label(label="TTY" if app.get("terminal") else app.get("category", "FreeBSD"))
            sub.get_style_context().add_class("grid-tile-sub")
            vbox.pack_start(sub, False, False, 0)

            btn.add(vbox)
            btn.connect("clicked", lambda *_, a=app: self._launch(a))
            self.flow.add(btn)

        self.flow.show_all()
        return False

    def _launch(self, app):
        bsd_common.launch_bsd_app(self._active_vm, app)
        self._on_close()

    def _on_search_changed(self, entry):
        self._query = entry.get_text()
        self._render_grid()

    def _on_search_activate(self, _entry):
        if self._first_app is not None:
            self._launch(self._first_app)

    def _on_bg_press(self, _w, event):
        if event.button == 1:
            self._on_close()
            return True
        return False

    def _key_press(self, _w, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False


def main():
    lock = ronan_common.acquire_popup_lock("bsd-app-grid")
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
        if "win" in windows:
            ronan_common.animate_popup_close(windows["win"], windows["win"].anim_widget, destroy_all, 110)
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    win = BsdAppGrid(close_all)
    windows["win"] = win
    win.connect("destroy", lambda *_: destroy_all())

    ronan_common.animate_popup_open(win, win.anim_widget, 130)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
