#!/usr/bin/python3
"""Generate 2x supersampled PyCairo Cyber-Futuristic HUD panels for Hyprlock."""
import argparse
import hashlib
import json
import math
import os
import re
import shutil
import socket
import subprocess
import sys
import time

import cairo
import gi

gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Pango, PangoCairo

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))

CACHE_DIR = os.path.expanduser("~/.cache/ronan-shell")
RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
SETTINGS_FILE = os.path.expanduser("~/.config/ronan-shell/shell-settings.json")
ACTIVE_THEME_CACHE = os.path.join(CACHE_DIR, "active-theme.json")
CPU_STATE_FILE = os.path.join(RUNTIME_DIR, "lock-cpu.state")
STATIC_SIG_FILE = os.path.join(CACHE_DIR, "lock-static.sig")
HYPRLOCK_CONF = os.path.expanduser("~/.config/hypr/hyprlock.conf")

FONT_UI = "JetBrainsMono Nerd Font"
SUPERSAMPLE = 2.0

_FALLBACK_THEME = {
    "id": "moonlit-pack",
    "name": "Moonlit Pack",
    "bg_deep": "#080d18",
    "bg_surface": "#0d1524",
    "bg_card": "#121d30",
    "accent": "#00e5ff",
    "secondary": "#f5e6d8",
    "blue": "#60a5fa",
    "green": "#6ee0a8",
    "red": "#ff4d6d",
    "text": "#e6eef8",
    "subtext": "#9bb0cc",
}


def _hex_rgb(val, fallback=(0.0, 0.90, 1.0)):
    if isinstance(val, str) and re.match(r"^#[0-9a-fA-F]{6}$", val.strip()):
        h = val.strip().lstrip("#")
        return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))
    return fallback


