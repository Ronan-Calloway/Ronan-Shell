#!/usr/bin/python3
"""Avatar crop/format manager for Ronan Shell and PlasmaLogin greeter."""
import argparse
import getpass
import os
import shutil
import subprocess
import sys
import tempfile

from PIL import Image, ImageOps

FORMATS = {
    "portrait": (350, 440),  # Matches PlasmaLogin QML avatarSource 70x88 (5x)
    "square": (512, 512),
}

ANCHORS = {
    "top": (0.5, 0.15),
    "center": (0.5, 0.5),
    "bottom": (0.5, 0.85),
}


def render_avatar(src_path, dst_path, fmt="portrait", anchor="top"):
    """Crop and resize src_path into dst_path using the requested aspect format."""
    if fmt not in FORMATS:
        raise ValueError(f"Unsupported format: {fmt}")
    size = FORMATS[fmt]
    centering = ANCHORS.get(anchor, ANCHORS["center"])
    with Image.open(src_path) as img:
        img = ImageOps.exif_transpose(img).convert("RGBA")
        fitted = ImageOps.fit(img, size, method=Image.Resampling.LANCZOS, centering=centering)
        fitted.save(dst_path, format="PNG", optimize=True)
    return size


def apply_avatar(src_path, fmt="portrait", anchor="top", sync_system=True, use_pkexec=True):
    """Render avatar to ~/.face and optionally sync /var/lib/AccountsService/icons/<user>."""
    if not os.path.isfile(src_path):
        raise FileNotFoundError(f"Image not found: {src_path}")

    home_face = os.path.expanduser("~/.face")
    with tempfile.NamedTemporaryFile(prefix="ronan-avatar-", suffix=".png", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        size = render_avatar(src_path, tmp_path, fmt=fmt, anchor=anchor)
        shutil.copyfile(tmp_path, home_face)
        os.chmod(home_face, 0o644)

        # Keep the Waybar/popup avatar cache in sync with the newly applied picture.
        try:
            import ronan_common

            ronan_common._AVATAR_PATH_CACHE = (0.0, "")
            ronan_common.sync_avatar_cache()
            subprocess.run(
                ["pkill", "-SIGUSR2", "-u", str(os.getuid()), "-x", "waybar"],
                capture_output=True,
            )
        except Exception:
            pass

        system_ok = False
        system_msg = "Skipped system sync"
        if sync_system:
            user = getpass.getuser()
            sys_icon = f"/var/lib/AccountsService/icons/{user}"
            if os.geteuid() == 0:
                cmd = ["install", "-m", "0644", tmp_path, sys_icon]
            elif use_pkexec and shutil.which("pkexec"):
                cmd = ["pkexec", "install", "-m", "0644", tmp_path, sys_icon]
            else:
                cmd = ["sudo", "install", "-m", "0644", tmp_path, sys_icon]

            proc = subprocess.run(cmd, capture_output=True, text=True)
            if proc.returncode == 0:
                system_ok = True
                system_msg = f"Updated {sys_icon}"
            else:
                err = (proc.stderr or proc.stdout or "").strip()
                system_msg = err or f"Failed to update {sys_icon} (exit {proc.returncode})"

        return {
            "face_path": home_face,
            "size": size,
            "format": fmt,
            "anchor": anchor,
            "system_synced": system_ok,
            "system_message": system_msg,
        }
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def main():
    parser = argparse.ArgumentParser(description="Set user avatar format for Ronan Shell & PlasmaLogin.")
    parser.add_argument("--image", required=True, help="Path to source image")
    parser.add_argument("--format", choices=tuple(FORMATS.keys()), default="portrait")
    parser.add_argument("--anchor", choices=tuple(ANCHORS.keys()), default="top")
    parser.add_argument("--no-system", action="store_true", help="Only update ~/.face, skip AccountsService")
    parser.add_argument("--no-pkexec", action="store_true", help="Use sudo instead of pkexec for AccountsService")
    args = parser.parse_args()

    res = apply_avatar(
        args.image,
        fmt=args.format,
        anchor=args.anchor,
        sync_system=not args.no_system,
        use_pkexec=not args.no_pkexec,
    )
    print(f"~/.face -> {res['size'][0]}x{res['size'][1]} ({res['format']}, anchor={res['anchor']})")
    print(res["system_message"])
    if not args.no_system and not res["system_synced"]:
        sys.exit(1)


if __name__ == "__main__":
    main()

