#!/usr/bin/python3
"""Build crisp native 64x64 pixel-art animated XCursor theme `Ronan-Fursona` (15 states incl. zoom)."""
import argparse
import importlib.util
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_mod(alias, filename):
    path = os.path.join(SCRIPTS_DIR, filename)
    spec = importlib.util.spec_from_file_location(alias, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_XC = _load_mod("curskin_to_xcursor", "curskin-to-xcursor.py")
_SMOOTH = _load_mod("build_fursona_cursor", "build-fursona-cursor.py")

SIZES = _XC.SIZES
STATE_MAP = dict(_XC.STATE_MAP)
STATE_MAP["ZOOM_IN"] = ("zoom-in", ["zoom_in"])
STATE_MAP["ZOOM_OUT"] = ("zoom-out", ["zoom_out"])

WORK_PX = 64

INK = (24, 28, 44, 255)
CYAN = (56, 216, 245, 255)
CYAN_LT = (186, 246, 255, 255)
COBALT = (30, 96, 208, 255)
GOLD = (246, 201, 69, 255)
GOLD_DK = (196, 134, 30, 255)
WHITE = (248, 251, 255, 255)
CRIMSON = (234, 52, 86, 255)
CRIMSON_LT = (255, 102, 130, 255)
GLASS_BG = (18, 42, 76, 205)

FURSONA_PALETTE = np.array(
    [
        [24, 28, 44],     # dark ink outline
        [48, 42, 54],     # charcoal shadow
        [146, 108, 64],   # tan fur deep shadow
        [182, 144, 92],   # tan fur shadow
        [206, 168, 112],  # sandy-tan fur mid
        [228, 194, 136],  # sandy-tan fur light
        [250, 250, 254],  # pure white fur
        [210, 224, 244],  # cool ice-white shadow
        [164, 198, 232],  # pale ice-blue inner ear shadow
        [252, 226, 128],  # blonde hair highlight
        [242, 198, 86],   # golden-blonde hair
        [214, 158, 52],   # golden-blonde hair shadow
        [124, 234, 252],  # cyan horn highlight
        [46, 198, 240],   # cyan horn / cheek mark / cyan eye
        [28, 128, 218],   # mid cobalt horn
        [22, 74, 168],    # deep cobalt horn
        [248, 208, 66],   # collar / amber eye bright
        [222, 152, 34],   # amber eye / collar shade
        [182, 194, 214],  # silver ring light
        [128, 142, 166],  # silver ring shadow
        [236, 108, 114],  # tongue pink
        [176, 62, 76],    # dark mouth interior
        [128, 212, 250],  # sweatdrop / wing pale blue
    ],
    dtype=np.float32,
)


def _pixelize_sprite(rgba_img, target_h):
    """Downsample sprite using premultiplied alpha + thin-ink preservation for crisp pixel art."""
    w, h = rgba_img.size
    target_w = max(8, int(round(w * (target_h / max(1, h)))))

    arr = np.array(rgba_img.convert("RGBA"), dtype=np.float32)
    a = arr[:, :, 3:4] / 255.0
    premult = arr.copy()
    premult[:, :, :3] *= a

    ch_imgs = [
        Image.fromarray(np.clip(premult[:, :, c], 0, 255).astype(np.uint8), mode="L").resize(
            (target_w, target_h), Image.Resampling.BOX
        )
        for c in range(4)
    ]
    small = np.stack([np.array(ci, dtype=np.float32) for ci in ch_imgs], axis=2)

    sa = small[:, :, 3]
    fg = sa >= 120.0
    rgb = np.zeros((target_h, target_w, 3), dtype=np.float32)
    nz = sa > 1.0
    rgb[nz] = np.clip((small[nz, :3] * 255.0) / sa[nz, None], 0.0, 255.0)

    # Quantize foreground pixels onto crisp limited fursona palette
    flat_rgb = rgb.reshape(-1, 3)
    dists = np.sum((flat_rgb[:, None, :] - FURSONA_PALETTE[None, :, :]) ** 2, axis=2)
    nearest_idx = np.argmin(dists, axis=1)
    quant_rgb = FURSONA_PALETTE[nearest_idx].reshape(target_h, target_w, 3).astype(np.uint8)

    # Preserve crisp thin dark ink lines (e.g., dizzy spiral eyes, mouth line, D-ring) from being washed out by BOX
    luma_src = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    src_fg = arr[:, :, 3] >= 120.0
    src_ink = src_fg & (luma_src < 82.0)
    for oy in range(target_h):
        y0 = int(round(oy * h / target_h))
        y1 = max(y0 + 1, int(round((oy + 1) * h / target_h)))
        for ox in range(target_w):
            if not fg[oy, ox]:
                continue
            x0 = int(round(ox * w / target_w))
            x1 = max(x0 + 1, int(round((ox + 1) * w / target_w)))
            sub_fg = src_fg[y0:y1, x0:x1]
            cnt_fg = int(np.sum(sub_fg))
            if cnt_fg > 0:
                cnt_ink = int(np.sum(src_ink[y0:y1, x0:x1]))
                if cnt_ink / cnt_fg >= 0.34:
                    mean_luma = float(np.mean(luma_src[y0:y1, x0:x1][sub_fg]))
                    if mean_luma < 145.0:
                        quant_rgb[oy, ox] = [48, 42, 54] if cnt_ink / cnt_fg < 0.52 else [24, 28, 44]

    out = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    out[fg, :3] = quant_rgb[fg]
    out[fg, 3] = 255

    # Clean stray 1px speckling & purge any residual reddish tint on outermost 1px boundary
    padded_fg = np.pad(fg, 1, constant_values=False)
    nbr_count = (
        padded_fg[:-2, 1:-1].astype(np.uint8)
        + padded_fg[2:, 1:-1].astype(np.uint8)
        + padded_fg[1:-1, :-2].astype(np.uint8)
        + padded_fg[1:-1, 2:].astype(np.uint8)
    )
    out[fg & (nbr_count == 0)] = 0

    fg2 = out[:, :, 3] > 0
    p2 = np.pad(fg2, 1, constant_values=False)
    is_outer = fg2 & ~(p2[:-2, 1:-1] & p2[2:, 1:-1] & p2[1:-1, :-2] & p2[1:-1, 2:])
    red_outer = is_outer & (out[:, :, 0] > out[:, :, 1] + 25) & (out[:, :, 0] > 100) & (out[:, :, 2] < 130)
    out[red_outer] = INK

    return Image.fromarray(out, mode="RGBA")


def _px_canvas():
    return np.zeros((WORK_PX, WORK_PX, 4), dtype=np.uint8)


def _set_px(buf, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < buf.shape[1] and 0 <= iy < buf.shape[0]:
        buf[iy, ix] = col


def _blit_sprite(buf, sprite, cx, cy):
    arr = np.array(sprite, dtype=np.uint8)
    sh, sw, _ = arr.shape
    x0 = int(round(cx - sw / 2))
    y0 = int(round(cy - sh / 2))
    for sy in range(sh):
        dy = y0 + sy
        if dy < 0 or dy >= buf.shape[0]:
            continue
        for sx in range(sw):
            dx = x0 + sx
            if 0 <= dx < buf.shape[1] and arr[sy, sx, 3] > 0:
                buf[dy, dx] = arr[sy, sx]


def _draw_pattern(buf, ox, oy, rows, cmap):
    for ry, row in enumerate(rows):
        for rx, ch in enumerate(row):
            if ch in cmap:
                _set_px(buf, ox + rx, oy + ry, cmap[ch])


def _draw_px_arrow(buf, tx, ty, col=CYAN, compact=False):
    """Crisp pixel-art pointer arrow anchored at top-left (tx, ty)."""
    if compact:
        rows = [
            "X..............",
            "XX.............",
            "XWX............",
            "XWCX...........",
            "XWGCX..........",
            "XWWGCX.........",
            "XWWCGCX........",
            "XWWCCWCX.......",
            "XWCCCCCCX......",
            "XWCXXXXXX......",
            "XXCXCX.........",
            "X.XXCX.........",
            "...XCX.........",
            "....XX.........",
        ]
    else:
        rows = [
            "X..................",
            "XX.................",
            "XWX................",
            "XWWX...............",
            "XWWCX..............",
            "XWWGCX.............",
            "XWWGGCX............",
            "XWWWGCWX...........",
            "XWWCGCCWX..........",
            "XWWCCCCWCX.........",
            "XWCWCWWWWCX........",
            "XWCCCCCCCCX........",
            "XWCXXXXXXXX........",
            "XXCX.XCX...........",
            "X.X..XCCX..........",
            "......XCX..........",
            "......XCX..........",
            ".......XX..........",
        ]
    cmap = {"X": INK, "W": WHITE, "C": col, "G": GOLD}
    _draw_pattern(buf, tx, ty, rows, cmap)


def _draw_px_paw(buf, tx, ty, bounce=0):
    """Crisp pixel-art furry pointing paw anchored at top-left (tx, ty)."""
    rows = [
        ".XXX...............",
        "XWWWX..............",
        "XWWGX..............",
        "XWCGX..............",
        "XWWGXX..XXX........",
        "XWWGXWXWWWWX.......",
        "XWWCXWCWWWWX.......",
        "XWWCCWCCCCWX.......",
        "XWWCCCCCCCCWX......",
        ".XWWCGGGGCCWX......",
        ".XWCCGGGGCCX.......",
        "..XWCCCCCCWX.......",
        "..XWWWWWWWWX.......",
        "...XXXXXXXX........",
    ]
    cmap = {"X": INK, "W": WHITE, "C": CYAN, "G": GOLD}
    _draw_pattern(buf, tx, ty + bounce, rows, cmap)


def _draw_px_qmark(buf, ox, oy, bob=0, col=CYAN):
    rows = [
        "..XXXXXX..",
        ".XCCCCCCX.",
        "XCCXXXXCCX",
        "XX....XCCX",
        ".....XCCX.",
        "....XCCX..",
        "...XCCX...",
        "...XXX....",
        "..........",
        "...XGGX...",
        "...XGGX...",
        "...XXXX...",
    ]
    cmap = {"X": INK, "C": col, "G": GOLD}
    _draw_pattern(buf, ox, oy + bob, rows, cmap)


def _draw_px_ibeam(buf, cx, top_y, bot_y, pulse=False):
    col = CYAN_LT if pulse else CYAN
    for y in (top_y, bot_y):
        for dx in range(-5, 6):
            _set_px(buf, cx + dx, y - 1, INK)
            _set_px(buf, cx + dx, y + 1, INK)
            _set_px(buf, cx + dx, y, WHITE if abs(dx) >= 2 else col)
        _set_px(buf, cx - 6, y, INK)
        _set_px(buf, cx + 6, y, INK)
    for y in range(top_y + 1, bot_y):
        _set_px(buf, cx - 1, y, INK)
        _set_px(buf, cx + 1, y, INK)
        _set_px(buf, cx, y, col)


def _draw_px_forbidden(buf, cx, cy, pulse=False):
    col = CRIMSON_LT if pulse else CRIMSON
    r_out = 9
    for dy in range(-r_out, r_out + 1):
        for dx in range(-r_out, r_out + 1):
            d2 = dx * dx + dy * dy
            if d2 <= 84:
                if d2 >= 62:
                    _set_px(buf, cx + dx, cy + dy, INK)
                elif d2 >= 32:
                    _set_px(buf, cx + dx, cy + dy, col)
                else:
                    _set_px(buf, cx + dx, cy + dy, (22, 28, 44, 215))
    for k in range(-5, 6):
        _set_px(buf, cx + k, cy + k - 1, INK)
        _set_px(buf, cx + k, cy + k + 1, INK)
        _set_px(buf, cx + k - 1, cy + k, INK)
        _set_px(buf, cx + k + 1, cy + k, INK)
    for k in range(-5, 6):
        _set_px(buf, cx + k, cy + k, WHITE)
        if abs(k) <= 4:
            _set_px(buf, cx + k, cy + k + 1, col)


def _draw_px_spinner(buf, cx, cy, step):
    pts = [
        (0, -7), (5, -5), (7, 0), (5, 5),
        (0, 7), (-5, 5), (-7, 0), (-5, -5),
    ]
    n = len(pts)
    for idx, (dx, dy) in enumerate(pts):
        for ox in range(-1, 3):
            for oy in range(-1, 3):
                if (ox in (0, 1) and -1 <= oy <= 2) or (oy in (0, 1) and -1 <= ox <= 2):
                    _set_px(buf, cx + dx + ox, cy + dy + oy, INK)
    for idx, (dx, dy) in enumerate(pts):
        rel = (idx - step) % n
        col = GOLD if rel == 0 else (CYAN_LT if rel == 1 else (CYAN if rel <= 4 else (56, 98, 152, 225)))
        _set_px(buf, cx + dx, cy + dy, col)
        _set_px(buf, cx + dx + 1, cy + dy, col)
        _set_px(buf, cx + dx, cy + dy + 1, col)
        _set_px(buf, cx + dx + 1, cy + dy + 1, col)


def _draw_px_cardinal_arrow(buf, cx, cy, direction, col=CYAN):
    """Crisp hand-plotted 9px pixel arrow heads in orthogonal & 45-deg diagonal directions."""
    patterns = {
        "R": [
            "XX.......",
            "XCX......",
            "XCCX.....",
            "XCCCX....",
            "XCCCCX...",
            "XCCCX....",
            "XCCX.....",
            "XCX......",
            "XX.......",
        ],
        "L": [
            ".......XX",
            "......XCX",
            ".....XCCX",
            "....XCCCX",
            "...XCCCCX",
            "....XCCCX",
            ".....XCCX",
            "......XCX",
            ".......XX",
        ],
        "U": [
            "....X....",
            "...XCX...",
            "..XCCCX..",
            ".XCCCCCX.",
            "XCCCCCCCX",
            "XXXXXXXXX",
        ],
        "D": [
            "XXXXXXXXX",
            "XCCCCCCCX",
            ".XCCCCCX.",
            "..XCCCX..",
            "...XCX...",
            "....X....",
        ],
        "UL": [
            "XXXXXXX..",
            "XCCCCCX..",
            "XCCCCX...",
            "XCCCX....",
            "XCCX.....",
            "XCX......",
            "XX.......",
        ],
        "UR": [
            "..XXXXXXX",
            "..XCCCCCX",
            "...XCCCCX",
            "....XCCCX",
            ".....XCCX",
            "......XCX",
            ".......XX",
        ],
        "DL": [
            "XX.......",
            "XCX......",
            "XCCX.....",
            "XCCCX....",
            "XCCCCX...",
            "XCCCCCX..",
            "XXXXXXX..",
        ],
        "DR": [
            ".......XX",
            "......XCX",
            ".....XCCX",
            "....XCCCX",
            "...XCCCCX",
            "..XCCCCCX",
            "..XXXXXXX",
        ],
    }
    rows = patterns[direction]
    h = len(rows)
    w = len(rows[0])
    cmap = {"X": INK, "C": col}
    _draw_pattern(buf, int(round(cx - w / 2)), int(round(cy - h / 2)), rows, cmap)


def _draw_px_magnifier(buf, cx, cy, symbol="+", glint_step=0):
    """Draw a crisp 20px-diameter pixel-art magnifying glass at (cx, cy) with '+' or '-' inside lens."""
    r = 10
    # Gold & ink diagonal handle bottom-right
    for i in range(7, 16):
        hx, hy = cx + i, cy + i
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 1), (1, -2)):
            _set_px(buf, hx + ox, hy + oy, INK)
    for i in range(7, 15):
        _set_px(buf, cx + i, cy + i, GOLD)
        _set_px(buf, cx + i - 1, cy + i, GOLD_DK)
        _set_px(buf, cx + i, cy + i - 1, WHITE if i == 8 else GOLD)

    # Outer dark outline -> cyan rim -> tinted glass center
    for dy in range(-r - 1, r + 2):
        for dx in range(-r - 1, r + 2):
            d2 = dx * dx + dy * dy
            if d2 <= 122:
                if d2 >= 92:
                    _set_px(buf, cx + dx, cy + dy, INK)
                elif d2 >= 62:
                    col = CYAN_LT if (dx < -1 and dy < -1) else (COBALT if (dx > 2 and dy > 2) else CYAN)
                    _set_px(buf, cx + dx, cy + dy, col)
                elif d2 >= 52:
                    _set_px(buf, cx + dx, cy + dy, INK)
                else:
                    _set_px(buf, cx + dx, cy + dy, GLASS_BG)

    # Animated diagonal glass glint
    gx = -4 + (glint_step % 6)
    if -4 <= gx <= 3:
        for k in range(3):
            sx, sy = gx + k, -5 + k
            if sx * sx + sy * sy < 44:
                _set_px(buf, cx + sx, cy + sy, (165, 240, 255, 185))

    # Bold outlined '+' or '-' clearly centered in lens
    bar_col = WHITE
    for k in range(-4, 5):
        _set_px(buf, cx + k, cy - 1, INK)
        _set_px(buf, cx + k, cy + 1, INK)
    if symbol == "+":
        for k in range(-4, 5):
            _set_px(buf, cx - 1, cy + k, INK)
            _set_px(buf, cx + 1, cy + k, INK)
    for k in range(-4, 5):
        _set_px(buf, cx + k, cy, bar_col)
    if symbol == "+":
        for k in range(-4, 5):
            _set_px(buf, cx, cy + k, bar_col)


