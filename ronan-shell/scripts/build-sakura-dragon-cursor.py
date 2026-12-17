#!/usr/bin/python3
"""Build animated 64x64 pixel-art XCursor pack `Sakura-Dragon-Pixel` (17 states)."""
import argparse
from collections import deque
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
SIZES = _XC.SIZES
STATE_MAP = dict(_XC.STATE_MAP)
STATE_MAP["UP_ARROW"] = ("up-arrow", ["center_ptr", "context-menu", "up_arrow"])
STATE_MAP["PENCIL"] = ("pencil", ["draft"])
STATE_MAP["ZOOM_IN"] = ("zoom-in", ["zoom_in"])
STATE_MAP["ZOOM_OUT"] = ("zoom-out", ["zoom_out"])

WORK_PX = 64

# Sakura-Pink & Blue-Vine pixel-art icon palette (matching reference screenshot)
PK_INK = (44, 28, 56, 255)
PK_HI = (255, 232, 240, 255)
PK_MID = (255, 181, 203, 255)
PK_SHD = (214, 118, 152, 255)
PK_DARK = (118, 62, 86, 255)
VINE_BLUE = (76, 136, 255, 255)
VINE_LT = (150, 198, 255, 255)
GOLD_NIB = (248, 212, 92, 255)
GLASS_BG = (38, 28, 62, 195)
WHITE = (250, 252, 255, 255)

# Curated 28-color RGB palette matching white-scaled, rainbow-haired, blue-horned dragon
DRAGON_PALETTE = np.array(
    [
        [30, 24, 52],     # deep indigo ink outline
        [48, 40, 74],     # soft indigo line
        [248, 251, 255],  # pure icy white fur/scales
        [218, 234, 252],  # pale ice blue shade
        [176, 206, 240],  # mid ice blue ear/cheek shadow
        [114, 166, 244],  # bright cobalt stripe highlight
        [62, 114, 224],   # cobalt blue stripe / horn bright
        [36, 72, 182],    # deep cobalt horn / heart
        [26, 44, 122],    # dark wing/horn indigo
        [22, 28, 66],     # wing shadow charcoal-blue
        [36, 30, 44],     # black hair root
        [216, 48, 70],    # rainbow crimson red
        [244, 120, 44],   # rainbow orange
        [250, 206, 62],   # rainbow yellow
        [142, 222, 92],   # rainbow lime green tip
        [86, 178, 96],    # green shade
        [230, 68, 112],   # rosy crimson eye
        [170, 38, 78],    # dark rosy eye
        [248, 156, 182],  # soft pink blush / mouth
        [255, 226, 238],  # pastel pink desk highlight
        [244, 178, 204],  # pastel pink desk
        [212, 118, 152],  # pastel pink desk shade
        [128, 194, 252],  # cyan heart glow
        [164, 196, 228],  # neutral cool grey-blue
    ],
    dtype=np.float32,
)


def _find_split_valley(profile, approx_pos, search_radius):
    n = len(profile)
    lo = max(1, int(approx_pos - search_radius))
    hi = min(n - 1, int(approx_pos + search_radius))
    sub = profile[lo:hi]
    if len(sub) == 0:
        return int(approx_pos)
    min_val = np.min(sub)
    candidates = np.where(sub == min_val)[0] + lo
    return int(np.median(candidates))


def _magenta_score(rgb_arr):
    r = rgb_arr[:, :, 0].astype(np.float32)
    g = rgb_arr[:, :, 1].astype(np.float32)
    b = rgb_arr[:, :, 2].astype(np.float32)
    return np.minimum(r, b) - g, np.abs(r - b), r, g, b


def _remove_magenta_bg(cell_img):
    rgb = np.array(cell_img.convert("RGB"), dtype=np.uint8)
    h, w, _ = rgb.shape
    excess, rb_diff, r, g, b = _magenta_score(rgb)

    # Border flood-fill + strict pure-magenta interior holes (preserves rainbow red/pink eyes & pink desk)
    bg_cand = (r > 130) & (b > 130) & (excess > 38) & (rb_diff < 95)
    strict_hole = (r > 170) & (b > 170) & (excess > 68) & (rb_diff < 48)

    bg_mask = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if bg_cand[y, x] and not bg_mask[y, x]:
                bg_mask[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if bg_cand[y, x] and not bg_mask[y, x]:
                bg_mask[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx] and bg_cand[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))

    bg_mask |= strict_hole
    alpha = np.where(bg_mask, 0.0, 255.0).astype(np.float32)

    fg = ~bg_mask
    bg_d1 = (
        np.pad(bg_mask, 1, constant_values=True)[:-2, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[2:, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, :-2]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, 2:]
    )
    ring1 = fg & bg_d1
    r1_d = (
        np.pad(ring1, 1, constant_values=False)[:-2, 1:-1]
        | np.pad(ring1, 1, constant_values=False)[2:, 1:-1]
        | np.pad(ring1, 1, constant_values=False)[1:-1, :-2]
        | np.pad(ring1, 1, constant_values=False)[1:-1, 2:]
    )
    ring2 = fg & r1_d

    fringe1 = ring1 & (excess > 10) & (rb_diff < 110)
    alpha[fringe1] = np.clip(255.0 - excess[fringe1] * 3.5, 0.0, 255.0)

    despill = ring2 & (excess > 6) & (rb_diff < 95)
    out_r, out_g, out_b = r.copy(), g.copy(), b.copy()
    neutral = g[despill] + 6.0
    out_r[despill] = np.minimum(out_r[despill], neutral)
    out_b[despill] = np.minimum(out_b[despill], neutral)

    rgba = np.dstack([out_r, out_g, out_b, alpha]).clip(0, 255).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    bbox = img.getbbox()
    return img.crop(bbox) if bbox else img


