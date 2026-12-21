#!/usr/bin/python3
"""Rayin RPG · Golden Glass center dashboard (Spotify-only media experience)."""
import argparse
import calendar
import datetime
import hashlib
import math
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, Pango, PangoCairo

try:
    from PIL import Image, ImageEnhance, ImageFilter, ImageOps
except Exception:  # pragma: no cover
    Image = ImageEnhance = ImageFilter = ImageOps = None

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import ronan_common
import ronan_theme
import spotify_media
import center_popup_classic as classic

CSS = b""

PAGES = [
    ("dashboard", "Dashboard", "󰕮", "tab-dashboard"),
    ("calendar", "Kalender", "󰃭", "tab-calendar"),
    ("weather", "Cuaca", "󰖐", "tab-weather"),
    ("media", "Spotify", "󰓇", "tab-media"),
    ("monitor", "Monitor", "󰓅", "tab-monitor"),
    ("wallpapers", "Wallpaper", "󰸉", "tab-wallpapers"),
]

PAGE_SUBTITLES = {
    "dashboard": "Ringkasan sistem, cuaca, kalender & Spotify",
    "calendar": "Kalender Nasional & agenda libur Indonesia",
    "weather": "Cuaca terkini & prakiraan 5 hari",
    "media": "Spotify · album art, visualizer & lirik sinkron",
    "monitor": "CPU, GPU, RAM, SSD & proses aktif",
    "wallpapers": "Koleksi wallpaper Niri",
}

_WALL_THUMB_CACHE = {}
_WALL_THUMB_SIZE = (248, 140)
_LAST_MEDIA_STATE = None
_LAST_MONITOR_STATE = None

PLAY_ICON = "󰐊"
PAUSE_ICON = "󰏤"
PREV_ICON = "󰒮"
NEXT_ICON = "󰒭"
SHUFFLE_ICON = "󰒝"
REPEAT_ICON = "󰑗"
REPEAT_ONE_ICON = "󰑘"


def _hex_rgb(value, fallback=(1.0, 1.0, 1.0)):
    try:
        raw = (value or "").lstrip("#")
        if len(raw) == 3:
            raw = "".join(ch * 2 for ch in raw)
        if len(raw) >= 6:
            return (
                int(raw[0:2], 16) / 255.0,
                int(raw[2:4], 16) / 255.0,
                int(raw[4:6], 16) / 255.0,
            )
    except (ValueError, TypeError):
        pass
    return fallback


def _rounded_path(cr, x, y, w, h, r):
    r = max(0.0, min(float(r), w / 2.0, h / 2.0))
    pi = math.pi
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -pi / 2.0, 0)
    cr.arc(x + w - r, y + h - r, r, 0, pi / 2.0)
    cr.arc(x + r, y + h - r, r, pi / 2.0, pi)
    cr.arc(x + r, y + r, r, pi, 1.5 * pi)
    cr.close_path()


def _fade_in(widget, steps=8, interval=28):
    """Smoothly fade a widget in for fresh-track / fresh-page transitions."""
    if widget is None:
        return
    try:
        widget.set_opacity(0.0)
    except Exception:
        return
    state = {"step": 0}

    def _tick():
        state["step"] += 1
        try:
            widget.set_opacity(min(1.0, state["step"] / float(steps)))
        except Exception:
            return False
        return state["step"] < steps

    GLib.timeout_add(interval, _tick)


def _prepare_blurred_art(src_path, art_url, target_w=640, target_h=460):
    """Create a small blurred/darkened cover image for the ambient backdrop."""
    if Image is None or not src_path or not art_url or not os.path.isfile(src_path):
        return ""
    try:
        os.makedirs(spotify_media.ART_CACHE_DIR, exist_ok=True)
        key = hashlib.sha1(art_url.encode("utf-8")).hexdigest()
        out = os.path.join(spotify_media.ART_CACHE_DIR, f"blur-{key}.png")
        try:
            if os.path.isfile(out) and os.path.getmtime(out) >= os.path.getmtime(src_path):
                return out
        except OSError:
            pass
        im = Image.open(src_path).convert("RGB")
        im = ImageOps.fit(im, (target_w, target_h), method=Image.LANCZOS, centering=(0.5, 0.5))
        im = im.filter(ImageFilter.GaussianBlur(radius=28))
        im = ImageEnhance.Color(im).enhance(1.16)
        im = ImageEnhance.Brightness(im).enhance(0.72)
        tmp = out + f".tmp.{os.getpid()}"
        im.save(tmp, "PNG")
        os.replace(tmp, out)
        return out
    except Exception:
        return ""


class CavaVisualizer(Gtk.DrawingArea):
    """40-bar 30 fps cava spectrum overlaid on album art, active only while playing."""

    def __init__(self, bars=40, height=54):
        super().__init__()
        self._bars = bars
        self._height = height
        self._levels = [0.0] * bars
        self._targets = [0.0] * bars
        self._active = False
        self._alive = True
        self._proc = None
        self._conf_path = None
        self._starting = False
        self._tick_id = 0
        self._frame_pending = False
        self._latest_frame = None
        theme = ronan_theme.get_theme()
        self._accent = _hex_rgb(theme.get("accent"), (0.96, 0.75, 0.34))
        self._green = _hex_rgb(theme.get("green"), (0.55, 0.71, 0.50))
        self._blue = _hex_rgb(theme.get("blue"), (0.48, 0.54, 0.76))
        self._deep = _hex_rgb(theme.get("bg_deep"), (0.09, 0.09, 0.15))
        self._text = _hex_rgb(theme.get("text_bright"), (0.98, 0.97, 0.95))
        self.set_size_request(-1, height)
        self.set_halign(Gtk.Align.FILL)
        self.set_valign(Gtk.Align.END)
        self.set_margin_start(6)
        self.set_margin_end(6)
        self.set_margin_bottom(6)
        self.connect("draw", self._on_draw)
        self.connect("destroy", lambda *_: self.stop())

    def set_active(self, active):
        active = bool(active) and bool(shutil.which("cava"))
        if active == self._active:
            return
        self._active = active
        if active:
            # Defer process spawn so page transitions never wait on fork/exec.
            GLib.idle_add(self._deferred_start)
            if not self._tick_id:
                self._tick_id = GLib.timeout_add(33, self._tick)
        else:
            self._stop_cava()
            if self._tick_id:
                GLib.source_remove(self._tick_id)
                self._tick_id = 0
            self._targets = [0.0] * self._bars
            self._levels = [0.0] * self._bars
            self.queue_draw()

    def _deferred_start(self):
        if self._alive and self._active:
            self._start_cava()
        return False

    def stop(self):
        self._alive = False
        self._active = False
        self._stop_cava()
        if self._tick_id:
            try:
                GLib.source_remove(self._tick_id)
            except Exception:
                pass
            self._tick_id = 0

    def _start_cava(self):
        if self._proc is not None or self._starting:
            return
        self._starting = True
        cfg = (
            "[general]\n"
            f"bars = {self._bars}\n"
            "framerate = 30\n"
            "autosens = 1\n"
            "[output]\n"
            "method = raw\n"
            "raw_target = /dev/stdout\n"
            "data_format = binary\n"
            "bit_format = 8bit\n"
            "[smoothing]\n"
            "monstercat = 1\n"
        )

        def spawn():
            conf_path = None
            proc = None
            try:
                with tempfile.NamedTemporaryFile("w", suffix="-cava.conf", delete=False) as fh:
                    fh.write(cfg)
                    conf_path = fh.name
                proc = subprocess.Popen(
                    ["cava", "-p", conf_path],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                proc = None
            GLib.idle_add(self._on_cava_spawned, conf_path, proc)

        threading.Thread(target=spawn, daemon=True).start()

    def _on_cava_spawned(self, conf_path, proc):
        self._starting = False
        if proc is None or not self._alive or not self._active:
            if proc is not None:
                try:
                    proc.terminate()
                except OSError:
                    pass
            if conf_path and os.path.isfile(conf_path):
                try:
                    os.unlink(conf_path)
                except OSError:
                    pass
            return False
        self._conf_path = conf_path
        self._proc = proc
        threading.Thread(target=self._read_loop, args=(proc,), daemon=True).start()
        return False

    def _stop_cava(self):
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                proc.terminate()
            except OSError:
                pass
            threading.Thread(target=self._reap_cava, args=(proc,), daemon=True).start()
        if self._conf_path and os.path.isfile(self._conf_path):
            try:
                os.unlink(self._conf_path)
            except OSError:
                pass
        self._conf_path = None

    @staticmethod
    def _reap_cava(proc):
        try:
            proc.wait(timeout=0.6)
        except subprocess.SubprocessError:
            try:
                proc.kill()
                proc.wait(timeout=0.3)
            except (OSError, subprocess.SubprocessError):
                pass
        try:
            if proc.stdout is not None:
                proc.stdout.close()
        except OSError:
            pass

    def _read_loop(self, proc):
        stream = proc.stdout
        if stream is None:
            return
        frame_len = self._bars
        pending = False
        try:
            while self._alive and proc is self._proc:
                data = stream.read(frame_len)
                if not data:
                    break
                if len(data) < frame_len:
                    continue
                # Coalesce frames so a slow GTK frame never queues idle callbacks.
                if self._frame_pending:
                    self._latest_frame = bytes(data)
                    continue
                self._frame_pending = True
                self._latest_frame = bytes(data)
                GLib.idle_add(self._flush_frame, proc)
        except (OSError, ValueError):
            pass

    def _flush_frame(self, proc):
        self._frame_pending = False
        data = self._latest_frame
        self._latest_frame = None
        if not self._alive or proc is not self._proc or not self._active or data is None:
            return False
        self._targets = [min(1.0, b / 255.0) for b in data[: self._bars]]
        return False

    def _tick(self):
        if not self._alive or not self._active:
            self._tick_id = 0
            return False
        changed = False
        for i in range(self._bars):
            tgt = self._targets[i]
            cur = self._levels[i]
            nxt = tgt if tgt > cur else cur * 0.76 + tgt * 0.24
            if abs(nxt - cur) > 0.002:
                changed = True
            self._levels[i] = max(0.0, min(1.0, nxt))
        if changed:
            self.queue_draw()
        return True

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 2 or h <= 2:
            return False
        _rounded_path(cr, 0.5, 0.5, w - 1.0, h - 1.0, 12.0)
        cr.set_source_rgba(self._deep[0], self._deep[1], self._deep[2], 0.62)
        cr.fill_preserve()
        cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.22)
        cr.set_line_width(1.0)
        cr.stroke()

        pad_x = 9.0
        gap = 1.8
        bar_w = max(1.5, (w - 2.0 * pad_x - (self._bars - 1) * gap) / self._bars)
        max_h = max(4.0, h - 15.0)
        base_y = h - 7.0
        for i, level in enumerate(self._levels):
            bh = max(2.0, max_h * level)
            x = pad_x + i * (bar_w + gap)
            y = base_y - bh
            grad = cairo.LinearGradient(x, y, x, base_y)
            grad.add_color_stop_rgba(0.0, self._text[0], self._text[1], self._text[2], 0.94)
            grad.add_color_stop_rgba(0.34, self._accent[0], self._accent[1], self._accent[2], 0.95)
            grad.add_color_stop_rgba(0.72, self._green[0], self._green[1], self._green[2], 0.86)
            grad.add_color_stop_rgba(1.0, self._blue[0], self._blue[1], self._blue[2], 0.76)
            cr.set_source(grad)
            _rounded_path(cr, x, y, bar_w, bh, bar_w / 2.0)
            cr.fill()
        return False


class Sparkline(Gtk.DrawingArea):
    """Compact 60s history line chart for monitor cards."""

    def __init__(self, color_hex, height=27):
        super().__init__()
        self._color = _hex_rgb(color_hex)
        self._values = []
        self.set_size_request(-1, height)
        self.set_hexpand(True)
        self.connect("draw", self._on_draw)

    def set_values(self, values):
        self._values = list(values or [])[-60:]
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 2 or h <= 2:
            return False
        for frac in (0.25, 0.5, 0.75):
            y = h * frac
            cr.set_source_rgba(1, 1, 1, 0.045)
            cr.set_line_width(1.0)
            cr.move_to(0, y)
            cr.line_to(w, y)
            cr.stroke()
        vals = self._values
        if len(vals) < 2:
            cr.set_source_rgba(self._color[0], self._color[1], self._color[2], 0.28)
            cr.set_line_width(1.4)
            cr.move_to(0, h - 2.0)
            cr.line_to(w, h - 2.0)
            cr.stroke()
            return False
        n = len(vals)
        step = w / float(max(1, n - 1))
        pts = [(i * step, h - 2.0 - (max(0.0, min(100.0, v)) / 100.0) * (h - 4.0)) for i, v in enumerate(vals)]
        cr.set_source_rgba(self._color[0], self._color[1], self._color[2], 0.14)
        cr.move_to(pts[0][0], h)
        for x, y in pts:
            cr.line_to(x, y)
        cr.line_to(pts[-1][0], h)
        cr.close_path()
        cr.fill()
        cr.set_source_rgba(self._color[0], self._color[1], self._color[2], 0.95)
        cr.set_line_width(1.7)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(*pts[0])
        for x, y in pts[1:]:
            cr.line_to(x, y)
        cr.stroke()
        lx, ly = pts[-1]
        cr.arc(lx, ly, 2.1, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.95)
        cr.fill()
        return False


class RangeBar(Gtk.DrawingArea):
    """Min/max range bar for 3-day weather forecast."""

    def __init__(self, height=10):
        super().__init__()
        theme = ronan_theme.get_theme()
        self._blue = _hex_rgb(theme.get("blue"), (0.48, 0.54, 0.76))
        self._accent = _hex_rgb(theme.get("accent"), (0.96, 0.75, 0.34))
        self._red = _hex_rgb(theme.get("red"), (0.83, 0.42, 0.37))
        self._lo = 0.0
        self._hi = 0.0
        self._gmin = 0.0
        self._gmax = 1.0
        self.set_size_request(110, height)
        self.set_hexpand(True)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    def set_range(self, lo, hi, gmin, gmax):
        try:
            self._lo = float(lo)
            self._hi = float(hi)
            self._gmin = float(gmin)
            self._gmax = float(gmax)
        except (TypeError, ValueError):
            return
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 4 or h <= 2:
            return False
        bar_h = 5.0
        y = (h - bar_h) / 2.0
        _rounded_path(cr, 0, y, w, bar_h, bar_h / 2.0)
        cr.set_source_rgba(1, 1, 1, 0.10)
        cr.fill()
        span = max(0.1, self._gmax - self._gmin)
        f0 = max(0.0, min(1.0, (self._lo - self._gmin) / span))
        f1 = max(f0 + 0.04, min(1.0, (self._hi - self._gmin) / span))
        x0 = f0 * w
        x1 = max(x0 + 6.0, f1 * w)
        x1 = min(w, x1)
        grad = cairo.LinearGradient(x0, y, x1, y)
        grad.add_color_stop_rgba(0.0, self._blue[0], self._blue[1], self._blue[2], 0.95)
        grad.add_color_stop_rgba(0.55, self._accent[0], self._accent[1], self._accent[2], 0.95)
        grad.add_color_stop_rgba(1.0, self._red[0], self._red[1], self._red[2], 0.95)
        cr.set_source(grad)
        _rounded_path(cr, x0, y, x1 - x0, bar_h, bar_h / 2.0)
        cr.fill()
        return False


class AmbientBackdrop(Gtk.DrawingArea):
    """Blurred album-art ambient layer behind the Spotify page content."""

    def __init__(self):
        super().__init__()
        theme = ronan_theme.get_theme()
        self._deep = _hex_rgb(theme.get("bg_deep"), (0.09, 0.09, 0.15))
        self._card = _hex_rgb(theme.get("bg_card"), (0.16, 0.16, 0.27))
        self._alt = _hex_rgb(theme.get("bg_card_alt"), (0.20, 0.21, 0.33))
        self._accent = _hex_rgb(theme.get("accent"), (0.96, 0.75, 0.34))
        self._pix = None
        self._scaled_key = None
        self._scaled_pix = None
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_size_request(-1, 420)
        self.connect("draw", self._on_draw)

    def set_pixbuf(self, pix):
        self._pix = pix
        self._scaled_key = None
        self._scaled_pix = None
        self.queue_draw()

    def _scaled_for(self, w, h):
        if self._pix is None:
            return None
        key = (self._pix.get_width(), self._pix.get_height(), int(w), int(h))
        if key == self._scaled_key and self._scaled_pix is not None:
            return self._scaled_pix
        try:
            scaled = self._pix.scale_simple(max(1, int(w)), max(1, int(h)), GdkPixbuf.InterpType.BILINEAR)
        except Exception:
            scaled = self._pix
        self._scaled_key = key
        self._scaled_pix = scaled
        return scaled

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 2 or h <= 2:
            return False
        cr.save()
        _rounded_path(cr, 0, 0, w, h, 18.0)
        cr.clip()
        cr.set_source_rgba(self._deep[0], self._deep[1], self._deep[2], 0.92)
        cr.paint()
        pix = self._scaled_for(w, h)
        if pix is not None:
            cr.save()
            cr.translate((w - pix.get_width()) / 2.0, (h - pix.get_height()) / 2.0)
            Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
            cr.paint_with_alpha(0.78)
            cr.restore()
        else:
            grad = cairo.LinearGradient(0, 0, w, h)
            grad.add_color_stop_rgba(0.0, self._alt[0], self._alt[1], self._alt[2], 0.92)
            grad.add_color_stop_rgba(0.55, self._card[0], self._card[1], self._card[2], 0.86)
            grad.add_color_stop_rgba(1.0, self._deep[0], self._deep[1], self._deep[2], 0.96)
            cr.set_source(grad)
            cr.paint()
            glow = cairo.RadialGradient(w * 0.82, h * 0.08, 4, w * 0.82, h * 0.08, w * 0.62)
            glow.add_color_stop_rgba(0.0, self._accent[0], self._accent[1], self._accent[2], 0.16)
            glow.add_color_stop_rgba(1.0, self._accent[0], self._accent[1], self._accent[2], 0.0)
            cr.set_source(glow)
            cr.paint()
        veil = cairo.LinearGradient(0, 0, 0, h)
        veil.add_color_stop_rgba(0.0, self._deep[0], self._deep[1], self._deep[2], 0.50)
        veil.add_color_stop_rgba(0.5, self._deep[0], self._deep[1], self._deep[2], 0.58)
        veil.add_color_stop_rgba(1.0, self._deep[0], self._deep[1], self._deep[2], 0.82)
        cr.set_source(veil)
        cr.paint()
        cr.restore()
        _rounded_path(cr, 0.5, 0.5, w - 1.0, h - 1.0, 18.0)
        cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.16)
        cr.set_line_width(1.0)
        cr.stroke()
        return False


_GOLDEN_REF_CSS_INSTALLED = False