def _draw_px_sparkle(buf, cx, cy, big, col):
    if big:
        rows = [
            "...X...",
            "..XCX..",
            ".XCWCK.",
            "XCCWCCX",
            ".XCWCK.",
            "..XCX..",
            "...X...",
        ]
        cmap = {"X": INK, "K": INK, "C": col, "W": WHITE}
        _draw_pattern(buf, cx - 3, cy - 3, rows, cmap)
    else:
        rows = [
            "..X..",
            ".XCX.",
            "XCWCK",
            ".XCX.",
            "..X..",
        ]
        _draw_pattern(buf, cx - 2, cy - 2, rows, {"X": INK, "K": INK, "C": col, "W": GOLD if col == GOLD else WHITE})


def build_pixel_cursors(sprites):
    """Build all 15 animated 64x64 pixel-art cursors (including zoom-in & zoom-out)."""
    idle = _pixelize_sprite(sprites["idle"], 44)
    thinking = _pixelize_sprite(sprites["thinking"], 44)
    happy = _pixelize_sprite(sprites["happy"], 44)
    dizzy = _pixelize_sprite(sprites["dizzy"], 44)
    worried = _pixelize_sprite(sprites["worried"], 44)
    mini = _pixelize_sprite(sprites["mini"], 26)
    mini_xs = _pixelize_sprite(sprites["mini"], 20)

    cursors = []

    def make_frames(n, draw_fn):
        res = []
        for i in range(n):
            buf = _px_canvas()
            draw_fn(buf, i, n)
            res.append(Image.fromarray(buf, mode="RGBA"))
        return res

    # 1. ARROW (default)
    cursors.append((
        "ARROW",
        make_frames(8, lambda b, i, n: (
            _blit_sprite(b, idle, 40, 42 + (1 if i in (2, 3, 4) else 0)),
            _draw_px_arrow(b, 3, 3, col=CYAN_LT if i in (0, 1) else CYAN, compact=False),
        )),
        3 / WORK_PX,
        3 / WORK_PX,
        105,
    ))

    # 2. WHATSTHIS (help)
    cursors.append((
        "WHATSTHIS",
        make_frames(8, lambda b, i, n: (
            _blit_sprite(b, thinking, 40, 42 + (1 if i in (3, 4) else 0)),
            _draw_px_arrow(b, 3, 3, col=CYAN, compact=True),
            _draw_px_qmark(b, 14, 15, bob=-1 if i in (1, 2, 3) else 0),
        )),
        3 / WORK_PX,
        3 / WORK_PX,
        110,
    ))

    # 3. IBEAM (text)
    cursors.append((
        "IBEAM",
        make_frames(6, lambda b, i, n: (
            _blit_sprite(b, idle, 41, 42 + (1 if i in (2, 3) else 0)),
            _draw_px_ibeam(b, 9, 8, 35, pulse=(i % 3 == 0)),
        )),
        9 / WORK_PX,
        21 / WORK_PX,
        115,
    ))

    # 4. BUSY (progress)
    cursors.append((
        "BUSY",
        make_frames(8, lambda b, i, n: (
            _blit_sprite(b, dizzy, 40 + (1 if i in (1, 2) else (-1 if i in (5, 6) else 0)), 42),
            _draw_px_arrow(b, 3, 3, col=CYAN, compact=True),
            _draw_px_spinner(b, 17, 21, i),
        )),
        3 / WORK_PX,
        3 / WORK_PX,
        85,
    ))

    # 5. WAIT (wait)
    def _wait_frame(b, i, n):
        _blit_sprite(b, mini, 32, 32 + (1 if (i // 2) % 2 else 0))
        ang0 = (i / n) * 2.0 * math.pi
        for k in range(6):
            ang = ang0 + (k * 2.0 * math.pi / 6.0)
            sx = int(round(32 + 23 * math.cos(ang)))
            sy = int(round(32 + 23 * math.sin(ang)))
            _draw_px_sparkle(b, sx, sy, big=(k % 2 == 0), col=CYAN if k % 2 == 0 else GOLD)

    cursors.append(("WAIT", make_frames(8, _wait_frame), 0.50, 0.50, 95))

    # 6. POINTING_HAND (pointer)
    cursors.append((
        "POINTING_HAND",
        make_frames(8, lambda b, i, n: (
            _blit_sprite(b, happy, 40, 42 - (1 if i in (1, 2, 5, 6) else 0)),
            _draw_px_paw(b, 4, 3, bounce=-1 if i in (1, 2) else 0),
        )),
        5 / WORK_PX,
        3 / WORK_PX,
        95,
    ))

    # 7. FORBIDDEN (not-allowed)
    cursors.append((
        "FORBIDDEN",
        make_frames(6, lambda b, i, n: (
            _blit_sprite(b, worried, 40 + (1 if i in (1, 3) else (-1 if i in (2, 4) else 0)), 42),
            _draw_px_forbidden(b, 13, 13, pulse=(i % 3 == 0)),
        )),
        13 / WORK_PX,
        13 / WORK_PX,
        90,
    ))

    # 8. CROSS (crosshair)
    def _cross_frame(b, i, n):
        _blit_sprite(b, mini_xs, 51, 51 + (1 if i in (2, 3) else 0))
        c = 32
        r_arm = 17 if i in (2, 3) else 16
        col = CYAN_LT if i in (0, 1) else CYAN
        for d in range(4, r_arm + 1):
            for ox in (-1, 1):
                _set_px(b, c + ox, c - d, INK)
                _set_px(b, c + ox, c + d, INK)
            for oy in (-1, 1):
                _set_px(b, c - d, c + oy, INK)
                _set_px(b, c + d, c + oy, INK)
        for d in range(4, r_arm + 1):
            _set_px(b, c, c - d, col)
            _set_px(b, c, c + d, col)
            _set_px(b, c - d, c, col)
            _set_px(b, c + d, c, col)
        _set_px(b, c, c, GOLD)

    cursors.append(("CROSS", make_frames(6, _cross_frame), 0.50, 0.50, 110))

    # 9. SIZE_ALL (move)
    def _size_all_frame(b, i, n):
        _blit_sprite(b, mini, 32, 32 + (1 if i in (2, 3) else 0))
        d = 23 if i in (1, 2, 3) else 22
        _draw_px_cardinal_arrow(b, 32 + d, 32, "R", CYAN)
        _draw_px_cardinal_arrow(b, 32 - d, 32, "L", CYAN)
        _draw_px_cardinal_arrow(b, 32, 32 - d, "U", GOLD)
        _draw_px_cardinal_arrow(b, 32, 32 + d, "D", GOLD)

    cursors.append(("SIZE_ALL", make_frames(6, _size_all_frame), 0.50, 0.50, 105))

    # 10..13. Orthogonal & explicit 45-deg diagonal resizes
    resize_cfgs = [
        ("SIZE_HORIZONTAL", (23, 0, "R", CYAN), (-23, 0, "L", GOLD)),
        ("SIZE_VERTICAL", (0, -23, "U", CYAN), (0, 23, "D", GOLD)),
        ("SIZE_BDIAGONAL", (-17, -17, "UL", CYAN), (17, 17, "DR", GOLD)),
        ("SIZE_FDIAGONAL", (17, -17, "UR", CYAN), (-17, 17, "DL", GOLD)),
    ]
    for state, spec1, spec2 in resize_cfgs:
        def _res_fn(b, i, n, s1=spec1, s2=spec2):
            _blit_sprite(b, mini, 32, 32 + (1 if i in (2, 3) else 0))
            step = 1 if i in (1, 2, 3) else 0
            for dx, dy, dir_c, col in (s1, s2):
                sx = dx + (step if dx > 0 else (-step if dx < 0 else 0))
                sy = dy + (step if dy > 0 else (-step if dy < 0 else 0))
                _draw_px_cardinal_arrow(b, 32 + sx, 32 + sy, dir_c, col)

        cursors.append((state, make_frames(6, _res_fn), 0.50, 0.50, 105))

    # 14 & 15. ZOOM_IN and ZOOM_OUT
    for state, sym in (("ZOOM_IN", "+"), ("ZOOM_OUT", "-")):
        def _zoom_fn(b, i, n, s=sym):
            _blit_sprite(b, thinking, 41, 42 + (1 if i in (2, 3) else 0))
            _draw_px_magnifier(b, 14, 14, symbol=s, glint_step=i)

        cursors.append((state, make_frames(6, _zoom_fn), 14 / WORK_PX, 14 / WORK_PX, 115))

    return cursors


def pack_pixel_xcursor(frames, hx_norm, hy_norm, sizes=SIZES, delay_ms=100):
    """Pack XCursor using strict Image.Resampling.NEAREST so pixels stay 100% razor-sharp."""
    chunks = []
    for sz in sizes:
        xhot = max(0, min(sz - 1, int(round(hx_norm * sz))))
        yhot = max(0, min(sz - 1, int(round(hy_norm * sz))))
        for src in frames:
            resized = src.resize((sz, sz), Image.Resampling.NEAREST)
            pixels = _XC._to_premult_argb32_le(resized)
            chunks.append((sz, sz, sz, xhot, yhot, delay_ms, pixels))

    ntoc = len(chunks)
    offset = _XC.XCURSOR_HEADER_SIZE + ntoc * 12
    toc = bytearray()
    body = bytearray()
    for subtype, w, h, xhot, yhot, delay, pixels in chunks:
        toc.extend(struct.pack("<III", _XC.XCURSOR_IMAGE_TYPE, subtype, offset))
        hdr = struct.pack("<IIIIIIIII", 36, _XC.XCURSOR_IMAGE_TYPE, subtype, 1, w, h, xhot, yhot, delay)
        body.extend(hdr)
        body.extend(pixels)
        offset += 36 + len(pixels)

    file_hdr = struct.pack("<4sIII", _XC.XCURSOR_MAGIC, _XC.XCURSOR_HEADER_SIZE, _XC.XCURSOR_VERSION, ntoc)
    return bytes(file_hdr + toc + body)


def compile_pixel_theme(cursors, theme_name, icons_root, preview_png=None):
    theme_dir = os.path.join(icons_root, theme_name)
    if os.path.islink(theme_dir):
        os.unlink(theme_dir)
    cursors_dir = os.path.join(theme_dir, "cursors")
    os.makedirs(cursors_dir, exist_ok=True)

    meta = (
        f"[Icon Theme]\n"
        f"Name={theme_name}\n"
        f"Comment=Authentic 64x64 pixel-art animated fursona XCursor pack (15 states)\n"
        f"Inherits=Rory-Furry,Adwaita\n"
    )
    for fn in ("index.theme", "cursor.theme"):
        with open(os.path.join(theme_dir, fn), "w", encoding="utf-8") as fh:
            fh.write(meta)

    written = []
    for state, frames, hx, hy, delay_ms in cursors:
        mapping = STATE_MAP.get(state)
        if mapping is None:
            continue
        primary, aliases = mapping
        xcur_bytes = pack_pixel_xcursor(frames, hx, hy, sizes=SIZES, delay_ms=delay_ms)
        primary_path = os.path.join(cursors_dir, primary)
        if os.path.islink(primary_path):
            os.unlink(primary_path)
        with open(primary_path, "wb") as fh:
            fh.write(xcur_bytes)
        for alias in aliases:
            alias_path = os.path.join(cursors_dir, alias)
            if os.path.lexists(alias_path):
                os.unlink(alias_path)
            os.symlink(primary, alias_path)
        written.append((state, primary, len(aliases), len(frames), len(xcur_bytes)))

    for alt_root in (os.path.expanduser("~/.icons"), os.path.expanduser("~/.local/share/icons")):
        os.makedirs(alt_root, exist_ok=True)
        alt_link = os.path.join(alt_root, theme_name)
        if os.path.realpath(alt_link) != os.path.realpath(theme_dir):
            if os.path.lexists(alt_link):
                os.unlink(alt_link)
            os.symlink(theme_dir, alt_link)

    if preview_png:
        cell_w, cell_h = 152, 152
        cols = 5
        rows = (len(cursors) + cols - 1) // cols
        sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (12, 20, 32, 255))
        dr = ImageDraw.Draw(sheet)
        for idx, (state, frames, hx, hy, _delay) in enumerate(cursors):
            col = idx % cols
            row = idx // cols
            x0, y0 = col * cell_w, row * cell_h
            dr.rectangle([x0 + 4, y0 + 4, x0 + cell_w - 5, y0 + cell_h - 5], outline=(0, 229, 255, 110))
            thumb = frames[0].resize((96, 96), Image.Resampling.NEAREST)
            ix, iy = x0 + 28, y0 + 16
            sheet.alpha_composite(thumb, (ix, iy))
            px = ix + int(round(hx * 96))
            py = iy + int(round(hy * 96))
            dr.line([(px - 5, py), (px + 5, py)], fill=(255, 77, 109, 240), width=1)
            dr.line([(px, py - 5), (px, py + 5)], fill=(255, 77, 109, 240), width=1)
            dr.text((x0 + 8, y0 + 122), f"{state[:14]} ({len(frames)}f)", fill=(230, 238, 248, 255))
        os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
        sheet.save(preview_png)

    return theme_dir, written


def main():
    parser = argparse.ArgumentParser(description="Build 64x64 pixel-art Ronan-Fursona XCursor theme.")
    parser.add_argument("--sheet", required=True, help="Path to 3x2 magenta-keyed pixel sprite sheet")
    parser.add_argument("--name", default="Ronan-Fursona", help="Target cursor theme name")
    parser.add_argument("--icons-dir", default=os.path.expanduser("~/.local/share/icons"), help="Target icons dir")
    parser.add_argument("--preview", default=None, help="Output 5x3 contact sheet preview PNG")
    parser.add_argument("--debug-sprites", default=None, help="Output extracted pixel sprites debug PNG")
    args = parser.parse_args()

    sprites = _SMOOTH.extract_6_sprites(os.path.expanduser(args.sheet))
    if args.debug_sprites:
        names = ["idle", "thinking", "happy", "dizzy", "worried", "mini"]
        dbg = Image.new("RGBA", (3 * 220, 2 * 220), (14, 22, 34, 255))
        dr = ImageDraw.Draw(dbg)
        for i, nm in enumerate(names):
            cx = (i % 3) * 220
            cy = (i // 3) * 220
            dr.rectangle([cx + 4, cy + 4, cx + 215, cy + 215], outline=(0, 229, 255, 110))
            th = 26 if nm == "mini" else 44
            pix = _pixelize_sprite(sprites[nm], th)
            up = pix.resize((pix.width * 4, pix.height * 4), Image.Resampling.NEAREST)
            dbg.alpha_composite(up, (cx + (220 - up.width) // 2, cy + (220 - up.height) // 2 - 6))
            dr.text((cx + 12, cy + 196), f"{nm} ({pix.width}x{pix.height})", fill=(230, 240, 250, 255))
        os.makedirs(os.path.dirname(os.path.abspath(args.debug_sprites)), exist_ok=True)
        dbg.save(args.debug_sprites)

    cursors = build_pixel_cursors(sprites)
    theme_dir, written = compile_pixel_theme(cursors, args.name, os.path.expanduser(args.icons_dir), preview_png=args.preview)
    print(f"Built pixel-art {args.name} -> {theme_dir} ({len(written)} states)")
    for st, pri, al, nf, nb in written:
        print(f"  {st:16s} -> {pri:12s} ({nf:2d} frames, {al:2d} aliases, {nb // 1024:4d} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