def extract_8_sprites(sheet_path):
    """Extract 4x2 sakura dragon sprite sheet into 8 clean RGBA sprites."""
    raw = Image.open(sheet_path).convert("RGB")
    arr = np.array(raw, dtype=np.uint8)
    h, w, _ = arr.shape
    excess, rb_diff, r, g, b = _magenta_score(arr)
    fg = ~((r > 130) & (b > 130) & (excess > 38) & (rb_diff < 95))

    col_prof = fg.sum(axis=0)
    row_prof = fg.sum(axis=1)
    x1 = _find_split_valley(col_prof, w * 0.25, w * 0.09)
    x2 = _find_split_valley(col_prof, w * 0.50, w * 0.09)
    x3 = _find_split_valley(col_prof, w * 0.75, w * 0.09)
    y1 = _find_split_valley(row_prof, h * 0.50, h * 0.12)

    xs = [0, x1, x2, x3, w]
    ys = [0, y1, h]
    names = ["idle", "thinking", "typing", "dizzy", "happy", "worried", "mini", "heart"]
    sprites = {}
    idx = 0
    for ry in range(2):
        for cx in range(4):
            crop = raw.crop((xs[cx], ys[ry], xs[cx + 1], ys[ry + 1]))
            sprites[names[idx]] = _remove_magenta_bg(crop)
            idx += 1
    return sprites


def _pixelize_sprite(rgba_img, max_w, max_h):
    """Premultiplied BOX downsampling + curated palette quantization with thin dark ink survival."""
    w, h = rgba_img.size
    scale = min(max_w / max(1, w), max_h / max(1, h))
    target_w = max(8, int(round(w * scale)))
    target_h = max(8, int(round(h * scale)))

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

    flat_rgb = rgb.reshape(-1, 3)
    dists = np.sum((flat_rgb[:, None, :] - DRAGON_PALETTE[None, :, :]) ** 2, axis=2)
    nearest_idx = np.argmin(dists, axis=1)
    quant_rgb = DRAGON_PALETTE[nearest_idx].reshape(target_h, target_w, 3).astype(np.uint8)

    # Keep ONLY neutral dark outlines crisp; never turn saturated cobalt/indigo blues into black ink
    r_s, g_s, b_s = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    luma_src = 0.299 * r_s + 0.587 * g_s + 0.114 * b_s
    chroma_src = np.maximum(np.maximum(r_s, g_s), b_s) - np.minimum(np.minimum(r_s, g_s), b_s)
    src_fg = arr[:, :, 3] >= 120.0
    src_ink = src_fg & (chroma_src < 42.0) & (luma_src < 68.0)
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
                    if mean_luma < 140.0:
                        quant_rgb[oy, ox] = [30, 24, 52]

    out = np.zeros((target_h, target_w, 4), dtype=np.uint8)
    out[fg, :3] = quant_rgb[fg]
    out[fg, 3] = 255

    # Drop lone speckling
    padded_fg = np.pad(fg, 1, constant_values=False)
    nbr_count = (
        padded_fg[:-2, 1:-1].astype(np.uint8)
        + padded_fg[2:, 1:-1].astype(np.uint8)
        + padded_fg[1:-1, :-2].astype(np.uint8)
        + padded_fg[1:-1, 2:].astype(np.uint8)
    )
    out[fg & (nbr_count == 0)] = 0
    return Image.fromarray(out, mode="RGBA")


def _px_canvas():
    return np.zeros((WORK_PX, WORK_PX, 4), dtype=np.uint8)


def _set_px(buf, x, y, col):
    ix, iy = int(round(x)), int(round(y))
    if 0 <= ix < buf.shape[1] and 0 <= iy < buf.shape[0]:
        buf[iy, ix] = col


