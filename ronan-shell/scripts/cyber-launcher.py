#!/usr/bin/python3
"""Lunar Cyber Command Launcher replacing Wofi in cyber-hud mode (falls back to Wofi otherwise)."""
import datetime
import json
import os
import sys
import threading
import time

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango, PangoCairo

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)
import ronan_common
import ronan_theme


PREVIEW_W = 220
PREVIEW_H = 215
PREVIEW_CACHE_PNG = os.path.join(ronan_common.CACHE_DIR, "launcher-wp-preview.png")
PREVIEW_CACHE_META = os.path.join(ronan_common.CACHE_DIR, "launcher-wp-preview.json")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp")
_SCANLINE_PAT = None
_ICON_CACHE = {}


CSS = b"""
window#ronan-cyber-launcher {
  background-color: transparent;
}
.cl-root {
  background-color: rgba(20, 22, 23, 0.88);
  color: #ebdbb2;
  border: 1px solid rgba(142, 192, 124, 0.36);
  border-top: 2px solid rgba(250, 189, 47, 0.62);
  border-radius: 6px;
  padding: 14px;
}
.cl-left-panel {
  background-color: rgba(40, 40, 40, 0.56);
  border: 1px solid rgba(142, 192, 124, 0.22);
  border-radius: 4px;
  padding: 10px;
}
.cl-tele-card {
  background-color: rgba(29, 32, 33, 0.65);
  border: 1px solid rgba(142, 192, 124, 0.20);
  border-radius: 4px;
  padding: 8px 10px;
}
.cl-clock {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 22px;
  font-weight: 800;
  letter-spacing: 1.5px;
}
.cl-tag {
  color: #8ec07c;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: bold;
  letter-spacing: 1.1px;
}
.cl-sub {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.cl-mode-btn {
  color: #bdae93;
  background-color: rgba(60, 56, 54, 0.52);
  border: 1px solid rgba(142, 192, 124, 0.22);
  border-radius: 4px;
  padding: 6px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  transition: background-color 140ms ease, border-color 140ms ease, color 140ms ease;
}
.cl-mode-btn:hover {
  background-color: rgba(254, 128, 25, 0.20);
  border-color: rgba(250, 189, 47, 0.55);
  color: #ebdbb2;
}
.cl-mode-btn.active {
  background-color: rgba(254, 128, 25, 0.26);
  border-color: #fabd2f;
  color: #fabd2f;
}
.cl-hdr {
  color: #8ec07c;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  letter-spacing: 1.4px;
}
.cl-kbd {
  color: #bdae93;
  background-color: rgba(60, 56, 54, 0.65);
  border: 1px solid rgba(142, 192, 124, 0.25);
  border-radius: 3px;
  padding: 2px 6px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 9.5px;
  font-weight: bold;
}
.cl-search {
  background-color: rgba(40, 40, 40, 0.85);
  color: #ebdbb2;
  border: 1px solid rgba(142, 192, 124, 0.32);
  border-radius: 4px;
  padding: 9px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  caret-color: #fabd2f;
}
.cl-search:focus {
  border-color: #fabd2f;
  background-color: rgba(40, 40, 40, 0.96);
}
.cl-list {
  background-color: transparent;
}
.cl-list row,
.cl-list row:hover,
.cl-list row:selected,
.cl-list row:selected:focus {
  background-color: transparent;
  background-image: none;
  outline: none;
  box-shadow: none;
  padding: 0;
}
.cl-row {
  background-color: transparent;
  border: 1px solid transparent;
  border-radius: 4px;
  padding: 6px 8px;
  margin: 1px 0;
  transition: background-color 110ms ease, border-color 110ms ease;
}
.cl-row:hover {
  background-color: rgba(60, 56, 54, 0.52);
  border-color: rgba(142, 192, 124, 0.30);
}
.cl-list row:selected .cl-row,
.cl-row.selected {
  background-color: rgba(254, 128, 25, 0.22);
  border-color: #fabd2f;
}
.cl-app-name {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  font-weight: bold;
}
.cl-app-desc {
  color: #bdae93;
  font-size: 10.5px;
}
.cl-wp-btn {
  background-color: rgba(40, 40, 40, 0.68);
  border: 1.5px solid rgba(142, 192, 124, 0.24);
  border-radius: 4px;
  padding: 3px;
  transition: border-color 140ms ease, background-color 140ms ease;
}
.cl-wp-btn:hover {
  border-color: #fabd2f;
  background-color: rgba(254, 128, 25, 0.18);
}
.cl-wp-btn.active {
  border-color: #8ec07c;
  background-color: rgba(142, 192, 124, 0.22);
}
scrollbar slider {
  background-color: rgba(142, 192, 124, 0.34);
  border-radius: 2px;
  min-width: 4px;
}
"""


