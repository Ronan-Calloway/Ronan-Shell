#!/usr/bin/python3
"""Lightweight Waybar JSON provider for DB Apps (Distrobox containers & distro icons)."""
import json
import shutil
import subprocess
import sys


def distro_icon(name, image):
    hay = f"{name} {image}".lower()
    if "ubuntu" in hay:
        return ""
    if "blueteam" in hay or "fedora" in hay:
        return ""
    if "chimera" in hay:
        return ""
    if "pentoo" in hay or "gentoo" in hay:
        return ""
    if "kali" in hay:
        return ""
    if "debian" in hay or "osint" in hay:
        return ""
    if "alpine" in hay:
        return ""
    if "almalinux" in hay or "alma linux" in hay or "alma" in hay:
        return ""
    if "arch" in hay:
        return "󰣇"
    if "suse" in hay:
        return ""
    if "void" in hay:
        return ""
    if "nix" in hay:
        return ""
    return "󰆧"


def main():
    vertical = "--vertical" in sys.argv
    if not shutil.which("distrobox"):
        txt = "󰆧\nDB" if vertical else "󰆧  DB Apps"
        print(json.dumps({"text": txt, "tooltip": "distrobox not installed"}))
        return
    icons = []
    tips = []
    seen = set()
    for argv, is_root in (
        (["distrobox", "list", "--no-color"], False),
        (["distrobox", "list", "--root", "--no-color"], True),
    ):
        try:
            out = subprocess.run(argv, text=True, capture_output=True, timeout=4).stdout
        except (OSError, subprocess.SubprocessError):
            out = ""
        for line in out.splitlines():
            if "|" not in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 4 or parts[0].upper() == "ID" or parts[1].upper() == "NAME":
                continue
            name, status, image = parts[1], parts[2], parts[3]
            if not name or name in seen:
                continue
            if is_root and name.lower() == "kali":
                continue
            seen.add(name)
            ico = distro_icon(name, image)
            icons.append(ico)
            state = "●" if status.lower().startswith("up") else "○"
            tips.append(f"{state} {ico} {name}  ({image})")

    if icons:
        text = "󰆧\nDB" if vertical else f"󰆧 DB ({' '.join(icons)})"
        tooltip = "Distrobox Applications\n" + "\n".join(tips)
    else:
        text = "󰆧\nDB" if vertical else "󰆧 DB"
        tooltip = "No distrobox containers found"
    print(json.dumps({"text": text, "tooltip": tooltip}))


if __name__ == "__main__":
    main()