def _blit_bottom(buf, sprite, cx, bottom_y):
    """Composite sprite horizontally centered at cx and resting cleanly on bottom_y."""
    arr = np.array(sprite, dtype=np.uint8)
    sh, sw, _ = arr.shape
    x0 = int(round(cx - sw / 2))
    y0 = int(round(bottom_y - sh))
    for sy in range(sh):
        dy = y0 + sy
        if dy < 0 or dy >= buf.shape[0]:
            continue
        for sx in range(sw):
            dx = x0 + sx
            if 0 <= dx < buf.shape[1] and arr[sy, sx, 3] > 0:
                buf[dy, dx] = arr[sy, sx]


def _blit_center(buf, sprite, cx, cy):
    arr = np.array(sprite, dtype=np.uint8)
    sh, sw, _ = arr.shape
    _blit_bottom(buf, sprite, cx, int(round(cy + sh / 2)))


def _draw_pattern(buf, ox, oy, rows, cmap):
    for ry, row in enumerate(rows):
        for rx, ch in enumerate(row):
            if ch in cmap:
                _set_px(buf, ox + rx, oy + ry, cmap[ch])


ICON_CMAP = {
    "X": PK_INK,
    "H": PK_HI,
    "P": PK_MID,
    "S": PK_SHD,
    "D": PK_DARK,
    "B": VINE_BLUE,
    "L": VINE_LT,
    "G": GOLD_NIB,
    "W": WHITE,
}


def _draw_pink_arrow(buf, tx, ty, shimmer=False):
    rows = [
        "X....................",
        "XX...................",
        "XHX..................",
        "XHPX.................",
        "XHHBX................",
        "XHHPLX...............",
        "XHPPPSX..............",
        "XHPBPPPX.............",
        "XHPBLPPPX............",
        "XHPPPPSPPX...........",
        "XHPPSPPPPSX..........",
        "XHPSXPPPBPSX.........",
        "XHPSXXSBLPSXX........",
        "XPSX..XSPSX..........",
        "XX....XBPX...........",
        "......XLPSX..........",
        ".......XPSX..........",
        ".......XXX...........",
    ]
    cmap = dict(ICON_CMAP)
    if shimmer:
        cmap["P"] = PK_HI
    _draw_pattern(buf, tx, ty, rows, cmap)


def _draw_pink_qmark(buf, ox, oy, bob=0, pulse=False):
    rows = [
        "...XXXXXXX...",
        "..XHHPPPBSX..",
        ".XHPPPLBPPPX.",
        "XHPPXXXXPBPPX",
        "XPSX....XPPSX",
        "XXX....XHPPX.",
        "......XPBPSX.",
        ".....XPLPSX..",
        ".....XPPSX...",
        ".....XXXX....",
        ".............",
        ".....XHHX....",
        ".....XPBXX...",
        ".....XXXX....",
    ]
    cmap = dict(ICON_CMAP)
    if pulse:
        cmap["P"] = PK_HI
    _draw_pattern(buf, ox, oy + bob, rows, cmap)


def _draw_pink_ibeam(buf, cx, top_y, bot_y, pulse=False):
    col = PK_HI if pulse else PK_MID
    for y in (top_y, bot_y):
        for dx in range(-5, 6):
            _set_px(buf, cx + dx, y - 1, PK_INK)
            _set_px(buf, cx + dx, y + 1, PK_INK)
            _set_px(buf, cx + dx, y, PK_HI if abs(dx) >= 3 else col)
        _set_px(buf, cx - 6, y, PK_INK)
        _set_px(buf, cx + 6, y, PK_INK)
    for y in range(top_y + 1, bot_y):
        _set_px(buf, cx - 1, y, PK_INK)
        _set_px(buf, cx + 1, y, PK_INK)
        # Cute blue vine wrap dots along the pastel-pink stem
        if (y - top_y) in (7, 13, 19):
            _set_px(buf, cx, y, VINE_BLUE)
            _set_px(buf, cx + 1, y, VINE_LT)
        else:
            _set_px(buf, cx, y, col)


def _draw_pink_spinner(buf, cx, cy, step):
    """Thick pastel-pink & plum donut spinner overlapping top-left (matching screenshot Row 1 Col 4)."""
    ang_hi = (step / 12.0) * 2.0 * math.pi
    for dy in range(-11, 12):
        for dx in range(-11, 12):
            r = math.hypot(dx, dy)
            if 5.2 <= r <= 11.2:
                if r < 6.4 or r > 10.0:
                    _set_px(buf, cx + dx, cy + dy, PK_INK)
                else:
                    ang = math.atan2(dy, dx)
                    diff = (ang - ang_hi) % (2.0 * math.pi)
                    if diff < 1.3:
                        col = PK_HI if diff < 0.45 else PK_MID
                    elif 2.8 <= diff <= 3.6:
                        col = VINE_BLUE if int(r) % 2 == 0 else VINE_LT
                    else:
                        col = PK_DARK if (dx + dy) % 2 == 0 else (88, 46, 66, 255)
                    _set_px(buf, cx + dx, cy + dy, col)


