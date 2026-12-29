#!/usr/bin/env python3
"""Render high-quality GIF, MP4, and 2x3 visual breakdown sheet for Live2D Alpine prototype.

Uses the EXACT same shader equations as scarf_cloth.frag and ear_twitch.frag with
bilinear sampling so the preview faithfully represents the live Qt 6 QML shaders.
"""

import json
import math
import os
import subprocess
import numpy as np
from PIL import Image, ImageDraw

BASE = "/home/ronancalloway/Ronan-Shell-Workspace/ronan-shell/quickshell/live2d-alpine"
ASSETS = os.path.join(BASE, "assets")
EYES_DIR = os.path.join(ASSETS, "eyes")
SNOW_DIR = os.path.join(ASSETS, "snow")
ART_DIR = "/home/ronancalloway/.gemini/antigravity/brain/7a53b5a6-fca9-4991-b97b-d5d8e48131ef"
SCRATCH = os.path.join(ART_DIR, "scratch")
FRAMES_DIR = os.path.join(SCRATCH, "live2d_frames")
os.makedirs(FRAMES_DIR, exist_ok=True)


def bilinear_sample_rgba(src, src_x, src_y):
    """Vectorized bilinear sample of RGBA float32 array with transparent OOB."""
    h, w, _ = src.shape
    oob = (src_x < 0) | (src_x > w - 1) | (src_y < 0) | (src_y > h - 1)
    sx = np.clip(src_x, 0, w - 1.001)
    sy = np.clip(src_y, 0, h - 1.001)
    x0 = np.floor(sx).astype(np.int32)
    y0 = np.floor(sy).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx = (sx - x0)[..., None]
    fy = (sy - y0)[..., None]
    c00 = src[y0, x0]
    c10 = src[y0, x1]
    c01 = src[y1, x0]
    c11 = src[y1, x1]
    out = (c00 * (1 - fx) + c10 * fx) * (1 - fy) + (c01 * (1 - fx) + c11 * fx) * fy
    out[oob] = 0.0
    return out


def warp_scarf(src_rgba, meta, u_time, u_gust, amp=0.085):
    """Exact replica of scarf_cloth.frag."""
    h, w, _ = src_rgba.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / max(1.0, w - 1.0)
    v = yy / max(1.0, h - 1.0)
    aspect = meta["aspect"]
    px, py = meta["pinX"], meta["pinY"]
    dx, dy = meta["dirX"], meta["dirY"]
    dl = math.hypot(dx, dy)
    dx, dy = dx / dl, dy / dl
    perpx, perpy = -dy, dx

    rx = (u - px) * aspect
    ry = (v - py)
    along = rx * dx + ry * dy
    t = np.clip(along / max(meta["span"], 0.001), 0.0, 1.0)

    weight = t * t
    t_s = np.clip(t / 0.16, 0.0, 1.0)
    w_soft = (t_s * t_s * (3.0 - 2.0 * t_s)) * (0.35 + 0.65 * t)

    breeze = 0.22 + 0.78 * u_gust
    wave = (np.sin(u_time * 2.15 - t * 3.80) * 0.65 + np.sin(u_time * 3.75 - t * 6.40 + 1.1) * 0.35) * breeze
    sag = (1.0 - u_gust) * 0.22 * weight
    disp = (wave * amp * weight) + (sag * amp * 0.55)
    pullback = (disp * disp) * 2.2 * w_soft

    drx = rx - perpx * disp + dx * pullback
    dry = ry - perpy * disp + dy * pullback
    su = (drx / aspect) + px
    sv = dry + py
    return bilinear_sample_rgba(src_rgba, su * (w - 1.0), sv * (h - 1.0))


