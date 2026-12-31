#!/usr/bin/python3
"""Full Conky-style translucent desktop dashboard on Niri Layer.BOTTOM."""
import base64
import calendar
import collections
import glob
import hashlib
from html.parser import HTMLParser
import json
import math
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango, PangoCairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common
import ronan_theme
import shell_config

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
ART_CACHE_DIR = os.path.expanduser("~/.cache/ronan-shell/widget-art")
LYRICS_CACHE_DIR = os.path.expanduser("~/.cache/ronan-shell/lyrics")

CSS = b"""
window#ronan-widget-clock,
window#ronan-widget-right {
  background-color: transparent;
}
.w-glass-card {
  background-color: rgba(32, 35, 36, 0.44);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 18px;
  padding: 12px 15px;
  transition: background-color 320ms ease, border-color 320ms ease;
}
.w-clock-card {
  background-color: rgba(32, 35, 36, 0.36);
  border: 1px solid rgba(235, 219, 178, 0.13);
  border-radius: 18px;
  padding: 12px 16px;
  transition: background-color 320ms ease, border-color 320ms ease;
}
.w-time {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 42px;
  font-weight: 800;
  transition: color 320ms ease;
}
.w-date {
  color: #8ec07c;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  letter-spacing: 0.8px;
  transition: color 320ms ease;
}
.w-greet {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
  transition: color 320ms ease;
}
.w-arch-line {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  transition: color 320ms ease;
}
.w-card-hdr {
  color: #d5c4a1;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: bold;
  letter-spacing: 1px;
}
.w-sub {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.w-val {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}
.w-cal-dow {
  color: #8ec07c;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: bold;
}
.w-cal-day {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  padding: 2px 0;
}
.w-cal-today {
  background-color: #8ec07c;
  color: #1d2021;
  border-radius: 7px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
  padding: 2px 0;
  transition: background-color 320ms ease, color 320ms ease;
}
.w-disk-bar trough {
  min-height: 6px;
  border-radius: 99px;
  border: none;
  box-shadow: none;
  background-image: none;
  background-color: rgba(235, 219, 178, 0.14);
}
.w-disk-bar progress {
  min-height: 6px;
  border-radius: 99px;
  border: none;
  box-shadow: none;
  background-color: #fe8019;
  background-image: linear-gradient(90deg, #fe8019, #d79921);
}
.w-media-bar trough {
  min-height: 4px;
  border-radius: 99px;
  border: none;
  box-shadow: none;
  background-image: none;
  background-color: rgba(235, 219, 178, 0.14);
}
.w-media-bar progress {
  min-height: 4px;
  border-radius: 99px;
  border: none;
  box-shadow: none;
  background-color: #8ec07c;
  background-image: linear-gradient(90deg, #8ec07c, #fe8019);
}
.w-ctr-pill {
  background-color: rgba(60, 56, 54, 0.52);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 99px;
  padding: 2px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  color: #bdae93;
  transition: background-color 320ms ease, color 320ms ease, border-color 320ms ease;
}
.w-ctr-pill.up {
  border-color: rgba(184, 187, 38, 0.36);
  color: #b8bb26;
}
.w-track {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
}
.w-artist {
  color: #d5c4a1;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.w-media-btn {
  background-color: rgba(60, 56, 54, 0.58);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 99px;
  min-width: 28px;
  min-height: 28px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  transition: background-color 200ms ease, color 200ms ease, border-color 200ms ease;
}
.w-media-btn:hover {
  background-color: rgba(142, 192, 124, 0.28);
  color: #8ec07c;
}
.w-proc-row {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.w-action-btn {
  background-color: rgba(60, 56, 54, 0.54);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 12px;
  padding: 6px 4px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  transition: background-color 200ms ease, color 200ms ease, border-color 200ms ease;
}
.w-action-btn:hover {
  background-color: rgba(142, 192, 124, 0.24);
  border-color: rgba(142, 192, 124, 0.45);
  color: #8ec07c;
}
.w-lyrics-box {
  border-top: 1px solid rgba(235, 219, 178, 0.10);
  padding-top: 6px;
  margin-top: 2px;
}
.w-lyric-dim {
  color: rgba(189, 174, 147, 0.62);
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
}
.w-lyric-cur {
  color: #8ec07c;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  transition: color 320ms ease;
}
.w-lyric-meta {
  color: rgba(189, 174, 147, 0.72);
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 9px;
  font-weight: bold;
}
.w-lyric-meta.est {
  color: #fabd2f;
}
.w-player-pill {
  background-color: rgba(60, 56, 54, 0.50);
  color: #bdae93;
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 99px;
  padding: 1px 7px;
  min-height: 20px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 9.5px;
  font-weight: bold;
  transition: background-color 200ms ease, color 200ms ease, border-color 200ms ease;
}
.w-player-pill:hover {
  background-color: rgba(254, 128, 25, 0.18);
  color: #ebdbb2;
}
.w-player-pill.active {
  background-color: rgba(254, 128, 25, 0.22);
  border-color: rgba(254, 128, 25, 0.55);
  color: #fe8019;
}
.w-player-pill.pinned {
  background-color: rgba(142, 192, 124, 0.22);
  border-color: rgba(142, 192, 124, 0.55);
  color: #8ec07c;
}
.w-mini-btn {
  min-width: 22px;
  min-height: 20px;
  padding: 0 5px;
  border-radius: 99px;
  background-color: rgba(60, 56, 54, 0.45);
  color: #bdae93;
  border: 1px solid rgba(235, 219, 178, 0.10);
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
}
.w-mini-btn:hover {
  background-color: rgba(142, 192, 124, 0.24);
  border-color: rgba(142, 192, 124, 0.45);
  color: #8ec07c;
}
.w-cyber-media {
  background-color: transparent;
  border: none;
  border-radius: 0;
  padding: 12px 15px;
  box-shadow: none;
}
.w-cyber-actions-bare {
  background-color: transparent;
  border: none;
  border-bottom: 1.5px solid rgba(0, 240, 255, 0.55);
  border-radius: 0;
  padding: 2px 4px 7px 4px;
  box-shadow: none;
}
"""


def _hex_to_rgb(hex_color):
    h = hex_color.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def _icon_text_markup(icon_text, text):
    """Pango markup keeping icon glyphs in Nerd Font while text follows CSS font."""
    gap = "  " if _is_rpg() else " "
    ico = GLib.markup_escape_text(str(icon_text))
    esc = GLib.markup_escape_text(str(text))
    return f'<span font_family="JetBrainsMono Nerd Font">{ico}{gap}</span>{esc}'


def _icon_button(icon_text, text):
    btn = Gtk.Button()
    lbl = Gtk.Label()
    lbl.set_markup(_icon_text_markup(icon_text, text))
    btn.add(lbl)
    return btn


_SCANLINE_PATTERN = None
_CACHED_THEME = {}
_CACHED_CYBER = False
_CACHED_VECTOR = False
_CACHED_RPG = False
_CACHED_SKY_GLASS = False
_CACHED_RGB = {}


def _refresh_widget_theme_cache():
    global _CACHED_THEME, _CACHED_CYBER, _CACHED_VECTOR, _CACHED_RPG, _CACHED_SKY_GLASS, _CACHED_RGB
    ronan_theme.invalidate_cache()
    t = ronan_theme.get_theme_fast()
    _CACHED_THEME = t
    try:
        wstyle = shell_config.load_settings().get("widgets", {}).get("style", "default")
    except Exception:
        wstyle = "default"
    _CACHED_SKY_GLASS = wstyle == "cloud-glass"
    _CACHED_CYBER = t.get("ui_style") == "cyber-hud" and not _CACHED_SKY_GLASS
    _CACHED_VECTOR = t.get("ui_style") == "vector-hud" and not _CACHED_SKY_GLASS
    _CACHED_RPG = t.get("ui_style", "rpg") not in ("cyber-hud", "vector-hud") and not _CACHED_SKY_GLASS
    pal = dict(t)
    if t.get("id") == "skybound-duo" and isinstance(t.get("widget_palette"), dict):
        pal.update(t["widget_palette"])
    _CACHED_RGB = {
        k: ronan_theme.hex_to_rgb_float(pal[k])
        for k in (
            "aqua", "secondary", "tertiary", "accent", "accent_dark", "green", "blue", "red",
            "text", "text_bright", "subtext_hi", "subtext", "muted", "dim",
            "bg_deep", "bg_surface", "bg_card", "bg_card_alt", "bg_hover", "bg_muted",
        )
        if k in pal
    }
    return t


_refresh_widget_theme_cache()


def _is_cyber_hud():
    return _CACHED_CYBER


def _is_vector_hud():
    return _CACHED_VECTOR


def _is_sky_glass():
    return _CACHED_SKY_GLASS


def _is_rpg():
    return _CACHED_RPG


def _get_scanline_pattern():
    global _SCANLINE_PATTERN
    if _SCANLINE_PATTERN is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2, 4)
        pcr = cairo.Context(surf)
        pcr.set_source_rgba(0.70, 0.78, 0.86, 0.035)
        pcr.rectangle(0, 0, 2, 1)
        pcr.fill()
        pat = cairo.SurfacePattern(surf)
        pat.set_extend(cairo.EXTEND_REPEAT)
        _SCANLINE_PATTERN = pat
    return _SCANLINE_PATTERN


def _draw_hud_card_overlay(widget, cr):
    if _CACHED_VECTOR:
        return _draw_vector_hud_card_overlay(widget, cr)
    if _CACHED_RPG:
        return _draw_rpg_card_overlay(widget, cr)
    if not _CACHED_CYBER:
        return False
    ctx = widget.get_style_context()
    if ctx.has_class("w-cyber-actions-bare"):
        return False
    if ctx.has_class("w-cyber-media"):
        return _draw_cyber_blueprint_frame(widget, cr, style="media")
    alloc = widget.get_allocation()
    w, h = alloc.width, alloc.height
    if w < 24 or h < 20:
        return False

    ar, ag, ab = _CACHED_RGB["aqua"]
    sr, sg, sb = _CACHED_RGB["secondary"]

    cr.save()
    cr.rectangle(1, 1, max(0, w - 2), max(0, h - 2))
    cr.clip()
    cr.set_source(_get_scanline_pattern())
    cr.paint()
    cr.restore()

    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_SQUARE)
    cr.set_line_join(cairo.LINE_JOIN_MITER)

    wing = max(14.0, w * 0.24)
    bev = 9.0
    dip = 4.5
    leg_y = min(14.0, h * 0.22)

    # Outer cyan neon glow underlay along notched top & bottom rails
    cr.set_line_width(4.0)
    cr.set_source_rgba(ar, ag, ab, 0.20)
    cr.move_to(1.5, 1.5 + leg_y)
    cr.line_to(1.5, 1.5)
    cr.line_to(wing, 1.5)
    cr.line_to(wing + bev, 1.5 + dip)
    cr.line_to(w - wing - bev, 1.5 + dip)
    cr.line_to(w - wing, 1.5)
    cr.line_to(w - 1.5, 1.5)
    cr.line_to(w - 1.5, 1.5 + leg_y)

    cr.move_to(1.5, h - 1.5 - leg_y)
    cr.line_to(1.5, h - 1.5)
    cr.line_to(wing, h - 1.5)
    cr.line_to(wing + bev, h - 1.5 - dip)
    cr.line_to(w - wing - bev, h - 1.5 - dip)
    cr.line_to(w - wing, h - 1.5)
    cr.line_to(w - 1.5, h - 1.5)
    cr.line_to(w - 1.5, h - 1.5 - leg_y)
    cr.stroke()

    # Crisp Image-1 notched cyan bezel rails
    cr.set_line_width(1.7)
    cr.set_source_rgba(ar, ag, ab, 0.94)
    cr.move_to(1.5, 1.5 + leg_y)
    cr.line_to(1.5, 1.5)
    cr.line_to(wing, 1.5)
    cr.line_to(wing + bev, 1.5 + dip)
    cr.line_to(w - wing - bev, 1.5 + dip)
    cr.line_to(w - wing, 1.5)
    cr.line_to(w - 1.5, 1.5)
    cr.line_to(w - 1.5, 1.5 + leg_y)

    cr.move_to(1.5, h - 1.5 - leg_y)
    cr.line_to(1.5, h - 1.5)
    cr.line_to(wing, h - 1.5)
    cr.line_to(wing + bev, h - 1.5 - dip)
    cr.line_to(w - wing - bev, h - 1.5 - dip)
    cr.line_to(w - wing, h - 1.5)
    cr.line_to(w - 1.5, h - 1.5)
    cr.line_to(w - 1.5, h - 1.5 - leg_y)
    cr.stroke()

    # Side mid-span vertical cyber accent rails
    if h > 64:
        sy0 = h * 0.28
        sy1 = h * 0.72
        cr.set_line_width(1.2)
        cr.set_source_rgba(ar, ag, ab, 0.45)
        cr.move_to(1.5, sy0)
        cr.line_to(1.5, sy1)
        cr.move_to(w - 1.5, sy0)
        cr.line_to(w - 1.5, sy1)
        cr.stroke()

    # Lunar Ivory highlight pips at corner shoulders
    cr.set_source_rgba(sr, sg, sb, 0.92)
    cr.rectangle(1.0, 1.0, 3.0, 3.0)
    cr.rectangle(w - 4.0, h - 4.0, 3.0, 3.0)
    cr.fill()
    cr.restore()
    return False


def _draw_vector_hud_card_overlay(widget, cr):
    """Tactical Arknights-style Vector HUD Cairo overlay: chamfered inner rail, corner brackets, + ticks & /// telemetry."""
    ctx = widget.get_style_context()
    if ctx.has_class("w-cyber-actions-bare") or ctx.has_class("w-cyber-media"):
        return False
    alloc = widget.get_allocation()
    w, h = float(alloc.width), float(alloc.height)
    if w < 36.0 or h < 24.0:
        return False

    ar, ag, ab = _CACHED_RGB["accent"]
    sr, sg, sb = _CACHED_RGB["secondary"]
    qr, qg, qb = _CACHED_RGB["aqua"]
    tr, tg, tb = _CACHED_RGB["text_bright"]

    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_SQUARE)
    cr.set_line_join(cairo.LINE_JOIN_MITER)

    # Subtle chamfered technical inner hairline (45-deg cut on top-right & bottom-left)
    ins = 3.5
    cut = min(11.0, w * 0.08, h * 0.22)
    cr.new_path()
    cr.move_to(ins, ins)
    cr.line_to(w - ins - cut, ins)
    cr.line_to(w - ins, ins + cut)
    cr.line_to(w - ins, h - ins)
    cr.line_to(ins + cut, h - ins)
    cr.line_to(ins, h - ins - cut)
    cr.close_path()
    cr.set_line_width(0.85)
    cr.set_source_rgba(ar, ag, ab, 0.22)
    cr.stroke()

    # Diagonal vector micro-hatch accent inside top-right chamfer
    cr.set_line_width(1.0)
    cr.set_source_rgba(sr, sg, sb, 0.42)
    for i in range(3):
        ox = w - 20.0 - i * 4.5
        if ox > 28.0:
            cr.move_to(ox, 2.5)
            cr.line_to(ox - 3.0, 6.5)
    cr.stroke()

    # Bold L-shaped tactical corner brackets (accent TL/BR, secondary gold TR/BL)
    arm = min(15.0, w * 0.14, h * 0.28)
    m = 1.5
    cr.set_line_width(1.8)
    cr.set_source_rgba(ar, ag, ab, 0.90)
    cr.new_path()
    cr.move_to(m, m + arm)
    cr.line_to(m, m)
    cr.line_to(m + arm, m)
    cr.move_to(w - m - arm, h - m)
    cr.line_to(w - m, h - m)
    cr.line_to(w - m, h - m - arm)
    cr.stroke()

    cr.set_line_width(1.5)
    cr.set_source_rgba(sr, sg, sb, 0.85)
    cr.new_path()
    cr.move_to(w - m - arm * 0.75, m)
    cr.line_to(w - m - cut * 0.45, m)
    cr.line_to(w - m, m + cut * 0.45)
    cr.line_to(w - m, m + arm * 0.75)
    cr.move_to(m, h - m - arm * 0.75)
    cr.line_to(m, h - m - cut * 0.45)
    cr.line_to(m + cut * 0.45, h - m)
    cr.line_to(m + arm * 0.75, h - m)
    cr.stroke()

    # Signature miniature '+' registration crosshair ticks (matching the 8K wallpaper HUD graphics)
    cr.set_line_width(1.0)
    cr.set_source_rgba(tr, tg, tb, 0.58)
    for cx, cy in ((8.0, 8.0), (w - 8.0, h - 8.0)):
        cr.move_to(cx - 2.5, cy)
        cr.line_to(cx + 2.5, cy)
        cr.move_to(cx, cy - 2.5)
        cr.line_to(cx, cy + 2.5)
    cr.stroke()

    # Subtle vertical vector telemetry tick marks along right/left mid-span
    if h > 72.0:
        cr.set_line_width(1.0)
        cr.set_source_rgba(qr, qg, qb, 0.36)
        mid = h * 0.5
        for dy in (-10.0, -5.0, 0.0, 5.0, 10.0):
            tick = 4.5 if dy == 0.0 else 2.5
            cr.move_to(m, mid + dy)
            cr.line_to(m + tick, mid + dy)
            cr.move_to(w - m, mid + dy)
            cr.line_to(w - m - tick, mid + dy)
        cr.stroke()

    cr.restore()
    return False


def _draw_rpg_card_overlay(widget, cr):
    """Gilded Tome card ornament: chamfered inner hairline frame + brass corner brackets."""
    ctx = widget.get_style_context()
    if ctx.has_class("w-cyber-actions-bare") or ctx.has_class("w-cyber-media"):
        return False
    alloc = widget.get_allocation()
    w, h = float(alloc.width), float(alloc.height)
    if w < 36.0 or h < 26.0:
        return False
    ar, ag, ab = _CACHED_RGB["accent"]
    tr, tg, tb = _CACHED_RGB["tertiary"]
    cr.save()
    cr.set_line_cap(cairo.LINE_CAP_SQUARE)
    cr.set_line_join(cairo.LINE_JOIN_MITER)
    # Inner chamfered hairline frame
    inset = 4.5
    cut = 4.5
    cr.new_path()
    cr.move_to(inset + cut, inset)
    cr.line_to(w - inset - cut, inset)
    cr.line_to(w - inset, inset + cut)
    cr.line_to(w - inset, h - inset - cut)
    cr.line_to(w - inset - cut, h - inset)
    cr.line_to(inset + cut, h - inset)
    cr.line_to(inset, h - inset - cut)
    cr.line_to(inset, inset + cut)
    cr.close_path()
    cr.set_line_width(0.9)
    cr.set_source_rgba(ar, ag, ab, 0.15)
    cr.stroke()
    # Brass corner brackets
    bracket = 13.0
    m = 3.0
    cr.set_line_width(1.35)
    cr.set_source_rgba(ar, ag, ab, 0.66)
    cr.new_path()
    cr.move_to(m, m + bracket)
    cr.line_to(m, m)
    cr.line_to(m + bracket, m)
    cr.move_to(w - m - bracket, m)
    cr.line_to(w - m, m)
    cr.line_to(w - m, m + bracket)
    cr.move_to(m, h - m - bracket)
    cr.line_to(m, h - m)
    cr.line_to(m + bracket, h - m)
    cr.move_to(w - m - bracket, h - m)
    cr.line_to(w - m, h - m)
    cr.line_to(w - m, h - m - bracket)
    cr.stroke()
    # Pale diamond studs at the inner frame chamfers
    for x, y in (
        (inset + cut, inset + cut),
        (w - inset - cut, inset + cut),
        (inset + cut, h - inset - cut),
        (w - inset - cut, h - inset - cut),
    ):
        _diamond_path(cr, x, y, 1.6)
        cr.set_source_rgba(tr, tg, tb, 0.55)
        cr.fill()
    cr.restore()
    return False


def _chamfer_polygon_path(cr, x, y, w, h, tl=6.0, tr=6.0, br=6.0, bl=6.0):
    cr.new_path()
    cr.move_to(x + tl, y)
    cr.line_to(x + w - tr, y)
    cr.line_to(x + w, y + tr)
    cr.line_to(x + w, y + h - br)
    cr.line_to(x + w - br, y + h)
    cr.line_to(x + bl, y + h)
    cr.line_to(x, y + h - bl)
    cr.line_to(x, y + tl)
    cr.close_path()


def _draw_glow_arc(cr, cx, cy, r, a0, a1, width, rgb, alpha=0.95, glow=True):
    rr, gg, bb = rgb
    if glow:
        cr.new_path()
        cr.arc(cx, cy, r, a0, a1)
        cr.set_line_width(width * 2.5)
        cr.set_source_rgba(rr, gg, bb, 0.18 * alpha)
        cr.stroke()
    cr.new_path()
    cr.arc(cx, cy, r, a0, a1)
    cr.set_line_width(width)
    cr.set_source_rgba(rr, gg, bb, alpha)
    cr.stroke()


_FONT_DESC_CACHE = {}


def _get_font_desc(font_str):
    fd = _FONT_DESC_CACHE.get(font_str)
    if fd is None:
        fd = Pango.FontDescription.from_string(font_str)
        _FONT_DESC_CACHE[font_str] = fd
    return fd


