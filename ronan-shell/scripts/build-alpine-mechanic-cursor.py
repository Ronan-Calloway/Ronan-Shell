#!/usr/bin/python3
"""Build animated 80x80 pixel-art XCursor pack `Alpine-Mechanic-Pixel` (18 states) from 6x3 sprite sheet."""
import argparse
from collections import deque
import importlib.util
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
# Keep grabbing/closedhand independent from move (SIZE_ALL) so all 18 states exist cleanly
_move_pri, _move_aliases = STATE_MAP["SIZE_ALL"]
STATE_MAP["SIZE_ALL"] = (_move_pri, [a for a in _move_aliases if a not in ("grabbing", "closedhand")])
STATE_MAP["GRABBING"] = ("grabbing", ["closedhand"])
STATE_MAP["UP_ARROW"] = ("up-arrow", ["center_ptr", "context-menu", "up_arrow"])
STATE_MAP["PENCIL"] = ("pencil", ["draft"])
STATE_MAP["ZOOM_IN"] = ("zoom-in", ["zoom_in"])
STATE_MAP["ZOOM_OUT"] = ("zoom-out", ["zoom_out"])

WORK_PX = 80
DEFAULT_THEME = "Alpine-Mechanic-Pixel"
DEFAULT_SHEET = os.path.expanduser("~/.config/ronan-shell/assets/alpine-mechanic-cursor-sheet.jpg")
HOST_ICONS_LOCAL = os.path.expanduser("~/.local/share/icons")
HOST_ICONS_LEGACY = os.path.expanduser("~/.icons")

# (col, row, state_key, kind)
CELL_SPECS = [
    (0, 0, "ARROW", "bust"),
    (1, 0, "WHATSTHIS", "bust"),
    (2, 0, "IBEAM", "bust"),
    (3, 0, "BUSY", "progress"),
    (4, 0, "WAIT", "wait"),
    (5, 0, "ZOOM_IN", "bust"),
    (0, 1, "POINTING_HAND", "bust"),
    (1, 1, "FORBIDDEN", "bust"),
    (2, 1, "CROSS", "bust"),
    (3, 1, "UP_ARROW", "bust"),
    (4, 1, "PENCIL", "bust"),
    (5, 1, "ZOOM_OUT", "bust"),
    (0, 2, "SIZE_HORIZONTAL", "resize_h"),
    (1, 2, "SIZE_BDIAGONAL", "resize_nwse"),
    (2, 2, "SIZE_ALL", "move"),
    (3, 2, "SIZE_FDIAGONAL", "resize_nesw"),
    (4, 2, "SIZE_VERTICAL", "resize_v"),
    (5, 2, "GRABBING", "bust"),
]

# Tight flat 20-color palette derived directly from Alpine Mechanic wallpaper & sprite sheet
# Preserves ice-cyan ears/muzzle/forearm, golden-orange goggles/ears, vermilion scarf/stripes,
# terracotta jacket, dark fingerless gloves, cobalt eyes, and cream fur cleanly with zero gradients.
ALPINE_PALETTE = np.array(
    [
        [24, 24, 38],     # #181826 dark navy outline
        [52, 42, 44],     # #342a2c dark charcoal shirt / deep glove shade
        [88, 62, 54],     # #583e36 dark fingerless glove brown
        [138, 96, 74],    # #8a604a leather strap brown
        [180, 134, 102],  # #b48666 leather strap tan
        [176, 56, 48],    # #b03830 scarf shade / deep vermilion
        [226, 78, 62],    # #e24e3e vermilion scarf / goggle strap / cheek & nose stripe
        [164, 72, 48],    # #a44830 terracotta jacket shade
        [214, 106, 66],   # #d66a42 terracotta jacket base
        [216, 148, 54],   # #d89436 amber-gold goggle shade / ear orange
        [248, 196, 98],   # #f8c462 bright golden-yellow goggle lens / ear inner
        [255, 230, 152],  # #ffe698 goggle highlight
        [58, 144, 178],   # #3a90b2 bold ice-cyan shade
        [110, 196, 224],  # #6ec4e0 bright ice-cyan ear/arm/muzzle mark
        [156, 220, 238],  # #9cdcee pale ice-cyan highlight
        [48, 86, 194],    # #3056c2 cobalt eye blue
        [104, 150, 238],  # #6896ee bright eye blue
        [198, 196, 200],  # #c6c4c8 cream fur shadow
        [244, 236, 224],  # #f4ece0 warm cream fur base
        [252, 250, 248],  # #fcfaf8 crisp white icons / eye highlight
    ],
    dtype=np.float32,
)