def warp_ear(src_rgba, meta, u_bend):
    """Exact replica of ear_twitch.frag."""
    if abs(u_bend) < 1e-4:
        return src_rgba
    h, w, _ = src_rgba.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = xx / max(1.0, w - 1.0)
    v = yy / max(1.0, h - 1.0)
    aspect = meta["aspect"]
    px, py = meta["pinX"], meta["pinY"]
    dx, dy = meta["dirX"], meta["dirY"]
    dl = math.hypot(dx, dy)
    dx, dy = dx / dl, dy / dl

    rx = (u - px) * aspect
    ry = (v - py)
    along = rx * dx + ry * dy
    t = np.clip(along / max(meta["span"], 0.001), 0.0, 1.0)
    wt = np.power(t, 1.6)
    ang = -u_bend * (0.14 * wt + 0.05 * t)
    ca, sa = np.cos(ang), np.sin(ang)
    rrx = rx * ca - ry * sa
    rry = rx * sa + ry * ca
    su = (rrx / aspect) + px
    sv = rry + py
    return bilinear_sample_rgba(src_rgba, su * (w - 1.0), sv * (h - 1.0))


def alpha_over(canvas_rgb, layer_rgba, ox, oy):
    """Composite RGBA float32 layer onto RGB float32 canvas at integer offset (ox, oy)."""
    ch, cw, _ = canvas_rgb.shape
    lh, lw, _ = layer_rgba.shape
    x0 = max(0, ox); y0 = max(0, oy)
    x1 = min(cw, ox + lw); y1 = min(ch, oy + lh)
    if x1 <= x0 or y1 <= y0:
        return
    sx0 = x0 - ox; sy0 = y0 - oy
    sx1 = sx0 + (x1 - x0); sy1 = sy0 + (y1 - y0)
    sub = layer_rgba[sy0:sy1, sx0:sx1]
    a = np.clip(sub[..., 3:4] / 255.0, 0.0, 1.0)
    canvas_rgb[y0:y1, x0:x1] = sub[..., :3] * a + canvas_rgb[y0:y1, x0:x1] * (1.0 - a)


def alpha_over_rgba(dst_rgba, src_rgba, ox=0, oy=0):
    ch, cw, _ = dst_rgba.shape
    lh, lw, _ = src_rgba.shape
    x0 = max(0, ox); y0 = max(0, oy)
    x1 = min(cw, ox + lw); y1 = min(ch, oy + lh)
    if x1 <= x0 or y1 <= y0:
        return
    sub = src_rgba[y0 - oy:y1 - oy, x0 - ox:x1 - ox]
    sa = np.clip(sub[..., 3:4] / 255.0, 0.0, 1.0)
    da = np.clip(dst_rgba[y0:y1, x0:x1, 3:4] / 255.0, 0.0, 1.0)
    oa = sa + da * (1.0 - sa)
    safe_oa = np.where(oa > 1e-5, oa, 1.0)
    dst_rgba[y0:y1, x0:x1, :3] = (sub[..., :3] * sa + dst_rgba[y0:y1, x0:x1, :3] * da * (1.0 - sa)) / safe_oa
    dst_rgba[y0:y1, x0:x1, 3:4] = oa * 255.0


def ear_twitch_curve(t, t0, sign=1.0):
    """Snappy asymmetric twitch: 70ms quick flick -> overshoot -> 115ms settle."""
    dt = t - t0
    if dt < 0.0 or dt > 0.28:
        return 0.0
    if dt < 0.070:
        u = dt / 0.070
        return sign * (1.0 - (1.0 - u) ** 3)
    if dt < 0.155:
        u = (dt - 0.070) / 0.085
        return sign * (1.0 - 1.24 * (u * u * (3 - 2 * u)))
    u = (dt - 0.155) / 0.125
    return sign * (-0.24 * (1.0 - u * u))


def _hash(n):
    s = math.sin(n * 12.9898 + 78.233) * 43758.5453123
    return s - math.floor(s)


