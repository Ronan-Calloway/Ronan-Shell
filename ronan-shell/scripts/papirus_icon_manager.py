#!/usr/bin/env python3
"""User-local multi-color Papirus icon manager for Ronan Shell (zero sudo).

Materializes ~/.local/share/icons/Papirus-Dark-Ronan from /usr/share/icons/Papirus-Dark
(symlinking all non-places categories to preserve 100% of Papirus's massive app coverage
at ~2 MB disk cost, while copying places/ locally so papirus-folders can switch among
all 25 folder color variants instantaneously without root privileges).
"""

from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

HOME = Path.home()
USER_ICONS_DIR = HOME / ".local" / "share" / "icons"
SYS_PAPIRUS_DARK = Path("/usr/share/icons/Papirus-Dark")
RONAN_ICON_THEME = "Papirus-Dark-Ronan"
RONAN_ICON_DIR = USER_ICONS_DIR / RONAN_ICON_THEME
CACHE_DIR = HOME / ".cache" / "ronan-shell"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "ronan-shell"
DOCK_PINS_FILE = HOME / ".config" / "ronan-shell" / "dock-pins.json"

# All 25 papirus-folders variants with accurate swatch colors for UI pickers
PAPIRUS_COLORS: list[dict[str, str]] = [
    {"id": "deeporange", "label": "Coral Orange", "hex": "#e96a3f"},
    {"id": "orange", "label": "Warm Orange", "hex": "#ee923a"},
    {"id": "paleorange", "label": "Sunset Peach", "hex": "#eeca8f"},
    {"id": "yellow", "label": "Amber Gold", "hex": "#f9bd30"},
    {"id": "carmine", "label": "Carmine Red", "hex": "#a30002"},
    {"id": "red", "label": "Crimson Red", "hex": "#e25252"},
    {"id": "yaru", "label": "Yaru Plum", "hex": "#973552"},
    {"id": "pink", "label": "Sakura Pink", "hex": "#f06292"},
    {"id": "magenta", "label": "Neon Magenta", "hex": "#ca71df"},
    {"id": "violet", "label": "Royal Violet", "hex": "#7e57c2"},
    {"id": "indigo", "label": "Periwinkle", "hex": "#5c6bc0"},
    {"id": "nordic", "label": "Nord Slate", "hex": "#81a1c1"},
    {"id": "blue", "label": "Classic Blue", "hex": "#5294e2"},
    {"id": "adwaita", "label": "Adwaita Blue", "hex": "#6894c8"},
    {"id": "breeze", "label": "Sky Breeze", "hex": "#57b8ec"},
    {"id": "cyan", "label": "Alpine Cyan", "hex": "#00bcd4"},
    {"id": "darkcyan", "label": "Deep Cyan", "hex": "#45abb7"},
    {"id": "teal", "label": "Jade Teal", "hex": "#16a085"},
    {"id": "green", "label": "Forest Green", "hex": "#87b158"},
    {"id": "palebrown", "label": "Sandstone", "hex": "#d1bfae"},
    {"id": "brown", "label": "Warm Earth", "hex": "#ae8e6c"},
    {"id": "bluegrey", "label": "Steel Grey", "hex": "#607d8b"},
    {"id": "grey", "label": "Graphite", "hex": "#8e8e8e"},
    {"id": "white", "label": "Snow White", "hex": "#e4e4e4"},
    {"id": "black", "label": "Obsidian", "hex": "#4f4f4f"},
]

VALID_COLOR_IDS = {c["id"] for c in PAPIRUS_COLORS}

THEME_COLOR_MAP: dict[str, str] = {
    "alpine-mechanic": "deeporange",
    "crimson-drake-hud": "carmine",
    "azure-drake-hud": "blue",
    "rayin-rpg": "yellow",
    "sunset-duo": "orange",
    "skybound-clash": "cyan",
    "moonlit-pack": "cyan",
    "rune-dragon": "deeporange",
    "gruvbox-bar": "orange",
    "crimson-fang": "carmine",
    "bloodmoon-drake": "pink",
    "sunlit-glade": "green",
    "amber-studio": "paleorange",
    "skybound-duo": "breeze",
}


def recommended_color_for_theme(theme_id: str) -> str:
    return THEME_COLOR_MAP.get(str(theme_id or "").strip().lower(), "deeporange")


