#!/usr/bin/python3
"""Convert Mouse X Steam Workshop `.curskin` files into Linux XCursor themes."""
import argparse
import io
import math
import os
import struct
import sys
from PIL import Image, ImageDraw, ImageSequence

SIZES = (24, 32, 40, 48, 56, 64, 72, 80, 96, 128)
XCURSOR_MAGIC = b"Xcur"
XCURSOR_HEADER_SIZE = 16
XCURSOR_VERSION = 0x10000
XCURSOR_IMAGE_TYPE = 0xFFFD0002

STATE_MAP = {
    "ARROW": (
        "default",
        ["left_ptr", "arrow", "top_left_arrow"],
    ),
    "POINTING_HAND": (
        "pointer",
        [
            "hand",
            "hand1",
            "hand2",
            "grab",
            "openhand",
            "9d800788f1b08800ae810202380a0822",
            "e29285e634086352946a0e7090d73106",
            "5aca4d189052212118709018842178c0",
        ],
    ),
    "IBEAM": (
        "text",
        ["xterm", "ibeam", "vertical-text", "048008013003cff3c00c801001200000"],
    ),
    "WAIT": (
        "wait",
        ["watch"],
    ),
    "BUSY": (
        "progress",
        [
            "left_ptr_watch",
            "half-busy",
            "00000000000000020006000e7e9ffc3f",
            "08e8e1c95fe2fc01f976f1e063a24ccd",
            "3ecb610c1bf2410f44200f48c40d3599",
        ],
    ),
    "CROSS": (
        "crosshair",
        ["cross", "tcross", "plus", "cell"],
    ),
    "FORBIDDEN": (
        "not-allowed",
        [
            "no-drop",
            "crossed_circle",
            "circle",
            "dnd-no-drop",
            "03b6e0fcb3499374a867c041f52298f0",
        ],
    ),
    "WHATSTHIS": (
        "help",
        [
            "question_arrow",
            "whats_this",
            "left_ptr_help",
            "5c6cd98b3f3ebcb1f9c7f1c204630408",
            "d9ce0ab605698f320427677b458ad60b",
        ],
    ),
    "SIZE_ALL": (
        "move",
        [
            "all-scroll",
            "fleur",
            "size_all",
            "grabbing",
            "closedhand",
            "dnd-move",
            "4498f0e0c1937ffe01fd06f973665830",
            "9081237383d90e509aa00f00170e968f",
            "208530c400c041818281048008011002",
        ],
    ),
    "SIZE_VERTICAL": (
        "ns-resize",
        [
            "row-resize",
            "n-resize",
            "s-resize",
            "top_side",
            "bottom_side",
            "sb_v_double_arrow",
            "v_double_arrow",
            "double_arrow",
            "split_v",
            "size_ver",
            "00008160000006810000408080010102",
            "2870a09082c103050810ffdffffe0204",
        ],
    ),
    "SIZE_HORIZONTAL": (
        "ew-resize",
        [
            "col-resize",
            "e-resize",
            "w-resize",
            "left_side",
            "right_side",
            "sb_h_double_arrow",
            "h_double_arrow",
            "split_h",
            "size_hor",
            "028006030e0e7ebffc7f7070c0600140",
        ],
    ),
    "SIZE_BDIAGONAL": (
        "nwse-resize",
        [
            "nw-resize",
            "se-resize",
            "top_left_corner",
            "bottom_right_corner",
            "size_fdiag",
            "14fef782d02440884392942c11205230",
        ],
    ),
    "SIZE_FDIAGONAL": (
        "nesw-resize",
        [
            "ne-resize",
            "sw-resize",
            "top_right_corner",
            "bottom_left_corner",
            "size_bdiag",
            "c7088f0f3e6c8088236ef8e1e3e70000",
            "fcf1c3c7cd4491d801f1e1c78f100000",
        ],
    ),
}


def _read_varint(buf, idx):
    val = 0
    shift = 0
    while True:
        b = buf[idx]
        idx += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, idx
        shift += 7