def _install_golden_ref_css():
    global _GOLDEN_REF_CSS_INSTALLED
    if _GOLDEN_REF_CSS_INSTALLED:
        return
    # Warm obsidian-oak, burnished bronze & parchment-gold RPG palette
    # (intentionally avoids blue/purple tints for Rayin RPG).
    bg_deep = "#16120e"
    bg_card = "#241d16"
    text = "#f3efe2"
    accent = "#f5bf56"
    bronze = "#b68064"
    sub = "#c9bda4"
    muted = "#96876f"
    r_bg, g_bg, b_bg = (22, 18, 14)
    r_cd, g_cd, b_cd = (36, 29, 22)
    r_tx, g_tx, b_tx = (243, 239, 226)
    r_ac, g_ac, b_ac = (245, 191, 86)
    r_br, g_br, b_br = (182, 128, 100)

    css = f"""
    .center-popup {{
      background-color: rgba({r_bg}, {g_bg}, {b_bg}, 0.94);
      background-image: linear-gradient(
        180deg,
        rgba({r_ac}, {g_ac}, {b_ac}, 0.06) 0%,
        rgba({r_bg}, {g_bg}, {b_bg}, 0.0) 22%,
        rgba(0, 0, 0, 0.16) 100%
      );
      border: 1.5px solid rgba({r_ac}, {g_ac}, {b_ac}, 0.34);
      border-radius: 14px;
      padding: 14px 20px 18px 20px;
      box-shadow:
        0 20px 48px rgba(0, 0, 0, 0.62),
        inset 0 1px 0 rgba({r_tx}, {g_tx}, {b_tx}, 0.09),
        inset 0 0 0 1px rgba({r_br}, {g_br}, {b_br}, 0.14);
    }}
    /* RPG Profile Banner Header */
    .gg-header {{
      background: rgba({r_cd}, {g_cd}, {b_cd}, 0.82);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.30);
      border-radius: 11px;
      padding: 8px 12px;
      box-shadow: inset 0 1px 0 rgba({r_ac}, {g_ac}, {b_ac}, 0.12);
    }}
    .gg-avatar-ring {{
      border: 2px solid rgba({r_ac}, {g_ac}, {b_ac}, 0.78);
      border-radius: 99px;
      padding: 2px;
      background: rgba({r_bg}, {g_bg}, {b_bg}, 0.75);
      box-shadow: 0 0 10px rgba({r_ac}, {g_ac}, {b_ac}, 0.22);
    }}
    .gg-user-name {{
      color: {text};
      font-size: 13.5px;
      font-weight: 700;
      letter-spacing: 0.2px;
    }}
    .gg-user-meta {{
      color: {sub};
      font-size: 10.5px;
      font-weight: 500;
    }}
    .gg-clock {{
      color: {accent};
      font-family: "JetBrainsMono Nerd Font Mono", monospace;
      font-size: 21px;
      font-weight: 700;
    }}
    .gg-clock-sec {{
      color: {bronze};
      font-family: "JetBrainsMono Nerd Font Mono", monospace;
      font-size: 11px;
      font-weight: 600;
    }}
    .gg-header-date {{
      color: {sub};
      font-size: 10.5px;
    }}
    .gg-spotify-btn {{
      background: rgba({r_ac}, {g_ac}, {b_ac}, 0.12);
      border: 1px solid rgba({r_ac}, {g_ac}, {b_ac}, 0.32);
      border-radius: 9px;
      color: {accent};
      min-width: 30px;
      min-height: 30px;
      padding: 0;
    }}
    .gg-spotify-btn:hover {{
      background: rgba({r_ac}, {g_ac}, {b_ac}, 0.24);
    }}
    /* Caelestia-inspired Tab Bar + Sliding Indicator */
    .gg-nav-row {{
      border-bottom: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.24);
      padding-bottom: 0;
      margin-bottom: 2px;
    }}
    .gg-tab {{
      background: transparent;
      border: none;
      border-radius: 6px 6px 0 0;
      padding: 5px 10px 4px 10px;
      color: {muted};
      box-shadow: none;
    }}
    .gg-tab:hover {{
      background: rgba({r_ac}, {g_ac}, {b_ac}, 0.06);
    }}
    .gg-tab .icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 15.5px;
      color: {muted};
      margin-bottom: 1px;
    }}
    .gg-tab .gg-tab-label {{
      font-size: 11px;
      font-weight: 500;
      color: {muted};
      letter-spacing: 0.3px;
    }}
    .gg-tab:hover .icon,
    .gg-tab:hover .gg-tab-label {{
      color: {text};
    }}
    .gg-tab.active .icon,
    .gg-tab.active .gg-tab-label {{
      color: {accent};
      font-weight: 700;
    }}
    .gg-tab-underline {{
      background: transparent;
      min-height: 0;
    }}
    /* Warm RPG Card Overrides (kills blue-purple tint across ALL tabs) */
    .gg-card,
    .gg-mon-card,
    .gg-proc-card,
    .gg-lyrics-card,
    .gg-notice {{
      background-color: rgba({r_cd}, {g_cd}, {b_cd}, 0.88);
      background-image: linear-gradient(180deg, rgba({r_ac}, {g_ac}, {b_ac}, 0.03), transparent 40%);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.28);
      border-radius: 11px;
      box-shadow: inset 0 1px 0 rgba({r_tx}, {g_tx}, {b_tx}, 0.05);
    }}
    .gg-hol-row {{
      background-color: rgba({r_cd}, {g_cd}, {b_cd}, 0.72);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.22);
      border-radius: 9px;
    }}
    .gg-hol-row:hover {{
      border-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.44);
      background-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.08);
    }}
    .gg-hol-date {{
      background-color: rgba({r_bg}, {g_bg}, {b_bg}, 0.72);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.34);
      border-radius: 7px;
      color: {accent};
    }}
    .gg-cal-nav,
    .gg-mini-btn,
    .gg-sort-pill {{
      background-color: rgba({r_bg}, {g_bg}, {b_bg}, 0.56);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.32);
      color: {sub};
      border-radius: 7px;
    }}
    .gg-cal-nav:hover,
    .gg-mini-btn:hover,
    .gg-sort-pill:hover,
    .gg-sort-pill.active {{
      background-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.16);
      border-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.55);
      color: {accent};
    }}
    .gg-section-title {{
      color: {accent};
      letter-spacing: 0.7px;
    }}
    .gg-cal-dow {{
      color: {sub};
    }}
    .gg-cal-month {{
      color: {text};
    }}
    .ggd-card {{
      background-color: rgba({r_cd}, {g_cd}, {b_cd}, 0.90);
      background-image: linear-gradient(180deg, rgba({r_ac}, {g_ac}, {b_ac}, 0.05) 0%, transparent 46%);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.34);
      border-top-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.44);
      border-radius: 13px;
      padding: 12px 14px;
      box-shadow: inset 0 1px 0 rgba({r_tx}, {g_tx}, {b_tx}, 0.06);
    }}
    .ggd-card-btn {{
      background-color: rgba({r_cd}, {g_cd}, {b_cd}, 0.90);
      background-image: linear-gradient(180deg, rgba({r_ac}, {g_ac}, {b_ac}, 0.05) 0%, transparent 46%);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.34);
      border-top-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.44);
      border-radius: 13px;
      padding: 12px 14px;
      box-shadow: inset 0 1px 0 rgba({r_tx}, {g_tx}, {b_tx}, 0.06);
    }}
    .ggd-card-btn:hover {{
      border-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.62);
      background-color: rgba(46, 36, 26, 0.94);
    }}
    .ggd-w-icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 36px;
      color: {accent};
    }}
    .ggd-w-temp {{
      color: {text};
      font-size: 28px;
      font-weight: 700;
      letter-spacing: -0.5px;
    }}
    .ggd-w-desc {{
      color: {sub};
      font-size: 11px;
      font-weight: 500;
    }}
    .ggd-user-name {{
      color: {text};
      font-family: "Cinzel", "Adwaita Sans", serif;
      font-size: 16px;
      font-weight: 700;
      letter-spacing: 0.3px;
    }}
    .ggd-user-pill {{
      background-color: rgba({r_bg}, {g_bg}, {b_bg}, 0.68);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.34);
      border-radius: 8px;
      padding: 2px 8px;
      color: {sub};
      font-size: 10.5px;
      font-weight: 500;
    }}
    .ggd-dt-num {{
      color: {text};
      font-family: "JetBrainsMono Nerd Font Mono", monospace;
      font-size: 26px;
      font-weight: 700;
    }}
    .ggd-dt-dots {{
      color: {accent};
      font-size: 11px;
      letter-spacing: 2px;
    }}
    .ggd-cal-title {{
      color: {accent};
      font-family: "Cinzel", "Adwaita Sans", serif;
      font-size: 12px;
      font-weight: 700;
      letter-spacing: 0.6px;
    }}
    .ggd-cal-dow {{
      color: {muted};
      font-size: 10px;
      font-weight: 700;
    }}
    .ggd-cal-day {{
      color: {text};
      font-size: 11px;
      min-width: 24px;
      min-height: 22px;
      border-radius: 6px;
    }}
    .ggd-cal-day.dim {{
      color: rgba({r_tx}, {g_tx}, {b_tx}, 0.28);
    }}
    .ggd-cal-day.sun {{
      color: #e07a6d;
    }}
    .ggd-cal-day.today {{
      background-color: {accent};
      color: #1a140d;
      font-weight: 700;
    }}
    .ggd-art-btn,
    .ggd-art-btn:hover,
    .ggd-art-btn:focus {{
      background: transparent;
      background-image: none;
      border: none;
      box-shadow: none;
      outline: none;
      padding: 0;
    }}
    .ggd-media-time {{
      color: {sub};
      font-family: "JetBrainsMono Nerd Font Mono", monospace;
      font-size: 10.5px;
      font-weight: 500;
    }}
    .ggd-media-title {{
      color: {text};
      font-size: 13px;
      font-weight: 700;
    }}
    .ggd-media-artist {{
      color: {sub};
      font-size: 11px;
    }}
    .ggd-media-ctl {{
      background-color: rgba({r_bg}, {g_bg}, {b_bg}, 0.72);
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.36);
      border-radius: 99px;
      color: {text};
      min-width: 30px;
      min-height: 30px;
      padding: 0;
      font-family: "JetBrainsMono Nerd Font", sans-serif;
      font-size: 13px;
    }}
    .ggd-media-ctl:hover {{
      background-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.20);
      border-color: rgba({r_ac}, {g_ac}, {b_ac}, 0.65);
      color: {accent};
    }}
    .ggd-media-ctl.primary {{
      background-color: {accent};
      border-color: {accent};
      color: #1a140d;
      min-width: 36px;
      min-height: 36px;
      font-size: 15px;
    }}
    .ggd-media-ctl.primary:hover {{
      background-color: #ffd06e;
    }}
    .ggd-media-bar trough,
    progressbar.ggd-media-bar trough {{
      background-color: rgba(14, 11, 8, 0.90);
      background-image: none;
      border: 1px solid rgba({r_br}, {g_br}, {b_br}, 0.28);
      border-radius: 99px;
      min-height: 6px;
    }}
    .ggd-media-bar progress,
    progressbar.ggd-media-bar progress {{
      background-color: {accent};
      background-image: linear-gradient(90deg, {bronze}, {accent});
      border-radius: 99px;
      min-height: 6px;
    }}
    .ggw-hero-icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 40px;
      color: {accent};
    }}
    .ggw-coords {{
      font-size: 11px;
      color: {sub};
      font-weight: 500;
    }}
    .ggw-temp {{
      font-size: 42px;
      font-weight: 400;
      color: {text};
      letter-spacing: -1px;
    }}
    .ggw-hilo {{
      font-size: 11px;
      color: {sub};
      font-weight: 500;
    }}
    .ggw-refresh {{
      background: transparent;
      border: none;
      border-radius: 99px;
      min-width: 28px;
      min-height: 28px;
      padding: 0;
      color: {sub};
      box-shadow: none;
    }}
    .ggw-refresh:hover {{
      background: rgba({r_tx}, {g_tx}, {b_tx}, 0.10);
      color: {text};
    }}
    .ggw-refresh .icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 15px;
    }}
    .ggw-forecast-day {{
      font-size: 12.5px;
      font-weight: 500;
      color: {text};
    }}
    .ggw-forecast-icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 16px;
      color: {accent};
    }}
    .ggw-forecast-temp {{
      font-size: 12px;
      font-weight: 500;
      color: {sub};
    }}
    .ggw-forecast-max {{
      font-size: 12px;
      font-weight: 600;
      color: {text};
    }}
    .ggw-section-lbl {{
      font-size: 11.5px;
      font-weight: 600;
      color: {text};
    }}
    .ggw-aqi-val {{
      font-size: 11.5px;
      font-weight: 600;
      color: {sub};
    }}
    .ggw-sun-icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 15px;
      color: {text};
    }}
    .ggw-sun-lbl {{
      font-size: 11px;
      color: {sub};
    }}
    .ggw-sun-time {{
      font-size: 11px;
      color: {text};
      font-weight: 600;
    }}
    .ggw-map-frame {{
      background: rgba({r_cd}, {g_cd}, {b_cd}, 0.55);
      border: 1px solid rgba({r_tx}, {g_tx}, {b_tx}, 0.12);
      border-radius: 16px;
    }}
    .ggw-chip-bar {{
      background: rgba({r_bg}, {g_bg}, {b_bg}, 0.72);
      border: 1px solid rgba({r_tx}, {g_tx}, {b_tx}, 0.14);
      border-radius: 11px;
      padding: 2px;
    }}
    .ggw-map-chip {{
      background: transparent;
      border: none;
      border-radius: 9px;
      min-width: 28px;
      min-height: 26px;
      padding: 0 5px;
      color: {text};
      box-shadow: none;
    }}
    .ggw-map-chip .icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 13px;
    }}
    .ggw-map-chip:hover {{
      background: rgba({r_tx}, {g_tx}, {b_tx}, 0.14);
    }}
    .ggw-map-chip.active {{
      background: rgba({r_ac}, {g_ac}, {b_ac}, 0.88);
      color: #151412;
    }}
    .ggw-map-chip.active .icon {{
      color: #151412;
    }}
    .ggw-map-legend {{
      background: rgba({r_bg}, {g_bg}, {b_bg}, 0.78);
      border: 1px solid rgba({r_tx}, {g_tx}, {b_tx}, 0.12);
      border-radius: 10px;
      padding: 6px 10px;
    }}
    .ggw-legend-title {{
      font-size: 10.5px;
      font-weight: 600;
      color: {text};
    }}
    .ggw-legend-sub {{
      font-size: 9.5px;
      color: {sub};
    }}
    .ggw-recenter {{
      background: rgba({r_bg}, {g_bg}, {b_bg}, 0.78);
      border: 1px solid rgba({r_tx}, {g_tx}, {b_tx}, 0.14);
      border-radius: 99px;
      min-width: 30px;
      min-height: 30px;
      padding: 0;
      color: {text};
      box-shadow: none;
    }}
    .ggw-recenter:hover {{
      background: rgba({r_ac}, {g_ac}, {b_ac}, 0.85);
      color: #151412;
    }}
    .ggw-recenter .icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 14px;
    }}
    .ggw-stat-icon {{
      font-family: "JetBrainsMono Nerd Font", "Adwaita Sans", sans-serif;
      font-size: 13px;
      color: {sub};
    }}
    .ggw-stat-lbl {{
      font-size: 11px;
      color: {sub};
      font-weight: 500;
    }}
    .ggw-stat-val {{
      font-size: 19px;
      font-weight: 500;
      color: {text};
    }}
    """.encode("utf-8")

    try:
        provider = Gtk.CssProvider()
        provider.load_from_data(css)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1
            )
        _GOLDEN_REF_CSS_INSTALLED = True
    except Exception:
        pass


class AqiBar(Gtk.DrawingArea):
    """Horizontal spectrum bar with marker dot for Air Quality Index."""

    def __init__(self):
        super().__init__()
        self._frac = 0.12
        self.set_size_request(140, 12)
        self.set_hexpand(True)
        self.connect("draw", self._on_draw)

    def set_value(self, aqi, max_val=200.0):
        try:
            v = max(0.0, min(float(max_val), float(aqi)))
            self._frac = v / max(1.0, float(max_val))
        except (TypeError, ValueError):
            self._frac = 0.12
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 8:
            return False
        bar_h = 5.0
        y = (h - bar_h) / 2.0
        grad = cairo.LinearGradient(0, y, w, y)
        grad.add_color_stop_rgb(0.00, 0.22, 0.85, 0.36)
        grad.add_color_stop_rgb(0.24, 0.96, 0.84, 0.20)
        grad.add_color_stop_rgb(0.48, 0.96, 0.34, 0.18)
        grad.add_color_stop_rgb(0.75, 0.65, 0.16, 0.72)
        grad.add_color_stop_rgb(1.00, 0.45, 0.12, 0.25)
        cr.set_source(grad)
        _rounded_path(cr, 0, y, w, bar_h, bar_h / 2.0)
        cr.fill()
        dx = max(5.0, min(w - 5.0, self._frac * w))
        dy = h / 2.0
        cr.set_source_rgba(0, 0, 0, 0.45)
        cr.arc(dx, dy, 5.2, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(0.98, 0.96, 0.92, 0.98)
        cr.arc(dx, dy, 3.6, 0, math.tau)
        cr.fill()
        return False


class SunProgressBar(Gtk.DrawingArea):
    """Horizontal daylight progress bar with live sun marker."""

    def __init__(self):
        super().__init__()
        theme = ronan_theme.get_theme()
        self._accent = _hex_rgb(theme.get("accent"), (0.96, 0.75, 0.34))
        self._frac = 0.55
        self.set_size_request(140, 18)
        self.set_hexpand(True)
        self.connect("draw", self._on_draw)

    def set_progress(self, frac):
        self._frac = max(0.0, min(1.0, float(frac)))
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 12:
            return False
        bar_h = 4.5
        y = (h - bar_h) / 2.0
        _rounded_path(cr, 0, y, w, bar_h, bar_h / 2.0)
        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.fill()
        px = max(7.0, min(w - 7.0, self._frac * w))
        if px > 2:
            _rounded_path(cr, 0, y, px, bar_h, bar_h / 2.0)
            cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.92)
            cr.fill()
        cy = h / 2.0
        cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.28)
        cr.arc(px, cy, 8.0, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 1.0)
        cr.arc(px, cy, 3.8, 0, math.tau)
        cr.fill()
        return False


class LegendSpectrumBar(Gtk.DrawingArea):
    """Mini gradient bar inside the map legend overlay."""

    def __init__(self):
        super().__init__()
        self._mode = "temp"
        self.set_size_request(104, 6)
        self.connect("draw", self._on_draw)

    def set_mode(self, mode):
        self._mode = mode
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 4:
            return False
        grad = cairo.LinearGradient(0, 0, w, 0)
        if self._mode == "rain":
            grad.add_color_stop_rgb(0.0, 0.30, 0.65, 0.95)
            grad.add_color_stop_rgb(0.55, 0.20, 0.35, 0.90)
            grad.add_color_stop_rgb(1.0, 0.72, 0.22, 0.85)
        elif self._mode == "cloud":
            grad.add_color_stop_rgb(0.0, 0.78, 0.82, 0.88)
            grad.add_color_stop_rgb(1.0, 0.30, 0.36, 0.48)
        elif self._mode == "wind":
            grad.add_color_stop_rgb(0.0, 0.34, 0.82, 0.72)
            grad.add_color_stop_rgb(0.55, 0.95, 0.82, 0.28)
            grad.add_color_stop_rgb(1.0, 0.92, 0.34, 0.34)
        elif self._mode == "pressure":
            grad.add_color_stop_rgb(0.0, 0.44, 0.56, 0.95)
            grad.add_color_stop_rgb(0.5, 0.92, 0.88, 0.78)
            grad.add_color_stop_rgb(1.0, 0.92, 0.48, 0.28)
        else:
            grad.add_color_stop_rgb(0.0, 0.24, 0.48, 0.96)
            grad.add_color_stop_rgb(0.35, 0.28, 0.86, 0.62)
            grad.add_color_stop_rgb(0.7, 0.98, 0.78, 0.22)
            grad.add_color_stop_rgb(1.0, 0.94, 0.28, 0.24)
        cr.set_source(grad)
        _rounded_path(cr, 0, 0, w, h, h / 2.0)
        cr.fill()
        return False