def resolve_active_theme():
    """Load active theme & accent quickly from JSON caches without importing GTK3."""
    cfg = {}
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as fh:
                cfg = json.load(fh)
        except (OSError, json.JSONDecodeError):
            cfg = {}
    app = cfg.get("appearance", {}) if isinstance(cfg, dict) else {}

    theme = dict(_FALLBACK_THEME)
    loaded = False
    if os.path.isfile(ACTIVE_THEME_CACHE):
        try:
            with open(ACTIVE_THEME_CACHE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and data.get("bg_deep"):
                theme.update(data)
                loaded = True
        except (OSError, json.JSONDecodeError):
            pass

    if not loaded:
        try:
            if SCRIPTS_DIR not in sys.path:
                sys.path.insert(0, SCRIPTS_DIR)
            import ronan_theme
            theme = dict(ronan_theme.get_theme(app.get("theme")))
        except Exception:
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


def _chamfer_path(cr, x, y, w, h, tl=8.0, tr=22.0, br=8.0, bl=18.0):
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


def _draw_hud_panel(cr, x, y, w, h, tl, tr, br, bl, bg_rgb, border_rgb, slash_rgb, bg_alpha=0.66):
    # Base dark translucent panel
    _chamfer_path(cr, x, y, w, h, tl=tl, tr=tr, br=br, bl=bl)
    cr.set_source_rgba(*bg_rgb, bg_alpha)
    cr.fill_preserve()

    # Subtle cyber scanlines clipped inside panel
    cr.save()
    cr.clip_preserve()
    cr.set_source_rgba(*border_rgb, 0.032)
    cr.set_line_width(1.0)
    sy = y + 3.0
    while sy < y + h:
        cr.move_to(x, sy)
        cr.line_to(x + w, sy)
        sy += 4.0
    cr.stroke()
    cr.restore()

    # Outer soft glow stroke
    cr.set_line_width(4.0)
    cr.set_source_rgba(*border_rgb, 0.18)
    cr.stroke_preserve()

    # Crisp neon inner stroke
    cr.set_line_width(1.4)
    cr.set_source_rgba(*border_rgb, 0.88)
    cr.stroke()

    # Corner bevel accent slashes
    cr.set_line_width(2.2)
    cr.set_line_cap(cairo.LINE_CAP_SQUARE)
    cr.set_source_rgba(*slash_rgb, 0.94)
    if tr >= 12.0:
        cr.move_to(x + w - tr - 14.0, y)
        cr.line_to(x + w - tr, y)
        cr.line_to(x + w, y + tr)
        cr.line_to(x + w, y + tr + 14.0)
    if bl >= 12.0:
        cr.move_to(x, y + h - bl - 14.0)
        cr.line_to(x, y + h - bl)
        cr.line_to(x + bl, y + h)
        cr.line_to(x + bl + 14.0, y + h)
    if tl >= 16.0 and tr == tl:
        cr.move_to(x + tl + 14.0, y)
        cr.line_to(x + tl, y)
        cr.line_to(x, y + tl)
        cr.line_to(x, y + tl + 14.0)
    if br >= 16.0 and tr < 12.0:
        cr.move_to(x + w, y + h - br - 14.0)
        cr.line_to(x + w, y + h - br)
        cr.line_to(x + w - br, y + h)
        cr.line_to(x + w - br - 14.0, y + h)
    cr.stroke()


def _draw_text(cr, text, x, y, font_str, rgba, align="left"):
    layout = PangoCairo.create_layout(cr)
    desc = Pango.FontDescription(font_str)
    layout.set_font_description(desc)
    layout.set_text(text, -1)
    _, ext = layout.get_pixel_extents()
    tx = x
    if align == "center":
        tx = x - ext.width / 2.0
    elif align == "right":
        tx = x - ext.width
    ty = y - ext.height / 2.0
    cr.save()
    cr.move_to(tx, ty)
    cr.set_source_rgba(*rgba)
    PangoCairo.show_layout(cr, layout)
    cr.restore()


def _draw_glow_arc(cr, cx, cy, rad, a0, a1, width, rgb, alpha=0.95):
    cr.new_path()
    cr.arc(cx, cy, rad, a0, a1)
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_width(width + 3.4)
    cr.set_source_rgba(*rgb, alpha * 0.22)
    cr.stroke_preserve()
    cr.set_line_width(width)
    cr.set_source_rgba(*rgb, alpha)
    cr.stroke()


def _draw_seg_bar(cr, x, y, w, h, frac, rgb, segs=14):
    frac = max(0.0, min(1.0, float(frac)))
    gap = 2.0
    cw = (w - gap * (segs - 1)) / segs
    lit = int(round(frac * segs))
    r, g, b = rgb
    for i in range(segs):
        cx = x + i * (cw + gap)
        cr.rectangle(cx, y, cw, h)
        if i < lit:
            cr.set_source_rgba(r, g, b, 0.92)
        else:
            cr.set_source_rgba(r, g, b, 0.16)
        cr.fill()


# ---------------- System Telemetry Collectors ----------------

def _read_cpu_pct():
    def _sample():
        with open("/proc/stat", "r", encoding="utf-8") as fh:
            parts = [int(x) for x in fh.readline().split()[1:8]]
        return parts[3] + parts[4], sum(parts)

    try:
        idle, total = _sample()
        prev_idle = prev_total = None
        if os.path.isfile(CPU_STATE_FILE):
            try:
                p = open(CPU_STATE_FILE, "r", encoding="utf-8").read().strip().split()
                if len(p) == 2:
                    prev_idle, prev_total = int(p[0]), int(p[1])
            except (OSError, ValueError):
                pass
        if prev_total is None or total <= prev_total:
            prev_idle, prev_total = idle, total
            time.sleep(0.08)
            idle, total = _sample()
        os.makedirs(RUNTIME_DIR, exist_ok=True)
        with open(CPU_STATE_FILE, "w", encoding="utf-8") as fh:
            fh.write(f"{idle} {total}\n")
        dt = max(1, total - prev_total)
        di = max(0, idle - prev_idle)
        return max(0.0, min(100.0, 100.0 * (dt - di) / dt))
    except (OSError, ValueError):
        return 0.0


def _read_mem_disk_temp_uptime():
    ram_pct = 0.0
    try:
        tot = avail = 0
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for ln in fh:
                if ln.startswith("MemTotal:"):
                    tot = int(ln.split()[1])
                elif ln.startswith("MemAvailable:"):
                    avail = int(ln.split()[1])
        if tot > 0:
            ram_pct = max(0.0, min(100.0, 100.0 * (tot - avail) / tot))
    except OSError:
        pass

    disk_pct = 0.0
    try:
        st = os.statvfs("/")
        total_blk = st.f_blocks
        avail_blk = st.f_bavail
        if total_blk > 0:
            disk_pct = max(0.0, min(100.0, 100.0 * (total_blk - avail_blk) / total_blk))
    except OSError:
        pass

    temp_c = None
    temps = {}
    for entry in sorted(os.listdir("/sys/class/hwmon")) if os.path.isdir("/sys/class/hwmon") else []:
        base = os.path.join("/sys/class/hwmon", entry)
        try:
            name = open(os.path.join(base, "name"), "r", encoding="utf-8").read().strip()
            val = int(open(os.path.join(base, "temp1_input"), "r", encoding="utf-8").read().strip()) / 1000.0
            temps[name] = val
        except (OSError, ValueError):
            pass
    for key in ("k10temp", "coretemp", "zenpower", "amdgpu", "acpitz"):
        if key in temps:
            temp_c = temps[key]
            break

    up_str = "?"
    try:
        secs = int(float(open("/proc/uptime", "r", encoding="utf-8").read().split()[0]))
        d = secs // 86400
        h = (secs % 86400) // 3600
        m = (secs % 3600) // 60
        if d > 0:
            up_str = f"{d}d {h}h"
        elif h > 0:
            up_str = f"{h}h {m:02d}m"
        else:
            up_str = f"{m}m"
    except (OSError, ValueError):
        pass

    kver = os.uname().release.split("-")[0]
    return ram_pct, disk_pct, temp_c, up_str, kver


def _read_net_battery_media():
    ssid = ""
    ip_addr = "--"
    if shutil.which("iwgetid"):
        try:
            ssid = subprocess.check_output(["iwgetid", "-r"], text=True, stderr=subprocess.DEVNULL, timeout=1).strip()
        except Exception:
            ssid = ""
    if not ssid and shutil.which("nmcli"):
        try:
            out = subprocess.check_output(
                ["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=1,
            )
            for ln in out.splitlines():
                if ln.startswith("yes:"):
                    ssid = ln.split(":", 1)[1].strip()
                    break
        except Exception:
            pass

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("1.1.1.1", 80))
            ip_addr = s.getsockname()[0]
    except OSError:
        if shutil.which("ip"):
            try:
                out = subprocess.check_output(["ip", "-4", "-br", "addr", "show", "up"], text=True, timeout=1)
                for ln in out.splitlines():
                    parts = ln.split()
                    if len(parts) >= 3 and parts[0] != "lo":
                        ip_addr = parts[2].split("/")[0]
                        break
            except Exception:
                pass

    bat_cap = None
    bat_state = "AC"
    ps_dir = "/sys/class/power_supply"
    if os.path.isdir(ps_dir):
        for entry in sorted(os.listdir(ps_dir)):
            if entry.startswith("BAT"):
                bdir = os.path.join(ps_dir, entry)
                try:
                    bat_cap = int(open(os.path.join(bdir, "capacity"), "r", encoding="utf-8").read().strip())
                    bat_state = open(os.path.join(bdir, "status"), "r", encoding="utf-8").read().strip()
                except (OSError, ValueError):
                    pass
                break

    media_state = "Stopped"
    media_title = ""
    media_artist = ""
    if shutil.which("playerctl"):
        try:
            raw = subprocess.check_output(
                ["playerctl", "metadata", "--format", "{{lc(status)}}\t{{artist}}\t{{title}}"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=0.6,
            ).strip()
            parts = raw.split("\t", 2)
            st_raw = parts[0].strip() if parts else ""
            if st_raw == "playing":
                media_state = "Playing"
            elif st_raw == "paused":
                media_state = "Paused"
            if len(parts) >= 2:
                media_artist = parts[1]
            if len(parts) >= 3:
                media_title = parts[2]
        except Exception:
            pass

    return ssid, ip_addr, bat_cap, bat_state, media_state, media_artist.strip(), media_title.strip()


# ---------------- HUD Panel Renderers ----------------

def render_chrono_hud(theme):
    """560x184 logical top-center cyber visor behind clock + date."""
    surf, cr = _new_surface(560, 184)
    bg = _hex_rgb(theme["bg_deep"])
    acc = _hex_rgb(theme["accent"])
    sec = _hex_rgb(theme["secondary"])
    sub = _hex_rgb(theme["subtext"])

    _draw_hud_panel(cr, 18, 12, 524, 158, tl=22, tr=22, br=10, bl=10, bg_rgb=bg, border_rgb=acc, slash_rgb=sec, bg_alpha=0.60)

    # Top header badge & wing trace
    _draw_text(cr, "CHRONO.00 // TEMPORAL SYNC", 38, 22, f"{FONT_UI} Bold 7.5", (*acc, 0.90))
    _draw_text(cr, "AEGIS.OS · ACTIVE", 522, 22, f"{FONT_UI} Bold 7", (*sub, 0.78), align="right")

    cr.set_line_width(1.0)
    cr.set_source_rgba(*acc, 0.35)
    cr.move_to(38, 32)
    cr.line_to(522, 32)
    cr.stroke()

    # Flanking horizontal reticle wings on left & right of clock
    for sx, dx in ((4, 24), (556, -24)):
        cr.set_line_width(1.6)
        cr.set_source_rgba(*sec, 0.85)
        cr.move_to(sx, 92)
        cr.line_to(sx + dx, 92)
        cr.stroke()
        cr.new_path()
        cr.arc(sx + dx, 92, 3.0, 0, math.tau)
        cr.set_source_rgba(*acc, 0.95)
        cr.fill()

    # Subtle bottom degree ruler ticks
    cr.set_line_width(1.0)
    for x in range(56, 505, 14):
        major = ((x - 56) % 56 == 0)
        cr.set_source_rgba(*acc, 0.55 if major else 0.22)
        th = 6.0 if major else 3.0
        cr.move_to(x, 162 - th)
        cr.line_to(x, 162)
        cr.stroke()

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-chrono-hud.png"))


def render_center_hud(theme):
    """450x340 logical center biometric console behind avatar, labels & input-field."""
    surf, cr = _new_surface(450, 340)
    bg = _hex_rgb(theme["bg_deep"])
    acc = _hex_rgb(theme["accent"])
    sec = _hex_rgb(theme["secondary"])
    sub = _hex_rgb(theme["subtext"])
    grn = _hex_rgb(theme["green"])

    _draw_hud_panel(cr, 10, 6, 430, 326, tl=10, tr=30, br=10, bl=24, bg_rgb=bg, border_rgb=acc, slash_rgb=sec, bg_alpha=0.66)

    # Header bar
    _draw_text(cr, "AUTH.01 // BIOMETRIC SECURITY GATE", 26, 20, f"{FONT_UI} Bold 7.5", (*acc, 0.94))
    _draw_text(cr, "SEC.LVL-04 ●", 408, 20, f"{FONT_UI} Bold 7", (*grn, 0.92), align="right")

    cr.set_line_width(1.0)
    cr.set_source_rgba(*acc, 0.34)
    cr.move_to(26, 33)
    cr.line_to(418, 33)
    cr.stroke()

    # Triple concentric orbital reticle centered at (225, 106) -> matches avatar pos=(0, 8) inside panel pos=(0, -56)
    cx, cy = 225.0, 106.0
    cr.new_path()
    cr.arc(cx, cy, 52.0, 0, math.tau)
    cr.set_line_width(1.2)
    cr.set_source_rgba(*acc, 0.32)
    cr.stroke()

    # Dual glowing plasma arcs
    _draw_glow_arc(cr, cx, cy, 59.0, -math.pi * 0.85, -math.pi * 0.15, 2.4, acc, 0.92)
    _draw_glow_arc(cr, cx, cy, 59.0, math.pi * 0.15, math.pi * 0.85, 2.4, sec, 0.90)

    # Compass tick ring
    cr.set_line_width(1.2)
    for i in range(36):
        ang = i * (math.tau / 36.0)
        major = (i % 3 == 0)
        r0 = 64.5
        r1 = 69.5 if major else 67.0
        cr.set_source_rgba(*acc, 0.72 if major else 0.28)
        cr.move_to(cx + math.cos(ang) * r0, cy + math.sin(ang) * r0)
        cr.line_to(cx + math.cos(ang) * r1, cy + math.sin(ang) * r1)
        cr.stroke()

    # Horizontal targeting wings flanking reticle
    cr.set_line_width(1.2)
    cr.set_source_rgba(*acc, 0.48)
    cr.move_to(28, cy)
    cr.line_to(146, cy)
    cr.move_to(304, cy)
    cr.line_to(422, cy)
    cr.stroke()
    _draw_text(cr, "ID // VERIFIED", 32, cy - 10, f"{FONT_UI} Bold 6.5", (*sub, 0.85))
    _draw_text(cr, "PAM // SHIELD", 418, cy - 10, f"{FONT_UI} Bold 6.5", (*sub, 0.85), align="right")

    # Outer tactical bracket framing hyprlock input-field at local_y=243..289
    _chamfer_path(cr, 50, 238, 350, 56, tl=8, tr=12, br=8, bl=12)
    cr.set_source_rgba(*acc, 0.06)
    cr.fill_preserve()
    cr.set_line_width(1.0)
    cr.set_source_rgba(*acc, 0.42)
    cr.stroke()

    # Micro footer key legend
    _draw_text(cr, "[ ESC // CLEAR ]", 54, 311, f"{FONT_UI} Bold 7", (*sub, 0.76))
    _draw_text(cr, "[ ENTER // DECRYPT ]", 396, 311, f"{FONT_UI} Bold 7", (*acc, 0.86), align="right")

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-center-hud.png"))


def render_bottom_hud(theme):
    """576x76 logical bottom power matrix behind 4 hyprlock power buttons."""
    surf, cr = _new_surface(576, 76)
    bg = _hex_rgb(theme["bg_deep"])
    acc = _hex_rgb(theme["accent"])
    sec = _hex_rgb(theme["secondary"])
    blue = _hex_rgb(theme["blue"])
    red = _hex_rgb(theme["red"])

    _draw_hud_panel(cr, 6, 4, 564, 68, tl=16, tr=16, br=8, bl=8, bg_rgb=bg, border_rgb=acc, slash_rgb=sec, bg_alpha=0.70)

    _draw_text(cr, "PWR.04 // TACTICAL POWER MATRIX", 26, 17, f"{FONT_UI} Bold 7", (*acc, 0.90))
    _draw_text(cr, "CLICK TO EXECUTE · PASSWORD TO UNLOCK", 550, 17, f"{FONT_UI} 6.5", (*_hex_rgb(theme["subtext"]), 0.72), align="right")

    # Subtle outer chamfer frame behind each of the 4 button hitboxes (center_x = 90, 222, 354, 486; y = 31..67)
    btn_specs = (
        (90, blue),
        (222, acc),
        (354, sec),
        (486, red),
    )
    for cx, col in btn_specs:
        bx = cx - 61
        _chamfer_path(cr, bx, 31, 122, 36, tl=6, tr=6, br=6, bl=6)
        cr.set_source_rgba(*col, 0.08)
        cr.fill_preserve()
        cr.set_line_width(1.2)
        cr.set_source_rgba(*col, 0.45)
        cr.stroke()

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-bottom-hud.png"))


def render_left_hud(theme):
    """396x192 logical top-left live reactor + telemetry panel."""
    surf, cr = _new_surface(396, 192)
    bg = _hex_rgb(theme["bg_deep"])
    acc = _hex_rgb(theme["accent"])
    sec = _hex_rgb(theme["secondary"])
    grn = _hex_rgb(theme["green"])
    red = _hex_rgb(theme["red"])
    txt = _hex_rgb(theme["text"])
    sub = _hex_rgb(theme["subtext"])

    _draw_hud_panel(cr, 4, 4, 388, 184, tl=8, tr=26, br=8, bl=20, bg_rgb=bg, border_rgb=acc, slash_rgb=sec, bg_alpha=0.66)

    cpu_pct = _read_cpu_pct()
    ram_pct, disk_pct, temp_c, up_str, kver = _read_mem_disk_temp_uptime()
    temp_val = temp_c if temp_c is not None else 45.0
    temp_frac = max(0.0, min(1.0, (temp_val - 25.0) / 70.0))
    temp_col = red if temp_val >= 82 else (sec if temp_val >= 68 else acc)

    _draw_text(cr, "SYS.01 // REACTOR ●", 18, 18, f"{FONT_UI} Bold 8", (*acc, 0.96))
    _draw_text(cr, f"󰣇 ARCH · {kver} · UP {up_str}", 368, 18, f"{FONT_UI} 7", (*sub, 0.90), align="right")

    cr.set_line_width(1.0)
    cr.set_source_rgba(*acc, 0.28)
    cr.move_to(18, 30)
    cr.line_to(368, 30)
    cr.stroke()

    # 3-ring concentric reactor gauge
    rcx, rcy = 76.0, 102.0
    for rad, wid, frac, col in (
        (46.0, 4.6, cpu_pct / 100.0, acc),
        (35.0, 4.0, ram_pct / 100.0, sec),
        (24.5, 3.4, disk_pct / 100.0, grn),
    ):
        cr.new_path()
        cr.arc(rcx, rcy, rad, 0, math.tau)
        cr.set_line_width(wid)
        cr.set_source_rgba(*col, 0.14)
        cr.stroke()
        _draw_glow_arc(cr, rcx, rcy, rad, -math.pi / 2.0, -math.pi / 2.0 + max(0.08, frac * math.tau), wid, col, 0.95)

    _draw_text(cr, f"{int(round(cpu_pct))}%", rcx, rcy - 5, f"{FONT_UI} Bold 11", (*txt, 0.98), align="center")
    _draw_text(cr, "CPU", rcx, rcy + 10, f"{FONT_UI} Bold 6.5", (*acc, 0.90), align="center")

    # 4 segmented bars on right
    bx = 144.0
    bw = 232.0
    temp_disp = f"{int(round(temp_c))}°C" if temp_c is not None else "--°C"
    rows = (
        ("CPU", cpu_pct / 100.0, f"{int(round(cpu_pct)):2d}%", acc),
        ("RAM", ram_pct / 100.0, f"{int(round(ram_pct)):2d}%", sec),
        ("TMP", temp_frac, temp_disp, temp_col),
        ("DSK", disk_pct / 100.0, f"{int(round(disk_pct)):2d}%", grn),
    )
    for idx, (lbl, frac, val_str, col) in enumerate(rows):
        ry = 48.0 + idx * 27.0
        _draw_text(cr, lbl, bx, ry, f"{FONT_UI} Bold 7.5", (*col, 0.95))
        _draw_text(cr, val_str, bx + bw, ry, f"{FONT_UI} Bold 7.5", (*txt, 0.94), align="right")
        _draw_seg_bar(cr, bx, ry + 8.0, bw, 5.5, frac, col, segs=16)

    _draw_text(cr, "NODE // NIRI.WAYLAND · TELEMETRY LIVE", 26, 173, f"{FONT_UI} 6.8", (*sub, 0.80))

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-left-hud.png"))


def render_right_hud(theme):
    """396x192 logical top-right live uplink, battery & audio spectrum panel."""
    surf, cr = _new_surface(396, 192)
    bg = _hex_rgb(theme["bg_deep"])
    acc = _hex_rgb(theme["accent"])
    sec = _hex_rgb(theme["secondary"])
    grn = _hex_rgb(theme["green"])
    red = _hex_rgb(theme["red"])
    txt = _hex_rgb(theme["text"])
    sub = _hex_rgb(theme["subtext"])

    _draw_hud_panel(cr, 4, 4, 388, 184, tl=26, tr=8, br=20, bl=8, bg_rgb=bg, border_rgb=acc, slash_rgb=sec, bg_alpha=0.66)

    ssid, ip_addr, bat_cap, bat_state, media_state, artist, title = _read_net_battery_media()

    # Section 1: Network & Battery
    _draw_text(cr, "NET.02 // UPLINK & POWER", 28, 18, f"{FONT_UI} Bold 8", (*acc, 0.96))
    net_lbl = f"󰖩 {ssid[:14]}" if ssid else "󰖪 OFFLINE"
    net_col = grn if ssid else red
    _draw_text(cr, net_lbl, 376, 18, f"{FONT_UI} Bold 7.5", (*net_col, 0.95), align="right")

    _draw_text(cr, f"IPV4 // {ip_addr}", 24, 42, f"{FONT_UI} 7.5", (*sub, 0.90))
    if bat_cap is not None:
        b_col = red if (bat_cap <= 20 and bat_state != "Charging") else (grn if bat_state in ("Charging", "Full") else acc)
        tag = "CHG" if bat_state == "Charging" else ("FULL" if bat_state == "Full" else "BAT")
        _draw_text(cr, f"PWR // {tag} {bat_cap}%", 24, 62, f"{FONT_UI} Bold 7.5", (*b_col, 0.95))
        _draw_seg_bar(cr, 156, 59, 220, 6.0, bat_cap / 100.0, b_col, segs=16)
    else:
        _draw_text(cr, "PWR // AC DIRECT", 24, 62, f"{FONT_UI} Bold 7.5", (*grn, 0.95))
        _draw_seg_bar(cr, 156, 59, 220, 6.0, 1.0, grn, segs=16)

    # Divider
    cr.set_line_width(1.0)
    cr.set_source_rgba(*acc, 0.28)
    cr.move_to(18, 86)
    cr.line_to(376, 86)
    cr.stroke()

    # Section 2: Audio Media & Waveform
    _draw_text(cr, "AUDIO.03 // MEDIA STREAM", 24, 102, f"{FONT_UI} Bold 8", (*sec, 0.96))
    st_tag = "ACTIVE ●" if media_state == "Playing" else ("PAUSED ❚❚" if media_state == "Paused" else "STANDBY ○")
    st_col = grn if media_state == "Playing" else (sec if media_state == "Paused" else sub)
    _draw_text(cr, st_tag, 376, 102, f"{FONT_UI} Bold 7", (*st_col, 0.94), align="right")

    if media_state in ("Playing", "Paused") and (title or artist):
        track = f"{artist} — {title}" if artist else title
        if len(track) > 36:
            track = track[:35] + "…"
        _draw_text(cr, f"󰎈 {track}", 24, 124, f"{FONT_UI} Bold 7.5", (*txt, 0.95))
    else:
        _draw_text(cr, "󰎇 STREAM // STANDBY · NO ACTIVE SOURCE", 24, 124, f"{FONT_UI} 7.2", (*sub, 0.82))

    # 22-bar cyber spectrum visualization
    bars = 22
    bx0, by0, bw, bh = 24.0, 140.0, 344.0, 30.0
    gap = 4.0
    bar_w = (bw - gap * (bars - 1)) / bars
    phase = int(time.time() // 4)
    seed = hashlib.md5(f"{title}:{phase}".encode("utf-8")).digest()
    for i in range(bars):
        if media_state == "Playing":
            lv = 0.28 + 0.72 * ((seed[i % len(seed)] / 255.0) * 0.7 + 0.3 * abs(math.sin(i * 0.55 + phase)))
            col = acc if i < bars // 2 else sec
            al = 0.92
        elif media_state == "Paused":
            lv = 0.16 + 0.22 * abs(math.sin(i * 0.5))
            col = sec
            al = 0.55
        else:
            lv = 0.10 + 0.12 * abs(math.sin(i * 0.45))
            col = acc
            al = 0.26
        hh = max(3.0, bh * lv)
        rx = bx0 + i * (bar_w + gap)
        ry = by0 + bh - hh
        cr.rectangle(rx, ry, bar_w, hh)
        cr.set_source_rgba(*col, al)
        cr.fill()

    _atomic_write_png(surf, os.path.join(CACHE_DIR, "lock-right-hud.png"))


# ---------------- Composite Preview Renderer ----------------

def _load_pixbuf_into_rect(cr, path, x, y, w, h, circle=False):
    if not os.path.isfile(path):
        return
    try:
        gi.require_version("Gdk", "3.0")
        gi.require_version("GdkPixbuf", "2.0")
        from gi.repository import Gdk, GdkPixbuf
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
        pw, ph = pb.get_width(), pb.get_height()
        scale = max(w / pw, h / ph)
        nw, nh = pw * scale, ph * scale
        ox, oy = x + (w - nw) / 2.0, y + (h - nh) / 2.0
        cr.save()
        if circle:
            cr.new_path()
            cr.arc(x + w / 2.0, y + h / 2.0, min(w, h) / 2.0, 0, math.tau)
            cr.clip()
        else:
            cr.rectangle(x, y, w, h)
            cr.clip()
        cr.translate(ox, oy)
        cr.scale(scale, scale)
        Gdk.cairo_set_source_pixbuf(cr, pb, 0, 0)
        cr.paint()
        cr.restore()
    except Exception:
        pass


def render_preview(out_path, theme):
    """Render full 1536x960 logical (1920x1200 @1.25x) composite preview matching hyprlock layout."""
    w, h = 1536, 960
    surf, cr = _new_surface(w, h, scale=1.25)

    # Background darkened wallpaper
    wp = os.path.join(CACHE_DIR, "lock-wallpaper")
    cr.set_source_rgba(*_hex_rgb(theme["bg_deep"]), 1.0)
    cr.paint()
    _load_pixbuf_into_rect(cr, wp, 0, 0, w, h, circle=False)
    cr.set_source_rgba(0.03, 0.05, 0.09, 0.50)
    cr.rectangle(0, 0, w, h)
    cr.fill()

    def _draw_png(name, px, py, pw, ph):
        fpath = os.path.join(CACHE_DIR, name)
        if not os.path.isfile(fpath):
            return
        im = cairo.ImageSurface.create_from_png(fpath)
        cr.save()
        cr.translate(px, py)
        cr.scale(pw / im.get_width(), ph / im.get_height())
        cr.set_source_surface(im, 0, 0)
        cr.paint()
        cr.restore()

    # Exact hyprlock.conf positions mapped to 1536x960 logical coords
    _draw_png("lock-left-hud.png", 28, 24, 396, 192)
    _draw_png("lock-right-hud.png", w - 28 - 396, 24, 396, 192)
    _draw_png("lock-chrono-hud.png", w / 2 - 280, (h / 2 - 236) - 92, 560, 184)
    _draw_png("lock-center-hud.png", w / 2 - 225, (h / 2 - (-56)) - 170, 450, 340)
    _draw_png("lock-bottom-hud.png", w / 2 - 288, h - 24 - 76, 576, 76)

    acc = _hex_rgb(theme["accent"])
    txt = _hex_rgb(theme["text"])
    sub = _hex_rgb(theme["subtext"])
    sec = _hex_rgb(theme["secondary"])
    blue = _hex_rgb(theme["blue"])
    red = _hex_rgb(theme["red"])

    # Chronometer text (simulated hyprlock labels)
    now = time.localtime()
    date_txt = time.strftime("%A  //  %d %B %Y", now).upper()
    _draw_text(cr, date_txt, w / 2, h / 2 - 278, f"{FONT_UI} Bold 11.5", (*acc, 0.96), align="center")
    _draw_text(cr, time.strftime("%H:%M", now), w / 2 - 40, h / 2 - 216, f"{FONT_UI} ExtraBold 72", (*txt, 0.98), align="center")
    _draw_text(cr, time.strftime(":%S", now), w / 2 + 166, h / 2 - 228, f"{FONT_UI} Bold 22", (*acc, 0.95), align="center")
    _draw_text(cr, f"{time.tzname[0]} · SYNC", w / 2 + 166, h / 2 - 198, f"{FONT_UI} Bold 9.5", (*sub, 0.85), align="center")

    # Center avatar & labels & input field
    av_path = os.path.join(CACHE_DIR, "avatar")
    av_x, av_y = w / 2 - 48, (h / 2 - 8) - 48
    _load_pixbuf_into_rect(cr, av_path, av_x, av_y, 96, 96, circle=True)
    cr.new_path()
    cr.arc(w / 2, h / 2 - 8, 48, 0, math.tau)
    cr.set_line_width(2.2)
    cr.set_source_rgba(*acc, 0.95)
    cr.stroke()

    _draw_text(cr, f"OPERATOR // {os.environ.get('USER', 'user')}", w / 2, h / 2 + 72, f"{FONT_UI} Bold 13", (*txt, 0.96), align="center")
    _draw_text(cr, "󰌾  SESSION ENCRYPTED · AWAITING KEY", w / 2, h / 2 + 96, f"{FONT_UI} 9.5", (*acc, 0.82), align="center")

    ix, iy, iw, ih = w / 2 - 168, (h / 2 + 152) - 23, 336, 46
    _chamfer_path(cr, ix, iy, iw, ih, tl=6, tr=6, br=6, bl=6)
    cr.set_source_rgba(*_hex_rgb(theme["bg_card"]), 0.88)
    cr.fill_preserve()
    cr.set_line_width(2.0)
    cr.set_source_rgba(*acc, 0.82)
    cr.stroke()
    _draw_text(cr, "󰌋  ENTER PASSKEY...", w / 2, h / 2 + 152, f"{FONT_UI} 11", (*sub, 0.88), align="center")

    # Bottom tactical power labels (y = h - 33 - 18 = h - 51)
    for dx, col, lbl in (
        (-198, blue, "󰤄 SLEEP"),
        (-66, acc, "󰋊 HIBERNATE"),
        (66, sec, "󰜉 REBOOT"),
        (198, red, "󰐥 POWEROFF"),
    ):
        _draw_text(cr, lbl, w / 2 + dx, h - 51, f"{FONT_UI} Bold 10.5", (*col, 0.98), align="center")

    _atomic_write_png(surf, out_path)


def generate_static(theme, force=False):
    os.makedirs(CACHE_DIR, exist_ok=True)
    sig_str = f"{theme.get('name')}:{theme.get('accent')}:{theme.get('secondary')}:{theme.get('bg_deep')}"
    sig = hashlib.sha256(sig_str.encode("utf-8")).hexdigest()[:16]
    needed = ("lock-chrono-hud.png", "lock-center-hud.png", "lock-bottom-hud.png")
    all_exist = all(os.path.isfile(os.path.join(CACHE_DIR, n)) for n in needed)
    cur_sig = ""
    if os.path.isfile(STATIC_SIG_FILE):
        try:
            cur_sig = open(STATIC_SIG_FILE, "r", encoding="utf-8").read().strip()
        except OSError:
            pass
    if not force and all_exist and cur_sig == sig:
        return

    render_chrono_hud(theme)
    render_center_hud(theme)
    render_bottom_hud(theme)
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
    if os.path.isfile(wp):
        need_copy = not os.path.isfile(dst_wp)
        if not need_copy:
            try:
                s1, s2 = os.stat(wp), os.stat(dst_wp)
                need_copy = (s1.st_size != s2.st_size) or (int(s1.st_mtime) != int(s2.st_mtime))
            except OSError:
                need_copy = True
        if need_copy:
            shutil.copy2(wp, dst_wp)

    _, theme = resolve_active_theme()
    if not os.path.isfile(HYPRLOCK_CONF):
        try:
            if SCRIPTS_DIR not in sys.path:
                sys.path.insert(0, SCRIPTS_DIR)
            import ronan_theme
            ronan_theme.apply_hyprlock_theme(theme)
        except Exception:
            pass
    generate_static(theme, force=force)
    render_left_hud(theme)
    render_right_hud(theme)


def main():
    parser = argparse.ArgumentParser(description="Render 2x Cyber HUD assets for Hyprlock")
    parser.add_argument("--static", action="store_true", help="Render static HUD panels")
    parser.add_argument("--dynamic", action="store_true", help="Render live telemetry & media HUD panels")
    parser.add_argument("--prepare", action="store_true", help="Sync avatar, wallpaper, static and dynamic HUD panels")
    parser.add_argument("--force", action="store_true", help="Force regenerate cached static panels")
    parser.add_argument("--preview", default="", help="Render full composite preview PNG to path")
    args = parser.parse_args()

    _, theme = resolve_active_theme()
    if args.prepare:
        prepare(force=args.force)
    else:
        if args.static:
            generate_static(theme, force=args.force)
        if args.dynamic or (not args.static and not args.preview):
            render_left_hud(theme)
            render_right_hud(theme)
        if args.preview:
            generate_static(theme, force=args.force)
            render_left_hud(theme)
            render_right_hud(theme)
            render_preview(args.preview, theme)
    return 0


if __name__ == "__main__":
    sys.exit(main())