def _parse_proto(buf):
    idx = 0
    end = len(buf)
    fields = []
    while idx < end:
        tag, idx = _read_varint(buf, idx)
        fn, wt = tag >> 3, tag & 7
        if wt == 0:
            v, idx = _read_varint(buf, idx)
            fields.append((fn, wt, v))
        elif wt == 1:
            v = struct.unpack("<d", buf[idx : idx + 8])[0]
            idx += 8
            fields.append((fn, wt, v))
        elif wt == 2:
            ln, idx = _read_varint(buf, idx)
            v = buf[idx : idx + ln]
            idx += ln
            fields.append((fn, wt, v))
        elif wt == 5:
            v = struct.unpack("<f", buf[idx : idx + 4])[0]
            idx += 4
            fields.append((fn, wt, v))
        else:
            raise ValueError(f"Unsupported protobuf wire type {wt} at offset {idx}")
    return fields


def decode_curskin(path):
    """Extract skin title and cursor state dicts from a Mouse X `.curskin` file."""
    with open(path, "rb") as fh:
        raw = fh.read()

    top = _parse_proto(raw)
    skin_blob = max(
        (v for fn, wt, v in top if fn == 1 and wt == 2),
        key=len,
        default=b"",
    )
    if not skin_blob:
        raise ValueError("No skin payload found in .curskin")

    skin_fields = _parse_proto(skin_blob)
    skin_name = "Mouse X Skin"
    cursors = []

    for fn, wt, val in skin_fields:
        if fn == 1 and wt == 2:
            skin_name = val.decode("utf-8", errors="replace")
        elif fn == 4 and wt == 2:
            entry_fields = _parse_proto(val)
            state_name = None
            data_blob = None
            for efn, ewt, eval_ in entry_fields:
                if efn == 1 and ewt == 2:
                    state_name = eval_.decode("utf-8", errors="replace")
                elif efn == 2 and ewt == 2:
                    data_blob = eval_
            if not state_name or not data_blob:
                continue

            sub_fields = _parse_proto(data_blob)
            frames = []
            hx, hy = 0.5, 0.5
            for sfn, swt, sval in sub_fields:
                if sfn == 1 and swt == 2:
                    frames.append(sval)
                elif sfn == 3 and swt == 2:
                    for hfn, hwt, hval in _parse_proto(sval):
                        if hfn == 1 and hwt == 5:
                            hx = max(0.0, min(1.0, float(hval)))
                        elif hfn == 2 and hwt == 5:
                            hy = max(0.0, min(1.0, float(hval)))
            if frames:
                cursors.append(
                    {
                        "state": state_name,
                        "frames": frames,
                        "hx": hx,
                        "hy": hy,
                    }
                )
    return skin_name, cursors


def _to_premult_argb32_le(img):
    """Convert PIL Image (RGBA) to premultiplied ARGB little-endian XCursor pixel bytes."""
    rgba = img.convert("RGBA")
    raw = rgba.tobytes()
    out = bytearray(len(raw))
    for i in range(0, len(raw), 4):
        r = raw[i]
        g = raw[i + 1]
        b = raw[i + 2]
        a = raw[i + 3]
        if a == 255:
            out[i] = b
            out[i + 1] = g
            out[i + 2] = r
            out[i + 3] = 255
        elif a == 0:
            pass
        else:
            out[i] = (b * a + 127) // 255
            out[i + 1] = (g * a + 127) // 255
            out[i + 2] = (r * a + 127) // 255
            out[i + 3] = a
    return bytes(out)


def _extract_anim_frames(blobs, default_delay=50):
    """Extract (RGBA Image, delay_ms) pairs, expanding animated GIF/WebP/APNG frames."""
    extracted = []
    for blob in blobs:
        im = Image.open(io.BytesIO(blob))
        n_frames = getattr(im, "n_frames", 1)
        for frame in ImageSequence.Iterator(im):
            raw_dur = frame.info.get("duration") if n_frames > 1 else default_delay
            dur = max(16, int(raw_dur)) if raw_dur else default_delay
            extracted.append((frame.convert("RGBA"), dur))
    return extracted


