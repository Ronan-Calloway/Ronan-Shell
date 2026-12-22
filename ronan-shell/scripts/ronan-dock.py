#!/usr/bin/python3
"""macOS-style bottom-center floating dock for Niri using gtk-layer-shell."""
import json
import os
import signal
import subprocess
import sys
import threading
import time

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common
import shell_config


CSS = b"""
window#ronan-dock,
window#ronan-dock-strut {
  background-color: transparent;
}
.dock-container {
    background-color: rgba(9, 8, 7, 0.98);
  background-image:
        linear-gradient(180deg, rgba(250, 189, 47, 0.12), transparent 18%, transparent 82%, rgba(190, 133, 48, 0.12));
  border: 2px solid rgba(250, 189, 47, 0.72);
    border-left: 3px solid rgba(190, 133, 48, 0.90);
    border-right: 3px solid rgba(190, 133, 48, 0.90);
  border-radius: 6px;
  box-shadow:
    inset 0 0 0 1px rgba(235, 219, 178, 0.22),
    inset 0 0 12px rgba(190, 133, 48, 0.12),
    0 3px 12px rgba(20, 12, 8, 0.42);
  padding: 2px 6px;
  transition: background-color 320ms ease, border-color 320ms ease;
}
.dock-sep {
  background-color: rgba(250, 189, 47, 0.42);
  min-width: 1px;
  min-height: 1px;
  margin: 5px 3px;
}
.dock-item {
    background-color: rgba(14, 11, 8, 0.98);
    background-image: linear-gradient(145deg, rgba(250, 189, 47, 0.08), rgba(9, 8, 7, 0.15) 58%, rgba(190, 133, 48, 0.08));
  border: 1px solid rgba(250, 189, 47, 0.16);
  box-shadow: none;
  border-radius: 5px;
  padding: 2px 3px 1px 3px;
  transition: background-color 140ms ease, border-color 140ms ease;
}
.dock-item:hover {
    background-color: rgba(74, 49, 16, 0.98);
  background-image: linear-gradient(145deg, rgba(250, 189, 47, 0.18), transparent 65%);
  border: 1px solid rgba(250, 189, 47, 0.88);
  box-shadow: inset 0 0 8px rgba(250, 189, 47, 0.18);
}
.dock-item.dragging {
    background-color: rgba(92, 60, 16, 0.98);
  border-color: #fabd2f;
  box-shadow: inset 0 0 10px rgba(250, 189, 47, 0.28);
}
.dock-dot {
  min-width: 6px;
  min-height: 3px;
  border-radius: 1px;
  background-color: transparent;
  margin-top: 2px;
  transition: background-color 320ms ease, min-width 200ms ease;
}
.dock-dot.running {
  background-color: #d8a657;
}
.dock-dot.focused {
  min-width: 18px;
    background-color: #fabd2f;
}
.android-nav-pill {
  background-color: transparent;
  border: 0;
  padding: 0 2px;
  margin: 0;
}
.android-nav-btn {
    color: #f2dfb0;
    background-color: rgba(14, 11, 8, 0.98);
    background-image: none;
    border: 1px solid rgba(250, 189, 47, 0.24);
  box-shadow: none;
  border-radius: 10px;
  min-width: 28px;
  min-height: 30px;
  padding: 0 5px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
  transition: background-color 140ms ease, color 140ms ease;
}
.android-nav-btn:hover {
    background-color: rgba(74, 49, 16, 0.98);
    color: #fabd2f;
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


AppCatalog = ronan_common.AppCatalog
BASE_ICON_SIZE = 30
MAX_ICON_SIZE = 42


class _ScaledIcon(Gtk.DrawingArea):
    """Pre-rasterized icon scaled via Cairo during dock zoom (zero per-frame SVG re-render)."""

    def __init__(self, app_info=None, fallback_name=None, base_size=30, max_size=42):
        super().__init__()
        self._px = int(base_size)
        self._surface = None
        raster_px = max(int(max_size), int(base_size), 48) * 2

        gicon = app_info.get_icon() if app_info is not None else None
        if gicon is None and fallback_name:
            theme = Gtk.IconTheme.get_default()
            for candidate in (
                fallback_name,
                fallback_name.lower(),
                fallback_name.rsplit(".", 1)[-1].lower(),
            ):
                if theme is not None and theme.has_icon(candidate):
                    gicon = Gio.ThemedIcon.new(candidate)
                    break
        if gicon is None:
            gicon = Gio.ThemedIcon.new("application-x-executable")

        pix = ronan_common.get_cached_gicon_pixbuf(gicon, size=raster_px)
        if pix is not None:
            self._surface = Gdk.cairo_surface_create_from_pixbuf(pix, 1, None)
        self.set_size_request(self._px, self._px)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    def get_pixel_size(self):
        return self._px

    def set_pixel_size(self, px):
        px = max(8, int(px))
        if px != self._px:
            self._px = px
            self.set_size_request(px, px)
            self.queue_draw()

    def _on_draw(self, _widget, cr):
        if self._surface is None:
            return False
        alloc = self.get_allocation()
        w = max(1, alloc.width)
        h = max(1, alloc.height)
        sw = float(self._surface.get_width())
        sh = float(self._surface.get_height())
        if sw <= 0 or sh <= 0:
            return False
        scale = min(w / sw, h / sh)
        dx = (w - sw * scale) / 2.0
        dy = (h - sh * scale) / 2.0
        cr.save()
        cr.translate(dx, dy)
        cr.scale(scale, scale)
        cr.set_source_surface(self._surface, 0.0, 0.0)
        cr.get_source().set_filter(cairo.FILTER_BILINEAR)
        cr.paint()
        cr.restore()
        return False


def _clear_draw(_widget, cr):
    cr.set_operator(cairo.OPERATOR_SOURCE)
    cr.set_source_rgba(0.0, 0.0, 0.0, 0.0)
    cr.paint()
    return True


def create_dock_strut(dock_pos="bottom", exclusive_px=72):
    """Invisible layer-shell surface mapped after Waybar so tiling & maximized windows clear the dock."""
    win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    win.set_name("ronan-dock-strut")
    win.set_resizable(False)
    win.set_skip_taskbar_hint(True)
    win.set_skip_pager_hint(True)
    win.set_size_request(1, 1)
    ronan_common.setup_rgba_window(win)

    GtkLayerShell.init_for_window(win)
    GtkLayerShell.set_namespace(win, "ronan-dock-strut")
    GtkLayerShell.set_layer(win, GtkLayerShell.Layer.BOTTOM)
    if dock_pos == "left":
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.BOTTOM, True)
    elif dock_pos == "right":
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.BOTTOM, True)
    else:
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_anchor(win, GtkLayerShell.Edge.RIGHT, True)
    GtkLayerShell.set_exclusive_zone(win, exclusive_px)
    GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.NONE)
    win.connect("draw", _clear_draw)
    win.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))
    win.show_all()
    return win


class RonanDock(Gtk.Window):
    def __init__(
        self,
        css_provider=None,
        catalog=None,
        register_signals=True,
        write_pid=True,
        quit_on_destroy=True,
        reload_css_cb=None,
    ):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")

        self._css_provider = css_provider
        self._quit_on_destroy = quit_on_destroy
        self._reload_css_cb = reload_css_cb
        self._niri_proc = None

        self.catalog = catalog if catalog is not None else AppCatalog()
        self.pins = ronan_common.load_pins()
        self.dock_cfg = shell_config.load_settings()["dock"]
        self.base_icon_size = max(22, min(42, int(self.dock_cfg.get("icon_size", BASE_ICON_SIZE))))
        self.zoom_max_size = max(self.base_icon_size, min(58, int(self.dock_cfg.get("zoom_max", MAX_ICON_SIZE))))
        self.magnification = bool(self.dock_cfg.get("magnification", True))
        self.show_nav_pill = bool(self.dock_cfg.get("show_nav_pill", True))
        self.dock_pos = self.dock_cfg.get("position", "bottom")
        if self.dock_pos not in ("bottom", "left", "right"):
            self.dock_pos = "bottom"
        self.windows_by_id = {}
        self._lock = threading.Lock()
        self._rebuild_pending = False
        self._context_menu = None
        self._cycle_index = {}
        self._pinned_buttons = []
        self._zoom_items = []
        self._hovered_idx = None
        self._zoom_timer = None
        self._drag_state = None
        self._strut_win = None
        self._strut_wait_id = None
        self._alive = True

        self.set_name("ronan-dock")
        self.set_title("Ronan Shell Dock")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-dock")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_exclusive_zone(self, -1)

        self.dock_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        self.dock_box.get_style_context().add_class("dock-container")
        self.add(self.dock_box)
        self.add_events(Gdk.EventMask.LEAVE_NOTIFY_MASK)
        self.connect("leave-notify-event", self._on_dock_leave)

        self._apply_dock_geometry()
        if write_pid:
            self._write_pid()
        self._load_initial_windows()
        self._rebuild_ui()

        if register_signals:
            ronan_common.unix_signal_add(signal.SIGUSR1, self._on_sigusr1)
            ronan_common.unix_signal_add(signal.SIGUSR2, self._on_sigusr2_settings)
        self.connect("destroy", self._on_destroy)
        threading.Thread(target=self._stream_niri_events, daemon=True).start()

    def _apply_dock_geometry(self):
        pos = self.dock_pos
        vertical = pos in ("left", "right")
        bar_cfg = shell_config.load_settings()["bar"]
        bar_on = bool(bar_cfg.get("enabled", True))
        bar_pos = bar_cfg.get("position", "top")
        bar_sz = int(bar_cfg.get("size", 30) or 30)
        bar_h = max(26, min(52, bar_sz))
        bar_w = bar_h

        self.dock_box.set_orientation(
            Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL
        )
        for edge in (
            GtkLayerShell.Edge.TOP,
            GtkLayerShell.Edge.BOTTOM,
            GtkLayerShell.Edge.LEFT,
            GtkLayerShell.Edge.RIGHT,
        ):
            GtkLayerShell.set_anchor(self, edge, False)
            GtkLayerShell.set_margin(self, edge, 0)

        if pos == "left":
            margin_l = 8 + (bar_w if (bar_on and bar_pos == "left") else 0)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, margin_l)
        elif pos == "right":
            margin_r = 8 + (bar_w if (bar_on and bar_pos == "right") else 0)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, margin_r)
        else:
            margin_b = 8 + (bar_h if (bar_on and bar_pos == "bottom") else 0)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, margin_b)
        self._schedule_strut_sync()
        self.resize(1, 1)

    def _recreate_strut(self):
        if getattr(self, "_strut_win", None) is not None:
            try:
                self._strut_win.destroy()
            except Exception:
                pass
            self._strut_win = None
        pos = self.dock_pos
        excl = (self.base_icon_size + 38) if pos in ("left", "right") else (self.base_icon_size + 42)
        self._strut_win = create_dock_strut(pos, excl)

    def _schedule_strut_sync(self):
        if getattr(self, "_strut_wait_id", None) is not None:
            GLib.source_remove(self._strut_wait_id)
            self._strut_wait_id = None

        bar_on = bool(shell_config.load_settings()["bar"].get("enabled", True))
        if not bar_on or not ronan_common.niri_socket():
            self._recreate_strut()
            return

        def _waybar_mapped():
            layers = ronan_common.niri_json("layers")
            return isinstance(layers, list) and any(
                isinstance(item, dict) and item.get("namespace") == "waybar"
                for item in layers
            )

        if _waybar_mapped():
            self._recreate_strut()
            return

        tries = {"n": 0}

        def _poll():
            if not self._alive:
                self._strut_wait_id = None
                return False
            tries["n"] += 1
            if _waybar_mapped() or tries["n"] >= 20:
                self._recreate_strut()
                self._strut_wait_id = None
                return False
            return True

        self._strut_wait_id = GLib.timeout_add(100, _poll)

    def _write_pid(self):
        ronan_common.ensure_dirs()
        pid_file = os.path.join(ronan_common.RUNTIME_DIR, "dock.pid")
        with open(pid_file, "w", encoding="utf-8") as fh:
            fh.write(str(os.getpid()))

    def _on_destroy(self, *_args):
        self._alive = False
        if getattr(self, "_niri_proc", None) is not None:
            try:
                self._niri_proc.terminate()
            except OSError:
                pass
            self._niri_proc = None
        if getattr(self, "_strut_wait_id", None) is not None:
            GLib.source_remove(self._strut_wait_id)
            self._strut_wait_id = None
        if getattr(self, "_strut_win", None) is not None:
            try:
                self._strut_win.destroy()
            except Exception:
                pass
            self._strut_win = None
        if getattr(self, "_quit_on_destroy", True) and Gtk.main_level() > 0:
            Gtk.main_quit()

    def _on_sigusr1(self):
        self.catalog.reload()
        self.pins = ronan_common.load_pins()
        self._schedule_rebuild()
        return True

    def _on_sigusr2_settings(self):
        if self._reload_css_cb is not None:
            self._reload_css_cb()
        elif self._css_provider is not None:
            ronan_common.load_themed_css(CSS, provider=self._css_provider)
        self.pins = ronan_common.load_pins()
        self.dock_cfg = shell_config.load_settings()["dock"]
        self.base_icon_size = max(22, min(42, int(self.dock_cfg.get("icon_size", BASE_ICON_SIZE))))
        self.zoom_max_size = max(self.base_icon_size, min(58, int(self.dock_cfg.get("zoom_max", MAX_ICON_SIZE))))
        self.magnification = bool(self.dock_cfg.get("magnification", True))
        self.show_nav_pill = bool(self.dock_cfg.get("show_nav_pill", True))
        pos = self.dock_cfg.get("position", "bottom")
        self.dock_pos = pos if pos in ("bottom", "left", "right") else "bottom"
        self._apply_dock_geometry()
        self._schedule_rebuild()
        return True

    def _load_initial_windows(self):
        wins = ronan_common.niri_json("windows")
        if isinstance(wins, list):
            with self._lock:
                self.windows_by_id = {w["id"]: w for w in wins if isinstance(w, dict) and "id" in w}

    def _schedule_rebuild(self):
        def _run():
            self._rebuild_pending = False
            if self._alive:
                self._rebuild_ui()
            return False

        if not self._rebuild_pending:
            self._rebuild_pending = True
            GLib.idle_add(_run)

    def _stream_niri_events(self):
        while self._alive:
            sock = ronan_common.niri_socket()
            if not sock:
                time.sleep(2)
                continue
            try:
                proc = subprocess.Popen(
                    ["niri", "msg", "-j", "event-stream"],
                    env=ronan_common.niri_env(),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    text=True,
                )
                self._niri_proc = proc
            except OSError:
                time.sleep(2)
                continue

            try:
                assert proc.stdout is not None
                for raw in proc.stdout:
                    if not self._alive:
                        break
                    line = raw.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if self._apply_niri_event(event):
                        self._schedule_rebuild()
            finally:
                self._niri_proc = None
                try:
                    proc.terminate()
                except OSError:
                    pass
            if self._alive:
                time.sleep(1.5)
                self._load_initial_windows()
                self._schedule_rebuild()

    def _apply_niri_event(self, event):
        if not isinstance(event, dict):
            return False
        changed = False
        with self._lock:
            if "WindowsChanged" in event:
                wins = event["WindowsChanged"].get("windows", [])
                self.windows_by_id = {
                    w["id"]: w for w in wins if isinstance(w, dict) and "id" in w
                }
                changed = True
            elif "WindowOpenedOrChanged" in event:
                w = event["WindowOpenedOrChanged"].get("window")
                if isinstance(w, dict) and "id" in w:
                    if w.get("is_focused"):
                        for existing in self.windows_by_id.values():
                            existing["is_focused"] = False
                    self.windows_by_id[w["id"]] = w
                    changed = True
            elif "WindowClosed" in event:
                wid = event["WindowClosed"].get("id")
                if wid in self.windows_by_id:
                    del self.windows_by_id[wid]
                    changed = True
            elif "WindowFocusChanged" in event:
                fid = event["WindowFocusChanged"].get("id")
                for wid, w in self.windows_by_id.items():
                    w["is_focused"] = wid == fid
                changed = True
        return changed

    def _group_windows(self):
        with self._lock:
            windows = list(self.windows_by_id.values())

        by_desktop = {}
        unpinned_groups = {}
        pinned_set = set(self.pins)

        for w in sorted(windows, key=lambda x: x.get("id", 0)):
            app_id = w.get("app_id") or ""
            matched = self.catalog.match_app_id(app_id, self.pins)
            did = matched.get_id() if matched is not None else None
            if did and did in pinned_set:
                by_desktop.setdefault(did, []).append(w)
            else:
                key = did or f"appid:{app_id or w.get('id')}"
                grp = unpinned_groups.setdefault(
                    key,
                    {"desktop_id": did, "app_info": matched, "app_id": app_id, "windows": []},
                )
                grp["windows"].append(w)
        return by_desktop, list(unpinned_groups.values())

    def _make_dock_button(self, icon_widget, tooltip, is_running, is_focused):
        btn = Gtk.Button()
        btn.get_style_context().add_class("dock-item")
        btn.set_tooltip_text(tooltip)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        vbox.set_halign(Gtk.Align.CENTER)
        vbox.pack_start(icon_widget, False, False, 0)

        dot = Gtk.Box()
        dot.set_halign(Gtk.Align.CENTER)
        dot.get_style_context().add_class("dock-dot")
        if is_focused:
            dot.get_style_context().add_class("focused")
        elif is_running:
            dot.get_style_context().add_class("running")
        vbox.pack_start(dot, False, False, 0)

        btn.add(vbox)
        btn.set_valign(Gtk.Align.CENTER if self.dock_pos in ("left", "right") else Gtk.Align.END)
        idx = len(self._zoom_items)
        self._zoom_items.append({"btn": btn, "icon": icon_widget, "cur": float(self.base_icon_size)})
        btn.add_events(Gdk.EventMask.ENTER_NOTIFY_MASK)
        btn.connect("enter-notify-event", self._on_item_enter, idx)
        return btn

    def _on_item_enter(self, _btn, _event, idx):
        if not self.magnification:
            return False
        self._hovered_idx = idx
        self._ensure_zoom_timer()
        return False

    def _on_dock_leave(self, _win, event):
        if event.detail == Gdk.NotifyType.INFERIOR:
            return False
        self._hovered_idx = None
        self._ensure_zoom_timer()
        return False

    def _ensure_zoom_timer(self):
        if self._zoom_timer is None:
            self._zoom_timer = GLib.timeout_add(16, self._step_zoom)

    def _step_zoom(self):
        if not self._alive or not self._zoom_items:
            self._zoom_timer = None
            return False
        still_moving = False
        h_idx = self._hovered_idx if self.magnification else None
        base_s = float(self.base_icon_size)
        max_s = float(self.zoom_max_size)
        for i, item in enumerate(self._zoom_items):
            if h_idx is None:
                target = base_s
            else:
                d = abs(i - h_idx)
                if d == 0:
                    target = max_s
                elif d == 1:
                    target = base_s + (max_s - base_s) * 0.5
                elif d == 2:
                    target = base_s + (max_s - base_s) * 0.18
                else:
                    target = base_s
            cur = item["cur"]
            diff = target - cur
            if abs(diff) > 0.35:
                cur += diff * 0.28
                still_moving = True
            else:
                cur = target
            item["cur"] = cur
            px = int(round(cur))
            if item["icon"].get_pixel_size() != px:
                item["icon"].set_pixel_size(px)
        if not still_moving:
            self._zoom_timer = None
            return False
        return True

    def _add_separator(self):
        sep = Gtk.Box()
        sep.get_style_context().add_class("dock-sep")
        self.dock_box.pack_start(sep, False, False, 0)

    def _rebuild_ui(self):
        if self._zoom_timer is not None:
            GLib.source_remove(self._zoom_timer)
            self._zoom_timer = None
        self._zoom_items = []
        self._hovered_idx = None
        for child in self.dock_box.get_children():
            self.dock_box.remove(child)

        # App Grid launcher button (left: Launchpad Grid, right: Categories, middle: Wofi)
        grid_icon = _ScaledIcon(
            fallback_name="view-app-grid-symbolic",
            base_size=self.base_icon_size,
            max_size=self.zoom_max_size,
        )
        grid_btn = self._make_dock_button(
            grid_icon,
            "App Grid (Right-click: Categories · Middle: Wofi)",
            False,
            False,
        )
        grid_btn.connect("button-press-event", self._on_grid_press)
        self.dock_box.pack_start(grid_btn, False, False, 0)
        self._add_separator()

        by_desktop, unpinned_groups = self._group_windows()

        # Pinned applications
        self._pinned_buttons = []
        for did in self.pins:
            app_info = self.catalog.resolve_desktop_id(did)
            if app_info is None:
                continue
            wins = by_desktop.get(did, [])
            is_running = len(wins) > 0
            is_focused = any(w.get("is_focused") for w in wins)
            name = app_info.get_display_name() or app_info.get_name() or did
            tip = f"{name} ({len(wins)})" if len(wins) > 1 else name
            btn = self._make_dock_button(
                _ScaledIcon(
                    app_info=app_info,
                    base_size=self.base_icon_size,
                    max_size=self.zoom_max_size,
                ),
                tip,
                is_running,
                is_focused,
            )
            entry = {"desktop_id": did, "app_info": app_info, "app_id": "", "windows": wins}
            btn.add_events(
                Gdk.EventMask.BUTTON_PRESS_MASK
                | Gdk.EventMask.BUTTON_RELEASE_MASK
                | Gdk.EventMask.BUTTON1_MOTION_MASK
            )
            btn.connect("button-press-event", self._on_pinned_press, did, entry)
            btn.connect("motion-notify-event", self._on_pinned_motion)
            btn.connect("button-release-event", self._on_pinned_release, entry)
            self._pinned_buttons.append((did, btn))
            self.dock_box.pack_start(btn, False, False, 0)

        # Unpinned running applications
        if unpinned_groups:
            self._add_separator()
            for grp in unpinned_groups:
                wins = grp["windows"]
                app_info = grp["app_info"]
                app_id = grp["app_id"]
                is_focused = any(w.get("is_focused") for w in wins)
                name = (
                    (app_info.get_display_name() or app_info.get_name())
                    if app_info is not None
                    else (app_id or wins[0].get("title") or "Window")
                )
                tip = f"{name} ({len(wins)})" if len(wins) > 1 else name
                btn = self._make_dock_button(
                    _ScaledIcon(
                        app_info=app_info,
                        fallback_name=app_id,
                        base_size=self.base_icon_size,
                        max_size=self.zoom_max_size,
                    ),
                    tip,
                    True,
                    is_focused,
                )
                btn.connect("clicked", lambda _b, e=grp: self._focus_or_launch(e))
                btn.connect("button-press-event", self._on_app_press, grp)
                self.dock_box.pack_start(btn, False, False, 0)

        # Android 3-button navigation (Back / Home / Recents), blended directly into dock
        if self.show_nav_pill:
            self._add_separator()
            nav_ori = Gtk.Orientation.VERTICAL if self.dock_pos in ("left", "right") else Gtk.Orientation.HORIZONTAL
            nav_pill = Gtk.Box(orientation=nav_ori, spacing=4)
            nav_pill.set_valign(Gtk.Align.CENTER)
            nav_pill.get_style_context().add_class("android-nav-pill")

            back_btn = Gtk.Button(label="◀")
            back_btn.set_tooltip_text("Back (Right-click: Close window)")
            back_btn.get_style_context().add_class("android-nav-btn")
            back_btn.connect("button-press-event", self._on_nav_back)
            nav_pill.pack_start(back_btn, False, False, 0)

            home_btn = Gtk.Button(label="■")
            home_btn.set_tooltip_text("Home (App Grid)")
            home_btn.get_style_context().add_class("android-nav-btn")
            home_btn.connect("clicked", self._on_nav_home)
            nav_pill.pack_start(home_btn, False, False, 0)

            recents_btn = Gtk.Button(label="≡")
            recents_btn.set_tooltip_text("Recents (Niri Overview)")
            recents_btn.get_style_context().add_class("android-nav-btn")
            recents_btn.connect("clicked", lambda *_: ronan_common.niri_msg("action", "toggle-overview"))
            nav_pill.pack_start(recents_btn, False, False, 0)

            self.dock_box.pack_start(nav_pill, False, False, 0)
        self.dock_box.show_all()
        self.resize(1, 1)

    def _on_nav_back(self, _btn, event):
        if event.button == 3:
            ronan_common.niri_msg("action", "close-window")
            return True
        if event.button == 1:
            closed_popup = False
            for name in ronan_common.POPUP_NAMES:
                lock_path = os.path.join(ronan_common.RUNTIME_DIR, f"popup-{name}.lock")
                if not os.path.isfile(lock_path):
                    continue
                try:
                    with open(lock_path, "r", encoding="utf-8") as fh:
                        pid = int(fh.read().strip())
                    os.kill(pid, signal.SIGTERM)
                    closed_popup = True
                except (OSError, ValueError):
                    pass
            if not closed_popup:
                ronan_common.niri_msg("action", "focus-window-previous")
            return True
        return False

    def _on_nav_home(self, _btn):
        grid = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app-grid.py")
        ronan_common.launch_detached(["/usr/bin/python3", grid])

    def _on_grid_press(self, _btn, event):
        if event.button == 1:
            grid = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app-grid.py")
            ronan_common.launch_detached(["/usr/bin/python3", grid])
            return True
        if event.button == 2:
            ronan_common.launch_detached(["wofi", "--show", "drun"])
            return True
        if event.button == 3:
            ctl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ronan-ctl")
            if os.path.isfile(ctl):
                ronan_common.launch_detached([ctl, "toggle", "launcher"])
            else:
                launcher = os.path.join(os.path.dirname(os.path.abspath(__file__)), "launcher.py")
                ronan_common.launch_detached(["/usr/bin/python3", launcher])
            return True
        return False

    def _focus_or_launch(self, entry):
        wins = entry["windows"]
        if wins:
            key = entry.get("desktop_id") or entry.get("app_id") or str(wins[0]["id"])
            ids = [w["id"] for w in wins]
            focused_idx = next((i for i, w in enumerate(wins) if w.get("is_focused")), -1)
            if focused_idx >= 0 and len(ids) > 1:
                target = ids[(focused_idx + 1) % len(ids)]
            else:
                idx = self._cycle_index.get(key, 0) % len(ids)
                target = ids[idx]
                self._cycle_index[key] = idx + 1
            ronan_common.niri_msg("action", "focus-window", "--id", str(target))
        elif entry.get("app_info") is not None:
            app_info = entry["app_info"]
            did = entry.get("desktop_id")
            if did:
                fresh = self.catalog.resolve_desktop_id(did)
                try:
                    fresh_disk = ronan_common.DesktopAppInfo.new(did)
                    if fresh_disk is not None:
                        fresh = fresh_disk
                except Exception:
                    pass
                if fresh is not None:
                    app_info = fresh
            ronan_common.launch_desktop_app(app_info)

    def _on_pinned_press(self, btn, event, desktop_id, entry):
        if event.button == 1:
            self._drag_state = {
                "desktop_id": desktop_id,
                "btn": btn,
                "start_x": event.x_root,
                "dragging": False,
            }
            return True
        return self._on_app_press(btn, event, entry)

    def _on_pinned_motion(self, btn, event):
        state = self._drag_state
        if state is None or state["btn"] is not btn:
            return False
        if not state["dragging"]:
            if abs(event.x_root - state["start_x"]) < 8:
                return False
            state["dragging"] = True
            btn.get_style_context().add_class("dragging")
            win = self.get_window()
            if win is not None:
                win.set_cursor(Gdk.Cursor.new_from_name(Gdk.Display.get_default(), "grabbing"))

        coords = btn.translate_coordinates(self.dock_box, int(event.x), int(event.y))
        if not coords:
            return True
        cx = coords[0]
        src_id = state["desktop_id"]
        src_idx = next((i for i, (d, _) in enumerate(self._pinned_buttons) if d == src_id), -1)
        if src_idx < 0:
            return True

        for tgt_idx, (tgt_id, tgt_btn) in enumerate(self._pinned_buttons):
            if tgt_idx == src_idx:
                continue
            alloc = tgt_btn.get_allocation()
            mid = alloc.x + alloc.width / 2.0
            if (src_idx < tgt_idx and cx > mid) or (src_idx > tgt_idx and cx < mid):
                # Reorder both self._pinned_buttons, self.pins, and dock_box children live
                item = self._pinned_buttons.pop(src_idx)
                self._pinned_buttons.insert(tgt_idx, item)

                pin_idx_src = self.pins.index(src_id)
                pin_idx_tgt = self.pins.index(tgt_id)
                self.pins.pop(pin_idx_src)
                self.pins.insert(pin_idx_tgt, src_id)

                children = self.dock_box.get_children()
                box_pos_tgt = children.index(tgt_btn)
                self.dock_box.reorder_child(btn, box_pos_tgt)
                break
        return True

    def _on_pinned_release(self, btn, event, entry):
        if event.button != 1:
            return False
        state = self._drag_state
        self._drag_state = None
        btn.get_style_context().remove_class("dragging")
        win = self.get_window()
        if win is not None:
            win.set_cursor(None)
        if state is not None and state["dragging"]:
            self.pins = ronan_common.save_pins(self.pins, notify_dock=False)
            return True
        self._focus_or_launch(entry)
        return True

    def _on_app_press(self, _btn, event, entry):
        if event.button == 2:
            if entry.get("app_info") is not None:
                ronan_common.launch_desktop_app(entry["app_info"])
            return True
        if event.button == 3:
            self._show_context_menu(event, entry)
            return True
        return False

    def _show_context_menu(self, event, entry):
        menu = Gtk.Menu()
        did = entry.get("desktop_id")
        app_info = entry.get("app_info")
        wins = entry.get("windows", [])

        if app_info is not None:
            new_item = Gtk.MenuItem(label="New Window")
            new_item.connect("activate", lambda *_: ronan_common.launch_desktop_app(app_info))
            menu.append(new_item)

        if did:
            pinned = did in self.pins
            pin_item = Gtk.MenuItem(label="Unpin from Dock" if pinned else "Pin to Dock")

            def _toggle(_w):
                ronan_common.toggle_pin(did)
                self.pins = ronan_common.load_pins()
                self._schedule_rebuild()

            pin_item.connect("activate", _toggle)
            menu.append(pin_item)

        if wins:
            if len(wins) == 1:
                close_item = Gtk.MenuItem(label="Close Window")
                wid = wins[0]["id"]
                close_item.connect(
                    "activate",
                    lambda *_: ronan_common.niri_msg("action", "close-window", "--id", str(wid)),
                )
                menu.append(close_item)
            else:
                for w in wins:
                    title = (w.get("title") or "Window")[:32]
                    focus_item = Gtk.MenuItem(label=f"Focus: {title}")
                    wid = w["id"]
                    focus_item.connect(
                        "activate",
                        lambda *_, target=wid: ronan_common.niri_msg(
                            "action", "focus-window", "--id", str(target)
                        ),
                    )
                    menu.append(focus_item)

        menu.show_all()
        self._context_menu = menu
        menu.popup_at_pointer(event)


def main():
    provider = ronan_common.load_themed_css(CSS)

    dock = RonanDock(css_provider=provider)
    ronan_common.install_sigterm_quit(dock.destroy)
    dock.show_all()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