class WeatherMapCanvas(Gtk.DrawingArea):
    """Rounded interactive-style weather map using cached OSM tile + fallback."""

    def __init__(self):
        super().__init__()
        theme = ronan_theme.get_theme()
        self._accent = _hex_rgb(theme.get("accent"), (0.96, 0.75, 0.34))
        self._bg_card = _hex_rgb(theme.get("bg_card"), (0.16, 0.16, 0.27))
        self._mode = "temp"
        self._pixbuf = None
        self._lat = None
        self._lon = None
        self._label = ""
        self.set_size_request(280, 178)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.connect("draw", self._on_draw)

    def set_location(self, lat, lon, label="", tile_path=None):
        self._lat = lat
        self._lon = lon
        self._label = label or ""
        if tile_path and os.path.isfile(tile_path):
            try:
                self._pixbuf = GdkPixbuf.Pixbuf.new_from_file(tile_path)
            except Exception:
                self._pixbuf = None
        self.queue_draw()

    def set_mode(self, mode):
        self._mode = mode
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 10 or h <= 10:
            return False

        cr.save()
        _rounded_path(cr, 0, 0, w, h, 16.0)
        cr.clip()

        if self._pixbuf is not None:
            pw, ph = float(self._pixbuf.get_width()), float(self._pixbuf.get_height())
            scale = max(w / max(1.0, pw), h / max(1.0, ph))
            sw, sh = pw * scale, ph * scale
            ox, oy = (w - sw) / 2.0, (h - sh) / 2.0
            cr.save()
            cr.translate(ox, oy)
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(cr, self._pixbuf, 0, 0)
            cr.paint()
            cr.restore()
            # Subtle warm atmospheric tint matching the active theme
            if self._mode == "rain":
                cr.set_source_rgba(0.10, 0.22, 0.44, 0.38)
            elif self._mode == "cloud":
                cr.set_source_rgba(0.14, 0.17, 0.24, 0.40)
            elif self._mode == "wind":
                cr.set_source_rgba(0.08, 0.28, 0.26, 0.34)
            elif self._mode == "pressure":
                cr.set_source_rgba(0.24, 0.18, 0.32, 0.34)
            else:
                cr.set_source_rgba(self._accent[0] * 0.45, self._accent[1] * 0.35, 0.12, 0.26)
            cr.rectangle(0, 0, w, h)
            cr.fill()
        else:
            # Graceful stylized topographic grid when offline
            grad = cairo.LinearGradient(0, 0, w, h)
            grad.add_color_stop_rgb(0.0, self._bg_card[0] * 0.92, self._bg_card[1] * 0.95, self._bg_card[2] * 1.05)
            grad.add_color_stop_rgb(1.0, self._bg_card[0] * 0.65, self._bg_card[1] * 0.68, self._bg_card[2] * 0.78)
            cr.set_source(grad)
            cr.rectangle(0, 0, w, h)
            cr.fill()
            cr.set_line_width(1.0)
            cr.set_source_rgba(1, 1, 1, 0.06)
            step = 28.0
            gx = step
            while gx < w:
                cr.move_to(gx, 0)
                cr.line_to(gx, h)
                gx += step
            gy = step
            while gy < h:
                cr.move_to(0, gy)
                cr.line_to(w, gy)
                gy += step
            cr.stroke()
            cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.12)
            for rr in (34.0, 68.0, 106.0):
                cr.arc(w * 0.5, h * 0.5, rr, 0, math.tau)
                cr.stroke()

        # Subtle edge vignette
        vig = cairo.RadialGradient(w * 0.5, h * 0.5, min(w, h) * 0.25, w * 0.5, h * 0.5, max(w, h) * 0.75)
        vig.add_color_stop_rgba(0.0, 0, 0, 0, 0.0)
        vig.add_color_stop_rgba(1.0, 0, 0, 0, 0.28)
        cr.set_source(vig)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        # Location pin at center
        cx, cy = w * 0.5, h * 0.5
        cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.25)
        cr.arc(cx, cy, 15.0, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(0.98, 0.96, 0.92, 0.96)
        cr.arc(cx, cy, 8.0, 0, math.tau)
        cr.fill()
        cr.set_source_rgba(self._accent[0] * 0.75, self._accent[1] * 0.62, 0.14, 1.0)
        cr.arc(cx, cy, 4.8, 0, math.tau)
        cr.fill()

        cr.restore()
        _rounded_path(cr, 0.5, 0.5, w - 1.0, h - 1.0, 16.0)
        cr.set_source_rgba(1, 1, 1, 0.14)
        cr.set_line_width(1.0)
        cr.stroke()
        return False


def _wmo_to_wttr_code(wmo):
    try:
        c = int(wmo)
    except (TypeError, ValueError):
        return ""
    if c == 0:
        return "113"
    if c in (1, 2):
        return "116"
    if c == 3:
        return "122"
    if c in (45, 48):
        return "143"
    if c in (51, 53, 55, 61, 80):
        return "296"
    if c in (63, 65, 81, 82):
        return "308"
    if c in (71, 73, 75, 77, 85, 86):
        return "338"
    if c in (95, 96, 99):
        return "389"
    return "116"


def _aqi_label_id(aqi):
    try:
        v = int(float(aqi))
    except (TypeError, ValueError):
        return "—"
    if v <= 50:
        return "Baik"
    if v <= 100:
        return "Sedang"
    if v <= 150:
        return "Kurang Sehat"
    if v <= 200:
        return "Tidak Sehat"
    return "Berbahaya"


def _parse_astro_minutes(text):
    if not text:
        return None
    s = str(text).strip().upper()
    for fmt in ("%I:%M %p", "%H:%M"):
        try:
            dt = datetime.datetime.strptime(s, fmt)
            return dt.hour * 60 + dt.minute
        except ValueError:
            continue
    return None


def _golden_weather_cache_path():
    return os.path.join(ronan_common.CACHE_DIR, "weather-golden.json")


def _load_golden_weather_cache(max_age=900):
    import json

    path = _golden_weather_cache_path()
    if not os.path.isfile(path):
        return None, False
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        fresh = (time.time() - os.path.getmtime(path)) < max_age
        return data, fresh
    except Exception:
        return None, False


def _download_osm_tile(lat, lon, zoom=8):
    import urllib.request

    if lat is None or lon is None:
        return None
    try:
        lat_f = float(lat)
        lon_f = float(lon)
    except (TypeError, ValueError):
        return None
    n = 2.0 ** zoom
    xtile = int((lon_f + 180.0) / 360.0 * n)
    lat_rad = math.radians(max(-85.0, min(85.0, lat_f)))
    ytile = int((1.0 - math.asinh(math.tan(lat_rad)) / math.pi) / 2.0 * n)
    cache_path = os.path.join(ronan_common.CACHE_DIR, f"weather-tile-{zoom}-{xtile}-{ytile}.png")
    if os.path.isfile(cache_path) and (time.time() - os.path.getmtime(cache_path)) < 86400 * 7:
        return cache_path
    url = f"https://tile.openstreetmap.org/{zoom}/{xtile}/{ytile}.png"
    try:
        ronan_common.ensure_dirs()
        req = urllib.request.Request(url, headers={"User-Agent": "ronan-shell/2.0 (desktop weather widget)"})
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            raw = resp.read()
        if len(raw) > 200:
            with open(cache_path, "wb") as fh:
                fh.write(raw)
            return cache_path
    except Exception:
        return cache_path if os.path.isfile(cache_path) else None
    return None


def _fetch_rich_weather():
    import json
    import urllib.request

    # Default location pinned to Bengkong, Batam (Kepulauan Riau, Indonesia)
    lat = "1.1586"
    lon = "104.0419"
    loc_label = "Bengkong, Batam"

    req = urllib.request.Request(
        f"https://wttr.in/{lat},{lon}?format=j1",
        headers={"User-Agent": "ronan-shell/2.0"},
    )
    with urllib.request.urlopen(req, timeout=5.0) as resp:
        raw = json.loads(resp.read().decode("utf-8"))

    data = classic.parse_wttr(raw)
    data["location"] = loc_label
    data["lat"] = lat
    data["lon"] = lon
    data["aqi"] = None
    data["map_tile"] = None

    day_names = ["Sen", "Sel", "Rab", "Kam", "Jum", "Sab", "Min"]
    if lat not in (None, "") and lon not in (None, ""):
        # 5-day forecast from Open-Meteo (free, no API key)
        try:
            om_url = (
                f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
                "&daily=weather_code,temperature_2m_max,temperature_2m_min"
                "&timezone=auto&forecast_days=5"
            )
            req_om = urllib.request.Request(om_url, headers={"User-Agent": "ronan-shell/2.0"})
            with urllib.request.urlopen(req_om, timeout=4.0) as resp:
                om = json.loads(resp.read().decode("utf-8"))
            daily = om.get("daily") or {}
            dates = daily.get("time") or []
            mins = daily.get("temperature_2m_min") or []
            maxs = daily.get("temperature_2m_max") or []
            codes = daily.get("weather_code") or []
            rich_fc = []
            for idx, dstr in enumerate(dates[:5]):
                try:
                    dt = datetime.date.fromisoformat(dstr)
                    lbl = "Hari Ini" if idx == 0 else day_names[dt.weekday()]
                except ValueError:
                    lbl = dstr[-5:]
                rich_fc.append(
                    {
                        "label": lbl,
                        "min": round(mins[idx]) if idx < len(mins) and mins[idx] is not None else "--",
                        "max": round(maxs[idx]) if idx < len(maxs) and maxs[idx] is not None else "--",
                        "code": _wmo_to_wttr_code(codes[idx]) if idx < len(codes) else "",
                    }
                )
            if rich_fc:
                data["forecast"] = rich_fc
        except Exception:
            pass

        # AQI from Open-Meteo Air Quality
        try:
            aq_url = (
                f"https://air-quality-api.open-meteo.com/v1/air-quality"
                f"?latitude={lat}&longitude={lon}&current=us_aqi"
            )
            req_aq = urllib.request.Request(aq_url, headers={"User-Agent": "ronan-shell/2.0"})
            with urllib.request.urlopen(req_aq, timeout=3.5) as resp:
                aq = json.loads(resp.read().decode("utf-8"))
            aqi_val = (aq.get("current") or {}).get("us_aqi")
            if aqi_val is not None:
                data["aqi"] = int(round(aqi_val))
        except Exception:
            pass

        data["map_tile"] = _download_osm_tile(lat, lon, zoom=8)

    try:
        ronan_common.ensure_dirs()
        with open(_golden_weather_cache_path(), "w", encoding="utf-8") as fh:
            json.dump(data, fh)
    except Exception:
        pass
    return data


def _cubic_bezier_ease(t, x1=0.2, y1=0.0, x2=0.0, y2=1.0):
    """Evaluate Caelestia/Material 3 cubic-bezier easing curve."""
    t = max(0.0, min(1.0, float(t)))
    if t <= 0.0 or t >= 1.0:
        return t
    # Newton-Raphson solve for parameter u where B_x(u) = t
    u = t
    for _ in range(5):
        om = 1.0 - u
        bx = 3.0 * om * om * u * x1 + 3.0 * om * u * u * x2 + u * u * u
        dx = 3.0 * om * om * x1 + 6.0 * om * u * (x2 - x1) + 3.0 * u * u * (1.0 - x2)
        if abs(dx) < 1e-6:
            break
        u = max(0.0, min(1.0, u - (bx - t) / dx))
    om = 1.0 - u
    return 3.0 * om * om * u * y1 + 3.0 * om * u * u * y2 + u * u * u


class SlidingTabIndicator(Gtk.DrawingArea):
    """Caelestia-inspired vsync-locked sliding active tab indicator with RPG diamond finial."""

    def __init__(self, count=5):
        super().__init__()
        self._count = max(1, int(count))
        self._pos = 0.0
        self._start_pos = 0.0
        self._target_pos = 0.0
        self._start_us = 0
        self._duration_us = 150_000
        self._tick_id = 0
        self._accent = _hex_rgb("#f5bf56", (0.96, 0.75, 0.34))
        self.set_size_request(-1, 6)
        self.set_hexpand(True)
        self.connect("draw", self._on_draw)
        self.connect("destroy", self._on_destroy)

    def _on_destroy(self, *_args):
        if self._tick_id:
            try:
                self.remove_tick_callback(self._tick_id)
            except Exception:
                pass
            self._tick_id = 0

    def set_active_index(self, idx, animate=True):
        target = float(max(0, min(self._count - 1, idx)))
        if not animate or abs(target - self._pos) < 0.001:
            self._pos = target
            self._target_pos = target
            if self._tick_id:
                try:
                    self.remove_tick_callback(self._tick_id)
                except Exception:
                    pass
                self._tick_id = 0
            self.queue_draw()
            return
        self._start_pos = self._pos
        self._target_pos = target
        fc = self.get_frame_clock()
        self._start_us = fc.get_frame_time() if fc is not None else int(time.monotonic() * 1_000_000)
        if not self._tick_id:
            self._tick_id = self.add_tick_callback(self._on_frame_tick)

    def _on_frame_tick(self, _widget, frame_clock):
        now_us = frame_clock.get_frame_time()
        if self._start_us <= 0:
            self._start_us = now_us
        t = (now_us - self._start_us) / float(self._duration_us)
        if t >= 1.0:
            self._pos = self._target_pos
            self._tick_id = 0
            self.queue_draw()
            return GLib.SOURCE_REMOVE
        # Caelestia/Material 3 emphasized deceleration curve (locked to vsync)
        eased = _cubic_bezier_ease(t, 0.2, 0.0, 0.0, 1.0)
        self._pos = self._start_pos + (self._target_pos - self._start_pos) * eased
        self.queue_draw()
        return GLib.SOURCE_CONTINUE

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w <= 10 or h <= 2:
            return False
        seg_w = w / float(self._count)
        cx = (self._pos + 0.5) * seg_w
        bar_w = min(54.0, seg_w * 0.52)
        x0 = cx - bar_w * 0.5
        y = h - 3.0

        # Subtle warm glow beneath active bar
        glow = cairo.LinearGradient(x0, y, x0 + bar_w, y)
        glow.add_color_stop_rgba(0.0, self._accent[0], self._accent[1], self._accent[2], 0.0)
        glow.add_color_stop_rgba(0.5, self._accent[0], self._accent[1], self._accent[2], 0.40)
        glow.add_color_stop_rgba(1.0, self._accent[0], self._accent[1], self._accent[2], 0.0)
        cr.set_source(glow)
        cr.rectangle(x0 - 8.0, 0.0, bar_w + 16.0, h)
        cr.fill()

        # Crisp gold bar
        _rounded_path(cr, x0, y, bar_w, 2.5, 1.25)
        cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.96)
        cr.fill()

        # Tiny RPG center diamond finial
        cy = y + 1.25
        cr.move_to(cx, cy - 3.0)
        cr.line_to(cx + 3.0, cy)
        cr.line_to(cx, cy + 3.0)
        cr.line_to(cx - 3.0, cy)
        cr.close_path()
        cr.set_source_rgba(0.98, 0.94, 0.80, 0.96)
        cr.fill()
        return False


class ResourceRing(Gtk.DrawingArea):
    """Caelestia-inspired circular progress ring styled in warm RPG bronze & gold."""

    def __init__(self, icon="󰻠", color=(0.96, 0.75, 0.34), size=62):
        super().__init__()
        self._icon = icon
        self._color = color
        self._frac = 0.0
        self._pct = 0
        self.set_size_request(size, size)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    def set_value(self, pct):
        try:
            p = max(0.0, min(100.0, float(pct)))
        except (TypeError, ValueError):
            p = 0.0
        new_pct = int(round(p))
        if new_pct == self._pct and self._frac > 0.0:
            return
        self._pct = new_pct
        self._frac = p / 100.0
        self.set_tooltip_text(f"{self._pct}%")
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w < 16 or h < 16:
            return False
        cx, cy = w * 0.5, h * 0.5
        r = min(w, h) * 0.5 - 6.0
        lw = 4.6

        # Track
        cr.set_line_width(lw)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_source_rgba(0.95, 0.93, 0.88, 0.11)
        cr.arc(cx, cy, r, 0, math.tau)
        cr.stroke()

        # Progress arc
        if self._frac > 0.005:
            start = -math.pi * 0.5
            end = start + math.tau * self._frac
            cr.set_source_rgba(self._color[0], self._color[1], self._color[2], 0.94)
            cr.arc(cx, cy, r, start, end)
            cr.stroke()

        # Center icon + tiny % readout
        layout = self.create_pango_layout(self._icon)
        layout.set_font_description(Pango.FontDescription.from_string("JetBrainsMono Nerd Font 13"))
        lw_p, lh_p = layout.get_pixel_size()
        cr.set_source_rgba(self._color[0], self._color[1], self._color[2], 0.96)
        cr.move_to(cx - lw_p * 0.5, cy - lh_p * 0.5 - 5.0)
        PangoCairo.show_layout(cr, layout)

        p_lay = self.create_pango_layout(f"{self._pct}%")
        p_lay.set_font_description(Pango.FontDescription.from_string("Adwaita Sans Bold 8"))
        pw, ph = p_lay.get_pixel_size()
        cr.set_source_rgba(0.95, 0.94, 0.89, 0.84)
        cr.move_to(cx - pw * 0.5, cy + 5.0)
        PangoCairo.show_layout(cr, p_lay)
        return False


class DashArtCanvas(Gtk.DrawingArea):
    """Rounded album art canvas for the Dashboard Spotify card."""

    def __init__(self, size=176):
        super().__init__()
        self._pixbuf = None
        self._accent = _hex_rgb("#f5bf56", (0.96, 0.75, 0.34))
        self._bronze = _hex_rgb("#b68064", (0.71, 0.50, 0.39))
        self.set_size_request(size, size)
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.connect("draw", self._on_draw)

    def set_art_path(self, path):
        if not path or not os.path.isfile(path):
            if self._pixbuf is not None:
                self._pixbuf = None
                self.queue_draw()
            return
        try:
            self._pixbuf = GdkPixbuf.Pixbuf.new_from_file(path)
        except Exception:
            self._pixbuf = None
            if Image is not None:
                try:
                    im = Image.open(path).convert("RGBA")
                    data = GLib.Bytes.new(im.tobytes())
                    self._pixbuf = GdkPixbuf.Pixbuf.new_from_bytes(
                        data, GdkPixbuf.Colorspace.RGB, True, 8,
                        im.width, im.height, im.width * 4,
                    )
                except Exception:
                    self._pixbuf = None
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w < 12 or h < 12:
            return False
        side = min(w, h)
        ox = (w - side) * 0.5
        oy = (h - side) * 0.5
        rad = 14.0

        cr.save()
        _rounded_path(cr, ox, oy, side, side, rad)
        cr.clip()
        if self._pixbuf is not None:
            pw, ph = float(self._pixbuf.get_width()), float(self._pixbuf.get_height())
            scale = max(side / max(1.0, pw), side / max(1.0, ph))
            sw, sh = pw * scale, ph * scale
            cr.save()
            cr.translate(ox + (side - sw) * 0.5, oy + (side - sh) * 0.5)
            cr.scale(scale, scale)
            Gdk.cairo_set_source_pixbuf(cr, self._pixbuf, 0, 0)
            cr.paint()
            cr.restore()
        else:
            cr.set_source_rgba(0.09, 0.07, 0.05, 0.92)
            cr.rectangle(ox, oy, side, side)
            cr.fill()
            lay = self.create_pango_layout("󰓇")
            lay.set_font_description(Pango.FontDescription.from_string("JetBrainsMono Nerd Font 38"))
            lw, lh = lay.get_pixel_size()
            cr.set_source_rgba(self._accent[0], self._accent[1], self._accent[2], 0.86)
            cr.move_to(ox + (side - lw) * 0.5, oy + (side - lh) * 0.5)
            PangoCairo.show_layout(cr, lay)
        cr.restore()

        _rounded_path(cr, ox + 0.5, oy + 0.5, side - 1.0, side - 1.0, rad)
        cr.set_source_rgba(self._bronze[0], self._bronze[1], self._bronze[2], 0.45)
        cr.set_line_width(1.2)
        cr.stroke()
        return False