def _get_scanline_pat():
    global _SCANLINE_PAT
    if _SCANLINE_PAT is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2, 4)
        pcr = cairo.Context(surf)
        pcr.set_source_rgba(0.337, 0.831, 0.867, 0.05)
        pcr.rectangle(0, 0, 2, 1)
        pcr.fill()
        pat = cairo.SurfacePattern(surf)
        pat.set_extend(cairo.EXTEND_REPEAT)
        _SCANLINE_PAT = pat
    return _SCANLINE_PAT


def _draw_corner_brackets(cr, w, h, aqua_rgb, sec_rgb, leg=10.0):
    cr.save()
    cr.set_line_width(1.6)
    cr.set_line_cap(cairo.LINE_CAP_SQUARE)
    cr.set_source_rgba(*aqua_rgb, 0.88)

    cr.move_to(1.0, 1.0 + leg)
    cr.line_to(1.0, 1.0)
    cr.line_to(1.0 + leg, 1.0)

    cr.move_to(w - 1.0 - leg, 1.0)
    cr.line_to(w - 1.0, 1.0)
    cr.line_to(w - 1.0, 1.0 + leg)

    cr.move_to(1.0, h - 1.0 - leg)
    cr.line_to(1.0, h - 1.0)
    cr.line_to(1.0 + leg, h - 1.0)

    cr.move_to(w - 1.0 - leg, h - 1.0)
    cr.line_to(w - 1.0, h - 1.0)
    cr.line_to(w - 1.0, h - 1.0 - leg)
    cr.stroke()

    cr.set_source_rgba(*sec_rgb, 0.92)
    cr.rectangle(1.0, 1.0, 3.0, 3.0)
    cr.rectangle(w - 4.0, h - 4.0, 3.0, 3.0)
    cr.fill()
    cr.restore()


_WP_PREVIEW_MEM = {"path": None, "mtime": None, "pix": None}


