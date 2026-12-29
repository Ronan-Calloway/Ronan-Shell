#!/usr/bin/env python3
"""Extract spotless Live2D rig assets for 12-alpine-mechanic-8K.png.

Clean 4-sublayer rig (tail & body stay 100% intact inside char_body.png):
- bg_clean.png (100% original wp_1920.png except tightly behind ears & scarves)
- char_body.png (intact tail, tool pouch, hands, cuff & foreground hair)
- ear_left.png, ear_right.png, scarf_left.png, scarf_right.png
- eyes/: eye_lid_map.png, eye_closed_plate.png, brow_left.png, brow_right.png, brow_bg_patch.png
"""

import json
import os
from collections import deque

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

SCRATCH = "/home/ronancalloway/.gemini/antigravity/brain/7a53b5a6-fca9-4991-b97b-d5d8e48131ef/scratch"
BASE = "/home/ronancalloway/Ronan-Shell-Workspace/ronan-shell/quickshell/live2d-alpine"
OUT = os.path.join(BASE, "assets")
EYES_OUT = os.path.join(OUT, "eyes")
os.makedirs(EYES_OUT, exist_ok=True)


def poly_mask(size, pts, blur=0.0):
    m = Image.new("L", size, 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    if blur > 0:
        m = m.filter(ImageFilter.GaussianBlur(radius=blur))
    return np.asarray(m, dtype=np.float32) / 255.0


def flood_exterior(is_bg_candidate, seeds):
    h, w = is_bg_candidate.shape
    ext = np.zeros((h, w), dtype=bool)
    q = deque()
    for sx, sy in seeds:
        if 0 <= sx < w and 0 <= sy < h and is_bg_candidate[sy, sx] and not ext[sy, sx]:
            ext[sy, sx] = True
            q.append((sx, sy))
    while q:
        x, y = q.popleft()
        if x > 0 and not ext[y, x - 1] and is_bg_candidate[y, x - 1]:
            ext[y, x - 1] = True; q.append((x - 1, y))
        if x + 1 < w and not ext[y, x + 1] and is_bg_candidate[y, x + 1]:
            ext[y, x + 1] = True; q.append((x + 1, y))
        if y > 0 and not ext[y - 1, x] and is_bg_candidate[y - 1, x]:
            ext[y - 1, x] = True; q.append((x, y - 1))
        if y + 1 < h and not ext[y + 1, x] and is_bg_candidate[y + 1, x]:
            ext[y + 1, x] = True; q.append((x, y + 1))
    return ext


def keep_largest_component(mask_bool):
    h, w = mask_bool.shape
    sh, sw = h // 2, w // 2
    sm = mask_bool[::2, ::2]
    vis = np.zeros((sh, sw), dtype=bool)
    best_size = 0
    best_pts = None
    best_mask = np.zeros((sh, sw), dtype=bool)
    for sy in range(sh):
        for sx in range(sw):
            if sm[sy, sx] and not vis[sy, sx]:
                q = deque([(sx, sy)])
                vis[sy, sx] = True
                pts = [(sx, sy)]
                while q:
                    x, y = q.popleft()
                    if x > 0 and sm[y, x - 1] and not vis[y, x - 1]:
                        vis[y, x - 1] = True; q.append((x - 1, y)); pts.append((x - 1, y))
                    if x + 1 < sw and sm[y, x + 1] and not vis[y, x + 1]:
                        vis[y, x + 1] = True; q.append((x + 1, y)); pts.append((x + 1, y))
                    if y > 0 and sm[y - 1, x] and not vis[y - 1, x]:
                        vis[y - 1, x] = True; q.append((x, y - 1)); pts.append((x, y - 1))
                    if y + 1 < sh and sm[y + 1, x] and not vis[y + 1, x]:
                        vis[y + 1, x] = True; q.append((x, y + 1)); pts.append((x, y + 1))
                if len(pts) > best_size:
                    best_size = len(pts)
                    best_pts = pts
    if best_pts:
        for x, y in best_pts:
            best_mask[y, x] = True
    up = np.repeat(np.repeat(best_mask, 2, axis=0), 2, axis=1)
    up_img = Image.fromarray((up * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    return mask_bool & (np.asarray(up_img) > 127)


def build_character_mask(wp_rgb, bg_rgb):
    h, w, _ = wp_rgb.shape
    diff = np.linalg.norm(wp_rgb - bg_rgb, axis=2)
    r, g, b = wp_rgb[..., 0], wp_rgb[..., 1], wp_rgb[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    seeds = [(x, 0) for x in range(0, w, 4)]
    for y in range(0, h, 4):
        seeds.extend([(0, y), (w - 1, y)])
    seeds.extend([
        (1290, 915), (1315, 975), (1245, 860), (1265, 920), (1305, 950),
        (1360, 1080), (1215, 790), (1185, 730), (1160, 620),
        (390, 1060), (440, 1130), (260, 1080), (320, 1170), (500, 1185),
        (1135, 385), (1170, 415), (1165, 515), (1150, 560),
        (430, 1185), (560, 1005), (640, 930), (610, 960),
        (650, 740), (680, 620),
    ])

    is_bg = diff < 34.0
    yy_m, xx_m = np.mgrid[0:h, 0:w]
    left_sh_zone = (xx_m < 755) & (yy_m < 860)
    cool_mountain = left_sh_zone & ((b - r) > 4.0) & (lum > 102.0) & ~((r - b) > 8.0) & ~(lum < 85.0)
    is_bg = (is_bg | cool_mountain) & ~(lum < 56.0)
    ext = flood_exterior(is_bg, seeds)
    char_bool = keep_largest_component(~ext)

    m_img = Image.fromarray((char_bool.astype(np.uint8)) * 255, mode="L")
    m_img = m_img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    m_img = m_img.filter(ImageFilter.GaussianBlur(radius=0.85))
    alpha = np.asarray(m_img, dtype=np.float32) / 255.0
    return np.clip((alpha - 0.30) / 0.48, 0.0, 1.0)


def build_brow_patch(eye_ref, brow_l_poly, brow_r_poly):
    ew, eh = 920, 440
    out = np.zeros((eh, ew, 4), dtype=np.float32)
    for poly in (brow_l_poly, brow_r_poly):
        m = poly_mask((ew, eh), poly, blur=0.0) > 0.5
        m_dil = np.asarray(Image.fromarray((m * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)), dtype=np.uint8) > 127
        m_ring = (np.asarray(Image.fromarray((m_dil * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(11)), dtype=np.uint8) > 127) & (~m_dil)
        ring_rgb = eye_ref[m_ring]
        r, g, b = ring_rgb[:, 0], ring_rgb[:, 1], ring_rgb[:, 2]
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        slate = ring_rgb[(lum > 55) & (lum < 140) & (r - b < 32)]
        fill_rgb = np.median(slate, axis=0) if len(slate) > 10 else np.array([92.0, 82.0, 108.0], dtype=np.float32)
        m_soft = np.asarray(Image.fromarray((m_dil * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.4)), dtype=np.float32) / 255.0
        sel = m_soft > out[..., 3]
        out[sel, :3] = fill_rgb
        out[sel, 3] = m_soft[sel]
    yy_e, xx_e = np.mgrid[0:eh, 0:ew]
    er, eg, eb = eye_ref[..., 0], eye_ref[..., 1], eye_ref[..., 2]
    is_red_bang = (xx_e > 370) & (er > 175) & ((er - eb) > 62) & ((er - eg) > 36)
    bg_g = np.asarray(Image.fromarray((is_red_bang * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.8)), dtype=np.float32) / 255.0
    out[..., 3] *= (1.0 - bg_g)
    return np.clip(np.dstack([out[..., :3], out[..., 3] * 255.0]), 0, 255).astype(np.uint8)


def main():
    wp_im = Image.open(f"{SCRATCH}/wp_1920.png").convert("RGB")
    bg_im = Image.open(f"{SCRATCH}/bg_inpainted.png").convert("RGB")
    wp_rgb = np.asarray(wp_im, dtype=np.float32)
    bg_rgb = np.asarray(bg_im, dtype=np.float32)
    h, w, _ = wp_rgb.shape

    char_alpha = build_character_mask(wp_rgb, bg_rgb)

    def make_sublayer(poly, keep_polys, crop_box, blur_outer=0.8, blur_keep=1.0, tuck_erode=9):
        x0, y0, x1, y1 = crop_box
        pm = poly_mask((w, h), poly, blur=blur_outer)
        keep_u = np.zeros((h, w), dtype=np.float32)
        for kp in keep_polys:
            keep_u = np.maximum(keep_u, poly_mask((w, h), kp, blur=blur_keep))
        keep_img = Image.fromarray((np.clip(keep_u, 0, 1) * 255).astype(np.uint8), mode="L")
        keep_eroded = np.asarray(keep_img.filter(ImageFilter.MinFilter(tuck_erode)).filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255.0
        part_a = char_alpha * pm * (1.0 - keep_eroded)
        erase_from_body = np.clip(pm * (1.0 - keep_u), 0.0, 1.0)
        rgba = np.dstack([np.clip(wp_rgb, 0, 255).astype(np.uint8), (np.clip(part_a, 0, 1) * 255).astype(np.uint8)])
        return Image.fromarray(rgba, mode="RGBA").crop((x0, y0, x1, y1)), erase_from_body

    ear_left_poly = [(860, 214), (874, 165), (898, 118), (924, 98), (944, 102), (954, 145), (960, 210), (959, 252), (926, 254), (904, 245), (888, 216)]
    ear_left_keep = [(840, 255), (866, 200), (885, 205), (891, 193), (899, 205), (904, 228), (912, 243), (929, 247), (955, 238), (968, 238), (968, 285), (840, 285)]
    ear_left_crop = (835, 90, 975, 275)

    ear_right_poly = [(1038, 268), (1085, 250), (1145, 248), (1182, 262), (1186, 286), (1145, 326), (1096, 360), (1065, 355), (1046, 315)]
    ear_right_keep = [(1010, 250), (1035, 272), (1055, 298), (1070, 325), (1082, 348), (1092, 372), (1010, 372)]
    ear_right_crop = (1018, 238, 1196, 372)

    scarf_left_poly = [(215, 1052), (240, 990), (295, 945), (360, 932), (435, 940), (510, 965), (575, 1005), (650, 1018), (725, 1008), (748, 1085), (722, 1142), (645, 1148), (555, 1130), (455, 1118), (370, 1122), (320, 1080), (290, 1018), (245, 1045)]
    scarf_left_tail_keep = [(465, 1199), (475, 1085), (496, 1030), (508, 1000), (532, 1020), (558, 1042), (566, 1010), (582, 1025), (602, 1068), (632, 1088), (658, 1132), (688, 1152), (710, 1199)]
    scarf_left_hand_keep = [(695, 950), (775, 950), (775, 1165), (702, 1140), (692, 1085), (690, 1025)]
    scarf_left_crop = (205, 920, 770, 1168)

    scarf_right_poly = [(1272, 706), (1336, 742), (1412, 800), (1476, 868), (1516, 946), (1518, 1022), (1486, 1098), (1450, 1156), (1405, 1165), (1368, 1102), (1348, 1024), (1330, 938), (1302, 862), (1266, 792)]
    scarf_right_cuff_keep = [(1180, 620), (1298, 620), (1282, 712), (1268, 760), (1256, 795), (1180, 815)]
    scarf_right_tail_keep = [(1180, 920), (1265, 935), (1325, 975), (1362, 1030), (1395, 1092), (1422, 1148), (1420, 1199), (1180, 1199)]
    scarf_right_crop = (1240, 685, 1545, 1190)

    ear_l_im, erase_el = make_sublayer(ear_left_poly, [ear_left_keep], ear_left_crop, tuck_erode=9)
    ear_r_im, erase_er = make_sublayer(ear_right_poly, [ear_right_keep], ear_right_crop, tuck_erode=9)
    scarf_l_im, erase_sl = make_sublayer(scarf_left_poly, [scarf_left_tail_keep, scarf_left_hand_keep], scarf_left_crop, tuck_erode=11)
    scarf_r_im, erase_sr = make_sublayer(scarf_right_poly, [scarf_right_cuff_keep, scarf_right_tail_keep], scarf_right_crop, tuck_erode=11)

    ear_l_im.save(f"{OUT}/ear_left.png", "PNG")
    ear_r_im.save(f"{OUT}/ear_right.png", "PNG")
    scarf_l_im.save(f"{OUT}/scarf_left.png", "PNG")
    scarf_r_im.save(f"{OUT}/scarf_right.png", "PNG")

    erase_total = np.clip(erase_el + erase_er + erase_sl + erase_sr, 0.0, 1.0)
    body_alpha = char_alpha * (1.0 - erase_total)
    body_rgba = np.dstack([np.clip(wp_rgb, 0, 255).astype(np.uint8), (np.clip(body_alpha, 0, 1) * 255).astype(np.uint8)])
    Image.fromarray(body_rgba, mode="RGBA").save(f"{OUT}/char_body.png", "PNG")

    mv_img = Image.fromarray((erase_total * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
    mv_soft = np.asarray(mv_img.filter(ImageFilter.GaussianBlur(radius=3.0)), dtype=np.float32) / 255.0
    bg_clean = wp_rgb * (1.0 - mv_soft[..., None]) + bg_rgb * mv_soft[..., None]
    Image.fromarray(np.clip(bg_clean, 0, 255).astype(np.uint8)).save(f"{OUT}/bg_clean.png", "PNG")

    # Artist-plate closed eyes + floating eyebrows
    eye_ref = np.asarray(Image.open(f"{SCRATCH}/eye_crop_920.png").convert("RGB"), dtype=np.float32)
    Image.open(f"{SCRATCH}/eyes_closed_aligned.png").convert("RGB").save(f"{EYES_OUT}/eye_closed_plate.png", "PNG")
    ew, eh = 920, 440
    yy_eg, xx_eg = np.mgrid[0:eh, 0:ew].astype(np.float32)
    er, eg, eb = eye_ref[..., 0], eye_ref[..., 1], eye_ref[..., 2]
    is_red_bang = (xx_eg > 370) & (er > 175) & ((er - eb) > 62) & ((er - eg) > 36)
    bang_guard = np.asarray(Image.fromarray((is_red_bang * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float32) / 255.0

    left_sock = [(70, 102), (112, 76), (200, 68), (278, 78), (328, 110), (376, 150), (380, 208), (344, 258), (256, 268), (146, 258), (92, 202), (70, 136)]
    right_sock = [(546, 224), (582, 198), (645, 182), (724, 182), (792, 210), (786, 254), (748, 314), (674, 346), (586, 352), (546, 326)]
    lid_map = np.zeros((eh, ew, 4), dtype=np.float32)
    for pts, g_code in ((left_sock, 1.0), (right_sock, 128.0 / 255.0)):
        sock_bin = poly_mask((ew, eh), pts, blur=0.0) > 0.5
        sock_soft = poly_mask((ew, eh), pts, blur=4.0) * (1.0 - bang_guard)
        ys_s, xs_s = np.where(sock_bin)
        x_lo, x_hi = int(xs_s.min()), int(xs_s.max())
        yt = np.zeros(ew, dtype=np.float32); yb = np.zeros(ew, dtype=np.float32)
        for x in range(x_lo, x_hi + 1):
            cy = np.where(sock_bin[:, x])[0]
            if len(cy) >= 2: yt[x], yb[x] = float(cy.min()), float(cy.max())
        yt[:x_lo], yt[x_hi+1:] = yt[x_lo], yt[x_hi]
        yb[:x_lo], yb[x_hi+1:] = yb[x_lo], yb[x_hi]
        k = np.hanning(11); k /= k.sum()
        yt = np.convolve(np.pad(yt, 5, mode="edge"), k, mode="valid")
        yb = np.convolve(np.pad(yb, 5, mode="edge"), k, mode="valid")
        ch = np.maximum(16.0, yb[None, :] - yt[None, :])
        sel = sock_soft > lid_map[..., 3]
        lid_map[sel, 0] = np.clip((yy_eg - yt[None, :]) / ch, 0.0, 1.0)[sel]
        lid_map[sel, 1] = g_code
        lid_map[sel, 2] = np.broadcast_to(np.clip(ch / float(eh), 0.0, 1.0), (eh, ew))[sel]
        lid_map[sel, 3] = sock_soft[sel]
    Image.fromarray(np.clip(lid_map * 255.0, 0, 255).astype(np.uint8), "RGBA").save(f"{EYES_OUT}/eye_lid_map.png", "PNG")

    brow_l_poly = [(280, 56), (344, 66), (402, 86), (406, 114), (396, 134), (368, 136), (318, 108), (282, 72)]
    brow_r_poly = [(584, 174), (618, 138), (664, 116), (696, 118), (688, 152), (650, 182), (594, 190)]
    Image.fromarray(np.dstack([np.clip(eye_ref, 0, 255).astype(np.uint8), (poly_mask((ew, eh), brow_l_poly, blur=1.1) * (1.0 - bang_guard) * 255).astype(np.uint8)]), "RGBA").save(f"{EYES_OUT}/brow_left.png", "PNG")
    Image.fromarray(np.dstack([np.clip(eye_ref, 0, 255).astype(np.uint8), (poly_mask((ew, eh), brow_r_poly, blur=1.1) * (1.0 - bang_guard) * 255).astype(np.uint8)]), "RGBA").save(f"{EYES_OUT}/brow_right.png", "PNG")
    Image.fromarray(build_brow_patch(eye_ref, brow_l_poly, brow_r_poly), "RGBA").save(f"{EYES_OUT}/brow_bg_patch.png", "PNG")

    def norm_vec(px0, py0, px1, py1, crop_box):
        x0, y0, x1, y1 = crop_box
        cw, ch = float(x1 - x0), float(y1 - y0)
        aspect = cw / ch
        dx = (px1 - px0) / cw * aspect
        dy = (py1 - py0) / ch
        span = float(np.hypot(dx, dy))
        return {
            "x": x0, "y": y0, "w": int(cw), "h": int(ch),
            "pinX": round((px0 - x0) / cw, 4), "pinY": round((py0 - y0) / ch, 4),
            "dirX": round(dx / max(span, 1e-5), 4), "dirY": round(dy / max(span, 1e-5), 4),
            "span": round(span, 4), "aspect": round(aspect, 4),
        }

    rig_meta = {
        "canvas_w": 1920,
        "canvas_h": 1200,
        "eyes": {"x": 840, "y": 390, "w": 230, "h": 110, "src_w": 920, "src_h": 440},
        "ear_left": norm_vec(916, 248, 934, 106, ear_left_crop),
        "ear_right": norm_vec(1058, 304, 1172, 268, ear_right_crop),
        "scarf_left": norm_vec(688, 1048, 226, 1038, scarf_left_crop),
        "scarf_right": norm_vec(1276, 742, 1475, 1055, scarf_right_crop),
        "hitboxes": {
            "ear_left":  {"x": 850,  "y": 95,  "w": 115, "h": 165},
            "ear_right": {"x": 1035, "y": 240, "w": 155, "h": 125},
        },
    }
    with open(f"{OUT}/rig_meta.json", "w", encoding="utf-8") as fh:
        json.dump(rig_meta, fh, indent=2)
    print("CLEAN_RIG_OK")


if __name__ == "__main__":
    main()
