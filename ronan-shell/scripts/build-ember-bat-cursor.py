#!/usr/bin/python3
"""Build animated 64x64 pixel-art XCursor pack `Ember-Bat-Pixel` (18 states) from 6x3 sprite sheet."""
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

WORK_PX = 64
DEFAULT_SHEET = (
    "/home/ronancalloway/.gemini/antigravity/brain/"
    "5b71f3d3-0efc-4cc6-b9f3-bd70e3da648e/pixel_cursor_sheet_v2_1797332520529.jpg"
)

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


def _remove_slate_bg(cell_img):
    """Remove flat #586c87 slate-blue cell background cleanly without eroding grey fur."""
    rgb = np.array(cell_img.convert("RGB"), dtype=np.float32)
    h, w, _ = rgb.shape
    bluish = rgb[:, :, 2] - rgb[:, :, 0]

    # Sample top & side outer strip pixels that are distinctly slate-blue (never dark borders or wings)
    top_strip = rgb[2:14, :, :]
    top_blu = bluish[2:14, :]
    bg_samples = top_strip[top_blu >= 24.0]
    if len(bg_samples) >= 16:
        bg_rgb = np.median(bg_samples, axis=0)
    else:
        bg_rgb = np.array([87.0, 107.0, 134.0], dtype=np.float32)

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

    # Interior holes (inside 🚫, 🔍, ring, wing/arm gaps): require strong bluish dominance (bg b-r ~= 47 vs fur ~= 0..8)
    hole_mask = (dist < 30.0) & (bluish >= 20.0)
    bg_mask |= hole_mask

    # Clean 1px bluish slate fringe directly adjacent to background
    fg = ~bg_mask
    bg_d1 = (
        np.pad(bg_mask, 1, constant_values=True)[:-2, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[2:, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, :-2]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, 2:]
    )
    fringe = fg & bg_d1 & (dist < 46.0) & (bluish >= 14.0)
    bg_mask |= fringe

    out = np.zeros((h, w, 4), dtype=np.uint8)
    keep = ~bg_mask
    out[keep, :3] = rgb[keep].clip(0, 255).astype(np.uint8)
    out[keep, 3] = 255
    return Image.fromarray(out, mode="RGBA")


def _fit_to_64(rgba_img, anchor="bottom"):
    """Premultiplied BOX downsample preserving aspect ratio into full 64x64 canvas."""
    bbox = rgba_img.getbbox()
    if bbox:
        rgba_img = rgba_img.crop(bbox)
    w, h = rgba_img.size
    pad_box = 62 if anchor == "center" else 64

    scale = min(pad_box / max(1, w), pad_box / max(1, h))
    tw = max(8, min(WORK_PX, int(round(w * scale))))
    th = max(8, min(WORK_PX, int(round(h * scale))))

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
    rgb = np.zeros((th, tw, 3), dtype=np.uint8)
    nz = sa > 1.0
    rgb[nz] = np.clip((small[nz, :3] * 255.0) / sa[nz, None], 0, 255).astype(np.uint8)

    patch = np.zeros((th, tw, 4), dtype=np.uint8)
    patch[fg, :3] = rgb[fg]
    patch[fg, 3] = 255

    # Remove isolated 1px noise speckles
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
    if anchor == "center":
        oy = (WORK_PX - th) // 2
    else:
        oy = WORK_PX - th
    canvas[oy : oy + th, ox : ox + tw] = patch
    return canvas


def _split_top_left_icon_mask(canvas):
    """Identify pixels belonging to the top-left cursor icon so it stays rock-steady during breathing."""
    fg = canvas[:, :, 3] > 0
    # Start flood-fill from connected components that originate inside the top-left icon box
    seed_box = fg.copy()
    seed_box[28:, :] = False
    seed_box[:, 25:] = False

    # Exclude main character head if it touches bottom-right corner of seed_box (x >= 18, y >= 14)
    seed_box[14:, 18:] = False

    icon_mask = np.zeros((WORK_PX, WORK_PX), dtype=bool)
    visited = np.zeros((WORK_PX, WORK_PX), dtype=bool)
    ys, xs = np.where(seed_box)
    for sy, sx in zip(ys, xs):
        if visited[sy, sx]:
            continue
        comp = []
        q = deque([(int(sy), int(sx))])
        visited[sy, sx] = True
        while q:
            cy, cx = q.popleft()
            comp.append((cy, cx))
            for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                if 0 <= ny < WORK_PX and 0 <= nx < WORK_PX and not visited[ny, nx] and fg[ny, nx]:
                    # Don't let top-left icon flood past x=27 or y=36 into the character body
                    if nx <= 27 and ny <= 36:
                        visited[ny, nx] = True
                        q.append((ny, nx))
        if len(comp) <= 220:
            for cy, cx in comp:
                icon_mask[cy, cx] = True
    return icon_mask