def _draw_sakura_flower(buf, cx, cy, big=True):
    if big:
        rows = [
            "..XX.XX..",
            ".XHPXPHX.",
            "XHPSSSPHX",
            "XPSBGBSPX",
            ".XPSSSPX.",
            "XHPS.SPHX",
            ".XX...XX.",
        ]
        _draw_pattern(buf, cx - 4, cy - 3, rows, ICON_CMAP)
    else:
        rows = [
            ".X.X.",
            "XPHPX",
            "XPSPX",
            ".XPX.",
        ]
        _draw_pattern(buf, cx - 2, cy - 2, rows, ICON_CMAP)


def _draw_pink_paw_pointer(buf, tx, ty, bounce=0):
    """Chunky fluffy white-and-pink pointing paw with blue vine cuff (Row 2 Col 1)."""
    rows = [
        ".XXX................",
        "XWWPX...............",
        "XWHPX...............",
        "XWPXX.XXX...........",
        "XWWXWXWWPX..........",
        "XWPWWPWHPX.XXX......",
        "XWWWPPPWPXXWPWX.....",
        "XWWPPSSPPWWPPWX.....",
        ".XWWPSSPPPPSWX......",
        ".XWBBLPPSSPPX.......",
        "..XWWBBLPPWX........",
        "...XWWWWWWX.........",
        "....XXXXXX..........",
    ]
    _draw_pattern(buf, tx, ty + bounce, rows, ICON_CMAP)


def _draw_pink_forbidden(buf, cx, cy, pulse=False):
    col = PK_HI if pulse else PK_MID
    for dy in range(-10, 11):
        for dx in range(-10, 11):
            d2 = dx * dx + dy * dy
            if d2 <= 104:
                if d2 >= 78:
                    _set_px(buf, cx + dx, cy + dy, PK_INK)
                elif d2 >= 42:
                    vine = (dx in (-8, -7) and dy in (-2, -1)) or (dx in (6, 7) and dy in (3, 4))
                    _set_px(buf, cx + dx, cy + dy, VINE_BLUE if vine else col)
                else:
                    _set_px(buf, cx + dx, cy + dy, (30, 24, 52, 200))
    for k in range(-6, 7):
        _set_px(buf, cx + k, cy + k - 1, PK_INK)
        _set_px(buf, cx + k, cy + k + 1, PK_INK)
    for k in range(-6, 7):
        _set_px(buf, cx + k, cy + k, PK_HI if abs(k) <= 3 else PK_SHD)


def _draw_pink_crosshair(buf, cx, cy, r_arm=9, pulse=False):
    col = PK_HI if pulse else PK_MID
    for d in range(-r_arm, r_arm + 1):
        _set_px(buf, cx + d, cy - 1, PK_INK)
        _set_px(buf, cx + d, cy + 1, PK_INK)
        _set_px(buf, cx - 1, cy + d, PK_INK)
        _set_px(buf, cx + 1, cy + d, PK_INK)
    for d in range(-r_arm, r_arm + 1):
        _set_px(buf, cx + d, cy, col)
        _set_px(buf, cx, cy + d, col)
    _set_px(buf, cx, cy, VINE_LT)


def _draw_pink_up_arrow(buf, cx, ty, bob=0):
    rows = [
        ".....XX.....",
        "....XHHX....",
        "...XHPPPX...",
        "..XHPPPPPX..",
        ".XHPPPBPPSX.",
        "XHPPPBBLPPSX",
        "XXXXPPHPXXXX",
        "...XHPPSX...",
        "...XPBPSX...",
        "...XPLPSX...",
        "...XHPPSX...",
        "....XXXX....",
    ]
    _draw_pattern(buf, cx - 6, ty + bob, rows, ICON_CMAP)


def _draw_pink_pencil(buf, tx, ty, bob=0):
    rows = [
        "XX...............",
        "XGYX.............",
        "XWGXX............",
        ".XPPBX...........",
        "..XHPBLX.........",
        "...XHPPPX........",
        "....XHPPSX.......",
        ".....XHPPPX......",
        "......XPBPSX.....",
        ".......XPLPSX....",
        "........XHPSX....",
        ".........XXX.....",
    ]
    cmap = dict(ICON_CMAP)
    cmap["Y"] = PK_HI
    _draw_pattern(buf, tx, ty + bob, rows, cmap)