ICON_PALETTE = np.vstack(
    [
        ALPINE_PALETTE,
        np.array(
            [
                [214, 52, 42],   # crimson icon (progress / not-allowed)
                [148, 30, 24],   # dark crimson shade
                [234, 110, 40],  # pencil orange body
            ],
            dtype=np.float32,
        ),
    ]
)

COL_OUTLINE = np.array([24, 24, 38], dtype=np.uint8)


def _find_grid_cuts(sheet):
    """Locate exact grid divider lines in the 6x3 sheet so crops preserve full sprite edges."""
    arr = np.array(sheet.convert("RGB"), dtype=np.float32)
    h, w, _ = arr.shape
    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    col_mean = luma.mean(axis=0)
    row_mean = luma.mean(axis=1)

    xs = [0]
    for c in range(1, 6):
        approx = int(round(c * w / 6.0))
        lo, hi = max(1, approx - 12), min(w - 1, approx + 12)
        xs.append(lo + int(np.argmin(col_mean[lo:hi])))
    xs.append(w)

    ys = [0]
    for r in range(1, 3):
        approx = int(round(r * h / 3.0))
        lo, hi = max(1, approx - 12), min(h - 1, approx + 12)
        ys.append(lo + int(np.argmin(row_mean[lo:hi])))
    ys.append(h)
    return xs, ys


def _remove_slate_bg(cell_img):
    """Remove flat slate-blue cell background while strictly preserving bright ice-cyan fur & dark outlines."""
    rgb = np.array(cell_img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    bluish = rgb[:, :, 2] - rgb[:, :, 0]
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]

    top_strip = rgb[4:16, :, :]
    top_blu = bluish[4:16, :]
    bg_samples = top_strip[top_blu >= 20.0]
    bg_rgb = np.median(bg_samples, axis=0) if len(bg_samples) >= 16 else np.array([69.0, 93.0, 130.0])

    dist = np.linalg.norm(rgb - bg_rgb[None, None, :], axis=2)
    # Upper luma guard (lum < 128.0) strictly protects bright ice-cyan ear/arm/muzzle fur
    border_cand = (dist < 26.0) & (luma > 68.0) & (luma < 128.0)
    bg_mask = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if border_cand[y, x] and not bg_mask[y, x]:
                bg_mask[y, x] = True
                q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if border_cand[y, x] and not bg_mask[y, x]:
                bg_mask[y, x] = True
                q.append((y, x))
    while q:
        cy, cx = q.popleft()
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not bg_mask[ny, nx] and border_cand[ny, nx]:
                bg_mask[ny, nx] = True
                q.append((ny, nx))

    hole_mask = (dist < 22.0) & (bluish >= 26.0) & (luma > 68.0) & (luma < 118.0)
    bg_mask |= hole_mask

    fg = ~bg_mask
    bg_d1 = (
        np.pad(bg_mask, 1, constant_values=True)[:-2, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[2:, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, :-2]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, 2:]
    )
    bg_mask |= fg & bg_d1 & (dist < 28.0) & (bluish >= 22.0) & (luma > 74.0) & (luma < 128.0)

    out = np.zeros((h, w, 4), dtype=np.uint8)
    keep = ~bg_mask
    out[keep, :3] = rgb[keep].clip(0, 255).astype(np.uint8)
    out[keep, 3] = 255
    return Image.fromarray(out, mode="RGBA")