def _prepare_cropped_frames(frames, hx_norm, hy_norm, default_delay=50):
    """Extract frames and trim shared unused right/bottom transparency without clipping any frame."""
    pil_frames = _extract_anim_frames(frames, default_delay=default_delay)
    if not pil_frames:
        return pil_frames, hx_norm, hy_norm
    w, h = pil_frames[0][0].size
    u_max_x, u_max_y = 0, 0
    for im, _ in pil_frames:
        bb = im.getbbox()
        if bb:
            u_max_x = max(u_max_x, bb[2])
            u_max_y = max(u_max_y, bb[3])
    if u_max_x == 0 or u_max_y == 0:
        return pil_frames, hx_norm, hy_norm
    need_w = max(u_max_x + 4, int(math.ceil(hx_norm * w)) + 4)
    need_h = max(u_max_y + 4, int(math.ceil(hy_norm * h)) + 4)
    crop_side = min(w, h, max(need_w, need_h))
    if w == h and 32 <= crop_side < w - 8:
        pil_frames = [(im.crop((0, 0, crop_side, crop_side)), d) for im, d in pil_frames]
        hx_norm = max(0.0, min(1.0, (hx_norm * w) / crop_side))
        hy_norm = max(0.0, min(1.0, (hy_norm * h) / crop_side))
    return pil_frames, hx_norm, hy_norm


def build_xcursor_bytes(frames, hx_norm, hy_norm, sizes=SIZES, delay_ms=50):
    """Build valid multi-size (and animated) XCursor binary data from raw image bytes."""
    pil_frames, hx_norm, hy_norm = _prepare_cropped_frames(
        frames, hx_norm, hy_norm, default_delay=delay_ms
    )
    chunks = []
    for sz in sizes:
        xhot = max(0, min(sz - 1, int(round(hx_norm * sz))))
        yhot = max(0, min(sz - 1, int(round(hy_norm * sz))))
        for src, frame_delay in pil_frames:
            resized = src.resize((sz, sz), Image.Resampling.LANCZOS)
            pixels = _to_premult_argb32_le(resized)
            chunks.append((sz, sz, sz, xhot, yhot, frame_delay, pixels))

    ntoc = len(chunks)
    offset = XCURSOR_HEADER_SIZE + ntoc * 12
    toc = bytearray()
    body = bytearray()

    for subtype, w, h, xhot, yhot, delay, pixels in chunks:
        toc.extend(struct.pack("<III", XCURSOR_IMAGE_TYPE, subtype, offset))
        hdr = struct.pack(
            "<IIIIIIIII",
            36,
            XCURSOR_IMAGE_TYPE,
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
        XCURSOR_MAGIC,
        XCURSOR_HEADER_SIZE,
        XCURSOR_VERSION,
        ntoc,
    )
    return bytes(file_hdr + toc + body)


def render_contact_sheet(cursors, out_png):
    """Render a dark preview grid with crosshair hotspot markers for visual verification."""
    cell_w, cell_h = 128, 128
    cols = 5
    rows = (len(cursors) + cols - 1) // cols
    sheet = Image.new("RGBA", (cols * cell_w, rows * cell_h), (12, 20, 32, 255))
    draw = ImageDraw.Draw(sheet)

    for idx, cur in enumerate(cursors):
        col = idx % cols
        row = idx // cols
        x0 = col * cell_w
        y0 = row * cell_h
        draw.rectangle([x0 + 4, y0 + 4, x0 + cell_w - 5, y0 + cell_h - 5], outline=(0, 229, 255, 110))
        pil_frames, hx_eff, hy_eff = _prepare_cropped_frames(cur["frames"], cur["hx"], cur["hy"])
        nf = len(pil_frames)
        img = pil_frames[0][0].resize((64, 64), Image.Resampling.LANCZOS)
        ix, iy = x0 + 32, y0 + 18
        sheet.alpha_composite(img, (ix, iy))
        hx = ix + int(round(hx_eff * 64))
        hy = iy + int(round(hy_eff * 64))
        draw.line([(hx - 5, hy), (hx + 5, hy)], fill=(255, 77, 109, 235), width=1)
        draw.line([(hx, hy - 5), (hx, hy + 5)], fill=(255, 77, 109, 235), width=1)
        draw.text((x0 + 8, y0 + 96), f"{cur['state'][:11]} ({nf}f)", fill=(230, 238, 248, 255))

    os.makedirs(os.path.dirname(os.path.abspath(out_png)), exist_ok=True)
    sheet.save(out_png)