def _draw_ornate_pink_chevron(buf, cx, cy, direction, shimmer=False):
    patterns = {
        "L": [
            ".....XXXX..",
            "....XHPPSX.",
            "...XHPBLSX.",
            "..XHPPPSX..",
            ".XHPPSXX...",
            "XHPPSX.....",
            ".XHPPBX....",
            "..XHPPPX...",
            "...XHPPSX..",
            "....XHPPSX.",
            ".....XXXX..",
        ],
        "R": [
            "..XXXX.....",
            ".XSPPHX....",
            ".XSLBPHX...",
            "..XSPPPHX..",
            "...XXSPPHX.",
            ".....XSPPHX",
            "....XBPPPHX",
            "...XPPPHX..",
            "..XSPPHX...",
            ".XSPPHX....",
            "..XXXX.....",
        ],
        "U": [
            ".....XX.....",
            "....XHHX....",
            "...XHPPPX...",
            "..XHPPBPPSX.",
            ".XHPPLBPPSX.",
            "XHPPPX.XSPPX",
            "XXXX....XXXX",
        ],
        "D": [
            "XXXX....XXXX",
            "XPPSX.XPPPHX",
            ".XSPPBLPPHX.",
            "..XSPPBPPX..",
            "...XPPPHX...",
            "....XHHX....",
            ".....XX.....",
        ],
        "TL": [
            "XXXXXXXXXXX",
            "XHHPPPBPPPX",
            "XHPBLPPSSSX",
            "XHPPXXXXXX.",
            "XHPPSX.....",
            "XPPSX......",
            "XPBX.......",
            "XPSX.......",
            "XXX........",
        ],
        "BR": [
            "........XXX",
            ".......XSPX",
            ".......XBPX",
            "......XSPPX",
            ".....XSPPHX",
            ".XXXXXXPPHX",
            "XSSSPPLBPHX",
            "XPPPBPPHHHX",
            "XXXXXXXXXXX",
        ],
        "TR": [
            "XXXXXXXXXXX",
            "XPPPBPPPHHX",
            "XSSSPPLBPHX",
            ".XXXXXXPPHX",
            ".....XSPPHX",
            "......XSPPX",
            ".......XBPX",
            ".......XPSX",
            "........XXX",
        ],
        "BL": [
            "XXX........",
            "XPSX.......",
            "XPBX.......",
            "XPPSX......",
            "XSPPHX.....",
            "XHPPXXXXXX.",
            "XHPPBLPSSSX",
            "XHHPPPBPPPX",
            "XXXXXXXXXXX",
        ],
    }
    rows = patterns[direction]
    cmap = dict(ICON_CMAP)
    if shimmer:
        cmap["P"] = PK_HI
    _draw_pattern(buf, int(round(cx - len(rows[0]) / 2)), int(round(cy - len(rows) / 2)), rows, cmap)


def _draw_pink_magnifier(buf, cx, cy, symbol="+", glint_step=0):
    r = 10
    for i in range(7, 16):
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-2, 1), (1, -2)):
            _set_px(buf, cx + i + ox, cy + i + oy, PK_INK)
    for i in range(7, 15):
        _set_px(buf, cx + i, cy + i, VINE_BLUE if i % 3 == 0 else PK_MID)
        _set_px(buf, cx + i - 1, cy + i, PK_SHD)
        _set_px(buf, cx + i, cy + i - 1, PK_HI if i == 8 else PK_MID)

    for dy in range(-r - 1, r + 2):
        for dx in range(-r - 1, r + 2):
            d2 = dx * dx + dy * dy
            if d2 <= 122:
                if d2 >= 92:
                    _set_px(buf, cx + dx, cy + dy, PK_INK)
                elif d2 >= 62:
                    vine = (dx in (-8, -7) and dy in (-4, -3)) or (dx in (6, 7) and dy in (5, 6))
                    col = VINE_BLUE if vine else (PK_HI if (dx < -1 and dy < -1) else (PK_SHD if dx > 2 else PK_MID))
                    _set_px(buf, cx + dx, cy + dy, col)
                elif d2 >= 52:
                    _set_px(buf, cx + dx, cy + dy, PK_INK)
                else:
                    _set_px(buf, cx + dx, cy + dy, GLASS_BG)

    gx = -4 + (glint_step % 6)
    if -4 <= gx <= 3:
        for k in range(3):
            sx, sy = gx + k, -5 + k
            if sx * sx + sy * sy < 44:
                _set_px(buf, cx + sx, cy + sy, (255, 224, 238, 195))

    for k in range(-4, 5):
        _set_px(buf, cx + k, cy - 1, PK_INK)
        _set_px(buf, cx + k, cy + 1, PK_INK)
    if symbol == "+":
        for k in range(-4, 5):
            _set_px(buf, cx - 1, cy + k, PK_INK)
            _set_px(buf, cx + 1, cy + k, PK_INK)
    for k in range(-4, 5):
        _set_px(buf, cx + k, cy, WHITE)
    if symbol == "+":
        for k in range(-4, 5):
            _set_px(buf, cx, cy + k, WHITE)