def _load_cached_wp_preview(wp_path):
    """Return a cached 220x215 rounded preview pixbuf for `wp_path`."""
    if not wp_path or not os.path.isfile(wp_path):
        return None
    real = os.path.realpath(wp_path)
    try:
        mtime = int(os.path.getmtime(real))
    except OSError:
        mtime = 0

    if (
        _WP_PREVIEW_MEM["path"] == real
        and _WP_PREVIEW_MEM["mtime"] == mtime
        and _WP_PREVIEW_MEM["pix"] is not None
    ):
        return _WP_PREVIEW_MEM["pix"]

    try:
        if os.path.isfile(PREVIEW_CACHE_META) and os.path.isfile(PREVIEW_CACHE_PNG):
            with open(PREVIEW_CACHE_META, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            if meta.get("path") == real and meta.get("mtime") == mtime:
                pix = GdkPixbuf.Pixbuf.new_from_file(PREVIEW_CACHE_PNG)
                _WP_PREVIEW_MEM["path"] = real
                _WP_PREVIEW_MEM["mtime"] = mtime
                _WP_PREVIEW_MEM["pix"] = pix
                return pix
    except (OSError, json.JSONDecodeError, GLib.Error):
        pass

    pix = ronan_common.rounded_pixbuf(real, PREVIEW_W, PREVIEW_H, radius=4)
    if pix is not None:
        _WP_PREVIEW_MEM["path"] = real
        _WP_PREVIEW_MEM["mtime"] = mtime
        _WP_PREVIEW_MEM["pix"] = pix
        ronan_common.ensure_dirs()
        try:
            pix.savev(PREVIEW_CACHE_PNG, "png", [], [])
            with open(PREVIEW_CACHE_META, "w", encoding="utf-8") as fh:
                json.dump({"path": real, "mtime": mtime}, fh)
        except (OSError, GLib.Error):
            pass
    return pix


def _make_cached_icon(gicon, size=28):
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
    img = Gtk.Image.new_from_gicon(gicon or Gio.ThemedIcon.new("application-x-executable"), Gtk.IconSize.LARGE_TOOLBAR)
    img.set_pixel_size(size)
    return img


def _discover_wallpapers(limit=36):
    found = []
    seen = set()
    cur = ronan_common.get_current_wallpaper()
    if cur and os.path.isfile(cur):
        real = os.path.realpath(cur)
        seen.add(real)
        found.append(cur)
    for folder in ronan_common.load_wallpaper_dirs():
        if not os.path.isdir(folder):
            continue
        try:
            names = sorted(os.listdir(folder))
        except OSError:
            continue
        for name in names:
            if not name.lower().endswith(IMAGE_EXTS):
                continue
            full = os.path.join(folder, name)
            if not os.path.isfile(full):
                continue
            real = os.path.realpath(full)
            if real not in seen:
                seen.add(real)
                found.append(full)
            if len(found) >= limit:
                return found
    return found


def _read_quick_telemetry():
    mem_pct = 0
    try:
        total = avail = 0
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail = int(line.split()[1])
                if total and avail:
                    break
        if total > 0:
            mem_pct = int(round(100.0 * max(0, total - avail) / total))
    except (OSError, ValueError):
        pass

    load1 = "0.0"
    try:
        with open("/proc/loadavg", "r", encoding="utf-8") as fh:
            load1 = fh.read().split()[0]
    except (OSError, IndexError):
        pass

    ws_label = "WS 01"
    wss = ronan_common.niri_json("workspaces")
    if isinstance(wss, list):
        for w in wss:
            if isinstance(w, dict) and w.get("is_focused"):
                ws_label = f"WS {int(w.get('idx', 1)):02d}"
                break
    return ws_label, mem_pct, load1


class DesktopPreviewCanvas(Gtk.DrawingArea):
    """Live wallpaper + desktop HUD wireframe preview with brief open glitch sweep."""

    def __init__(self, initial_wp):
        super().__init__()
        self.set_size_request(PREVIEW_W, PREVIEW_H)
        self._wp_pix = _load_cached_wp_preview(initial_wp)
        self._glitch_progress = 0.0
        self._glitch_timer = None
        self.connect("draw", self._on_draw)
        self.connect("map", lambda *_: GLib.idle_add(self._start_glitch_idle))
        self.connect("destroy", self._stop_timer)

    def _start_glitch_idle(self):
        if self.get_mapped():
            self.trigger_glitch()
        return False

    def set_wallpaper(self, path):
        def worker():
            pix = _load_cached_wp_preview(path)
            if pix is not None:
                GLib.idle_add(self._apply_pix, pix)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_pix(self, pix):
        self._wp_pix = pix
        self.trigger_glitch()
        return False

    def _stop_timer(self, *_args):
        if self._glitch_timer is not None:
            GLib.source_remove(self._glitch_timer)
            self._glitch_timer = None

    def trigger_glitch(self):
        self._stop_timer()
        self._glitch_progress = 0.01

        def step():
            self._glitch_progress += 0.125  # ~8 frames @ 30ms = 240ms
            if self._glitch_progress >= 1.0:
                self._glitch_progress = 1.0
                self._glitch_timer = None
                self.queue_draw()
                return False
            self.queue_draw()
            return True

        self._glitch_timer = GLib.timeout_add(30, step)

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w < 20 or h < 20:
            return False

        t = ronan_theme.get_theme()
        deep = ronan_theme.hex_to_rgb_float(t["bg_deep"])
        aq = ronan_theme.hex_to_rgb_float(t["aqua"])
        acc = ronan_theme.hex_to_rgb_float(t["accent"])
        sec = ronan_theme.hex_to_rgb_float(t["secondary"])
        red = ronan_theme.hex_to_rgb_float(t["red"])

        # Background wallpaper
        cr.set_source_rgba(*deep, 0.96)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        if self._wp_pix is not None:
            Gdk.cairo_set_source_pixbuf(cr, self._wp_pix, 0, 0)
            cr.paint()

        # Subtle HUD vignette + scanline texture
        cr.set_source_rgba(*deep, 0.18)
        cr.rectangle(0, 0, w, h)
        cr.fill()
        cr.set_source(_get_scanline_pat())
        cr.rectangle(0, 0, w, h)
        cr.fill()

        # Mini Desktop Wireframe (Split Top Bar + Left/Right Widgets + Bottom Cyber Deck)
        # Split Top Bar pods
        cr.set_source_rgba(*deep, 0.85)
        cr.rectangle(6, 5, 68, 8)
        cr.rectangle(w / 2.0 - 20, 5, 40, 8)
        cr.rectangle(w - 74, 5, 68, 8)
        cr.fill()
        cr.set_source_rgba(*sec, 0.82)
        cr.rectangle(w / 2.0 - 20, 12.2, 40, 1.0)
        cr.fill()

        # Left HUD cards wireframe
        cr.set_source_rgba(*deep, 0.56)
        cr.set_line_width(0.8)
        for ry, rh in ((20, 26), (50, 32), (86, 26)):
            cr.rectangle(7, ry, 42, rh)
            cr.fill_preserve()
            cr.set_source_rgba(*aq, 0.45)
            cr.stroke()
            cr.set_source_rgba(*deep, 0.56)

        # Right HUD cards wireframe
        for ry, rh in ((20, 36), (60, 44), (108, 22)):
            cr.rectangle(w - 53, ry, 46, rh)
            cr.fill_preserve()
            cr.set_source_rgba(*aq, 0.45)
            cr.stroke()
            cr.set_source_rgba(*deep, 0.56)

        # Tiny bottom Cyber Deck dock
        cr.set_source_rgba(*deep, 0.82)
        cr.rectangle(w / 2.0 - 52, h - 18, 104, 11)
        cr.fill_preserve()
        cr.set_source_rgba(*aq, 0.55)
        cr.stroke()
        cr.set_source_rgba(*sec, 0.90)
        cr.rectangle(w / 2.0 - 52, h - 18, 104, 1.0)
        cr.fill()

        # Brief cyber glitch & scan-beam reveal on open (0% CPU once p >= 1.0)
        p = self._glitch_progress
        if 0.0 < p < 1.0:
            if p < 0.48:
                phase = int(p * 24)
                slices = (
                    (0.18 + 0.08 * (phase % 3), 8.0, aq),
                    (0.46 + 0.06 * ((phase + 1) % 3), 10.0, red),
                    (0.72 - 0.05 * (phase % 2), 6.0, sec),
                )
                for y_frac, sh, col in slices:
                    sy = h * y_frac
                    cr.set_source_rgba(*col, 0.32 * (1.0 - p))
                    cr.rectangle(0, sy, w, sh)
                    cr.fill()
            beam_y = p * h
            grad = cairo.LinearGradient(0, max(0.0, beam_y - 26.0), 0, beam_y + 2.0)
            grad.add_color_stop_rgba(0.0, *acc, 0.0)
            grad.add_color_stop_rgba(0.7, *aq, 0.38 * (1.0 - p * 0.4))
            grad.add_color_stop_rgba(1.0, *sec, 0.88 * (1.0 - p * 0.3))
            cr.set_source(grad)
            cr.rectangle(0, max(0.0, beam_y - 26.0), w, 28.0)
            cr.fill()

        # Preview badge & border
        cr.set_source_rgba(*deep, 0.78)
        cr.rectangle(6, h - 35, 116, 13)
        cr.fill()
        layout = PangoCairo.create_layout(cr)
        layout.set_font_description(Pango.FontDescription.from_string("JetBrainsMono Nerd Font Bold 7.5"))
        layout.set_text("DESKTOP // PREVIEW", -1)
        cr.set_source_rgba(*sec, 0.95)
        cr.move_to(10, h - 34)
        PangoCairo.show_layout(cr, layout)

        _draw_corner_brackets(cr, w, h, aq, sec, leg=9.0)
        return False


class CyberLauncher(Gtk.Window):
    def __init__(self, on_close, precollected_apps=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._alive = True
        self._mode = "apps"
        self._apps = []
        self._filtered_apps = []
        self._wp_buttons = {}
        self._wps_loaded = False
        self._pop_gen = 0
        self._pop_timer = None

        self.set_name("ronan-cyber-launcher")
        self.set_title("Ronan Shell Cyber Launcher")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-cyber-launcher")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", self._on_destroy)
        self._load_apps(precollected_apps)
        self._build_ui()
        self._populate_apps("")
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def on_open(self):
        if self._mode != "apps":
            self._set_mode("apps")
        if self.search.get_text():
            self.search.set_text("")
        self.search.grab_focus()

    def on_close_hide(self):
        self._pop_gen += 1
        if self._pop_timer is not None:
            GLib.source_remove(self._pop_timer)
            self._pop_timer = None

    def _on_destroy(self, *_args):
        self._alive = False
        if self._pop_timer is not None:
            GLib.source_remove(self._pop_timer)
            self._pop_timer = None

    def _load_apps(self, precollected_apps=None):
        if precollected_apps is not None:
            self._apps = list(precollected_apps)
            return
        pins = set(ronan_common.load_pins())
        apps = [a for a in Gio.AppInfo.get_all() if a.should_show()]
        apps.sort(
            key=lambda a: (
                0 if (a.get_id() or "") in pins else 1,
                (a.get_display_name() or a.get_name() or "").lower(),
            )
        )
        self._apps = apps

    def _build_ui(self):
        self.root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.root.set_size_request(732, 462)
        self.root.get_style_context().add_class("cl-root")
        self.root.connect_after("draw", self._draw_root_overlay)
        self.add(self.root)

        # Left column: Live Wallpaper / Desktop Preview + Telemetry + Mode Toggle
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        left.set_size_request(242, -1)
        left.get_style_context().add_class("cl-left-panel")

        self.preview = DesktopPreviewCanvas(ronan_common.get_current_wallpaper())
        left.pack_start(self.preview, False, False, 0)

        tele = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        tele.get_style_context().add_class("cl-tele-card")
        now = datetime.datetime.now()
        t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        clk = Gtk.Label(label=now.strftime("%H:%M"), xalign=0)
        clk.get_style_context().add_class("cl-clock")
        t_row.pack_start(clk, False, False, 0)

        tag = Gtk.Label(label="MOONLIT // HUD", xalign=1)
        tag.get_style_context().add_class("cl-tag")
        t_row.pack_end(tag, False, False, 0)
        tele.pack_start(t_row, False, False, 0)

        ws, mem_pct, load1 = _read_quick_telemetry()
        sub = Gtk.Label(label=f"{now.strftime('%d %b')} · {ws.replace(' ', '')} · RAM {mem_pct}% · {load1}", xalign=0)
        sub.get_style_context().add_class("cl-sub")
        sub.set_ellipsize(Pango.EllipsizeMode.END)
        sub.set_max_width_chars(34)
        tele.pack_start(sub, False, False, 0)
        left.pack_start(tele, False, False, 0)

        mode_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        mode_row.set_homogeneous(True)
        self.apps_mode_btn = Gtk.Button(label="󰀻 APPS")
        self.apps_mode_btn.get_style_context().add_class("cl-mode-btn")
        self.apps_mode_btn.get_style_context().add_class("active")
        self.apps_mode_btn.connect("clicked", lambda *_: self._set_mode("apps"))

        self.wp_mode_btn = Gtk.Button(label="󰸉 WALLPAPERS")
        self.wp_mode_btn.get_style_context().add_class("cl-mode-btn")
        self.wp_mode_btn.connect("clicked", lambda *_: self._set_mode("wallpapers"))
        mode_row.pack_start(self.apps_mode_btn, True, True, 0)
        mode_row.pack_start(self.wp_mode_btn, True, True, 0)
        left.pack_end(mode_row, False, False, 0)
        self.root.pack_start(left, False, False, 0)

        # Right column: Search & Results Stack
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        right.set_size_request(448, -1)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.hdr_lbl = Gtk.Label(label="SYS.LAUNCH // COMMAND DECK", xalign=0)
        self.hdr_lbl.get_style_context().add_class("cl-hdr")
        hdr.pack_start(self.hdr_lbl, True, True, 0)

        self.count_lbl = Gtk.Label(label="0", xalign=1)
        self.count_lbl.get_style_context().add_class("cl-sub")
        hdr.pack_end(self.count_lbl, False, False, 0)

        tab_hint = Gtk.Label(label="TAB: Mode")
        tab_hint.get_style_context().add_class("cl-kbd")
        hdr.pack_end(tab_hint, False, False, 0)

        esc_hint = Gtk.Label(label="ESC")
        esc_hint.get_style_context().add_class("cl-kbd")
        hdr.pack_end(esc_hint, False, False, 0)
        right.pack_start(hdr, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(150)

        # Page 1: Searchable Apps List
        apps_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("> Search applications, tools, utilities...")
        self.search.get_style_context().add_class("cl-search")
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)
        apps_page.pack_start(self.search, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_kinetic_scrolling(True)
        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self.listbox.get_style_context().add_class("cl-list")
        self.listbox.connect("row-activated", self._on_row_activated)
        scroll.add(self.listbox)
        apps_page.pack_start(scroll, True, True, 0)
        self.stack.add_named(apps_page, "apps")

        # Page 2: Wallpaper Switcher with Live Preview
        wp_scroll = Gtk.ScrolledWindow()
        wp_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        wp_scroll.set_kinetic_scrolling(True)
        self.wp_flow = Gtk.FlowBox()
        self.wp_flow.set_valign(Gtk.Align.START)
        self.wp_flow.set_homogeneous(True)
        self.wp_flow.set_min_children_per_line(3)
        self.wp_flow.set_max_children_per_line(3)
        self.wp_flow.set_column_spacing(8)
        self.wp_flow.set_row_spacing(8)
        self.wp_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        wp_scroll.add(self.wp_flow)
        self.stack.add_named(wp_scroll, "wallpapers")

        right.pack_start(self.stack, True, True, 0)
        self.root.pack_start(right, True, True, 0)

    @staticmethod
    def _draw_root_overlay(widget, cr):
        alloc = widget.get_allocation()
        w, h = alloc.width, alloc.height
        if w < 40 or h < 40:
            return False
        t = ronan_theme.get_theme()
        aq = ronan_theme.hex_to_rgb_float(t["aqua"])
        sec = ronan_theme.hex_to_rgb_float(t["secondary"])
        cr.save()
        cr.rectangle(1, 1, w - 2, h - 2)
        cr.clip()
        cr.set_source(_get_scanline_pat())
        cr.paint()
        cr.restore()
        _draw_corner_brackets(cr, w, h, aq, sec, leg=11.0)
        return False

    def _set_mode(self, mode):
        self._mode = mode
        self.stack.set_visible_child_name(mode)
        if mode == "apps":
            self.apps_mode_btn.get_style_context().add_class("active")
            self.wp_mode_btn.get_style_context().remove_class("active")
            self.hdr_lbl.set_text("SYS.LAUNCH // COMMAND DECK")
            self.count_lbl.set_text(f"{len(self._filtered_apps)} apps")
            self.search.grab_focus()
        else:
            self.wp_mode_btn.get_style_context().add_class("active")
            self.apps_mode_btn.get_style_context().remove_class("active")
            self.hdr_lbl.set_text("SYS.WALL // DESKTOP PREVIEWER")
            self._ensure_wallpapers_loaded()

    def _ensure_wallpapers_loaded(self):
        if self._wps_loaded:
            self.count_lbl.set_text(f"{len(self._wp_buttons)} wallpapers")
            return
        self._wps_loaded = True
        wps = _discover_wallpapers(36)
        cur = os.path.realpath(ronan_common.get_current_wallpaper() or "")
        self.count_lbl.set_text(f"{len(wps)} wallpapers")

        for path in wps:
            btn = Gtk.Button()
            btn.set_tooltip_text(os.path.basename(path))
            btn.get_style_context().add_class("cl-wp-btn")
            if cur and os.path.realpath(path) == cur:
                btn.get_style_context().add_class("active")
            ph = Gtk.Box()
            ph.set_size_request(132, 76)
            btn.add(ph)
            btn.connect("clicked", self._select_wallpaper, path)
            self.wp_flow.add(btn)
            self._wp_buttons[path] = btn
        self.wp_flow.show_all()

        def load_thumbs():
            for path in wps:
                if not self._alive:
                    return
                pix = ronan_common.rounded_pixbuf(path, 132, 76, radius=4)
                if pix is not None:
                    GLib.idle_add(self._set_wp_thumb, path, pix)

        threading.Thread(target=load_thumbs, daemon=True).start()

    def _set_wp_thumb(self, path, pix):
        if not self._alive:
            return False
        btn = self._wp_buttons.get(path)
        if btn is None:
            return False
        ch = btn.get_child()
        if ch is not None:
            btn.remove(ch)
        img = Gtk.Image.new_from_pixbuf(pix)
        btn.add(img)
        img.show()
        return False

    def _select_wallpaper(self, clicked_btn, path):
        for b in self._wp_buttons.values():
            b.get_style_context().remove_class("active")
        clicked_btn.get_style_context().add_class("active")
        self.preview.set_wallpaper(path)
        threading.Thread(target=ronan_common.apply_wallpaper, args=(path,), daemon=True).start()

    def _append_app_row(self, app):
        row = Gtk.ListBoxRow()
        row._app = app
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.get_style_context().add_class("cl-row")

        ico = _make_cached_icon(app.get_icon(), size=28)
        box.pack_start(ico, False, False, 0)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        col.set_valign(Gtk.Align.CENTER)
        name_lbl = Gtk.Label(label=app.get_display_name() or app.get_name() or "App", xalign=0)
        name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        name_lbl.set_max_width_chars(34)
        name_lbl.get_style_context().add_class("cl-app-name")
        col.pack_start(name_lbl, False, False, 0)

        desc_txt = (app.get_description() or app.get_id() or "").strip()
        if desc_txt:
            desc_lbl = Gtk.Label(label=desc_txt, xalign=0)
            desc_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            desc_lbl.set_max_width_chars(38)
            desc_lbl.get_style_context().add_class("cl-app-desc")
            col.pack_start(desc_lbl, False, False, 0)

        box.pack_start(col, True, True, 0)
        row.add(box)
        self.listbox.add(row)
        row.show_all()

    def _populate_apps(self, query):
        self._pop_gen += 1
        gen = self._pop_gen
        if self._pop_timer is not None:
            GLib.source_remove(self._pop_timer)
            self._pop_timer = None

        for ch in self.listbox.get_children():
            self.listbox.remove(ch)

        q = query.strip().lower()
        matches = []
        for app in self._apps:
            name = app.get_display_name() or app.get_name() or ""
            desc = app.get_description() or ""
            did = app.get_id() or ""
            if not q or q in f"{name} {desc} {did}".lower():
                matches.append(app)
            if len(matches) >= 60:
                break

        self._filtered_apps = matches
        self.count_lbl.set_text(f"{len(matches)} apps")

        head_n = min(12, len(matches))
        for app in matches[:head_n]:
            self._append_app_row(app)
        self.listbox.show_all()
        first = self.listbox.get_row_at_index(0)
        if first is not None:
            self.listbox.select_row(first)

        if head_n >= len(matches):
            return

        state = {"i": head_n}

        def _append_chunk():
            if not self._alive or gen != self._pop_gen:
                self._pop_timer = None
                return False
            end = min(state["i"] + 8, len(matches))
            while state["i"] < end:
                self._append_app_row(matches[state["i"]])
                state["i"] += 1
            if state["i"] >= len(matches):
                self._pop_timer = None
                return False
            return True

        self._pop_timer = GLib.timeout_add(35, _append_chunk)

    def _on_search_changed(self, entry):
        self._populate_apps(entry.get_text())

    def _on_search_activate(self, _entry):
        row = self.listbox.get_selected_row() or self.listbox.get_row_at_index(0)
        if row is not None:
            self._launch_app(row._app)

    def _on_row_activated(self, _lb, row):
        if row is not None:
            self._launch_app(row._app)

    def _launch_app(self, app):
        ronan_common.launch_desktop_app(app)
        self._on_close()

    def _step_selection(self, delta):
        n = len(self._filtered_apps)
        if n <= 0:
            return
        cur = self.listbox.get_selected_row()
        idx = cur.get_index() if cur is not None else 0
        nxt_idx = max(0, min(n - 1, idx + delta))
        nxt = self.listbox.get_row_at_index(nxt_idx)
        if nxt is not None:
            self.listbox.select_row(nxt)
            nxt.grab_focus()
            self.search.grab_focus()
            self.search.set_position(-1)

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        if event.keyval == Gdk.KEY_Tab:
            self._set_mode("wallpapers" if self._mode == "apps" else "apps")
            return True
        if self._mode == "apps":
            if event.keyval == Gdk.KEY_Down:
                self._step_selection(1)
                return True
            if event.keyval == Gdk.KEY_Up:
                self._step_selection(-1)
                return True
        return False


def main():
    if "--standalone" not in sys.argv:
        import socket as _sock

        _sp = ronan_common.runtime_path("popups.sock")
        if os.path.exists(_sp):
            _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
            try:
                _s.settimeout(1.5)
                _s.connect(_sp)
                _s.sendall(b"toggle cyber-launcher\n")
                if _s.recv(128).startswith(b"ok"):
                    return 0
            except OSError:
                pass
            finally:
                try:
                    _s.close()
                except OSError:
                    pass

    lock = ronan_common.acquire_popup_lock("cyber-launcher")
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

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    popup = CyberLauncher(close_all)
    windows["backdrop"] = backdrop
    windows["popup"] = popup
    popup.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    popup.show_all()
    popup.present()
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
