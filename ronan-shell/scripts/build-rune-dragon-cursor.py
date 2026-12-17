#!/usr/bin/python3
"""Build animated 80x80 pixel-art XCursor pack `Rune-Dragon-Pixel` (18 states) from 6x3 sprite sheet."""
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
DEFAULT_THEME = "Rune-Dragon-Pixel"
DEFAULT_SHEET = os.path.expanduser("~/.config/ronan-shell/assets/rune-dragon-cursor-sheet.jpg")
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

# Tight reference palette sampled from fursuit reference (zero cream/peach leakage into muzzle/chest)
FUR_PALETTE = np.array(
    [
        [23, 22, 21],     # #171615 jet-black outline / collar / slit pupil / cheek black fur
        [38, 36, 35],     # #262423 charcoal shadow / paws / tiny nostrils
        [68, 67, 62],     # #44433e dark ash-grey bangs
        [98, 97, 90],     # #62615a mid ash-grey bangs highlight
        [146, 148, 158],  # #92949e cool silver-grey shade
        [179, 179, 189],  # #b3b3bd cool silver-grey bridge / shoulders
        [163, 164, 182],  # #a3a4b6 shaded cool sclera
        [208, 207, 221],  # #d0cfdd reference outer sclera
        [223, 226, 234],  # #dfe2ea white fur shadow
        [245, 246, 248],  # #f5f6f8 pure fur white (muzzle / chest / horns / icons)
        [208, 92, 28],    # #d05c1c deep flame-orange shade
        [242, 118, 34],   # #f27622 flame-orange rune / ear / cheek / V
        [255, 168, 94],   # #ffa85e warm orange highlight
    ],
    dtype=np.float32,
)

CRIMSON_ICON_PALETTE = np.vstack(
    [
        FUR_PALETTE,
        np.array([[204, 62, 44], [148, 42, 32]], dtype=np.float32),
    ]
)

COL_BLACK = np.array([23, 22, 21], dtype=np.uint8)
COL_CHARCOAL = np.array([38, 36, 35], dtype=np.uint8)
COL_OCHRE_DARK = np.array([156, 94, 52], dtype=np.uint8)
COL_OCHRE_MID = np.array([215, 133, 75], dtype=np.uint8)
COL_OCHRE_PALE = np.array([231, 209, 202], dtype=np.uint8)
COL_ORANGE_MAIN = np.array([242, 118, 34], dtype=np.uint8)
COL_WHITE_SHD = np.array([223, 226, 234], dtype=np.uint8)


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
        lo, hi = max(1, approx - 10), min(w - 1, approx + 10)
        xs.append(lo + int(np.argmin(col_mean[lo:hi])))
    xs.append(w)

    ys = [0]
    for r in range(1, 3):
        approx = int(round(r * h / 3.0))
        lo, hi = max(1, approx - 10), min(h - 1, approx + 10)
        ys.append(lo + int(np.argmin(row_mean[lo:hi])))
    ys.append(h)
    return xs, ys


