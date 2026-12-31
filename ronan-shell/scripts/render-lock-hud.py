#!/usr/bin/python3
"""Generate 2x supersampled PlasmaLogin-style RPG Lockscreen assets & live telemetry for Hyprlock."""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time

import cairo
import gi
from PIL import Image, ImageFilter

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))

CACHE_DIR = os.path.expanduser("~/.cache/ronan-shell")
RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
SETTINGS_FILE = os.path.expanduser("~/.config/ronan-shell/shell-settings.json")
ACTIVE_THEME_CACHE = os.path.join(CACHE_DIR, "active-theme.json")
CPU_STATE_FILE = os.path.join(RUNTIME_DIR, "lock-cpu.state")
STATIC_SIG_FILE = os.path.join(CACHE_DIR, "lock-rpg-static.sig")
HYPRLOCK_CONF = os.path.expanduser("~/.config/hypr/hyprlock.conf")

PRESET_PATH = "/usr/local/lib/plasmalogin-redesign/ronan-preset"
PLM_ASSETS = os.path.expanduser("~/Ronan-Shell-Workspace/plasmalogin/qml/assets")
RPG_DIR = os.path.join(PLM_ASSETS, "rpg")

CHAR_SRC_PATHS = {
    "minimal": os.path.join(RPG_DIR, "character-rayin-minimal.png"),
    "beast": os.path.join(RPG_DIR, "character-rayin-beast.png"),
    "ranger": os.path.join(RPG_DIR, "character-ronan.png"),
}

PRESET_PALETTES = {
    "beast": {
        "role": "Beast",
        "ink_dark": "#3d2c0b",
        "ink_muted": "#5c4312",
        "pill_dark": "#5c4312",
        "bar_accent": "#525882",
        "emblem_top": "#d2a332",
        "emblem_bot": "#7c5610",
        "exp_start": "#3e456e",
        "exp_end": "#5e6699",
        "stat_start": "#9c7218",
        "stat_end": "#c99928",
        "stat_label": "#fff4cc",
        "corner": "#6e4f16",
        "mote_core": "#fff7cf",
        "mote_halo": "#f5b82e",
        "emblem_svg": "rpg-beast.svg",
        "magic_svg": "rpg-magic-beast.svg",
        "card_grad": [(232, 186, 52, 0.74), (244, 214, 114, 0.82), (253, 248, 232, 0.94)],
        "veil_grad": [(252, 238, 178, 0.34), (238, 200, 88, 0.28), (184, 138, 34, 0.40)],
        "grid_rgba": (182, 134, 24, 0.20),
        "hill_mid": (196, 152, 42, 0.30),
        "hill_dark": (138, 98, 22, 0.68),
        "wm_rgba": (182, 134, 24, 0.14),
    },
    "ranger": {
        "role": "Ranger",
        "ink_dark": "#183016",
        "ink_muted": "#395b25",
        "pill_dark": "#34521c",
        "bar_accent": "#9fe033",
        "emblem_top": "#86c73c",
        "emblem_bot": "#497d1d",
        "exp_start": "#6db328",
        "exp_end": "#a8e439",
        "stat_start": "#4c7d20",
        "stat_end": "#7eb833",
        "stat_label": "#e4fbbe",
        "corner": "#4c7d20",
        "mote_core": "#eaffb8",
        "mote_halo": "#9fe033",
        "emblem_svg": "rpg-bow.svg",
        "magic_svg": "rpg-magic-ranger.svg",
        "card_grad": [(126, 204, 74, 0.64), (182, 232, 126, 0.74), (235, 249, 212, 0.92)],
        "veil_grad": [(226, 246, 192, 0.34), (188, 228, 134, 0.28), (144, 196, 86, 0.38)],
        "grid_rgba": (114, 172, 64, 0.20),
        "hill_mid": (102, 165, 52, 0.30),
        "hill_dark": (75, 116, 42, 0.68),
        "wm_rgba": (104, 168, 48, 0.16),
    },
}

FONT_TITLE = "Cinzel ExtraBold"
FONT_SUB = "Cinzel SemiBold"
FONT_UI = "Plus Jakarta Sans"
FONT_MONO = "JetBrains Mono"
FONT_NERD = "JetBrainsMono Nerd Font"
SUPERSAMPLE = 2.0

# Stage geometry constants (matching Main.qml 1920x1200)
W, H = 1920, 1200
SS = 1.15
FW, FH = 1210, 555
FX = W / 2.0 - (FW * SS) / 2.0       # 264.25
FY = H / 2.0 + 8.0 - (FH * SS) / 2.0 # 288.875
PX_CARD = FW - 47 - 492              # 671
PY_CARD = 26
PW_CARD = 492

_FALLBACK_THEME = {
    "id": "rayin-rpg",
    "name": "Rayin RPG",
    "bg_deep": "#181826",
    "bg_surface": "#212238",
    "bg_card": "#292a44",
    "accent": "#f5bf56",
    "secondary": "#b68064",
}


def get_active_preset():
    if os.path.isfile(PRESET_PATH):
        try:
            with open(PRESET_PATH, "r", encoding="utf-8") as fh:
                val = fh.read().strip().lower()
            if val in ("minimal", "beast", "ranger"):
                return val
        except OSError:
            pass
    return "minimal"


def _hex_rgb(val, fallback=(0.36, 0.26, 0.07)):
    if isinstance(val, str) and re.match(r"^#[0-9a-fA-F]{6}$", val.strip()):
        h = val.strip().lstrip("#")
        return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return fallback


def resolve_active_theme():
    cfg = {}
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as fh:
                cfg = json.load(fh)
        except (OSError, json.JSONDecodeError):
            cfg = {}
    app = cfg.get("appearance", {}) if isinstance(cfg, dict) else {}
    theme = dict(_FALLBACK_THEME)
    if os.path.isfile(ACTIVE_THEME_CACHE):
        try:
            with open(ACTIVE_THEME_CACHE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and data.get("bg_deep"):
                theme.update(data)
        except (OSError, json.JSONDecodeError):
            pass
    acc = app.get("accent")
    if isinstance(acc, str) and re.match(r"^#[0-9a-fA-F]{6}$", acc):
        theme["accent"] = acc
    return cfg, theme


def _atomic_write_png(surf, dest_path):
    os.makedirs(os.path.dirname(dest_path), exist_ok=True)
    tmp_path = f"{dest_path}.{os.getpid()}.tmp"
    surf.write_to_png(tmp_path)
    os.replace(tmp_path, dest_path)


def _new_surface(w, h, scale=SUPERSAMPLE):
    surf = cairo.ImageSurface(
        cairo.FORMAT_ARGB32,
        int(math.ceil(w * scale)),
        int(math.ceil(h * scale)),
    )
    surf.set_device_scale(scale, scale)
    cr = cairo.Context(surf)
    cr.set_antialias(cairo.ANTIALIAS_BEST)
    return surf, cr


def _draw_rrect(cr, x, y, w, h, r):
    r = min(r, w / 2.0, h / 2.0)
    cr.new_path()
    cr.arc(x + w - r, y + r, r, -math.pi / 2.0, 0.0)
    cr.arc(x + w - r, y + h - r, r, 0.0, math.pi / 2.0)
    cr.arc(x + r, y + h - r, r, math.pi / 2.0, math.pi)
    cr.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    cr.close_path()


def _text_width(cr, text, font_str):
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription(font_str))
    layout.set_text(text, -1)
    _, ext = layout.get_pixel_extents()
    return ext.width


def _draw_text(cr, text, x, y, font_str, rgba, align="left", valign="center"):
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription(font_str))
    layout.set_text(text, -1)
    _, ext = layout.get_pixel_extents()
    tx = x - (ext.width if align == "right" else (ext.width / 2.0 if align == "center" else 0.0))
    ty = y - (ext.height if valign == "bottom" else (ext.height / 2.0 if valign == "center" else 0.0))
    cr.save()
    cr.new_path()
    cr.move_to(tx, ty)
    cr.set_source_rgba(*rgba)
    PangoCairo.show_layout(cr, layout)
    cr.new_path()
    cr.restore()
    return ext.width, ext.height


def _svg_surface(svg_path, w_px, h_px, cache_name, recolor=None):
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    out = os.path.join(RUNTIME_DIR, f"lock_svg_{cache_name}.png")
    src = svg_path
    if recolor:
        txt = open(svg_path, "r", encoding="utf-8").read()
        txt = re.sub(r'fill="[^"]+"', f'fill="{recolor}"', txt)
        txt = re.sub(r'stroke="[^"]+"', f'stroke="{recolor}"', txt)
        src = os.path.join(RUNTIME_DIR, f"lock_svg_{cache_name}.svg")
        open(src, "w", encoding="utf-8").write(txt)
    if shutil.which("rsvg-convert"):
        subprocess.run(["rsvg-convert", "-w", str(w_px), "-h", str(h_px), src, "-o", out], check=True)
    if os.path.isfile(out):
        return cairo.ImageSurface.create_from_png(out)
    return None