def _animate_bust(canvas, dy_seq=(0, -1, 0, 0)):
    """Keep top-left icon pixels fixed while gently bobbing character bust vertically."""
    icon_mask = _split_top_left_icon_mask(canvas)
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
        # Always overlay steady icon on top so hotspot never shifts
        out[icon_mask] = canvas[icon_mask]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _animate_wait(canvas):
    """Keep central chibi head steady while rotating the outer 8 ember diamonds by 45 deg/frame."""
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 31.5, yy - 31.5)
    head_mask = (canvas[:, :, 3] > 0) & (dist <= 13.5)
    ring_arr = np.zeros_like(canvas)
    ring_mask = (canvas[:, :, 3] > 0) & (dist > 13.5)
    ring_arr[ring_mask] = canvas[ring_mask]
    ring_img = Image.fromarray(ring_arr, mode="RGBA")

    frames = []
    for k in range(8):
        rot = np.array(
            ring_img.rotate(-k * 45.0, resample=Image.Resampling.NEAREST, center=(31.5, 31.5)),
            dtype=np.uint8,
        )
        out = np.zeros_like(canvas)
        out[head_mask] = canvas[head_mask]
        bob_y = -1 if k in (2, 3) else 0
        if bob_y == -1:
            tmp = np.zeros_like(canvas)
            tmp[:-1][head_mask[1:]] = canvas[1:][head_mask[1:]]
            out = tmp
        r_fg = rot[:, :, 3] > 0
        out[r_fg] = rot[r_fg]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _animate_progress(canvas):
    """Rotate top-left segmented loading ring by 60 deg/frame while character gently breathes."""
    icon_mask = _split_top_left_icon_mask(canvas)
    ys, xs = np.where(icon_mask)
    if len(xs) == 0:
        return _animate_bust(canvas, (0, -1, 0, 0, -1, 0))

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
        dy = -1 if k in (1, 2) else 0
        if dy == 0:
            out[body_mask] = canvas[body_mask]
        else:
            out[:-1][body_mask[1:]] = canvas[1:][body_mask[1:]]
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
    """Keep center chibi/heart anchored while pulsing outer chevrons/brackets outward by 1px."""
    yy, xx = np.ogrid[:WORK_PX, :WORK_PX]
    dist = np.hypot(xx - 31.5, yy - 31.5)
    fg = canvas[:, :, 3] > 0
    center_mask = fg & (dist <= 11.5)
    outer = fg & (~center_mask)

    frames = []
    for step in range(4):
        p = 1 if step == 1 else 0
        out = np.zeros_like(canvas)
        if kind == "move":
            # Keep heart centered (bob 1px up on step 1), pulse 4 chevrons outward
            c_dy = -1 if step == 1 else 0
            c_part = _shift_mask(canvas, center_mask, 0, c_dy)
            top_m = outer & (yy < 22)
            bot_m = outer & (yy > 41)
            lft_m = outer & (xx < 22)
            rgt_m = outer & (xx > 41)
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
            lft_m = outer & (xx < 32)
            rgt_m = outer & (xx >= 32)
            for layer in (c_part, _shift_mask(canvas, lft_m, -p, 0), _shift_mask(canvas, rgt_m, p, 0)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        elif kind == "resize_v":
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            top_m = outer & (yy < 32)
            bot_m = outer & (yy >= 32)
            for layer in (c_part, _shift_mask(canvas, top_m, 0, -p), _shift_mask(canvas, bot_m, 0, p)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        elif kind == "resize_nwse":
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            tl_m = outer & (xx < 32) & (yy < 32)
            br_m = outer & ((xx >= 32) | (yy >= 32))
            for layer in (c_part, _shift_mask(canvas, tl_m, -p, -p), _shift_mask(canvas, br_m, p, p)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        else:  # resize_nesw
            c_part = _shift_mask(canvas, center_mask, 0, 0)
            tr_m = outer & (xx >= 32) & (yy < 32)
            bl_m = outer & ((xx < 32) | (yy >= 32))
            for layer in (c_part, _shift_mask(canvas, tr_m, p, -p), _shift_mask(canvas, bl_m, -p, p)):
                m = layer[:, :, 3] > 0
                out[m] = layer[m]
        frames.append(Image.fromarray(out, mode="RGBA"))
    return frames


def _detect_hotspot(canvas, state_key, kind):
    """Determine accurate 64x64 interaction hotspot coordinates."""
    if kind in ("wait", "resize_h", "resize_v", "resize_nwse", "resize_nesw", "move"):
        return 32, 32

    fg = canvas[:, :, 3] > 0
    icon_mask = _split_top_left_icon_mask(canvas)
    ys, xs = np.where(icon_mask)
    if len(xs) == 0:
        ys, xs = np.where(fg & (np.arange(WORK_PX)[:, None] < 24) & (np.arange(WORK_PX)[None, :] < 24))
    if len(xs) == 0:
        return 6, 6

    if state_key in ("ARROW", "POINTING_HAND"):
        # Top-leftmost pixel tip of arrow / index finger
        min_y = int(np.min(ys))
        top_xs = xs[ys <= min_y + 1]
        return max(1, min(20, int(np.min(top_xs)))), max(1, min(20, min_y))
    if state_key == "IBEAM":
        return max(2, min(20, int(round(np.mean(xs))))), max(4, min(24, int(round(np.mean(ys)))))
    if state_key == "CROSS":
        return max(2, min(22, int(round(np.mean(xs))))), max(2, min(22, int(round(np.mean(ys)))))
    if state_key == "PENCIL":
        # Bottom-right tip of angled pencil pointing at top-left, or top-left contact point
        return max(2, min(20, int(round(np.mean(xs))))), max(2, min(20, int(round(np.mean(ys)))))
    # HELP, BUSY, FORBIDDEN, UP_ARROW, ZOOM_IN, ZOOM_OUT, GRABBING
    return max(2, min(20, int(round(np.mean(xs))))), max(2, min(20, int(round(np.mean(ys)))))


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
        f"Comment=Ember Bat Dragon-Wolf 64x64 pixel-art animated cursor pack (18 states)\n"
        f"Inherits=Sakura-Dragon-Pixel,Ronan-Fursona-Pixel,Adwaita\n"
    )
    for fn in ("index.theme", "cursor.theme"):
        with open(os.path.join(theme_dir, fn), "w", encoding="utf-8") as fh:
            fh.write(meta)

    cursors = []
    for col, row, state_key, kind in CELL_SPECS:
        x0 = xs[col] + 4
        y0 = ys[row] + 4
        x1 = xs[col + 1] - 4
        y1 = ys[row + 1] - 4
        cell = sheet.crop((x0, y0, x1, y1))
        clean = _remove_slate_bg(cell)
        anchor = "center" if kind in ("wait", "resize_h", "resize_v", "resize_nwse", "resize_nesw", "move") else "bottom"
        canvas = _fit_to_64(clean, anchor=anchor)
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
            frames = _animate_bust(canvas)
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

    for alt_root in (os.path.expanduser("~/.icons"), os.path.expanduser("~/.local/share/icons")):
        os.makedirs(alt_root, exist_ok=True)
        alt_link = os.path.join(alt_root, theme_name)
        if os.path.realpath(alt_link) != os.path.realpath(theme_dir):
            if os.path.lexists(alt_link):
                os.unlink(alt_link)
            os.symlink(theme_dir, alt_link)

    if preview_png:
        cell_w, cell_h = 152, 152
        cols = 6
        rows = (len(cursors) + cols - 1) // cols
        out_sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (24, 30, 46, 255))
        dr = ImageDraw.Draw(out_sheet)
        for idx, (state, frames, hx_n, hy_n, _dl, _fg) in enumerate(cursors):
            c = idx % cols
            r = idx // cols
            px0, py0 = c * cell_w, r * cell_h
            dr.rectangle([px0 + 4, py0 + 4, px0 + cell_w - 5, py0 + cell_h - 5], outline=(108, 128, 168, 140))
            thumb = frames[0].resize((96, 96), Image.Resampling.NEAREST)
            ix, iy = px0 + 28, py0 + 16
            out_sheet.alpha_composite(thumb, (ix, iy))
            hpx = ix + int(round(hx_n * 96))
            hpy = iy + int(round(hy_n * 96))
            dr.line([(hpx - 5, hpy), (hpx + 5, hpy)], fill=(255, 110, 64, 245), width=1)
            dr.line([(hpx, hpy - 5), (hpx, hpy + 5)], fill=(255, 110, 64, 245), width=1)
            dr.text((px0 + 8, py0 + 122), f"{state[:14]} ({len(frames)}f)", fill=(236, 240, 250, 255))
        os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
        out_sheet.save(preview_png)

    return theme_dir, written


def main():
    parser = argparse.ArgumentParser(description="Build 64x64 animated pixel-art Ember-Bat-Pixel cursor theme.")
    parser.add_argument("--sheet", default=DEFAULT_SHEET, help="Path to 6x3 pixel cursor sheet")
    parser.add_argument("--name", default="Ember-Bat-Pixel", help="Target cursor theme name")
    parser.add_argument("--icons-dir", default=os.path.expanduser("~/.local/share/icons"), help="Target icons dir")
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