def _remove_slate_bg(cell_img):
    """Remove flat slate-blue cell background cleanly without eroding grey/white fur."""
    rgb = np.array(cell_img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    bluish = rgb[:, :, 2] - rgb[:, :, 0]

    top_strip = rgb[2:14, :, :]
    top_blu = bluish[2:14, :]
    bg_samples = top_strip[top_blu >= 24.0]
    bg_rgb = np.median(bg_samples, axis=0) if len(bg_samples) >= 16 else np.array([80.0, 104.0, 140.0])

    dist = np.linalg.norm(rgb - bg_rgb[None, None, :], axis=2)
    border_cand = dist < 38.0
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

    hole_mask = (dist < 32.0) & (bluish >= 22.0)
    bg_mask |= hole_mask

    fg = ~bg_mask
    bg_d1 = (
        np.pad(bg_mask, 1, constant_values=True)[:-2, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[2:, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, :-2]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, 2:]
    )
    fringe = fg & bg_d1 & (dist < 48.0) & (bluish >= 16.0)
    bg_mask |= fringe

    out = np.zeros((h, w, 4), dtype=np.uint8)
    keep = ~bg_mask
    out[keep, :3] = rgb[keep].clip(0, 255).astype(np.uint8)
    out[keep, 3] = 255
    return Image.fromarray(out, mode="RGBA")


def _find_eyebrow_and_eye_band(canvas, state_key):
    """Locate slanted dark brow lid & eye socket rows on the 80x80 grid."""
    fg = canvas[:, :, 3] > 0
    rgb = canvas[:, :, :3]
    is_black = fg & (rgb[:, :, 0] <= 38) & (rgb[:, :, 1] <= 38) & (rgb[:, :, 2] <= 38)

    y_search0 = 47 if state_key == "FORBIDDEN" else 30
    y_search1 = 65 if state_key == "FORBIDDEN" else 45

    best_y = 37 if state_key != "FORBIDDEN" else 56
    best_score = -1
    for y in range(y_search0, y_search1):
        l_cnt = int(is_black[y, 23:37].sum())
        r_cnt = int(is_black[y, 42:56].sum())
        if l_cnt >= 4 and r_cnt >= 4 and l_cnt + r_cnt > best_score:
            best_score = l_cnt + r_cnt
            best_y = y

    return best_y, best_y + 1, min(79, best_y + 6)


def _refine_face_features(canvas, state_key, src_arr, ox, oy, tw, th):
    """Enforce reference ochre irises, 1px vertical reptile slit pupils, single cheek V-marks, and 2 nostril dots."""
    fg = canvas[:, :, 3] > 0
    rgb = canvas[:, :, :3]
    sh, sw, _ = src_arr.shape

    _brow_y, eye_y0, eye_y1 = _find_eyebrow_and_eye_band(canvas, state_key)

    r_s, g_s, b_s = src_arr[:, :, 0], src_arr[:, :, 1], src_arr[:, :, 2]
    luma_s = 0.299 * r_s + 0.587 * g_s + 0.114 * b_s
    src_fg = src_arr[:, :, 3] >= 120.0
    src_warm_iris = src_fg & ((r_s - b_s) > 30.0) & (r_s > 125.0) & (b_s < 150.0) & (luma_s > 75.0)
    src_dark = src_fg & (luma_s < 85.0)

    # Left eye [23..36] and right eye [41..55]
    for ex0, ex1 in ((23, 36), (41, 55)):
        iris_cells = []
        slit_col_votes = {}
        for py in range(eye_y0, eye_y1):
            ry = py - oy
            if not (0 <= ry < th):
                continue
            sy0 = int(round(ry * sh / th))
            sy1 = max(sy0 + 1, int(round((ry + 1) * sh / th)))
            for px in range(ex0, ex1):
                rx = px - ox
                if not (0 <= rx < tw) or not fg[py, px]:
                    continue
                sx0 = int(round(rx * sw / tw))
                sx1 = max(sx0 + 1, int(round((rx + 1) * sw / tw)))
                sub_fg = src_fg[sy0:sy1, sx0:sx1]
                if not np.any(sub_fg):
                    continue
                w_frac = float(np.sum(src_warm_iris[sy0:sy1, sx0:sx1])) / float(np.sum(sub_fg))
                d_frac = float(np.sum(src_dark[sy0:sy1, sx0:sx1])) / float(np.sum(sub_fg))
                if w_frac >= 0.22:
                    iris_cells.append((py, px, d_frac, w_frac))
                    if d_frac >= 0.15:
                        slit_col_votes[px] = slit_col_votes.get(px, 0.0) + d_frac

        if not iris_cells:
            continue

        ys_i = [p[0] for p in iris_cells]
        xs_i = [p[1] for p in iris_cells]
        ymin, ymax = min(ys_i), max(ys_i)
        xmin, xmax = min(xs_i), max(xs_i)

        for py, px, _df, _wf in iris_cells:
            if py == ymin and ymax > ymin:
                rgb[py, px] = COL_OCHRE_DARK
            elif py == ymax and ymax - ymin >= 2:
                rgb[py, px] = COL_OCHRE_PALE
            else:
                rgb[py, px] = COL_OCHRE_MID

        if state_key == "ZOOM_OUT" and (ymax - ymin <= 1):
            continue

        if slit_col_votes:
            inner_cands = (
                [cx for cx in slit_col_votes if xmin < cx < xmax]
                if (xmax - xmin >= 2)
                else list(slit_col_votes.keys())
            )
            slit_x = max(inner_cands or list(slit_col_votes.keys()), key=lambda cx: slit_col_votes[cx])
        else:
            slit_x = int(round(np.median(xs_i)))

        mid_y = (ymin + ymax) // 2
        if xmax - xmin < 2:
            for nx in (slit_x - 1, slit_x + 1):
                if ex0 <= nx < ex1 and fg[mid_y, nx]:
                    c_cur = tuple(int(v) for v in rgb[mid_y, nx])
                    if c_cur in ((208, 207, 221), (163, 164, 182), (38, 36, 35)):
                        rgb[mid_y, nx] = COL_OCHRE_MID
                        if ymax > ymin and tuple(int(v) for v in rgb[ymin, nx]) in ((208, 207, 221), (163, 164, 182)):
                            rgb[ymin, nx] = COL_OCHRE_DARK

        slit_y0 = ymin
        slit_y1 = ymax if state_key != "BUSY" else min(ymax, ymin + 3)
        for sy_p in range(slit_y0, slit_y1 + 1):
            if fg[sy_p, slit_x]:
                rgb[sy_p, slit_x] = COL_BLACK
        for nx in (slit_x - 1, slit_x + 1):
            if ex0 <= nx < ex1 and fg[mid_y, nx]:
                if tuple(int(v) for v in rgb[mid_y, nx]) not in ((215, 133, 75), (231, 209, 202), (156, 94, 52)):
                    rgb[mid_y, nx] = COL_OCHRE_MID

    # Keep single primary orange cheek V-mark crisp & remove any tiny lower cheek speck
    cy0 = min(78, eye_y1)
    cy1 = min(79, eye_y1 + 6)
    for py in range(cy0, cy1):
        ry = py - oy
        if not (0 <= ry < th):
            continue
        sy0 = int(round(ry * sh / th))
        sy1 = max(sy0 + 1, int(round((ry + 1) * sh / th)))
        for px in range(20, 60):
            rx = px - ox
            if not (0 <= rx < tw) or not fg[py, px]:
                continue
            sx0 = int(round(rx * sw / tw))
            sx1 = max(sx0 + 1, int(round((rx + 1) * sw / tw)))
            sub_fg = src_fg[sy0:sy1, sx0:sx1]
            if not np.any(sub_fg):
                continue
            w_cnt = int(np.sum(src_warm_iris[sy0:sy1, sx0:sx1]))
            if py <= eye_y1 + 2 and (px <= 30 or px >= 46) and w_cnt / float(np.sum(sub_fg)) >= 0.35:
                rgb[py, px] = COL_ORANGE_MAIN
            elif py >= eye_y1 + 3 and (px <= 29 or px >= 47):
                if tuple(int(v) for v in rgb[py, px]) in ((242, 118, 34), (208, 92, 28), (255, 168, 94)):
                    rgb[py, px] = COL_WHITE_SHD

    # Sharpen the 2 tiny dragon nostril points on white snout
    ny0 = min(77, eye_y1 + 2)
    ny1 = min(78, eye_y1 + 9)
    for py in range(ny0, ny1):
        ry = py - oy
        if not (0 <= ry < th):
            continue
        sy0 = int(round(ry * sh / th))
        sy1 = max(sy0 + 1, int(round((ry + 1) * sh / th)))
        for px in range(31, 45):
            rx = px - ox
            if not (0 <= rx < tw) or not fg[py, px]:
                continue
            if tuple(int(v) for v in rgb[py, px]) in ((179, 179, 189), (146, 148, 158), (223, 226, 234)):
                sx0 = int(round(rx * sw / tw))
                sx1 = max(sx0 + 1, int(round((rx + 1) * sw / tw)))
                if np.sum(src_fg[sy0:sy1, sx0:sx1] & (luma_s[sy0:sy1, sx0:sx1] < 85.0)) >= 2:
                    nbr_w = sum(
                        1
                        for dy in (-1, 0, 1)
                        for dx in (-1, 0, 1)
                        if fg[py + dy, px + dx]
                        and tuple(int(v) for v in rgb[py + dy, px + dx]) in ((245, 246, 248), (223, 226, 234))
                    )
                    if nbr_w >= 6:
                        rgb[py, px] = COL_CHARCOAL


def _fit_and_quantize_80(rgba_img, state_key, anchor="bottom"):
    """Premultiplied BOX downsample preserving aspect ratio into 80x80 quantized pixel canvas."""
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
    fg = sa >= 125.0
    rgb = np.zeros((th, tw, 3), dtype=np.float32)
    nz = sa > 1.0
    rgb[nz] = np.clip((small[nz, :3] * 255.0) / sa[nz, None], 0.0, 255.0)

    luma_q = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    chroma_q = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    bright_fur = fg & (luma_q > 224.0) & (chroma_q < 26.0)
    rgb[bright_fur] = np.clip(rgb[bright_fur] * 0.35 + np.array([245.0, 246.0, 248.0]) * 0.65, 0, 255)

    flat_rgb = rgb.reshape(-1, 3)
    dists_base = np.sum((flat_rgb[:, None, :] - FUR_PALETTE[None, :, :]) ** 2, axis=2)
    quant_rgb = FUR_PALETTE[np.argmin(dists_base, axis=1)].reshape(th, tw, 3).astype(np.uint8)

    if state_key in ("FORBIDDEN", "BUSY"):
        dists_crim = np.sum((flat_rgb[:, None, :] - CRIMSON_ICON_PALETTE[None, :, :]) ** 2, axis=2)
        crim_rgb = CRIMSON_ICON_PALETTE[np.argmin(dists_crim, axis=1)].reshape(th, tw, 3).astype(np.uint8)
        yy, xx = np.ogrid[:th, :tw]
        icon_zone = (yy < 35) & (xx < 33)
        quant_rgb[icon_zone] = crim_rgb[icon_zone]

    r_s, g_s, b_s = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
    luma_src = 0.299 * r_s + 0.587 * g_s + 0.114 * b_s
    chroma_src = np.maximum(np.maximum(r_s, g_s), b_s) - np.minimum(np.minimum(r_s, g_s), b_s)
    src_fg = arr[:, :, 3] >= 120.0
    src_ink = src_fg & (chroma_src < 32.0) & (luma_src < 35.0)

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
            if cnt_fg > 0:
                cnt_ink = int(np.sum(src_ink[y0:y1, x0:x1]))
                if cnt_ink / cnt_fg >= 0.40:
                    quant_rgb[oy, ox] = COL_BLACK
                elif oy < 35 and ox < 33 and np.sum(sub_fg & (luma_src[y0:y1, x0:x1] < 80.0)) >= max(2, int(0.35 * cnt_fg)):
                    if (
                        oy == 0 or ox == 0 or not fg[oy - 1, ox] or not fg[oy, ox - 1]
                        or (oy + 1 < th and not fg[oy + 1, ox]) or (ox + 1 < tw and not fg[oy, ox + 1])
                    ):
                        quant_rgb[oy, ox] = COL_BLACK

    patch = np.zeros((th, tw, 4), dtype=np.uint8)
    patch[fg, :3] = quant_rgb[fg]
    patch[fg, 3] = 255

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

    if anchor == "bottom":
        _refine_face_features(canvas, state_key, arr, ox, oy, tw, th)

    return canvas


def _split_top_left_icon_mask(canvas, state_key="ARROW"):
    """Identify pixels belonging to the top-left cursor icon cleanly per state without catching ear/hair."""
    fg = canvas[:, :, 3] > 0
    rgb = canvas[:, :, :3]
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]

    if state_key == "BUSY":
        # Loading ring centered top-left (~17.5, 12.5); exclude fur/hair tones where ring grazes left ear
        fur_colors = {
            (245, 246, 248), (223, 226, 234), (179, 179, 189), (146, 148, 158),
            (208, 207, 221), (163, 164, 182), (98, 97, 90), (68, 67, 62),
        }
        cand = fg & (np.hypot(xx - 17.5, yy - 12.5) <= 13.6) & (xx <= 29) & (yy <= 24)
        mask = np.zeros((WORK_PX, WORK_PX), dtype=bool)
        ys, xs = np.where(cand)
        for py, px in zip(ys, xs):
            if px >= 27 and py >= 16:
                continue
            if tuple(int(v) for v in rgb[py, px]) not in fur_colors:
                mask[py, px] = True
        return mask

    bounds = {
        "ARROW": (22, 21, None),
        "WHATSTHIS": (22, 23, None),
        "IBEAM": (21, 47, None),
        "ZOOM_IN": (21, 17, None),
        "POINTING_HAND": (23, 15, None),
        "FORBIDDEN": (32, 30, None),
        "CROSS": (30, 23, lambda x, y: not (x >= 23 and y >= 14)),
        "UP_ARROW": (22, 23, None),
        "PENCIL": (22, 16, None),
        "ZOOM_OUT": (28, 19, lambda x, y: not (x >= 28 and y >= 14) and not (x >= 23 and y >= 19)),
        "GRABBING": (23, 19, None),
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
    """Keep central mini-head steady while rotating the outer 8 rune diamonds by 45 deg/frame."""
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 39.5, yy - 39.5)
    head_mask = (canvas[:, :, 3] > 0) & (dist <= 17.0)
    ring_arr = np.zeros_like(canvas)
    ring_mask = (canvas[:, :, 3] > 0) & (dist > 17.0)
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
    """Rotate top-left segmented loading ring by 60 deg/frame while character gently breathes."""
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
    """Keep center chibi/rune anchored while pulsing outer chevrons/brackets outward by 1px."""
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 39.5, yy - 39.5)
    fg = canvas[:, :, 3] > 0
    center_mask = fg & (dist <= 15.0)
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
        # Bottom-right writing nib tip of the angled top-left pencil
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
        f"Comment=Rune Dragon 80x80 pixel-art animated cursor pack (18 states)\n"
        f"Inherits=Ember-Bat-Pixel,Sakura-Dragon-Pixel,Adwaita\n"
    )
    for fn in ("index.theme", "cursor.theme"):
        with open(os.path.join(theme_dir, fn), "w", encoding="utf-8") as fh:
            fh.write(meta)

    canvases = {}
    for col, row, state_key, kind in CELL_SPECS:
        x0 = xs[col] + 4
        y0 = ys[row] + 4
        x1 = xs[col + 1] - 4
        y1 = ys[row + 1] - 4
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
        thumb_px = 160  # 2x NEAREST of 80x80
        for idx, (state, frames, hx_n, hy_n, _dl, _fg) in enumerate(cursors):
            c = idx % cols
            r = idx // cols
            px0, py0 = c * cell_w, r * cell_h
            dr.rectangle([px0 + 4, py0 + 4, px0 + cell_w - 5, py0 + cell_h - 5], fill=(82, 106, 138, 255), outline=(108, 128, 168, 180))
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
    parser = argparse.ArgumentParser(description="Build 80x80 animated pixel-art Rune-Dragon-Pixel cursor theme.")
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
