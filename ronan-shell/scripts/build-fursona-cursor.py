#!/usr/bin/python3
"""Build animated XCursor theme `Ronan-Fursona` from the 3x2 fursona chibi sprite sheet."""
import argparse
from collections import deque
import importlib.util
import io
import math
import os
import struct
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))


def _load_xcursor_mod():
    path = os.path.join(SCRIPTS_DIR, "curskin-to-xcursor.py")
    spec = importlib.util.spec_from_file_location("curskin_to_xcursor", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_XC = _load_xcursor_mod()
SIZES = _XC.SIZES
STATE_MAP = _XC.STATE_MAP


def pack_xcursor_bytes(frames, hx_norm, hy_norm, sizes=SIZES, delay_ms=80):
    """Build multi-size animated XCursor binary directly from RGBA PIL frames (no asymmetric crop)."""
    chunks = []
    for sz in sizes:
        xhot = max(0, min(sz - 1, int(round(hx_norm * sz))))
        yhot = max(0, min(sz - 1, int(round(hy_norm * sz))))
        for src in frames:
            resized = src.resize((sz, sz), Image.Resampling.LANCZOS)
            pixels = _XC._to_premult_argb32_le(resized)
            chunks.append((sz, sz, sz, xhot, yhot, delay_ms, pixels))

    ntoc = len(chunks)
    offset = _XC.XCURSOR_HEADER_SIZE + ntoc * 12
    toc = bytearray()
    body = bytearray()
    for subtype, w, h, xhot, yhot, delay, pixels in chunks:
        toc.extend(struct.pack("<III", _XC.XCURSOR_IMAGE_TYPE, subtype, offset))
        hdr = struct.pack(
            "<IIIIIIIII",
            36,
            _XC.XCURSOR_IMAGE_TYPE,
            subtype,
            1,
            w,
            h,
            xhot,
            yhot,
            delay,
        )
        body.extend(hdr)
        body.extend(pixels)
        offset += 36 + len(pixels)

    file_hdr = struct.pack(
        "<4sIII",
        _XC.XCURSOR_MAGIC,
        _XC.XCURSOR_HEADER_SIZE,
        _XC.XCURSOR_VERSION,
        ntoc,
    )
    return bytes(file_hdr + toc + body)

WORK_SIZE = 256
OUTLINE = (24, 28, 44, 255)
CYAN = (56, 216, 245, 255)
CYAN_LIGHT = (178, 244, 255, 255)
COBALT = (30, 92, 200, 255)
GOLD = (246, 201, 69, 255)
WHITE = (248, 251, 255, 255)
CRIMSON = (232, 62, 92, 255)


def _find_split_valley(profile, approx_pos, search_radius):
    """Find column/row index with minimal foreground pixels near approx_pos."""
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
    """Return how strongly each pixel matches pure magenta chroma-key."""
    r = rgb_arr[:, :, 0].astype(np.float32)
    g = rgb_arr[:, :, 1].astype(np.float32)
    b = rgb_arr[:, :, 2].astype(np.float32)
    # Distance to (255, 0, 255) + magenta excess over green
    excess = np.minimum(r, b) - g
    rb_diff = np.abs(r - b)
    return excess, rb_diff, r, g, b


def _remove_magenta_bg(cell_img):
    """Remove solid magenta background (including enclosed gaps) and despill 1-2px fringes."""
    rgb = np.array(cell_img.convert("RGB"), dtype=np.uint8)
    h, w, _ = rgb.shape
    excess, rb_diff, r, g, b = _magenta_score(rgb)

    # Liberal background candidate (border flood-fill) and hole candidate (safe because fursona has zero magenta)
    bg_cand = (r > 120) & (b > 120) & (excess > 32) & (rb_diff < 105)
    strict_hole = (r > 115) & (b > 115) & (excess > 35) & (rb_diff < 85)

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

    # Also drop enclosed magenta islands (between paws, ear loops, etc.)
    bg_mask |= strict_hole

    alpha = np.where(bg_mask, 0.0, 255.0).astype(np.float32)

    # Identify 1px and 2px boundary rings around transparent background
    fg = ~bg_mask
    bg_dilated_1 = (
        np.pad(bg_mask, 1, constant_values=True)[:-2, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[2:, 1:-1]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, :-2]
        | np.pad(bg_mask, 1, constant_values=True)[1:-1, 2:]
    )
    ring1 = fg & bg_dilated_1
    ring1_dilated = (
        np.pad(ring1, 1, constant_values=False)[:-2, 1:-1]
        | np.pad(ring1, 1, constant_values=False)[2:, 1:-1]
        | np.pad(ring1, 1, constant_values=False)[1:-1, :-2]
        | np.pad(ring1, 1, constant_values=False)[1:-1, 2:]
    )
    ring2 = fg & ring1_dilated

    # Feather & despill anti-aliased edge pixels tinted with magenta
    fringe1 = ring1 & (excess > 8) & (rb_diff < 120)
    alpha[fringe1] = np.clip(255.0 - excess[fringe1] * 3.4, 0.0, 255.0)

    despill_mask = ring2 & (excess > 5)
    out_r = r.copy()
    out_g = g.copy()
    out_b = b.copy()

    # Clamp magenta cast by pulling min(R, B) bleed down toward neutral/G
    neutral = g[despill_mask] + 6.0
    out_r[despill_mask] = np.minimum(out_r[despill_mask], neutral)
    out_b[despill_mask] = np.minimum(out_b[despill_mask], neutral)

    # Drop completely stray 1px speckling artifacts
    rgba = np.dstack([out_r, out_g, out_b, alpha]).clip(0, 255).astype(np.uint8)
    img = Image.fromarray(rgba, mode="RGBA")
    bbox = img.getbbox()
    if bbox:
        img = img.crop(bbox)
    return img


def extract_6_sprites(sheet_path, debug_out=None):
    """Split a 3x2 magenta-keyed sprite sheet into 6 clean transparent RGBA sprites."""
    raw = Image.open(sheet_path).convert("RGB")
    arr = np.array(raw, dtype=np.uint8)
    h, w, _ = arr.shape
    excess, rb_diff, r, g, b = _magenta_score(arr)
    fg = ~((r > 130) & (b > 130) & (excess > 40) & (rb_diff < 100))

    col_prof = fg.sum(axis=0)
    row_prof = fg.sum(axis=1)
    x1 = _find_split_valley(col_prof, w / 3.0, w * 0.12)
    x2 = _find_split_valley(col_prof, 2.0 * w / 3.0, w * 0.12)
    y1 = _find_split_valley(row_prof, h / 2.0, h * 0.14)

    xs = [0, x1, x2, w]
    ys = [0, y1, h]
    names = ["idle", "thinking", "happy", "dizzy", "worried", "mini"]
    sprites = {}
    idx = 0
    for r_idx in range(2):
        for c_idx in range(3):
            crop = raw.crop((xs[c_idx], ys[r_idx], xs[c_idx + 1], ys[r_idx + 1]))
            sprites[names[idx]] = _remove_magenta_bg(crop)
            idx += 1

    if debug_out:
        dbg = Image.new("RGBA", (3 * 220, 2 * 220), (14, 22, 34, 255))
        draw = ImageDraw.Draw(dbg)
        for i, name in enumerate(names):
            cx = (i % 3) * 220
            cy = (i // 3) * 220
            draw.rectangle([cx + 4, cy + 4, cx + 215, cy + 215], outline=(0, 229, 255, 110))
            sp = _fit_sprite(sprites[name], 180)
            dbg.alpha_composite(sp, (cx + (220 - sp.width) // 2, cy + (220 - sp.height) // 2 - 6))
            draw.text((cx + 12, cy + 196), name, fill=(230, 240, 250, 255))
        os.makedirs(os.path.dirname(os.path.abspath(debug_out)), exist_ok=True)
        dbg.save(debug_out)

    return sprites


def _fit_sprite(sprite, max_box):
    """Scale sprite uniformly to fit inside max_box x max_box."""
    w, h = sprite.size
    scale = min(max_box / max(1, w), max_box / max(1, h))
    nw = max(1, int(round(w * scale)))
    nh = max(1, int(round(h * scale)))
    return sprite.resize((nw, nh), Image.Resampling.LANCZOS)


def _place_bob(canvas, sprite, cx, cy, bob_y=0.0, rot_deg=0.0, scale_y=1.0):
    """Composite sprite onto canvas with subtle squash/stretch, rotation, and vertical bob."""
    if abs(scale_y - 1.0) > 1e-3:
        nw = sprite.width
        nh = max(1, int(round(sprite.height * scale_y)))
        sp = sprite.resize((nw, nh), Image.Resampling.BICUBIC)
    else:
        sp = sprite
    if abs(rot_deg) > 0.15:
        sp = sp.rotate(rot_deg, resample=Image.Resampling.BICUBIC, expand=True)
    px = int(round(cx - sp.width / 2))
    py = int(round(cy - sp.height / 2 + bob_y))
    canvas.alpha_composite(sp, (px, py))


def _draw_pointer_arrow(draw, tip_x, tip_y, scale=1.0, glow=0.0):
    """Draw a bold cyber-cyan + gold pointer arrow anchored at (tip_x, tip_y)."""
    pts_rel = [
        (0, 0),
        (0, 68),
        (16, 52),
        (28, 76),
        (40, 70),
        (28, 46),
        (49, 44),
    ]
    pts = [(tip_x + x * scale, tip_y + y * scale) for x, y in pts_rel]
    draw.polygon(pts, fill=CYAN if glow < 0.5 else CYAN_LIGHT, outline=OUTLINE, width=max(4, int(5 * scale)))
    # Gold inner accent triangle
    inner_rel = [(6, 13), (6, 51), (18, 40), (35, 39)]
    inner = [(tip_x + x * scale, tip_y + y * scale) for x, y in inner_rel]
    draw.polygon(inner, fill=WHITE)
    stripe = [(tip_x + 7 * scale, tip_y + 18 * scale), (tip_x + 7 * scale, tip_y + 42 * scale), (tip_x + 21 * scale, tip_y + 34 * scale)]
    draw.polygon(stripe, fill=GOLD)


def _draw_paw_pointer(draw, tip_x, tip_y, scale=1.0):
    """Draw a cute white-and-cyan furry paw pointer anchored near (tip_x, tip_y)."""
    # Elongated pointing index paw + curled fingers + rounded palm
    pts = [
        (tip_x + 0 * scale, tip_y + 0 * scale),
        (tip_x + 6 * scale, tip_y + 38 * scale),
        (tip_x + 12 * scale, tip_y + 56 * scale),
        (tip_x + 28 * scale, tip_y + 62 * scale),
        (tip_x + 44 * scale, tip_y + 54 * scale),
        (tip_x + 50 * scale, tip_y + 36 * scale),
        (tip_x + 41 * scale, tip_y + 24 * scale),
        (tip_x + 25 * scale, tip_y + 22 * scale),
        (tip_x + 16 * scale, tip_y + 4 * scale),
    ]
    w_line = max(4, int(5 * scale))
    draw.polygon(pts, fill=WHITE, outline=OUTLINE, width=w_line)
    # Soft tan fur wrist cuff accent
    draw.ellipse(
        [tip_x + 16 * scale, tip_y + 34 * scale, tip_x + 39 * scale, tip_y + 53 * scale],
        fill=CYAN,
        outline=COBALT,
        width=max(2, int(2.5 * scale)),
    )
    # Cute cyan/gold toe beans
    for bx, by in ((23, 25), (34, 28), (41, 35)):
        draw.ellipse(
            [tip_x + bx * scale, tip_y + by * scale, tip_x + (bx + 8) * scale, tip_y + (by + 8) * scale],
            fill=GOLD,
            outline=OUTLINE,
            width=max(1, int(2 * scale)),
        )


def _draw_question_mark(draw, cx, cy, bob=0.0):
    """Draw a bold glowing cyan & gold question mark."""
    y = cy + bob
    # Curved top of '?' via thick arc + stem + dot
    bbox = [cx - 22, y - 34, cx + 22, y + 6]
    draw.arc(bbox, start=185, end=35, fill=OUTLINE, width=18)
    draw.arc(bbox, start=190, end=30, fill=CYAN, width=11)
    # Hook to stem
    draw.rounded_rectangle([cx - 6, y - 4, cx + 6, y + 14], radius=5, fill=CYAN, outline=OUTLINE, width=3)
    draw.ellipse([cx - 7, y + 20, cx + 7, y + 34], fill=GOLD, outline=OUTLINE, width=3)


def _draw_ibeam(draw, cx, top_y, bot_y, pulse=0.0):
    """Draw crisp cyan-outlined text cursor I-beam."""
    serif = 18
    lw_out = 13
    lw_in = 7
    col = CYAN if pulse < 0.5 else CYAN_LIGHT
    draw.line([(cx, top_y), (cx, bot_y)], fill=OUTLINE, width=lw_out)
    draw.line([(cx - serif, top_y), (cx + serif, top_y)], fill=OUTLINE, width=lw_out)
    draw.line([(cx - serif, bot_y), (cx + serif, bot_y)], fill=OUTLINE, width=lw_out)
    draw.line([(cx, top_y), (cx, bot_y)], fill=col, width=lw_in)
    draw.line([(cx - serif + 1, top_y), (cx + serif - 1, top_y)], fill=WHITE, width=lw_in - 1)
    draw.line([(cx - serif + 1, bot_y), (cx + serif - 1, bot_y)], fill=WHITE, width=lw_in - 1)


def _draw_forbidden(draw, cx, cy, r=34, pulse=0.0):
    """Draw crisp classic crimson-and-white prohibited circle badge."""
    col = CRIMSON if pulse < 0.5 else (250, 78, 108, 255)
    # Dark outer ring -> crimson ring -> dark translucent center -> bold crimson slash
    draw.ellipse([cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4], fill=WHITE, outline=OUTLINE, width=4)
    draw.ellipse([cx - r + 2, cy - r + 2, cx + r - 2, cy + r - 2], fill=(24, 30, 46, 215), outline=col, width=11)
    d = int(r * 0.64)
    draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=OUTLINE, width=15)
    draw.line([(cx - d, cy - d), (cx + d, cy + d)], fill=col, width=9)


def _draw_chevron(draw, cx, cy, angle_deg, size=24, fill_col=CYAN):
    """Draw a chunky diamond-tipped directional chevron pointing at angle_deg (0 = right)."""
    rad = math.radians(angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def rot(px, py):
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)

    # Thick chevron wing + arrow tip
    pts = [
        rot(size, 0),
        rot(-size * 0.55, -size * 0.95),
        rot(-size * 0.95, -size * 0.55),
        rot(size * 0.12, 0),
        rot(-size * 0.95, size * 0.55),
        rot(-size * 0.55, size * 0.95),
    ]
    draw.polygon(pts, fill=fill_col, outline=OUTLINE, width=4)


def _draw_spinner_arc(draw, cx, cy, r, angle_deg):
    """Draw an animated cyber-cyan + gold circular spinner ring."""
    bbox = [cx - r, cy - r, cx + r, cy + r]
    draw.ellipse(bbox, outline=(24, 30, 48, 220), width=11)
    draw.arc(bbox, start=angle_deg, end=angle_deg + 210, fill=OUTLINE, width=13)
    draw.arc(bbox, start=angle_deg, end=angle_deg + 205, fill=CYAN, width=7)
    draw.arc(bbox, start=angle_deg + 225, end=angle_deg + 305, fill=GOLD, width=7)


def _draw_sparkle(draw, cx, cy, r, color):
    """Draw a 4-point diamond star mote."""
    pts = [
        (cx, cy - r),
        (cx + r * 0.34, cy - r * 0.34),
        (cx + r, cy),
        (cx + r * 0.34, cy + r * 0.34),
        (cx, cy + r),
        (cx - r * 0.34, cy + r * 0.34),
        (cx - r, cy),
        (cx - r * 0.34, cy - r * 0.34),
    ]
    draw.polygon(pts, fill=color, outline=OUTLINE, width=2)


def _frames_to_png_blobs(frames):
    blobs = []
    for im in frames:
        buf = io.BytesIO()
        im.save(buf, format="PNG")
        blobs.append(buf.getvalue())
    return blobs


def build_all_cursor_animations(sprites):
    """Generate animated frame lists + hotspots for all 13 XCursor states."""
    idle = _fit_sprite(sprites["idle"], 172)
    thinking = _fit_sprite(sprites["thinking"], 172)
    happy = _fit_sprite(sprites["happy"], 172)
    dizzy = _fit_sprite(sprites["dizzy"], 172)
    worried = _fit_sprite(sprites["worried"], 172)
    mini = _fit_sprite(sprites["mini"], 104)
    mini_small = _fit_sprite(sprites["mini"], 86)

    cursors = []

    # 1. ARROW (default) - breathing chibi + cyan/gold pointer
    frames = []
    for i in range(10):
        t = (i / 10.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, idle, 152, 156, bob_y=4.0 * math.sin(t), scale_y=1.0 + 0.025 * math.sin(t))
        dr = ImageDraw.Draw(im)
        _draw_pointer_arrow(dr, 18, 18, scale=1.18, glow=0.5 + 0.5 * math.sin(t))
        frames.append(im)
    cursors.append(("ARROW", frames, 18 / WORK_SIZE, 18 / WORK_SIZE, 95))

    # 2. WHATSTHIS (help) - thinking chibi + bobbing '?' + small pointer
    frames = []
    for i in range(10):
        t = (i / 10.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, thinking, 152, 156, bob_y=3.5 * math.sin(t), rot_deg=2.5 * math.sin(t))
        dr = ImageDraw.Draw(im)
        _draw_pointer_arrow(dr, 16, 16, scale=0.82, glow=0.4)
        _draw_question_mark(dr, 68, 86, bob=-6.0 * math.sin(t))
        frames.append(im)
    cursors.append(("WHATSTHIS", frames, 16 / WORK_SIZE, 16 / WORK_SIZE, 95))

    # 3. IBEAM (text) - chibi typing gently beside crisp cyan I-beam
    frames = []
    for i in range(8):
        t = (i / 8.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, idle, 160, 156, bob_y=4.0 * abs(math.sin(t)), rot_deg=1.5 * math.sin(t))
        dr = ImageDraw.Draw(im)
        _draw_ibeam(dr, 44, 34, 152, pulse=0.5 + 0.5 * math.sin(t * 2))
        frames.append(im)
    cursors.append(("IBEAM", frames, 44 / WORK_SIZE, 93 / WORK_SIZE, 95))

    # 4. BUSY (progress) - dizzy chibi + spinning cyan/gold ring + pointer
    frames = []
    for i in range(12):
        t = (i / 12.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, dizzy, 154, 158, bob_y=3.0 * math.sin(t * 2), rot_deg=4.5 * math.sin(t))
        dr = ImageDraw.Draw(im)
        _draw_pointer_arrow(dr, 16, 16, scale=0.84, glow=0.5)
        _draw_spinner_arc(dr, 78, 88, 22, angle_deg=(i * 30) % 360)
        frames.append(im)
    cursors.append(("BUSY", frames, 16 / WORK_SIZE, 16 / WORK_SIZE, 70))

    # 5. WAIT (wait) - mini chibi head + orbiting glowing cyan & gold crystal sparkles
    frames = []
    for i in range(12):
        t = (i / 12.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, mini, 128, 128, bob_y=5.0 * math.sin(t * 2), rot_deg=3.0 * math.sin(t))
        dr = ImageDraw.Draw(im)
        # Draw subtle glowing orbital circle
        dr.ellipse([30, 30, 226, 226], outline=(56, 216, 245, 70), width=4)
        for k in range(6):
            ang = t + (k * 2.0 * math.pi / 6.0)
            sx = 128 + 94 * math.cos(ang)
            sy = 128 + 94 * math.sin(ang)
            sr = 16 if k % 2 == 0 else 12
            col = CYAN if k % 2 == 0 else GOLD
            _draw_sparkle(dr, sx, sy, sr, col)
        frames.append(im)
    cursors.append(("WAIT", frames, 0.50, 0.50, 75))

    # 6. POINTING_HAND (pointer) - happy ^^ chibi + cute paw pointer
    frames = []
    for i in range(10):
        t = (i / 10.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, happy, 154, 156, bob_y=-6.0 * abs(math.sin(t)), rot_deg=2.0 * math.sin(t))
        dr = ImageDraw.Draw(im)
        _draw_paw_pointer(dr, 20, 16, scale=1.24)
        frames.append(im)
    cursors.append(("POINTING_HAND", frames, 20 / WORK_SIZE, 16 / WORK_SIZE, 85))

    # 7. FORBIDDEN (not-allowed) - worried chibi trembling + prohibited badge
    frames = []
    for i in range(8):
        t = (i / 8.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        shiver_x = 5.0 * math.sin(t * 2.0)
        _place_bob(im, worried, 154 + shiver_x, 158, bob_y=2.0 * math.cos(t), rot_deg=2.5 * math.sin(t))
        dr = ImageDraw.Draw(im)
        _draw_forbidden(dr, 54, 54, r=34, pulse=0.5 + 0.5 * math.sin(t))
        frames.append(im)
    cursors.append(("FORBIDDEN", frames, 54 / WORK_SIZE, 54 / WORK_SIZE, 75))

    # 8. CROSS (crosshair) - centered crisp pulsing '+' reticle + mini chibi tucked bottom-right
    frames = []
    for i in range(8):
        t = (i / 8.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, mini_small, 198, 198, bob_y=3.0 * math.sin(t))
        dr = ImageDraw.Draw(im)
        col = CYAN if math.sin(t) < 0 else CYAN_LIGHT
        r_arm = 64 + int(round(5 * math.sin(t)))
        gap = 14
        # Outer dark stroke + cyan inner reticle keeping center pixel open
        for dx1, dy1, dx2, dy2 in (
            (128 - r_arm, 128, 128 - gap, 128),
            (128 + gap, 128, 128 + r_arm, 128),
            (128, 128 - r_arm, 128, 128 - gap),
            (128, 128 + gap, 128, 128 + r_arm),
        ):
            dr.line([(dx1, dy1), (dx2, dy2)], fill=OUTLINE, width=14)
            dr.line([(dx1, dy1), (dx2, dy2)], fill=col, width=7)
        dr.ellipse([122, 122, 134, 134], fill=GOLD, outline=OUTLINE, width=2)
        frames.append(im)
    cursors.append(("CROSS", frames, 0.50, 0.50, 95))

    # 9. SIZE_ALL (move) - mini chibi + 4 pulsing arrows
    frames = []
    for i in range(8):
        t = (i / 8.0) * 2.0 * math.pi
        im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
        _place_bob(im, mini, 128, 128, bob_y=3.5 * math.sin(t))
        dr = ImageDraw.Draw(im)
        dist = 92 + 7 * math.sin(t)
        for ang, col in ((0, CYAN), (90, GOLD), (180, CYAN), (270, GOLD)):
            rad = math.radians(ang)
            _draw_chevron(dr, 128 + dist * math.cos(rad), 128 + dist * math.sin(rad), ang, size=24, fill_col=col)
        frames.append(im)
    cursors.append(("SIZE_ALL", frames, 0.50, 0.50, 90))

    # 10..13. Directional resizes (mini head + 2 opposite pulsing chevrons)
    resize_specs = [
        ("SIZE_HORIZONTAL", 0, 180),
        ("SIZE_VERTICAL", 270, 90),
        ("SIZE_BDIAGONAL", 225, 45),
        ("SIZE_FDIAGONAL", 315, 135),
    ]
    for state, ang1, ang2 in resize_specs:
        frames = []
        for i in range(8):
            t = (i / 8.0) * 2.0 * math.pi
            im = Image.new("RGBA", (WORK_SIZE, WORK_SIZE), (0, 0, 0, 0))
            _place_bob(im, mini, 128, 128, bob_y=3.5 * math.sin(t))
            dr = ImageDraw.Draw(im)
            dist = 92 + 7 * math.sin(t)
            for idx_a, ang in enumerate((ang1, ang2)):
                rad = math.radians(ang)
                _draw_chevron(
                    dr,
                    128 + dist * math.cos(rad),
                    128 + dist * math.sin(rad),
                    ang,
                    size=25,
                    fill_col=CYAN if idx_a == 0 else GOLD,
                )
            frames.append(im)
        cursors.append((state, frames, 0.50, 0.50, 90))

    return cursors


def compile_theme(cursors, theme_name, icons_root, preview_png=None):
    """Compile animated XCursor binaries and install symlinks to icons_root."""
    theme_dir = os.path.join(icons_root, theme_name)
    if os.path.islink(theme_dir):
        os.unlink(theme_dir)
    cursors_dir = os.path.join(theme_dir, "cursors")
    os.makedirs(cursors_dir, exist_ok=True)

    meta = (
        f"[Icon Theme]\n"
        f"Name={theme_name}\n"
        f"Comment=Custom animated chibi fursona XCursor pack\n"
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
        blobs_unused = None  # packed directly from RGBA PIL frames
        xcur_bytes = pack_xcursor_bytes(frames, hx, hy, sizes=SIZES, delay_ms=delay_ms)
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
        cell_w, cell_h = 136, 136
        cols = 5
        rows = (len(cursors) + cols - 1) // cols
        sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (12, 20, 32, 255))
        dr = ImageDraw.Draw(sheet)
        for idx, (state, frames, hx, hy, _delay) in enumerate(cursors):
            col = idx % cols
            row = idx // cols
            x0, y0 = col * cell_w, row * cell_h
            dr.rectangle([x0 + 4, y0 + 4, x0 + cell_w - 5, y0 + cell_h - 5], outline=(0, 229, 255, 110))
            thumb = frames[0].resize((72, 72), Image.Resampling.LANCZOS)
            ix, iy = x0 + 32, y0 + 18
            sheet.alpha_composite(thumb, (ix, iy))
            px = ix + int(round(hx * 72))
            py = iy + int(round(hy * 72))
            dr.line([(px - 5, py), (px + 5, py)], fill=(255, 77, 109, 240), width=1)
            dr.line([(px, py - 5), (px, py + 5)], fill=(255, 77, 109, 240), width=1)
            dr.text((x0 + 8, y0 + 104), f"{state[:12]} ({len(frames)}f)", fill=(230, 238, 248, 255))
        os.makedirs(os.path.dirname(os.path.abspath(preview_png)), exist_ok=True)
        sheet.save(preview_png)

    return theme_dir, written


def main():
    parser = argparse.ArgumentParser(description="Build Ronan-Fursona XCursor theme from 3x2 sheet.")
    parser.add_argument("--sheet", required=True, help="Path to 3x2 magenta-keyed sprite sheet")
    parser.add_argument("--name", default="Ronan-Fursona", help="Cursor theme name")
    parser.add_argument("--icons-dir", default=os.path.expanduser("~/.local/share/icons"), help="Target icons dir")
    parser.add_argument("--preview", default=None, help="Path to write contact sheet PNG")
    parser.add_argument("--debug-sprites", default=None, help="Path to write extracted 6 sprites debug PNG")
    args = parser.parse_args()

    sprites = extract_6_sprites(os.path.expanduser(args.sheet), debug_out=args.debug_sprites)
    cursors = build_all_cursor_animations(sprites)
    theme_dir, written = compile_theme(cursors, args.name, os.path.expanduser(args.icons_dir), preview_png=args.preview)
    print(f"Built {args.name} -> {theme_dir} ({len(written)} states)")
    for st, pri, al, nf, nb in written:
        print(f"  {st:16s} -> {pri:12s} ({nf:2d} frames, {al:2d} aliases, {nb // 1024:4d} KiB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