def main():
    with open(os.path.join(ASSETS, "rig_meta.json"), "r", encoding="utf-8") as fh:
        rig = json.load(fh)

    bg_clean = np.asarray(Image.open(os.path.join(ASSETS, "bg_clean.png")).convert("RGB"), dtype=np.float32)
    char_body = np.asarray(Image.open(os.path.join(ASSETS, "char_body.png")).convert("RGBA"), dtype=np.float32)
    ear_l = np.asarray(Image.open(os.path.join(ASSETS, "ear_left.png")).convert("RGBA"), dtype=np.float32)
    ear_r = np.asarray(Image.open(os.path.join(ASSETS, "ear_right.png")).convert("RGBA"), dtype=np.float32)
    scarf_l = np.asarray(Image.open(os.path.join(ASSETS, "scarf_left.png")).convert("RGBA"), dtype=np.float32)
    scarf_r = np.asarray(Image.open(os.path.join(ASSETS, "scarf_right.png")).convert("RGBA"), dtype=np.float32)

    # Eyes (920x440)
    l_sclera = np.asarray(Image.open(os.path.join(EYES_DIR, "left_sclera.png")).convert("RGBA"), dtype=np.float32)
    l_iris = np.asarray(Image.open(os.path.join(EYES_DIR, "left_iris.png")).convert("RGBA"), dtype=np.float32)
    l_mask = np.asarray(Image.open(os.path.join(EYES_DIR, "left_mask.png")).convert("L"), dtype=np.float32) / 255.0
    r_sclera = np.asarray(Image.open(os.path.join(EYES_DIR, "right_sclera.png")).convert("RGBA"), dtype=np.float32)
    r_iris = np.asarray(Image.open(os.path.join(EYES_DIR, "right_iris.png")).convert("RGBA"), dtype=np.float32)
    r_mask = np.asarray(Image.open(os.path.join(EYES_DIR, "right_mask.png")).convert("L"), dtype=np.float32) / 255.0
    eyes_frame = np.asarray(Image.open(os.path.join(EYES_DIR, "eyes_frame.png")).convert("RGBA"), dtype=np.float32)
    eyes_half = np.asarray(Image.open(os.path.join(EYES_DIR, "eyes_half.png")).convert("RGBA"), dtype=np.float32)
    eyes_closed = np.asarray(Image.open(os.path.join(EYES_DIR, "eyes_closed.png")).convert("RGBA"), dtype=np.float32)

    # Pre-scale snow sprites
    snow_soft_src = Image.open(os.path.join(SNOW_DIR, "flake_soft.png")).convert("RGBA")
    snow_crys_src = Image.open(os.path.join(SNOW_DIR, "flake_crystal.png")).convert("RGBA")
    snow_bokeh_src = Image.open(os.path.join(SNOW_DIR, "flake_bokeh.png")).convert("RGBA")

    # Pre-generate 52 rear snow particles + 14 edge foreground bokeh particles
    rear_flakes = []
    for i in range(52):
        r1, r2, r3, r4 = _hash(i * 7 + 1), _hash(i * 7 + 2), _hash(i * 7 + 3), _hash(i * 7 + 4)
        is_crys = (i % 3 == 0)
        sz = int(round((16 + r1 * 12) if is_crys else (9 + r1 * 8)))
        rear_flakes.append({
            "x0": r1 * 1920.0, "y0": r2 * 1200.0, "sz": sz, "is_crys": is_crys,
            "vy": 55.0 + r2 * 45.0, "vx": 16.0 + r4 * 14.0,
            "amp": 14.0 + r4 * 16.0, "freq": 1.05 + r3 * 0.7, "phase": r1 * 6.283,
            "op": 0.62 + r3 * 0.30, "spin": (18 if i % 2 == 0 else -18),
        })
    front_bokeh = []
    for i in range(14):
        r1, r2, r3 = _hash(i * 11 + 5), _hash(i * 11 + 6), _hash(i * 11 + 7)
        sz = int(round(32 + r1 * 24))
        x0 = (r1 * 440.0) if (i % 2 == 0) else (1480.0 + r1 * 440.0)
        front_bokeh.append({
            "x0": x0, "y0": r2 * 1200.0, "sz": sz, "vy": 95.0 + r2 * 45.0,
            "amp": 16.0, "freq": 0.9 + r3 * 0.5, "phase": r1 * 6.283, "op": 0.42 + r3 * 0.24,
        })

    # Pre-scale base body eyes helper (returns 230x110 RGBA patch)
    def render_eyes_patch(gx, gy, blink_stage):
        ew, eh = 920, 440
        comp = np.zeros((eh, ew, 4), dtype=np.float32)
        if blink_stage < 2:
            # Left eye
            l_layer = l_sclera.copy()
            lx = int(round(gx * 26.0))
            ly = int(round(gy * 15.0))
            alpha_over_rgba(l_layer, l_iris, lx, ly)
            l_layer[..., 3] *= l_mask
            alpha_over_rgba(comp, l_layer)
            # Right eye
            r_layer = r_sclera.copy()
            rx = int(round(gx * 21.0))
            ry = int(round(gy * 13.0))
            alpha_over_rgba(r_layer, r_iris, rx, ry)
            r_layer[..., 3] *= r_mask
            alpha_over_rgba(comp, r_layer)
            alpha_over_rgba(comp, eyes_frame)
        if blink_stage == 1:
            alpha_over_rgba(comp, eyes_half)
        elif blink_stage == 2:
            alpha_over_rgba(comp, eyes_closed)
        return Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8), "RGBA").resize((230, 110), Image.Resampling.LANCZOS)

    def render_frame(t):
        # Smooth looping timeline over 6.0s:
        #   - Alpine wind gust peaks around t=1.2..3.6s so scarf flutter is unmistakably lush!
        #   - Left ear twitches crisply at t=1.05s; Right ear twitches crisply at t=3.85s
        #   - Double blink at t=2.15s & t=2.48s; single blink at t=4.95s
        #   - Gaze shifts left -> center -> right smoothly
        w_ang = 2.0 * math.pi * (t / 6.0)
        gx = math.sin(w_ang) * 0.72
        gy = math.sin(w_ang * 2.0) * 0.25
        gust = 0.16 + 0.84 * (0.5 - 0.5 * math.cos(w_ang)) ** 1.2

        el_bend = ear_twitch_curve(t, 1.05, 1.0)
        er_bend = ear_twitch_curve(t, 3.85, -0.95)

        blink = 0
        for bt in (2.15, 2.48, 4.95):
            dt = t - bt
            if 0.0 <= dt < 0.045:
                blink = 1
            elif 0.045 <= dt < 0.125:
                blink = 2
            elif 0.125 <= dt < 0.175:
                blink = 1

        breath_y = int(round(math.sin(t * (2.0 * math.pi / 3.0)) * 3.0))
        bg_dx = int(round(-gx * 8.0))
        bg_dy = int(round(-gy * 4.5))
        ch_dx = int(round(gx * 5.0))
        ch_dy = int(round(gy * 3.0)) + breath_y

        # Layer 1: bg_clean with slight parallax crop inside 1920x1200 (pad 12px via edge clamp)
        frame = np.roll(np.roll(bg_clean, bg_dy, axis=0), bg_dx, axis=1).copy()

        # Layer 2: Rear 3D snow falling BEHIND character!
        for fl in rear_flakes:
            fy = (fl["y0"] + fl["vy"] * t) % 1260.0 - 30.0
            fx = (fl["x0"] + fl["vx"] * t + math.sin(t * fl["freq"] + fl["phase"]) * fl["amp"]) % 1980.0 - 30.0
            spr = snow_crys_src if fl["is_crys"] else snow_soft_src
            sp = spr.resize((fl["sz"], fl["sz"]), Image.Resampling.BILINEAR)
            if fl["is_crys"]:
                sp = sp.rotate((fl["phase"] * 57.3 + t * fl["spin"]) % 360.0, resample=Image.Resampling.BILINEAR)
            arr = np.asarray(sp, dtype=np.float32)
            arr = arr.copy()
            arr[..., 3] *= fl["op"]
            alpha_over(frame, arr, int(round(fx - fl["sz"] * 0.5)), int(round(fy - fl["sz"] * 0.5)))

        # Layer 3: Character Rig (scarfs & ears BEHIND body!)
        sl_w = warp_scarf(scarf_l, rig["scarf_left"], t, gust, amp=0.105)
        alpha_over(frame, sl_w, rig["scarf_left"]["x"] + ch_dx, rig["scarf_left"]["y"] + ch_dy)

        sr_w = warp_scarf(scarf_r, rig["scarf_right"], t + 0.55, gust, amp=0.088)
        alpha_over(frame, sr_w, rig["scarf_right"]["x"] + ch_dx, rig["scarf_right"]["y"] + ch_dy)

        el_w = warp_ear(ear_l, rig["ear_left"], el_bend)
        alpha_over(frame, el_w, rig["ear_left"]["x"] + ch_dx, rig["ear_left"]["y"] + ch_dy)

        er_w = warp_ear(ear_r, rig["ear_right"], er_bend)
        alpha_over(frame, er_w, rig["ear_right"]["x"] + ch_dx, rig["ear_right"]["y"] + ch_dy)

        alpha_over(frame, char_body, ch_dx, ch_dy)

        eye_patch = np.asarray(render_eyes_patch(gx, gy, blink), dtype=np.float32)
        alpha_over(frame, eye_patch, rig["eyes"]["x"] + ch_dx, rig["eyes"]["y"] + ch_dy)

        # Layer 4: Outer-edge foreground snow bokeh
        for fb in front_bokeh:
            fy = (fb["y0"] + fb["vy"] * t) % 1280.0 - 40.0
            fx = fb["x0"] + math.sin(t * fb["freq"] + fb["phase"]) * fb["amp"]
            sp = snow_bokeh_src.resize((fb["sz"], fb["sz"]), Image.Resampling.BILINEAR)
            arr = np.asarray(sp, dtype=np.float32).copy()
            arr[..., 3] *= fb["op"]
            alpha_over(frame, arr, int(round(fx - fb["sz"] * 0.5)), int(round(fy - fb["sz"] * 0.5)))

        return Image.fromarray(np.clip(frame, 0, 255).astype(np.uint8), "RGB")

    # ---- Build 2x3 high-res breakdown sheet ----
    print("Rendering 2x3 breakdown sheet...")
    sheet = Image.new("RGB", (1920, 1240), (20, 22, 34))
    draw = ImageDraw.Draw(sheet)
    pw, ph = 624, 588

    # 1. Clean Inpainted BG
    bg_p = Image.fromarray(np.clip(bg_clean, 0, 255).astype(np.uint8)).resize((pw, 390), Image.Resampling.LANCZOS)
    sheet.paste(bg_p, (12, 42 + 95))
    draw.text((20, 16), "1. Clean Inpainted BG (0px shift)", fill=(247, 192, 154))

    # 2. Cutout + Rig Zone overlay
    rig_vis = Image.new("RGBA", (1920, 1200), (28, 30, 48, 255))
    rig_vis.alpha_composite(Image.fromarray(np.clip(char_body, 0, 255).astype(np.uint8), "RGBA"))
    rig_vis.alpha_composite(Image.fromarray(np.clip(ear_l, 0, 255).astype(np.uint8), "RGBA"), (rig["ear_left"]["x"], rig["ear_left"]["y"]))
    rig_vis.alpha_composite(Image.fromarray(np.clip(ear_r, 0, 255).astype(np.uint8), "RGBA"), (rig["ear_right"]["x"], rig["ear_right"]["y"]))
    rig_vis.alpha_composite(Image.fromarray(np.clip(scarf_l, 0, 255).astype(np.uint8), "RGBA"), (rig["scarf_left"]["x"], rig["scarf_left"]["y"]))
    rig_vis.alpha_composite(Image.fromarray(np.clip(scarf_r, 0, 255).astype(np.uint8), "RGBA"), (rig["scarf_right"]["x"], rig["scarf_right"]["y"]))
    rv_d = ImageDraw.Draw(rig_vis)
    for k, col in [("ear_left", (80, 230, 180)), ("ear_right", (80, 230, 180)), ("scarf_left", (255, 130, 86)), ("scarf_right", (255, 130, 86)), ("eyes", (120, 190, 255))]:
        m = rig[k]
        rv_d.rectangle([m["x"], m["y"], m["x"] + m["w"], m["y"] + m["h"]], outline=col + (255,), width=4)
        if "pinX" in m:
            px = int(m["x"] + m["pinX"] * m["w"]); py = int(m["y"] + m["pinY"] * m["h"])
            rv_d.ellipse([px - 9, py - 9, px + 9, py + 9], fill=(255, 255, 255, 255), outline=col + (255,), width=4)
    sheet.paste(rig_vis.convert("RGB").resize((pw, 390), Image.Resampling.LANCZOS), (648, 42 + 95))
    draw.text((656, 16), "2. Separated Character + Rig Pins", fill=(247, 192, 154))

    # 3. Eye Blink Open / Half / Closed stacked close-up
    eye_ref_rgba = Image.open(os.path.join(SCRATCH := os.path.join(ART_DIR, "scratch"), "eye_crop_920.png")).convert("RGBA")
    e_open = eye_ref_rgba.copy()
    e_half = Image.alpha_composite(eye_ref_rgba, Image.fromarray(np.clip(eyes_half, 0, 255).astype(np.uint8), "RGBA"))
    e_clsd = Image.alpha_composite(eye_ref_rgba, Image.fromarray(np.clip(eyes_closed, 0, 255).astype(np.uint8), "RGBA"))
    for idx, (lbl, eim) in enumerate([("Open", e_open), ("Half", e_half), ("Closed", e_clsd)]):
        ex_im = eim.convert("RGB").resize((pw - 24, 180), Image.Resampling.LANCZOS)
        ey = 42 + idx * 194
        sheet.paste(ex_im, (1296, ey))
        draw.text((1304, ey + 6), lbl, fill=(255, 240, 200))
    draw.text((1292, 16), "3. 3-Stage Natural Blink", fill=(247, 192, 154))

    # 4. Ear Twitch Rest vs Flick close-up
    f_rest = render_frame(0.0)
    f_el = render_frame(1.12)
    f_er = render_frame(3.92)
    crop_ears = (810, 75, 1210, 385)
    e_r1 = f_rest.crop(crop_ears).resize((302, 234), Image.Resampling.LANCZOS)
    e_l1 = f_el.crop(crop_ears).resize((302, 234), Image.Resampling.LANCZOS)
    e_r2 = f_er.crop(crop_ears).resize((302, 234), Image.Resampling.LANCZOS)
    sheet.paste(e_r1, (16, 650))
    sheet.paste(e_l1, (328, 650))
    sheet.paste(e_r2, (16, 900))
    draw.text((24, 656), "Rest", fill=(255, 240, 200))
    draw.text((336, 656), "Left Ear Flick", fill=(120, 255, 200))
    draw.text((24, 906), "Right Ear Flick", fill=(120, 255, 200))
    draw.text((20, 622), "4. Snappy Ear Twitch (Pinned Base)", fill=(247, 192, 154))

    # 5. Scarf Cloth Rest vs Wind Gust close-up
    f_gust = render_frame(2.85)
    sc_l_rest = f_rest.crop((195, 910, 760, 1175)).resize((304, 145), Image.Resampling.LANCZOS)
    sc_l_gust = f_gust.crop((195, 910, 760, 1175)).resize((304, 145), Image.Resampling.LANCZOS)
    sc_r_rest = f_rest.crop((1220, 680, 1560, 1190)).resize((260, 380), Image.Resampling.LANCZOS)
    sc_r_gust = f_gust.crop((1220, 680, 1560, 1190)).resize((260, 380), Image.Resampling.LANCZOS)
    sheet.paste(sc_l_rest, (652, 655))
    sheet.paste(sc_l_gust, (652, 815))
    sheet.paste(sc_r_rest, (974, 655))
    sheet.paste(sc_r_gust, (974, 815 + 160 if False else 845))
    # Cleaner layout: stack side-by-side vertically
    sheet.paste(Image.new("RGB", (624, 560), (20, 22, 34)), (648, 648))
    sheet.paste(f_rest.crop((195, 910, 760, 1175)).resize((300, 140), Image.Resampling.LANCZOS), (656, 660))
    sheet.paste(f_gust.crop((195, 910, 760, 1175)).resize((300, 140), Image.Resampling.LANCZOS), (966, 660))
    sheet.paste(f_rest.crop((1220, 680, 1560, 1190)).resize((250, 375), Image.Resampling.LANCZOS), (680, 825))
    sheet.paste(f_gust.crop((1220, 680, 1560, 1190)).resize((250, 375), Image.Resampling.LANCZOS), (966, 825))
    draw.text((662, 666), "L Scarf Rest", fill=(255, 240, 200))
    draw.text((972, 666), "L Scarf Gust", fill=(255, 175, 120))
    draw.text((688, 832), "R Scarf Rest", fill=(255, 240, 200))
    draw.text((972, 832), "R Scarf Gust", fill=(255, 175, 120))
    draw.text((656, 622), "5. Pinned-Base Scarf Cloth Shader", fill=(247, 192, 154))

    # 6. Composite full frame with 3D snow behind & edge bokeh in front
    comp_p = f_gust.resize((pw, 390), Image.Resampling.LANCZOS)
    sheet.paste(comp_p, (1284, 648 + 95))
    draw.text((1292, 622), "6. Final Composite + 3D Depth Snow", fill=(247, 192, 154))

    breakdown_path = os.path.join(ART_DIR, "live2d_alpine_breakdown.png")
    sheet.save(breakdown_path, "PNG")
    print("BREAKDOWN_SAVED:", breakdown_path)

    # ---- Render 6.0s @ 24 FPS = 144 frames for crisp GIF + MP4 ----
    # Clean old frames
    for f in os.listdir(FRAMES_DIR):
        os.remove(os.path.join(FRAMES_DIR, f))

    fps = 24
    duration = 6.0
    n_frames = int(fps * duration)
    print(f"Rendering {n_frames} frames @ {fps} FPS (1280x800)...")
    for idx in range(n_frames):
        t = idx / float(fps)
        fr = render_frame(t).resize((1280, 800), Image.Resampling.LANCZOS)
        fr.save(os.path.join(FRAMES_DIR, f"f_{idx:04d}.png"), "PNG")
        if (idx + 1) % 24 == 0:
            print(f"  frame {idx + 1}/{n_frames}")

    mp4_path = os.path.join(ART_DIR, "live2d_alpine_preview.mp4")
    gif_path = os.path.join(ART_DIR, "live2d_alpine_preview.gif")

    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", os.path.join(FRAMES_DIR, "f_%04d.png"),
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "fast",
        mp4_path,
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y", "-framerate", str(fps),
        "-i", os.path.join(FRAMES_DIR, "f_%04d.png"),
        "-vf", "scale=960:-1:flags=lanczos,split[s0][s1];[s0]palettegen=max_colors=192:stats_mode=diff[p];[s1][p]paletteuse=dither=sierra2_4a",
        gif_path,
    ], check=True)

    print("MP4_SAVED:", mp4_path)
    print("GIF_SAVED:", gif_path)


if __name__ == "__main__":
    main()