class CenterPopup(classic.CenterPopup):
    """Golden Glass dashboard for theme rayin-rpg."""

    def __init__(self, on_close, initial_page="calendar", set_backdrop_visible=None, auto_start=True):
        self._media_tick_id = 0
        self._media_anchor_pos = 0.0
        self._media_anchor_mono = time.monotonic()
        self._media_playing = False
        self._seek_dragging = False
        self._media_state = None
        self._media_ready = False
        self._media_art_path = ""
        self._media_blur_url = ""
        self._media_lyrics_key = None
        self._media_lyrics_force = False
        self._current_artist = ""
        self._current_title = ""
        self._media_refresh_pending = 0
        self._mon_hist = {"cpu": [], "gpu": [], "ram": [], "ssd": []}
        self._mon_tick = 0
        self._proc_sort = "cpu"
        self._sort_pills = {}
        self._mon_cards = {}
        self._wall_buttons = {}
        self._wall_badges = {}
        self._wall_thumb_holders = {}
        self._w_map_mode = "temp"
        self._w_map_chips = {}
        _install_golden_ref_css()
        super().__init__(
            on_close,
            initial_page=initial_page,
            set_backdrop_visible=set_backdrop_visible,
            auto_start=auto_start,
        )

    def _on_destroy(self, *_args):
        super()._on_destroy(*_args)
        self._stop_media_tick()
        if getattr(self, "media_viz", None) is not None:
            try:
                self.media_viz.stop()
            except Exception:
                pass

    @staticmethod
    def _read_uptime():
        try:
            with open("/proc/uptime", "r", encoding="utf-8") as fh:
                secs = int(float(fh.read().split()[0]))
            hours, rem = divmod(secs, 3600)
            mins = rem // 60
            if hours > 0:
                return f"up {hours}h {mins}m"
            return f"up {mins}m"
        except (OSError, ValueError):
            return ""

    @staticmethod
    def _read_os_info():
        pretty = ""
        os_id = ""
        try:
            with open("/etc/os-release", "r", encoding="utf-8", errors="replace") as fh:
                for line in fh:
                    line = line.strip()
                    if line.startswith("PRETTY_NAME="):
                        pretty = line.split("=", 1)[1].strip().strip('"')
                    elif line.startswith("ID="):
                        os_id = line.split("=", 1)[1].strip().strip('"')
        except OSError:
            pass
        icon = "󰣇" if os_id == "arch" else ("󰌽" if os_id else "")
        name = pretty or "Linux"
        if os_id == "arch":
            name = "Arch Linux"
        return icon, name

    def _build_header(self):
        header = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=9)
        header.get_style_context().add_class("gg-header")
        header.set_valign(Gtk.Align.CENTER)

        avatar_path = ronan_common.get_account_avatar()
        surf = ronan_common.circular_surface(avatar_path, 38, device_scale=2) if avatar_path else None
        av_ring = Gtk.Box()
        av_ring.get_style_context().add_class("gg-avatar-ring")
        av_ring.set_valign(Gtk.Align.CENTER)
        if surf is not None:
            avatar = Gtk.Image.new_from_surface(surf)
            avatar.set_valign(Gtk.Align.CENTER)
            av_ring.add(avatar)
        else:
            avatar = Gtk.Label(label="󰀄")
            avatar.get_style_context().add_class("gg-avatar-fallback")
            avatar.set_valign(Gtk.Align.CENTER)
            av_ring.add(avatar)
        header.pack_start(av_ring, False, False, 0)

        user_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        user_col.set_valign(Gtk.Align.CENTER)
        try:
            import pwd as _pwd

            _pw = _pwd.getpwuid(os.getuid())
            full_name = (_pw.pw_gecos.split(",")[0] or _pw.pw_name).strip()
        except Exception:
            full_name = os.environ.get("USER", "User")
        self.user_name_lbl = Gtk.Label(label=full_name, xalign=0)
        self.user_name_lbl.get_style_context().add_class("gg-user-name")
        self.user_meta_lbl = Gtk.Label(label="", xalign=0)
        self.user_meta_lbl.get_style_context().add_class("gg-user-meta")
        self.user_meta_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        user_col.pack_start(self.user_name_lbl, False, False, 0)
        user_col.pack_start(self.user_meta_lbl, False, False, 0)
        header.pack_start(user_col, True, True, 0)

        os_icon, os_name = self._read_os_info()
        self._os_icon = os_icon
        self._os_name = os_name
        self._update_user_meta()

        right_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        right_box.set_valign(Gtk.Align.CENTER)

        clock_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        clock_col.set_valign(Gtk.Align.CENTER)
        clock_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        clock_row.set_halign(Gtk.Align.END)
        now = datetime.datetime.now()
        self.clock_lbl = Gtk.Label(label=now.strftime("%H:%M"))
        self.clock_lbl.get_style_context().add_class("gg-clock")
        self.clock_sec_lbl = Gtk.Label(label=now.strftime(":%S"))
        self.clock_sec_lbl.get_style_context().add_class("gg-clock-sec")
        self.clock_sec_lbl.set_valign(Gtk.Align.END)
        clock_row.pack_end(self.clock_sec_lbl, False, False, 0)
        clock_row.pack_end(self.clock_lbl, False, False, 0)
        clock_col.pack_start(clock_row, False, False, 0)

        self.header_date_lbl = Gtk.Label(label=classic.format_id_date(now.date(), short_month=True), xalign=1)
        self.header_date_lbl.get_style_context().add_class("gg-header-date")
        clock_col.pack_start(self.header_date_lbl, False, False, 0)
        right_box.pack_start(clock_col, False, False, 0)

        spotify_btn = Gtk.Button()
        spotify_btn.get_style_context().add_class("gg-spotify-btn")
        spotify_btn.set_valign(Gtk.Align.CENTER)
        spotify_btn.set_tooltip_text("Buka aplikasi Spotify")
        sicon = Gtk.Label(label="󰓇")
        sicon.get_style_context().add_class("icon")
        spotify_btn.add(sicon)
        spotify_btn.connect("clicked", self._open_spotify)
        right_box.pack_start(spotify_btn, False, False, 0)
        header.pack_end(right_box, False, False, 0)
        return header

    def _update_user_meta(self):
        if getattr(self, "user_meta_lbl", None) is None:
            return
        parts = []
        if getattr(self, "_os_icon", ""):
            parts.append(f"{self._os_icon} {self._os_name}")
        else:
            parts.append(self._os_name)
        up = self._read_uptime()
        if up:
            parts.append(up)
        self.user_meta_lbl.set_text("  ·  ".join(parts))

    def _build_nav(self):
        nav = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        nav.get_style_context().add_class("gg-nav-row")
        tabs = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        tabs.set_homogeneous(True)
        tabs.get_style_context().add_class("gg-tabs")
        tabs.set_halign(Gtk.Align.FILL)
        tabs.set_hexpand(True)
        for idx, (pid, label, icon, cls) in enumerate(PAGES):
            btn = Gtk.Button()
            btn.get_style_context().add_class("gg-tab")
            btn.get_style_context().add_class(cls)
            btn.set_relief(Gtk.ReliefStyle.NONE)
            tbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            ticon = Gtk.Label(label=icon)
            ticon.get_style_context().add_class("icon")
            ticon.set_halign(Gtk.Align.CENTER)
            tlbl = Gtk.Label(label=label)
            tlbl.get_style_context().add_class("gg-tab-label")
            tlbl.set_halign(Gtk.Align.CENTER)
            tbox.pack_start(ticon, False, False, 0)
            tbox.pack_start(tlbl, False, False, 0)
            btn.add(tbox)
            btn.connect("clicked", lambda _b, i=idx: self._set_page(i))
            tabs.pack_start(btn, True, True, 0)
            self._nav_pills[pid] = btn
        nav.pack_start(tabs, True, True, 0)
        self._tab_indicator = SlidingTabIndicator(count=len(PAGES))
        nav.pack_start(self._tab_indicator, False, False, 0)
        return nav

    def _build_dashboard_page(self):
        """Caelestia-inspired Bento Dashboard layout styled in warm RPG obsidian-oak & gold."""
        grid = Gtk.Grid()
        grid.set_row_spacing(12)
        grid.set_column_spacing(12)
        grid.set_column_homogeneous(True)
        grid.set_margin_top(6)
        grid.set_vexpand(True)
        grid.set_hexpand(True)

        # ---- Row 0, Col 0..1: SmallWeather card (click -> Cuaca tab) ----
        w_btn = Gtk.Button()
        w_btn.get_style_context().add_class("ggd-card-btn")
        w_btn.set_relief(Gtk.ReliefStyle.NONE)
        w_btn.set_tooltip_text("Buka detail cuaca")
        w_btn.connect("clicked", lambda *_: self._set_page(self._tab_index("weather")))
        w_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        w_box.set_halign(Gtk.Align.CENTER)
        w_box.set_valign(Gtk.Align.CENTER)
        self._d_w_icon = Gtk.Label(label="󰖐")
        self._d_w_icon.get_style_context().add_class("ggd-w-icon")
        w_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        w_info.set_valign(Gtk.Align.CENTER)
        self._d_w_temp = Gtk.Label(label="--°", xalign=0)
        self._d_w_temp.get_style_context().add_class("ggd-w-temp")
        self._d_w_desc = Gtk.Label(label="Memuat...", xalign=0)
        self._d_w_desc.get_style_context().add_class("ggd-w-desc")
        self._d_w_desc.set_ellipsize(Pango.EllipsizeMode.END)
        self._d_w_desc.set_max_width_chars(16)
        w_info.pack_start(self._d_w_temp, False, False, 0)
        w_info.pack_start(self._d_w_desc, False, False, 0)
        w_box.pack_start(self._d_w_icon, False, False, 0)
        w_box.pack_start(w_info, False, False, 0)
        w_btn.add(w_box)
        grid.attach(w_btn, 0, 0, 2, 1)

        # ---- Row 0, Col 2..3: User profile card (avatar + name + OS + uptime) ----
        u_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        u_card.get_style_context().add_class("ggd-card")
        avatar_path = ronan_common.get_account_avatar()
        surf = ronan_common.circular_surface(avatar_path, 52, device_scale=2) if avatar_path else None
        av_ring = Gtk.Box()
        av_ring.get_style_context().add_class("gg-avatar-ring")
        av_ring.set_valign(Gtk.Align.CENTER)
        if surf is not None:
            av_img = Gtk.Image.new_from_surface(surf)
            av_img.set_valign(Gtk.Align.CENTER)
            av_ring.add(av_img)
        else:
            av_lbl = Gtk.Label(label="󰀄")
            av_lbl.get_style_context().add_class("gg-avatar-fallback")
            av_ring.add(av_lbl)
        u_card.pack_start(av_ring, False, False, 0)

        u_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        u_col.set_valign(Gtk.Align.CENTER)
        try:
            import pwd as _pwd

            _pw = _pwd.getpwuid(os.getuid())
            full_name = (_pw.pw_gecos.split(",")[0] or _pw.pw_name).strip()
        except Exception:
            full_name = os.environ.get("USER", "User")
        u_name = Gtk.Label(label=full_name, xalign=0)
        u_name.get_style_context().add_class("ggd-user-name")
        u_name.set_ellipsize(Pango.EllipsizeMode.END)
        u_col.pack_start(u_name, False, False, 0)

        pills = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        os_icon, os_name = self._read_os_info()
        os_lbl = Gtk.Label(label=f"{os_icon} {os_name}".strip())
        os_lbl.get_style_context().add_class("ggd-user-pill")
        self._d_uptime_lbl = Gtk.Label(label=self._read_uptime() or "up --")
        self._d_uptime_lbl.get_style_context().add_class("ggd-user-pill")
        pills.pack_start(os_lbl, False, False, 0)
        pills.pack_start(self._d_uptime_lbl, False, False, 0)
        u_col.pack_start(pills, False, False, 0)
        u_card.pack_start(u_col, True, True, 0)
        grid.attach(u_card, 2, 0, 2, 1)

        # ---- Row 1, Col 0: Vertical DateTime clock (Caelestia DateTime.qml) ----
        dt_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        dt_card.get_style_context().add_class("ggd-card")
        dt_inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        dt_inner.set_valign(Gtk.Align.CENTER)
        dt_inner.set_vexpand(True)
        now = datetime.datetime.now()
        self._d_hh = Gtk.Label(label=now.strftime("%H"))
        self._d_hh.get_style_context().add_class("ggd-dt-num")
        d1 = Gtk.Label(label="•••")
        d1.get_style_context().add_class("ggd-dt-dots")
        self._d_mm = Gtk.Label(label=now.strftime("%M"))
        self._d_mm.get_style_context().add_class("ggd-dt-num")
        d2 = Gtk.Label(label="•••")
        d2.get_style_context().add_class("ggd-dt-dots")
        self._d_ss = Gtk.Label(label=now.strftime("%S"))
        self._d_ss.get_style_context().add_class("ggd-dt-num")
        for w in (self._d_hh, d1, self._d_mm, d2, self._d_ss):
            w.set_halign(Gtk.Align.CENTER)
            dt_inner.pack_start(w, False, False, 0)
        dt_card.pack_start(dt_inner, True, True, 0)
        grid.attach(dt_card, 0, 1, 1, 1)

        # ---- Row 1, Col 1..2: Compact Calendar card (click -> Kalender tab) ----
        cal_btn = Gtk.Button()
        cal_btn.get_style_context().add_class("ggd-card-btn")
        cal_btn.set_relief(Gtk.ReliefStyle.NONE)
        cal_btn.set_tooltip_text("Buka kalender lengkap")
        cal_btn.connect("clicked", lambda *_: self._set_page(self._tab_index("calendar")))
        cal_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cal_box.set_valign(Gtk.Align.CENTER)
        months_id = (
            "", "Januari", "Februari", "Maret", "April", "Mei", "Juni",
            "Juli", "Agustus", "September", "Oktober", "November", "Desember",
        )
        cal_title = Gtk.Label(label=f"{months_id[now.month]} {now.year}", xalign=0.5)
        cal_title.get_style_context().add_class("ggd-cal-title")
        cal_box.pack_start(cal_title, False, False, 0)

        cg = Gtk.Grid()
        cg.set_column_homogeneous(True)
        cg.set_row_spacing(3)
        cg.set_column_spacing(2)
        for ci, dow in enumerate(("Mi", "Sn", "Sl", "Rb", "Km", "Jm", "Sb")):
            dl = Gtk.Label(label=dow)
            dl.get_style_context().add_class("ggd-cal-dow")
            cg.attach(dl, ci, 0, 1, 1)
        cal_obj = calendar.Calendar(firstweekday=6)
        today = now.date()
        for ri, week in enumerate(cal_obj.monthdatescalendar(today.year, today.month)[:6], start=1):
            for ci, d in enumerate(week):
                lbl = Gtk.Label(label=str(d.day))
                ctx = lbl.get_style_context()
                ctx.add_class("ggd-cal-day")
                if d.month != today.month:
                    ctx.add_class("dim")
                elif d == today:
                    ctx.add_class("today")
                elif d.weekday() == 6:
                    ctx.add_class("sun")
                cg.attach(lbl, ci, ri, 1, 1)
        cal_box.pack_start(cg, True, True, 0)
        cal_btn.add(cal_box)
        grid.attach(cal_btn, 1, 1, 2, 1)

        # ---- Row 1, Col 3: Vertical 3-ring Resources (Caelestia Resources.qml) ----
        res_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        res_card.get_style_context().add_class("ggd-card")
        res_card.set_valign(Gtk.Align.FILL)
        self._d_ring_cpu = ResourceRing("󰻠", (0.96, 0.75, 0.34), size=62)
        self._d_ring_ram = ResourceRing("󰍛", (0.71, 0.50, 0.39), size=62)
        self._d_ring_ssd = ResourceRing("󰋊", (0.55, 0.71, 0.50), size=62)
        for rg in (self._d_ring_cpu, self._d_ring_ram, self._d_ring_ssd):
            res_card.pack_start(rg, True, True, 0)
        grid.attach(res_card, 3, 1, 1, 1)

        # ---- Row 0..1, Col 4..5: Tall Media Card (Caelestia dash/Media.qml) ----
        m_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        m_card.get_style_context().add_class("ggd-card")
        m_card.set_valign(Gtk.Align.FILL)

        self._d_art_canvas = DashArtCanvas(size=176)
        art_btn = Gtk.Button()
        art_btn.get_style_context().add_class("ggd-art-btn")
        art_btn.set_relief(Gtk.ReliefStyle.NONE)
        art_btn.set_tooltip_text("Buka Spotify")
        art_btn.connect("clicked", lambda *_: self._set_page(self._tab_index("media")))
        art_btn.add(self._d_art_canvas)
        m_card.pack_start(art_btn, True, True, 0)

        self._d_m_title = Gtk.Label(label="Tidak ada pemutaran", xalign=0.5)
        self._d_m_title.get_style_context().add_class("ggd-media-title")
        self._d_m_title.set_ellipsize(Pango.EllipsizeMode.END)
        self._d_m_title.set_max_width_chars(22)
        self._d_m_artist = Gtk.Label(label="Spotify", xalign=0.5)
        self._d_m_artist.get_style_context().add_class("ggd-media-artist")
        self._d_m_artist.set_ellipsize(Pango.EllipsizeMode.END)
        self._d_m_artist.set_max_width_chars(22)
        m_card.pack_start(self._d_m_title, False, False, 0)
        m_card.pack_start(self._d_m_artist, False, False, 0)

        self._d_m_bar = Gtk.ProgressBar()
        self._d_m_bar.get_style_context().add_class("ggd-media-bar")
        m_card.pack_start(self._d_m_bar, False, False, 2)

        t_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._d_m_pos = Gtk.Label(label="0:00", xalign=0)
        self._d_m_pos.get_style_context().add_class("ggd-media-time")
        self._d_m_dur = Gtk.Label(label="0:00", xalign=1)
        self._d_m_dur.get_style_context().add_class("ggd-media-time")
        t_row.pack_start(self._d_m_pos, True, True, 0)
        t_row.pack_end(self._d_m_dur, False, False, 0)
        m_card.pack_start(t_row, False, False, 0)

        ctls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        ctls.set_halign(Gtk.Align.CENTER)
        b_prev = Gtk.Button(label=PREV_ICON)
        b_prev.get_style_context().add_class("ggd-media-ctl")
        b_prev.connect("clicked", lambda *_: self._dash_media_action("previous"))
        self._d_m_play = Gtk.Button(label=PLAY_ICON)
        self._d_m_play.get_style_context().add_class("ggd-media-ctl")
        self._d_m_play.get_style_context().add_class("primary")
        self._d_m_play.connect("clicked", lambda *_: self._dash_media_action("play-pause"))
        b_next = Gtk.Button(label=NEXT_ICON)
        b_next.get_style_context().add_class("ggd-media-ctl")
        b_next.connect("clicked", lambda *_: self._dash_media_action("next"))
        for b in (b_prev, self._d_m_play, b_next):
            ctls.pack_start(b, False, False, 0)
        m_card.pack_start(ctls, False, False, 2)
        grid.attach(m_card, 4, 0, 2, 2)

        # Hydrate initial cached weather & stats
        cached_w, _ = _load_golden_weather_cache()
        if not cached_w:
            cached_w, _ = classic.load_cached_weather()
        if cached_w:
            self._update_dash_weather(cached_w)
        self._refresh_dash_async()
        return grid

    @staticmethod
    def _tab_index(pid):
        for i, (p, _l, _i, _c) in enumerate(PAGES):
            if p == pid:
                return i
        return 0

    def _dash_media_action(self, action):
        def worker():
            try:
                spotify_media.action(action)
            except Exception:
                pass
            GLib.timeout_add(180, lambda: (self._refresh_dash_async(), False)[1])
        threading.Thread(target=worker, daemon=True).start()

    def _update_dash_weather(self, data):
        if not data or getattr(self, "_d_w_temp", None) is None:
            return
        self._d_w_icon.set_text(classic.weather_icon_for_code(data.get("code")))
        self._d_w_temp.set_text(f"{data.get('temp_c', '--')}°")
        self._d_w_desc.set_text(data.get("desc") or data.get("location") or "")

    def _refresh_dash_async(self):
        if not self._alive or getattr(self, "_dash_busy", False):
            return
        self._dash_busy = True

        def worker():
            stats = {}
            media = None
            try:
                stats = {
                    "cpu": ronan_common.read_cpu_percent() if hasattr(ronan_common, "read_cpu_percent") else 0,
                    "ram": 0,
                    "ssd": 0,
                }
            except Exception:
                pass
            try:
                with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                    info = {}
                    for ln in fh:
                        parts = ln.split()
                        if len(parts) >= 2:
                            info[parts[0].rstrip(":")] = float(parts[1])
                    tot = info.get("MemTotal", 1.0)
                    avail = info.get("MemAvailable", tot)
                    stats["ram"] = max(0.0, min(100.0, (tot - avail) * 100.0 / tot))
            except Exception:
                pass
            try:
                st = os.statvfs("/")
                tot = float(st.f_blocks * st.f_frsize)
                free = float(st.f_bavail * st.f_frsize)
                stats["ssd"] = ((tot - free) * 100.0 / tot) if tot > 0 else 0.0
            except Exception:
                pass
            try:
                if not stats.get("cpu"):
                    s1 = [int(x) for x in open("/proc/stat").readline().split()[1:5]]
                    time.sleep(0.12)
                    s2 = [int(x) for x in open("/proc/stat").readline().split()[1:5]]
                    dt = max(1, sum(s2) - sum(s1))
                    stats["cpu"] = 100.0 * (1.0 - (s2[3] - s1[3]) / float(dt))
            except Exception:
                pass
            try:
                media = spotify_media.query_spotify()
                if media and media.get("art_url"):
                    media["art_path"] = spotify_media.fetch_art(media.get("art_url")) or ""
            except Exception:
                media = None

            def apply_ui():
                self._dash_busy = False
                if not self._alive:
                    return False
                if getattr(self, "_d_ring_cpu", None) is not None:
                    self._d_ring_cpu.set_value(stats.get("cpu", 0))
                    self._d_ring_ram.set_value(stats.get("ram", 0))
                    self._d_ring_ssd.set_value(stats.get("ssd", 0))
                if getattr(self, "_d_uptime_lbl", None) is not None:
                    up = self._read_uptime()
                    if up:
                        self._d_uptime_lbl.set_text(up)
                if getattr(self, "_d_m_title", None) is not None:
                    if media:
                        title = media.get("title") or "Tidak ada pemutaran"
                        artist = media.get("artist") or "Spotify"
                        self._d_m_title.set_text(title)
                        self._d_m_artist.set_text(artist)
                        playing = str(media.get("status", "")).lower() == "playing"
                        self._d_m_play.set_label(PAUSE_ICON if playing else PLAY_ICON)
                        pos = float(media.get("pos") or 0.0)
                        dur = float(media.get("length") or 0.0)
                        self._d_m_bar.set_fraction(max(0.0, min(1.0, pos / dur)) if dur > 0 else 0.0)
                        if getattr(self, "_d_m_pos", None) is not None:
                            self._d_m_pos.set_text(classic.format_seconds(pos))
                            self._d_m_dur.set_text(classic.format_seconds(dur))
                        art = media.get("art_path") or ""
                        if art != getattr(self, "_d_last_art", ""):
                            self._d_last_art = art
                            if getattr(self, "_d_art_canvas", None) is not None:
                                self._d_art_canvas.set_art_path(art)
                    else:
                        self._d_m_title.set_text("Tidak ada pemutaran")
                        self._d_m_artist.set_text("Spotify")
                        self._d_m_play.set_label(PLAY_ICON)
                        self._d_m_bar.set_fraction(0.0)
                        if getattr(self, "_d_m_pos", None) is not None:
                            self._d_m_pos.set_text("0:00")
                            self._d_m_dur.set_text("0:00")
                        if getattr(self, "_d_art_canvas", None) is not None and getattr(self, "_d_last_art", ""):
                            self._d_last_art = ""
                            self._d_art_canvas.set_art_path("")
                return False

            GLib.idle_add(apply_ui)

        threading.Thread(target=worker, daemon=True).start()

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_size_request(760, -1)
        root.get_style_context().add_class("center-popup")
        self.anim_widget = ronan_common.setup_popup_anim(root)
        self.add(self.anim_widget)

        root.pack_start(self._build_nav(), False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(140)
        self.stack.set_interpolate_size(False)
        self.stack.set_hhomogeneous(False)
        self.stack.set_vhomogeneous(True)
        self.stack.set_size_request(-1, 396)
        root.pack_start(self.stack, True, True, 0)

        self.stack.add_named(self._build_dashboard_page(), "dashboard")
        self.stack.add_named(self._build_calendar_page(), "calendar")
        self.stack.add_named(self._build_weather_page(), "weather")
        self.stack.add_named(self._build_media_page(), "media")
        self.stack.add_named(self._build_monitor_page(), "monitor")
        self.stack.add_named(self._build_wallpapers_page(), "wallpapers")

        self._page_idx = 0
        if self._auto_start:
            self._set_page(self._page_idx, animate=False)
            self._tick_id = GLib.timeout_add_seconds(1, self._tick_1s)
        else:
            pid = PAGES[self._page_idx][0]
            self.stack.set_visible_child_name(pid)
            self._apply_page_chrome(pid)
            for name, btn in self._nav_pills.items():
                ctx = btn.get_style_context()
                if name == pid:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")

    def _apply_page_chrome(self, pid):
        return

    def _update_clock(self):
        now = datetime.datetime.now()
        if getattr(self, "clock_lbl", None) is not None:
            self.clock_lbl.set_text(now.strftime("%H:%M"))
        if getattr(self, "clock_sec_lbl", None) is not None:
            self.clock_sec_lbl.set_text(now.strftime(":%S"))
        if getattr(self, "header_date_lbl", None) is not None:
            self.header_date_lbl.set_text(classic.format_id_date(now.date(), short_month=True))
        if getattr(self, "_d_hh", None) is not None:
            self._d_hh.set_text(now.strftime("%H"))
            self._d_mm.set_text(now.strftime("%M"))
            self._d_ss.set_text(now.strftime("%S"))
        self._update_user_meta()

    def _play_open_slide(self):
        """Caelestia Wrapper.qml style GPU-composited drop-down + fade using frame clock."""
        if getattr(self, "_open_tick_id", 0):
            try:
                self.remove_tick_callback(self._open_tick_id)
            except Exception:
                pass
            self._open_tick_id = 0
        base_top = 34
        start_top = 14
        duration_us = 210_000
        fc = self.get_frame_clock()
        start_us = {"v": fc.get_frame_time() if fc is not None else 0}
        try:
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, start_top)
            self.set_opacity(0.0)
        except Exception:
            return

        def _tick(widget, frame_clock):
            if not self._alive:
                self._open_tick_id = 0
                return GLib.SOURCE_REMOVE
            now_us = frame_clock.get_frame_time()
            if start_us["v"] <= 0:
                start_us["v"] = now_us
            t = (now_us - start_us["v"]) / float(duration_us)
            if t >= 1.0:
                try:
                    GtkLayerShell.set_margin(widget, GtkLayerShell.Edge.TOP, base_top)
                    widget.set_opacity(1.0)
                except Exception:
                    pass
                self._open_tick_id = 0
                return GLib.SOURCE_REMOVE
            eased = _cubic_bezier_ease(t, 0.2, 0.0, 0.0, 1.0)
            cur_top = int(round(start_top + (base_top - start_top) * eased))
            try:
                GtkLayerShell.set_margin(widget, GtkLayerShell.Edge.TOP, cur_top)
                widget.set_opacity(min(1.0, eased * 1.15))
            except Exception:
                pass
            return GLib.SOURCE_CONTINUE

        self._open_tick_id = self.add_tick_callback(_tick)

    def on_open(self, initial_page="dashboard"):
        if initial_page not in {p for p, _l, _i, _c in PAGES}:
            initial_page = "dashboard"
        now = datetime.datetime.now()
        today = now.date()
        self._update_clock()
        if today != getattr(self, "_cal_last_today", None):
            self._cal_year = today.year
            self._cal_month = today.month
            self._cal_selected = today
            if getattr(self, "cal_grid", None) is not None:
                self._render_calendar()
        target_idx = next((i for i, (pid, _l, _i, _c) in enumerate(PAGES) if pid == initial_page), 0)
        self._set_page(target_idx, animate=False)
        GLib.idle_add(lambda: (self._play_open_slide(), False)[1])
        if not self._tick_id:
            self._tick_id = GLib.timeout_add_seconds(1, self._tick_1s)
        pid = PAGES[self._page_idx][0]
        if pid == "media":
            self._refresh_media_async()
        elif pid == "monitor":
            self._refresh_monitor_async()
        self._update_visualizer()

    def on_close_hide(self):
        if self._tick_id:
            GLib.source_remove(self._tick_id)
            self._tick_id = 0
        self._stop_media_tick()
        if getattr(self, "media_viz", None) is not None:
            try:
                self.media_viz.set_active(False)
            except Exception:
                pass

    def _set_page(self, idx, animate=True):
        idx = idx % len(PAGES)
        pid = PAGES[idx][0]
        if getattr(self, "_page_idx", -1) != idx:
            if getattr(self, "lyrics_scroll", None) is not None:
                try:
                    self.lyrics_scroll.get_vadjustment().set_value(0)
                except Exception:
                    pass
        self._page_idx = idx
        # Mark animation window so background 1s polls never stall a frame
        self._tab_anim_until = time.monotonic() + (0.18 if animate else 0.0)
        if not animate:
            self.stack.set_transition_duration(0)
        self.stack.set_visible_child_name(pid)
        if not animate:
            GLib.idle_add(lambda: (self.stack.set_transition_duration(140), False)[1])
        if getattr(self, "_tab_indicator", None) is not None:
            self._tab_indicator.set_active_index(idx, animate=animate)
        # Gtk.Stack ignores set_visible_child_name while the window is still
        # unmapped (first open happens before show_all), so re-apply once shown.
        self._stack_pending_pid = pid
        GLib.idle_add(self._sync_stack_visible)
        for name, btn in self._nav_pills.items():
            ctx = btn.get_style_context()
            if name == pid:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        self._apply_page_chrome(pid)
        if animate:
            # Defer heavy page loads until the slide animation has finished
            GLib.timeout_add(170, lambda _p=pid: (self._ensure_page_loaded(_p), False)[1])
        else:
            self._ensure_page_loaded(pid)
        if pid == "media":
            self._start_media_tick()
        else:
            self._stop_media_tick()
        self._update_visualizer()

    def _sync_stack_visible(self, _attempt=0):
        pid = getattr(self, "_stack_pending_pid", None)
        if not self._alive or pid is None:
            return False
        try:
            child = self.stack.get_visible_child_name()
        except Exception:
            child = None
        if child == pid:
            return False
        try:
            mapped = self.get_mapped()
        except Exception:
            mapped = False
        if not mapped:
            if _attempt < 20:
                GLib.timeout_add(16, lambda: (self._sync_stack_visible(_attempt + 1), False)[1])
            return False
        dur = self.stack.get_transition_duration()
        self.stack.set_transition_duration(0)
        self.stack.set_visible_child_name(pid)
        self.stack.set_transition_duration(dur or 150)
        self._update_visualizer()
        return False

    def _ensure_page_loaded(self, pid):
        if pid == "weather":
            if not self._weather_loaded:
                self._weather_loaded = True
                GLib.idle_add(lambda: (self._init_weather(force=False), False)[1])
        elif pid == "media":
            self._media_loaded = True
            if not self._media_busy:
                GLib.timeout_add(40, lambda: (self._refresh_media_async(), False)[1])
        elif pid == "monitor":
            self._monitor_loaded = True
            if not self._mon_busy:
                GLib.timeout_add(40, lambda: (self._refresh_monitor_async(), False)[1])
        elif pid == "wallpapers":
            if not self._wallpapers_loaded:
                self._wallpapers_loaded = True
                GLib.idle_add(lambda: (self._reload_wallpapers(), False)[1])

    def _start_media_tick(self):
        if not self._media_tick_id and self._alive:
            self._media_tick_id = GLib.timeout_add(250, self._media_tick)

    def _stop_media_tick(self):
        if self._media_tick_id:
            try:
                GLib.source_remove(self._media_tick_id)
            except Exception:
                pass
            self._media_tick_id = 0

    def _media_tick(self):
        if not self._alive or PAGES[self._page_idx][0] != "media":
            self._media_tick_id = 0
            return False
        self._update_position_and_lyrics()
        self._update_visualizer()
        return True

    def _tick_1s(self):
        if not self._alive:
            self._tick_id = 0
            return False
        now = datetime.datetime.now()
        today = now.date()
        self._update_clock()
        if today != getattr(self, "_cal_last_today", None):
            self._cal_year = today.year
            self._cal_month = today.month
            self._cal_selected = today
            if getattr(self, "cal_grid", None) is not None:
                self._render_calendar()
        pid = PAGES[self._page_idx][0]
        if time.monotonic() < getattr(self, "_tab_anim_until", 0.0):
            return True
        if pid == "dashboard":
            self._refresh_dash_async()
        elif pid == "media":
            self._refresh_media_async()
        elif pid == "monitor":
            self._mon_tick += 1
            self._refresh_monitor_async()
        return True

    def _update_visualizer(self):
        if getattr(self, "media_viz", None) is None:
            return
        pid = PAGES[self._page_idx][0]
        active = (
            self._alive
            and pid == "media"
            and self._media_ready
            and self._media_playing
            and self.get_visible()
        )
        try:
            self.media_viz.set_active(active)
        except Exception:
            pass

    def _open_spotify(self, *_args):
        spotify_media.open_spotify()
        GLib.timeout_add_seconds(2, lambda: (self._refresh_media_async(), False)[1])
        return True

    # ---- Page 1: Indonesian National Calendar (two-column grid + agenda) ----
    def _build_calendar_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        now = datetime.datetime.now()
        today = now.date()
        self._cal_year = today.year
        self._cal_month = today.month
        self._cal_selected = today
        self._cal_last_today = today
        self._day_cells = []

        cols = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)

        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        left.get_style_context().add_class("gg-card")
        left.set_size_request(304, -1)

        mnav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prev_m = Gtk.Button(label="‹")
        prev_m.set_tooltip_text("Bulan sebelumnya")
        prev_m.get_style_context().add_class("gg-cal-nav")
        prev_m.connect("clicked", lambda *_: self._step_cal_month(-1))
        mnav.pack_start(prev_m, False, False, 0)

        self.cal_month_lbl = Gtk.Label(label="", xalign=0.5)
        self.cal_month_lbl.get_style_context().add_class("gg-cal-month")
        mnav.pack_start(self.cal_month_lbl, True, True, 0)

        today_btn = Gtk.Button(label="Hari Ini")
        today_btn.get_style_context().add_class("gg-today-btn")
        today_btn.connect("clicked", self._jump_today)
        mnav.pack_start(today_btn, False, False, 0)

        next_m = Gtk.Button(label="›")
        next_m.set_tooltip_text("Bulan berikutnya")
        next_m.get_style_context().add_class("gg-cal-nav")
        next_m.connect("clicked", lambda *_: self._step_cal_month(1))
        mnav.pack_end(next_m, False, False, 0)
        left.pack_start(mnav, False, False, 0)

        self.cal_grid = Gtk.Grid()
        self.cal_grid.set_column_homogeneous(True)
        self.cal_grid.set_column_spacing(2)
        self.cal_grid.set_row_spacing(2)
        for col, dow in enumerate(classic.ID_WEEKDAYS_SHORT):
            dlbl = Gtk.Label(label=dow, xalign=0.5)
            dlbl.get_style_context().add_class("gg-cal-dow")
            if col == 0:
                dlbl.get_style_context().add_class("sunday")
            self.cal_grid.attach(dlbl, col, 0, 1, 1)
        left.pack_start(self.cal_grid, False, False, 0)

        legend = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        legend.set_halign(Gtk.Align.CENTER)
        legend.set_margin_top(2)
        for dot_cls, text in (("holiday", "Libur Nasional / Minggu"), ("cuti", "Cuti Bersama")):
            item = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            dot = Gtk.Label(label="●")
            dot.get_style_context().add_class("gg-legend-dot")
            dot.get_style_context().add_class(dot_cls)
            lbl = Gtk.Label(label=text)
            lbl.get_style_context().add_class("gg-legend")
            item.pack_start(dot, False, False, 0)
            item.pack_start(lbl, False, False, 0)
            legend.pack_start(item, False, False, 0)
        left.pack_start(legend, False, False, 0)
        cols.pack_start(left, False, False, 0)

        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        right.set_hexpand(True)

        self.cal_notice_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.cal_notice_box.get_style_context().add_class("gg-notice")
        self.cal_notice_title = Gtk.Label(label="", xalign=0)
        self.cal_notice_title.set_ellipsize(Pango.EllipsizeMode.END)
        self.cal_notice_title.set_max_width_chars(34)
        self.cal_notice_title.get_style_context().add_class("gg-notice-title")
        self.cal_notice_sub = Gtk.Label(label="", xalign=0)
        self.cal_notice_sub.set_line_wrap(True)
        self.cal_notice_sub.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.cal_notice_sub.set_lines(2)
        self.cal_notice_sub.set_ellipsize(Pango.EllipsizeMode.END)
        self.cal_notice_sub.set_max_width_chars(34)
        self.cal_notice_sub.get_style_context().add_class("gg-notice-sub")
        self.cal_notice_box.pack_start(self.cal_notice_title, False, False, 0)
        self.cal_notice_box.pack_start(self.cal_notice_sub, False, False, 0)
        right.pack_start(self.cal_notice_box, False, False, 0)

        self.cal_hol_hdr = Gtk.Label(label="AGENDA & HARI LIBUR", xalign=0)
        self.cal_hol_hdr.get_style_context().add_class("gg-section-title")
        self.cal_hol_hdr.set_ellipsize(Pango.EllipsizeMode.END)
        right.pack_start(self.cal_hol_hdr, False, False, 0)

        hol_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        hol_card.get_style_context().add_class("gg-lyrics-card")
        hol_scroll = Gtk.ScrolledWindow()
        hol_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        hol_scroll.set_min_content_height(0)
        hol_scroll.set_vexpand(True)
        hol_scroll.get_style_context().add_class("gg-scroll")
        self.cal_hol_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        hol_scroll.add(self.cal_hol_list)
        hol_card.pack_start(hol_scroll, True, True, 0)
        right.pack_start(hol_card, True, True, 0)

        cols.pack_start(right, True, True, 0)
        box.pack_start(cols, True, True, 0)
        box.set_vexpand(True)

        self._render_calendar()
        return box

    def _render_calendar(self):
        year, month = self._cal_year, self._cal_month
        today = datetime.date.today()
        self._cal_last_today = today
        self.cal_month_lbl.set_text(f"{classic.ID_MONTHS[month]} {year}")

        classic.fetch_id_holidays_async(year, self._on_holidays_fetched)
        holidays_map = {}
        for y in {year - 1, year, year + 1}:
            holidays_map.update(classic.get_id_holidays(y))

        for cell in self._day_cells:
            self.cal_grid.remove(cell)
        self._day_cells.clear()

        weeks = calendar.Calendar(firstweekday=calendar.SUNDAY).monthdatescalendar(year, month)
        while len(weeks) < 6:
            last_day = weeks[-1][-1]
            weeks.append([last_day + datetime.timedelta(days=i + 1) for i in range(7)])

        for row_idx, week in enumerate(weeks[:6], start=1):
            for col_idx, dt in enumerate(week):
                in_month = dt.month == month
                is_sun = col_idx == 0
                is_today = dt == today
                is_selected = dt == self._cal_selected
                hol = holidays_map.get(dt)

                btn = Gtk.Button()
                ctx = btn.get_style_context()
                ctx.add_class("gg-cal-day")
                if not in_month:
                    ctx.add_class("muted")
                if is_sun:
                    ctx.add_class("sunday")
                if hol is not None:
                    ctx.add_class("cuti" if hol[1] == "cuti" else "holiday")
                if is_selected and not is_today:
                    ctx.add_class("selected")
                if is_today:
                    ctx.add_class("today")

                inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
                num = Gtk.Label(label=str(dt.day), xalign=0.5)
                inner.pack_start(num, False, False, 0)
                dot = Gtk.Label(label="●" if hol is not None else " ", xalign=0.5)
                dot.get_style_context().add_class("gg-cal-dot")
                if hol is not None:
                    dot.get_style_context().add_class("cuti" if hol[1] == "cuti" else "holiday")
                inner.pack_start(dot, False, False, 0)
                btn.add(inner)

                if hol is not None:
                    kind_txt = "Cuti Bersama" if hol[1] == "cuti" else "Libur Nasional"
                    btn.set_tooltip_text(
                        f"{classic.format_id_date(dt, short_month=True)} · {kind_txt}: {hol[0]}"
                    )
                elif is_sun:
                    btn.set_tooltip_text(
                        f"{classic.format_id_date(dt, short_month=True)} · Minggu (Tanggal Merah)"
                    )
                else:
                    btn.set_tooltip_text(classic.format_id_date(dt, short_month=True))

                btn.connect("clicked", self._select_cal_day, dt)
                self.cal_grid.attach(btn, col_idx, row_idx, 1, 1)
                self._day_cells.append(btn)
        self.cal_grid.show_all()

        sel = self._cal_selected
        sel_hol = holidays_map.get(sel)
        nctx = self.cal_notice_box.get_style_context()
        nctx.remove_class("holiday")
        nctx.remove_class("cuti")
        prefix = "Hari Ini" if sel == today else classic.format_id_date(sel, short_month=True)

        if sel_hol is not None:
            hname, hkind = sel_hol
            nctx.add_class("cuti" if hkind == "cuti" else "holiday")
            kind_lbl = "Cuti Bersama" if hkind == "cuti" else "Libur Nasional"
            self.cal_notice_title.set_text(f"󰃭  {prefix} · {kind_lbl}")
            self.cal_notice_sub.set_text(hname)
        elif sel.weekday() == 6:
            nctx.add_class("holiday")
            self.cal_notice_title.set_text(f"󰃭  {prefix} · Akhir Pekan (Tanggal Merah)")
            nxt = self._find_next_holiday(today)
            if nxt:
                ndt, nname, _nkind = nxt
                self.cal_notice_sub.set_text(
                    f"Berikutnya: {ndt.day} {classic.ID_MONTHS_SHORT[ndt.month]} · {nname} "
                    f"({self._rel_days_label(ndt, today)})"
                )
            else:
                self.cal_notice_sub.set_text("Hari Minggu")
        else:
            self.cal_notice_title.set_text(f"󰃭  {prefix} · Hari Kerja")
            nxt = self._find_next_holiday(sel if sel >= today else today)
            if nxt:
                ndt, nname, _nkind = nxt
                self.cal_notice_sub.set_text(
                    f"Libur berikutnya: {ndt.day} {classic.ID_MONTHS_SHORT[ndt.month]} · {nname} "
                    f"({self._rel_days_label(ndt, today)})"
                )
            else:
                self.cal_notice_sub.set_text("Tidak ada agenda libur tercatat")

        for ch in self.cal_hol_list.get_children():
            self.cal_hol_list.remove(ch)

        month_hols = sorted(
            (
                (dt, info[0], info[1])
                for dt, info in holidays_map.items()
                if dt.year == year and dt.month == month
            ),
            key=lambda x: x[0],
        )
        self.cal_hol_hdr.set_text(
            f"AGENDA & LIBUR · {classic.ID_MONTHS[month].upper()} {year}"
        )

        if not month_hols:
            empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            empty_box.set_margin_top(12)
            lbl = Gtk.Label(
                label=f"Tidak ada tanggal merah nasional di {classic.ID_MONTHS[month]} {year}",
                xalign=0.5,
            )
            lbl.set_line_wrap(True)
            lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            lbl.set_max_width_chars(28)
            lbl.set_justify(Gtk.Justification.CENTER)
            lbl.get_style_context().add_class("gg-muted")
            empty_box.pack_start(lbl, False, False, 0)
            nxt = self._find_next_holiday(datetime.date(year, month, 1))
            if nxt:
                ndt, nname, nkind = nxt
                ktxt = "Cuti Bersama" if nkind == "cuti" else "Libur Nasional"
                sub = Gtk.Label(
                    label=f"Terdekat: {ndt.day} {classic.ID_MONTHS_SHORT[ndt.month]} {ndt.year} · "
                    f"{nname} ({ktxt})",
                    xalign=0.5,
                )
                sub.set_line_wrap(True)
                sub.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                sub.set_max_width_chars(28)
                sub.set_justify(Gtk.Justification.CENTER)
                sub.get_style_context().add_class("gg-hol-meta")
                empty_box.pack_start(sub, False, False, 0)
            self.cal_hol_list.pack_start(empty_box, False, False, 0)
        else:
            for dt, hname, hkind in month_hols:
                row_btn = Gtk.Button()
                row_btn.get_style_context().add_class("gg-hol-row")
                row_btn.connect("clicked", self._select_cal_day, dt)

                rbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
                dbadge = Gtk.Label(label=f"{dt.day:02d} {classic.ID_MONTHS_SHORT[dt.month]}")
                dbadge.set_size_request(52, -1)
                dbadge.get_style_context().add_class("gg-hol-date")
                if hkind == "cuti":
                    dbadge.get_style_context().add_class("cuti")
                rbox.pack_start(dbadge, False, False, 0)

                mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
                t_lbl = Gtk.Label(label=hname, xalign=0)
                t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                t_lbl.set_max_width_chars(25)
                t_lbl.get_style_context().add_class("gg-hol-name")
                ktxt = "Cuti Bersama" if hkind == "cuti" else "Libur Nasional"
                wd_txt = classic.ID_WEEKDAYS_FULL[dt.weekday()]
                rel = self._rel_days_label(dt, today)
                m_lbl = Gtk.Label(label=f"{wd_txt} · {ktxt} · {rel}", xalign=0)
                m_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                m_lbl.set_max_width_chars(27)
                m_lbl.get_style_context().add_class("gg-hol-meta")
                mid.pack_start(t_lbl, False, False, 0)
                mid.pack_start(m_lbl, False, False, 0)
                rbox.pack_start(mid, True, True, 0)

                row_btn.add(rbox)
                self.cal_hol_list.pack_start(row_btn, False, False, 0)

            upcoming = sorted(
                (
                    (dt, info[0], info[1])
                    for dt, info in holidays_map.items()
                    if (dt.year, dt.month) > (year, month) and dt >= today
                ),
                key=lambda x: x[0],
            )[:2]
            if upcoming:
                sep = Gtk.Label(label="LIBUR MENDATANG", xalign=0)
                sep.get_style_context().add_class("gg-section-title")
                sep.set_margin_top(4)
                self.cal_hol_list.pack_start(sep, False, False, 0)
                for dt, hname, hkind in upcoming:
                    row_btn = Gtk.Button()
                    row_btn.get_style_context().add_class("gg-hol-row")
                    row_btn.connect("clicked", self._select_cal_day, dt)
                    rbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
                    dbadge = Gtk.Label(label=f"{dt.day:02d} {classic.ID_MONTHS_SHORT[dt.month]}")
                    dbadge.set_size_request(52, -1)
                    dbadge.get_style_context().add_class("gg-hol-date")
                    if hkind == "cuti":
                        dbadge.get_style_context().add_class("cuti")
                    rbox.pack_start(dbadge, False, False, 0)
                    mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
                    t_lbl = Gtk.Label(label=hname, xalign=0)
                    t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                    t_lbl.set_max_width_chars(25)
                    t_lbl.get_style_context().add_class("gg-hol-name")
                    ktxt = "Cuti Bersama" if hkind == "cuti" else "Libur Nasional"
                    rel = self._rel_days_label(dt, today)
                    m_lbl = Gtk.Label(label=f"{ktxt} · {rel}", xalign=0)
                    m_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                    m_lbl.set_max_width_chars(27)
                    m_lbl.get_style_context().add_class("gg-hol-meta")
                    mid.pack_start(t_lbl, False, False, 0)
                    mid.pack_start(m_lbl, False, False, 0)
                    rbox.pack_start(mid, True, True, 0)
                    row_btn.add(rbox)
                    self.cal_hol_list.pack_start(row_btn, False, False, 0)

        self.cal_hol_list.show_all()

    # ---- Page 2: Clean airy Weather dashboard (reference layout) ----
    def _set_map_mode(self, mode):
        self._w_map_mode = mode
        if getattr(self, "_w_map_canvas", None) is not None:
            self._w_map_canvas.set_mode(mode)
        if getattr(self, "_w_legend_bar", None) is not None:
            self._w_legend_bar.set_mode(mode)
        meta = {
            "temp": ("Suhu", "Rendah", "Tinggi"),
            "rain": ("Hujan", "Ringan", "Lebat"),
            "cloud": ("Awan", "Cerah", "Tebal"),
            "wind": ("Angin", "Tenang", "Kencang"),
            "pressure": ("Tekanan", "Rendah", "Tinggi"),
        }.get(mode, ("Suhu", "Rendah", "Tinggi"))
        if getattr(self, "_w_legend_title", None) is not None:
            self._w_legend_title.set_text(meta[0])
            self._w_legend_lo.set_text(meta[1])
            self._w_legend_hi.set_text(meta[2])
        for k, btn in self._w_map_chips.items():
            ctx = btn.get_style_context()
            if k == mode:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _build_weather_page(self):
        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=22)
        root.set_margin_top(6)
        root.set_margin_bottom(4)
        root.set_vexpand(True)

        # ---- Left Column: hero + 5-day forecast + AQI + sunrise/sunset ----
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        left.set_size_request(290, -1)
        left.set_hexpand(True)

        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.w_icon = Gtk.Label(label="󰖐")
        self.w_icon.get_style_context().add_class("ggw-hero-icon")
        self.w_icon.set_valign(Gtk.Align.CENTER)
        hero.pack_start(self.w_icon, False, False, 0)

        hero_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        hero_col.set_valign(Gtk.Align.CENTER)
        self.w_loc = Gtk.Label(label="Memuat lokasi...", xalign=0)
        self.w_loc.get_style_context().add_class("ggw-coords")
        self.w_loc.set_ellipsize(Pango.EllipsizeMode.END)
        self.w_loc.set_max_width_chars(24)
        self.w_temp = Gtk.Label(label="--°", xalign=0)
        self.w_temp.get_style_context().add_class("ggw-temp")
        self.w_hi_lo = Gtk.Label(label="↑--°  ↓--°", xalign=0)
        self.w_hi_lo.get_style_context().add_class("ggw-hilo")
        hero_col.pack_start(self.w_loc, False, False, 0)
        hero_col.pack_start(self.w_temp, False, False, 0)
        hero_col.pack_start(self.w_hi_lo, False, False, 0)
        hero.pack_start(hero_col, True, True, 0)

        refresh_btn = Gtk.Button()
        refresh_btn.get_style_context().add_class("ggw-refresh")
        refresh_btn.set_valign(Gtk.Align.CENTER)
        refresh_btn.set_tooltip_text("Muat ulang cuaca")
        ricon = Gtk.Label(label="󰑐")
        ricon.get_style_context().add_class("icon")
        refresh_btn.add(ricon)
        refresh_btn.connect("clicked", lambda *_: self._init_weather(force=True))
        hero.pack_end(refresh_btn, False, False, 0)
        left.pack_start(hero, False, False, 0)

        # 5-day forecast (clean borderless rows)
        self._w_forecast_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._w_forecast_box.set_vexpand(True)
        self._w_forecast_box.set_valign(Gtk.Align.CENTER)
        left.pack_start(self._w_forecast_box, True, True, 2)

        # Air Quality Index spectrum bar
        aqi_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        aqi_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        aqi_lbl = Gtk.Label(label="Kualitas Udara", xalign=0)
        aqi_lbl.get_style_context().add_class("ggw-section-lbl")
        self._w_aqi_val = Gtk.Label(label="—", xalign=1)
        self._w_aqi_val.get_style_context().add_class("ggw-aqi-val")
        aqi_head.pack_start(aqi_lbl, True, True, 0)
        aqi_head.pack_end(self._w_aqi_val, False, False, 0)
        self._w_aqi_bar = AqiBar()
        aqi_box.pack_start(aqi_head, False, False, 0)
        aqi_box.pack_start(self._w_aqi_bar, False, False, 0)
        left.pack_start(aqi_box, False, False, 2)

        # Sunrise / Sunset progress bar
        sun_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        sun_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sr_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        sr_ic = Gtk.Label(label="󰖜", xalign=0)
        sr_ic.get_style_context().add_class("ggw-sun-icon")
        sr_txt = Gtk.Label(label="Terbit", xalign=0)
        sr_txt.get_style_context().add_class("ggw-sun-lbl")
        sr_col.pack_start(sr_ic, False, False, 0)
        sr_col.pack_start(sr_txt, False, False, 0)

        ss_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        ss_ic = Gtk.Label(label="󰖛", xalign=1)
        ss_ic.get_style_context().add_class("ggw-sun-icon")
        ss_txt = Gtk.Label(label="Terbenam", xalign=1)
        ss_txt.get_style_context().add_class("ggw-sun-lbl")
        ss_col.pack_start(ss_ic, False, False, 0)
        ss_col.pack_start(ss_txt, False, False, 0)

        sun_top.pack_start(sr_col, False, False, 0)
        sun_top.pack_end(ss_col, False, False, 0)
        self._w_sun_bar = SunProgressBar()
        sun_times = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._w_sr_time = Gtk.Label(label="--:--", xalign=0)
        self._w_sr_time.get_style_context().add_class("ggw-sun-time")
        self._w_ss_time = Gtk.Label(label="--:--", xalign=1)
        self._w_ss_time.get_style_context().add_class("ggw-sun-time")
        sun_times.pack_start(self._w_sr_time, True, True, 0)
        sun_times.pack_end(self._w_ss_time, False, False, 0)
        sun_box.pack_start(sun_top, False, False, 0)
        sun_box.pack_start(self._w_sun_bar, False, False, 0)
        sun_box.pack_start(sun_times, False, False, 0)
        left.pack_start(sun_box, False, False, 0)

        root.pack_start(left, True, True, 0)

        # ---- Right Column: map card + borderless 2x3 metric grid ----
        right = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        right.set_size_request(330, -1)
        right.set_hexpand(True)

        map_overlay = Gtk.Overlay()
        map_overlay.set_vexpand(True)
        self._w_map_canvas = WeatherMapCanvas()
        map_overlay.add(self._w_map_canvas)

        # Top-left floating mode chip bar
        chip_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        chip_bar.get_style_context().add_class("ggw-chip-bar")
        chip_bar.set_halign(Gtk.Align.START)
        chip_bar.set_valign(Gtk.Align.START)
        chip_bar.set_margin_start(10)
        chip_bar.set_margin_top(10)
        self._w_map_chips = {}
        for mode, icon, tip in (
            ("temp", "󰔏", "Suhu"),
            ("rain", "󰖗", "Hujan"),
            ("cloud", "󰖐", "Awan"),
            ("wind", "󰖝", "Angin"),
            ("pressure", "󰓅", "Tekanan"),
        ):
            btn = Gtk.Button()
            btn.get_style_context().add_class("ggw-map-chip")
            btn.set_tooltip_text(tip)
            ic = Gtk.Label(label=icon)
            ic.get_style_context().add_class("icon")
            btn.add(ic)
            btn.connect("clicked", lambda _b, m=mode: self._set_map_mode(m))
            chip_bar.pack_start(btn, False, False, 0)
            self._w_map_chips[mode] = btn
        map_overlay.add_overlay(chip_bar)

        # Bottom-left floating legend card
        legend_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        legend_card.get_style_context().add_class("ggw-map-legend")
        legend_card.set_halign(Gtk.Align.START)
        legend_card.set_valign(Gtk.Align.END)
        legend_card.set_margin_start(10)
        legend_card.set_margin_bottom(10)
        self._w_legend_title = Gtk.Label(label="Suhu", xalign=0)
        self._w_legend_title.get_style_context().add_class("ggw-legend-title")
        self._w_legend_bar = LegendSpectrumBar()
        lsub = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self._w_legend_lo = Gtk.Label(label="Rendah", xalign=0)
        self._w_legend_lo.get_style_context().add_class("ggw-legend-sub")
        self._w_legend_hi = Gtk.Label(label="Tinggi", xalign=1)
        self._w_legend_hi.get_style_context().add_class("ggw-legend-sub")
        lsub.pack_start(self._w_legend_lo, True, True, 0)
        lsub.pack_end(self._w_legend_hi, False, False, 0)
        legend_card.pack_start(self._w_legend_title, False, False, 0)
        legend_card.pack_start(self._w_legend_bar, False, False, 0)
        legend_card.pack_start(lsub, False, False, 0)
        map_overlay.add_overlay(legend_card)

        # Bottom-right recenter/refresh button
        recenter_btn = Gtk.Button()
        recenter_btn.get_style_context().add_class("ggw-recenter")
        recenter_btn.set_halign(Gtk.Align.END)
        recenter_btn.set_valign(Gtk.Align.END)
        recenter_btn.set_margin_end(10)
        recenter_btn.set_margin_bottom(10)
        recenter_btn.set_tooltip_text("Perbarui posisi & peta")
        rc_ic = Gtk.Label(label="󰆤")
        rc_ic.get_style_context().add_class("icon")
        recenter_btn.add(rc_ic)
        recenter_btn.connect("clicked", lambda *_: self._init_weather(force=True))
        map_overlay.add_overlay(recenter_btn)

        right.pack_start(map_overlay, True, True, 0)

        # Clean borderless 2x3 metric grid matching reference screenshot
        grid = Gtk.Grid()
        grid.set_column_homogeneous(True)
        grid.set_row_homogeneous(True)
        grid.set_column_spacing(12)
        grid.set_row_spacing(14)
        self._w_stats = {}
        metrics = (
            ("uv", "UV Index", "󰖙"),
            ("feels", "Terasa", "󰔏"),
            ("humidity", "Kelembapan", "󰖎"),
            ("wind", "Angin", "󰖝"),
            ("pressure", "Tekanan", "󰓅"),
            ("visibility", "Pandangan", "󰈈"),
        )
        for idx, (key, title, icon) in enumerate(metrics):
            cell = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            ic = Gtk.Label(label=icon)
            ic.get_style_context().add_class("ggw-stat-icon")
            t_lbl = Gtk.Label(label=title, xalign=0)
            t_lbl.get_style_context().add_class("ggw-stat-lbl")
            head.pack_start(ic, False, False, 0)
            head.pack_start(t_lbl, False, False, 0)
            v_lbl = Gtk.Label(label="--", xalign=0)
            v_lbl.get_style_context().add_class("ggw-stat-val")
            cell.pack_start(head, False, False, 0)
            cell.pack_start(v_lbl, False, False, 0)
            grid.attach(cell, idx % 3, idx // 3, 1, 1)
            self._w_stats[key] = v_lbl
        right.pack_start(grid, False, False, 0)
        root.pack_start(right, True, True, 0)

        self._set_map_mode("temp")
        cached, _fresh = _load_golden_weather_cache()
        if not cached:
            cached, _fresh = classic.load_cached_weather()
        if cached:
            self._apply_weather_ui(cached)
        return root

    @staticmethod
    def _num_or_none(val):
        try:
            return float(str(val).strip())
        except (TypeError, ValueError):
            return None

    def _apply_weather_ui(self, data):
        if not self._alive:
            return False
        data = data or {}
        self._update_dash_weather(data)
        self.w_icon.set_text(classic.weather_icon_for_code(data.get("code")))
        lat, lon = data.get("lat"), data.get("lon")
        loc_name = data.get("location", "Cuaca")
        if lat not in (None, "") and lon not in (None, ""):
            self.w_loc.set_text(f"{loc_name}  ·  {lat}, {lon}")
        else:
            self.w_loc.set_text(loc_name)
        self.w_temp.set_text(f"{data.get('temp_c', '--')}°")
        self._w_stats["uv"].set_text(str(data.get("uv", "--")))
        self._w_stats["feels"].set_text(f"{data.get('feels_c', '--')}°C")
        self._w_stats["humidity"].set_text(f"{data.get('humidity', '--')}%")
        self._w_stats["wind"].set_text(f"{data.get('wind', '--')} km/h")
        pressure = data.get("pressure")
        self._w_stats["pressure"].set_text(f"{pressure} hPa" if pressure not in (None, "", "--") else "--")
        vis = data.get("visibility")
        self._w_stats["visibility"].set_text(f"{vis} km" if vis not in (None, "", "--") else "--")

        # Sunrise / Sunset progress
        sr = data.get("sunrise") or "--"
        ss = data.get("sunset") or "--"
        self._w_sr_time.set_text(str(sr))
        self._w_ss_time.set_text(str(ss))
        sr_m = _parse_astro_minutes(sr)
        ss_m = _parse_astro_minutes(ss)
        if sr_m is not None and ss_m is not None and ss_m > sr_m:
            now_dt = datetime.datetime.now()
            now_m = now_dt.hour * 60 + now_dt.minute
            self._w_sun_bar.set_progress((now_m - sr_m) / float(ss_m - sr_m))
        else:
            self._w_sun_bar.set_progress(0.55)

        # AQI
        aqi = data.get("aqi")
        if aqi is not None:
            self._w_aqi_val.set_text(f"{_aqi_label_id(aqi)}  {aqi}")
            self._w_aqi_bar.set_value(aqi, 200.0)
        else:
            self._w_aqi_val.set_text("—")
            self._w_aqi_bar.set_value(20, 200.0)

        # Map tile
        if getattr(self, "_w_map_canvas", None) is not None:
            self._w_map_canvas.set_location(lat, lon, loc_name, data.get("map_tile"))

        forecast = list(data.get("forecast") or [])
        if forecast:
            first = forecast[0]
            self.w_hi_lo.set_text(f"↑{first.get('max', '--')}°   ↓{first.get('min', '--')}°")
        else:
            self.w_hi_lo.set_text("↑--°   ↓--°")

        for c in self._w_forecast_box.get_children():
            self._w_forecast_box.remove(c)

        nums = []
        for day in forecast:
            lo = self._num_or_none(day.get("min"))
            hi = self._num_or_none(day.get("max"))
            if lo is not None:
                nums.append(lo)
            if hi is not None:
                nums.append(hi)
        gmin = min(nums) if nums else 0.0
        gmax = max(nums) if nums else 1.0
        if abs(gmax - gmin) < 0.01:
            gmax = gmin + 1.0

        labels_id = {"Today": "Hari Ini", "Tomorrow": "Besok"}
        for day in forecast[:5]:
            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            raw_label = day.get("label", "")
            d_lbl = Gtk.Label(label=labels_id.get(raw_label, raw_label), xalign=0)
            d_lbl.set_size_request(58, -1)
            d_lbl.get_style_context().add_class("ggw-forecast-day")
            row.pack_start(d_lbl, False, False, 0)

            i_lbl = Gtk.Label(label=classic.weather_icon_for_code(day.get("code")))
            i_lbl.set_size_request(22, -1)
            i_lbl.get_style_context().add_class("ggw-forecast-icon")
            row.pack_start(i_lbl, False, False, 0)

            min_lbl = Gtk.Label(label=f"{day.get('min', '--')}°", xalign=1)
            min_lbl.set_size_request(28, -1)
            min_lbl.get_style_context().add_class("ggw-forecast-temp")
            row.pack_start(min_lbl, False, False, 0)

            bar = RangeBar(height=10)
            bar.set_range(
                self._num_or_none(day.get("min")) or gmin,
                self._num_or_none(day.get("max")) or gmax,
                gmin,
                gmax,
            )
            row.pack_start(bar, True, True, 0)

            max_lbl = Gtk.Label(label=f"{day.get('max', '--')}°", xalign=0)
            max_lbl.set_size_request(28, -1)
            max_lbl.get_style_context().add_class("ggw-forecast-max")
            row.pack_start(max_lbl, False, False, 0)
            self._w_forecast_box.pack_start(row, False, False, 0)
        if not forecast:
            ph = Gtk.Label(label="Prakiraan belum tersedia · tekan refresh", xalign=0)
            ph.get_style_context().add_class("ggw-coords")
            self._w_forecast_box.pack_start(ph, False, False, 0)
        self._w_forecast_box.show_all()
        return False

    def _init_weather(self, force=False):
        cached, fresh = _load_golden_weather_cache()
        if not cached:
            cached, fresh = classic.load_cached_weather()
        if cached:
            self._apply_weather_ui(cached)
        if fresh and not force:
            return

        def worker():
            try:
                data = _fetch_rich_weather()
                GLib.idle_add(self._apply_weather_ui, data)
            except Exception:
                try:
                    data = classic.fetch_weather()
                    GLib.idle_add(self._apply_weather_ui, data)
                except Exception:
                    if not cached:
                        GLib.idle_add(
                            self._apply_weather_ui,
                            {
                                "location": "Cuaca tidak tersedia",
                                "desc": "Offline · coba refresh",
                                "forecast": [],
                            },
                        )

        threading.Thread(target=worker, daemon=True).start()

    # ---- Page 3: Spotify Media (album art, ambient backdrop, cava, seek, lyrics) ----
    def _build_media_page(self):
        self.media_overlay = Gtk.Overlay()
        self.media_overlay.get_style_context().add_class("gg-media-page")
        self.ambient_bg = AmbientBackdrop()
        self.media_overlay.add(self.ambient_bg)

        content = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        content.set_margin_start(10)
        content.set_margin_end(10)
        content.set_margin_top(10)
        content.set_margin_bottom(10)
        content.set_halign(Gtk.Align.FILL)
        content.set_valign(Gtk.Align.FILL)
        content.set_hexpand(True)
        content.set_vexpand(True)
        self.media_overlay.add_overlay(content)

        main_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        main_row.set_hexpand(True)
        main_row.set_vexpand(True)

        left_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=7)
        left_col.set_size_request(204, -1)
        left_col.set_valign(Gtk.Align.FILL)

        art_overlay = Gtk.Overlay()
        art_overlay.set_size_request(148, 148)
        art_overlay.set_halign(Gtk.Align.CENTER)
        art_overlay.set_valign(Gtk.Align.START)

        self.art_box = Gtk.Box()
        self.art_box.set_size_request(148, 148)
        self.art_box.set_halign(Gtk.Align.CENTER)
        self.art_box.set_valign(Gtk.Align.CENTER)
        art_overlay.add(self.art_box)

        self.media_viz = CavaVisualizer(bars=32, height=42)
        art_overlay.add_overlay(self.media_viz)
        left_col.pack_start(art_overlay, False, False, 0)

        self.media_meta_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.media_meta_col.set_halign(Gtk.Align.FILL)
        self.media_meta_col.set_hexpand(True)

        badge_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        self.player_badge = Gtk.Label(label="SPOTIFY")
        self.player_badge.get_style_context().add_class("gg-media-badge")
        badge_row.pack_start(self.player_badge, False, False, 0)
        self.media_status_lbl = Gtk.Label(label="OFFLINE")
        self.media_status_lbl.get_style_context().add_class("gg-media-status")
        self.media_status_lbl.get_style_context().add_class("offline")
        badge_row.pack_start(self.media_status_lbl, False, False, 0)
        self.media_meta_col.pack_start(badge_row, False, False, 0)

        self.media_title = ronan_common.MarqueeLabel(
            "Spotify tidak aktif", style_class="gg-media-title", xalign=0.0
        )
        self.media_meta_col.pack_start(self.media_title, False, False, 2)
        self.media_artist = ronan_common.MarqueeLabel(
            "Buka Spotify untuk mulai memutar musik", style_class="gg-media-artist", xalign=0.0
        )
        self.media_meta_col.pack_start(self.media_artist, False, False, 0)
        self.media_album = ronan_common.MarqueeLabel(
            "Hanya Spotify · Firefox/YouTube diabaikan",
            style_class="gg-media-album",
            xalign=0.0,
        )
        self.media_meta_col.pack_start(self.media_album, False, False, 0)
        left_col.pack_start(self.media_meta_col, False, False, 0)

        left_col.pack_start(Gtk.Box(), True, True, 0)

        seek_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.media_pos_lbl = Gtk.Label(label="0:00", xalign=1)
        self.media_pos_lbl.get_style_context().add_class("gg-time")
        seek_row.pack_start(self.media_pos_lbl, False, False, 0)
        self.seek_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0.0, 1.0, 0.1)
        self.seek_scale.get_style_context().add_class("gg-media-seek")
        self.seek_scale.set_draw_value(False)
        self.seek_scale.set_digits(0)
        self.seek_scale.set_hexpand(True)
        self.seek_scale.set_valign(Gtk.Align.CENTER)
        self.seek_scale.set_sensitive(False)
        self.seek_scale.connect("button-press-event", self._on_seek_press)
        self.seek_scale.connect("button-release-event", self._on_seek_release)
        self.seek_scale.connect("value-changed", self._on_seek_value_changed)
        seek_row.pack_start(self.seek_scale, True, True, 0)
        self.media_dur_lbl = Gtk.Label(label="0:00", xalign=0)
        self.media_dur_lbl.get_style_context().add_class("gg-time")
        seek_row.pack_start(self.media_dur_lbl, False, False, 0)
        left_col.pack_start(seek_row, False, False, 0)

        transport = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        transport.set_halign(Gtk.Align.CENTER)
        self._media_buttons = {}
        self._media_icon_labels = {}

        shuffle_btn, shuffle_icon = self._make_media_button(
            SHUFFLE_ICON, "Acak", self._on_shuffle, small=True
        )
        self._media_buttons["shuffle"] = shuffle_btn
        self._media_icon_labels["shuffle"] = shuffle_icon
        transport.pack_start(shuffle_btn, False, False, 0)

        prev_btn, _prev_icon = self._make_media_button(
            PREV_ICON, "Sebelumnya", lambda *_: self._on_media_action("previous")
        )
        self._media_buttons["prev"] = prev_btn
        transport.pack_start(prev_btn, False, False, 0)

        play_btn, play_icon = self._make_media_button(
            PLAY_ICON, "Putar / Jeda", lambda *_: self._on_media_action("play-pause"), play=True
        )
        self._media_buttons["play"] = play_btn
        self._media_icon_labels["play"] = play_icon
        transport.pack_start(play_btn, False, False, 0)

        next_btn, _next_icon = self._make_media_button(
            NEXT_ICON, "Berikutnya", lambda *_: self._on_media_action("next")
        )
        self._media_buttons["next"] = next_btn
        transport.pack_start(next_btn, False, False, 0)

        repeat_btn, repeat_icon = self._make_media_button(
            REPEAT_ICON, "Ulangi", self._on_loop, small=True
        )
        self._media_buttons["repeat"] = repeat_btn
        self._media_icon_labels["repeat"] = repeat_icon
        transport.pack_start(repeat_btn, False, False, 0)
        left_col.pack_start(transport, False, False, 0)
        main_row.pack_start(left_col, False, False, 0)

        lyrics_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        lyrics_card.get_style_context().add_class("gg-lyrics-card")
        lyrics_card.set_hexpand(True)
        lyrics_card.set_vexpand(True)
        lhead = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        ltitle = Gtk.Label(label="LIRIK SINKRON", xalign=0)
        ltitle.get_style_context().add_class("gg-section-title")
        lhead.pack_start(ltitle, True, True, 0)
        self.lyrics_meta_lbl = Gtk.Label(label="LRCLIB", xalign=1)
        self.lyrics_meta_lbl.get_style_context().add_class("gg-lyrics-meta")
        lhead.pack_start(self.lyrics_meta_lbl, False, False, 0)
        self.lyrics_retry_btn = Gtk.Button(label="󰑐 Muat ulang")
        self.lyrics_retry_btn.get_style_context().add_class("gg-mini-btn")
        self.lyrics_retry_btn.set_no_show_all(True)
        self.lyrics_retry_btn.connect("clicked", self._on_lyrics_retry)
        lhead.pack_start(self.lyrics_retry_btn, False, False, 0)
        lyrics_card.pack_start(lhead, False, False, 0)

        self.lyrics_scroll = Gtk.ScrolledWindow()
        self.lyrics_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.lyrics_scroll.set_hexpand(True)
        self.lyrics_scroll.set_vexpand(True)
        self.lyrics_scroll.get_style_context().add_class("gg-scroll")
        self.lyrics_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lyrics_scroll.add(self.lyrics_box)
        lyrics_card.pack_start(self.lyrics_scroll, True, True, 0)
        main_row.pack_start(lyrics_card, True, True, 0)
        content.pack_start(main_row, True, True, 0)

        self._set_media_controls(False)
        self._set_art_fallback()
        self._set_lyrics_message(
            "Spotify tidak aktif",
            "Buka Spotify untuk memuat lirik",
            icon="󰓇",
            show_open=True,
        )
        if _LAST_MEDIA_STATE is not None:
            GLib.idle_add(self._apply_media_state, _LAST_MEDIA_STATE)
        return self.media_overlay

    def _make_media_button(self, icon, tooltip, callback, small=False, play=False):
        btn = Gtk.Button()
        ctx = btn.get_style_context()
        ctx.add_class("gg-media-ctl")
        if small:
            ctx.add_class("small")
        if play:
            ctx.add_class("play")
        lbl = Gtk.Label(label=icon)
        lbl.get_style_context().add_class("icon")
        btn.add(lbl)
        btn.set_tooltip_text(tooltip)
        btn.connect("clicked", callback)
        return btn, lbl

    def _set_media_controls(self, sensitive):
        for btn in getattr(self, "_media_buttons", {}).values():
            btn.set_sensitive(bool(sensitive))
        if getattr(self, "seek_scale", None) is not None:
            self.seek_scale.set_sensitive(
                bool(sensitive) and float(getattr(self, "_media_len_sec", 0.0) or 0.0) > 0.0
            )

    def _set_art_fallback(self):
        for child in self.art_box.get_children():
            self.art_box.remove(child)
        lbl = Gtk.Label(label="󰓇")
        lbl.get_style_context().add_class("gg-art-fallback")
        lbl.set_halign(Gtk.Align.CENTER)
        lbl.set_valign(Gtk.Align.CENTER)
        self.art_box.pack_start(lbl, True, True, 0)
        self.art_box.show_all()

    def _set_art_file(self, path):
        if not self._alive:
            return False
        pix = ronan_common.rounded_pixbuf(path, 148, 148, radius=14)
        if pix is None:
            self._set_art_fallback()
            return False
        for child in self.art_box.get_children():
            self.art_box.remove(child)
        img = Gtk.Image.new_from_pixbuf(pix)
        img.set_halign(Gtk.Align.CENTER)
        img.set_valign(Gtk.Align.CENTER)
        self.art_box.pack_start(img, True, True, 0)
        self.art_box.show_all()
        _fade_in(self.art_box)
        return False

    def _load_album_art(self, art_url):
        if art_url == getattr(self, "_media_art_url", None):
            return
        self._media_art_url = art_url
        if not art_url:
            self._set_art_fallback()
            if getattr(self, "ambient_bg", None) is not None:
                self.ambient_bg.set_pixbuf(None)
            return

        def worker():
            try:
                path = spotify_media.fetch_art(art_url)
                blur_path = _prepare_blurred_art(path, art_url) if path else ""
            except Exception:
                path, blur_path = "", ""
            GLib.idle_add(self._on_art_ready, art_url, path, blur_path)

        threading.Thread(target=worker, daemon=True).start()

    def _on_art_ready(self, art_url, path, blur_path):
        if not self._alive or art_url != getattr(self, "_media_art_url", None):
            return False
        if path and os.path.isfile(path):
            self._set_art_file(path)
        else:
            self._set_art_fallback()
        if getattr(self, "ambient_bg", None) is not None:
            pix = None
            if blur_path and os.path.isfile(blur_path):
                try:
                    pix = GdkPixbuf.Pixbuf.new_from_file(blur_path)
                except GLib.Error:
                    pix = None
            self.ambient_bg.set_pixbuf(pix)
        return False

    def _refresh_media_async(self):
        if not self._alive or self._media_busy:
            return False
        if not spotify_media.playerctl_available():
            GLib.idle_add(self._on_media_loaded, None)
            return False
        self._media_busy = True

        def worker():
            try:
                state = spotify_media.query_spotify()
            except Exception:
                state = None
            GLib.idle_add(self._on_media_loaded, state)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _on_media_loaded(self, state):
        global _LAST_MEDIA_STATE
        self._media_busy = False
        _LAST_MEDIA_STATE = state
        self._apply_media_state(state)
        return False

    def _schedule_media_refresh(self, delay_ms=300):
        GLib.timeout_add(delay_ms, lambda: (self._refresh_media_async(), False)[1])

    def _set_play_icon(self):
        lbl = getattr(self, "_media_icon_labels", {}).get("play")
        if lbl is not None:
            lbl.set_text(PAUSE_ICON if self._media_playing else PLAY_ICON)

    def _set_status_chip(self, status):
        ctx = self.media_status_lbl.get_style_context()
        for cls in ("playing", "paused", "offline"):
            ctx.remove_class(cls)
        if status == "Playing":
            ctx.add_class("playing")
            self.media_status_lbl.set_text("MEMUTAR")
        elif status == "Paused":
            ctx.add_class("paused")
            self.media_status_lbl.set_text("DIJEDA")
        elif status:
            ctx.add_class("offline")
            self.media_status_lbl.set_text(status.upper())
        else:
            ctx.add_class("offline")
            self.media_status_lbl.set_text("OFFLINE")

    def _apply_media_state(self, state):
        if not self._alive:
            return False
        self._media_state = state
        if not state:
            self._media_ready = False
            self._media_playing = False
            self._media_anchor_pos = 0.0
            self._media_anchor_mono = time.monotonic()
            self._media_track_key = None
            self._media_lyrics_key = None
            self.player_badge.set_text("SPOTIFY")
            self._set_status_chip("")
            self.media_title.set_text("Spotify tidak aktif")
            self.media_artist.set_text("Buka Spotify untuk memulai musik")
            self.media_album.set_text("Hanya Spotify · Firefox/YouTube diabaikan")
            self._media_len_sec = 0.0
            self._set_play_icon()
            self._set_media_controls(False)
            self.seek_scale.set_value(0.0)
            self.media_pos_lbl.set_text("0:00")
            self.media_dur_lbl.set_text("0:00")
            self.lyrics_meta_lbl.set_text("SPOTIFY")
            self._media_art_url = "__reset__"
            self._load_album_art("")
            self._set_lyrics_message(
                "Spotify belum aktif",
                "Media dari Firefox atau YouTube tidak ditampilkan di sini",
                icon="󰓇",
                show_open=True,
            )
            self._update_visualizer()
            return False

        self._media_ready = True
        status = state.get("status") or ""
        self._media_playing = status == "Playing"
        artist = state.get("artist") or ""
        title = state.get("title") or ""
        album = state.get("album") or ""
        art_url = state.get("art_url") or ""
        length = float(state.get("length") or 0.0)
        pos = float(state.get("pos") or 0.0)
        if length > 0:
            pos = max(0.0, min(pos, length))

        self.player_badge.set_text("SPOTIFY")
        self._set_status_chip(status)
        self.media_title.set_text(title or "Spotify siap")
        self.media_artist.set_text(artist or "Pilih lagu di Spotify")
        self.media_album.set_text(album or "Streaming musik dari Spotify")
        self._set_play_icon()

        shuffle = state.get("shuffle") or "Off"
        loop = state.get("loop") or "None"
        for key, active in (("shuffle", shuffle == "On"), ("repeat", loop != "None")):
            btn = self._media_buttons.get(key)
            if btn is not None:
                ctx = btn.get_style_context()
                if active:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")
        rep_lbl = self._media_icon_labels.get("repeat")
        if rep_lbl is not None:
            rep_lbl.set_text(REPEAT_ONE_ICON if loop == "Track" else REPEAT_ICON)
        self._media_buttons["shuffle"].set_tooltip_text(
            f"Acak: {'Aktif' if shuffle == 'On' else 'Mati'}"
        )
        loop_names = {"None": "Mati", "Playlist": "Playlist", "Track": "Satu Lagu"}
        self._media_buttons["repeat"].set_tooltip_text(f"Ulangi: {loop_names.get(loop, loop)}")

        self._media_len_sec = length
        self._media_anchor_pos = pos
        self._media_anchor_mono = time.monotonic()
        self._set_media_controls(True)
        if length > 0:
            adj = self.seek_scale.get_adjustment()
            adj.set_upper(length)
            self.seek_scale.set_sensitive(True)
            self.media_dur_lbl.set_text(classic.format_seconds(length))
        else:
            self.seek_scale.set_sensitive(False)
            self.media_dur_lbl.set_text("--:--")

        track_key = spotify_media.track_identity(state)
        if track_key != getattr(self, "_media_track_key", None):
            self._media_track_key = track_key
            self._current_artist = artist
            self._current_title = title
            self._load_album_art(art_url)
            self._load_lyrics_async(artist, title)
            _fade_in(self.media_meta_col)
        else:
            self._load_album_art(art_url)
            self._load_lyrics_async(artist, title)

        self._update_position_and_lyrics()
        self._update_visualizer()
        return False

    def _set_lyrics_message(
        self, title, sub="", icon="󰎇", show_open=False, show_retry=False
    ):
        self._synced_lines = []
        self._lyric_widgets = []
        self._active_lyric_idx = -1
        for child in self.lyrics_box.get_children():
            self.lyrics_box.remove(child)
        if getattr(self, "lyrics_retry_btn", None) is not None:
            self.lyrics_retry_btn.set_visible(bool(show_retry))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        box.set_margin_top(6)
        ilbl = Gtk.Label(label=icon)
        ilbl.get_style_context().add_class("gg-lyrics-empty-icon")
        ilbl.set_halign(Gtk.Align.CENTER)
        box.pack_start(ilbl, False, False, 0)
        tlbl = Gtk.Label(label=title, xalign=0.5)
        tlbl.get_style_context().add_class("gg-lyrics-empty")
        tlbl.set_line_wrap(True)
        tlbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        tlbl.set_max_width_chars(28)
        tlbl.set_justify(Gtk.Justification.CENTER)
        box.pack_start(tlbl, False, False, 0)
        if sub:
            slbl = Gtk.Label(label=sub, xalign=0.5)
            slbl.get_style_context().add_class("gg-muted")
            slbl.set_line_wrap(True)
            slbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
            slbl.set_max_width_chars(30)
            slbl.set_justify(Gtk.Justification.CENTER)
            box.pack_start(slbl, False, False, 0)
        if show_open:
            btn = Gtk.Button()
            btn.get_style_context().add_class("gg-media-empty-btn")
            btn.set_halign(Gtk.Align.CENTER)
            btn.set_margin_top(4)
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            oi = Gtk.Label(label="󰓇")
            oi.get_style_context().add_class("icon")
            ol = Gtk.Label(label="Buka Spotify")
            hb.pack_start(oi, False, False, 0)
            hb.pack_start(ol, False, False, 0)
            btn.add(hb)
            btn.connect("clicked", self._open_spotify)
            box.pack_start(btn, False, False, 0)
        if show_retry:
            btn = Gtk.Button(label="󰑐  Coba Lagi")
            btn.get_style_context().add_class("gg-mini-btn")
            btn.set_halign(Gtk.Align.CENTER)
            btn.connect("clicked", self._on_lyrics_retry)
            box.pack_start(btn, False, False, 0)
        self.lyrics_box.pack_start(box, True, True, 0)
        self.lyrics_box.show_all()

    def _load_lyrics_async(self, artist, title, force=False):
        key = (artist or "", title or "")
        if not title:
            self._media_lyrics_key = key
            self._current_artist = artist or ""
            self._current_title = title or ""
            self.lyrics_meta_lbl.set_text("LRCLIB")
            self._set_lyrics_message(
                "Menunggu Spotify memutar lagu",
                "Lirik sinkron akan dimuat otomatis",
                icon="󰎇",
            )
            return
        if not force and key == getattr(self, "_media_lyrics_key", None):
            return
        self._media_lyrics_key = key
        self._current_artist = artist or ""
        self._current_title = title or ""
        self._set_lyrics_message("Mencari lirik...", f"{artist} — {title}", icon="󰎇")

        def worker():
            try:
                data = spotify_media.fetch_lyrics(artist, title, force=force)
            except Exception:
                data = {"synced": "", "plain": "", "cached": False, "error": True}
            GLib.idle_add(self._apply_lyrics, key, data)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_lyrics(self, track_key, data):
        if not self._alive or track_key != getattr(self, "_media_lyrics_key", None):
            return False
        data = data or {}
        synced_raw = data.get("synced") or ""
        plain_raw = data.get("plain") or ""
        is_error = bool(data.get("error"))
        cached = bool(data.get("cached"))
        suffix = " · CACHE" if cached else ""
        for child in self.lyrics_box.get_children():
            self.lyrics_box.remove(child)
        self._lyric_widgets = []
        self._synced_lines = []
        self._active_lyric_idx = -1
        shown_lines = 0

        if synced_raw:
            self._synced_lines = spotify_media.parse_lrc(synced_raw)
            for _ts, text in self._synced_lines:
                lbl = Gtk.Label(label=text, xalign=0)
                lbl.set_line_wrap(True)
                lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                lbl.set_max_width_chars(30)
                lbl.get_style_context().add_class("gg-lyric-line")
                self.lyrics_box.pack_start(lbl, False, False, 0)
                self._lyric_widgets.append(lbl)
                shown_lines += 1
        elif plain_raw:
            for line in plain_raw.splitlines():
                lbl = Gtk.Label(label=line.strip() or " ", xalign=0)
                lbl.set_line_wrap(True)
                lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                lbl.set_max_width_chars(30)
                lbl.get_style_context().add_class("gg-lyric-line")
                self.lyrics_box.pack_start(lbl, False, False, 0)
                shown_lines += 1

        if shown_lines == 0:
            if is_error:
                self.lyrics_meta_lbl.set_text("GAGAL · LRCLIB")
                self._set_lyrics_message(
                    "Gagal memuat lirik",
                    "Periksa koneksi lalu coba lagi",
                    icon="󰅚",
                    show_retry=True,
                )
            else:
                self.lyrics_meta_lbl.set_text("TIDAK ADA · LRCLIB")
                self._set_lyrics_message(
                    "Lirik tidak tersedia",
                    "Track ini belum memiliki lirik di LRCLIB",
                    icon="󰎇",
                    show_retry=True,
                )
            return False

        self.lyrics_meta_lbl.set_text(
            ("SINKRON" if synced_raw else "PLAIN") + " · LRCLIB" + suffix
        )
        if getattr(self, "lyrics_retry_btn", None) is not None:
            self.lyrics_retry_btn.set_visible(False)
        self.lyrics_box.show_all()
        _fade_in(self.lyrics_box)
        self._update_position_and_lyrics()
        return False

    def _on_lyrics_retry(self, *_args):
        artist = getattr(self, "_current_artist", "")
        title = getattr(self, "_current_title", "")
        if title:
            self._load_lyrics_async(artist, title, force=True)
        return True

    def _current_position(self):
        base = float(getattr(self, "_media_anchor_pos", 0.0) or 0.0)
        if self._media_playing:
            base += max(0.0, time.monotonic() - getattr(self, "_media_anchor_mono", time.monotonic()))
        if self._media_len_sec > 0:
            base = max(0.0, min(base, self._media_len_sec))
        return max(0.0, base)

    def _update_position_and_lyrics(self, raw_pos=None):
        if not getattr(self, "_media_ready", False) or getattr(self, "seek_scale", None) is None:
            return
        pos = float(raw_pos) if raw_pos is not None else self._current_position()
        self.media_pos_lbl.set_text(classic.format_seconds(pos))
        if not self._seek_dragging:
            cur_val = self.seek_scale.get_value()
            if abs(cur_val - pos) > 0.05:
                self.seek_scale.set_value(pos)
        if not self._synced_lines or not self._lyric_widgets:
            return
        idx = -1
        for i, (ts, _txt) in enumerate(self._synced_lines):
            if pos >= ts:
                idx = i
            else:
                break
        if idx != self._active_lyric_idx:
            if 0 <= self._active_lyric_idx < len(self._lyric_widgets):
                self._lyric_widgets[self._active_lyric_idx].get_style_context().remove_class("active")
            self._active_lyric_idx = idx
            if 0 <= idx < len(self._lyric_widgets):
                active_lbl = self._lyric_widgets[idx]
                active_lbl.get_style_context().add_class("active")
                alloc = active_lbl.get_allocation()
                vadj = self.lyrics_scroll.get_vadjustment()
                if alloc.height > 0 and vadj is not None:
                    target = max(0.0, alloc.y - vadj.get_page_size() * 0.36)
                    vadj.set_value(min(target, max(0.0, vadj.get_upper() - vadj.get_page_size())))

    def _on_seek_press(self, _widget, _event):
        if not self._media_ready or self._media_len_sec <= 0:
            return False
        self._seek_dragging = True
        return False

    def _on_seek_value_changed(self, scale):
        if self._seek_dragging:
            self.media_pos_lbl.set_text(classic.format_seconds(scale.get_value()))

    def _on_seek_release(self, widget, _event):
        if not self._seek_dragging:
            return False
        self._seek_dragging = False
        val = float(widget.get_value())
        if self._media_ready and self._media_len_sec > 0:
            spotify_media.seek(val)
            self._media_anchor_pos = val
            self._media_anchor_mono = time.monotonic()
            self.media_pos_lbl.set_text(classic.format_seconds(val))
            self._update_position_and_lyrics()
            self._schedule_media_refresh(350)
        return False

    def _on_media_action(self, action):
        if not self._media_ready:
            return
        if action == "play-pause":
            cur = self._current_position()
            self._media_anchor_pos = cur
            self._media_anchor_mono = time.monotonic()
            self._media_playing = not self._media_playing
            self._set_play_icon()
            self._update_visualizer()
            spotify_media.action("play-pause")
            self._schedule_media_refresh(280)
            return
        spotify_media.action(action)
        self._schedule_media_refresh(320)

    def _on_shuffle(self, *_args):
        if not self._media_ready:
            return
        state = self._media_state
        new_mode = "On" if (state or {}).get("shuffle") == "Off" else "Off"
        if state is not None:
            state["shuffle"] = new_mode
        btn = self._media_buttons.get("shuffle")
        if btn is not None:
            ctx = btn.get_style_context()
            if new_mode == "On":
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
            btn.set_tooltip_text(f"Acak: {'Aktif' if new_mode == 'On' else 'Mati'}")
        spotify_media.toggle_shuffle()
        self._schedule_media_refresh(280)

    def _on_loop(self, *_args):
        if not self._media_ready:
            return
        state = self._media_state
        cur = (state or {}).get("loop") or "None"
        nxt = spotify_media.next_loop_mode(cur)
        if state is not None:
            state["loop"] = nxt
        btn = self._media_buttons.get("repeat")
        if btn is not None:
            ctx = btn.get_style_context()
            if nxt != "None":
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
            loop_names = {"None": "Mati", "Playlist": "Playlist", "Track": "Satu Lagu"}
            btn.set_tooltip_text(f"Ulangi: {loop_names.get(nxt, nxt)}")
        lbl = self._media_icon_labels.get("repeat")
        if lbl is not None:
            lbl.set_text(REPEAT_ONE_ICON if nxt == "Track" else REPEAT_ICON)
        spotify_media.set_loop(nxt)
        self._schedule_media_refresh(280)

    # ---- Page 4: System Monitor (gradient cards + 60s sparklines + process bars) ----
    def _build_monitor_page(self):
        self._prev_cpu_times = None
        self._prev_gpu_ns = {}
        self._prev_gpu_mono = None
        self._mon_tick = 0
        self._proc_sort = "cpu"
        self._sort_pills = {}
        self._mon_cards = {}
        self._last_mon_snap = None

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        grid = Gtk.Grid()
        grid.set_column_spacing(9)
        grid.set_row_spacing(9)
        grid.set_column_homogeneous(True)
        grid.set_row_homogeneous(False)
        theme = ronan_theme.get_theme()
        specs = (
            ("cpu", "CPU", "󰻠", theme.get("accent")),
            ("gpu", "GPU", "󰢮", theme.get("red")),
            ("ram", "RAM", "󰍛", theme.get("blue")),
            ("ssd", "SSD", "󰋊", theme.get("green")),
        )
        for idx, (key, title, icon, color) in enumerate(specs):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            ctx = card.get_style_context()
            ctx.add_class("gg-mon-card")
            ctx.add_class(key)

            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            ic = Gtk.Label(label=icon)
            ic.get_style_context().add_class("gg-mon-icon")
            top.pack_start(ic, False, False, 0)
            t_lbl = Gtk.Label(label=title, xalign=0)
            t_lbl.get_style_context().add_class("gg-mon-title")
            top.pack_start(t_lbl, True, True, 0)
            v_lbl = Gtk.Label(label="--", xalign=1)
            v_lbl.get_style_context().add_class("gg-mon-value")
            top.pack_end(v_lbl, False, False, 0)
            card.pack_start(top, False, False, 0)

            sub_lbl = Gtk.Label(label="--", xalign=0)
            sub_lbl.get_style_context().add_class("gg-mon-sub")
            card.pack_start(sub_lbl, False, False, 0)

            spark = Sparkline(color, height=27)
            card.pack_start(spark, False, False, 0)

            bar = Gtk.ProgressBar()
            bar.get_style_context().add_class("gg-mon-progress")
            bar.set_valign(Gtk.Align.CENTER)
            card.pack_start(bar, False, False, 0)

            grid.attach(card, idx % 2, idx // 2, 1, 1)
            self._mon_cards[key] = {
                "value": v_lbl,
                "sub": sub_lbl,
                "bar": bar,
                "spark": spark,
            }
        box.pack_start(grid, False, False, 0)

        p_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        p_title = Gtk.Label(label="PROSES AKTIF", xalign=0)
        p_title.get_style_context().add_class("gg-section-title")
        p_head.pack_start(p_title, True, True, 0)
        for skey, slabel in (("gpu", "GPU"), ("ram", "RAM"), ("cpu", "CPU")):
            pill = Gtk.Button(label=slabel)
            pill.get_style_context().add_class("gg-sort-pill")
            pill.connect("clicked", self._set_proc_sort, skey)
            p_head.pack_end(pill, False, False, 0)
            self._sort_pills[skey] = pill
        self._update_sort_pills()
        box.pack_start(p_head, False, False, 0)

        proc_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        proc_card.get_style_context().add_class("gg-card")
        proc_card.get_style_context().add_class("gg-proc-card")

        col_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for text, width, xalign, expand in (
            ("NAMA", 0, 0.0, True),
            ("PID", 46, 1.0, False),
            ("CPU", 46, 1.0, False),
            ("BEBAN", 54, 0.5, False),
            ("RAM", 54, 1.0, False),
            ("GPU", 44, 1.0, False),
        ):
            lbl = Gtk.Label(label=text, xalign=xalign)
            if width:
                lbl.set_size_request(width, -1)
            lbl.get_style_context().add_class("gg-proc-hdr")
            col_hdr.pack_start(lbl, expand, expand, 0)
        proc_card.pack_start(col_hdr, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(0)
        scroll.set_vexpand(True)
        scroll.get_style_context().add_class("gg-scroll")
        self._proc_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(self._proc_list)
        proc_card.pack_start(scroll, True, True, 0)
        box.pack_start(proc_card, True, True, 0)
        box.set_vexpand(True)

        if _LAST_MONITOR_STATE is not None:
            self._apply_monitor_state(_LAST_MONITOR_STATE)
        return box

    def _on_monitor_loaded(self, snap):
        global _LAST_MONITOR_STATE
        self._mon_busy = False
        _LAST_MONITOR_STATE = snap
        if snap:
            for key in ("cpu", "gpu", "ram", "ssd"):
                hist = self._mon_hist.setdefault(key, [])
                try:
                    val = float(snap.get(f"{key}_pct", 0.0) or 0.0)
                except (TypeError, ValueError):
                    val = 0.0
                hist.append(val)
                if len(hist) > 60:
                    del hist[:-60]
            self._apply_monitor_state(snap)
        return False

    def _apply_monitor_state(self, snap):
        if not self._alive or not snap or not self._mon_cards:
            return False
        self._last_mon_snap = snap

        cpu_pct = float(snap.get("cpu_pct", 0.0) or 0.0)
        cpu_temp = snap.get("cpu_temp")
        gpu_pct = float(snap.get("gpu_pct", 0.0) or 0.0)
        gpu_temp = snap.get("gpu_temp")
        mem_pct = float(snap.get("mem_pct", 0.0) or 0.0)
        ssd_pct = float(snap.get("ssd_pct", 0.0) or 0.0)
        ssd_temp = snap.get("ssd_temp")

        updates = {
            "cpu": (
                f"{cpu_pct:.0f}%",
                f"Temp: {cpu_temp:.1f}°C" if cpu_temp is not None else "Temp: --",
                cpu_pct,
            ),
            "gpu": (
                f"{gpu_pct:.0f}%",
                f"Temp: {gpu_temp:.1f}°C" if gpu_temp is not None else "Temp: --",
                gpu_pct,
            ),
            "ram": (
                f"{mem_pct:.0f}%",
                f"{snap.get('mem_used_gb', 0.0):.1f} / {snap.get('mem_tot_gb', 0.0):.1f} GiB",
                mem_pct,
            ),
            "ssd": (
                f"{ssd_pct:.0f}%",
                f"{snap.get('ssd_used_gb', 0.0):.0f} / {snap.get('ssd_tot_gb', 0.0):.0f} GiB"
                + (f" · {ssd_temp:.0f}°C" if ssd_temp is not None else ""),
                ssd_pct,
            ),
        }
        for key, (val_txt, sub_txt, pct) in updates.items():
            card = self._mon_cards.get(key)
            if not card:
                continue
            card["value"].set_text(val_txt)
            card["sub"].set_text(sub_txt)
            card["bar"].set_fraction(max(0.0, min(1.0, pct / 100.0)))
            card["spark"].set_values(self._mon_hist.get(key, []))

        rows = list(snap.get("rows") or [])
        if self._proc_sort == "ram":
            rows.sort(key=lambda r: r.get("ram", 0.0), reverse=True)
        elif self._proc_sort == "gpu":
            rows.sort(
                key=lambda r: (r["gpu"] if r.get("gpu") is not None else -1.0), reverse=True
            )
        else:
            rows.sort(key=lambda r: r.get("cpu", 0.0), reverse=True)

        for c in self._proc_list.get_children():
            self._proc_list.remove(c)

        for r in rows[:20]:
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            row_box.get_style_context().add_class("gg-proc-row")

            name_lbl = Gtk.Label(label=str(r.get("name", "")), xalign=0)
            name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            name_lbl.set_max_width_chars(22)
            name_lbl.set_hexpand(True)
            name_lbl.get_style_context().add_class("gg-proc-name")
            row_box.pack_start(name_lbl, True, True, 0)

            pid_lbl = Gtk.Label(label=str(r.get("pid", "")), xalign=1)
            pid_lbl.set_size_request(46, -1)
            pid_lbl.get_style_context().add_class("gg-proc-pid")
            row_box.pack_start(pid_lbl, False, False, 0)

            cpu_val = float(r.get("cpu", 0.0) or 0.0)
            cpu_lbl = Gtk.Label(label=f"{cpu_val:.1f}%", xalign=1)
            cpu_lbl.set_size_request(46, -1)
            cpu_lbl.get_style_context().add_class("gg-proc-val")
            row_box.pack_start(cpu_lbl, False, False, 0)

            cpu_bar = Gtk.ProgressBar()
            cpu_bar.set_size_request(54, 5)
            cpu_bar.set_valign(Gtk.Align.CENTER)
            cpu_bar.set_fraction(max(0.0, min(1.0, cpu_val / 100.0)))
            cpu_bar.get_style_context().add_class("gg-cpu-bar")
            row_box.pack_start(cpu_bar, False, False, 0)

            ram_mb = float(r.get("ram", 0.0) or 0.0)
            ram_str = f"{ram_mb / 1024:.1f}G" if ram_mb >= 1024 else f"{ram_mb:.0f}M"
            ram_lbl = Gtk.Label(label=ram_str, xalign=1)
            ram_lbl.set_size_request(54, -1)
            ram_lbl.get_style_context().add_class("gg-proc-val")
            row_box.pack_start(ram_lbl, False, False, 0)

            gpu_val = r.get("gpu")
            gpu_str = f"{gpu_val:.1f}%" if gpu_val is not None else "—"
            gpu_lbl = Gtk.Label(label=gpu_str, xalign=1)
            gpu_lbl.set_size_request(44, -1)
            gctx = gpu_lbl.get_style_context()
            gctx.add_class("gg-proc-val")
            if gpu_val is None:
                gctx.add_class("muted")
            row_box.pack_start(gpu_lbl, False, False, 0)

            self._proc_list.pack_start(row_box, False, False, 0)
        self._proc_list.show_all()
        return False

    # ---- Page 5: Wallpapers (larger 2-column grid, hover filename, active badge) ----
    def _build_wallpapers_page(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=7)
        self.wp_count_lbl = Gtk.Label(label="Memuat wallpaper...", xalign=0)
        self.wp_count_lbl.get_style_context().add_class("gg-wp-count")
        bar.pack_start(self.wp_count_lbl, True, True, 0)

        for label, icon, callback in (
            ("Folder", "󰉋", self._pick_wallpaper_folder),
            ("Gambar", "󰸉", self._pick_wallpaper_file),
        ):
            btn = Gtk.Button()
            btn.get_style_context().add_class("gg-wp-btn")
            hb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
            ic = Gtk.Label(label=icon)
            ic.get_style_context().add_class("icon")
            lb = Gtk.Label(label=label)
            hb.pack_start(ic, False, False, 0)
            hb.pack_start(lb, False, False, 0)
            btn.add(hb)
            btn.connect("clicked", callback)
            bar.pack_start(btn, False, False, 0)
        outer.pack_start(bar, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(0)
        scroll.set_vexpand(True)
        scroll.get_style_context().add_class("gg-scroll")

        self.wp_flow = Gtk.FlowBox()
        self.wp_flow.set_valign(Gtk.Align.START)
        self.wp_flow.set_homogeneous(True)
        self.wp_flow.set_min_children_per_line(2)
        self.wp_flow.set_max_children_per_line(2)
        self.wp_flow.set_column_spacing(10)
        self.wp_flow.set_row_spacing(10)
        self.wp_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.wp_flow)
        outer.pack_start(scroll, True, True, 0)
        return outer

    def _set_thumb(self, path, pix):
        if not self._alive:
            return False
        holder = self._wall_thumb_holders.get(path)
        if holder is None:
            return False
        for child in holder.get_children():
            holder.remove(child)
        img = Gtk.Image.new_from_pixbuf(pix)
        img.set_halign(Gtk.Align.CENTER)
        img.set_valign(Gtk.Align.CENTER)
        holder.pack_start(img, True, True, 0)
        holder.show_all()
        return False

    def _reload_wallpapers(self):
        self._wall_buttons = {}
        self._wall_badges = {}
        self._wall_thumb_holders = {}
        for child in self.wp_flow.get_children():
            self.wp_flow.remove(child)

        wallpapers = classic.discover_wallpapers(36)
        current = os.path.realpath(ronan_common.get_current_wallpaper() or "")
        self.wp_count_lbl.set_text(f"{len(wallpapers)} wallpaper")
        uncached = []
        tw, th = _WALL_THUMB_SIZE
        for path in wallpapers:
            btn = Gtk.Button()
            btn.set_tooltip_text(path)
            btn.get_style_context().add_class("gg-wall-thumb")
            is_active = bool(current and os.path.realpath(path) == current)
            if is_active:
                btn.get_style_context().add_class("active")

            overlay = Gtk.Overlay()
            holder = Gtk.Box()
            holder.set_size_request(tw, th)
            overlay.add(holder)

            badge = Gtk.Label(label="AKTIF")
            badge.get_style_context().add_class("gg-wp-badge")
            badge.set_halign(Gtk.Align.END)
            badge.set_valign(Gtk.Align.START)
            badge.set_margin_top(7)
            badge.set_margin_end(7)
            overlay.add_overlay(badge)
            badge.set_visible(is_active)

            obox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            obox.get_style_context().add_class("gg-wp-overlay")
            obox.set_halign(Gtk.Align.FILL)
            obox.set_valign(Gtk.Align.END)
            obox.set_hexpand(True)
            fname = Gtk.Label(label=os.path.basename(path), xalign=0)
            fname.set_ellipsize(Pango.EllipsizeMode.END)
            fname.set_max_width_chars(30)
            fname.get_style_context().add_class("gg-wp-filename")
            obox.pack_start(fname, False, False, 0)
            overlay.add_overlay(obox)
            btn.add(overlay)

            try:
                mtime = os.stat(path).st_mtime_ns
            except OSError:
                mtime = 0
            ckey = (path, mtime)
            cached_pix = _WALL_THUMB_CACHE.get(ckey)
            if cached_pix is not None:
                img = Gtk.Image.new_from_pixbuf(cached_pix)
                img.set_halign(Gtk.Align.CENTER)
                img.set_valign(Gtk.Align.CENTER)
                holder.pack_start(img, True, True, 0)
            else:
                ph = Gtk.Label(label="󰸉")
                ph.get_style_context().add_class("gg-wp-placeholder")
                ph.set_halign(Gtk.Align.FILL)
                ph.set_valign(Gtk.Align.FILL)
                ph.set_size_request(tw, th)
                holder.pack_start(ph, True, True, 0)
                uncached.append((path, ckey))

            btn.connect("clicked", self._select_wallpaper, path)
            self.wp_flow.add(btn)
            self._wall_buttons[path] = btn
            self._wall_badges[path] = badge
            self._wall_thumb_holders[path] = holder

        self.wp_flow.show_all()
        for path, badge in self._wall_badges.items():
            btn = self._wall_buttons.get(path)
            active = bool(btn and btn.get_style_context().has_class("active"))
            badge.set_visible(active)

        if uncached:
            def load_thumbs():
                for path, ckey in uncached:
                    if not self._alive:
                        return
                    pix = ronan_common.rounded_pixbuf(path, tw, th, radius=12)
                    if pix is not None:
                        _WALL_THUMB_CACHE[ckey] = pix
                        GLib.idle_add(self._set_thumb, path, pix)

            threading.Thread(target=load_thumbs, daemon=True).start()

    def _select_wallpaper(self, _clicked_btn, path):
        target = os.path.realpath(path)
        for p, btn in self._wall_buttons.items():
            ctx = btn.get_style_context()
            active = os.path.realpath(p) == target
            if active:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
            badge = self._wall_badges.get(p)
            if badge is not None:
                badge.set_visible(active)
        threading.Thread(target=ronan_common.apply_wallpaper, args=(path,), daemon=True).start()


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--page", default="calendar")
    args, _ = parser.parse_known_args()

    lock = ronan_common.acquire_popup_lock("center")
    if lock is None:
        return 0

    ronan_common.load_themed_css(classic.CSS)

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
        if "popup" in windows:
            ronan_common.animate_popup_close(
                windows["popup"], windows["popup"].anim_widget, destroy_all, 130
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)
    backdrop = ronan_common.make_dismiss_backdrop(close_all)

    def set_backdrop_visible(visible):
        if visible:
            backdrop.show_all()
        else:
            backdrop.hide()

    popup = CenterPopup(
        close_all, initial_page=args.page, set_backdrop_visible=set_backdrop_visible
    )
    windows["backdrop"] = backdrop
    windows["popup"] = popup
    popup.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(popup, popup.anim_widget, 160)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