def _fit_and_quantize_80(rgba_img, state_key, anchor="bottom"):
    """Premultiplied BOX downsample preserving aspect ratio into 80x80 hard-edged pixel canvas."""
    bbox = rgba_img.getbbox()
    if bbox:
        rgba_img = rgba_img.crop(bbox)
    w, h = rgba_img.size
    pad_box = 78 if anchor == "center" else 80

    scale = min(pad_box / max(1, w), pad_box / max(1, h))
    tw = max(10, min(WORK_PX, int(round(w * scale))))
    th = max(10, min(WORK_PX, int(round(h * scale))))

    arr = np.array(rgba_img.convert("RGBA"), dtype=np.float32)
    a = arr[:, :, 3:4] / 255.0
    premult = arr.copy()
    premult[:, :, :3] *= a

    ch_imgs = [
        Image.fromarray(np.clip(premult[:, :, c], 0, 255).astype(np.uint8), mode="L").resize(
            (tw, th), Image.Resampling.BOX
        )
        for c in range(4)
    ]
    small = np.stack([np.array(ci, dtype=np.float32) for ci in ch_imgs], axis=2)

    sa = small[:, :, 3]
    fg = sa >= 120.0
    rgb = np.zeros((th, tw, 3), dtype=np.float32)
    nz = sa > 1.0
    rgb[nz] = np.clip((small[nz, :3] * 255.0) / sa[nz, None], 0.0, 255.0)

    pal = ICON_PALETTE if state_key in ("FORBIDDEN", "BUSY", "PENCIL") else ALPINE_PALETTE
    flat_rgb = rgb.reshape(-1, 3)
    dists = np.sum((flat_rgb[:, None, :] - pal[None, :, :]) ** 2, axis=2)
    quant_rgb = pal[np.argmin(dists, axis=1)].reshape(th, tw, 3).astype(np.uint8)

    # Preserve crisp 1px dark outlines from source
    r_s, g_s, b_s = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    luma_src = 0.299 * r_s + 0.587 * g_s + 0.114 * b_s
    src_fg = arr[:, :, 3] >= 120.0
    src_ink = src_fg & (luma_src < 40.0)

    for oy in range(th):
        y0 = int(round(oy * h / th))
        y1 = max(y0 + 1, int(round((oy + 1) * h / th)))
        for ox in range(tw):
            if not fg[oy, ox]:
                continue
            x0 = int(round(ox * w / tw))
            x1 = max(x0 + 1, int(round((ox + 1) * w / tw)))
            sub_fg = src_fg[y0:y1, x0:x1]
            cnt_fg = int(np.sum(sub_fg))
            if cnt_fg > 0 and int(np.sum(src_ink[y0:y1, x0:x1])) / cnt_fg >= 0.36:
                quant_rgb[oy, ox] = COL_OUTLINE

    patch = np.zeros((th, tw, 4), dtype=np.uint8)
    patch[fg, :3] = quant_rgb[fg]
    patch[fg, 3] = 255

    # Remove stray isolated single pixels
    p_fg = np.pad(fg, 1, constant_values=False)
    nbr = (
        p_fg[:-2, 1:-1].astype(np.uint8)
        + p_fg[2:, 1:-1].astype(np.uint8)
        + p_fg[1:-1, :-2].astype(np.uint8)
        + p_fg[1:-1, 2:].astype(np.uint8)
    )
    patch[fg & (nbr == 0)] = 0

    canvas = np.zeros((WORK_PX, WORK_PX, 4), dtype=np.uint8)
    ox = (WORK_PX - tw) // 2
    oy = (WORK_PX - th) // 2 if anchor == "center" else WORK_PX - th
    canvas[oy : oy + th, ox : ox + tw] = patch
    return canvas