def build_sakura_cursors(sprites):
    """Build all 17 animated 64x64 pixel-art cursor states matching the reference sheet."""
    idle = _pixelize_sprite(sprites["idle"], 58, 56)
    thinking = _pixelize_sprite(sprites["thinking"], 58, 56)
    typing = _pixelize_sprite(sprites["typing"], 58, 56)
    dizzy = _pixelize_sprite(sprites["dizzy"], 58, 56)
    happy = _pixelize_sprite(sprites["happy"], 58, 56)
    worried = _pixelize_sprite(sprites["worried"], 58, 56)
    mini = _pixelize_sprite(sprites["mini"], 20, 18)
    heart = _pixelize_sprite(sprites["heart"], 18, 18)

    cursors = []

    def make_frames(n, fn):
        out = []
        for i in range(n):
            buf = _px_canvas()
            fn(buf, i, n)
            out.append(Image.fromarray(buf, mode="RGBA"))
        return out

    # 1. ARROW -> default
    cursors.append((
        "ARROW",
        make_frames(8, lambda b, i, n: (
            _blit_bottom(b, idle, 36, 64 + (1 if i in (2, 3, 4) else 0)),
            _draw_pink_arrow(b, 3, 3, shimmer=(i in (0, 1))),
        )),
        3 / WORK_PX,
        3 / WORK_PX,
        105,
    ))

    # 2. WHATSTHIS -> help
    cursors.append((
        "WHATSTHIS",
        make_frames(8, lambda b, i, n: (
            _blit_bottom(b, thinking, 36, 64 + (1 if i in (3, 4) else 0)),
            _draw_pink_qmark(b, 5, 4, bob=-1 if i in (1, 2, 3) else 0, pulse=(i in (0, 1))),
        )),
        11 / WORK_PX,
        10 / WORK_PX,
        110,
    ))

    # 3. IBEAM -> text
    cursors.append((
        "IBEAM",
        make_frames(6, lambda b, i, n: (
            _blit_bottom(b, typing, 36, 64 + (1 if i in (2, 3) else 0)),
            _draw_pink_ibeam(b, 10, 5, 32, pulse=(i % 3 == 0)),
        )),
        10 / WORK_PX,
        19 / WORK_PX,
        115,
    ))

    # 4. BUSY -> progress (rotating spinner overlapping panicked dragon)
    cursors.append((
        "BUSY",
        make_frames(12, lambda b, i, n: (
            _blit_bottom(b, dizzy, 36 + (1 if i % 4 == 1 else (-1 if i % 4 == 3 else 0)), 64),
            _draw_pink_spinner(b, 14, 14, i),
        )),
        14 / WORK_PX,
        14 / WORK_PX,
        80,
    ))

    # 5. WAIT -> wait (tiny rainbow dragon head + orbiting 6 sakura flowers)
    def _wait_fn(b, i, n):
        _blit_center(b, mini, 32, 32 + (1 if (i // 3) % 2 else 0))
        ang0 = (i / n) * 2.0 * math.pi
        for k in range(6):
            ang = ang0 + (k * 2.0 * math.pi / 6.0)
            fx = int(round(32 + 23 * math.cos(ang)))
            fy = int(round(32 + 23 * math.sin(ang)))
            _draw_sakura_flower(b, fx, fy, big=(k % 2 == 0 or math.sin(ang) < 0.15))

    cursors.append(("WAIT", make_frames(12, _wait_fn), 0.50, 0.50, 95))

    # 6. POINTING_HAND -> pointer
    cursors.append((
        "POINTING_HAND",
        make_frames(8, lambda b, i, n: (
            _blit_bottom(b, happy, 36, 64 - (1 if i in (1, 2, 5, 6) else 0)),
            _draw_pink_paw_pointer(b, 4, 4, bounce=-1 if i in (1, 2) else 0),
        )),
        5 / WORK_PX,
        4 / WORK_PX,
        95,
    ))

    # 7. FORBIDDEN -> not-allowed
    cursors.append((
        "FORBIDDEN",
        make_frames(6, lambda b, i, n: (
            _blit_bottom(b, worried, 36 + (1 if i in (1, 3) else (-1 if i in (2, 4) else 0)), 64),
            _draw_pink_forbidden(b, 15, 15, pulse=(i % 3 == 0)),
        )),
        15 / WORK_PX,
        15 / WORK_PX,
        90,
    ))

    # 8. CROSS -> crosshair (pink '+' top-left over chill bust, hotspot directly on '+')
    cursors.append((
        "CROSS",
        make_frames(6, lambda b, i, n: (
            _blit_bottom(b, idle, 36, 64 + (1 if i in (2, 3) else 0)),
            _draw_pink_crosshair(b, 14, 14, r_arm=10 if i in (2, 3) else 9, pulse=(i % 3 == 0)),
        )),
        14 / WORK_PX,
        14 / WORK_PX,
        110,
    ))

    # 9. UP_ARROW -> up-arrow / context-menu (row 2 col 4)
    cursors.append((
        "UP_ARROW",
        make_frames(8, lambda b, i, n: (
            _blit_bottom(b, happy, 36, 64 - (1 if i in (1, 2, 5, 6) else 0)),
            _draw_pink_up_arrow(b, 13, 5, bob=-1 if i in (1, 2, 3) else 0),
        )),
        13 / WORK_PX,
        5 / WORK_PX,
        100,
    ))

    # 10. PENCIL -> pencil / draft (row 2 col 5)
    cursors.append((
        "PENCIL",
        make_frames(6, lambda b, i, n: (
            _blit_bottom(b, typing, 36, 64 + (1 if i in (2, 3) else 0)),
            _draw_pink_pencil(b, 4, 4, bob=1 if i in (1, 2) else 0),
        )),
        4 / WORK_PX,
        4 / WORK_PX,
        105,
    ))

    # 11. SIZE_HORIZONTAL -> ew-resize
    cursors.append((
        "SIZE_HORIZONTAL",
        make_frames(6, lambda b, i, n: (
            _blit_center(b, mini, 32, 32 + (1 if i in (2, 3) else 0)),
            _draw_ornate_pink_chevron(b, 11 - (1 if i in (1, 2, 3) else 0), 32, "L", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 53 + (1 if i in (1, 2, 3) else 0), 32, "R", shimmer=(i % 3 == 0)),
        )),
        0.50,
        0.50,
        105,
    ))

    # 12. SIZE_BDIAGONAL -> nwse-resize (ornate corner L-brackets matching row 3 col 2)
    cursors.append((
        "SIZE_BDIAGONAL",
        make_frames(6, lambda b, i, n: (
            _blit_center(b, mini, 32, 32 + (1 if i in (2, 3) else 0)),
            _draw_ornate_pink_chevron(b, 11 - (1 if i in (1, 2, 3) else 0), 11 - (1 if i in (1, 2, 3) else 0), "TL", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 53 + (1 if i in (1, 2, 3) else 0), 53 + (1 if i in (1, 2, 3) else 0), "BR", shimmer=(i % 3 == 0)),
        )),
        0.50,
        0.50,
        105,
    ))

    # 13. SIZE_ALL -> move (blue crystal heart at center + 4 ornate pink chevrons, row 3 col 3)
    cursors.append((
        "SIZE_ALL",
        make_frames(6, lambda b, i, n: (
            _blit_center(b, heart, 32, 32 + (1 if i in (2, 3) else 0)),
            _draw_ornate_pink_chevron(b, 10 - (1 if i in (1, 2, 3) else 0), 32, "L", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 54 + (1 if i in (1, 2, 3) else 0), 32, "R", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 32, 10 - (1 if i in (1, 2, 3) else 0), "U", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 32, 54 + (1 if i in (1, 2, 3) else 0), "D", shimmer=(i % 3 == 0)),
        )),
        0.50,
        0.50,
        105,
    ))

    # 14. SIZE_FDIAGONAL -> nesw-resize (ornate corner L-brackets matching row 3 col 4)
    cursors.append((
        "SIZE_FDIAGONAL",
        make_frames(6, lambda b, i, n: (
            _blit_center(b, mini, 32, 32 + (1 if i in (2, 3) else 0)),
            _draw_ornate_pink_chevron(b, 53 + (1 if i in (1, 2, 3) else 0), 11 - (1 if i in (1, 2, 3) else 0), "TR", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 11 - (1 if i in (1, 2, 3) else 0), 53 + (1 if i in (1, 2, 3) else 0), "BL", shimmer=(i % 3 == 0)),
        )),
        0.50,
        0.50,
        105,
    ))

    # 15. SIZE_VERTICAL -> ns-resize (row 3 col 5)
    cursors.append((
        "SIZE_VERTICAL",
        make_frames(6, lambda b, i, n: (
            _blit_center(b, mini, 32, 32 + (1 if i in (2, 3) else 0)),
            _draw_ornate_pink_chevron(b, 32, 10 - (1 if i in (1, 2, 3) else 0), "U", shimmer=(i % 3 == 0)),
            _draw_ornate_pink_chevron(b, 32, 54 + (1 if i in (1, 2, 3) else 0), "D", shimmer=(i % 3 == 0)),
        )),
        0.50,
        0.50,
        105,
    ))

    # 16 & 17. ZOOM_IN and ZOOM_OUT (custom styled to match reference sakura pink + blue vine)
    for state, sym in (("ZOOM_IN", "+"), ("ZOOM_OUT", "-")):
        cursors.append((
            state,
            make_frames(6, lambda b, i, n, s=sym: (
                _blit_bottom(b, thinking, 36, 64 + (1 if i in (2, 3) else 0)),
                _draw_pink_magnifier(b, 14, 14, symbol=s, glint_step=i),
            )),
            14 / WORK_PX,
            14 / WORK_PX,
            115,
        ))

    return cursors


def pack_pixel_xcursor(frames, hx_norm, hy_norm, sizes=SIZES, delay_ms=100):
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


def compile_theme(cursors, theme_name, icons_root, preview_png=None):
    theme_dir = os.path.join(icons_root, theme_name)
    if os.path.islink(theme_dir):
        os.unlink(theme_dir)
    cursors_dir = os.path.join(theme_dir, "cursors")
    os.makedirs(cursors_dir, exist_ok=True)

    meta = (
        f"[Icon Theme]\n"
        f"Name={theme_name}\n"
        f"Comment=Sakura Dragon 64x64 pixel-art animated cursor pack (17 states)\n"
        f"Inherits=Ronan-Fursona-Pixel,Rory-Furry,Adwaita\n"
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
        sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (24, 30, 46, 255))
        dr = ImageDraw.Draw(sheet)
        for idx, (state, frames, hx, hy, _delay) in enumerate(cursors):
            col = idx % cols
            row = idx // cols
            x0, y0 = col * cell_w, row * cell_h
            dr.rectangle([x0 + 4, y0 + 4, x0 + cell_w - 5, y0 + cell_h - 5], outline=(108, 128, 168, 140))
            thumb = frames[0].resize((96, 96), Image.Resampling.NEAREST)
            ix, iy = x0 + 28, y0 + 16
            sheet.alpha_composite(thumb, (ix, iy))
            px = ix + int(round(hx * 96))
            py = iy + int(round(hy * 96))
            dr.line([(px - 5, py), (px + 5, py)], fill=(255, 64, 96, 245), width=1)
            dr.line([(px, py - 5), (px, py + 5)], fill=(255, 64, 96, 245), width=1)
            dr.text((x0 + 8, y0 + 122), f"{state[:14]} ({len(frames)}f)", fill=(236, 240, 250, 255))
        os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
        sheet.save(preview_png)

    return theme_dir, written


def main():
    parser = argparse.ArgumentParser(description="Build 64x64 pixel-art Sakura-Dragon-Pixel XCursor theme.")
    parser.add_argument("--sheet", required=True, help="Path to 4x2 magenta-keyed sakura dragon pixel sheet")
    parser.add_argument("--name", default="Sakura-Dragon-Pixel", help="Target cursor theme name")
    parser.add_argument("--icons-dir", default=os.path.expanduser("~/.local/share/icons"), help="Target icons dir")
    parser.add_argument("--preview", default=None, help="Output 17-state contact sheet preview PNG")
    parser.add_argument("--debug-sprites", default=None, help="Output extracted 8 pixel sprites debug PNG")
    args = parser.parse_args()

    sprites = extract_8_sprites(os.path.expanduser(args.sheet))
    if args.debug_sprites:
        names = ["idle", "thinking", "typing", "dizzy", "happy", "worried", "mini", "heart"]
        dbg = Image.new("RGBA", (4 * 200, 2 * 200), (24, 30, 46, 255))
        dr = ImageDraw.Draw(dbg)
        for i, nm in enumerate(names):
            cx = (i % 4) * 200
            cy = (i // 4) * 200
            dr.rectangle([cx + 4, cy + 4, cx + 195, cy + 195], outline=(108, 128, 168, 130))
            mw, mh = (20, 18) if nm == "mini" else ((18, 18) if nm == "heart" else (58, 56))
            pix = _pixelize_sprite(sprites[nm], mw, mh)
            scale = 3 if mw > 30 else 5
            up = pix.resize((pix.width * scale, pix.height * scale), Image.Resampling.NEAREST)
            dbg.alpha_composite(up, (cx + (200 - up.width) // 2, cy + (200 - up.height) // 2 - 8))
            dr.text((cx + 10, cy + 178), f"{nm} ({pix.width}x{pix.height})", fill=(236, 240, 250, 255))
        os.makedirs(os.path.dirname(os.path.abspath(args.debug_sprites)), exist_ok=True)
        dbg.save(args.debug_sprites)

    cursors = build_sakura_cursors(sprites)
    theme_dir, written = compile_theme(cursors, args.name, os.path.expanduser(args.icons_dir), preview_png=args.preview)
    print(f"Built {args.name} -> {theme_dir} ({len(written)} states)")
    for st, pri, al, nf, nb in written:
        print(f"  {st:16s} -> {pri:12s} ({nf:2d} frames, {al:2d} aliases, {nb // 1024:4d} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