def _draw_surface(cr, im_surf, x, y, w, h, alpha=1.0, rot_deg=0.0):
    if im_surf is None:
        return
    cr.save()
    if rot_deg != 0.0:
        cr.translate(x + w / 2.0, y + h / 2.0)
        cr.rotate(math.radians(rot_deg))
        cr.translate(-w / 2.0, -h / 2.0)
    else:
        cr.translate(x, y)
    cr.scale(w / im_surf.get_width(), h / im_surf.get_height())
    cr.set_source_surface(im_surf, 0, 0)
    cr.paint_with_alpha(alpha)
    cr.restore()


# ---------------- System Telemetry Collectors ----------------

def _read_cpu_load():
    try:
        with open("/proc/loadavg", "r", encoding="utf-8") as fh:
            return f"{float(fh.read().split()[0]):.2f}"
    except (OSError, ValueError, IndexError):
        return "0.00"


def _read_mem_disk_uptime():
    ram_gb = 0.0
    try:
        avail_kb = 0
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for ln in fh:
                if ln.startswith("MemAvailable:"):
                    avail_kb = int(ln.split()[1])
                    break
        ram_gb = avail_kb / (1024.0 * 1024.0)
    except OSError:
        pass

    used_gb = total_gb = free_gb = 0
    disk_ratio = 0.0
    try:
        st = os.statvfs("/")
        total_b = st.f_blocks * st.f_frsize
        avail_b = st.f_bavail * st.f_frsize
        free_b = st.f_bfree * st.f_frsize
        used_b = total_b - free_b
        total_gb = int(round(total_b / (1024**3)))
        used_gb = int(round(used_b / (1024**3)))
        free_gb = int(round(avail_b / (1024**3)))
        if total_b > 0:
            disk_ratio = max(0.0, min(1.0, used_b / float(total_b)))
    except OSError:
        pass

    up_short = "0M"
    try:
        secs = int(float(open("/proc/uptime", "r", encoding="utf-8").read().split()[0]))
        d = secs // 86400
        h = (secs % 86400) // 3600
        m = (secs % 3600) // 60
        if d > 0:
            up_short = f"{d}D {h}H"
        elif h > 0:
            up_short = f"{h}H {m}M"
        else:
            up_short = f"{m}M"
    except (OSError, ValueError):
        pass

    kparts = os.uname().release.split("-")
    kver = "-".join(kparts[:2]) if len(kparts) >= 2 else kparts[0]
    kver_short = kver[:18]
    kmaj = ".".join(kparts[0].split(".")[:2]) if kparts else "7.0"
    return f"{ram_gb:.1f}G", f"{free_gb}G", f"{used_gb} / {total_gb} GB", disk_ratio, up_short, f"KERNEL {kver_short}", f"level {kmaj.replace('.', '')}"