def _split_top_left_icon_mask(canvas, state_key="ARROW"):
    """Identify pixels belonging to the top-left cursor icon cleanly per state without catching ears/goggles."""
    fg = canvas[:, :, 3] > 0
    rgb = canvas[:, :, :3]
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]

    if state_key == "BUSY":
        # Match ONLY crimson/dark-red ring pixels + dark outline inside top-left ring bounds
        ring_cols = {
            (214, 52, 42),
            (148, 30, 24),
            (226, 78, 62),
            (176, 56, 48),
            (24, 24, 38),
        }
        cand = fg & (np.hypot(xx - 16.5, yy - 13.0) <= 13.5) & (xx <= 29) & (yy <= 26)
        mask = np.zeros((WORK_PX, WORK_PX), dtype=bool)
        ys, xs = np.where(cand)
        for py, px in zip(ys, xs):
            if tuple(int(v) for v in rgb[py, px]) in ring_cols:
                mask[py, px] = True
        return mask

    bounds = {
        "ARROW": (24, 22, None),
        "WHATSTHIS": (25, 24, None),
        "IBEAM": (22, 48, None),
        "ZOOM_IN": (23, 19, None),
        "POINTING_HAND": (24, 17, None),
        "FORBIDDEN": (33, 30, None),
        "CROSS": (31, 24, lambda x, y: not (x >= 24 and y >= 15)),
        "UP_ARROW": (24, 24, None),
        "PENCIL": (26, 20, None),
        "ZOOM_OUT": (28, 21, lambda x, y: not (x >= 27 and y >= 15) and not (x >= 23 and y >= 20)),
        "GRABBING": (26, 22, None),
    }
    max_x, max_y, pred = bounds.get(state_key, (24, 25, None))
    cand = fg & (xx <= max_x) & (yy <= max_y)
    if pred is not None:
        ys, xs = np.where(cand)
        out = np.zeros((WORK_PX, WORK_PX), dtype=bool)
        for py, px in zip(ys, xs):
            if pred(int(px), int(py)):
                out[py, px] = True
        cand = out
    return cand


def _animate_bust(canvas, state_key, dy_seq=(0, -1, 0, 0)):
    """Keep top-left icon pixels fixed while gently bobbing character bust vertically."""
    icon_mask = _split_top_left_icon_mask(canvas, state_key)
    body_mask = (canvas[:, :, 3] > 0) & (~icon_mask)

    frames = []
    for dy in dy_seq:
        out = np.zeros_like(canvas)
        if dy == 0:
            out[body_mask] = canvas[body_mask]
        elif dy < 0:
            shift = -dy
            out[:-shift][body_mask[shift:]] = canvas[shift:][body_mask[shift:]]
        else:
            out[dy:][body_mask[:-dy]] = canvas[:-dy][body_mask[:-dy]]
        out[icon_mask] = canvas[icon_mask]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _animate_wait(canvas):
    """Keep central chibi head steady while rotating the outer 8 golden diamonds by 45 deg/frame."""
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 39.5, yy - 39.5)
    head_mask = (canvas[:, :, 3] > 0) & (dist <= 17.5)
    ring_arr = np.zeros_like(canvas)
    ring_mask = (canvas[:, :, 3] > 0) & (dist > 17.5)
    ring_arr[ring_mask] = canvas[ring_mask]
    ring_img = Image.fromarray(ring_arr, mode="RGBA")

    frames = []
    for k in range(8):
        rot = np.array(
            ring_img.rotate(-k * 45.0, resample=Image.Resampling.NEAREST, center=(39.5, 39.5)),
            dtype=np.uint8,
        )
        out = np.zeros_like(canvas)
        out[head_mask] = canvas[head_mask]
        if k in (2, 3):
            tmp = np.zeros_like(canvas)
            tmp[:-1][head_mask[1:]] = canvas[1:][head_mask[1:]]
            out = tmp
        r_fg = rot[:, :, 3] > 0
        out[r_fg] = rot[r_fg]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _animate_progress(canvas):
    """Rotate top-left segmented crimson loading ring by 60 deg/frame while character gently breathes."""
    icon_mask = _split_top_left_icon_mask(canvas, "BUSY")
    ys, xs = np.where(icon_mask)
    if len(xs) == 0:
        return _animate_bust(canvas, "BUSY", (0, -1, 0, 0, -1, 0))

    cx = float(np.mean(xs))
    cy = float(np.mean(ys))
    ring_arr = np.zeros_like(canvas)
    ring_arr[icon_mask] = canvas[icon_mask]
    ring_img = Image.fromarray(ring_arr, mode="RGBA")
    body_mask = (canvas[:, :, 3] > 0) & (~icon_mask)

    frames = []
    for k in range(6):
        rot = np.array(
            ring_img.rotate(-k * 60.0, resample=Image.Resampling.NEAREST, center=(cx, cy)),
            dtype=np.uint8,
        )
        out = np.zeros_like(canvas)
        if k in (1, 2):
            out[:-1][body_mask[1:]] = canvas[1:][body_mask[1:]]
        else:
            out[body_mask] = canvas[body_mask]
        r_fg = rot[:, :, 3] > 0
        out[r_fg] = rot[r_fg]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _shift_mask(arr, mask, dx, dy):
    out = np.zeros_like(arr)
    ys, xs = np.where(mask)
    if len(xs) == 0:
        return out
    ny = ys + dy
    nx = xs + dx
    ok = (ny >= 0) & (ny < WORK_PX) & (nx >= 0) & (nx < WORK_PX)
    out[ny[ok], nx[ok]] = arr[ys[ok], xs[ok]]
    return out


