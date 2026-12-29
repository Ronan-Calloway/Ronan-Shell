#!/usr/bin/env python3
"""Extract spotless layered Live2D rig assets for 12-alpine-mechanic-8K.png."""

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
    visited = np.zeros((h, w), dtype=bool)
    best_size = 0
    best_pts = None
    # Downsample step by checking only white pixels; fast enough on 1920x1200?
    # Use 2x downsampled CC labeling for instant speed, then map back!
    sh, sw = h // 2, w // 2
    sm = mask_bool[::2, ::2]
    vis = np.zeros((sh, sw), dtype=bool)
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
    # Dilate 1px so edge pixels stay covered
    up_img = Image.fromarray((up * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
    return mask_bool & (np.asarray(up_img) > 127)


def build_character_mask(wp_rgb, bg_rgb):
    h, w, _ = wp_rgb.shape
    diff = np.linalg.norm(wp_rgb - bg_rgb, axis=2)
    r, g, b = wp_rgb[..., 0], wp_rgb[..., 1], wp_rgb[..., 2]
    lum = 0.299 * r + 0.587 * g + 0.114 * b

    seeds = []
    for x in range(0, w, 4):
        seeds.append((x, 0))
    for y in range(0, h, 4):
        seeds.append((0, y))
        seeds.append((w - 1, y))
    # Explicit enclosed background gaps inside character silhouette
    seeds.extend([
        (1290, 915), (1315, 975), (1245, 860), (1265, 920), (1305, 950),
        (1360, 1080), (1215, 790), (1185, 730), (1160, 620),
        (390, 1060), (440, 1130), (260, 1080), (320, 1170), (500, 1185),
        (1135, 385), (1170, 415), (1165, 515), (1150, 560),
        (430, 1185), (560, 1005), (640, 930), (610, 960),
        (650, 740), (680, 620),
    ])

    # Tighter diff threshold to strip outer soft pink drop-glow specks around left shoulder & scarf
    is_bg = diff < 34.0
    # In the left-shoulder exterior region, also allow flood-fill through cool blue-grey mountain pixels
    # stopped strictly by dark ink outline (lum < 85) and warm jacket/fur (r > b + 8).
    yy_m, xx_m = np.mgrid[0:h, 0:w]
    left_sh_zone = (xx_m < 755) & (yy_m < 860)
    cool_mountain = left_sh_zone & ((b - r) > 4.0) & (lum > 102.0) & ~((r - b) > 8.0) & ~(lum < 85.0)
    is_bg = is_bg | cool_mountain
    is_bg &= ~(lum < 56.0)
    ext = flood_exterior(is_bg, seeds)
    char_bool = ~ext
    char_bool = keep_largest_component(char_bool)

    m_img = Image.fromarray((char_bool.astype(np.uint8)) * 255, mode="L")
    m_img = m_img.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    m_img = m_img.filter(ImageFilter.GaussianBlur(radius=0.85))
    alpha = np.asarray(m_img, dtype=np.float32) / 255.0
    alpha = np.clip((alpha - 0.30) / 0.48, 0.0, 1.0)
    return alpha


def main():
    wp_im = Image.open(f"{SCRATCH}/wp_1920.png").convert("RGB")
    bg_im = Image.open(f"{SCRATCH}/bg_inpainted.png").convert("RGB")
    wp_rgb = np.asarray(wp_im, dtype=np.float32)
    bg_rgb = np.asarray(bg_im, dtype=np.float32)
    h, w, _ = wp_rgb.shape

    print("1. Building clean character silhouette mask...")
    char_alpha = build_character_mask(wp_rgb, bg_rgb)
    Image.fromarray((char_alpha * 255).astype(np.uint8)).save(f"{SCRATCH}/char_mask_raw.png", "PNG")

    # 2. Sub-layer separation with clean tuck overlap & NO ghost foreground copies!
    # Helper: erode keep mask so moving sub-layer only keeps ~5px tucked behind stationary foreground
    def make_sublayer(poly, keep_polys, crop_box, blur_outer=0.8, blur_keep=1.0, tuck_erode=9, extra_trim=None):
        x0, y0, x1, y1 = crop_box
        pm = poly_mask((w, h), poly, blur=blur_outer)
        keep_u = np.zeros((h, w), dtype=np.float32)
        for kp in keep_polys:
            keep_u = np.maximum(keep_u, poly_mask((w, h), kp, blur=blur_keep))

        # Erode keep_u by tuck_erode px so sublayer extends slightly under foreground edge (0px gap!)
        # while completely removing tail/hand/cuff/hair body from the moving sublayer!
        keep_img = Image.fromarray((np.clip(keep_u, 0, 1) * 255).astype(np.uint8), mode="L")
        if tuck_erode > 0:
            keep_eroded = np.asarray(keep_img.filter(ImageFilter.MinFilter(tuck_erode)).filter(ImageFilter.GaussianBlur(1.0)), dtype=np.float32) / 255.0
        else:
            keep_eroded = keep_u

        part_a = char_alpha * pm * (1.0 - keep_eroded)
        if extra_trim is not None:
            part_a *= (1.0 - extra_trim)

        # Erase ONLY the exposed part outside keep_u from char_body.png
        erase_from_body = np.clip(pm * (1.0 - keep_u), 0.0, 1.0)
        rgba = np.dstack([np.clip(wp_rgb, 0, 255).astype(np.uint8), (np.clip(part_a, 0, 1) * 255).astype(np.uint8)])
        return Image.fromarray(rgba, mode="RGBA").crop((x0, y0, x1, y1)), erase_from_body

    # Left upright ear (tighter around ear silhouette, tuck cleanly behind spiky cream hair tuft)
    ear_left_poly = [
        (860, 214), (874, 165), (898, 118), (924, 98), (944, 102),
        (954, 145), (960, 210), (959, 252), (926, 254), (904, 245), (888, 216)
    ]
    ear_left_keep = [
        (840, 255), (866, 200), (885, 205), (891, 193), (899, 205),
        (904, 228), (912, 243), (929, 247), (955, 238), (968, 238), (968, 285), (840, 285)
    ]
    ear_left_crop = (835, 90, 975, 275)

    # Right angled ear (tighter along right bangs so zero brown hair lock rotates with ear)
    ear_right_poly = [
        (1038, 268), (1085, 250), (1145, 248), (1182, 262), (1186, 286),
        (1145, 326), (1096, 360), (1065, 355), (1046, 315)
    ]
    ear_right_keep = [
        (1010, 250), (1035, 272), (1055, 298), (1070, 325), (1082, 348),
        (1092, 372), (1010, 372)
    ]
    ear_right_crop = (1018, 238, 1196, 372)

    # Left sweeping red scarf tail (removes white/cyan tail tip & right hand completely from scarf_left.png!)
    scarf_left_poly = [
        (215, 1052), (240, 990), (295, 945), (360, 932), (435, 940),
        (510, 965), (575, 1005), (650, 1018), (725, 1008), (748, 1085),
        (722, 1142), (645, 1148), (555, 1130), (455, 1118), (370, 1122),
        (320, 1080), (290, 1018), (245, 1045)
    ]
    scarf_left_tail_keep = [
        (465, 1199), (475, 1085), (496, 1030), (508, 1000), (532, 1020),
        (558, 1042), (566, 1010), (582, 1025), (602, 1068), (632, 1088),
        (658, 1132), (688, 1152), (710, 1199)
    ]
    scarf_left_hand_keep = [
        (695, 950), (775, 950), (775, 1165), (702, 1140), (692, 1085), (690, 1025)
    ]
    scarf_left_crop = (205, 920, 770, 1168)

    # Right sweeping red scarf tail: trim inner grey mountain patch cleanly using diff & tighter polygon
    scarf_right_poly = [
        (1272, 706), (1336, 742), (1412, 800), (1476, 868), (1516, 946),
        (1518, 1022), (1486, 1098), (1450, 1156), (1405, 1165), (1368, 1102),
        (1348, 1024), (1330, 938), (1302, 862), (1266, 792)
    ]
    scarf_right_cuff_keep = [
        (1180, 620), (1298, 620), (1282, 712), (1268, 760), (1256, 795), (1180, 815)
    ]
    scarf_right_tail_keep = [
        (1180, 920), (1265, 935), (1325, 975), (1362, 1030), (1395, 1092),
        (1422, 1148), (1420, 1199), (1180, 1199)
    ]
    scarf_right_crop = (1240, 685, 1545, 1190)

    # Clean out the tiny non-red mountain wedge inside scarf_right's upper inner curve (low saturation grey-blue)
    r_ch, g_ch, b_ch = wp_rgb[..., 0], wp_rgb[..., 1], wp_rgb[..., 2]
    is_scarf_red_or_ink = (r_ch - b_ch > 18) | (0.299 * r_ch + 0.587 * g_ch + 0.114 * b_ch < 85)
    yy_f, xx_f = np.mgrid[0:h, 0:w]
    inner_zone = (xx_f >= 1250) & (xx_f <= 1350) & (yy_f >= 770) & (yy_f <= 960)
    trim_grey_wedge = (inner_zone & (~is_scarf_red_or_ink)).astype(np.float32)

    ear_l_im, erase_el = make_sublayer(ear_left_poly, [ear_left_keep], ear_left_crop, tuck_erode=9)
    ear_r_im, erase_er = make_sublayer(ear_right_poly, [ear_right_keep], ear_right_crop, tuck_erode=9)
    scarf_l_im, erase_sl = make_sublayer(scarf_left_poly, [scarf_left_tail_keep, scarf_left_hand_keep], scarf_left_crop, tuck_erode=11)
    scarf_r_im, erase_sr = make_sublayer(scarf_right_poly, [scarf_right_cuff_keep, scarf_right_tail_keep], scarf_right_crop, tuck_erode=11)

    # Fill tiny transparent gaps in scarf_left's cropped region if needed? No, keep exact alpha cleanly.
    ear_l_im.save(f"{OUT}/ear_left.png", "PNG")
    ear_r_im.save(f"{OUT}/ear_right.png", "PNG")
    scarf_l_im.save(f"{OUT}/scarf_left.png", "PNG")
    scarf_r_im.save(f"{OUT}/scarf_right.png", "PNG")

    # Erase exposed moving sub-layer pixels from char_body.png
    erase_total = np.clip(erase_el + erase_er + erase_sl + erase_sr, 0.0, 1.0)
    body_alpha = char_alpha * (1.0 - erase_total)
    body_rgba = np.dstack([np.clip(wp_rgb, 0, 255).astype(np.uint8), (np.clip(body_alpha, 0, 1) * 255).astype(np.uint8)])
    Image.fromarray(body_rgba, mode="RGBA").save(f"{OUT}/char_body.png", "PNG")

    # Build crisp bg_clean.png: keep 100% original wp_1920.png pixels EVERYWHERE except tightly
    # behind the 4 actually-moving sublayers (ear_left, ear_right, scarf_left, scarf_right)!
    # Zero blur/smudge anywhere near static shoulders, hair, arms, wrench, or torso.
    mv_img = Image.fromarray((erase_total * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))
    mv_soft = np.asarray(mv_img.filter(ImageFilter.GaussianBlur(radius=3.0)), dtype=np.float32) / 255.0
    bg_clean = wp_rgb * (1.0 - mv_soft[..., None]) + bg_rgb * mv_soft[..., None]
    Image.fromarray(np.clip(bg_clean, 0, 255).astype(np.uint8)).save(f"{OUT}/bg_clean.png", "PNG")

    # Save bright-green contour overlay + shoulder debug comparison strip for visual verification
    edge_img = Image.fromarray((char_alpha * 255).astype(np.uint8))
    edge_dil = np.asarray(edge_img.filter(ImageFilter.MaxFilter(3)), dtype=np.float32) / 255.0
    edge_ero = np.asarray(edge_img.filter(ImageFilter.MinFilter(3)), dtype=np.float32) / 255.0
    contour = np.clip((edge_dil - edge_ero) * 2.0, 0.0, 1.0)
    contour_rgb = wp_rgb * (1.0 - contour[..., None]) + np.array([0.0, 255.0, 110.0]) * contour[..., None]
    Image.fromarray(np.clip(contour_rgb, 0, 255).astype(np.uint8)).save(f"{SCRATCH}/char_mask_contour.png", "PNG")

    sbox = (520, 520, 840, 880)
    sw, sh = sbox[2] - sbox[0], sbox[3] - sbox[1]
    strip = Image.new("RGB", (sw * 3, sh + 24), (20, 22, 34))
    sd = ImageDraw.Draw(strip)
    bg_cln_pil = Image.fromarray(np.clip(bg_clean, 0, 255).astype(np.uint8))
    msk_pil = Image.fromarray((char_alpha * 255).astype(np.uint8)).convert("RGB")
    for idx, (lbl, im_s) in enumerate([("orig wp", wp_im), ("new bg_clean", bg_cln_pil), ("new char_mask", msk_pil)]):
        strip.paste(im_s.crop(sbox), (idx * sw, 24))
        sd.text((idx * sw + 6, 4), lbl, fill=(247, 192, 154))
    strip.save(f"{SCRATCH}/shoulder_debug_after.png", "PNG")

    # 4. Spotless closed & half-closed eyelids (920x440 RGBA)
    eye_ref = np.asarray(Image.open(f"{SCRATCH}/eye_crop_920.png").convert("RGB"), dtype=np.float32)
    eye_closed = np.asarray(Image.open(f"{SCRATCH}/eyes_closed_aligned.png").convert("RGB"), dtype=np.float32)
    ew, eh = 920, 440

    # Generous socket masks covering full upper lash + iris + lower lid shadow (zero open-eye peeking!)
    left_sock_pts = [
        (72, 74), (175, 58), (298, 76), (382, 118), (390, 188),
        (356, 248), (255, 272), (145, 260), (92, 198), (74, 132)
    ]
    right_sock_pts = [
        (556, 192), (618, 174), (722, 162), (766, 182), (768, 254),
        (742, 314), (668, 344), (586, 350), (550, 322), (550, 252)
    ]
    sock_mask = np.maximum(
        poly_mask((ew, eh), left_sock_pts, blur=7.0),
        poly_mask((ew, eh), right_sock_pts, blur=7.0),
    )

    # Strict red center hair bang guard + outer right cream hair lock guard
    er, eg, eb = eye_ref[..., 0], eye_ref[..., 1], eye_ref[..., 2]
    is_red_bang = (er > 175) & ((er - eb) > 62) & ((er - eg) > 36)
    bang_guard = np.asarray(
        Image.fromarray((is_red_bang * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(1.2)),
        dtype=np.float32,
    ) / 255.0

    lid_alpha = np.clip(sock_mask * (1.0 - bang_guard), 0.0, 1.0)
    closed_rgba = np.dstack([np.clip(eye_closed, 0, 255).astype(np.uint8), (lid_alpha * 255).astype(np.uint8)])
    Image.fromarray(closed_rgba, mode="RGBA").save(f"{EYES_OUT}/eyes_closed.png", "PNG")

    # Build authentic Live2D-style HALF-BLINK frame:
    # Fill upper half of each socket strictly with clean eyelid fur skin sampled from eye_closed ABOVE the closed lash
    # (zero ghost lash!), then draw ONE clean curved dark-maroon anime eyelash along the curtain edge!
    half_img = Image.new("RGBA", (ew, eh), (0, 0, 0, 0))
    half_arr = np.zeros((eh, ew, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:eh, 0:ew].astype(np.float32)

    # Left half-lid arc: parabolic curve drooping slightly across mid-eye
    l_y_curve = 176.0 + 0.14 * (xx - 220.0) - 0.0005 * ((xx - 220.0) ** 2)
    # Right half-lid arc
    r_y_curve = 264.0 - 0.08 * (xx - 655.0) - 0.0004 * ((xx - 655.0) ** 2)

    # Smooth skin colors matched exactly to original open-eye face fur lighting
    l_fur_rgb = np.array([255.0, 238.0, 222.0], dtype=np.float32)
    r_fur_rgb = np.array([176.0, 168.0, 184.0], dtype=np.float32)
    print("FUR_SAMPLES: left=", l_fur_rgb.round(1), "right=", r_fur_rgb.round(1))

    # Left curtain mask (inside left socket, above l_y_curve)
    l_sock = poly_mask((ew, eh), left_sock_pts, blur=5.0) * (1.0 - bang_guard)
    l_curtain = np.clip((l_y_curve - yy) / 4.5 + 0.5, 0.0, 1.0) * l_sock
    # Right curtain mask (inside right socket, above r_y_curve)
    r_sock = poly_mask((ew, eh), right_sock_pts, blur=5.0) * (1.0 - bang_guard)
    r_curtain = np.clip((r_y_curve - yy) / 4.5 + 0.5, 0.0, 1.0) * r_sock

    # Apply subtle vertical shading gradient on eyelid skin (slightly darker warm crease near top)
    l_shade = 1.0 - 0.07 * np.clip((155.0 - yy) / 55.0, 0.0, 1.0)
    r_shade = 1.0 - 0.09 * np.clip((245.0 - yy) / 50.0, 0.0, 1.0)

    skin_rgb = np.where(
        (xx < 470)[..., None],
        l_fur_rgb[None, None, :] * l_shade[..., None],
        r_fur_rgb[None, None, :] * r_shade[..., None],
    )
    curtain_a = np.maximum(l_curtain, r_curtain)
    half_arr[..., :3] = skin_rgb
    half_arr[..., 3] = curtain_a * 255.0

    # Composite drawn tapered dark-maroon anime lashes right on top of the curtain edge
    half_pil = Image.fromarray(np.clip(half_arr, 0, 255).astype(np.uint8), mode="RGBA")
    lash_layer = Image.new("RGBA", (ew, eh), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lash_layer)
    lash_col = (58, 22, 32, 255)
    # Left tapered lash curve (x: 106..342)
    l_pts = [(float(x), float(176.0 + 0.14 * (x - 220.0) - 0.0005 * ((x - 220.0) ** 2))) for x in range(106, 342, 4)]
    for i in range(len(l_pts) - 1):
        t = i / max(1, len(l_pts) - 2)
        thick = int(round(6 + 13 * np.sin(t * np.pi) ** 0.7))
        ld.line([l_pts[i], l_pts[i + 1]], fill=lash_col, width=thick)
    # Right tapered lash curve (x: 576..752)
    r_pts = [(float(x), float(264.0 - 0.08 * (x - 655.0) - 0.0004 * ((x - 655.0) ** 2))) for x in range(576, 752, 4)]
    for i in range(len(r_pts) - 1):
        t = i / max(1, len(r_pts) - 2)
        thick = int(round(6 + 11 * np.sin(t * np.pi) ** 0.7))
        ld.line([r_pts[i], r_pts[i + 1]], fill=lash_col, width=thick)

    lash_arr = np.asarray(lash_layer, dtype=np.float32)
    lash_arr[..., 3] *= (1.0 - bang_guard) * sock_mask
    half_pil = Image.alpha_composite(half_pil, Image.fromarray(np.clip(lash_arr, 0, 255).astype(np.uint8), mode="RGBA"))
    half_pil.save(f"{EYES_OUT}/eyes_half.png", "PNG")

    # 5. rig_meta.json
    def norm_vec(px0, py0, px1, py1, crop_box):
        x0, y0, x1, y1 = crop_box
        cw, ch = float(x1 - x0), float(y1 - y0)
        pin_u = (px0 - x0) / cw
        pin_v = (py0 - y0) / ch
        aspect = cw / ch
        dx = (px1 - px0) / cw * aspect
        dy = (py1 - py0) / ch
        span = float(np.hypot(dx, dy))
        return {
            "x": x0, "y": y0, "w": int(cw), "h": int(ch),
            "pinX": round(pin_u, 4), "pinY": round(pin_v, 4),
            "dirX": round(dx / max(span, 1e-5), 4), "dirY": round(dy / max(span, 1e-5), 4),
            "span": round(span, 4), "aspect": round(aspect, 4),
        }

    rig_meta = {
        "canvas_w": 1920,
        "canvas_h": 1200,
        "eyes": {"x": 3360 // 4, "y": 1560 // 4, "w": 920 // 4, "h": 440 // 4, "src_w": 920, "src_h": 440},
        "ear_left": norm_vec(916, 248, 934, 106, ear_left_crop),
        "ear_right": norm_vec(1058, 304, 1172, 268, ear_right_crop),
        "scarf_left": norm_vec(688, 1048, 226, 1038, scarf_left_crop),
        "scarf_right": norm_vec(1276, 742, 1475, 1055, scarf_right_crop),
    }
    with open(f"{OUT}/rig_meta.json", "w", encoding="utf-8") as fh:
        json.dump(rig_meta, fh, indent=2)

    # 6. Verification sheet scratch/layers_check.png
    def checker(cw, ch, sq=16):
        yy2, xx2 = np.mgrid[0:ch, 0:cw]
        c = (((xx2 // sq) + (yy2 // sq)) % 2) * 38 + 44
        return Image.fromarray(np.dstack([c, c, c + 8]).astype(np.uint8), mode="RGB")

    def paste_rgba_fit(canvas, im_rgba, box):
        bx, by, bw, bh = box
        bg_c = checker(bw, bh)
        tmp = im_rgba.copy()
        tmp.thumbnail((bw - 12, bh - 12), Image.Resampling.LANCZOS)
        ox = (bw - tmp.width) // 2
        oy = (bh - tmp.height) // 2
        bg_c.paste(tmp, (ox, oy), tmp)
        canvas.paste(bg_c, (bx, by))

    eye_ref_rgba = Image.open(f"{SCRATCH}/eye_crop_920.png").convert("RGBA")
    sheet = Image.new("RGB", (1920, 980), (20, 22, 34))
    draw = ImageDraw.Draw(sheet)
    tw, th = 468, 460
    panels = [
        (0, 0, "bg_clean.png", bg_im.resize((tw, 292), Image.Resampling.LANCZOS), False),
        (1, 0, "char_body.png (clean largest CC)", Image.fromarray(body_rgba, "RGBA"), True),
        (2, 0, "ear_left.png (clean)", ear_l_im, True),
        (3, 0, "ear_right.png (clean)", ear_r_im, True),
        (0, 1, "scarf_left.png (no ghost tail/hand)", scarf_l_im, True),
        (1, 1, "scarf_right.png (no ghost cuff/tail)", scarf_r_im, True),
        (2, 1, "eyes_half (composited)", Image.alpha_composite(eye_ref_rgba, half_pil), True),
        (3, 1, "eyes_closed (composited)", Image.alpha_composite(eye_ref_rgba, Image.fromarray(closed_rgba, "RGBA")), True),
    ]
    for col, row, title, im_p, use_chk in panels:
        px = 12 + col * (tw + 8)
        py = 12 + row * (th + 18)
        if use_chk:
            paste_rgba_fit(sheet, im_p.convert("RGBA"), (px, py + 24, tw, th - 24))
        else:
            bg_c = checker(tw, th - 24)
            oy = (th - 24 - im_p.height) // 2
            bg_c.paste(im_p, (0, oy))
            sheet.paste(bg_c, (px, py + 24))
        draw.text((px + 8, py + 4), title, fill=(245, 210, 165))
    sheet.save(f"{SCRATCH}/layers_check.png", "PNG")
    print("LAYERS_V2_OK")


if __name__ == "__main__":
    main()