def _read_battery_media_power():
    bat_txt = "AC"
    ps_dir = "/sys/class/power_supply"
    if os.path.isdir(ps_dir):
        for entry in sorted(os.listdir(ps_dir)):
            if entry.startswith("BAT"):
                try:
                    cap = int(open(os.path.join(ps_dir, entry, "capacity"), "r", encoding="utf-8").read().strip())
                    bat_txt = f"{cap}%"
                except (OSError, ValueError):
                    pass
                break

    media_state = "Stopped"
    media_label = "Audio Standby"
    if shutil.which("playerctl"):
        try:
            raw = subprocess.check_output(
                ["playerctl", "metadata", "--format", "{{lc(status)}}\t{{title}}\t{{artist}}"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=0.5,
            ).strip()
            parts = raw.split("\t", 2)
            st_raw = parts[0].strip() if parts else ""
            if st_raw == "playing":
                media_state = "PLAYING"
            elif st_raw == "paused":
                media_state = "PAUSED"
            title = parts[1].strip() if len(parts) > 1 else ""
            artist = parts[2].strip() if len(parts) > 2 else ""
            if title and artist:
                media_label = f"{title} · {artist}"
            elif title:
                media_label = title
        except Exception:
            pass
    if len(media_label) > 28:
        media_label = media_label[:27] + "…"

    power_prof = "balanced"
    if shutil.which("powerprofilesctl"):
        try:
            power_prof = subprocess.check_output(
                ["powerprofilesctl", "get"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=0.5,
            ).strip().lower()
        except Exception:
            pass

    return bat_txt, media_state, media_label, power_prof


# ---------------- Static Stage Renderer (1920x1200 @2x) ----------------

def render_stage_bg(preset=None):
    """Render 1920x1200 @2x RGBA PlasmaLogin-identical Sanctuary RPG lockscreen stage."""
    if preset is None:
        preset = get_active_preset()
    pal = PRESET_PALETTES.get(preset, PRESET_PALETTES["beast"])

    ink_dark = _hex_rgb(pal["ink_dark"])
    ink_muted = _hex_rgb(pal["ink_muted"])
    pill_dark = _hex_rgb(pal["pill_dark"])
    bar_accent = _hex_rgb(pal["bar_accent"])
    emblem_top = _hex_rgb(pal["emblem_top"])
    emblem_bot = _hex_rgb(pal["emblem_bot"])
    exp_start = _hex_rgb(pal["exp_start"])
    exp_end = _hex_rgb(pal["exp_end"])
    stat_start = _hex_rgb(pal["stat_start"])
    stat_end = _hex_rgb(pal["stat_end"])
    stat_lbl = _hex_rgb(pal["stat_label"])
    corner = _hex_rgb(pal["corner"])
    m_core = _hex_rgb(pal["mote_core"])
    m_halo = _hex_rgb(pal["mote_halo"])

    surf, cr = _new_surface(W, H, scale=1.0)

    # 1. Translucent RPG veil + 54x54 tactical grid + rolling hills + golden dust
    vg = cairo.LinearGradient(0, 0, W, H)
    for stop, (r, g, b, a) in zip((0.0, 0.55, 1.0), pal["veil_grad"]):
        vg.add_color_stop_rgba(stop, r / 255.0, g / 255.0, b / 255.0, a)
    cr.set_source(vg)
    cr.rectangle(0, 0, W, H)
    cr.fill()

    gr, gg, gb, ga = pal["grid_rgba"]
    cr.set_source_rgba(gr / 255.0, gg / 255.0, gb / 255.0, ga)
    cr.set_line_width(1.0)
    for gx in range(0, W, 54):
        cr.move_to(gx + 0.5, 0); cr.line_to(gx + 0.5, H)
    for gy in range(0, H, 54):
        cr.move_to(0, gy + 0.5); cr.line_to(W, gy + 0.5)
    cr.stroke()

    # Rolling hills
    hm_r, hm_g, hm_b, hm_a = pal["hill_mid"]
    cr.save()
    cr.translate(-W * 0.10 + W * 0.23, H * 0.72 + H * 0.28)
    cr.scale(W * 0.23, H * 0.28)
    cr.new_path(); cr.arc(0, 0, 1.0, 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(hm_r / 255.0, hm_g / 255.0, hm_b / 255.0, hm_a)
    cr.fill()

    hd_r, hd_g, hd_b, hd_a = pal["hill_dark"]
    cr.save()
    cr.translate(W * 0.59 + W * 0.25, H * 0.66 + H * 0.31)
    cr.rotate(math.radians(-8))
    cr.scale(W * 0.25, H * 0.31)
    cr.new_path(); cr.arc(0, 0, 1.0, 0, 2 * math.pi)
    cr.restore()
    cr.set_source_rgba(hd_r / 255.0, hd_g / 255.0, hd_b / 255.0, hd_a)
    cr.fill()

    # Floating luminous golden dust motes
    bg_motes = [
        (0.08, 0.78, 7), (0.14, 0.34, 5), (0.21, 0.18, 8), (0.27, 0.86, 6),
        (0.35, 0.11, 5), (0.44, 0.88, 7), (0.52, 0.14, 6), (0.63, 0.89, 8),
        (0.74, 0.12, 5), (0.83, 0.28, 7), (0.91, 0.66, 6), (0.95, 0.22, 8),
        (0.11, 0.58, 5), (0.87, 0.84, 7),
    ]
    for mx, my, ms in bg_motes:
        px, py = mx * W, my * H
        rad = cairo.RadialGradient(px, py, 0, px, py, ms * 2.6)
        rad.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.90)
        rad.add_color_stop_rgba(0.35, *m_core, 0.54)
        rad.add_color_stop_rgba(1.0, *m_halo, 0.0)
        cr.set_source(rad)
        cr.new_path(); cr.arc(px, py, ms * 2.6, 0, 2 * math.pi); cr.fill()

    # 2. Top-Left Pill: SESSION LOCKED
    tl_w = _text_width(cr, "SESSION LOCKED", f"{FONT_TITLE} 15") + 68
    tl_y = round(H * 0.055)
    _draw_rrect(cr, -24, tl_y, tl_w + 24, 46, 23)
    cr.set_source_rgb(*pill_dark)
    cr.fill()
    _draw_text(cr, "SESSION LOCKED", 24, tl_y + 23, f"{FONT_TITLE} 15", (244 / 255.0, 252 / 255.0, 232 / 255.0, 1.0), "left", "center")

    # 3. Centered White-Bordered RPG Card (scaled by SS=1.15)
    cr.save()
    cr.translate(FX, FY)
    cr.scale(SS, SS)

    # Outer Diamond Prev / Next Media Track Buttons
    for bx, sym in [(-74, "‹"), (FW + 74 - 48, "›")]:
        by = (FH - 48) / 2.0
        cr.save()
        cr.translate(bx + 24, by + 24)
        cr.rotate(math.radians(45))
        _draw_rrect(cr, -24, -24, 48, 48, 8)
        cr.set_source_rgb(*pill_dark)
        cr.fill_preserve()
        cr.set_line_width(3.0)
        cr.set_source_rgb(1, 1, 1)
        cr.stroke()
        cr.restore()
        _draw_text(cr, sym, bx + 24, by + 23, "Noto Sans Bold 21", (1.0, 227 / 255.0, 110 / 255.0, 1.0), "center", "center")

    # Layered soft card drop shadow
    cr.set_source_rgba(18 / 255.0, 38 / 255.0, 44 / 255.0, 0.14)
    cr.rectangle(-6, 12, FW + 12, FH + 12); cr.fill()
    cr.rectangle(-2, 8, FW + 4, FH + 4); cr.fill()

    # Frosted inner gradient fill
    cr.save()
    cr.rectangle(5, 5, FW - 10, FH - 10)
    cr.clip()
    cg = cairo.LinearGradient(5, FH * 0.42, FW - 5, FH * 0.58)
    for stop, (r, g, b, a) in zip((0.0, 0.45, 1.0), pal["card_grad"]):
        cg.add_color_stop_rgba(stop, r / 255.0, g / 255.0, b / 255.0, a)
    cr.set_source(cg)
    cr.rectangle(5, 5, FW - 10, FH - 10)
    cr.fill()

    magic_surf = _svg_surface(os.path.join(RPG_DIR, pal["magic_svg"]), 400, 400, f"magic_{preset}")
    _draw_surface(cr, magic_surf, 235, 68, 400, 400, alpha=0.16, rot_deg=14)

    wr, wg, wb, wa = pal["wm_rgba"]
    wm_col = (wr / 255.0, wg / 255.0, wb / 255.0, wa)
    _draw_text(cr, "CHARACTER", FW * 0.08, FH * 0.36, f"{FONT_TITLE} 81", wm_col, "left", "center")
    _draw_text(cr, "SANCTUARY", FW * 0.08, FH * 0.59, f"{FONT_TITLE} 81", wm_col, "left", "center")
    cr.restore()

    # White 5px card border
    cr.set_source_rgb(1, 1, 1)
    cr.set_line_width(5.0)
    cr.rectangle(2.5, 2.5, FW - 5, FH - 5)
    cr.stroke()

    # 4 Geometric RPG Corner Brackets + Jewels
    for cx, cy, dx, dy in [(-8, -8, 1, 1), (FW - 14, -8, -1, 1), (-8, FH - 14, 1, -1), (FW - 14, FH - 14, -1, -1)]:
        cr.set_source_rgb(*corner)
        cr.rectangle(cx, cy if dy == 1 else cy + 18, 22, 4)
        cr.rectangle(cx if dx == 1 else cx + 18, cy, 4, 22)
        cr.fill()
        jx = cx + (13.5 if dx == 1 else 8.5)
        jy = cy + (13.5 if dy == 1 else 8.5)
        cr.save()
        cr.translate(jx, jy)
        cr.rotate(math.radians(45))
        _draw_rrect(cr, -3.5, -3.5, 7, 7, 1)
        cr.set_source_rgb(*bar_accent)
        cr.fill_preserve()
        cr.set_line_width(1.0)
        cr.set_source_rgb(1, 1, 1)
        cr.stroke()
        cr.restore()

    # Character Portrait (Rayin Beast 1542x1410 or Ronan Ranger)
    char_path = CHAR_SRC_PATHS.get(preset, CHAR_SRC_PATHS["beast"])
    if os.path.isfile(char_path):
        char_surf = cairo.ImageSurface.create_from_png(char_path)
        if preset == "beast":
            c_sc = 590.0 / 1202.0
            _draw_surface(cr, char_surf, 26.0 - 130.0 * c_sc, FH - 638.0, 1542.0 * c_sc, 1410.0 * c_sc)
        else:
            c_sc = 1120.0 / 1344.0
            _draw_surface(cr, char_surf, -169, FH - 630, 1344.0 * c_sc, 1000.0 * c_sc)

    # Subtle foreground dust over left portrait edge
    for fx, fy, fs in [(110, 440, 5), (295, 195, 4), (420, 490, 5), (195, 95, 4), (470, 320, 5)]:
        rad = cairo.RadialGradient(fx, fy, 0, fx, fy, fs * 2.4)
        rad.add_color_stop_rgba(0.0, 1.0, 0.99, 0.92, 0.85)
        rad.add_color_stop_rgba(0.4, *m_core, 0.45)
        rad.add_color_stop_rgba(1.0, *m_halo, 0.0)
        cr.set_source(rad)
        cr.new_path(); cr.arc(fx, fy, fs * 2.4, 0, 2 * math.pi); cr.fill()

    # ---- Right Panel Static Chrome ----
    PX, PY, PW = PX_CARD, PY_CARD, PW_CARD

    # Medallion
    ex, ey = PX + 45, PY + 45
    _draw_surface(cr, magic_surf, ex - 76, ey - 76, 152, 152, alpha=0.28, rot_deg=-22)
    cr.set_source_rgb(*ink_muted)
    if preset == "beast":
        cr.new_path(); cr.arc(ex - 36.5, ey - 36.5, 9.5, 0, 2 * math.pi); cr.fill()
        cr.new_path(); cr.arc(ex + 36.5, ey + 36.5, 9.5, 0, 2 * math.pi); cr.fill()
    cr.new_path(); cr.arc(ex, ey, 49, 0, 2 * math.pi); cr.fill()

    mg = cairo.LinearGradient(ex, ey - 45, ex, ey + 45)
    mg.add_color_stop_rgb(0.0, *emblem_top)
    mg.add_color_stop_rgb(1.0, *emblem_bot)
    cr.new_path(); cr.arc(ex, ey, 45, 0, 2 * math.pi)
    cr.set_source(mg); cr.fill_preserve()
    cr.set_line_width(4.0); cr.set_source_rgb(253 / 255.0, 248 / 255.0, 232 / 255.0); cr.stroke()
    cr.new_path(); cr.arc(ex, ey, 40 if preset == "beast" else 37, 0, 2 * math.pi)
    cr.set_line_width(2.0); cr.set_source_rgba(1, 1, 1, 0.72); cr.stroke()

    emblem_surf = _svg_surface(os.path.join(RPG_DIR, pal["emblem_svg"]), 148, 148, f"emblem_{preset}")
    es = 74 if preset == "beast" else 40
    _draw_surface(cr, emblem_surf, ex - es / 2.0, ey - es / 2.0, es, es)

    # Nameplate
    nx = PX + 106
    nw = PW - 106
    nb_y = PY + 14
    if preset == "beast":
        _draw_rrect(cr, nx - 6, nb_y + 2, nw + 6, 37, 3)
    else:
        cr.rectangle(nx - 6, nb_y + 16, nw + 6, 21)
    ng = cairo.LinearGradient(nx - 6, 0, nx + nw, 0)
    ng.add_color_stop_rgba(0.0, *bar_accent, 1.0)
    ng.add_color_stop_rgba(0.82, *bar_accent, 0.88)
    ng.add_color_stop_rgba(1.0, *bar_accent, 0.14)
    cr.set_source(ng); cr.fill()

    name_col = (1.0, 253 / 255.0, 245 / 255.0, 1.0) if preset == "beast" else (*ink_dark, 1.0)
    _draw_text(cr, "Ronan Calloway", nx + (8 if preset == "beast" else 0), nb_y + 21.5, f"{FONT_TITLE} 21", name_col, "left", "center")

    # Role + SESSION · NIRI pill + Stars
    ry = nb_y + 46
    _draw_text(cr, pal["role"], nx, ry + 11, f"{FONT_SUB} 12.2", (*ink_muted, 1.0), "left", "center")
    bw_r = _text_width(cr, pal["role"], f"{FONT_SUB} 12.2")
    pill_x = nx + bw_r + 10
    sess_name = os.environ.get("XDG_CURRENT_DESKTOP", "NIRI").split(":")[0].upper() or "NIRI"
    pill_txt = f"SESSION · {sess_name}"
    pw_b = _text_width(cr, pill_txt, f"{FONT_MONO} ExtraBold 8.2") + 16
    _draw_rrect(cr, pill_x, ry + 1, pw_b, 20, 6)
    cr.set_source_rgba(1, 1, 1, 0.82); cr.fill_preserve()
    cr.set_line_width(1.0); cr.set_source_rgba(1, 1, 1, 0.96); cr.stroke()
    _draw_text(cr, pill_txt, pill_x + pw_b / 2.0, ry + 11, f"{FONT_MONO} ExtraBold 8.2", (*ink_dark, 1.0), "center", "center")
    _draw_text(cr, "★★★★★", PX + PW, ry + 11, "Noto Sans 12.8", (*ink_muted, 1.0), "right", "center")

    # Divider
    dy = PY + 99
    dg = cairo.LinearGradient(PX, 0, PX + PW, 0)
    dg.add_color_stop_rgba(0.0, *ink_muted, 1.0)
    dg.add_color_stop_rgba(0.55, 1, 1, 1, 0.78)
    dg.add_color_stop_rgba(1.0, 1, 1, 1, 0.0)
    cr.set_source(dg); cr.rectangle(PX, dy + 3, PW, 2); cr.fill()
    cr.save(); cr.translate(PX + 4, dy + 4); cr.rotate(math.radians(45))
    cr.set_source_rgb(*corner); cr.rectangle(-4, -4, 8, 8); cr.fill(); cr.restore()

    # lvl + KERNEL + Disk EXP bar
    _, _, _, disk_ratio, _, kstr, lvl_str = _read_mem_disk_uptime()
    ly = dy + 14
    _draw_text(cr, lvl_str, PX, ly + 15, f"{FONT_MONO} ExtraBold 18.8", (*ink_dark, 1.0), "left", "center")
    _draw_text(cr, kstr, PX + PW, ly + 21, f"{FONT_MONO} Bold 9.0", (*ink_muted, 1.0), "right", "center")

    by = ly + 34
    _draw_rrect(cr, PX, by, PW, 14, 3)
    cr.set_source_rgba(1, 1, 1, 0.88); cr.fill_preserve()
    cr.set_line_width(2.0); cr.set_source_rgb(*ink_muted); cr.stroke()
    eg = cairo.LinearGradient(PX + 2, 0, PX + PW - 2, 0)
    eg.add_color_stop_rgb(0.0, *exp_start); eg.add_color_stop_rgb(1.0, *exp_end)
    cr.set_source(eg)
    cr.rectangle(PX + 2, by + 2, max(8.0, (PW - 4) * disk_ratio), 10)
    cr.fill()

    # 2x2 Stat Pill Backgrounds & Icons + Labels (live values drawn in lock-rpg-right-live.png)
    sy0 = by + 39
    sw = (PW - 15) / 2.0
    sh = 44
    for lbl, ico, ci, ri in [("HP", "rpg-hp.svg", 0, 0), ("AP", "rpg-ap.svg", 1, 0), ("MP", "rpg-mp.svg", 0, 1), ("DP", "rpg-dp.svg", 1, 1)]:
        sx = PX + ci * (sw + 15)
        sy = sy0 + ri * (sh + 10)
        _draw_rrect(cr, sx, sy, sw, sh, 22)
        sg = cairo.LinearGradient(sx, 0, sx + sw, 0)
        sg.add_color_stop_rgb(0.0, *stat_start); sg.add_color_stop_rgb(1.0, *stat_end)
        cr.set_source(sg); cr.fill_preserve()
        cr.set_line_width(2.0); cr.set_source_rgba(1, 1, 1, 0.90); cr.stroke()
        cr.new_path(); cr.arc(sx + 23.5, sy + sh / 2.0, 13.5, 0, 2 * math.pi)
        cr.set_source_rgba(12 / 255.0, 22 / 255.0, 30 / 255.0, 0.42); cr.fill_preserve()
        cr.set_line_width(1.5); cr.set_source_rgba(1, 1, 1, 0.72); cr.stroke()
        isurf = _svg_surface(os.path.join(RPG_DIR, ico), 28, 28, ico.replace(".svg", ""))
        _draw_surface(cr, isurf, sx + 16.5, sy + sh / 2.0 - 7, 14, 14)
        _draw_text(cr, lbl, sx + 46, sy + sh / 2.0, f"{FONT_TITLE} 12.8", (*stat_lbl, 1.0), "left", "center")

    # ENTER visual button (input-field on left is native Hyprlock widget!)
    iy = sy0 + 2 * sh + 21
    ew = 108
    iw = PW - ew - 8
    ex_btn = PX + iw + 8
    _draw_rrect(cr, ex_btn, iy, ew, 37, 18.5)
    cr.set_source_rgb(*pill_dark); cr.fill_preserve()
    cr.set_line_width(2.0); cr.set_source_rgb(*ink_dark); cr.stroke()
    _draw_text(cr, "ENTER", ex_btn + 47, iy + 18.5, f"{FONT_TITLE} 10.0", (1, 1, 1, 1), "center", "center")
    _draw_text(cr, "↵", ex_btn + 82, iy + 18.5, f"{FONT_MONO} Bold 10.0", (1, 1, 1, 1), "center", "center")

    # 4 Power Chips (clickable via Hyprlock shape hitboxes)
    cy = iy + 37 + 9
    cw_chip = (PW - 24) / 4.0
    chips = [("QUIT REALM", "rpg-power-off.svg"), ("RESPAWN", "rpg-power-reboot.svg"), ("REST", "rpg-power-sleep.svg"), ("STASIS", "rpg-power-hibernate.svg")]
    for i, (clbl, cico) in enumerate(chips):
        cx_p = PX + i * (cw_chip + 8)
        _draw_rrect(cr, cx_p, cy, cw_chip, 28, 14)
        cr.set_source_rgba(1, 1, 1, 0.64); cr.fill_preserve()
        cr.set_line_width(1.5); cr.set_source_rgba(1, 1, 1, 0.88); cr.stroke()
        csurf = _svg_surface(os.path.join(RPG_DIR, cico), 22, 22, f"chip_{preset}_{i}", recolor=pal["pill_dark"])
        tw_c = _text_width(cr, clbl, f"{FONT_MONO} ExtraBold 7.5")
        tot_c = 11 + 4 + tw_c
        sx_c = cx_p + (cw_chip - tot_c) / 2.0
        _draw_surface(cr, csurf, sx_c, cy + 8.5, 11, 11)
        _draw_text(cr, clbl, sx_c + 15, cy + 14, f"{FONT_MONO} ExtraBold 7.5", (*ink_dark, 1.0), "left", "center")

    # GUARD STANCE header + arrows (3 slanted cards rendered dynamically in lock-rpg-stances.png)
    wy = FH - 4 - 98
    _draw_text(cr, "GUARD STANCE", PX + PW - 32, wy - 14, f"{FONT_MONO} ExtraBold 8.2", (*ink_muted, 1.0), "right", "center")
    cr.save()
    cr.translate(PX + PW - 32 - _text_width(cr, "GUARD STANCE", f"{FONT_MONO} ExtraBold 8.2") - 12, wy - 14)
    cr.rotate(math.radians(45))
    cr.set_source_rgb(*corner); cr.rectangle(-3.5, -3.5, 7, 7); cr.fill()
    cr.restore()

    cards_x0 = PX + PW - 24 - 6 - 3 * 106 - 2 * 6
    _draw_text(cr, "◄", cards_x0 - 18, wy + 49, "Noto Sans 15", _hex_rgb("#f4d348"), "center", "center")
    _draw_text(cr, "►", PX + PW - 12, wy + 49, "Noto Sans 15", _hex_rgb("#f4d348"), "center", "center")

    cr.restore()
    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-rpg-stage-bg.png"))


# ---------------- Dynamic Live Overlay Renderers ----------------

def _read_media_only():
    media_state = "Stopped"
    media_label = "Audio Standby"
    if shutil.which("playerctl"):
        try:
            raw = subprocess.check_output(
                ["playerctl", "metadata", "--format", "{{lc(status)}}\t{{title}}\t{{artist}}"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=0.35,
            ).strip()
            parts = raw.split("\t", 2)
            st_raw = parts[0].strip() if parts else ""
            if st_raw == "playing":
                media_state = "PLAYING"
            elif st_raw == "paused":
                media_state = "PAUSED"
            title = parts[1].strip() if len(parts) > 1 else ""
            artist = parts[2].strip() if len(parts) > 2 else ""
            if title and artist:
                media_label = f"{title} · {artist}"
            elif title:
                media_label = title
        except Exception:
            pass
    if len(media_label) > 28:
        media_label = media_label[:27] + "…"
    return media_state, media_label


def _draw_topbar_png(preset, media_state, media_label):
    pal = PRESET_PALETTES.get(preset, PRESET_PALETTES["beast"])
    ink_dark = _hex_rgb(pal["ink_dark"])
    ink_muted = _hex_rgb(pal["ink_muted"])
    pill_dark = _hex_rgb(pal["pill_dark"])

    surf, cr = _new_surface(740, 44)
    meta_w = 340
    meta_x = 740 - meta_w
    py = 5
    _draw_rrect(cr, meta_x, py, meta_w, 34, 17)
    cr.set_source_rgba(1, 1, 1, 0.78); cr.fill_preserve()
    cr.set_line_width(1.5); cr.set_source_rgba(1, 1, 1, 0.92); cr.stroke()
    arch_surf = _svg_surface(os.path.join(PLM_ASSETS, "archlinux-logo.svg"), 34, 34, "arch_logo")
    _draw_surface(cr, arch_surf, meta_x + 14, py + 8.5, 17, 17)
    host_short = os.uname().nodename[:15]
    _draw_text(cr, host_short, meta_x + 41, py + 17, f"{FONT_MONO} Bold 9.8", (*ink_dark, 1.0))
    _draw_text(cr, "|", meta_x + 173, py + 17, f"{FONT_MONO} Bold 9.8", (*ink_muted, 1.0))
    _draw_text(cr, time.strftime("%H:%M"), meta_x + 188, py + 17, f"{FONT_MONO} Bold 9.8", (*ink_dark, 1.0))
    _draw_rrect(cr, meta_x + 244, py + 7, 82, 20, 10)
    cr.set_source_rgb(*pill_dark); cr.fill()
    _draw_text(cr, "LOCKED", meta_x + 285, py + 17, f"{FONT_MONO} ExtraBold 8.2", (1, 1, 1, 1), "center", "center")

    med_w = 340
    med_x = meta_x - 12 - med_w
    _draw_rrect(cr, med_x, py, med_w, 34, 17)
    cr.set_source_rgba(1, 1, 1, 0.78); cr.fill_preserve()
    cr.set_line_width(1.5); cr.set_source_rgba(1, 1, 1, 0.92); cr.stroke()
    cr.new_path(); cr.arc(med_x + 23, py + 17, 11, 0, 2 * math.pi)
    cr.set_source_rgba(*pill_dark, 1.0) if media_state == "PLAYING" else cr.set_source_rgba(*ink_muted, 0.38); cr.fill()
    if media_state == "PLAYING":
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(med_x + 19.5, py + 12.5, 2.5, 9)
        cr.rectangle(med_x + 24.0, py + 12.5, 2.5, 9)
        cr.fill()
    else:
        cr.new_path()
        cr.move_to(med_x + 20.5, py + 12.5)
        cr.line_to(med_x + 27.5, py + 17.0)
        cr.line_to(med_x + 20.5, py + 21.5)
        cr.close_path()
        cr.set_source_rgb(1, 1, 1); cr.fill()
    _draw_text(cr, media_label, med_x + 42, py + 17, f"{FONT_MONO} Bold 8.6", (*ink_dark, 1.0))
    _draw_text(cr, media_state.upper(), med_x + med_w - 14, py + 17, f"{FONT_MONO} ExtraBold 7.8", (*ink_muted, 1.0), "right", "center")
    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-rpg-top-right.png"))


def _read_media_full():
    media_state = "Stopped"
    media_label = "No media playing"
    ratio = 0.0
    pos_txt = "0:00"
    if shutil.which("playerctl"):
        try:
            raw = subprocess.check_output(
                ["playerctl", "metadata", "--format", "{{lc(status)}}\t{{title}}\t{{artist}}\t{{position}}\t{{mpris:length}}"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=0.35,
            ).strip()
            parts = raw.split("\t")
            st_raw = parts[0].strip() if len(parts) > 0 else ""
            if st_raw == "playing":
                media_state = "PLAYING"
            elif st_raw == "paused":
                media_state = "PAUSED"
            title = parts[1].strip() if len(parts) > 1 else ""
            artist = parts[2].strip() if len(parts) > 2 else ""
            if title and artist:
                media_label = f"{title} · {artist}"
            elif title:
                media_label = title
            pos_us = float(parts[3]) if len(parts) > 3 and parts[3].strip().isdigit() else 0.0
            len_us = float(parts[4]) if len(parts) > 4 and parts[4].strip().isdigit() else 0.0
            if pos_us > 0:
                sec = int(pos_us // 1_000_000)
                pos_txt = f"{sec // 60}:{sec % 60:02d}"
            if len_us > 0:
                ratio = max(0.0, min(1.0, pos_us / len_us))
        except Exception:
            pass
    if len(media_label) > 34:
        media_label = media_label[:33] + "…"
    return media_state, media_label, ratio, pos_txt


def _render_minimal_stage_bg():
    """Render clean Minimal Dragon dark card stage (1920x1200 @1x)."""
    import pwd
    try:
        pw = pwd.getpwuid(os.getuid())
        full_name = (pw.pw_gecos.split(",")[0] or pw.pw_name).strip()
        username = pw.pw_name
    except Exception:
        full_name = "Ronan Calloway"
        username = "ronancalloway"
    desktop = (os.environ.get("XDG_CURRENT_DESKTOP") or os.environ.get("XDG_SESSION_DESKTOP") or "Niri").strip()
    session_label = desktop.split(":")[0].capitalize() or "Niri"
    host_name = os.uname().nodename

    surf, cr = _new_surface(W, H, scale=1.0)
    # Subtle dark scrim over Hyprlock blurred wallpaper
    cr.set_source_rgba(12 / 255.0, 16 / 255.0, 26 / 255.0, 0.40)
    cr.rectangle(0, 0, W, H); cr.fill()

    # Top-left status pill: Locked
    _draw_rrect(cr, 36, 28, 118, 38, 19)
    cr.set_source_rgba(16 / 255.0, 20 / 255.0, 30 / 255.0, 0.72); cr.fill_preserve()
    cr.set_line_width(1.2); cr.set_source_rgba(1, 1, 1, 0.12); cr.stroke()
    cr.new_path(); cr.arc(58, 47, 5, 0, 2 * math.pi)
    cr.set_source_rgb(*_hex_rgb("#c4243d")); cr.fill()
    _draw_text(cr, "Locked", 72, 47, f"{FONT_UI} SemiBold 11.5", (244/255, 241/255, 236/255, 1.0), "left", "center")

    # Top-right hostname pill
    hw = max(140, _text_width(cr, host_name, f"{FONT_UI} SemiBold 11.5") + 36)
    hx = W - 36 - hw
    _draw_rrect(cr, hx, 28, hw, 38, 19)
    cr.set_source_rgba(16 / 255.0, 20 / 255.0, 30 / 255.0, 0.72); cr.fill_preserve()
    cr.set_line_width(1.2); cr.set_source_rgba(1, 1, 1, 0.12); cr.stroke()
    _draw_text(cr, host_name, hx + hw / 2.0, 47, f"{FONT_UI} SemiBold 11.5", (244/255, 241/255, 236/255, 1.0), "center", "center")

    # Card shadow (true Gaussian blur via Pillow — zero stair-stepped rings)
    cx, cy, cw, ch, rad = 360, 300, 1200, 600, 26
    try:
        from PIL import ImageDraw
        sh_im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sh_draw = ImageDraw.Draw(sh_im)
        sh_draw.rounded_rectangle([cx, cy + 18, cx + cw, cy + ch + 18], radius=rad, fill=(0, 0, 0, 155))
        sh_im = sh_im.filter(ImageFilter.GaussianBlur(radius=28))
        tmp_sh = os.path.join(CACHE_DIR, ".tmp_min_shadow.png")
        sh_im.save(tmp_sh, "PNG")
        _draw_surface(cr, cairo.ImageSurface.create_from_png(tmp_sh), 0, 0, W, H)
        try:
            os.remove(tmp_sh)
        except OSError:
            pass
    except Exception:
        _draw_rrect(cr, cx - 10, cy - 6 + 16, cw + 20, ch + 12, rad + 6)
        cr.set_source_rgba(0, 0, 0, 0.28); cr.fill()

    # Clip card rounded shape
    cr.save()
    _draw_rrect(cr, cx, cy, cw, ch, rad)
    cr.clip()

    # Left hero column (47% = 564px wide, clean slate gradient, NO divider line!)
    lw = 564
    lg = cairo.LinearGradient(cx, cy, cx + lw, cy + ch)
    lg.add_color_stop_rgb(0.0, *_hex_rgb("#36425b"))
    lg.add_color_stop_rgb(1.0, *_hex_rgb("#2a3347"))
    cr.set_source(lg); cr.rectangle(cx, cy, lw, ch); cr.fill()

    # Character cutout (object-cover 50% 18% scale 1.06, strictly clipped to left column!)
    char_src = CHAR_SRC_PATHS["minimal"]
    if os.path.isfile(char_src):
        cr.save()
        cr.rectangle(cx, cy, lw, ch); cr.clip()
        cs = cairo.ImageSurface.create_from_png(char_src)
        iw, ih = cs.get_width(), cs.get_height()
        sc = max(lw / float(iw), ch / float(ih)) * 1.06
        dw, dh = iw * sc, ih * sc
        dx = cx + (lw - dw) * 0.50
        dy = cy + (ch - dh) * 0.18
        _draw_surface(cr, cs, dx, dy, dw, dh)
        cr.restore()

    # Right dark matte panel (53% = 636px wide)
    rx = cx + lw
    rw = cw - lw
    cr.set_source_rgb(*_hex_rgb("#141822"))
    cr.rectangle(rx, cy, rw, ch); cr.fill()

    cr.restore()

    # Crisp subtle outer border around card
    _draw_rrect(cr, cx, cy, cw, ch, rad)
    cr.set_line_width(1.2); cr.set_source_rgba(1, 1, 1, 0.10); cr.stroke()

    # Right column content anchors
    px, pw = 968, 548

    # Bare official Arch Linux logo beside live clock (NO box, NO border!)
    arch_blue = _svg_surface(os.path.join(PLM_ASSETS, "archlinux-logo-blue.svg"), 128, 128, "arch_logo_blue")
    _draw_surface(cr, arch_blue, 1452, 352, 64, 64)

    # Identity (Name + username · Session: Niri — NO avatar/RC badge!)
    _draw_text(cr, full_name, px, 496, f"{FONT_UI} Bold 19", (246/255, 243/255, 238/255, 1.0), "left", "center")
    _draw_text(cr, f"{username}  ·", px, 531, f"{FONT_MONO} Medium 11", (124/255, 134/255, 153/255, 1.0), "left", "center")
    u_w = _text_width(cr, f"{username}  ·", f"{FONT_MONO} Medium 11")
    cr.new_path(); cr.arc(px + u_w + 18, 531, 4.2, 0, 2 * math.pi)
    cr.set_source_rgb(*_hex_rgb("#c4243d")); cr.fill()
    _draw_text(cr, f"Session: {session_label}", px + u_w + 30, 531, f"{FONT_UI} SemiBold 11", (174/255, 183/255, 200/255, 1.0), "left", "center")

    # Hairline divider above bottom controls
    cr.set_source_rgba(1, 1, 1, 0.09)
    cr.rectangle(px, 766, pw, 1); cr.fill()

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-min-stage-bg.png"))


def _render_minimal_media():
    media_state, media_label, ratio, pos_txt = _read_media_full()
    surf, cr = _new_surface(548, 74)
    _draw_rrect(cr, 0.75, 0.75, 546.5, 72.5, 14)
    cr.set_source_rgb(*_hex_rgb("#1d2330")); cr.fill_preserve()
    cr.set_line_width(1.2); cr.set_source_rgba(1, 1, 1, 0.09); cr.stroke()

    ink = (246/255, 243/255, 238/255, 0.85)
    # Prev icon centered at (34, 37)
    cr.set_source_rgba(*ink)
    cr.rectangle(24, 29, 3, 16); cr.fill()
    cr.new_path()
    cr.move_to(41, 29); cr.line_to(29, 37); cr.line_to(41, 45); cr.close_path(); cr.fill()

    # Play/Pause crimson circle centered at (84, 37)
    cr.new_path(); cr.arc(84, 37, 19, 0, 2 * math.pi)
    cr.set_source_rgb(*_hex_rgb("#c4243d")); cr.fill()
    cr.set_source_rgb(1, 1, 1)
    if media_state == "PLAYING":
        cr.rectangle(78.5, 29.5, 3.6, 15)
        cr.rectangle(85.9, 29.5, 3.6, 15)
        cr.fill()
    else:
        cr.new_path(); cr.move_to(79.5, 28.5); cr.line_to(91.5, 37); cr.line_to(79.5, 45.5); cr.close_path(); cr.fill()

    # Next icon centered at (134, 37)
    cr.set_source_rgba(*ink)
    cr.new_path(); cr.move_to(126, 29); cr.line_to(138, 37); cr.line_to(126, 45); cr.close_path(); cr.fill()
    cr.rectangle(140, 29, 3, 16); cr.fill()

    # Title + elapsed time
    _draw_text(cr, media_label, 172, 27, f"{FONT_UI} SemiBold 11.2", (246/255, 243/255, 238/255, 1.0), "left", "center")
    _draw_text(cr, pos_txt, 526, 27, f"{FONT_MONO} Medium 10", (124/255, 134/255, 153/255, 1.0), "right", "center")

    # Slim amber progress bar
    bar_x, bar_y, bar_w, bar_h = 172, 47, 354, 5
    _draw_rrect(cr, bar_x, bar_y, bar_w, bar_h, 2.5)
    cr.set_source_rgba(1, 1, 1, 0.14); cr.fill()
    fill_w = max(8.0, bar_w * ratio) if ratio > 0 else 0.0
    if fill_w > 0:
        _draw_rrect(cr, bar_x, bar_y, fill_w, bar_h, 2.5)
        cr.set_source_rgb(*_hex_rgb("#f09a24")); cr.fill()

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-min-media.png"))


def _render_minimal_footer():
    _, _, _, power_prof = _read_battery_media_power()
    surf, cr = _new_surface(548, 52)

    # Left: Eco / Bal / Perf segmented pill (216x46)
    _draw_rrect(cr, 0.75, 3, 214.5, 46, 12)
    cr.set_source_rgb(*_hex_rgb("#1d2330")); cr.fill_preserve()
    cr.set_line_width(1.2); cr.set_source_rgba(1, 1, 1, 0.09); cr.stroke()
    modes = [("power-saver", "Eco"), ("balanced", "Bal"), ("performance", "Perf")]
    for i, (mkey, mlbl) in enumerate(modes):
        mx = 4 + i * 69.5
        if power_prof == mkey:
            _draw_rrect(cr, mx, 7, 68, 38, 9)
            cr.set_source_rgb(*_hex_rgb("#f6f3ee")); cr.fill()
            tcol = (*_hex_rgb("#141822"), 1.0)
        else:
            tcol = (*_hex_rgb("#aeb7c8"), 1.0)
        _draw_text(cr, mlbl, mx + 34, 26, f"{FONT_UI} SemiBold 10.5", tcol, "center", "center")

    # Right: 4 generously spaced power icon buttons (46x46, gap=16 -> starts at x=316)
    icons = [
        ("min_off", "rpg-power-off.svg"),
        ("min_reboot", "rpg-power-reboot.svg"),
        ("min_sleep", "rpg-power-sleep.svg"),
        ("min_hib", "rpg-power-hibernate.svg"),
    ]
    for i, (cname, fname) in enumerate(icons):
        bx = 316 + i * 62
        _draw_rrect(cr, bx, 3, 46, 46, 12)
        cr.set_source_rgb(*_hex_rgb("#1d2330")); cr.fill_preserve()
        cr.set_line_width(1.2); cr.set_source_rgba(1, 1, 1, 0.09); cr.stroke()
        isurf = _svg_surface(os.path.join(RPG_DIR, fname), 42, 42, cname, recolor="#aeb7c8")
        _draw_surface(cr, isurf, bx + 13, 16, 20, 20)

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-min-footer.png"))


def _render_minimal_preview(out_path):
    wp_path = os.path.join(CACHE_DIR, "lock-wallpaper")
    if os.path.isfile(wp_path):
        wp = Image.open(wp_path).convert("RGB")
        sc = max(W / wp.width, H / wp.height)
        wp = wp.resize((int(wp.width * sc), int(wp.height * sc)), Image.Resampling.LANCZOS)
        ox, oy = (wp.width - W) // 2, (wp.height - H) // 2
        wp = wp.crop((ox, oy, ox + W, oy + H)).filter(ImageFilter.GaussianBlur(radius=7.5)).convert("RGBA")
        tmp_wp = os.path.join(CACHE_DIR, ".tmp_preview_wp_min.png")
        wp.save(tmp_wp, "PNG")
    else:
        tmp_wp = None

    surf, cr = _new_surface(W, H, scale=1.0)
    if tmp_wp and os.path.isfile(tmp_wp):
        _draw_surface(cr, cairo.ImageSurface.create_from_png(tmp_wp), 0, 0, W, H)
        try:
            os.remove(tmp_wp)
        except OSError:
            pass
    else:
        cr.set_source_rgb(0.14, 0.17, 0.24); cr.rectangle(0, 0, W, H); cr.fill()

    def draw_png(name, x, y, w, h):
        p = os.path.join(CACHE_DIR, name)
        if os.path.isfile(p):
            _draw_surface(cr, cairo.ImageSurface.create_from_png(p), x, y, w, h)

    draw_png("lock-min-stage-bg.png", 0, 0, W, H)
    # Simulated live clock & date
    _draw_text(cr, time.strftime("%H:%M"), 968, 378, f"{FONT_MONO} Bold 50", (246/255, 243/255, 238/255, 1.0), "left", "center")
    _draw_text(cr, time.strftime("%A, %d %B"), 968, 434, f"{FONT_UI} Medium 13", (174/255, 183/255, 200/255, 1.0), "left", "center")
    draw_png("lock-min-media.png", 968, 578, 548, 74)
    # Simulated password field
    _draw_rrect(cr, 968, 678, 548, 52, 12)
    cr.set_source_rgb(*_hex_rgb("#0e1118")); cr.fill_preserve()
    cr.set_line_width(1.5); cr.set_source_rgba(1, 1, 1, 0.14); cr.stroke()
    _draw_text(cr, "Enter password…", 990, 704, f"{FONT_UI} Medium 12", (124/255, 134/255, 153/255, 0.9), "left", "center")
    draw_png("lock-min-footer.png", 968, 792, 548, 52)
    _atomic_write_png(surf, out_path)


def render_topbar_only(preset=None):
    """Ultra-light top-right bar / media updater: skips Cairo/PNG write when state unchanged."""
    if preset is None:
        preset = get_active_preset()
    if preset == "minimal":
        media_state, media_label, ratio, pos_txt = _read_media_full()
        sig = f"minimal|{media_state}|{media_label}|{pos_txt}"
        sig_file = os.path.join(RUNTIME_DIR, "lock-topbar.sig")
        out_png = os.path.join(CACHE_DIR, "lock-min-media.png")
        if os.path.isfile(out_png) and os.path.isfile(sig_file):
            try:
                if open(sig_file, "r", encoding="utf-8").read() == sig:
                    return
            except OSError:
                pass
        _render_minimal_media()
        os.makedirs(RUNTIME_DIR, exist_ok=True)
        with open(sig_file, "w", encoding="utf-8") as fh:
            fh.write(sig)
        return
    media_state, media_label = _read_media_only()
    clock_str = time.strftime("%H:%M")
    sig = f"{preset}|{clock_str}|{media_state}|{media_label}"
    sig_file = os.path.join(RUNTIME_DIR, "lock-topbar.sig")
    out_png = os.path.join(CACHE_DIR, "lock-rpg-top-right.png")
    if os.path.isfile(out_png) and os.path.isfile(sig_file):
        try:
            if open(sig_file, "r", encoding="utf-8").read() == sig:
                return
        except OSError:
            pass
    _draw_topbar_png(preset, media_state, media_label)
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    with open(sig_file, "w", encoding="utf-8") as fh:
        fh.write(sig)


def _get_stance_thumb(preset):
    thumb_path = os.path.join(CACHE_DIR, f"lock-stance-thumb-{preset}.png")
    char_path = CHAR_SRC_PATHS.get(preset, CHAR_SRC_PATHS["beast"])
    if not os.path.isfile(char_path):
        return None
    need = not os.path.isfile(thumb_path)
    if not need:
        try:
            need = os.stat(char_path).st_mtime > os.stat(thumb_path).st_mtime
        except OSError:
            need = True
    if need:
        try:
            im = Image.open(char_path).convert("RGBA")
            im.thumbnail((320, 320), Image.Resampling.LANCZOS)
            os.makedirs(CACHE_DIR, exist_ok=True)
            im.save(thumb_path, format="PNG")
        except Exception:
            return cairo.ImageSurface.create_from_png(char_path)
    return cairo.ImageSurface.create_from_png(thumb_path)


def render_dynamic_layers(preset=None):
    if preset is None:
        preset = get_active_preset()
    if preset == "minimal":
        _render_minimal_media()
        _render_minimal_footer()
        return
    pal = PRESET_PALETTES.get(preset, PRESET_PALETTES["beast"])
    ink_dark = _hex_rgb(pal["ink_dark"])
    ink_muted = _hex_rgb(pal["ink_muted"])
    pill_dark = _hex_rgb(pal["pill_dark"])
    stat_start = _hex_rgb(pal["stat_start"])
    stat_end = _hex_rgb(pal["stat_end"])

    ap_txt = _read_cpu_load()
    mp_txt, dp_txt, disk_str, _, up_short, _, _ = _read_mem_disk_uptime()
    hp_txt, media_state, media_label, power_prof = _read_battery_media_power()

    # 1. Top-right Media + Meta Pills
    _draw_topbar_png(preset, media_state, media_label)
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    with open(os.path.join(RUNTIME_DIR, "lock-topbar.sig"), "w", encoding="utf-8") as fh:
        fh.write(f"{preset}|{time.strftime('%H:%M')}|{media_state}|{media_label}")

    # 2. Uptime Badge above card (200x30 @2x -> size = 30)
    surf, cr = _new_surface(200, 30)
    up_txt = f"UPTIME {up_short}"
    up_w = _text_width(cr, up_txt, f"{FONT_MONO} ExtraBold 8.2") + 22
    ux0 = 200 - up_w - 2
    _draw_rrect(cr, ux0, 4, up_w, 22, 4)
    cr.set_source_rgb(*pill_dark); cr.fill_preserve()
    cr.set_line_width(1.5); cr.set_source_rgba(1, 1, 1, 0.85); cr.stroke()
    _draw_text(cr, up_txt, ux0 + up_w / 2.0, 15, f"{FONT_MONO} ExtraBold 8.2", (1, 1, 1, 1), "center", "center")
    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-rpg-uptime.png"))

    # 3. Right Panel Live Telemetry Values + Disk Readout (566x160 @2x -> size = 160)
    surf, cr = _new_surface(566, 160)
    cr.scale(SS, SS)
    _draw_text(cr, disk_str, PW_CARD, 14, f"{FONT_MONO} Bold 9.6", (*ink_muted, 1.0), "right", "center")
    sw = (PW_CARD - 15) / 2.0
    sh = 44
    for val, ci, ri in [(hp_txt, 0, 0), (ap_txt, 1, 0), (mp_txt, 0, 1), (dp_txt, 1, 1)]:
        sx = ci * (sw + 15)
        sy = 29 + ri * (sh + 10)
        _draw_text(cr, val, sx + sw - 16, sy + sh / 2.0, f"{FONT_MONO} ExtraBold 12.8", (1, 1, 1, 1), "right", "center")
    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-rpg-right-live.png"))

    # 4. 3 Slanted GUARD STANCE Cards (420x154 @2x -> size = 154)
    surf, cr = _new_surface(420, 154)
    cr.save()
    cr.translate(22, 24)
    cr.scale(SS, SS)
    char_surf = _get_stance_thumb(preset)

    stances = [
        ("power-saver", "ECO", "#73ba25", "󰌪"),
        ("performance", "PERF", "#29b6f6", "󰓅"),
        ("balanced", "BALANCED", "#ef5350", "󰗑"),
    ]
    for i, (pkey, stag, sacc, sglyph) in enumerate(stances):
        scx = i * (106 + 6)
        is_act = (power_prof == pkey) or (power_prof not in ("power-saver", "performance", "balanced") and pkey == "balanced")
        scy = -6 if is_act else 0
        ac_rgb = _hex_rgb(sacc)

        def para_path(ox, oy, inset=0.0):
            cr.new_path()
            cr.move_to(ox + 24 + inset, oy + inset)
            cr.line_to(ox + 106 - inset, oy + inset)
            cr.line_to(ox + 82 - inset, oy + 98 - inset)
            cr.line_to(ox + inset, oy + 98 - inset)
            cr.close_path()

        if is_act:
            for lw, al, col in [(20, 0.15, _hex_rgb("#ffd85a")), (12, 0.25, ac_rgb), (5.5, 0.42, (1.0, 0.97, 0.82))]:
                para_path(scx, scy)
                cr.set_line_join(cairo.LINE_JOIN_ROUND)
                cr.set_source_rgba(*col, al)
                cr.set_line_width(lw)
                cr.stroke()

        cr.save()
        para_path(scx, scy)
        cr.clip()
        cbg = cairo.LinearGradient(scx, 0, scx + 106, 0)
        cbg.add_color_stop_rgb(0.0, *stat_start)
        cbg.add_color_stop_rgb(1.0, *stat_end)
        cr.set_source(cbg)
        cr.rectangle(scx, scy, 106, 98); cr.fill()
        if char_surf is not None:
            if preset == "beast":
                _draw_surface(cr, char_surf, scx - 16, scy - 12, 140, 150)
            else:
                _draw_surface(cr, char_surf, scx - 97, scy - 14, 282, 210)
        if not is_act:
            cr.set_source_rgba(0.16, 0.22, 0.20, 0.22)
            cr.rectangle(scx, scy, 106, 98); cr.fill()
        cr.set_source_rgba(15 / 255.0, 28 / 255.0, 36 / 255.0, 0.90)
        cr.rectangle(scx, scy + 77, 106, 21); cr.fill()
        cr.set_source_rgb(*ac_rgb)
        cr.rectangle(scx, scy + 77, 106, 2); cr.fill()
        _draw_text(cr, stag, scx + 49, scy + 88, f"{FONT_UI} Bold 7.4", (1, 1, 1, 1), "center", "center")

        cr.new_path()
        cr.arc(scx + 79, scy + 20, 14, 0, 2 * math.pi)
        cr.set_source_rgba(14 / 255.0, 24 / 255.0, 32 / 255.0, 0.88); cr.fill_preserve()
        cr.set_line_width(2.0); cr.set_source_rgb(*ac_rgb); cr.stroke()
        _draw_text(cr, sglyph, scx + 79, scy + 20, f"{FONT_NERD} 10.5", (*ac_rgb, 1.0), "center", "center")
        cr.restore()

        para_path(scx, scy, 1.5)
        cr.set_line_join(cairo.LINE_JOIN_MITER)
        if is_act:
            cr.set_source_rgb(*ac_rgb); cr.set_line_width(3.2); cr.stroke()
            para_path(scx, scy, 4.2)
            cr.set_source_rgb(*ink_muted); cr.set_line_width(1.2); cr.stroke()
        else:
            cr.set_source_rgba(1, 1, 1, 0.86); cr.set_line_width(2.8); cr.stroke()

    cr.restore()
    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-rpg-stances.png"))


# ---------------- Composite Verification Preview ----------------

def render_preview(out_path, preset=None):
    if preset is None:
        preset = get_active_preset()
    if preset == "minimal":
        _render_minimal_preview(out_path)
        return
    pal = PRESET_PALETTES.get(preset, PRESET_PALETTES["beast"])
    ink_muted = _hex_rgb(pal["ink_muted"])
    exp_end = _hex_rgb(pal["exp_end"])

    wp_path = os.path.join(CACHE_DIR, "lock-wallpaper")
    if os.path.isfile(wp_path):
        wp = Image.open(wp_path).convert("RGB")
        sc = max(W / wp.width, H / wp.height)
        wp = wp.resize((int(wp.width * sc), int(wp.height * sc)), Image.Resampling.LANCZOS)
        ox, oy = (wp.width - W) // 2, (wp.height - H) // 2
        wp = wp.crop((ox, oy, ox + W, oy + H)).filter(ImageFilter.GaussianBlur(radius=7.5)).convert("RGBA")
        tmp_wp = os.path.join(CACHE_DIR, ".tmp_preview_wp.png")
        wp.save(tmp_wp, "PNG")
    else:
        tmp_wp = None

    surf, cr = _new_surface(W, H, scale=1.0)
    if tmp_wp and os.path.isfile(tmp_wp):
        _draw_surface(cr, cairo.ImageSurface.create_from_png(tmp_wp), 0, 0, W, H)
        try:
            os.remove(tmp_wp)
        except OSError:
            pass
    else:
        cr.set_source_rgb(0.05, 0.07, 0.10)
        cr.rectangle(0, 0, W, H); cr.fill()

    def draw_png(name, x, y, w, h):
        p = os.path.join(CACHE_DIR, name)
        if os.path.isfile(p):
            _draw_surface(cr, cairo.ImageSurface.create_from_png(p), x, y, w, h)

    draw_png("lock-rpg-stage-bg.png", 0, 0, W, H)
    draw_png("lock-rpg-top-right.png", W - 36 - 740, 13, 740, 44)
    draw_png("lock-rpg-uptime.png", round(FX + (FW - 6) * SS) - 200, round(FY - 30 * SS) - 4, 200, 30)
    draw_png("lock-rpg-right-live.png", round(FX + PX_CARD * SS), round(FY + 183 * SS), 566, 160)
    draw_png("lock-rpg-stances.png", round(FX + 803 * SS) - 22, round(FY + 453 * SS) - 24, 420, 154)

    # Simulated Hyprlock input-field
    ix = round(FX + PX_CARD * SS)
    iy = round(FY + 321 * SS)
    _draw_rrect(cr, ix, iy, 432, 43, 21)
    cr.set_source_rgba(1, 1, 1, 0.94); cr.fill_preserve()
    cr.set_line_width(2.0); cr.set_source_rgb(*exp_end); cr.stroke()
    _draw_text(cr, "Speak passphrase to resume realm...", ix + 18, iy + 21.5, f"{FONT_MONO} SemiBold 9.8", (*ink_muted, 0.80), "left", "center")

    _atomic_write_png(surf, out_path)


def generate_static(theme, force=False, preset=None):
    os.makedirs(CACHE_DIR, exist_ok=True)
    if preset is None:
        preset = get_active_preset()
    if preset == "minimal":
        char_src = CHAR_SRC_PATHS["minimal"]
        char_mtime = int(os.stat(char_src).st_mtime) if os.path.isfile(char_src) else 0
        sig_str = f"min-dragon-v1:{char_mtime}"
        sig = hashlib.sha256(sig_str.encode("utf-8")).hexdigest()[:16]
        out_png = os.path.join(CACHE_DIR, "lock-min-stage-bg.png")
        cur_sig = ""
        if os.path.isfile(STATIC_SIG_FILE):
            try:
                cur_sig = open(STATIC_SIG_FILE, "r", encoding="utf-8").read().strip()
            except OSError:
                pass
        if not force and os.path.isfile(out_png) and cur_sig == sig:
            return
        _render_minimal_stage_bg()
        with open(STATIC_SIG_FILE, "w", encoding="utf-8") as fh:
            fh.write(sig)
        return
    char_src = CHAR_SRC_PATHS.get(preset, CHAR_SRC_PATHS["beast"])
    char_mtime = 0
    if os.path.isfile(char_src):
        try:
            char_mtime = int(os.stat(char_src).st_mtime)
        except OSError:
            pass
    sig_str = f"rpg-plmlock-v2-1x:{preset}:{char_mtime}"
    sig = hashlib.sha256(sig_str.encode("utf-8")).hexdigest()[:16]
    needed = ("lock-rpg-stage-bg.png",)
    all_exist = all(os.path.isfile(os.path.join(CACHE_DIR, n)) for n in needed)
    cur_sig = ""
    if os.path.isfile(STATIC_SIG_FILE):
        try:
            cur_sig = open(STATIC_SIG_FILE, "r", encoding="utf-8").read().strip()
        except OSError:
            pass
    if not force and all_exist and cur_sig == sig:
        return

    render_stage_bg(preset=preset)
    with open(STATIC_SIG_FILE, "w", encoding="utf-8") as fh:
        fh.write(sig)


def prepare(force=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    if not os.path.isfile(os.path.join(CACHE_DIR, "avatar")):
        try:
            if SCRIPTS_DIR not in sys.path:
                sys.path.insert(0, SCRIPTS_DIR)
            import ronan_common
            ronan_common.sync_avatar_cache()
        except Exception:
            pass

    wp = ""
    wp_state = os.path.expanduser("~/.config/ronan-shell/current-wallpaper")
    if os.path.isfile(wp_state):
        wp = open(wp_state, "r", encoding="utf-8").read().strip()
    if not wp or not os.path.isfile(wp):
        wp = "/usr/share/backgrounds/mate/abstract/Arc-Colors-Transparent-Wallpaper.png"
    dst_wp = os.path.join(CACHE_DIR, "lock-wallpaper")
    wp_sig_file = os.path.join(CACHE_DIR, "lock-wallpaper.sig")
    if os.path.isfile(wp):
        try:
            st = os.stat(wp)
            wp_sig = f"{wp}:{st.st_size}:{int(st.st_mtime)}:1920x1200"
        except OSError:
            wp_sig = wp
        cur_wp_sig = ""
        if os.path.isfile(wp_sig_file):
            try:
                cur_wp_sig = open(wp_sig_file, "r", encoding="utf-8").read().strip()
            except OSError:
                pass
        if not os.path.isfile(dst_wp) or cur_wp_sig != wp_sig:
            try:
                im = Image.open(wp).convert("RGB")
                if im.width > W or im.height > H:
                    sc = max(W / im.width, H / im.height)
                    im = im.resize((int(round(im.width * sc)), int(round(im.height * sc))), Image.Resampling.LANCZOS)
                    ox, oy = max(0, (im.width - W) // 2), max(0, (im.height - H) // 2)
                    im = im.crop((ox, oy, ox + W, oy + H))
                tmp_wp = f"{dst_wp}.{os.getpid()}.tmp"
                im.save(tmp_wp, format="PNG", compress_level=2)
                os.replace(tmp_wp, dst_wp)
            except Exception:
                shutil.copy2(wp, dst_wp)
            with open(wp_sig_file, "w", encoding="utf-8") as fh:
                fh.write(wp_sig)

    _, theme = resolve_active_theme()
    preset = get_active_preset()
    need_conf = not os.path.isfile(HYPRLOCK_CONF)
    if not need_conf:
        try:
            conf_txt = open(HYPRLOCK_CONF, "r", encoding="utf-8").read()
            marker = "lock-min-stage-bg.png" if preset == "minimal" else "lock-rpg-stage-bg.png"
            need_conf = (
                (marker not in conf_txt)
                or (f"# preset={preset}" not in conf_txt)
                or ("animation = inputFieldDots, 0" not in conf_txt)
            )
        except OSError:
            need_conf = True
    if need_conf:
        try:
            if SCRIPTS_DIR not in sys.path:
                sys.path.insert(0, SCRIPTS_DIR)
            import ronan_theme
            ronan_theme.apply_hyprlock_theme(theme)
        except Exception:
            pass
    generate_static(theme, force=force, preset=preset)
    render_dynamic_layers(preset=preset)


def main():
    parser = argparse.ArgumentParser(description="Render PlasmaLogin-style RPG assets for Hyprlock")
    parser.add_argument("--static", action="store_true", help="Render static stage backdrop")
    parser.add_argument("--dynamic", action="store_true", help="Render live telemetry, media, and stance layers")
    parser.add_argument("--topbar", action="store_true", help="Fast incremental update of top-right clock/media bar")
    parser.add_argument("--prepare", action="store_true", help="Sync wallpaper, static and dynamic RPG lock assets")
    parser.add_argument("--force", action="store_true", help="Force regenerate cached static stage")
    parser.add_argument("--preview", default="", help="Render full composite preview PNG to path")
    args = parser.parse_args()

    _, theme = resolve_active_theme()
    preset = get_active_preset()
    if args.prepare:
        prepare(force=args.force)
        if args.preview:
            render_preview(args.preview, preset=preset)
    elif args.topbar and not (args.static or args.dynamic or args.preview):
        render_topbar_only(preset=preset)
    else:
        if args.static:
            generate_static(theme, force=args.force, preset=preset)
        if args.dynamic or (not args.static and not args.preview):
            render_dynamic_layers(preset=preset)
        if args.preview:
            generate_static(theme, force=args.force, preset=preset)
            render_dynamic_layers(preset=preset)
            render_preview(args.preview, preset=preset)
    return 0


if __name__ == "__main__":
    sys.exit(main())