def _draw_pango_text(cr, text, x, y, font_desc, rgba, align="left", max_w=None, markup=False, shadow=True):
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(_get_font_desc(font_desc))
    if markup:
        layout.set_markup(text, -1)
    else:
        layout.set_text(text, -1)
    if max_w is not None:
        layout.set_width(int(max_w * Pango.SCALE))
        layout.set_ellipsize(Pango.EllipsizeMode.END)
    w, h = layout.get_pixel_size()
    dx = x
    if align == "center":
        dx = x - w / 2.0
    elif align == "right":
        dx = x - w
    if shadow:
        cr.save()
        cr.set_source_rgba(0.01, 0.04, 0.08, 0.72 * rgba[3])
        cr.move_to(dx + 1.0, y + 1.0)
        PangoCairo.show_layout(cr, layout)
        cr.restore()
    cr.save()
    cr.set_source_rgba(*rgba)
    cr.move_to(dx, y)
    PangoCairo.show_layout(cr, layout)
    cr.new_path()
    cr.restore()
    return w, h


def _diamond_path(cr, x, y, r):
    cr.new_path()
    cr.move_to(x, y - r)
    cr.line_to(x + r, y)
    cr.line_to(x, y + r)
    cr.line_to(x - r, y)
    cr.close_path()


def _draw_centered_pango(cr, text, cx, cy, font_desc, rgba, shadow=True):
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(_get_font_desc(font_desc))
    layout.set_text(text, -1)
    tw, th = layout.get_pixel_size()
    dx = cx - tw / 2.0
    dy = cy - th / 2.0
    if shadow:
        cr.save()
        cr.set_source_rgba(0.03, 0.02, 0.06, 0.72 * rgba[3])
        cr.move_to(dx + 1.0, dy + 1.0)
        PangoCairo.show_layout(cr, layout)
        cr.restore()
    cr.save()
    cr.set_source_rgba(*rgba)
    cr.move_to(dx, dy)
    PangoCairo.show_layout(cr, layout)
    cr.restore()


def _draw_cyber_media_bg(widget, cr):
    if not _CACHED_CYBER or not widget.get_style_context().has_class("w-cyber-media"):
        return False
    alloc = widget.get_allocation()
    w, h = float(alloc.width), float(alloc.height)
    if w < 40 or h < 30:
        return False
    dr, dg, db = _CACHED_RGB["bg_deep"]
    cr.save()
    _chamfer_polygon_path(cr, 1.5, 1.5, w - 3.0, h - 3.0, tl=18.0, tr=6.0, br=16.0, bl=6.0)
    cr.set_source_rgba(dr, dg, db, 0.36)
    cr.fill()
    cr.restore()
    return False


def _draw_cyber_blueprint_frame(widget, cr, style="media"):
    alloc = widget.get_allocation()
    w, h = float(alloc.width), float(alloc.height)
    if w < 40 or h < 30:
        return False
    x1, y1, x2, y2 = cr.clip_extents()
    if x1 >= 6.0 and y1 >= 22.0 and x2 <= w - 6.0 and y2 <= h - 6.0:
        return False
    ar, ag, ab = _CACHED_RGB["aqua"]
    sr, sg, sb = _CACHED_RGB["secondary"]
    tl, tr, br, bl = (18.0, 6.0, 16.0, 6.0) if style == "media" else (8.0, 22.0, 8.0, 18.0)

    cr.save()
    _chamfer_polygon_path(cr, 1.5, 1.5, w - 3.0, h - 3.0, tl=tl, tr=tr, br=br, bl=bl)
    cr.set_line_width(3.8)
    cr.set_source_rgba(ar, ag, ab, 0.16)
    cr.stroke_preserve()
    cr.set_line_width(1.3)
    cr.set_source_rgba(ar, ag, ab, 0.78)
    cr.stroke()

    # Ivory corner accent slashes
    cr.set_line_width(2.0)
    cr.set_source_rgba(sr, sg, sb, 0.90)
    cr.move_to(1.5, 1.5 + tl + 8.0)
    cr.line_to(1.5, 1.5 + tl)
    cr.line_to(1.5 + tl, 1.5)
    cr.line_to(1.5 + tl + 14.0, 1.5)
    cr.move_to(w - 1.5 - br - 14.0, h - 1.5)
    cr.line_to(w - 1.5 - br, h - 1.5)
    cr.line_to(w - 1.5, h - 1.5 - br)
    cr.line_to(w - 1.5, h - 1.5 - br - 8.0)
    cr.stroke()

    if style == "media":
        _x1, y1, _x2, _y2 = cr.clip_extents()
        if y1 <= 22.0:
            _draw_pango_text(
                cr,
                "AUDIO.02 // MEDIA",
                w - 12.0,
                4.0,
                "JetBrainsMono Nerd Font Bold 7",
                (ar, ag, ab, 0.78),
                align="right",
            )
    cr.restore()
    return False


def _read_bat_status():
    for p in sorted(glob.glob("/sys/class/power_supply/BAT*/status")):
        try:
            return open(p, "r", encoding="utf-8").read().strip().upper()
        except OSError:
            pass
    return "AC"


def _count_tcp_listen():
    cnt = 0
    try:
        with open("/proc/net/tcp", "r", encoding="utf-8") as fh:
            for ln in list(fh)[1:]:
                cols = ln.split()
                if len(cols) >= 4 and cols[3] == "0A":
                    cnt += 1
    except OSError:
        pass
    return cnt


WEATHER_CACHE_FILE = os.path.join(ronan_common.RUNTIME_DIR, "weather.json")
WEATHER_FETCH_TS = 0.0


def _weather_icon(code):
    try:
        c = int(code)
    except (TypeError, ValueError):
        return "󰖐"
    if c == 113:
        return "󰖙"
    if c in (116, 119):
        return "󰖕"
    if c in (122, 143, 248, 260):
        return "󰖐"
    if c in (200, 386, 389, 392, 395):
        return "󰖓"
    if c in (179, 182, 185, 227, 230, 323, 326, 329, 332, 335, 338, 368, 371):
        return "󰖘"
    return "󰖗"