def convert_to_theme(curskin_path, theme_name, icons_root, preview_png=None):
    skin_name, cursors = decode_curskin(curskin_path)
    theme_dir = os.path.join(icons_root, theme_name)
    if os.path.islink(theme_dir):
        os.unlink(theme_dir)
    cursors_dir = os.path.join(theme_dir, "cursors")
    os.makedirs(cursors_dir, exist_ok=True)

    theme_meta = (
        f"[Icon Theme]\n"
        f"Name={theme_name}\n"
        f"Comment=Converted from Mouse X Steam Workshop skin ({skin_name})\n"
        f"Inherits=Cyberpunk-Neon,Adwaita\n"
    )
    for meta_file in ("index.theme", "cursor.theme"):
        with open(os.path.join(theme_dir, meta_file), "w", encoding="utf-8") as fh:
            fh.write(theme_meta)

    written = []
    for cur in cursors:
        state = cur["state"]
        mapping = STATE_MAP.get(state)
        if mapping is None:
            continue
        primary, aliases = mapping
        blob = build_xcursor_bytes(cur["frames"], cur["hx"], cur["hy"])
        primary_path = os.path.join(cursors_dir, primary)
        if os.path.islink(primary_path):
            os.unlink(primary_path)
        with open(primary_path, "wb") as fh:
            fh.write(blob)
        for alias in aliases:
            alias_path = os.path.join(cursors_dir, alias)
            if os.path.lexists(alias_path):
                os.unlink(alias_path)
            os.symlink(primary, alias_path)
        written.append((state, primary, len(aliases)))

    # Mirror symlink across ~/.icons and ~/.local/share/icons so all toolkits & Flatpak find it
    for alt_root in (os.path.expanduser("~/.icons"), os.path.expanduser("~/.local/share/icons")):
        os.makedirs(alt_root, exist_ok=True)
        alt_link = os.path.join(alt_root, theme_name)
        if os.path.realpath(alt_link) != os.path.realpath(theme_dir):
            if os.path.lexists(alt_link):
                os.unlink(alt_link)
            os.symlink(theme_dir, alt_link)

    if preview_png:
        render_contact_sheet(cursors, preview_png)

    return skin_name, theme_dir, written


def main():
    parser = argparse.ArgumentParser(description="Convert Mouse X .curskin to Linux XCursor theme.")
    parser.add_argument("curskin", help="Path to skin.curskin file")
    parser.add_argument("--name", default="Augurt-Furry", help="Output XCursor theme name")
    parser.add_argument("--icons-dir", default=os.path.expanduser("~/.local/share/icons"), help="Icons base directory")
    parser.add_argument("--preview", default=None, help="Optional contact sheet PNG path")
    args = parser.parse_args()

    skin_name, theme_dir, written = convert_to_theme(
        os.path.expanduser(args.curskin),
        args.name,
        os.path.expanduser(args.icons_dir),
        preview_png=args.preview,
    )
    print(f"Converted '{skin_name}' -> {theme_dir} ({len(written)} cursor states)")
    for state, primary, alias_cnt in written:
        print(f"  {state:16s} -> {primary} (+{alias_cnt} aliases)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