def _sub_file(path: Path, patterns: list[tuple[str, str]]) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace")
    orig = text
    for pat, rep in patterns:
        text = re.sub(pat, rep, text, flags=re.MULTILINE)
    if text != orig:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    return True


def apply_icon_theme_global(icon_theme: str, force_reload: bool = False) -> None:
    """Apply icon theme across GNOME Files (Nautilus), GTK3/GTK4/GTK2, and gsettings."""
    for ini in (HOME / ".config/gtk-3.0/settings.ini", HOME / ".config/gtk-4.0/settings.ini"):
        _sub_file(ini, [(r"^(gtk-icon-theme-name=).*$", rf"\g<1>{icon_theme}")])
    _sub_file(HOME / ".gtkrc-2.0", [(r"^(gtk-icon-theme-name=).*$", rf'\g<1>"{icon_theme}"')])
    if shutil.which("gsettings"):
        # Bump gsettings through a temporary value when recoloring the same theme name so
        # running GTK4/Nautilus windows immediately reload the updated folder SVGs.
        if force_reload:
            subprocess.run(
                ["gsettings", "set", "org.gnome.desktop.interface", "icon-theme", "Adwaita"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        subprocess.run(
            ["gsettings", "set", "org.gnome.desktop.interface", "icon-theme", icon_theme],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def clear_quickshell_icon_caches() -> int:
    """Invalidate cached Dock/App-Grid/Menu icon JSONs and trigger live Dock refresh."""
    removed = 0
    patterns = (
        str(RUNTIME_DIR / "dock-pins-resolved.json"),
        str(CACHE_DIR / "app-grid-cache.json"),
        str(CACHE_DIR / "apps-menu-cache.json"),
        str(CACHE_DIR / "menu-cache-*.json"),
    )
    for pat in patterns:
        for f in glob.glob(pat):
            try:
                os.unlink(f)
                removed += 1
            except OSError:
                pass
    # Touch dock-pins.json & qs-apps-reload.stamp so Dock, Menus, and App Grid refresh live
    if DOCK_PINS_FILE.is_file():
        try:
            os.utime(DOCK_PINS_FILE, None)
        except OSError:
            pass
    try:
        RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
        (RUNTIME_DIR / "qs-apps-reload.stamp").write_text(str(os.getpid()) + "\n", encoding="utf-8")
    except OSError:
        pass
    return removed


def ensure_user_papirus_theme() -> Path:
    """Build or verify ~/.local/share/icons/Papirus-Dark-Ronan from system Papirus-Dark."""
    if not SYS_PAPIRUS_DARK.is_dir():
        raise FileNotFoundError(f"System icon pack not found: {SYS_PAPIRUS_DARK}")

    marker = RONAN_ICON_DIR / "48x48" / "places" / "folder.svg"
    if RONAN_ICON_DIR.is_dir() and marker.exists() and not marker.parent.is_symlink():
        return RONAN_ICON_DIR

    RONAN_ICON_DIR.mkdir(parents=True, exist_ok=True)

    # Copy index.theme with custom Name and clean inheritance
    src_index = SYS_PAPIRUS_DARK / "index.theme"
    if src_index.is_file():
        idx_txt = src_index.read_text(encoding="utf-8", errors="replace")
        idx_txt = re.sub(r"(?m)^Name=.*$", f"Name={RONAN_ICON_THEME}", idx_txt, count=1)
        idx_txt = re.sub(
            r"(?m)^Comment=.*$",
            "Comment=Ronan Shell Unified Multi-Color Papirus Dark Icon Theme",
            idx_txt,
            count=1,
        )
        (RONAN_ICON_DIR / "index.theme").write_text(idx_txt, encoding="utf-8")

    for entry in sorted(SYS_PAPIRUS_DARK.iterdir()):
        name = entry.name
        if name in ("index.theme", "icon-theme.cache"):
            continue
        dst = RONAN_ICON_DIR / name
        # Keep intra-theme @2x symlinks (e.g. 48x48@2x -> 48x48) relative to our local dir
        if entry.is_symlink() and "/" not in os.readlink(entry):
            target = os.readlink(entry)
            if dst.exists() or dst.is_symlink():
                if dst.is_dir() and not dst.is_symlink():
                    shutil.rmtree(dst)
                else:
                    dst.unlink()
            os.symlink(target, dst)
            continue

        real_entry = entry.resolve()
        if not real_entry.is_dir():
            continue

        # If this size dir does not contain places/, symlink the whole resolved dir directly
        if not (real_entry / "places").is_dir():
            if dst.exists() or dst.is_symlink():
                if dst.is_dir() and not dst.is_symlink():
                    shutil.rmtree(dst)
                else:
                    dst.unlink()
            os.symlink(str(real_entry), dst)
            continue

        if dst.is_symlink():
            dst.unlink()
        dst.mkdir(parents=True, exist_ok=True)
        for cat in sorted(real_entry.iterdir()):
            cat_dst = dst / cat.name
            if cat.name == "places":
                if cat_dst.is_symlink():
                    cat_dst.unlink()
                if not cat_dst.exists():
                    shutil.copytree(cat.resolve(), cat_dst, symlinks=True)
            else:
                if cat_dst.exists() or cat_dst.is_symlink():
                    continue
                os.symlink(str(cat.resolve()), cat_dst)

    return RONAN_ICON_DIR


def get_current_papirus_color() -> str:
    """Inspect active folder color in ~/.local/share/icons/Papirus-Dark-Ronan."""
    folder_svg = RONAN_ICON_DIR / "48x48" / "places" / "folder.svg"
    if not folder_svg.exists():
        return "deeporange"
    try:
        target = os.path.realpath(folder_svg)
        stem = Path(target).stem  # e.g. folder-deeporange
        if stem.startswith("folder-"):
            col = stem[len("folder-") :]
            if col in VALID_COLOR_IDS:
                return col
    except OSError:
        pass
    return "deeporange"


def set_papirus_color(color: str, apply_global: bool = True, clear_caches: bool = True) -> dict[str, Any]:
    """Recolor Papirus-Dark-Ronan folders cleanly without sudo and optionally apply globally."""
    color = str(color or "deeporange").strip().lower()
    if color not in VALID_COLOR_IDS:
        raise ValueError(f"Unsupported Papirus folder color: {color}")

    ensure_user_papirus_theme()

    pf = shutil.which("papirus-folders")
    if not pf:
        raise FileNotFoundError("papirus-folders binary not found")

    res = subprocess.run(
        [pf, "-C", color, "-t", RONAN_ICON_THEME],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=20.0,
    )
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip() or res.stdout.strip() or "papirus-folders failed")

    # Refresh GTK icon cache for our user-local theme
    guc = shutil.which("gtk-update-icon-cache")
    if guc:
        subprocess.run(
            [guc, "-f", "-t", str(RONAN_ICON_DIR)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=15.0,
        )

    if apply_global:
        apply_icon_theme_global(RONAN_ICON_THEME, force_reload=True)
    if clear_caches:
        clear_quickshell_icon_caches()

    return {
        "ok": True,
        "icon_theme": RONAN_ICON_THEME,
        "color": get_current_papirus_color(),
        "theme_dir": str(RONAN_ICON_DIR),
    }


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        print(json.dumps({"ok": False, "error": "Usage: papirus_icon_manager.py <status|list|set <color>|sync-theme <theme_id>>"}))
        sys.exit(1)
    cmd = argv[1]
    try:
        if cmd == "status":
            print(json.dumps({
                "ok": True,
                "installed": RONAN_ICON_DIR.is_dir(),
                "icon_theme": RONAN_ICON_THEME,
                "color": get_current_papirus_color(),
                "colors": PAPIRUS_COLORS,
            }))
        elif cmd == "list":
            print(json.dumps({"ok": True, "colors": PAPIRUS_COLORS}))
        elif cmd == "set":
            color = argv[2] if len(argv) > 2 else "deeporange"
            out = set_papirus_color(color, apply_global=True, clear_caches=True)
            print(json.dumps(out))
        elif cmd == "sync-theme":
            tid = argv[2] if len(argv) > 2 else "alpine-mechanic"
            col = recommended_color_for_theme(tid)
            out = set_papirus_color(col, apply_global=True, clear_caches=True)
            out["theme_id"] = tid
            print(json.dumps(out))
        else:
            print(json.dumps({"ok": False, "error": f"Unknown command: {cmd}"}))
            sys.exit(1)
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv)