def _load_weather():
    global WEATHER_FETCH_TS
    if os.path.isfile(WEATHER_CACHE_FILE):
        try:
            age = time.time() - os.path.getmtime(WEATHER_CACHE_FILE)
            with open(WEATHER_CACHE_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and "temp_c" in data:
                if age > 1200 and time.time() - WEATHER_FETCH_TS > 1200:
                    WEATHER_FETCH_TS = time.time()
                    threading.Thread(target=_fetch_weather_bg, daemon=True).start()
                return data
        except (OSError, json.JSONDecodeError):
            pass
    if time.time() - WEATHER_FETCH_TS > 300:
        WEATHER_FETCH_TS = time.time()
        threading.Thread(target=_fetch_weather_bg, daemon=True).start()
    return None


def _fetch_weather_bg():
    try:
        req = urllib.request.Request("https://wttr.in/?format=j1", headers={"User-Agent": "ronan-shell/2.0"})
        with urllib.request.urlopen(req, timeout=5.0) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        cur = (raw.get("current_condition") or [{}])[0]
        area = (raw.get("nearest_area") or [{}])[0]
        city = area["areaName"][0].get("value", "") if area.get("areaName") else ""
        desc = cur["weatherDesc"][0].get("value", "") if cur.get("weatherDesc") else ""
        data = {
            "location": city or "Local",
            "temp_c": cur.get("temp_C", "--"),
            "feels_c": cur.get("FeelsLikeC", "--"),
            "humidity": cur.get("humidity", "--"),
            "wind": cur.get("windspeedKmph", "--"),
            "code": cur.get("weatherCode", ""),
            "desc": desc or "Clear",
            "forecast": [],
        }
        os.makedirs(ronan_common.RUNTIME_DIR, exist_ok=True)
        with open(WEATHER_CACHE_FILE, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
    except Exception:
        pass


_HOLIDAY_FETCHING = set()


def _fetch_holidays_bg(year):
    if year in _HOLIDAY_FETCHING:
        return
    _HOLIDAY_FETCHING.add(year)

    def worker():
        try:
            req = urllib.request.Request(
                f"https://date.nager.at/api/v3/PublicHolidays/{year}/ID",
                headers={"User-Agent": "ronan-shell/2.0"},
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            if isinstance(raw, list) and raw:
                d = os.path.join(ronan_common.CACHE_DIR, "id-holidays")
                os.makedirs(d, exist_ok=True)
                with open(os.path.join(d, f"{year}.json"), "w", encoding="utf-8") as fh:
                    json.dump(raw, fh)
        except Exception:
            pass
        finally:
            _HOLIDAY_FETCHING.discard(year)

    threading.Thread(target=worker, daemon=True).start()


def _next_holiday():
    import datetime
    today = datetime.date.today()
    best = None
    years = (today.year, today.year + 1)
    for yr in years:
        cf = os.path.join(ronan_common.CACHE_DIR, "id-holidays", f"{yr}.json")
        if not os.path.isfile(cf):
            _fetch_holidays_bg(yr)
            continue
        try:
            with open(cf, "r", encoding="utf-8") as fh:
                raw = json.load(fh)
            for item in raw:
                try:
                    dt = datetime.date.fromisoformat(item.get("date", ""))
                except ValueError:
                    continue
                if dt >= today and (best is None or dt < best[0]):
                    best = (dt, item.get("localName") or item.get("name") or "Holiday")
        except (OSError, json.JSONDecodeError):
            continue
    if best is None:
        # Fallback: fixed national holidays when cache isn't available yet
        fixed = (
            (1, 1, "Tahun Baru Masehi"),
            (5, 1, "Hari Buruh"),
            (6, 1, "Hari Lahir Pancasila"),
            (8, 17, "Hari Kemerdekaan RI"),
            (12, 25, "Hari Raya Natal"),
        )
        cand = []
        for yr in (today.year, today.year + 1):
            for m, d, nm in fixed:
                dt = datetime.date(yr, m, d)
                if dt >= today:
                    cand.append((dt, nm))
        if cand:
            dt, nm = min(cand, key=lambda x: x[0])
            best = (dt, nm)
    if best is None:
        return None
    days = (best[0] - today).days
    return best[1], days


def _draw_left_hud_backdrop(cr, deep, aq):
    """Left widget column stays fully transparent without a dark backdrop."""
    return


class LeftJarvisCanvas(Gtk.DrawingArea):
    """Frameless J.A.R.V.I.S. / blueprint sci-fi left HUD wing tailored for Moonlit Cyber-HUD."""

    def __init__(self):
        super().__init__()
        self.set_size_request(326, 755)
        self.state = {
            "lt": time.localtime(),
            "greet": "Good Day, Ronan",
            "uptime": "up",
            "kver": os.uname().release.split("-")[0],
            "disk_used": 0.0,
            "disk_tot": 1.0,
            "disk_pct": 0.0,
            "bat_pct": 100.0,
            "bat_st": "AC",
            "rx_bps": 0.0,
            "tx_bps": 0.0,
            "ssid": "Network",
            "ip": "Offline",
            "tcp_cnt": 0,
            "temp_c": 0,
            "containers": [],
            "show_clock": True,
            "show_cal": True,
            "show_storage": True,
            "show_containers": True,
            "occluded": False,
        }
        self._static_surf = None
        self._static_sig = None
        self.connect("draw", self._on_draw)

    def _compute_static_sig(self):
        st = self.state
        lt = st["lt"]
        return (
            lt.tm_year,
            lt.tm_mon,
            lt.tm_mday,
            round(float(st["disk_used"]), 1),
            round(float(st["disk_tot"]), 1),
            round(float(st["disk_pct"]), 3),
            int(round(float(st["bat_pct"]))),
            st["bat_st"],
            fmt_rate(st["rx_bps"]),
            fmt_rate(st["tx_bps"]),
            st["ssid"],
            st["ip"],
            st["tcp_cnt"],
            st["temp_c"],
            tuple(st["containers"][:6]),
            st["show_cal"],
            st["show_storage"],
            st["show_containers"],
            st["occluded"],
            _CACHED_THEME.get("id"),
            _CACHED_THEME.get("accent"),
        )

    def update_state(self, **kwargs):
        static_before = self._compute_static_sig()
        self.state.update(kwargs)
        static_after = self._compute_static_sig()
        if static_after != static_before or self._static_surf is None:
            self._static_surf = None
            self.queue_draw()
        else:
            alloc = self.get_allocation()
            self.queue_draw_area(0, 0, max(326, alloc.width), 166)

    @staticmethod
    def _draw_seg_bar(cr, x, y, w, h, frac, rgb, segs=12):
        rr, gg, bb = rgb
        gap = 2.0
        cw = (w - gap * (segs - 1)) / segs
        lit = int(round(max(0.0, min(1.0, frac)) * segs))
        for i in range(segs):
            cx = x + i * (cw + gap)
            cr.rectangle(cx, y, cw, h)
            if i < lit:
                cr.set_source_rgba(rr, gg, bb, 0.92)
            else:
                cr.set_source_rgba(rr, gg, bb, 0.16)
            cr.fill()

    def _render_static_surface(self, dev_scale=1.0):
        st = self.state
        aq = _CACHED_RGB["aqua"]
        sec = _CACHED_RGB["secondary"]
        grn = _CACHED_RGB["green"]
        sub = _CACHED_RGB["subtext_hi"]
        dim = _CACHED_RGB["muted"]
        deep = _CACHED_RGB["bg_deep"]
        txt = _CACHED_RGB["text"]
        lt = st["lt"]

        dev_scale = max(1.0, float(dev_scale))
        surf = cairo.ImageSurface(
            cairo.FORMAT_ARGB32,
            int(math.ceil(326.0 * dev_scale)),
            int(math.ceil(755.0 * dev_scale)),
        )
        surf.set_device_scale(dev_scale, dev_scale)
        cr = cairo.Context(surf)
        cr.save()
        cr.rectangle(0.0, 166.0, 326.0, 755.0 - 166.0)
        cr.clip()
        _draw_left_hud_backdrop(cr, deep, aq)

        sx = 13.0
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(sx, 24.0)
        cr.line_to(sx, 728.0)
        cr.set_line_width(3.4)
        cr.set_source_rgba(*aq, 0.16)
        cr.stroke()
        cr.move_to(sx, 24.0)
        cr.line_to(sx, 728.0)
        cr.set_line_width(1.2)
        cr.set_source_rgba(*aq, 0.65)
        cr.stroke()

        for ny in (210.0, 392.0, 532.0, 646.0):
            cr.new_path()
            cr.arc(sx, ny, 5.5, 0, math.tau)
            cr.set_line_width(1.0)
            cr.set_source_rgba(*aq, 0.45)
            cr.stroke()
            cr.new_path()
            cr.arc(sx, ny, 2.5, 0, math.tau)
            cr.set_source_rgba(*sec, 0.95)
            cr.fill()

        # 2. Module 2 (y=172..314): Frameless Typographic Calendar
        if st["show_cal"]:
            cx0, cy0 = 32.0, 174.0
            cr.move_to(sx + 6.0, 210.0)
            cr.line_to(cx0, 184.0)
            cr.line_to(318.0, 184.0)
            cr.set_line_width(1.1)
            cr.set_source_rgba(*aq, 0.60)
            cr.stroke()

            mon = f"{calendar.month_name[lt.tm_mon].upper()} {lt.tm_year}"
            _draw_pango_text(cr, f"CAL.00 // {mon}", cx0 + 4.0, 168.0, "JetBrainsMono Nerd Font Bold 8.5", (*aq, 0.96))

            fg_grad = cairo.LinearGradient(cx0, cy0 + 12.0, 318.0, cy0 + 12.0)
            fg_grad.add_color_stop_rgba(0.0, *deep, 0.28)
            fg_grad.add_color_stop_rgba(0.85, *deep, 0.18)
            fg_grad.add_color_stop_rgba(1.0, *deep, 0.0)
            cr.rectangle(cx0, cy0 + 12.0, 286.0, 128.0)
            cr.set_source(fg_grad)
            cr.fill()

            col_w = 39.0
            for idx, d in enumerate(("SU", "MO", "TU", "WE", "TH", "FR", "SA")):
                dc = (*sec, 0.92) if idx == 0 else (*aq, 0.85)
                _draw_pango_text(cr, d, cx0 + 18.0 + idx * col_w, cy0 + 16.0, "JetBrainsMono Nerd Font Bold 7.5", dc, align="center")

            cal = calendar.Calendar(firstweekday=6)
            for r_idx, week in enumerate(cal.monthdayscalendar(lt.tm_year, lt.tm_mon)):
                ry = cy0 + 34.0 + r_idx * 17.5
                for c_idx, day in enumerate(week):
                    if not day:
                        continue
                    dx = cx0 + 18.0 + c_idx * col_w
                    if day == lt.tm_mday:
                        _chamfer_polygon_path(cr, dx - 12.0, ry - 1.0, 24.0, 15.0, tl=4, tr=4, br=4, bl=4)
                        cr.set_source_rgba(*aq, 0.24)
                        cr.fill_preserve()
                        cr.set_line_width(1.3)
                        cr.set_source_rgba(*aq, 0.95)
                        cr.stroke()
                        _draw_pango_text(cr, str(day), dx, ry, "JetBrainsMono Nerd Font Bold 8.5", (*sec, 1.0), align="center")
                    else:
                        col_d = (*sec, 0.82) if c_idx == 0 else (*txt, 0.88)
                        _draw_pango_text(cr, str(day), dx, ry, "JetBrainsMono Nerd Font 8.5", col_d, align="center")

        # 3. Module 3 (y=326..456): Storage & Power Dual Arc Reactor
        if st["show_storage"]:
            cx3, cy3 = 78.0, 392.0
            cr.move_to(sx + 6.0, cy3)
            cr.line_to(cx3 - 46.0, cy3)
            cr.set_line_width(1.2)
            cr.set_source_rgba(*aq, 0.80)
            cr.stroke()

            vg3 = cairo.RadialGradient(cx3, cy3, 14.0, cx3, cy3, 52.0)
            vg3.add_color_stop_rgba(0.0, *deep, 0.34)
            vg3.add_color_stop_rgba(0.80, *deep, 0.20)
            vg3.add_color_stop_rgba(1.0, *deep, 0.0)
            cr.set_source(vg3)
            cr.arc(cx3, cy3, 52.0, 0, math.tau)
            cr.fill()

            cr.new_path()
            cr.arc(cx3, cy3, 43.0, 0, math.tau)
            cr.set_line_width(4.5)
            cr.set_source_rgba(*aq, 0.14)
            cr.stroke()
            _draw_glow_arc(
                cr, cx3, cy3, 43.0, -math.pi / 2.0, -math.pi / 2.0 + max(0.1, st["disk_pct"] * math.tau), 4.5, aq, 1.0
            )

            cr.new_path()
            cr.arc(cx3, cy3, 33.5, 0, math.tau)
            cr.set_line_width(3.5)
            cr.set_source_rgba(*grn, 0.18)
            cr.stroke()
            bat_f = max(0.05, min(1.0, st["bat_pct"] / 100.0))
            _draw_glow_arc(cr, cx3, cy3, 33.5, -math.pi / 2.0, -math.pi / 2.0 + bat_f * math.tau, 3.5, grn, 0.98)

            _draw_pango_text(cr, f"{int(round(st['disk_pct'] * 100))}%", cx3, cy3 - 12.0, "JetBrainsMono Nerd Font Bold 11", (*sec, 1.0), align="center")
            _draw_pango_text(cr, "DISK", cx3, cy3 + 4.0, "JetBrainsMono Nerd Font Bold 6.5", (*aq, 1.0), align="center")

            cr.move_to(cx3 + 42.0, cy3 - 26.0)
            cr.line_to(cx3 + 56.0, cy3 - 38.0)
            cr.line_to(318.0, cy3 - 38.0)
            cr.set_line_width(1.2)
            cr.set_source_rgba(*aq, 0.80)
            cr.stroke()

            used_g, tot_g = st["disk_used"], st["disk_tot"]
            free_g = max(0.0, tot_g - used_g)
            _draw_pango_text(cr, "STORAGE // ROOT", 138.0, cy3 - 34.0, "JetBrainsMono Nerd Font Bold 8", (*aq, 1.0))
            _draw_pango_text(
                cr, f"USED {used_g:.0f}G  FREE {free_g:.0f}G", 138.0, cy3 - 19.0, "JetBrainsMono Nerd Font 8", (*txt, 1.0)
            )
            self._draw_seg_bar(cr, 138.0, cy3 - 3.0, 174.0, 5.5, st["disk_pct"], aq, segs=14)

            _draw_pango_text(
                cr, f"POWER // {int(round(st['bat_pct']))}% {st['bat_st']}", 138.0, cy3 + 12.0, "JetBrainsMono Nerd Font Bold 8", (*grn, 1.0)
            )
            self._draw_seg_bar(cr, 138.0, cy3 + 28.0, 174.0, 5.0, bat_f, grn, segs=14)

        # 4. Module 4 (y=468..598): Staggered Asymmetric Network Uplink Arc Dial
        if st["show_storage"]:
            cx4, cy4 = 252.0, 532.0
            cr.move_to(sx + 6.0, cy4)
            cr.line_to(cx4 - 48.0, cy4)
            cr.set_line_width(1.2)
            cr.set_source_rgba(*aq, 0.78)
            cr.stroke()

            vg4 = cairo.RadialGradient(cx4, cy4, 14.0, cx4, cy4, 52.0)
            vg4.add_color_stop_rgba(0.0, *deep, 0.34)
            vg4.add_color_stop_rgba(0.80, *deep, 0.20)
            vg4.add_color_stop_rgba(1.0, *deep, 0.0)
            cr.set_source(vg4)
            cr.arc(cx4, cy4, 52.0, 0, math.tau)
            cr.fill()

            rx_f = min(1.0, max(0.06, math.log10(st["rx_bps"] + 16.0) / 7.2))
            tx_f = min(1.0, max(0.06, math.log10(st["tx_bps"] + 16.0) / 7.2))
            cr.new_path()
            cr.arc(cx4, cy4, 43.0, 0, math.tau)
            cr.set_line_width(4.2)
            cr.set_source_rgba(*aq, 0.14)
            cr.stroke()
            _draw_glow_arc(cr, cx4, cy4, 43.0, -math.pi / 2.0, -math.pi / 2.0 + rx_f * math.tau, 4.2, aq, 1.0)

            cr.new_path()
            cr.arc(cx4, cy4, 34.0, 0, math.tau)
            cr.set_line_width(3.0)
            cr.set_source_rgba(*sec, 0.18)
            cr.stroke()
            _draw_glow_arc(cr, cx4, cy4, 34.0, -math.pi / 2.0, -math.pi / 2.0 + tx_f * math.tau, 3.0, sec, 0.98)

            _draw_pango_text(cr, f"↓{fmt_rate(st['rx_bps'])}", cx4, cy4 - 12.0, "JetBrainsMono Nerd Font Bold 8", (*aq, 1.0), align="center", max_w=54.0)
            _draw_pango_text(cr, f"↑{fmt_rate(st['tx_bps'])}", cx4, cy4 + 2.0, "JetBrainsMono Nerd Font 7.5", (*sec, 1.0), align="center", max_w=54.0)

            _draw_pango_text(cr, "NET.02 // UPLINK", 30.0, cy4 - 38.0, "JetBrainsMono Nerd Font Bold 8", (*aq, 1.0))
            _draw_pango_text(cr, f"󰖩 {st['ssid']}", 30.0, cy4 - 22.0, "JetBrainsMono Nerd Font Bold 9", (*txt, 1.0), max_w=166.0)
            _draw_pango_text(cr, st["ip"], 30.0, cy4 + 8.0, "JetBrainsMono Nerd Font Bold 9", (*aq, 1.0), max_w=166.0)
            _draw_pango_text(cr, f"{st['tcp_cnt']} TCP SOCKS LISTEN", 30.0, cy4 + 24.0, "JetBrainsMono Nerd Font 7.5", (*sub, 0.95))

        # 5. Module 5 (y=608..744): Floating Distrobox Node Blueprint Tree
        if st["show_containers"]:
            cr.move_to(sx + 6.0, 646.0)
            cr.line_to(32.0, 622.0)
            cr.line_to(318.0, 622.0)
            cr.set_line_width(1.2)
            cr.set_source_rgba(*aq, 0.80)
            cr.stroke()
            _draw_pango_text(cr, "NODES // DISTROBOX TOPOLOGY", 34.0, 606.0, "JetBrainsMono Nerd Font Bold 8", (*aq, 1.0))

            items = st["containers"]
            for idx, (name, up, ico) in enumerate(items[:6]):
                col_i = idx % 2
                row_i = idx // 2
                nx = 46.0 + col_i * 140.0
                ny = 636.0 + row_i * 22.0
                if col_i == 0:
                    cr.move_to(sx, ny + 7.0)
                    cr.line_to(nx - 10.0, ny + 7.0)
                    cr.set_line_width(0.9)
                    cr.set_source_rgba(*aq, 0.38)
                    cr.stroke()
                dot_rgb = grn if up else dim
                cr.new_path()
                cr.arc(nx, ny + 7.0, 3.2, 0, math.tau)
                cr.set_source_rgba(*dot_rgb, 0.95 if up else 0.70)
                cr.fill()
                _draw_pango_text(
                    cr,
                    f"{ico} {name}",
                    nx + 9.0,
                    ny,
                    "JetBrainsMono Nerd Font Bold 8.5" if up else "JetBrainsMono Nerd Font 8.5",
                    (*txt, 1.0) if up else (*sub, 0.92),
                    max_w=118.0,
                )

            st_col = dim if st["occluded"] else grn
            st_lbl = "PAUSED" if st["occluded"] else "LIVE"
            _draw_pango_text(
                cr,
                f"SYS // tctl={st['temp_c']}°C · ● {st_lbl}",
                34.0,
                714.0,
                "JetBrainsMono Nerd Font Bold 8",
                (*st_col, 1.0),
            )
        cr.restore()
        return surf

    def _on_draw(self, _widget, cr):
        st = self.state
        sx_dev = float(cr.get_target().get_device_scale()[0])
        dev_scale = sx_dev if sx_dev >= 1.0 else float(max(1, _widget.get_scale_factor()))
        sig = (self._compute_static_sig(), dev_scale)
        if self._static_surf is None or sig != self._static_sig:
            self._static_surf = self._render_static_surface(dev_scale)
            self._static_sig = sig

        _x1, y1, _x2, y2 = cr.clip_extents()
        if y2 > 166.0:
            cr.set_source_surface(self._static_surf, 0.0, 0.0)
            cr.paint()

        if y1 >= 166.0:
            return False

        aq = _CACHED_RGB["aqua"]
        sec = _CACHED_RGB["secondary"]
        sub = _CACHED_RGB["subtext_hi"]
        deep = _CACHED_RGB["bg_deep"]
        txt = _CACHED_RGB["text"]
        lt = st["lt"]

        sx = 13.0
        cr.save()
        cr.rectangle(0.0, 0.0, 326.0, 166.0)
        cr.clip()
        _draw_left_hud_backdrop(cr, deep, aq)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.move_to(sx, 24.0)
        cr.line_to(sx, 728.0)
        cr.set_line_width(3.4)
        cr.set_source_rgba(*aq, 0.16)
        cr.stroke()
        cr.move_to(sx, 24.0)
        cr.line_to(sx, 728.0)
        cr.set_line_width(1.2)
        cr.set_source_rgba(*aq, 0.65)
        cr.stroke()

        cr.new_path()
        cr.arc(sx, 84.0, 5.5, 0, math.tau)
        cr.set_line_width(1.0)
        cr.set_source_rgba(*aq, 0.45)
        cr.stroke()
        cr.new_path()
        cr.arc(sx, 84.0, 2.5, 0, math.tau)
        cr.set_source_rgba(*sec, 0.95)
        cr.fill()
        cr.restore()

        # 1. Module 1 (y=8..162): J.A.R.V.I.S. Concentric Date/Time Arc Reactor
        if st["show_clock"]:
            cx, cy = 88.0, 84.0
            cr.move_to(sx + 6.0, cy)
            cr.line_to(cx - 58.0, cy)
            cr.set_line_width(1.1)
            cr.set_source_rgba(*aq, 0.55)
            cr.stroke()

            # Soft dark vignette behind circular gauge for clean contrast
            vg = cairo.RadialGradient(cx, cy, 20.0, cx, cy, 68.0)
            vg.add_color_stop_rgba(0.0, *deep, 0.36)
            vg.add_color_stop_rgba(0.78, *deep, 0.22)
            vg.add_color_stop_rgba(1.0, *deep, 0.0)
            cr.set_source(vg)
            cr.arc(cx, cy, 68.0, 0, math.tau)
            cr.fill()

            # 60 second radial ticks
            for s in range(60):
                ang = -math.pi / 2.0 + (s * math.tau / 60.0)
                r0 = 54.0 if (s % 5 == 0) else 56.5
                r1 = 60.0
                cr.move_to(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
                cr.line_to(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
                cr.set_line_width(1.4 if (s % 5 == 0) else 0.8)
                lit = s <= lt.tm_sec
                cr.set_source_rgba(*aq, 0.88 if lit else 0.18)
                cr.stroke()

            # Minute & hour concentric arcs
            min_frac = (lt.tm_min + lt.tm_sec / 60.0) / 60.0
            cr.new_path()
            cr.arc(cx, cy, 46.0, 0, math.tau)
            cr.set_line_width(6.0)
            cr.set_source_rgba(*aq, 0.14)
            cr.stroke()
            _draw_glow_arc(
                cr,
                cx,
                cy,
                46.0,
                -math.pi / 2.0,
                -math.pi / 2.0 + max(0.08, min_frac * math.tau),
                5.5,
                aq,
                0.92,
            )

            hr_frac = ((lt.tm_hour % 12) + lt.tm_min / 60.0) / 12.0
            cr.save()
            cr.set_dash([10.0, 6.0])
            _draw_glow_arc(
                cr,
                cx,
                cy,
                36.5,
                -math.pi / 2.0,
                -math.pi / 2.0 + max(0.25, hr_frac * math.tau),
                1.8,
                sec,
                0.85,
                glow=False,
            )
            cr.restore()

            _draw_pango_text(
                cr, calendar.month_abbr[lt.tm_mon].upper(), cx, cy - 28.0, "JetBrainsMono Nerd Font Bold 8.5", (*aq, 0.95), align="center"
            )
            _draw_pango_text(
                cr, f"{lt.tm_mday:02d}", cx, cy - 17.0, "JetBrainsMono Nerd Font Bold 21", (*sec, 0.98), align="center"
            )
            _draw_pango_text(
                cr, time.strftime("%A", lt).upper()[:9], cx, cy + 16.0, "JetBrainsMono Nerd Font Bold 6.5", (*sub, 0.88), align="center"
            )

            # Leader strut + crisp digital time callout
            cr.move_to(cx + 56.0, 56.0)
            cr.line_to(cx + 76.0, 42.0)
            cr.line_to(318.0, 42.0)
            cr.set_line_width(1.2)
            cr.set_source_rgba(*aq, 0.65)
            cr.stroke()

            hhmm = time.strftime("%H:%M", lt)
            tw, _ = _draw_pango_text(cr, hhmm, 166.0, 48.0, "JetBrainsMono Nerd Font Bold 26", (*sec, 0.98))
            _draw_pango_text(cr, f":{lt.tm_sec:02d}", 166.0 + tw + 4.0, 61.0, "JetBrainsMono Nerd Font Bold 11", (*aq, 0.92))
            _draw_pango_text(cr, st["greet"].upper(), 166.0, 94.0, "JetBrainsMono Nerd Font Bold 8.5", (*txt, 0.95), max_w=156.0)
            _draw_pango_text(
                cr, f"󰣇 ARCH · {st['kver']} · {st['uptime'].upper()}", 166.0, 111.0, "JetBrainsMono Nerd Font 7.5", (*aq, 0.88), max_w=156.0
            )
        return False


class JarvisTelemetryCanvas(Gtk.DrawingArea):
    """Right-side asymmetric blueprint telemetry panel with 3-ring reactor & dual waveform."""

    def __init__(self):
        super().__init__()
        self.set_size_request(344, 192)
        self.cpu = 0.0
        self.gpu = 0.0
        self.ram = 0.0
        self.bat = 100.0
        self.temp = 0
        self.uptime = ""
        self.pulse = True
        self.cpu_hist = collections.deque([0.0] * 36, maxlen=36)
        self.ram_hist = collections.deque([0.0] * 36, maxlen=36)
        self.connect("draw", self._on_draw)

    def push_stats(self, cpu, gpu, ram, bat, temp, uptime, pulse):
        self.cpu = max(0.0, min(100.0, float(cpu)))
        self.gpu = max(0.0, min(100.0, float(gpu)))
        self.ram = max(0.0, min(100.0, float(ram)))
        self.bat = max(0.0, min(100.0, float(bat)))
        self.temp = temp
        self.uptime = uptime
        self.pulse = pulse
        self.cpu_hist.append(self.cpu)
        self.ram_hist.append(self.ram)
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w < 100 or h < 80:
            return False
        deep = _CACHED_RGB["bg_deep"]
        aq = _CACHED_RGB["aqua"]
        sec = _CACHED_RGB["secondary"]
        acc = _CACHED_RGB["accent"]
        grn = _CACHED_RGB["green"]
        sub = _CACHED_RGB["subtext_hi"]

        # Asymmetric polygon frame (26px TR cut, 20px BL cut)
        _chamfer_polygon_path(cr, 1.5, 1.5, w - 3.0, h - 3.0, tl=8.0, tr=26.0, br=8.0, bl=20.0)
        cr.set_source_rgba(*deep, 0.36)
        cr.fill_preserve()
        cr.set_line_width(3.6)
        cr.set_source_rgba(*aq, 0.16)
        cr.stroke_preserve()
        cr.set_line_width(1.3)
        cr.set_source_rgba(*aq, 0.80)
        cr.stroke()

        # Accent slashes on opposing bevels
        cr.set_line_width(2.0)
        cr.set_source_rgba(*sec, 0.90)
        cr.move_to(w - 40.0, 1.5)
        cr.line_to(w - 27.5, 1.5)
        cr.line_to(w - 1.5, 27.5)
        cr.line_to(w - 1.5, 42.0)
        cr.move_to(1.5, h - 34.0)
        cr.line_to(1.5, h - 21.5)
        cr.line_to(21.5, h - 1.5)
        cr.line_to(38.0, h - 1.5)
        cr.stroke()

        dot = "●" if self.pulse else "○"
        _draw_pango_text(cr, f"SYS.01 // REACTOR {dot}", 14.0, 9.0, "JetBrainsMono Nerd Font Bold 8.5", (*aq, 0.96))
        _draw_pango_text(cr, f"󰔏 {self.temp}°C · {self.uptime}", w - 34.0, 10.0, "JetBrainsMono Nerd Font 8", (*sub, 0.92), align="right")

        # 3-Ring Concentric System Reactor on Left
        rcx, rcy = 78.0, 110.0
        for rad, wid, val, rgb in (
            (50.0, 4.8, self.cpu / 100.0, aq),
            (38.0, 4.2, self.ram / 100.0, acc),
            (26.5, 3.6, self.gpu / 100.0, grn),
        ):
            cr.new_path()
            cr.arc(rcx, rcy, rad, 0, math.tau)
            cr.set_line_width(wid)
            cr.set_source_rgba(*rgb, 0.14)
            cr.stroke()
            _draw_glow_arc(
                cr, rcx, rcy, rad, -math.pi / 2.0, -math.pi / 2.0 + max(0.08, val * math.tau), wid, rgb, 0.95
            )
        _draw_pango_text(cr, f"{int(round(self.cpu))}%", rcx, rcy - 11.0, "JetBrainsMono Nerd Font Bold 11", (*sec, 0.98), align="center")
        _draw_pango_text(cr, "CPU", rcx, rcy + 4.0, "JetBrainsMono Nerd Font Bold 6.5", (*aq, 0.88), align="center")

        # Stepped horizontal metric bars (Top-right)
        bx = 148.0
        bw = w - bx - 16.0
        for idx, (lbl, pct, col) in enumerate((
            ("CPU", self.cpu, aq),
            ("RAM", self.ram, acc),
            ("GPU", self.gpu, grn),
            ("BAT", self.bat, sec),
        )):
            ry = 36.0 + idx * 14.5
            _draw_pango_text(cr, lbl, bx, ry, "JetBrainsMono Nerd Font Bold 7.5", (*col, 0.95))
            _draw_pango_text(cr, f"{int(round(pct)):2d}%", bx + bw, ry, "JetBrainsMono Nerd Font Bold 7.5", (*sub, 0.95), align="right")
            bar_x = bx + 32.0
            bar_w = bw - 62.0
            cr.rectangle(bar_x, ry + 4.0, bar_w, 4.0)
            cr.set_source_rgba(*col, 0.16)
            cr.fill()
            cr.rectangle(bar_x, ry + 4.0, bar_w * (pct / 100.0), 4.0)
            cr.set_source_rgba(*col, 0.92)
            cr.fill()

        # Dual Oscilloscope Waveform (Bottom-right)
        gx, gy, gw, gh = 148.0, 102.0, w - 164.0, 74.0
        cr.set_line_width(0.8)
        cr.set_source_rgba(*aq, 0.12)
        for frac in (0.25, 0.5, 0.75):
            cr.move_to(gx, gy + gh * frac)
            cr.line_to(gx + gw, gy + gh * frac)
            cr.move_to(gx + gw * frac, gy)
            cr.line_to(gx + gw * frac, gy + gh)
        cr.stroke()

        for vals, col, f_a in ((self.ram_hist, acc, 0.10), (self.cpu_hist, aq, 0.20)):
            pts = list(vals)
            step = gw / float(max(1, len(pts) - 1))
            cr.move_to(gx, gy + gh)
            for i, v in enumerate(pts):
                cr.line_to(gx + i * step, gy + gh - (v / 100.0) * (gh - 6.0) - 3.0)
            cr.line_to(gx + gw, gy + gh)
            cr.close_path()
            cr.set_source_rgba(*col, f_a)
            cr.fill()

            cr.set_line_width(1.6)
            lx, ly = gx, gy + gh - 3.0
            for i, v in enumerate(pts):
                px = gx + i * step
                py = gy + gh - (v / 100.0) * (gh - 6.0) - 3.0
                if i == 0:
                    cr.move_to(px, py)
                else:
                    cr.line_to(px, py)
                lx, ly = px, py
            cr.set_source_rgba(*col, 0.95)
            cr.stroke()
            cr.new_path()
            cr.arc(lx, ly, 2.2, 0, math.tau)
            cr.set_source_rgba(*sec, 0.98)
            cr.fill()
        return False


class JarvisProcCanvas(Gtk.DrawingArea):
    """Right-side asymmetric blueprint task meter wedge showing top processes with live bars."""

    def __init__(self):
        super().__init__()
        self.set_size_request(296, 116)
        self.procs = []
        self.connect("draw", self._on_draw)

    def set_procs(self, procs):
        self.procs = list(procs[:4])
        self.queue_draw()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = float(alloc.width), float(alloc.height)
        if w < 100 or h < 60:
            return False
        deep = _CACHED_RGB["bg_deep"]
        aq = _CACHED_RGB["aqua"]
        sec = _CACHED_RGB["secondary"]
        txt = _CACHED_RGB["text"]
        sub = _CACHED_RGB["subtext_hi"]

        _chamfer_polygon_path(cr, 1.5, 1.5, w - 3.0, h - 3.0, tl=6.0, tr=20.0, br=6.0, bl=16.0)
        cr.set_source_rgba(*deep, 0.36)
        cr.fill_preserve()
        cr.set_line_width(3.4)
        cr.set_source_rgba(*aq, 0.15)
        cr.stroke_preserve()
        cr.set_line_width(1.2)
        cr.set_source_rgba(*aq, 0.78)
        cr.stroke()

        _draw_pango_text(cr, "PROC.04 // ACTIVE TASKS", 14.0, 9.0, "JetBrainsMono Nerd Font Bold 8", (*aq, 0.96))

        for idx, (name, cpu_f, mem_f) in enumerate(self.procs):
            ry = 30.0 + idx * 20.0
            _draw_pango_text(cr, name, 14.0, ry, "JetBrainsMono Nerd Font Bold 8", (*txt, 0.94), max_w=96.0)
            bar_x = 114.0
            bar_w = w - bar_x - 88.0
            frac = max(0.02, min(1.0, cpu_f / 100.0))
            cr.rectangle(bar_x, ry + 4.5, bar_w, 4.5)
            cr.set_source_rgba(*aq, 0.16)
            cr.fill()
            cr.rectangle(bar_x, ry + 4.5, bar_w * frac, 4.5)
            cr.set_source_rgba(*aq, 0.92)
            cr.fill()
            _draw_pango_text(cr, f"{cpu_f:4.1f}%", w - 48.0, ry, "JetBrainsMono Nerd Font Bold 8", (*sec, 0.95), align="right")
            _draw_pango_text(cr, f"{mem_f:3.1f}%M", w - 12.0, ry, "JetBrainsMono Nerd Font 7.5", (*sub, 0.85), align="right")
        return False


class CircularGauge(Gtk.DrawingArea):
    def __init__(self, label, color_hex, size=62):
        super().__init__()
        self._label = label
        self._rgb = _hex_to_rgb(color_hex)
        self._pct = 0.0
        self._val_text = "0%"
        self.set_size_request(size, size + 14)
        self.connect("draw", self._on_draw)

    def set_color_hex(self, color_hex):
        self._rgb = _hex_to_rgb(color_hex)
        self.queue_draw()

    def set_value(self, pct, val_text=None):
        self._pct = max(0.0, min(100.0, float(pct)))
        self._val_text = val_text if val_text is not None else f"{int(round(self._pct))}%"
        self.queue_draw()

    def _draw_rpg(self, cr, w, h, cx, cy, radius):
        ar, ag, ab = _CACHED_RGB["accent"]
        tr, tg, tb = _CACHED_RGB["tertiary"]
        dr, dg, db = _CACHED_RGB["bg_deep"]
        br, bg, bb = _CACHED_RGB["text_bright"]
        r, g, b = self._rgb
        # Engraved astrolabe tick ring
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        cr.set_line_width(1.0)
        for i in range(24):
            ang = -math.pi / 2.0 + (2.0 * math.pi * i / 24.0)
            major = (i % 6 == 0)
            r0 = radius + (2.0 if major else 3.0)
            r1 = radius + (5.8 if major else 4.8)
            cr.set_source_rgba(ar, ag, ab, 0.66 if major else 0.28)
            cr.move_to(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
            cr.line_to(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
            cr.stroke()
        # Dark indigo track with gilded rims
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        cr.set_line_width(5.2)
        cr.set_source_rgba(dr, dg, db, 0.94)
        cr.arc(cx, cy, radius, 0, 2.0 * math.pi)
        cr.stroke()
        cr.set_line_width(1.0)
        cr.set_source_rgba(ar, ag, ab, 0.34)
        cr.arc(cx, cy, radius + 2.9, 0, 2.0 * math.pi)
        cr.stroke()
        cr.arc(cx, cy, radius - 2.9, 0, 2.0 * math.pi)
        cr.stroke()
        # Progress arc with pale core and diamond tip
        if self._pct > 0.5:
            start = -math.pi / 2.0
            end = start + 2.0 * math.pi * (self._pct / 100.0)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_width(8.0)
            cr.set_source_rgba(r, g, b, 0.13)
            cr.arc(cx, cy, radius, start, end)
            cr.stroke()
            cr.set_line_width(4.6)
            cr.set_source_rgba(r, g, b, 0.96)
            cr.arc(cx, cy, radius, start, end)
            cr.stroke()
            cr.set_line_width(1.35)
            cr.set_source_rgba(tr, tg, tb, 0.58)
            cr.arc(cx, cy, radius, start, end)
            cr.stroke()
            ex = cx + math.cos(end) * radius
            ey = cy + math.sin(end) * radius
            _diamond_path(cr, ex, ey, 3.4)
            cr.set_source_rgba(tr, tg, tb, 0.98)
            cr.fill_preserve()
            cr.set_line_width(1.0)
            cr.set_source_rgba(dr, dg, db, 0.92)
            cr.stroke()
        # Small inner sigil ring
        cr.set_line_width(0.9)
        cr.set_source_rgba(ar, ag, ab, 0.16)
        cr.arc(cx, cy, max(6.0, radius - 8.0), 0, 2.0 * math.pi)
        cr.stroke()
        _draw_centered_pango(cr, self._val_text, cx, cy + 0.5, "Cinzel Bold 9", (br, bg, bb, 0.98), shadow=True)
        _draw_centered_pango(cr, self._label, cx, h - 6.5, "Cinzel Bold 6.5", (ar, ag, ab, 0.95), shadow=True)

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        ring_h = h - 14
        cx = w / 2.0
        cy = ring_h / 2.0
        radius = min(w, ring_h) / 2.0 - 5.0
        if _CACHED_RPG:
            self._draw_rpg(cr, w, h, cx, cy, radius)
            return False
        if _CACHED_SKY_GLASS:
            tr, tg, tb = _hex_to_rgb("#1b2233")
            sr, sg, sb = _hex_to_rgb("#43506b")
        else:
            tr, tg, tb = _CACHED_RGB["text"]
            sr, sg, sb = _CACHED_RGB["subtext_hi"]

        if _CACHED_CYBER or _CACHED_VECTOR:
            sr2, sg2, sb2 = _CACHED_RGB["secondary"]
            ar2, ag2, ab2 = _CACHED_RGB["aqua"]
            cr.set_line_width(1.0)
            cr.set_source_rgba(ar2, ag2, ab2, 0.24)
            for idx_tick in range(20):
                ang = -math.pi / 2.0 + (2 * math.pi * idx_tick / 20.0)
                r0 = radius + 2.5
                r1 = radius + 4.5
                cr.move_to(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
                cr.line_to(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
            cr.stroke()

            segs = 16
            step_ang = (2 * math.pi) / segs
            gap_ang = 0.075
            active_segs = int(round((self._pct / 100.0) * segs))
            if self._pct > 0.5 and active_segs == 0:
                active_segs = 1

            cr.set_line_width(4.2)
            cr.set_line_cap(cairo.LINE_CAP_BUTT)
            r, g, b = self._rgb
            for i in range(segs):
                a0 = -math.pi / 2.0 + i * step_ang + gap_ang * 0.5
                a1 = -math.pi / 2.0 + (i + 1) * step_ang - gap_ang * 0.5
                if i < active_segs:
                    if i == active_segs - 1:
                        cr.set_source_rgba(sr2, sg2, sb2, 0.98)
                    else:
                        cr.set_source_rgba(r, g, b, 0.94)
                else:
                    cr.set_source_rgba(tr, tg, tb, 0.12)
                cr.arc(cx, cy, radius, a0, a1)
                cr.stroke()
        else:
            cr.set_line_width(4.5)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_source_rgba(tr, tg, tb, 0.14)
            cr.arc(cx, cy, radius, 0, 2 * math.pi)
            cr.stroke()

            if self._pct > 0.5:
                start = -math.pi / 2.0
                end = start + (2 * math.pi * (self._pct / 100.0))
                r, g, b = self._rgb
                cr.set_source_rgba(r, g, b, 0.96)
                cr.arc(cx, cy, radius, start, end)
                cr.stroke()

        font_face = "CaskaydiaCove Nerd Font" if _CACHED_SKY_GLASS else "JetBrainsMono Nerd Font"
        cr.select_font_face(font_face, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(12.5 if _CACHED_SKY_GLASS else 11.5)
        ext = cr.text_extents(self._val_text)
        cr.set_source_rgba(tr, tg, tb, 0.98)
        cr.move_to(cx - ext.width / 2.0 - ext.x_bearing, cy + ext.height / 2.0)
        cr.show_text(self._val_text)

        cr.set_font_size(10.0 if _CACHED_SKY_GLASS else 9.5)
        ext2 = cr.text_extents(self._label)
        cr.set_source_rgba(sr, sg, sb, 0.88)
        cr.move_to(cx - ext2.width / 2.0 - ext2.x_bearing, h - 2.5)
        cr.show_text(self._label)
        return False


class AudioVisualizer(Gtk.DrawingArea):
    """Real-time 24-bar Catppuccin audio spectrum visualizer backed by cava."""

    def __init__(self, bars=24, height=34):
        super().__init__()
        self._bars = bars
        self._levels = [0.0] * bars
        self._peaks = [0.0] * bars
        self._targets = [0.0] * bars
        self._active = False
        self._alive = True
        self._proc = None
        self._conf_path = None
        self._decay_timer = None
        self._grad_key = None
        self._grad = None
        self.set_size_request(-1, height)
        self.connect("draw", self._on_draw)
        self.connect("destroy", lambda *_: self.stop())

    def set_active(self, active):
        active = bool(active) and bool(shutil.which("cava"))
        if active == self._active:
            return
        self._active = active
        if active:
            self._start_cava()
        else:
            self._stop_cava()
            self._targets = [0.0] * self._bars
            self._ensure_decay()

    def stop(self):
        self._alive = False
        self._active = False
        self._stop_cava()
        if self._decay_timer is not None:
            GLib.source_remove(self._decay_timer)
            self._decay_timer = None

    def _start_cava(self):
        if self._proc is not None:
            return
        cfg = (
            f"[general]\n"
            f"bars = {self._bars}\n"
            f"framerate = 24\n"
            f"autosens = 1\n"
            f"[output]\n"
            f"method = raw\n"
            f"raw_target = /dev/stdout\n"
            f"data_format = binary\n"
            f"bit_format = 8bit\n"
            f"[smoothing]\n"
            f"monstercat = 1\n"
        )
        try:
            with tempfile.NamedTemporaryFile("w", suffix="-cava.conf", delete=False) as fh:
                fh.write(cfg)
                self._conf_path = fh.name
            self._proc = subprocess.Popen(
                ["cava", "-p", self._conf_path],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            threading.Thread(target=self._read_loop, args=(self._proc,), daemon=True).start()
        except OSError:
            self._stop_cava()

    def _stop_cava(self):
        proc = self._proc
        self._proc = None
        if proc is not None:
            try:
                proc.terminate()
                proc.wait(timeout=0.5)
            except (OSError, subprocess.SubprocessError):
                try:
                    proc.kill()
                except OSError:
                    pass
        if self._conf_path and os.path.isfile(self._conf_path):
            try:
                os.unlink(self._conf_path)
            except OSError:
                pass
            self._conf_path = None

    def _read_loop(self, proc):
        n = self._bars
        try:
            assert proc.stdout is not None
            while self._alive and self._active and proc is self._proc:
                chunk = proc.stdout.read(n)
                if not chunk or len(chunk) < n:
                    break
                vals = [b / 255.0 for b in chunk]
                GLib.idle_add(self._push_frame, vals)
        except OSError:
            pass

    def _push_frame(self, vals):
        if not self._alive or not self._active:
            return False
        max_delta = 0.0
        for i, v in enumerate(vals):
            old_lv = self._levels[i]
            old_pk = self._peaks[i]
            new_lv = old_lv * 0.30 + v * 0.70
            new_pk = max(new_lv, old_pk - 0.018)
            self._levels[i] = new_lv
            self._peaks[i] = new_pk
            d = max(abs(new_lv - old_lv), abs(new_pk - old_pk))
            if d > max_delta:
                max_delta = d
        if max_delta < 0.005:
            return False
        self.queue_draw()
        return False

    def _ensure_decay(self):
        if self._decay_timer is None:
            self._decay_timer = GLib.timeout_add(33, self._step_decay)

    def _step_decay(self):
        if not self._alive or self._active:
            self._decay_timer = None
            return False
        still = False
        for i in range(self._bars):
            self._levels[i] *= 0.80
            self._peaks[i] = max(0.0, self._peaks[i] - 0.025)
            if self._levels[i] > 0.01 or self._peaks[i] > 0.01:
                still = True
            else:
                self._levels[i] = 0.0
                self._peaks[i] = 0.0
        self.queue_draw()
        if not still:
            self._decay_timer = None
            return False
        return True

    def _draw_rpg(self, cr, w, h, bar_w, step):
        dr, dg, db = _CACHED_RGB["bg_deep"]
        sr, sg, sb = _CACHED_RGB["secondary"]
        ar, ag, ab = _CACHED_RGB["accent"]
        tr, tg, tb = _CACHED_RGB["tertiary"]
        seg_h = 3.0
        seg_gap = 1.2
        seg_step = seg_h + seg_gap
        usable_h = max(seg_step, h - 4.0)
        max_segs = max(1, int(usable_h // seg_step))
        cr.set_line_width(1.0)
        cr.set_source_rgba(ar, ag, ab, 0.40)
        cr.move_to(0.0, h - 1.5)
        cr.line_to(w, h - 1.5)
        cr.stroke()
        xs = [i * step for i in range(self._bars)]
        # Idle troughs in one batched path.
        trough_w = max(1.5, bar_w - 2.0)
        trough_h = max(1.0, h - 5.0)
        cr.new_path()
        for x in xs:
            cr.rectangle(x + 1.0, 2.0, trough_w, trough_h)
        cr.set_source_rgba(dr, dg, db, 0.42)
        cr.fill()
        active_counts = []
        for i in range(self._bars):
            lv = max(0.0, min(1.0, self._levels[i]))
            active = int(round(lv * max_segs))
            if lv > 0.02 and active == 0:
                active = 1
            active_counts.append(active)
        # Segments row-major: one fill per tier/row instead of per segment.
        seg_w = max(1.5, bar_w - 2.4)
        denom = float(max(1, max_segs - 1))
        for s in range(max_segs):
            frac = s / denom
            if frac < 0.48:
                rr, gg, bb = sr, sg, sb
            elif frac < 0.78:
                rr, gg, bb = ar, ag, ab
            else:
                rr, gg, bb = tr, tg, tb
            y = h - 2.0 - seg_h - s * seg_step
            cr.new_path()
            drew = False
            for i, active in enumerate(active_counts):
                if active > s:
                    cr.rectangle(xs[i] + 1.2, y, seg_w, seg_h)
                    drew = True
            if drew:
                cr.set_source_rgba(rr, gg, bb, 0.92)
                cr.fill()
        # Peak diamonds batched into one path.
        cr.new_path()
        peak_drew = False
        for i, x in enumerate(xs):
            pk = max(0.0, min(1.0, self._peaks[i]))
            if pk > 0.04:
                py = max(3.0, h - 2.5 - pk * (h - 6.0))
                cx = x + bar_w / 2.0
                cr.move_to(cx, py - 2.2)
                cr.line_to(cx + 2.2, py)
                cr.line_to(cx, py + 2.2)
                cr.line_to(cx - 2.2, py)
                cr.close_path()
                peak_drew = True
        if peak_drew:
            cr.set_source_rgba(tr, tg, tb, 0.96)
            cr.fill()

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        if w <= 10 or h <= 6:
            return False

        n = self._bars
        gap = 3.0
        bar_w = max(2.0, (w - (n - 1) * gap) / n)
        step = bar_w + gap
        if _CACHED_RPG:
            self._draw_rpg(cr, w, h, bar_w, step)
            return False
        min_h = 3.5

        t = _CACHED_THEME
        if _CACHED_SKY_GLASS:
            tr, tg, tb = _hex_to_rgb("#1b2233")
        else:
            tr, tg, tb = _CACHED_RGB["text"]
        gkey = (w, t.get("id"), t.get("accent"))
        if self._grad_key != gkey or self._grad is None:
            grad = cairo.LinearGradient(0, 0, w, 0)
            if _CACHED_SKY_GLASS:
                grad.add_color_stop_rgba(0.0, *_CACHED_RGB["blue"], 0.95)
                grad.add_color_stop_rgba(0.55, *_CACHED_RGB["accent"], 0.95)
                grad.add_color_stop_rgba(1.0, *_CACHED_RGB["secondary"], 0.95)
            else:
                grad.add_color_stop_rgba(0.0, *_CACHED_RGB["aqua"], 0.95)
                grad.add_color_stop_rgba(0.35, *_CACHED_RGB["tertiary"], 0.95)
                grad.add_color_stop_rgba(0.70, *_CACHED_RGB["accent"], 0.95)
                grad.add_color_stop_rgba(1.0, *_CACHED_RGB["secondary"], 0.95)
            self._grad = grad
            self._grad_key = gkey
        grad = self._grad

        if _CACHED_CYBER or _CACHED_VECTOR:
            sr, sg, sb = _CACHED_RGB["secondary"]
            seg_h = 3.0
            seg_gap = 1.5
            seg_step = seg_h + seg_gap
            usable_h = h - 3.0
            max_segs = max(1, int(usable_h // seg_step))
            idle_bars = []
            active_rects = []
            peak_rects = []
            for i in range(n):
                lv = max(0.0, min(1.0, self._levels[i]))
                pk = max(0.0, min(1.0, self._peaks[i]))
                x = i * step
                active_segs = max(1, int(round(lv * max_segs))) if lv > 0.02 else 0
                if active_segs == 0:
                    idle_bars.append((x, h - seg_h - 1.0))
                else:
                    for s in range(active_segs):
                        active_rects.append((x, h - 1.0 - seg_h - s * seg_step))
                if pk > 0.03:
                    peak_rects.append((x, max(1.0, h - 1.0 - pk * usable_h - 2.0)))

            if idle_bars:
                cr.set_source_rgba(tr, tg, tb, 0.14)
                for rx, ry in idle_bars:
                    cr.rectangle(rx, ry, bar_w, seg_h)
                cr.fill()
            if active_rects:
                cr.set_source(grad)
                for rx, ry in active_rects:
                    cr.rectangle(rx, ry, bar_w, seg_h)
                cr.fill()
            if peak_rects:
                cr.set_source_rgba(sr, sg, sb, 0.95)
                for rx, ry in peak_rects:
                    cr.rectangle(rx, ry, bar_w, 2.0)
                cr.fill()
            return False

        for i in range(n):
            lv = max(0.0, min(1.0, self._levels[i]))
            bh = min_h + lv * (h - min_h - 2.0)
            x = i * step
            y = h - bh - 1.0
            r = min(bar_w / 2.0, bh / 2.0)

            cr.new_sub_path()
            cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
            cr.arc(x + bar_w - r, y + r, r, 1.5 * math.pi, 2.0 * math.pi)
            cr.arc(x + bar_w - r, y + bh - r, r, 0.0, 0.5 * math.pi)
            cr.arc(x + r, y + bh - r, r, 0.5 * math.pi, math.pi)
            cr.close_path()

            if lv > 0.02:
                cr.set_source(grad)
            else:
                cr.set_source_rgba(tr, tg, tb, 0.16)
            cr.fill()
        return False


class SparklineGraph(Gtk.DrawingArea):
    def __init__(self, height=52):
        super().__init__()
        self._cpu_hist = collections.deque([0.0] * 40, maxlen=40)
        self._ram_hist = collections.deque([0.0] * 40, maxlen=40)
        self.set_size_request(-1, height)
        self.connect("draw", self._on_draw)

    def push(self, cpu_pct, ram_pct):
        self._cpu_hist.append(max(0.0, min(100.0, cpu_pct)))
        self._ram_hist.append(max(0.0, min(100.0, ram_pct)))
        self.queue_draw()

    def _draw_rpg(self, cr, w, h):
        ar, ag, ab = _CACHED_RGB["accent"]
        tr, tg, tb = _CACHED_RGB["tertiary"]
        dr, dg, db = _CACHED_RGB["bg_deep"]
        aqr, aqg, aqb = _CACHED_RGB["aqua"]
        # Ruled parchment grid
        cr.set_line_width(1.0)
        cr.set_dash([2.0, 3.0])
        cr.set_source_rgba(ar, ag, ab, 0.20)
        for frac in (0.25, 0.5, 0.75):
            y = h * frac
            cr.move_to(0.0, y)
            cr.line_to(w, y)
        cr.stroke()
        cr.set_dash([])
        cr.set_line_width(1.0)
        cr.set_source_rgba(ar, ag, ab, 0.42)
        cr.move_to(0.0, h - 1.5)
        cr.line_to(w, h - 1.5)
        cr.stroke()

        def draw_series(vals, rgb):
            pts = list(vals)
            n = len(pts)
            if n < 2:
                return
            step = w / float(n - 1)
            r, g, b = rgb
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            cr.move_to(0.0, h - 1.5)
            for i, v in enumerate(pts):
                x = i * step
                y = h - 2.5 - (v / 100.0) * (h - 9.0)
                cr.line_to(x, y)
            cr.line_to(w, h - 1.5)
            cr.close_path()
            grad = cairo.LinearGradient(0.0, 0.0, 0.0, h)
            grad.add_color_stop_rgba(0.0, r, g, b, 0.24)
            grad.add_color_stop_rgba(1.0, r, g, b, 0.01)
            cr.set_source(grad)
            cr.fill()
            cr.set_line_width(2.0)
            last_x = last_y = 0.0
            for i, v in enumerate(pts):
                x = i * step
                y = h - 2.5 - (v / 100.0) * (h - 9.0)
                if i == 0:
                    cr.move_to(x, y)
                else:
                    cr.line_to(x, y)
                last_x, last_y = x, y
            cr.set_source_rgba(r, g, b, 0.96)
            cr.stroke()
            last_x = min(max(last_x, 4.0), w - 4.0)
            _diamond_path(cr, last_x, last_y, 3.1)
            cr.set_source_rgba(tr, tg, tb, 0.96)
            cr.fill_preserve()
            cr.set_line_width(1.0)
            cr.set_source_rgba(dr, dg, db, 0.92)
            cr.stroke()

        draw_series(self._cpu_hist, _CACHED_RGB["aqua"])
        draw_series(self._ram_hist, _CACHED_RGB["accent"])
        _diamond_path(cr, 6.0, 7.5, 2.4)
        cr.set_source_rgba(aqr, aqg, aqb, 0.96)
        cr.fill()
        _draw_pango_text(cr, "CPU", 12.0, 0.5, "Cinzel Bold 6.5", (aqr, aqg, aqb, 0.95), shadow=True)
        _diamond_path(cr, 40.0, 7.5, 2.4)
        cr.set_source_rgba(ar, ag, ab, 0.96)
        cr.fill()
        _draw_pango_text(cr, "RAM", 46.0, 0.5, "Cinzel Bold 6.5", (ar, ag, ab, 0.95), shadow=True)

    def _on_draw(self, _widget, cr):
        alloc = self.get_allocation()
        w, h = alloc.width, alloc.height
        if w < 10 or h < 10:
            return False
        if _CACHED_RPG:
            self._draw_rpg(cr, w, h)
            return False

        sky = _CACHED_SKY_GLASS
        if sky:
            tr, tg, tb = _hex_to_rgb("#1b2233")
        else:
            tr, tg, tb = _CACHED_RGB["text"]
        cyber = _CACHED_CYBER or _CACHED_VECTOR

        # Subtle grid lines
        cr.set_line_width(1.0)
        cr.set_source_rgba(tr, tg, tb, 0.06 if sky else 0.08)
        for frac in ((0.5,) if sky else (0.25, 0.5, 0.75)):
            y = h * frac
            cr.move_to(0, y)
            cr.line_to(w, y)
        cr.stroke()

        if cyber:
            ar, ag, ab = _CACHED_RGB["aqua"]
            cr.set_source_rgba(ar, ag, ab, 0.08)
            for frac in (0.25, 0.5, 0.75):
                vx = w * frac
                cr.move_to(vx, 0)
                cr.line_to(vx, h)
            cr.stroke()

        def draw_series(vals, rgb, fill_alpha):
            pts = list(vals)
            n = len(pts)
            if n < 2:
                return
            step = w / float(n - 1)
            r, g, b = rgb

            # Fill under curve
            cr.move_to(0, h)
            for i, v in enumerate(pts):
                x = i * step
                y = h - (v / 100.0) * (h - 6.0) - 3.0
                cr.line_to(x, y)
            cr.line_to(w, h)
            cr.close_path()
            if sky:
                fg = cairo.LinearGradient(0, 0, 0, h)
                fg.add_color_stop_rgba(0.0, r, g, b, fill_alpha * 1.6)
                fg.add_color_stop_rgba(1.0, r, g, b, 0.0)
                cr.set_source(fg)
            else:
                cr.set_source_rgba(r, g, b, fill_alpha)
            cr.fill()

            # Stroke curve
            cr.set_line_width(1.8)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.set_line_join(cairo.LINE_JOIN_ROUND)
            last_x = 0.0
            last_y = h - 3.0
            for i, v in enumerate(pts):
                x = i * step
                y = h - (v / 100.0) * (h - 6.0) - 3.0
                if i == 0:
                    cr.move_to(x, y)
                else:
                    cr.line_to(x, y)
                last_x, last_y = x, y
            cr.set_source_rgba(r, g, b, 0.95)
            cr.stroke()

            if cyber:
                sr2, sg2, sb2 = _CACHED_RGB["secondary"]
                tx = min(last_x, w - 3.5)
                cr.set_source_rgba(r, g, b, 0.35)
                cr.arc(tx, last_y, 3.6, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(sr2, sg2, sb2, 0.98)
                cr.arc(tx, last_y, 1.8, 0, 2 * math.pi)
                cr.fill()
            elif sky:
                tx = min(last_x, w - 3.5)
                cr.set_source_rgba(r, g, b, 0.22)
                cr.arc(tx, last_y, 4.5, 0, 2 * math.pi)
                cr.fill()
                cr.set_source_rgba(r, g, b, 0.98)
                cr.arc(tx, last_y, 2.2, 0, 2 * math.pi)
                cr.fill()

        if sky:
            draw_series(self._ram_hist, _hex_to_rgb("#c9822a"), 0.12)
            draw_series(self._cpu_hist, _hex_to_rgb("#3f8fd8"), 0.18)
        else:
            draw_series(self._ram_hist, _CACHED_RGB["accent"], 0.10)
            draw_series(self._cpu_hist, _CACHED_RGB["aqua"], 0.22)

        # Mini legend top-left
        cr.select_font_face(
            "CaskaydiaCove Nerd Font" if sky else "JetBrainsMono Nerd Font",
            cairo.FONT_SLANT_NORMAL,
            cairo.FONT_WEIGHT_BOLD,
        )
        cr.set_font_size(9.5 if sky else 9.0)
        if sky:
            cr.set_source_rgba(*_hex_to_rgb("#3f8fd8"), 0.95)
        else:
            cr.set_source_rgba(*_CACHED_RGB["aqua"], 0.90)
        cr.move_to(4, 11)
        cr.show_text("CPU")
        if sky:
            cr.set_source_rgba(*_hex_to_rgb("#c9822a"), 0.95)
        else:
            cr.set_source_rgba(*_CACHED_RGB["accent"], 0.90)
        cr.move_to(34 if sky else 30, 11)
        cr.show_text("RAM")
        return False


class CpuReader:
    def __init__(self):
        self._prev = None

    def read(self):
        try:
            parts = open("/proc/stat").readline().split()[1:]
            vals = [int(x) for x in parts[:8]]
            idle = vals[3] + vals[4]
            total = sum(vals)
            if self._prev is None:
                self._prev = (idle, total)
                return 0.0
            d_idle = idle - self._prev[0]
            d_tot = total - self._prev[1]
            self._prev = (idle, total)
            return max(0.0, min(100.0, (1.0 - d_idle / d_tot) * 100.0)) if d_tot > 0 else 0.0
        except OSError:
            return 0.0


class NetReader:
    def __init__(self):
        self._prev = None
        self._prev_t = 0.0

    def read(self):
        rx = tx = 0
        try:
            for line in open("/proc/net/dev"):
                if ":" not in line:
                    continue
                iface, data = line.split(":", 1)
                iface = iface.strip()
                if iface == "lo" or iface.startswith(("veth", "docker", "podman", "br-")):
                    continue
                cols = data.split()
                if len(cols) >= 9:
                    rx += int(cols[0])
                    tx += int(cols[8])
        except OSError:
            return 0.0, 0.0
        now = time.monotonic()
        if self._prev is None or now <= self._prev_t:
            self._prev = (rx, tx)
            self._prev_t = now
            return 0.0, 0.0
        dt = now - self._prev_t
        drx = max(0, rx - self._prev[0]) / dt
        dtx = max(0, tx - self._prev[1]) / dt
        self._prev = (rx, tx)
        self._prev_t = now
        return drx, dtx


def fmt_rate(bps):
    if bps >= 1024 * 1024:
        return f"{bps / (1024 * 1024):.1f} MB/s"
    if bps >= 1024:
        return f"{bps / 1024:.0f} KB/s"
    return f"{int(bps)} B/s"


def fmt_time(us):
    sec = max(0, int(us // 1_000_000))
    return f"{sec // 60}:{sec % 60:02d}"


_BROWSER_PREFIXES = (
    "firefox",
    "chromium",
    "chrome",
    "google-chrome",
    "brave",
    "zen",
    "vivaldi",
    "edge",
    "opera",
    "librewolf",
    "waterfox",
)
_MUSIC_APP_PREFIXES = (
    "spotify",
    "mpd",
    "rhythmbox",
    "strawberry",
    "elisa",
    "amberol",
    "audacious",
    "clementine",
    "cmus",
    "ncspot",
    "spotify_player",
)
_VARIANT_WORDS = (
    "dj",
    "remix",
    "koplo",
    "slowed",
    "sped up",
    "speed up",
    "nightcore",
    "live",
    "acoustic",
    "cover",
    "karaoke",
    "instrumental",
    "mashup",
    "8d",
)


def _is_browser_player(player_id):
    low = (player_id or "").lower()
    return any(low.startswith(p) for p in _BROWSER_PREFIXES)


def _player_tier(player_id):
    low = (player_id or "").lower()
    if any(low.startswith(p) for p in _MUSIC_APP_PREFIXES):
        return 2
    if _is_browser_player(low):
        return 0
    return 1


def _player_badge(player_id, url=""):
    low = (player_id or "").lower()
    u = (url or "").lower()
    if low.startswith("spotify"):
        return ("", "Spotify")
    if _is_browser_player(low):
        if "music.youtube.com" in u:
            return ("󰗃", "YT Music")
        if "youtube.com" in u or "youtu.be" in u:
            return ("", "YouTube")
        if "soundcloud.com" in u:
            return ("", "SoundCloud")
        if "twitch.tv" in u:
            return ("", "Twitch")
        if low.startswith(("firefox", "zen", "librewolf")):
            return ("󰈹", "Firefox")
        return ("", "Browser")
    if low.startswith("vlc"):
        return ("󰕼", "VLC")
    if low.startswith("mpv"):
        return ("󰐹", "mpv")
    base = low.split(".")[0].capitalize() or "Media"
    return ("󰎇", base[:10])


def _norm_tokens(text):
    return set(re.findall(r"[a-z0-9]+", (text or "").lower()))


def _strip_title_noise(text):
    s = (text or "").strip()
    s = re.sub(
        r"\s*[\(\[](?:official\s*(?:music\s*)?(?:video|audio|lyric(?:s)?(?:\s*video)?)|"
        r"lyric(?:s)?(?:\s*video)?|visualizer|mv|hd|4k|uhd|explicit|"
        r"remaster(?:ed)?(?:\s*\d{4})?|audio|video\s*clip|live\s*performance)[\)\]]",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(
        r"\s*[\(\[](?:feat\.?|ft\.?|featuring)\s+[^\)\]]+[\)\]]",
        "",
        s,
        flags=re.IGNORECASE,
    )
    s = re.sub(r"\s+(?:feat\.?|ft\.?|featuring)\s+.*$", "", s, flags=re.IGNORECASE)
    s = re.sub(r"\s*\|\s*.*$", "", s)
    s = re.sub(r"\s*-\s*(?:official.*|lyric.*|music video.*)$", "", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip(" -–—")


def _clean_track_text(artist, title, is_browser=False):
    raw_artist = (artist or "").strip()
    raw_title = (title or "").strip()

    clean_artist = re.sub(r"\s*-\s*Topic$", "", raw_artist, flags=re.IGNORECASE)
    clean_artist = re.sub(r"\s*(?:VEVO|Official)$", "", clean_artist, flags=re.IGNORECASE).strip()

    yt_artist = ""
    yt_title = ""
    if is_browser:
        m = re.match(r"^(.+?)\s+[-–—]\s+(.+)$", raw_title)
        if m:
            yt_artist = re.sub(r"\s*-\s*Topic$", "", m.group(1), flags=re.IGNORECASE).strip()
            yt_title = _strip_title_noise(m.group(2))

    clean_title = _strip_title_noise(yt_title or raw_title)
    if yt_artist and (not clean_artist or clean_artist.lower() in raw_title.lower() or "official" in raw_artist.lower() or len(clean_artist.split()) > 3):
        search_artist = yt_artist
    else:
        search_artist = clean_artist

    orig_hay = f"{raw_artist} {raw_title}".lower()
    want_variants = {v for v in _VARIANT_WORDS if re.search(rf"\b{re.escape(v)}\b", orig_hay)}
    return {
        "artist": search_artist,
        "title": clean_title or raw_title,
        "yt_artist": yt_artist,
        "yt_title": yt_title,
        "want_variants": want_variants,
    }


def parse_lrc(lrc_text):
    """Parse LRC text into sorted list of (timestamp_sec, line), supporting multi-timestamp and [offset:]."""
    out = []
    if not lrc_text:
        return out
    offset_sec = 0.0
    m_off = re.search(r"\[offset:\s*([+-]?\d+)\s*\]", lrc_text, re.IGNORECASE)
    if m_off:
        try:
            offset_sec = int(m_off.group(1)) / 1000.0
        except ValueError:
            offset_sec = 0.0

    ts_pat = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
    inline_pat = re.compile(r"<\d+:\d+(?:\.\d+)?>")
    for raw in lrc_text.splitlines():
        line = raw.strip()
        if not line:
            continue
        stamps = ts_pat.findall(line)
        if not stamps:
            continue
        text = inline_pat.sub("", ts_pat.sub("", line)).strip()
        for mins, secs in stamps:
            ts = max(0.0, int(mins) * 60.0 + float(secs) - offset_sec)
            out.append((ts, text))
    out.sort(key=lambda x: x[0])
    deduped = []
    for ts, txt in out:
        if deduped and abs(deduped[-1][0] - ts) < 0.015 and deduped[-1][1] == txt:
            continue
        deduped.append((ts, txt))
    return deduped


class _GeniusLyricsParser(HTMLParser):
    """Lightweight stdlib parser for Genius data-lyrics-container blocks."""

    _VOID_TAGS = {"br", "img", "hr", "meta", "link", "input", "wbr"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self._div_depth = 0
        self._skip_tags = []
        self._chunks = []

    def handle_starttag(self, tag, attrs):
        t = tag.lower()
        attr_map = dict(attrs)
        if self._skip_tags:
            if t not in self._VOID_TAGS:
                self._skip_tags.append(t)
            return
        if t in ("script", "style") or attr_map.get("data-exclude-from-selection") == "true":
            if t not in self._VOID_TAGS:
                self._skip_tags.append(t)
            return
        if t == "div":
            if self._div_depth > 0:
                self._div_depth += 1
            elif attr_map.get("data-lyrics-container") == "true":
                self._div_depth = 1
                if self._chunks and not self._chunks[-1].endswith("\n\n"):
                    self._chunks.append("\n\n")
        if self._div_depth > 0:
            if t == "br" or t in ("p", "li"):
                self._chunks.append("\n")

    def handle_endtag(self, tag):
        t = tag.lower()
        if self._skip_tags:
            if t in self._skip_tags:
                while self._skip_tags:
                    popped = self._skip_tags.pop()
                    if popped == t:
                        break
            return
        if self._div_depth > 0:
            if t == "div":
                self._div_depth -= 1
                if self._div_depth == 0:
                    self._chunks.append("\n\n")
            elif t in ("p", "li"):
                self._chunks.append("\n")

    def handle_data(self, data):
        if not self._skip_tags and self._div_depth > 0:
            self._chunks.append(data)

    def get_text(self):
        return "".join(self._chunks)


def _normalize_plain_lines(raw_text):
    """Normalize plain lyrics preserving single '' stanza separators and stripping [Section] tags."""
    if not raw_text:
        return []
    out = []
    for raw in raw_text.replace("\r\n", "\n").replace("\r", "\n").splitlines():
        ln = raw.strip()
        if re.match(r"^\[[^\]]+\]$", ln):
            ln = ""
        if not ln:
            if out and out[-1] != "":
                out.append("")
        else:
            out.append(ln)
    while out and out[-1] == "":
        out.pop()
    return out


def _estimate_plain_timeline(plain_lines, duration_sec):
    """Convert plain lyrics into weighted auto-scroll timestamps [(ts, line), ...]."""
    lines = list(plain_lines or [])
    while lines and not lines[0]:
        lines.pop(0)
    while lines and not lines[-1]:
        lines.pop()
    non_empty = sum(1 for ln in lines if ln)
    if non_empty == 0:
        return []

    dur = float(duration_sec or 0.0)
    if dur <= 15.0:
        dur = max(60.0, non_empty * 4.2)

    intro = min(18.0, max(5.0, dur * 0.075))
    outro = min(22.0, max(6.0, dur * 0.085))
    sing_span = max(10.0, dur - intro - outro)

    weights = []
    for ln in lines:
        if not ln:
            weights.append(2.6)
        else:
            w = 1.6 + 0.085 * min(90, len(ln)) + 0.25 * min(16, len(ln.split()))
            weights.append(w)
    total_w = max(1e-6, sum(weights))

    out = []
    cum = 0.0
    for ln, w in zip(lines, weights):
        ts = intro + (cum / total_w) * sing_span
        item_dur = (w / total_w) * sing_span
        if ln:
            out.append((round(ts, 2), ln))
        elif item_dur >= 3.0:
            out.append((round(ts, 2), ""))
        cum += w
    out.append((round(max(intro + 1.0, dur - outro), 2), ""))
    return out


def _http_read_json(url, headers=None, timeout=3.5):
    hdrs = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="ignore"))


def _http_read_text(url, headers=None, timeout=3.8):
    hdrs = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, headers=hdrs)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def _score_lrclib_candidate(cand, cleaned, duration_sec):
    if not isinstance(cand, dict):
        return -9999.0
    synced_raw = cand.get("syncedLyrics") or ""
    plain_raw = cand.get("plainLyrics") or ""
    parsed_synced = parse_lrc(synced_raw)
    non_empty_lines = sum(1 for _, ln in parsed_synced if ln)
    if non_empty_lines >= 3:
        score = 120.0
    elif plain_raw.strip():
        score = 20.0
    else:
        return -9999.0

    cand_dur = float(cand.get("duration") or 0.0)
    if duration_sec > 10.0 and cand_dur > 0.0:
        if cand_dur < 15.0:
            score -= 150.0
        else:
            diff = abs(cand_dur - duration_sec)
            if diff <= 2.0:
                score += 90.0
            elif diff <= 5.0:
                score += 65.0
            elif diff <= 10.0:
                score += 35.0
            elif diff <= 20.0:
                score += 5.0
            elif diff > 25.0:
                score -= 50.0

    cand_title = str(cand.get("trackName") or "")
    cand_artist = str(cand.get("artistName") or "")
    cand_hay = f"{cand_title} {cand_artist}".lower()
    for vw in _VARIANT_WORDS:
        if vw not in cleaned["want_variants"] and re.search(rf"\b{re.escape(vw)}\b", cand_hay):
            score -= 80.0
            break

    target_title_toks = _norm_tokens(cleaned["title"])
    cand_title_toks = _norm_tokens(_strip_title_noise(cand_title))
    if target_title_toks and cand_title_toks:
        overlap = len(target_title_toks & cand_title_toks) / len(target_title_toks | cand_title_toks)
        score += overlap * 60.0

    target_artist_toks = _norm_tokens(cleaned["artist"]) | _norm_tokens(cleaned["yt_artist"])
    cand_artist_toks = _norm_tokens(cand_artist)
    if target_artist_toks and cand_artist_toks:
        a_overlap = len(target_artist_toks & cand_artist_toks) / max(1, len(target_artist_toks))
        score += a_overlap * 45.0

    score += min(20.0, non_empty_lines * 0.4)
    return score


def _fetch_kugou_synced(cleaned, duration_sec):
    """Tier 2 synced LRC fallback from Kugou public search + download endpoints."""
    kw = f"{cleaned['artist']} {cleaned['title']}".strip() or cleaned["title"]
    if not kw:
        return []
    params = {"ver": 1, "man": "yes", "client": "pc", "keyword": kw}
    if duration_sec and duration_sec > 5.0:
        params["duration"] = int(round(duration_sec * 1000))
    try:
        res = _http_read_json("http://lyrics.kugou.com/search?" + urllib.parse.urlencode(params), timeout=3.2)
    except Exception:
        return []
    cands = res.get("candidates") if isinstance(res, dict) else None
    if not isinstance(cands, list) or not cands:
        return []

    target_title_toks = _norm_tokens(cleaned["title"])
    target_artist_toks = _norm_tokens(cleaned["artist"]) | _norm_tokens(cleaned["yt_artist"])
    scored = []
    for c in cands[:6]:
        if not isinstance(c, dict) or not c.get("id") or not c.get("accesskey"):
            continue
        song_nm = str(c.get("song") or "")
        singer_nm = str(c.get("singer") or "")
        cand_dur = float(c.get("duration") or 0.0) / 1000.0
        sc = 50.0
        if duration_sec > 10.0 and cand_dur > 0.0:
            if cand_dur < 15.0:
                sc -= 150.0
            else:
                diff = abs(cand_dur - duration_sec)
                if diff <= 2.0:
                    sc += 90.0
                elif diff <= 5.0:
                    sc += 65.0
                elif diff <= 10.0:
                    sc += 35.0
                elif diff <= 20.0:
                    sc += 5.0
                elif diff > 25.0:
                    sc -= 50.0
        cand_hay = f"{song_nm} {singer_nm}".lower()
        for vw in _VARIANT_WORDS:
            if vw not in cleaned["want_variants"] and re.search(rf"\b{re.escape(vw)}\b", cand_hay):
                sc -= 80.0
                break
        ct_toks = _norm_tokens(_strip_title_noise(song_nm))
        if target_title_toks and ct_toks:
            sc += (len(target_title_toks & ct_toks) / len(target_title_toks | ct_toks)) * 60.0
        ca_toks = _norm_tokens(singer_nm)
        if target_artist_toks and ca_toks:
            sc += (len(target_artist_toks & ca_toks) / max(1, len(target_artist_toks))) * 45.0
        if sc >= 80.0:
            scored.append((sc, c))

    scored.sort(key=lambda x: x[0], reverse=True)
    for _sc, c in scored[:2]:
        try:
            dl_url = "http://lyrics.kugou.com/download?" + urllib.parse.urlencode(
                {
                    "ver": 1,
                    "client": "pc",
                    "id": c["id"],
                    "accesskey": c["accesskey"],
                    "fmt": "lrc",
                    "charset": "utf8",
                }
            )
            dl = _http_read_json(dl_url, timeout=3.2)
            raw_b64 = dl.get("content") if isinstance(dl, dict) else ""
            if raw_b64:
                lrc_txt = base64.b64decode(raw_b64).decode("utf-8", errors="ignore")
                parsed = parse_lrc(lrc_txt)
                if sum(1 for _, ln in parsed if ln) >= 4:
                    return parsed
        except Exception:
            continue
    return []


def _fetch_genius_plain(cleaned):
    """Tier 3A plain lyrics fallback via Genius search + HTMLParser."""
    q = f"{cleaned['artist']} {cleaned['title']}".strip() or cleaned["title"]
    if not q:
        return []
    try:
        res = _http_read_json(
            "https://genius.com/api/search/multi?" + urllib.parse.urlencode({"per_page": 4, "q": q}),
            timeout=3.5,
        )
    except Exception:
        return []

    secs = ((res.get("response") or {}).get("sections") or []) if isinstance(res, dict) else []
    hits = [
        h.get("result")
        for sec in secs
        if isinstance(sec, dict) and sec.get("type") in ("top_hit", "song")
        for h in (sec.get("hits") or [])
        if isinstance(h, dict) and h.get("type") == "song" and isinstance(h.get("result"), dict)
    ]
    target_title_toks = _norm_tokens(cleaned["title"])
    target_artist_toks = _norm_tokens(cleaned["artist"]) | _norm_tokens(cleaned["yt_artist"])
    best_url = None
    best_sc = 0.0
    for r in hits[:5]:
        r_title = str(r.get("title") or "")
        r_artist = str(r.get("artist_names") or "")
        r_url = str(r.get("url") or "")
        if not r_url:
            continue
        t_toks = _norm_tokens(_strip_title_noise(r_title))
        if not target_title_toks or not t_toks:
            continue
        t_ov = len(target_title_toks & t_toks) / len(target_title_toks | t_toks)
        if t_ov < 0.45:
            continue
        sc = t_ov * 60.0
        a_toks = _norm_tokens(r_artist)
        if target_artist_toks and a_toks:
            sc += (len(target_artist_toks & a_toks) / max(1, len(target_artist_toks))) * 45.0
        hay = f"{r_title} {r_artist}".lower()
        for vw in _VARIANT_WORDS:
            if vw not in cleaned["want_variants"] and re.search(rf"\b{re.escape(vw)}\b", hay):
                sc -= 60.0
                break
        if sc > best_sc:
            best_sc = sc
            best_url = r_url

    if not best_url or best_sc < 35.0:
        return []
    try:
        html_txt = _http_read_text(best_url, timeout=3.8)
        parser = _GeniusLyricsParser()
        parser.feed(html_txt)
        parser.close()
        lines = _normalize_plain_lines(parser.get_text())
        if sum(1 for ln in lines if ln) >= 4:
            return lines
    except Exception:
        pass
    return []


def _fetch_lyrics_ovh_plain(cleaned):
    """Tier 3B plain lyrics fallback via api.lyrics.ovh."""
    art = (cleaned["artist"] or cleaned["yt_artist"]).strip()
    tit = (cleaned["title"] or cleaned["yt_title"]).strip()
    if not art or not tit:
        return []
    url = f"https://api.lyrics.ovh/v1/{urllib.parse.quote(art)}/{urllib.parse.quote(tit)}"
    try:
        data = _http_read_json(url, timeout=3.2)
        raw = data.get("lyrics") if isinstance(data, dict) else ""
        lines = _normalize_plain_lines(raw)
        if sum(1 for ln in lines if ln) >= 4:
            return lines
    except Exception:
        pass
    return []


def fetch_lyrics(artist, title, album="", duration_sec=0.0, is_browser=False, force_refresh=False):
    """Fetch lyrics via LRCLIB -> Kugou -> Genius/Lyrics.ovh with weighted prediction & v3 cache."""
    if not (title or "").strip():
        return {"version": 3, "synced": [], "plain": [], "estimated": False, "source": ""}
    dur_bucket = int(round(max(0.0, float(duration_sec or 0.0)) / 5.0) * 5)
    key_raw = f"v3|{artist.strip().lower()}|{title.strip().lower()}|{dur_bucket}"
    os.makedirs(LYRICS_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(LYRICS_CACHE_DIR, hashlib.sha1(key_raw.encode("utf-8")).hexdigest() + ".json")
    if not force_refresh and os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            if isinstance(cached, dict) and cached.get("version") == 3:
                has_data = bool(cached.get("synced") or cached.get("plain"))
                age = time.time() - float(cached.get("fetched_at", 0.0))
                if has_data or age < 600.0:
                    return cached
        except (OSError, json.JSONDecodeError, ValueError):
            pass

    def _query_lrclib(url):
        return _http_read_json(url, headers={"User-Agent": "ronan-shell/2.0"}, timeout=4.0)

    cleaned = _clean_track_text(artist, title, is_browser=is_browser)
    candidates = {}

    def _add_cand(item):
        if not isinstance(item, dict):
            return
        cid = item.get("id") or (item.get("artistName"), item.get("trackName"), item.get("duration"))
        candidates[cid] = item

    # Tier 1A: Exact LRCLIB lookup with duration & album
    get_params = {
        "artist_name": cleaned["artist"] or artist.strip(),
        "track_name": cleaned["title"] or title.strip(),
    }
    if (album or "").strip():
        get_params["album_name"] = album.strip()
    if duration_sec and duration_sec > 5.0:
        get_params["duration"] = int(round(duration_sec))
    exact_good = False
    try:
        data = _query_lrclib("https://lrclib.net/api/get?" + urllib.parse.urlencode(get_params))
        if isinstance(data, dict):
            _add_cand(data)
            sc = _score_lrclib_candidate(data, cleaned, duration_sec)
            cand_dur = float(data.get("duration") or 0.0)
            synced_cnt = sum(1 for _, ln in parse_lrc(data.get("syncedLyrics") or "") if ln)
            if synced_cnt >= 6 and sc >= 180.0 and (duration_sec <= 10.0 or abs(cand_dur - duration_sec) <= 6.0):
                exact_good = True
    except Exception:
        pass

    # Tier 1B: Ranked LRCLIB search fallback
    if not exact_good:
        search_queries = []
        q_main = f"{cleaned['artist']} {cleaned['title']}".strip()
        if q_main:
            search_queries.append(q_main)
        if cleaned["yt_artist"] and cleaned["yt_title"]:
            q_yt = f"{cleaned['yt_artist']} {cleaned['yt_title']}".strip()
            if q_yt and q_yt.lower() != q_main.lower():
                search_queries.append(q_yt)
        if cleaned["title"] and cleaned["title"].lower() != q_main.lower():
            search_queries.append(cleaned["title"])

        for idx, sq in enumerate(search_queries):
            if idx == len(search_queries) - 1 and any(
                _score_lrclib_candidate(c, cleaned, duration_sec) >= 160.0 for c in candidates.values()
            ):
                break
            try:
                items = _query_lrclib("https://lrclib.net/api/search?" + urllib.parse.urlencode({"q": sq}))
                if isinstance(items, list):
                    for it in items:
                        _add_cand(it)
            except Exception:
                pass

    best_cand = None
    best_score = -9999.0
    for c in candidates.values():
        sc = _score_lrclib_candidate(c, cleaned, duration_sec)
        if sc > best_score:
            best_score = sc
            best_cand = c

    synced_lines = []
    plain_lines = []
    source = ""
    estimated = False

    if best_cand is not None and best_score >= 40.0:
        s_cand = parse_lrc(best_cand.get("syncedLyrics") or "")
        if sum(1 for _, ln in s_cand if ln) >= 4:
            synced_lines = s_cand
            source = "LRCLIB"
        else:
            plain_lines = _normalize_plain_lines(best_cand.get("plainLyrics") or "")
            if plain_lines:
                source = "LRCLIB"

    # Tier 2: Kugou synced LRC fallback if no synced lyrics from LRCLIB
    if not synced_lines:
        kugou_synced = _fetch_kugou_synced(cleaned, duration_sec)
        if kugou_synced:
            synced_lines = kugou_synced
            source = "Kugou"

    # Tier 3: Plain lyrics fallback (LRCLIB plain -> Genius -> Lyrics.ovh) + Weighted Auto-Scroll Prediction
    if not synced_lines:
        if not plain_lines:
            g_lines = _fetch_genius_plain(cleaned)
            if g_lines:
                plain_lines = g_lines
                source = "Genius"
            else:
                o_lines = _fetch_lyrics_ovh_plain(cleaned)
                if o_lines:
                    plain_lines = o_lines
                    source = "Lyrics.ovh"
        if plain_lines:
            synced_lines = _estimate_plain_timeline(plain_lines, duration_sec)
            estimated = True

    result = {
        "version": 3,
        "fetched_at": time.time(),
        "synced": synced_lines,
        "plain": [ln for ln in plain_lines if ln],
        "estimated": estimated,
        "source": source,
    }
    try:
        with open(cache_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh)
    except OSError:
        pass
    return result


def read_gpu_pct():
    for p in sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
        try:
            return float(open(p).read().strip())
        except (OSError, ValueError):
            pass
    return 0.0


def read_ram_pct():
    try:
        mt = ma = 0
        for line in open("/proc/meminfo"):
            if line.startswith("MemTotal:"):
                mt = int(line.split()[1])
            elif line.startswith("MemAvailable:"):
                ma = int(line.split()[1])
        return ((mt - ma) * 100.0 / mt) if mt > 0 else 0.0
    except OSError:
        return 0.0


def read_temp_c():
    for target in ("coretemp", "k10temp", "zenpower", "amdgpu"):
        for p in glob.glob("/sys/class/hwmon/hwmon*/name"):
            try:
                if open(p).read().strip() == target:
                    return int(open(p.replace("/name", "/temp1_input")).read().strip()) // 1000
            except (OSError, ValueError):
                pass
    return 0


def read_bat_pct():
    for p in sorted(glob.glob("/sys/class/power_supply/BAT*/capacity")):
        try:
            return float(open(p).read().strip())
        except (OSError, ValueError):
            pass
    return 100.0


def read_uptime_short():
    try:
        s = int(float(open("/proc/uptime").read().split()[0]))
        h, m = divmod(s // 60, 60)
        return f"up {h}h {m}m" if h else f"up {m}m"
    except (OSError, ValueError):
        return ""


def get_local_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(0.1)
            s.connect(("1.1.1.1", 80))
            return s.getsockname()[0]
    except OSError:
        return "Offline"


class LeftDesktopWidgets(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("ronan-widget-clock")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-widget-clock")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 48)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, 24)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        self.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))

        self._net = NetReader()
        self._alive = True
        self._occluded = False
        self._last_day = -1
        self.connect("destroy", lambda *_: setattr(self, "_alive", False))

        outer = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        outer.set_valign(Gtk.Align.START)
        self.add(outer)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        col.set_size_request(254, -1)
        self.classic_col = col
        outer.pack_start(col, False, False, 0)

        self.jarvis_canvas = LeftJarvisCanvas()
        self.jarvis_canvas.set_no_show_all(True)
        outer.pack_start(self.jarvis_canvas, False, False, 0)

        # 1. Clock & Greeting Card
        self.clock_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.clock_card.get_style_context().add_class("w-clock-card")
        self.clock_card.connect_after("draw", _draw_hud_card_overlay)

        self.time_lbl = Gtk.Label(xalign=0)
        self.time_lbl.get_style_context().add_class("w-time")
        self.clock_card.pack_start(self.time_lbl, False, False, 0)

        self.date_lbl = Gtk.Label(xalign=0)
        self.date_lbl.get_style_context().add_class("w-date")
        self.clock_card.pack_start(self.date_lbl, False, False, 0)

        self.greet_lbl = Gtk.Label(xalign=0)
        self.greet_lbl.get_style_context().add_class("w-greet")
        self.clock_card.pack_start(self.greet_lbl, False, False, 2)

        kver = os.uname().release.split("-")[0]
        arch_lbl = Gtk.Label(xalign=0)
        arch_lbl.set_markup(_icon_text_markup("󰣇", f"Arch · {kver} · Niri"))
        arch_lbl.get_style_context().add_class("w-arch-line")
        self.clock_card.pack_start(arch_lbl, False, False, 0)
        col.pack_start(self.clock_card, False, False, 0)

        # 2. Mini Calendar Card
        self.cal_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.cal_card.get_style_context().add_class("w-glass-card")
        self.cal_card.get_style_context().add_class("w-cal-card")
        self.cal_card.connect_after("draw", _draw_hud_card_overlay)
        self.cal_hdr = Gtk.Label(label="CALENDAR", xalign=0)
        self.cal_hdr.get_style_context().add_class("w-card-hdr")
        self.cal_card.pack_start(self.cal_hdr, False, False, 0)

        self.cal_grid = Gtk.Grid()
        self.cal_grid.set_column_homogeneous(True)
        self.cal_grid.set_row_spacing(2)
        self.cal_grid.set_column_spacing(2)
        self.cal_card.pack_start(self.cal_grid, False, False, 0)
        col.pack_start(self.cal_card, False, False, 0)

        # 3. Storage & Live Network Card
        self.net_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.net_card.get_style_context().add_class("w-glass-card")
        self.net_card.get_style_context().add_class("w-net-card")
        self.net_card.connect_after("draw", _draw_hud_card_overlay)
        self.net_hdr = Gtk.Label(label="STORAGE & NETWORK", xalign=0)
        self.net_hdr.get_style_context().add_class("w-card-hdr")
        self.net_card.pack_start(self.net_hdr, False, False, 0)

        disk_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.disk_lbl = Gtk.Label(label="󰋊 /", xalign=0)
        self.disk_lbl.get_style_context().add_class("w-sub")
        self.disk_val = Gtk.Label(label="...", xalign=1)
        self.disk_val.get_style_context().add_class("w-val")
        disk_row.pack_start(self.disk_lbl, False, False, 0)
        disk_row.pack_end(self.disk_val, False, False, 0)
        self.net_card.pack_start(disk_row, False, False, 0)

        self.disk_bar = Gtk.ProgressBar()
        self.disk_bar.get_style_context().add_class("w-disk-bar")
        self.net_card.pack_start(self.disk_bar, False, False, 0)

        self.net_ssid_lbl = Gtk.Label(label="󰖩 ...", xalign=0)
        self.net_ssid_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.net_ssid_lbl.get_style_context().add_class("w-val")
        self.net_card.pack_start(self.net_ssid_lbl, False, False, 2)

        self.net_spd_lbl = Gtk.Label(label="↓ 0 KB/s   ↑ 0 KB/s", xalign=0)
        self.net_spd_lbl.get_style_context().add_class("w-sub")
        self.net_card.pack_start(self.net_spd_lbl, False, False, 0)
        col.pack_start(self.net_card, False, False, 0)

        # 4. Containers Status Card
        self.ctr_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.ctr_card.get_style_context().add_class("w-glass-card")
        self.ctr_card.get_style_context().add_class("w-ctr-card")
        self.ctr_card.connect_after("draw", _draw_hud_card_overlay)
        self.ctr_hdr = Gtk.Label(label="CONTAINERS", xalign=0)
        self.ctr_hdr.get_style_context().add_class("w-card-hdr")
        self.ctr_card.pack_start(self.ctr_hdr, False, False, 0)

        self.ctr_flow = Gtk.FlowBox()
        self.ctr_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.ctr_flow.set_max_children_per_line(3)
        self.ctr_flow.set_column_spacing(4)
        self.ctr_flow.set_row_spacing(4)
        self.ctr_card.pack_start(self.ctr_flow, False, False, 0)
        col.pack_start(self.ctr_card, False, False, 0)

        self.apply_config()

        self._tick_clock()
        self._tick_disk_net()
        self._tick_containers()
        GLib.timeout_add(1000, self._tick_clock)
        GLib.timeout_add(2500, self._tick_disk_net)
        GLib.timeout_add(15000, self._tick_containers)

    def apply_config(self):
        _refresh_widget_theme_cache()
        st = shell_config.load_settings()
        w = st["widgets"]
        bar = st["bar"]
        dock = st["dock"]
        bar_on = bool(bar.get("enabled", True))
        bar_pos = bar.get("position", "top")
        bar_sz = int(bar.get("size", 30) or 30)
        bar_h = max(26, min(52, bar_sz))
        bar_w = bar_h
        dock_on = bool(dock.get("enabled", True))
        dock_pos = dock.get("position", "bottom")
        dock_w = max(56, int(dock.get("icon_size", 30) or 30) + 38)

        top_m = (bar_h + 16) if (bar_on and bar_pos == "top") else 18
        left_m = (bar_w + 16) if (bar_on and bar_pos == "left") else 20
        if dock_on and dock_pos == "left":
            left_m += dock_w + 12
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, top_m)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, left_m)

        cyber = _is_cyber_hud()
        if cyber:
            self.classic_col.hide()
            self.jarvis_canvas.show()
            self.jarvis_canvas.update_state(
                show_clock=w.get("show_clock", True),
                show_cal=w.get("show_calendar", True),
                show_storage=w.get("show_storage", True),
                show_containers=w.get("show_containers", True),
            )
        else:
            self.jarvis_canvas.hide()
            self.classic_col.set_no_show_all(False)
            self.classic_col.show_all()
            self.clock_card.set_visible(w.get("show_clock", True))
            self.cal_card.set_visible(w.get("show_calendar", True))
            self.net_card.set_visible(w.get("show_storage", True))
            self.ctr_card.set_visible(w.get("show_containers", True))
        self._sync_hud_headers()
        self.queue_draw()
        self.resize(1, 1)

    def refresh_theme(self):
        _refresh_widget_theme_cache()
        self.apply_config()

    def set_occluded(self, occluded):
        occ = bool(occluded)
        if occ == self._occluded:
            return
        self._occluded = occ
        self.jarvis_canvas.update_state(occluded=occ)
        if not occ:
            self._tick_clock()
            self._tick_disk_net()

    def _sync_hud_headers(self):
        lt = time.localtime()
        mon = f"{calendar.month_name[lt.tm_mon].upper()} {lt.tm_year}"
        if _is_cyber_hud() or _is_vector_hud():
            self.cal_hdr.set_text(f"CAL.00 // {mon}")
            self.net_hdr.set_text("NET.02 // UPLINK")
            self.ctr_hdr.set_text("CTR.03 // NODES")
        elif _is_rpg():
            self.cal_hdr.set_text(mon)
            self.net_hdr.set_text("VAULT & NETWORK")
            self.ctr_hdr.set_text("GUILD SEALS")
        elif _is_sky_glass():
            self.cal_hdr.set_text(f"{calendar.month_name[lt.tm_mon]} {lt.tm_year}")
            self.net_hdr.set_text("Storage & Network")
            self.ctr_hdr.set_text("Containers")
        else:
            self.cal_hdr.set_text(mon)
            self.net_hdr.set_text("STORAGE & NETWORK")
            self.ctr_hdr.set_text("CONTAINERS")

    def _rebuild_calendar(self, year, month, today):
        if _is_sky_glass():
            mon = f"{calendar.month_name[month]} {year}"
        else:
            mon = f"{calendar.month_name[month].upper()} {year}"
        self.cal_hdr.set_text(f"CAL.00 // {mon}" if (_is_cyber_hud() or _is_vector_hud()) else mon)
        for c in self.cal_grid.get_children():
            self.cal_grid.remove(c)
        for idx, d in enumerate(("Su", "Mo", "Tu", "We", "Th", "Fr", "Sa")):
            lbl = Gtk.Label(label=d)
            lbl.get_style_context().add_class("w-cal-dow")
            self.cal_grid.attach(lbl, idx, 0, 1, 1)
        cal = calendar.Calendar(firstweekday=6)
        for r, week in enumerate(cal.monthdayscalendar(year, month), start=1):
            for c_idx, day in enumerate(week):
                lbl = Gtk.Label(label=str(day) if day else "")
                lbl.get_style_context().add_class("w-cal-today" if day == today else "w-cal-day")
                self.cal_grid.attach(lbl, c_idx, r, 1, 1)
        self.cal_grid.show_all()

    def _tick_clock(self):
        if not self._alive:
            return False
        if self._occluded:
            return True
        lt = time.localtime()
        self.time_lbl.set_text(time.strftime("%H:%M", lt))
        if _is_sky_glass():
            self.date_lbl.set_text(time.strftime("%a · %d %b %Y", lt))
        else:
            self.date_lbl.set_text(time.strftime("%a · %d %b %Y", lt).upper())
        hr = lt.tm_hour
        if 5 <= hr < 12:
            g = "Good Morning, Ronan"
        elif 12 <= hr < 17:
            g = "Good Afternoon, Ronan"
        elif 17 <= hr < 21:
            g = "Good Evening, Ronan"
        else:
            g = "Late Night, Ronan"
        self.greet_lbl.set_text(g)
        if lt.tm_mday != self._last_day:
            self._last_day = lt.tm_mday
            self._rebuild_calendar(lt.tm_year, lt.tm_mon, lt.tm_mday)
        if _is_cyber_hud():
            self.jarvis_canvas.update_state(lt=lt, greet=g, uptime=read_uptime_short())
        return True

    def _tick_disk_net(self):
        if not self._alive:
            return False
        if self._occluded:
            return True
        used_g = tot_g = pct = 0.0
        try:
            st = os.statvfs("/")
            tot = st.f_blocks * st.f_frsize
            used = (st.f_blocks - st.f_bavail) * st.f_frsize
            pct = used / tot if tot else 0.0
            used_g = used / (1024**3)
            tot_g = tot / (1024**3)
            self.disk_val.set_text(f"{used_g:.0f}/{tot_g:.0f}G ({int(pct * 100)}%)")
            self.disk_bar.set_fraction(min(1.0, max(0.0, pct)))
        except OSError:
            pass
        drx, dtx = self._net.read()
        self.net_spd_lbl.set_text(f"↓ {fmt_rate(drx)}   ↑ {fmt_rate(dtx)}")
        bat_p = read_bat_pct()
        bat_s = _read_bat_status()
        temp_c = read_temp_c()
        tcp_cnt = _count_tcp_listen()
        if _is_cyber_hud():
            self.jarvis_canvas.update_state(
                disk_used=used_g,
                disk_tot=tot_g,
                disk_pct=pct,
                bat_pct=bat_p,
                bat_st=bat_s,
                rx_bps=drx,
                tx_bps=dtx,
                temp_c=temp_c,
                tcp_cnt=tcp_cnt,
            )

        def worker():
            ssid = ronan_common.run_output("iwgetid", "-r") or "Network"
            ip = get_local_ip()
            def _apply():
                if not self._alive:
                    return False
                self.net_ssid_lbl.set_text(f"󰖩 {ssid} · {ip}")
                if _is_cyber_hud():
                    self.jarvis_canvas.update_state(ssid=ssid, ip=ip)
                return False
            GLib.idle_add(_apply)

        threading.Thread(target=worker, daemon=True).start()
        return True

    def _tick_containers(self):
        if not self._alive:
            return False

        def worker():
            items = []
            for db in ronan_common.list_distroboxes():
                items.append((db["name"], db["up"], db["icon"]))
            nix_out = ronan_common.run_output("machinectl", "show", "nixos", "--property=State")
            nix_up = "state=running" in nix_out.lower()
            if nix_out:
                items.append(("nixos", nix_up, ""))
            GLib.idle_add(self._apply_containers, items)

        threading.Thread(target=worker, daemon=True).start()
        return True

    def _apply_containers(self, items):
        if not self._alive:
            return False
        for c in self.ctr_flow.get_children():
            self.ctr_flow.remove(c)
        for name, up, ico in items:
            lbl = Gtk.Label()
            lbl.set_markup(_icon_text_markup(f"{'●' if up else '○'} {ico}", name))
            lbl.get_style_context().add_class("w-ctr-pill")
            if up:
                lbl.get_style_context().add_class("up")
            self.ctr_flow.add(lbl)
        self.ctr_flow.show_all()
        self.jarvis_canvas.update_state(containers=items)
        return False


class RightDesktopWidgets(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("ronan-widget-right")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-widget-right")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BOTTOM)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 48)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 24)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self._cpu = CpuReader()
        self._last_art_url = None
        self._last_track_key = None
        self._lyrics_data = {"version": 3, "synced": [], "plain": [], "estimated": False, "source": ""}
        self._media_pos_sec = 0.0
        self._media_pos_ts = time.monotonic()
        self._media_len_sec = 0.0
        self._lyric_offset_sec = 0.0
        self._media_playing = False
        self._players = []
        self._active_player_id = None
        self._pinned_player = None
        self._last_lyric_triplet = None
        self._last_player_bar_sig = None
        self._current_track_meta = None
        self._alive = True
        self._occluded = False
        self._pulse_on = True
        self.connect("destroy", self._on_destroy)

        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        col.set_size_request(344, -1)
        self.add(col)

        # 1. System Monitor Card (Classic) & Cyber Reactor Canvas (Cyber-HUD)
        self.jarvis_sys = JarvisTelemetryCanvas()
        self.jarvis_sys.set_halign(Gtk.Align.END)
        self.jarvis_sys.set_no_show_all(True)
        col.pack_start(self.jarvis_sys, False, False, 0)

        self.sys_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.sys_card.set_halign(Gtk.Align.END)
        self.sys_card.set_size_request(324, -1)
        self.sys_card.get_style_context().add_class("w-glass-card")
        self.sys_card.get_style_context().add_class("w-sys-card")
        self.sys_card.connect_after("draw", _draw_hud_card_overlay)

        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.sys_hdr = Gtk.Label(label="SYSTEM MONITOR", xalign=0)
        self.sys_hdr.get_style_context().add_class("w-card-hdr")
        hdr_row.pack_start(self.sys_hdr, True, True, 0)
        self.meta_lbl = Gtk.Label(label="...", xalign=1)
        self.meta_lbl.get_style_context().add_class("w-sub")
        hdr_row.pack_end(self.meta_lbl, False, False, 0)
        self.sys_card.pack_start(hdr_row, False, False, 0)

        rings = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        rings.set_homogeneous(True)
        t = _refresh_widget_theme_cache()
        if _is_sky_glass():
            self.g_cpu = CircularGauge("CPU", "#3f8fd8")
            self.g_gpu = CircularGauge("GPU", "#c9822a")
            self.g_ram = CircularGauge("RAM", "#c94b52")
            self.g_bat = CircularGauge("BAT", "#2e7d52")
        else:
            self.g_cpu = CircularGauge("CPU", t["aqua"])
            self.g_gpu = CircularGauge("GPU", t["secondary"])
            self.g_ram = CircularGauge("RAM", t["accent"])
            self.g_bat = CircularGauge("BAT", t["green"])
        for g in (self.g_cpu, self.g_gpu, self.g_ram, self.g_bat):
            rings.pack_start(g, True, True, 0)
        self.sys_card.pack_start(rings, False, False, 0)

        self.spark = SparklineGraph(height=48)
        self.sys_card.pack_start(self.spark, False, False, 0)
        col.pack_start(self.sys_card, False, False, 0)

        # 2. Upgraded Now Playing Card
        self.media_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.media_card.set_halign(Gtk.Align.END)
        self.media_card.get_style_context().add_class("w-glass-card")
        self.media_card.get_style_context().add_class("w-media-card")
        self.media_card.connect("draw", _draw_cyber_media_bg)
        self.media_card.connect_after("draw", _draw_hud_card_overlay)
        self.media_card.set_no_show_all(True)

        self.player_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.player_pills_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.player_bar.pack_start(self.player_pills_box, True, True, 0)
        self.media_card.pack_start(self.player_bar, False, False, 0)

        mtop = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.art_box = Gtk.Box()
        self.art_box.set_size_request(50, 50)
        self.art_box.pack_start(Gtk.Label(label="󰎇"), True, True, 0)
        mtop.pack_start(self.art_box, False, False, 0)

        meta_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        meta_box.set_valign(Gtk.Align.CENTER)
        self.track_lbl = Gtk.Label(label="Not Playing", xalign=0)
        self.track_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.track_lbl.set_max_width_chars(17)
        self.track_lbl.get_style_context().add_class("w-track")
        self.artist_lbl = Gtk.Label(label="", xalign=0)
        self.artist_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.artist_lbl.set_max_width_chars(17)
        self.artist_lbl.get_style_context().add_class("w-artist")
        meta_box.pack_start(self.track_lbl, False, False, 0)
        meta_box.pack_start(self.artist_lbl, False, False, 0)
        mtop.pack_start(meta_box, True, True, 0)

        ctrls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        ctrls.set_valign(Gtk.Align.CENTER)
        self.play_btn = None
        for ico, act in (("󰒮", "previous"), ("󰏤", "play-pause"), ("󰒭", "next"), ("󰒝", "shuffle"), ("󰑮", "loop")):
            b = Gtk.Button(label=ico)
            b.get_style_context().add_class("w-media-btn")
            b.connect("clicked", self._on_media_btn, act)
            ctrls.pack_start(b, False, False, 0)
            if act == "play-pause":
                self.play_btn = b
        mtop.pack_end(ctrls, False, False, 0)
        self.media_card.pack_start(mtop, False, False, 0)

        self.media_bar = Gtk.ProgressBar()
        self.media_bar.get_style_context().add_class("w-media-bar")
        self.media_card.pack_start(self.media_bar, False, False, 0)

        self.media_time = Gtk.Label(label="0:00 / 0:00", xalign=1)
        self.media_time.get_style_context().add_class("w-sub")
        self.media_card.pack_start(self.media_time, False, False, 0)

        self.visualizer = AudioVisualizer(bars=24, height=34)
        self.media_card.pack_start(self.visualizer, False, False, 0)

        self.lyrics_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.lyrics_box.get_style_context().add_class("w-lyrics-box")
        self.lyrics_box.set_no_show_all(True)

        lyr_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.lyr_meta_lbl = Gtk.Label(label="", xalign=0)
        self.lyr_meta_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.lyr_meta_lbl.get_style_context().add_class("w-lyric-meta")
        lyr_hdr.pack_start(self.lyr_meta_lbl, True, True, 0)

        lyr_ctrls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=3)
        for lbl_txt, tip, delta in (
            ("−", "Delay lyrics (-1.5s)", -1.5),
            ("+", "Advance lyrics (+1.5s)", 1.5),
        ):
            nb = Gtk.Button(label=lbl_txt)
            nb.set_tooltip_text(tip)
            nb.get_style_context().add_class("w-mini-btn")
            nb.connect("clicked", lambda *_, d=delta: self._nudge_lyrics(d))
            lyr_ctrls.pack_start(nb, False, False, 0)

        self.lyr_refresh_btn = Gtk.Button(label="󰑐")
        self.lyr_refresh_btn.set_tooltip_text("Refresh lyrics")
        self.lyr_refresh_btn.get_style_context().add_class("w-mini-btn")
        self.lyr_refresh_btn.connect("clicked", self._on_refresh_lyrics)
        lyr_ctrls.pack_start(self.lyr_refresh_btn, False, False, 0)
        lyr_hdr.pack_end(lyr_ctrls, False, False, 0)
        self.lyrics_box.pack_start(lyr_hdr, False, False, 0)

        self.lyr_prev = Gtk.Label(label="", xalign=0)
        self.lyr_prev.set_ellipsize(Pango.EllipsizeMode.END)
        self.lyr_prev.set_max_width_chars(34)
        self.lyr_prev.get_style_context().add_class("w-lyric-dim")
        self.lyr_cur = Gtk.Label(label="", xalign=0)
        self.lyr_cur.set_ellipsize(Pango.EllipsizeMode.END)
        self.lyr_cur.set_max_width_chars(34)
        self.lyr_cur.get_style_context().add_class("w-lyric-cur")
        self.lyr_next = Gtk.Label(label="", xalign=0)
        self.lyr_next.set_ellipsize(Pango.EllipsizeMode.END)
        self.lyr_next.set_max_width_chars(34)
        self.lyr_next.get_style_context().add_class("w-lyric-dim")
        for lbl in (self.lyr_prev, self.lyr_cur, self.lyr_next):
            self.lyrics_box.pack_start(lbl, False, False, 0)
        self.media_card.pack_start(self.lyrics_box, False, False, 0)

        col.pack_start(self.media_card, False, False, 0)

        # 3. Top Processes Card (Classic) & Cyber Bar Meter Wedge (Cyber-HUD)
        self.jarvis_proc = JarvisProcCanvas()
        self.jarvis_proc.set_halign(Gtk.Align.END)
        self.jarvis_proc.set_no_show_all(True)
        col.pack_start(self.jarvis_proc, False, False, 0)

        self.proc_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        self.proc_card.set_halign(Gtk.Align.END)
        self.proc_card.set_size_request(324, -1)
        self.proc_card.get_style_context().add_class("w-glass-card")
        self.proc_card.get_style_context().add_class("w-proc-card")
        self.proc_card.connect_after("draw", _draw_hud_card_overlay)
        self.proc_hdr = Gtk.Label(label="TOP PROCESSES", xalign=0)
        self.proc_hdr.get_style_context().add_class("w-card-hdr")
        self.proc_card.pack_start(self.proc_hdr, False, False, 0)

        self.proc_lbl = Gtk.Label(label="Loading...", xalign=0)
        self.proc_lbl.get_style_context().add_class("w-proc-row")
        self.proc_card.pack_start(self.proc_lbl, False, False, 0)
        col.pack_start(self.proc_card, False, False, 0)

        # 4. Quick Actions Strip
        self.act_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.act_card.set_halign(Gtk.Align.END)
        self.act_card.get_style_context().add_class("w-glass-card")
        self.act_card.get_style_context().add_class("w-action-bar")
        self.act_card.connect_after("draw", _draw_hud_card_overlay)
        self.act_card.set_homogeneous(True)
        self._act_children = []
        self._act_sig = None
        self._rebuild_actions(shell_config.load_settings()["widgets"].get("actions"))
        col.pack_start(self.act_card, False, False, 0)

        # 5. Compact Info Stack (Weather, Upcoming, Notes, Todo)
        self.extra_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.extra_box.set_halign(Gtk.Align.END)
        self.extra_box.set_size_request(324, -1)

        self.weather_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.weather_card.get_style_context().add_class("w-glass-card")
        self.weather_card.get_style_context().add_class("w-weather-card")
        self.weather_card.connect_after("draw", _draw_hud_card_overlay)
        self.weather_ico = Gtk.Label(label="󰖐")
        self.weather_ico.get_style_context().add_class("w-val")
        self.weather_ico.get_style_context().add_class("w-weather-ico")
        wcol = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.weather_temp = Gtk.Label(label="--°C", xalign=0)
        self.weather_temp.get_style_context().add_class("w-val")
        self.weather_desc = Gtk.Label(label="Fetching...", xalign=0)
        self.weather_desc.set_ellipsize(Pango.EllipsizeMode.END)
        self.weather_desc.get_style_context().add_class("w-sub")
        wcol.pack_start(self.weather_temp, False, False, 0)
        wcol.pack_start(self.weather_desc, False, False, 0)
        self.weather_card.pack_start(self.weather_ico, False, False, 0)
        self.weather_card.pack_start(wcol, True, True, 0)
        self.extra_box.pack_start(self.weather_card, False, False, 0)

        self.holiday_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.holiday_card.get_style_context().add_class("w-glass-card")
        self.holiday_card.get_style_context().add_class("w-holiday-card")
        self.holiday_card.connect_after("draw", _draw_hud_card_overlay)
        self.holiday_lbl = Gtk.Label(label="—", xalign=0)
        self.holiday_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        self.holiday_lbl.get_style_context().add_class("w-val")
        self.holiday_sub = Gtk.Label(label="", xalign=1)
        self.holiday_sub.get_style_context().add_class("w-sub")
        self.holiday_sub.get_style_context().add_class("w-holiday-sub")
        self.holiday_card.pack_start(self.holiday_lbl, True, True, 0)
        self.holiday_card.pack_end(self.holiday_sub, False, False, 0)
        self.extra_box.pack_start(self.holiday_card, False, False, 0)

        self.notes_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.notes_card.get_style_context().add_class("w-glass-card")
        self.notes_card.get_style_context().add_class("w-notes-card")
        self.notes_card.connect_after("draw", _draw_hud_card_overlay)
        nh = Gtk.Label(label="NOTES", xalign=0)
        nh.get_style_context().add_class("w-card-hdr")
        self.notes_card.pack_start(nh, False, False, 0)
        self.notes_lbl = Gtk.Label(label="", xalign=0)
        self.notes_lbl.set_line_wrap(True)
        self.notes_lbl.set_max_width_chars(40)
        self.notes_lbl.get_style_context().add_class("w-sub")
        self.notes_card.pack_start(self.notes_lbl, False, False, 0)
        self.extra_box.pack_start(self.notes_card, False, False, 0)

        self.todo_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        self.todo_card.get_style_context().add_class("w-glass-card")
        self.todo_card.get_style_context().add_class("w-todo-card")
        self.todo_card.connect_after("draw", _draw_hud_card_overlay)
        th = Gtk.Label(label="TODO", xalign=0)
        th.get_style_context().add_class("w-card-hdr")
        self.todo_card.pack_start(th, False, False, 0)
        self.todo_lbl = Gtk.Label(label="", xalign=0)
        self.todo_lbl.set_line_wrap(True)
        self.todo_lbl.set_max_width_chars(40)
        self.todo_lbl.get_style_context().add_class("w-sub")
        self.todo_card.pack_start(self.todo_lbl, False, False, 0)
        self.extra_box.pack_start(self.todo_card, False, False, 0)

        col.pack_start(self.extra_box, False, False, 0)

        self._wcfg = shell_config.load_settings()["widgets"]
        self.apply_config()

        self._tick_sys()
        self._tick_media()
        self._tick_procs()
        GLib.timeout_add(2500, self._tick_sys)
        GLib.timeout_add(1500, self._tick_media)
        GLib.timeout_add(4000, self._tick_procs)
        GLib.timeout_add(150, self._tick_lyrics_cursor)
        self._tick_weather()
        self._tick_holiday()
        GLib.timeout_add(60000, self._tick_weather)
        GLib.timeout_add(600000, self._tick_holiday)

    def apply_config(self):
        _refresh_widget_theme_cache()
        st = shell_config.load_settings()
        self._wcfg = st["widgets"]
        bar = st["bar"]
        dock = st["dock"]
        bar_on = bool(bar.get("enabled", True))
        bar_pos = bar.get("position", "top")
        bar_sz = int(bar.get("size", 30) or 30)
        bar_h = max(26, min(52, bar_sz))
        bar_w = bar_h
        dock_on = bool(dock.get("enabled", True))
        dock_pos = dock.get("position", "bottom")
        dock_w = max(56, int(dock.get("icon_size", 30) or 30) + 38)

        top_m = (bar_h + 16) if (bar_on and bar_pos == "top") else 18
        right_m = (bar_w + 16) if (bar_on and bar_pos == "right") else 20
        if dock_on and dock_pos == "right":
            right_m += dock_w + 12
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, top_m)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, right_m)

        cyber = _is_cyber_hud()
        m_ctx = self.media_card.get_style_context()
        a_ctx = self.act_card.get_style_context()
        if cyber:
            self.sys_card.hide()
            self.jarvis_sys.set_visible(self._wcfg.get("show_sysmon", True))
            self.proc_card.hide()
            self.jarvis_proc.set_visible(self._wcfg.get("show_processes", True))
            m_ctx.remove_class("w-glass-card")
            m_ctx.add_class("w-cyber-media")
            self.media_card.set_size_request(328, -1)
            a_ctx.remove_class("w-glass-card")
            a_ctx.add_class("w-cyber-actions-bare")
            self.act_card.set_size_request(276, -1)
        else:
            self.jarvis_sys.hide()
            self.sys_card.set_visible(self._wcfg.get("show_sysmon", True))
            self.jarvis_proc.hide()
            self.proc_card.set_visible(self._wcfg.get("show_processes", True))
            m_ctx.remove_class("w-cyber-media")
            m_ctx.add_class("w-glass-card")
            self.media_card.set_size_request(324, -1)
            a_ctx.remove_class("w-cyber-actions-bare")
            a_ctx.add_class("w-glass-card")
            self.act_card.set_size_request(324, -1)

        self.act_card.set_visible(self._wcfg.get("show_actions", True))
        self._rebuild_actions(self._wcfg.get("actions"))
        self._apply_extra_config(self._wcfg)
        if not self._wcfg.get("show_media", True):
            self.visualizer.set_active(False)
            self.media_card.hide()
        else:
            if not self._wcfg.get("show_visualizer", True):
                self.visualizer.set_active(False)
                self.visualizer.hide()
            else:
                self.visualizer.set_active(self._media_playing and not self._occluded)
                self.visualizer.show()
            if not self._wcfg.get("show_lyrics", True):
                self.lyrics_box.hide()
        self._sync_hud_headers()
        self.queue_draw()
        self.resize(1, 1)

    def _sync_hud_headers(self):
        if _is_cyber_hud() or _is_vector_hud():
            dot = "●" if self._pulse_on else "○"
            self.sys_hdr.set_text(f"SYS.01 // TELEMETRY {dot}")
            self.proc_hdr.set_text("PROC.04 // TASKS")
        elif _is_rpg():
            self.sys_hdr.set_text("SCRYING MIRROR")
            self.proc_hdr.set_text("GUILD LEDGER")
        elif _is_sky_glass():
            self.sys_hdr.set_text("System")
            self.proc_hdr.set_text("Processes")
        else:
            self.sys_hdr.set_text("SYSTEM MONITOR")
            self.proc_hdr.set_text("TOP PROCESSES")

    def refresh_theme(self):
        t = _refresh_widget_theme_cache()
        if _is_sky_glass():
            self.g_cpu.set_color_hex("#3f8fd8")
            self.g_gpu.set_color_hex("#c9822a")
            self.g_ram.set_color_hex("#c94b52")
            self.g_bat.set_color_hex("#2e7d52")
        else:
            self.g_cpu.set_color_hex(t["aqua"])
            self.g_gpu.set_color_hex(t["secondary"])
            self.g_ram.set_color_hex(t["accent"])
            self.g_bat.set_color_hex(t["green"])
        self.apply_config()
        self.spark.queue_draw()
        for g in (self.g_cpu, self.g_gpu, self.g_ram, self.g_bat):
            g.queue_draw()
        self.jarvis_sys.queue_draw()
        self.jarvis_proc.queue_draw()
        self.visualizer.queue_draw()
        self.queue_draw()

    def set_occluded(self, occluded):
        occ = bool(occluded)
        if occ == self._occluded:
            return
        self._occluded = occ
        if hasattr(self.track_lbl, "set_paused"):
            self.track_lbl.set_paused(occ)
        if hasattr(self.artist_lbl, "set_paused"):
            self.artist_lbl.set_paused(occ)
        if occ:
            self.visualizer.set_active(False)
        else:
            show_vis = self._wcfg.get("show_visualizer", True)
            self.visualizer.set_active(self._media_playing and show_vis)
            self._tick_sys()
            self._tick_media()
            self._tick_procs()

    def _on_destroy(self, *_args):
        self._alive = False
        if hasattr(self, "visualizer"):
            self.visualizer.stop()

    def _on_media_btn(self, _btn, action):
        if action == "shuffle":
            cmd = ["playerctl", "-p", self._active_player_id, "shuffle", "Toggle"] if self._active_player_id else ["playerctl", "--all-players", "shuffle", "Toggle"]
        elif action == "loop":
            cmd = ["playerctl", "-p", self._active_player_id, "loop", "Playlist"] if self._active_player_id else ["playerctl", "--all-players", "loop", "Playlist"]
        else:
            cmd = (
                ["playerctl", "-p", self._active_player_id, action]
                if self._active_player_id
                else ["playerctl", "--all-players", action]
            )
        ronan_common.launch_detached(cmd)
        GLib.timeout_add(250, lambda: (self._tick_media(), False)[1])

    def _on_refresh_lyrics(self, _btn):
        if not self._current_track_meta or not self._last_track_key:
            return
        meta = self._current_track_meta
        tkey = self._last_track_key
        self._lyric_offset_sec = 0.0
        self._last_lyric_triplet = None
        self.lyr_meta_lbl.set_text("Refreshing...")
        threading.Thread(
            target=lambda m=meta, k=tkey: GLib.idle_add(
                self._set_lyrics, k, fetch_lyrics(*m, force_refresh=True)
            ),
            daemon=True,
        ).start()

    def _nudge_lyrics(self, delta):
        self._lyric_offset_sec = max(-30.0, min(30.0, round(self._lyric_offset_sec + delta, 1)))
        self._update_lyric_meta_label()
        self._last_lyric_triplet = None
        self._tick_lyrics_cursor()

    def _update_lyric_meta_label(self):
        src = self._lyrics_data.get("source") or ""
        est = bool(self._lyrics_data.get("estimated"))
        mode = "~Predicted" if est else "Synced"
        txt = f"{src} · {mode}" if src else mode
        if abs(self._lyric_offset_sec) >= 0.05:
            txt += f" ({self._lyric_offset_sec:+.1f}s)"
        self.lyr_meta_lbl.set_text(txt)
        ctx = self.lyr_meta_lbl.get_style_context()
        if est:
            ctx.add_class("est")
        else:
            ctx.remove_class("est")

    def _set_pinned_player(self, player_id):
        self._pinned_player = player_id
        self._last_player_bar_sig = None
        if self._players:
            self._apply_media(self._players)
        else:
            self._tick_media()

    def _select_player(self, players):
        if not players:
            return None
        if self._pinned_player:
            for p in players:
                if p["id"] == self._pinned_player:
                    return p
            self._pinned_player = None
        return max(
            players,
            key=lambda p: (
                p["status"] == "Playing",
                bool(p["title"]),
                _player_tier(p["id"]),
                p["id"] == self._active_player_id,
            ),
        )

    def _update_player_bar(self):
        sig = (
            tuple((p["id"], p.get("url", "")) for p in self._players),
            self._active_player_id,
            self._pinned_player,
        )
        if sig == self._last_player_bar_sig:
            return
        self._last_player_bar_sig = sig
        for c in self.player_pills_box.get_children():
            self.player_pills_box.remove(c)

        if len(self._players) >= 2:
            auto_btn = Gtk.Button(label="Auto")
            auto_btn.set_tooltip_text("Auto-select active music player")
            auto_ctx = auto_btn.get_style_context()
            auto_ctx.add_class("w-player-pill")
            if self._pinned_player is None:
                auto_ctx.add_class("active")
            auto_btn.connect("clicked", lambda *_: self._set_pinned_player(None))
            self.player_pills_box.pack_start(auto_btn, False, False, 0)

            for p in self._players:
                pid = p["id"]
                ico, lbl = _player_badge(pid, p.get("url", ""))
                b = _icon_button(ico, lbl)
                ctx = b.get_style_context()
                ctx.add_class("w-player-pill")
                if self._pinned_player == pid:
                    ctx.add_class("pinned")
                    b.set_tooltip_text(f"Locked to {lbl} (click to return to Auto)")
                elif self._pinned_player is None and pid == self._active_player_id:
                    ctx.add_class("active")
                    b.set_tooltip_text(f"Active: {lbl} (click to lock)")
                else:
                    b.set_tooltip_text(f"Switch & lock to {lbl}")
                b.connect("clicked", lambda *_, target=pid: self._set_pinned_player(None if self._pinned_player == target else target))
                self.player_pills_box.pack_start(b, False, False, 0)
        elif len(self._players) == 1:
            p = self._players[0]
            ico, lbl = _player_badge(p["id"], p.get("url", ""))
            b = _icon_button(ico, lbl)
            b.set_tooltip_text(f"Active media source: {lbl}")
            b.get_style_context().add_class("w-player-pill")
            b.get_style_context().add_class("active")
            self.player_pills_box.pack_start(b, False, False, 0)

        self.player_pills_box.show_all()

    ACTIONS = {
        "terminal": ("󰆍", "Terminal", "launch", ["kitty"]),
        "screenshot": ("󰄀", "Screenshot", "launch", ["niri", "msg", "action", "screenshot"]),
        "lock": ("󰌾", "Lock Screen", "launch", ["lockscreen.sh"]),
        "suspend": ("󰤄", "Suspend", "launch", ["systemctl", "suspend"]),
        "dnd": ("󰂛", "Do Not Disturb", "dnd", []),
        "settings": ("󰒓", "Ronan Settings", "launch", ["ronan-settings.py"]),
        "theme": ("󰸉", "Next Theme", "theme", []),
        "media": ("󰐊", "Play / Pause", "media", ["play-pause"]),
        "wifi": ("󰖩", "Wi-Fi", "popup", ["wifi-popup"]),
        "quick": ("󰒲", "Quick Settings", "popup", ["quick-settings"]),
        "center": ("󰃭", "Calendar & Center", "popup", ["center"]),
    }

    def _action_visible_list(self, actions):
        if not isinstance(actions, list) or not actions:
            return ["terminal", "screenshot", "lock", "suspend"]
        return [a for a in actions if a in self.ACTIONS][:8]

    def _rebuild_actions(self, actions=None):
        acts = self._action_visible_list(actions)
        sig = tuple(acts)
        if sig == self._act_sig:
            return
        self._act_sig = sig
        for c in list(self._act_children):
            self.act_card.remove(c)
        self._act_children = []
        for key in acts:
            ico, tip, kind, payload = self.ACTIONS[key]
            b = Gtk.Button(label=ico)
            b.set_tooltip_text(tip)
            b.get_style_context().add_class("w-action-btn")
            if key == "dnd":
                b.get_style_context().add_class("w-dnd-btn")
                b.set_label("󰂛" if self._dnd_on() else "󰂚")
            b.connect("clicked", lambda _btn, k=key: self._run_action(k))
            self.act_card.pack_start(b, True, True, 0)
            self._act_children.append(b)
        self.act_card.show_all()

    @staticmethod
    def _dnd_path():
        return os.path.join(ronan_common.RUNTIME_DIR, "dnd.state")

    def _dnd_on(self):
        try:
            return open(self._dnd_path(), "r", encoding="utf-8").read().strip() in ("1", "true", "on")
        except OSError:
            return False

    def _toggle_dnd(self):
        on = not self._dnd_on()
        try:
            os.makedirs(ronan_common.RUNTIME_DIR, exist_ok=True)
            with open(self._dnd_path(), "w", encoding="utf-8") as fh:
                fh.write("1\n" if on else "0\n")
        except OSError:
            pass
        if not ronan_common.send_daemon_cmd("notify-dnd"):
            pidf = os.path.join(ronan_common.RUNTIME_DIR, "notify.pid")
            try:
                os.kill(int(open(pidf).read().strip()), signal.SIGUSR1)
            except Exception:
                pass
        self._act_sig = None
        self._rebuild_actions(self._wcfg.get("actions"))

    def _run_action(self, key):
        ico, tip, kind, payload = self.ACTIONS[key]
        if kind == "dnd":
            self._toggle_dnd()
            return
        if kind == "theme":
            ronan_common.launch_detached(
                ["/usr/bin/python3", os.path.join(SCRIPTS_DIR, "theme-switch.py"), "--next", "--no-wallpaper"]
            )
            return
        if kind == "media":
            self._on_media_btn(None, payload[0])
            return
        if kind == "popup":
            ctl = os.path.join(SCRIPTS_DIR, "ronan-ctl")
            if os.path.isfile(ctl):
                ronan_common.launch_detached([ctl, "toggle", payload[0]])
            return
        cmd = list(payload)
        if cmd and cmd[0] in ("lockscreen.sh", "ronan-settings.py"):
            cmd[0] = os.path.join(SCRIPTS_DIR, cmd[0])
            if cmd[0].endswith(".py"):
                cmd = ["/usr/bin/python3"] + cmd
        ronan_common.launch_detached(cmd)

    def _apply_extra_config(self, w):
        layout = w.get("layout", "balanced")
        show_weather = w.get("show_weather", True)
        show_holiday = w.get("show_holiday", True)
        show_notes = w.get("show_notes", True)
        show_todo = w.get("show_todo", True)
        if layout == "compact":
            show_weather = False
        elif layout == "full":
            show_weather = show_holiday = show_notes = show_todo = True
        self.weather_card.set_visible(show_weather)
        self.holiday_card.set_visible(show_holiday)
        notes = (w.get("notes") or "").strip()
        self.notes_card.set_visible(show_notes and bool(notes))
        if notes:
            self.notes_lbl.set_text(notes)
        todos = [t for t in (w.get("todos") or []) if str(t).strip()]
        self.todo_card.set_visible(show_todo and bool(todos))
        if todos:
            lines = []
            for item in todos[:6]:
                s2 = str(item).strip()
                done = s2.startswith("[x]") or s2.startswith("[X]")
                txt = s2[3:].strip() if s2[:3].lower() in ("[x]", "[ ]") else s2
                lines.append(("☑ " if done else "☐ ") + txt)
            self.todo_lbl.set_text("\n".join(lines))
        self.extra_box.set_visible(
            show_weather or show_holiday or (show_notes and bool(notes)) or (show_todo and bool(todos))
        )

    def _tick_weather(self):
        if not self._alive:
            return False
        data = _load_weather()
        if not data:
            return True
        temp = data.get("temp_c", "--")
        desc = data.get("desc", "")
        loc = data.get("location", "")
        self.weather_ico.set_text(_weather_icon(data.get("code", "")))
        self.weather_temp.set_text(f"{temp}°C")
        self.weather_desc.set_text(f"{desc} · {loc}" if loc else desc)
        return True

    def _tick_holiday(self):
        if not self._alive:
            return False
        nxt = _next_holiday()
        if not nxt:
            self.holiday_lbl.set_text("—")
            self.holiday_sub.set_text("")
            return True
        name, days = nxt
        self.holiday_lbl.set_text(name)
        self.holiday_sub.set_text("Today" if days == 0 else f"in {days}d")
        return True

    def _tick_sys(self):
        if not self._alive:
            return False
        if self._occluded:
            return True
        cpu = self._cpu.read()
        gpu = read_gpu_pct()
        ram = read_ram_pct()
        bat = read_bat_pct()
        temp = read_temp_c()
        uptime = read_uptime_short()
        self.g_cpu.set_value(cpu)
        self.g_gpu.set_value(gpu)
        self.g_ram.set_value(ram)
        self.g_bat.set_value(bat)
        self.spark.push(cpu, ram)
        self.meta_lbl.set_text(f"󰔏 {temp}°C · {uptime}")
        self._pulse_on = not self._pulse_on
        if _is_cyber_hud():
            self._sync_hud_headers()
            self.jarvis_sys.push_stats(cpu, gpu, ram, bat, temp, uptime, self._pulse_on)
        return True

    def _tick_procs(self):
        if not self._alive:
            return False
        if self._occluded:
            return True

        def worker():
            out = ronan_common.run_output("ps", "-eo", "comm,%cpu,%mem", "--sort=-%cpu")
            lines = []
            parsed = []
            for raw in out.splitlines()[1:]:
                parts = raw.split()
                if len(parts) >= 3:
                    if parts[0] == "ps":
                        continue
                    name = parts[0][:15]
                    lines.append(f"{name:<15} {parts[1]:>5}% CPU  {parts[2]:>4}% MEM")
                    try:
                        parsed.append((name, float(parts[1]), float(parts[2])))
                    except ValueError:
                        pass
                    if len(lines) >= 4:
                        break
            text = "\n".join(lines) if lines else "No active processes"
            def _apply():
                if not self._alive:
                    return False
                if _is_sky_glass() and parsed:
                    rows = []
                    for name, cpu_f, mem_f in parsed[:4]:
                        rows.append(f"{name[:12]:<12} {cpu_f:>5.1f}%  {mem_f:>4.1f}% mem")
                    self.proc_lbl.set_text("\n".join(rows))
                else:
                    self.proc_lbl.set_text(text)
                self.jarvis_proc.set_procs(parsed)
                return False
            GLib.idle_add(_apply)

        threading.Thread(target=worker, daemon=True).start()
        return True

    def _tick_media(self):
        if not self._alive or not shutil.which("playerctl"):
            return False
        if self._occluded:
            return True

        def worker():
            raw = ronan_common.run_output(
                "playerctl",
                "--all-players",
                "metadata",
                "--format",
                '{{playerInstance}}\t{{status}}\t{{default(position, 0)}}\t{{default(artist, "")}}\t{{default(title, "")}}\t{{default(xesam:album, "")}}\t{{default(mpris:artUrl, "")}}\t{{default(mpris:length, 0)}}\t{{default(xesam:url, "")}}',
            )
            players = []
            for line in (raw or "").splitlines():
                if not line.strip():
                    continue
                parts = (line.split("\t") + ["", "", "0", "", "", "", "", "0", ""])[:9]
                pid, status, pos_us_s, artist, title, album, art_url, length_us_s, url = [
                    p.strip() for p in parts
                ]
                if not pid:
                    continue
                try:
                    pos_sec = max(0.0, float(pos_us_s or 0) / 1_000_000.0)
                except ValueError:
                    pos_sec = 0.0
                try:
                    len_us = float(length_us_s or 0)
                except ValueError:
                    len_us = 0.0
                players.append(
                    {
                        "id": pid,
                        "status": status,
                        "pos_sec": pos_sec,
                        "artist": artist,
                        "title": title,
                        "album": album,
                        "art_url": art_url,
                        "len_us": len_us,
                        "url": url,
                    }
                )
            GLib.idle_add(self._apply_media, players)

        threading.Thread(target=worker, daemon=True).start()
        return True

    def _apply_media(self, players):
        if not self._alive:
            return False
        self._players = list(players or [])
        sel = self._select_player(self._players)
        if not sel or not self._wcfg.get("show_media", True):
            self._active_player_id = None
            self._media_playing = False
            self._media_len_sec = 0.0
            self._current_track_meta = None
            self._last_lyric_triplet = None
            self.visualizer.set_active(False)
            self.lyrics_box.hide()
            self.media_card.hide()
            return False

        pid = sel["id"]
        self._active_player_id = pid
        artist = sel["artist"]
        title = sel["title"]
        album = sel["album"]
        art_url = sel["art_url"]
        len_us = sel["len_us"]
        pos_sec = sel["pos_sec"]
        is_browser = _is_browser_player(pid)

        cleaned = _clean_track_text(artist, title, is_browser=is_browser)
        disp_title = cleaned["yt_title"] if (is_browser and cleaned["yt_title"]) else (title or "Media")
        disp_artist = cleaned["artist"] if (is_browser and cleaned["yt_artist"]) else (artist or "Unknown")
        self.track_lbl.set_text(disp_title or "Media")
        self.artist_lbl.set_text(disp_artist or "Unknown")

        self._media_playing = sel["status"] == "Playing"
        show_vis = self._wcfg.get("show_visualizer", True)
        self.visualizer.set_active(self._media_playing and show_vis and not self._occluded)
        self.visualizer.set_visible(show_vis)
        if self.play_btn is not None:
            self.play_btn.set_label("󰏤" if self._media_playing else "󰐊")
        if art_url != self._last_art_url:
            self._last_art_url = art_url
            self._load_art(art_url)

        self._media_pos_sec = pos_sec
        self._media_pos_ts = time.monotonic()
        self._media_len_sec = max(0.0, len_us / 1_000_000.0)
        pos_us = pos_sec * 1_000_000.0
        if len_us > 0:
            self.media_bar.set_fraction(min(1.0, max(0.0, pos_us / len_us)))
            self.media_time.set_text(f"{fmt_time(pos_us)} / {fmt_time(len_us)}")
        else:
            self.media_bar.set_fraction(0.0)
            self.media_time.set_text(fmt_time(pos_us))

        dur_sec = self._media_len_sec
        tkey = (pid, artist, title, int(round(dur_sec)))
        meta = (artist, title, album, dur_sec, is_browser)
        self._current_track_meta = meta
        if tkey != self._last_track_key:
            self._last_track_key = tkey
            self._lyrics_data = {"version": 3, "synced": [], "plain": [], "estimated": False, "source": ""}
            self._lyric_offset_sec = 0.0
            self._last_lyric_triplet = None
            self.lyrics_box.hide()
            if title:
                threading.Thread(
                    target=lambda m=meta, k=tkey: GLib.idle_add(self._set_lyrics, k, fetch_lyrics(*m)),
                    daemon=True,
                ).start()

        self._update_player_bar()
        self.media_card.set_no_show_all(False)
        self.media_card.show_all()
        if not show_vis:
            self.visualizer.hide()
        show_lyr = self._wcfg.get("show_lyrics", True)
        if not show_lyr or (not self._lyrics_data.get("synced") and not self._lyrics_data.get("plain")):
            self.lyrics_box.hide()
        else:
            self._update_lyric_meta_label()
            self.lyrics_box.set_no_show_all(False)
            self.lyrics_box.show_all()
            self._tick_lyrics_cursor()
        return False

    def _set_lyrics(self, track_key, data):
        if not self._alive or track_key != self._last_track_key:
            return False
        self._lyrics_data = (
            data
            if isinstance(data, dict)
            else {"version": 3, "synced": [], "plain": [], "estimated": False, "source": ""}
        )
        self._last_lyric_triplet = None
        if self._wcfg.get("show_lyrics", True) and (self._lyrics_data.get("synced") or self._lyrics_data.get("plain")):
            self._update_lyric_meta_label()
            self.lyrics_box.set_no_show_all(False)
            self.lyrics_box.show_all()
            self._tick_lyrics_cursor()
        else:
            self.lyrics_box.hide()
        return False

    def _tick_lyrics_cursor(self):
        if not self._alive:
            return False
        if self._occluded:
            return True
        synced = self._lyrics_data.get("synced") or []
        plain = self._lyrics_data.get("plain") or []
        if not synced and not plain:
            return True
        if synced:
            cur_pos = self._media_pos_sec + (
                (time.monotonic() - self._media_pos_ts) if self._media_playing else 0.0
            )
            if self._media_len_sec > 0.0:
                cur_pos = min(self._media_len_sec, max(0.0, cur_pos))
            else:
                cur_pos = max(0.0, cur_pos)
            lookup_pos = cur_pos + 0.15 + self._lyric_offset_sec

            if lookup_pos < synced[0][0] - 0.5:
                prev_t = ""
                cur_t = "♪ · · ·"
                next_t = next((ln for _, ln in synced if ln), "")
            else:
                idx = 0
                for i, (ts, _ln) in enumerate(synced):
                    if ts <= lookup_pos:
                        idx = i
                    else:
                        break
                raw_cur = synced[idx][1]
                prev_t = next((synced[j][1] for j in range(idx - 1, -1, -1) if synced[j][1]), "")
                next_t = next((synced[j][1] for j in range(idx + 1, len(synced)) if synced[j][1]), "")
                cur_t = raw_cur if raw_cur else "♪ · · ·"
        else:
            prev_t = ""
            cur_t = plain[0] if len(plain) > 0 else ""
            next_t = plain[1] if len(plain) > 1 else ""

        triplet = (prev_t, cur_t, next_t)
        if triplet != self._last_lyric_triplet:
            self._last_lyric_triplet = triplet
            self.lyr_prev.set_text(prev_t)
            self.lyr_cur.set_text(cur_t)
            self.lyr_next.set_text(next_t)
        return True

    def _set_art(self, path):
        if not self._alive:
            return False
        pix = ronan_common.rounded_pixbuf(path, 50, 50, radius=3 if _is_rpg() else (14 if _is_sky_glass() else 12))
        if pix is None:
            return False
        for c in self.art_box.get_children():
            self.art_box.remove(c)
        self.art_box.pack_start(Gtk.Image.new_from_pixbuf(pix), True, True, 0)
        self.art_box.show_all()
        return False

    def _load_art(self, art_url):
        if not art_url:
            return
        if art_url.startswith("file://"):
            p = urllib.parse.unquote(urllib.parse.urlparse(art_url).path)
            if os.path.isfile(p):
                self._set_art(p)
            return
        if art_url.startswith(("http://", "https://")):
            os.makedirs(ART_CACHE_DIR, exist_ok=True)
            ext = os.path.splitext(urllib.parse.urlparse(art_url).path)[1] or ".img"
            cache_file = os.path.join(ART_CACHE_DIR, hashlib.sha1(art_url.encode()).hexdigest() + ext)
            if os.path.isfile(cache_file):
                self._set_art(cache_file)
                return

            def dl():
                try:
                    req = urllib.request.Request(art_url, headers={"User-Agent": "ronan-shell/2.0"})
                    with urllib.request.urlopen(req, timeout=3.0) as resp:
                        data = resp.read()
                    with open(cache_file, "wb") as fh:
                        fh.write(data)
                    GLib.idle_add(self._set_art, cache_file)
                except (OSError, urllib.error.URLError):
                    pass

            threading.Thread(target=dl, daemon=True).start()


def main():
    ronan_common.ensure_dirs()
    with open(os.path.join(ronan_common.RUNTIME_DIR, "widgets.pid"), "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    provider = ronan_common.load_themed_css(CSS)
    left_win = LeftDesktopWidgets()
    right_win = RightDesktopWidgets()
    left_win.show_all()
    right_win.show_all()
    left_win.apply_config()
    right_win.apply_config()

    def _on_reload():
        ronan_common.load_themed_css(CSS, provider=provider)
        left_win.apply_config()
        left_win.refresh_theme()
        right_win.apply_config()
        right_win.refresh_theme()
        return True

    ronan_common.unix_signal_add(signal.SIGUSR1, _on_reload)
    ronan_common.install_sigterm_quit(Gtk.main_quit)
    Gtk.main()


if __name__ == "__main__":
    main()