def _animate_resize_or_move(canvas, kind):
    """Keep center chibi / gold diamond anchored while pulsing outer chevrons/brackets by 1px."""
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 39.5, yy - 39.5)
    fg = canvas[:, :, 3] > 0
    center_mask = fg & (dist <= 16.0)
    outer = fg & (~center_mask)

    frames = []
    for step in range(4):
        p = 1 if step == 1 else 0
        out = np.zeros_like(canvas)
        if kind == "move":
            c_dy = -1 if step == 1 else 0
            c_part = _shift_mask(canvas, center_mask, 0, c_dy)
            top_m = outer & (yy < 28)
            bot_m = outer & (yy > 51)
            lft_m = outer & (xx < 28)
            rgt_m = outer & (xx > 51)
            for layer in (
                c_part,
                _shift_mask(canvas, top_m, 0, -p),
                _shift_mask(canvas, bot_m, 0, p),
                _shift_mask(canvas, lft_m, -p, 0),
                _shift_mask(canvas, rgt_m, p, 0),
            ):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        elif kind == "resize_h":
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            lft_m = outer & (xx < 40)
            rgt_m = outer & (xx >= 40)
            for layer in (c_part, _shift_mask(canvas, lft_m, -p, 0), _shift_mask(canvas, rgt_m, p, 0)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        elif kind == "resize_v":
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            top_m = outer & (yy < 40)
            bot_m = outer & (yy >= 40)
            for layer in (c_part, _shift_mask(canvas, top_m, 0, -p), _shift_mask(canvas, bot_m, 0, p)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        elif kind == "resize_nwse":
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            tl_m = outer & (xx < 40) & (yy < 40)
            br_m = outer & ((xx >= 40) | (yy >= 40))
            for layer in (c_part, _shift_mask(canvas, tl_m, -p, -p), _shift_mask(canvas, br_m, p, p)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        else:  # resize_nesw
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            tr_m = outer & (xx >= 40) & (yy < 40)
            bl_m = outer & ((xx < 40) | (yy >= 40))
            for layer in (c_part, _shift_mask(canvas, tr_m, p, -p), _shift_mask(canvas, bl_m, -p, p)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _detect_hotspot(canvas, state_key, kind):
    """Determine accurate 80x80 interaction hotspot coordinates."""
    if kind in ("wait", "resize_h", "resize_v", "resize_nwse", "resize_nesw", "move"):
        return 40, 40

    fg = canvas[:, :, 3] > 0
    icon_mask = _split_top_left_icon_mask(canvas, state_key)
    ys, xs = np.where(icon_mask)
    if len(xs) == 0:
        ys, xs = np.where(fg & (np.arange(WORK_PX)[:, None] < 32) & (np.arange(WORK_PX)[None, :] < 32))
    if len(xs) == 0:
        return 8, 8

    if state_key in ("ARROW", "POINTING_HAND"):
        min_y = int(np.min(ys))
        top_xs = xs[ys <= min_y + 1]
        return max(1, min(30, int(np.min(top_xs)))), max(1, min(30, min_y))
    if state_key == "UP_ARROW":
        min_y = int(np.min(ys))
        top_xs = xs[ys <= min_y + 1]
        return max(2, min(30, int(round(np.mean(top_xs))))), max(1, min(30, min_y))
    if state_key == "PENCIL":
        max_y = int(np.max(ys))
        bot_xs = xs[ys >= max_y - 1]
        return max(2, min(32, int(np.max(bot_xs)))), max(2, min(32, max_y))
    if state_key == "IBEAM":
        return max(2, min(28, int(round(np.mean(xs))))), max(4, min(32, int(round(np.mean(ys)))))
    return max(2, min(30, int(round(np.mean(xs))))), max(2, min(30, int(round(np.mean(ys)))))


def _pack_pixel_xcursor(frames, hx_norm, hy_norm, sizes=SIZES, delay_ms=100):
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


def build_theme(sheet_path, theme_name, icons_root, preview_png=None):
    sheet = Image.open(sheet_path).convert("RGB")
    xs, ys = _find_grid_cuts(sheet)

    theme_dir = os.path.join(icons_root, theme_name)
    if os.path.islink(theme_dir):
        os.unlink(theme_dir)
    cursors_dir = os.path.join(theme_dir, "cursors")
    os.makedirs(cursors_dir, exist_ok=True)

    meta = (
        f"[Icon Theme]\n"
        f"Name={theme_name}\n"
        f"Comment=Alpine Mechanic Fox 80x80 pixel-art animated cursor pack (18 states)\n"
        f"Inherits=Rayin-Dragon-Pixel,Rune-Dragon-Pixel,Ember-Bat-Pixel,Sakura-Dragon-Pixel,Adwaita\n"
    )
    for fn in ("index.theme", "cursor.theme"):
        with open(os.path.join(theme_dir, fn), "w", encoding="utf-8") as fh:
            fh.write(meta)

    canvases = {}
    for col, row, state_key, kind in CELL_SPECS:
        x0 = xs[col] + 3
        y0 = ys[row] + 3
        x1 = xs[col + 1] - 3
        y1 = ys[row + 1] - 3
        cell = sheet.crop((x0, y0, x1, y1))
        clean = _remove_slate_bg(cell)
        anchor = "center" if kind in ("wait", "resize_h", "resize_v", "resize_nwse", "resize_nesw", "move") else "bottom"
        canvases[state_key] = _fit_and_quantize_80(clean, state_key, anchor=anchor)

    # Unify WAIT & Row 3 mini-heads cleanly around (39.5, 39.5)
    nwse = canvases["SIZE_BDIAGONAL"]
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 39.5, yy - 39.5)
    mini_mask = (nwse[:, :, 3] > 0) & (dist <= 16.5)
    wait_c = canvases["WAIT"]
    wait_head_mask = (wait_c[:, :, 3] > 0) & (dist <= 17.5)
    wy, wx = np.where(wait_head_mask)
    my, mx = np.where(mini_mask)
    if len(wy) > 0 and len(my) > 0:
        w_crop = Image.fromarray(
            np.where(wait_head_mask[:, :, None], wait_c, 0)[wy.min() : wy.max() + 1, wx.min() : wx.max() + 1],
            mode="RGBA",
        )
        mw, mh = int(mx.max() - mx.min() + 1), int(my.max() - my.min() + 1)
        target_mini = np.array(w_crop.resize((mw, mh), Image.Resampling.NEAREST), dtype=np.uint8)
        unified_mini = np.zeros_like(nwse)
        ox_m = (WORK_PX - mw) // 2
        oy_m = (WORK_PX - mh) // 2
        unified_mini[oy_m : oy_m + mh, ox_m : ox_m + mw] = target_mini
        um_fg = unified_mini[:, :, 3] > 0
        for rkey in ("WAIT", "SIZE_HORIZONTAL", "SIZE_BDIAGONAL", "SIZE_FDIAGONAL", "SIZE_VERTICAL"):
            cur = canvases[rkey].copy()
            clear_c = dist <= 22.0
            cur[clear_c] = 0
            cur[um_fg] = unified_mini[um_fg]
            canvases[rkey] = cur

    cursors = []
    for _col, _row, state_key, kind in CELL_SPECS:
        canvas = canvases[state_key]
        hx, hy = _detect_hotspot(canvas, state_key, kind)
        if kind == "wait":
            frames = _animate_wait(canvas)
            delay_ms = 110
        elif kind == "progress":
            frames = _animate_progress(canvas)
            delay_ms = 110
        elif kind in ("resize_h", "resize_v", "resize_nwse", "resize_nesw", "move"):
            frames = _animate_resize_or_move(canvas, kind)
            delay_ms = 180
        else:
            frames = _animate_bust(canvas, state_key)
            delay_ms = 220

        cursors.append((state_key, frames, hx / WORK_PX, hy / WORK_PX, delay_ms, int(np.sum(canvas[:, :, 3] > 0))))

    written = []
    for state, frames, hx_n, hy_n, delay_ms, fg_px in cursors:
        mapping = STATE_MAP.get(state)
        if mapping is None:
            continue
        primary, aliases = mapping
        xcur_bytes = _pack_pixel_xcursor(frames, hx_n, hy_n, sizes=SIZES, delay_ms=delay_ms)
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
        written.append((state, primary, len(aliases), len(frames), fg_px, len(xcur_bytes)))

    for alt_root in (HOST_ICONS_LEGACY, HOST_ICONS_LOCAL):
        os.makedirs(alt_root, exist_ok=True)
        alt_link = os.path.join(alt_root, theme_name)
        if os.path.realpath(alt_link) != os.path.realpath(theme_dir):
            if os.path.lexists(alt_link):
                os.unlink(alt_link)
            os.symlink(theme_dir, alt_link)

    if preview_png:
        cell_w, cell_h = 196, 196
        cols = 6
        rows = (len(cursors) + cols - 1) // cols
        out_sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (24, 30, 46, 255))
        dr = ImageDraw.Draw(out_sheet)
        thumb_px = 160
        for idx, (state, frames, hx_n, hy_n, _dl, _fg) in enumerate(cursors):
            c = idx % cols
            r = idx // cols
            px0, py0 = c * cell_w, r * cell_h
            dr.rectangle([px0 + 4, py0 + 4, px0 + cell_w - 5, py0 + cell_h - 5], fill=(69, 93, 130, 255), outline=(108, 128, 168, 180))
            thumb = frames[0].resize((thumb_px, thumb_px), Image.Resampling.NEAREST)
            ix, iy = px0 + (cell_w - thumb_px) // 2, py0 + 10
            out_sheet.alpha_composite(thumb, (ix, iy))
            hpx = ix + int(round(hx_n * thumb_px))
            hpy = iy + int(round(hy_n * thumb_px))
            dr.line([(hpx - 6, hpy), (hpx + 6, hpy)], fill=(255, 110, 64, 245), width=1)
            dr.line([(hpx, hpy - 6), (hpx, hpy + 6)], fill=(255, 110, 64, 245), width=1)
            dr.text((px0 + 10, py0 + 176), f"{state[:14]} ({len(frames)}f)", fill=(236, 240, 250, 255))
        os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
        out_sheet.save(preview_png)

    return theme_dir, written


def main():
    parser = argparse.ArgumentParser(description="Build 80x80 animated pixel-art Alpine-Mechanic-Pixel cursor theme.")
    parser.add_argument("--sheet", default=DEFAULT_SHEET, help="Path to 6x3 pixel cursor sheet")
    parser.add_argument("--name", default=DEFAULT_THEME, help="Target cursor theme name")
    parser.add_argument("--icons-dir", default=HOST_ICONS_LOCAL, help="Target icons dir")
    parser.add_argument("--preview", default=None, help="Optional verification contact sheet PNG")
    args = parser.parse_args()

    theme_dir, written = build_theme(
        os.path.expanduser(args.sheet),
        args.name,
        os.path.expanduser(args.icons_dir),
        preview_png=args.preview,
    )
    print(f"Built {args.name} -> {theme_dir} ({len(written)} states)")
    for st, pri, al, nf, fg_px, nb in written:
        print(f"  {st:16s} -> {pri:12s} ({nf:2d} frames, {al:2d} aliases, fg={fg_px:4d}px, {nb // 1024:4d} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

