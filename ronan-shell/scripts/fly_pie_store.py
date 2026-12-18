#!/usr/bin/python3
"""Modular config storage & OS app resolution for Ronan Shell Fly-Pie."""
import copy
import json
import os
import re
import signal

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gio, GLib, Gtk

import ronan_common


CONFIG_PATH = os.path.join(ronan_common.CONFIG_DIR, "fly-pie.json")

CATPPUCCIN_SWATCHES = [
    ("Pink", "#fabd2f"),
    ("Mauve", "#fe8019"),
    ("Peach", "#fe8019"),
    ("Blue", "#83a598"),
    ("Sky", "#8ec07c"),
    ("Green", "#b8bb26"),
    ("Yellow", "#fabd2f"),
    ("Red", "#fb4934"),
    ("Lavender", "#d79921"),
    ("Teal", "#8ec07c"),
]

ICON_CHOICES = [
    ("󰏘", "Art / Drawing"),
    ("󰕧", "Video / Film"),
    ("󰎇", "Music / Audio"),
    ("󰅩", "Code / Dev"),
    ("󰈙", "Docs / Office"),
    ("󰖟", "Web / Internet"),
    ("󰊗", "Games"),
    ("󰉋", "Files"),
    ("󰒓", "Settings / Tools"),
    ("󰄀", "Capture / Photo"),
    ("󰚩", "AI / Agents"),
    ("󰆧", "Containers"),
    ("󰌌", "Terminal"),
    ("󰀻", "Apps"),
    ("󰓅", "Performance"),
    ("󰂯", "Connectivity"),
]


def _default_raw_config():
    return {
        "trigger_mode": "cursor",
        "persistent": True,
        "layer": "top",
        "pos_x": 768,
        "pos_y": 440,
        "radius": 148,
        "sub_radius": 136,
        "categories": [
            {
                "id": "drawing",
                "name": "Drawing & 3D",
                "icon": "󰏘",
                "color": "#fabd2f",
                "items": [
                    {"type": "app", "desktop_id": "org.kde.krita.desktop", "label": "Krita"},
                    {"type": "app", "desktop_id": "gimp.desktop", "label": "GIMP"},
                    {"type": "app", "desktop_id": "blender.desktop", "label": "Blender"},
                    {"type": "app", "desktop_id": "libreoffice-draw.desktop", "label": "Draw"},
                    {"type": "app", "desktop_id": "org.kde.kcolorchooser.desktop", "label": "Color Picker"},
                    {"type": "app", "desktop_id": "satty-region-screenshot.desktop", "label": "Satty"},
                ],
            },
            {
                "id": "video-audio",
                "name": "Video & Audio",
                "icon": "󰕧",
                "color": "#fe8019",
                "items": [
                    {"type": "app", "desktop_id": "org.kde.kdenlive.desktop", "label": "Kdenlive"},
                    {"type": "app", "desktop_id": "com.obsproject.Studio.desktop", "label": "OBS Studio"},
                    {"type": "app", "desktop_id": "ardour9.desktop", "label": "Ardour"},
                    {"type": "app", "desktop_id": "vlc.desktop", "label": "VLC"},
                    {"type": "app", "desktop_id": "mpv.desktop", "label": "mpv"},
                    {"type": "app", "desktop_id": "spotify.desktop", "label": "Spotify"},
                ],
            },
            {
                "id": "coding",
                "name": "Coding & Dev",
                "icon": "󰅩",
                "color": "#83a598",
                "items": [
                    {"type": "app", "desktop_id": "antigravity-ide.desktop", "label": "Antigravity"},
                    {"type": "app", "desktop_id": "opensuse-antigravity-ide.desktop", "label": "Antigravity SUSE"},
                    {"type": "app", "desktop_id": "com.microsoft.VSCode.desktop", "label": "VS Code"},
                    {"type": "app", "desktop_id": "dev.zed.Zed.desktop", "label": "Zed"},
                    {"type": "app", "desktop_id": "kitty.desktop", "label": "Kitty"},
                    {"type": "app", "desktop_id": "io.dbeaver.DBeaver.desktop", "label": "DBeaver"},
                ],
            },
            {
                "id": "office",
                "name": "Docs & Study",
                "icon": "󰈙",
                "color": "#b8bb26",
                "items": [
                    {"type": "app", "desktop_id": "libreoffice-writer.desktop", "label": "Writer"},
                    {"type": "app", "desktop_id": "libreoffice-calc.desktop", "label": "Calc"},
                    {"type": "app", "desktop_id": "libreoffice-impress.desktop", "label": "Impress"},
                    {"type": "app", "desktop_id": "texstudio.desktop", "label": "TeXstudio"},
                    {"type": "app", "desktop_id": "zotero.desktop", "label": "Zotero"},
                    {"type": "app", "desktop_id": "org.kde.okular.desktop", "label": "Okular"},
                ],
            },
            {
                "id": "web-chat",
                "name": "Web & Chat",
                "icon": "󰖟",
                "color": "#8ec07c",
                "items": [
                    {"type": "app", "desktop_id": "firefox.desktop", "label": "Firefox"},
                    {"type": "app", "desktop_id": "zen.desktop", "label": "Zen"},
                    {"type": "app", "desktop_id": "vivaldi-stable.desktop", "label": "Vivaldi"},
                    {"type": "app", "desktop_id": "discord.desktop", "label": "Discord"},
                    {"type": "app", "desktop_id": "org.telegram.desktop.desktop", "label": "Telegram"},
                    {"type": "app", "desktop_id": "zapfast.desktop", "label": "ZapFast"},
                ],
            },
            {
                "id": "games",
                "name": "Games & 3D",
                "icon": "󰊗",
                "color": "#fe8019",
                "items": [
                    {"type": "app", "desktop_id": "steam.desktop", "label": "Steam"},
                    {"type": "app", "desktop_id": "org.vinegarhq.Vinegar.desktop", "label": "Vinegar"},
                    {"type": "app", "desktop_id": "org.vinegarhq.Sober.desktop", "label": "Sober"},
                    {"type": "app", "desktop_id": "io.mrarm.mcpelauncher.desktop", "label": "Minecraft"},
                    {"type": "app", "desktop_id": "Waydroid.desktop", "label": "Waydroid"},
                ],
            },
            {
                "id": "files-sys",
                "name": "Files & Utils",
                "icon": "󰉋",
                "color": "#fabd2f",
                "items": [
                    {"type": "app", "desktop_id": "org.kde.dolphin.desktop", "label": "Dolphin"},
                    {"type": "app", "desktop_id": "org.gnome.Nautilus.desktop", "label": "Files"},
                    {"type": "app", "desktop_id": "org.kde.gwenview.desktop", "label": "Gwenview"},
                    {"type": "app", "desktop_id": "octopi.desktop", "label": "Octopi"},
                    {
                        "type": "command",
                        "command": "/usr/bin/python3 /home/ronancalloway/.config/ronan-shell/scripts/wifi-popup.py",
                        "icon": "󰤨",
                        "label": "Wi-Fi & QR",
                    },
                    {
                        "type": "command",
                        "command": "/usr/bin/python3 /home/ronancalloway/.config/ronan-shell/scripts/quick-settings.py",
                        "icon": "󰒓",
                        "label": "Quick Settings",
                    },
                ],
            },
        ],
    }


def resolve_app_info(desktop_id):
    if not desktop_id:
        return None
    try:
        return ronan_common.DesktopAppInfo.new(desktop_id)
    except Exception:
        return None


def build_default_config():
    """Keep only default desktop entries that actually exist on this OS."""
    cfg = copy.deepcopy(_default_raw_config())
    filtered_cats = []
    for cat in cfg["categories"]:
        valid_items = []
        for item in cat["items"]:
            if item.get("type") == "app":
                if resolve_app_info(item.get("desktop_id")) is not None:
                    valid_items.append(item)
            else:
                valid_items.append(item)
        if valid_items:
            cat["items"] = valid_items
            filtered_cats.append(cat)
    cfg["categories"] = filtered_cats
    return cfg


def load_config():
    ronan_common.ensure_dirs()
    if os.path.isfile(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and isinstance(data.get("categories"), list):
                data.setdefault("trigger_mode", "cursor")
                data.setdefault("persistent", True)
                data.setdefault("layer", "top")
                data.setdefault("pos_x", 768)
                data.setdefault("pos_y", 440)
                data.setdefault("radius", 148)
                data.setdefault("sub_radius", 136)
                return data
        except (OSError, json.JSONDecodeError):
            pass
    cfg = build_default_config()
    save_config(cfg)
    return cfg


def save_config(cfg):
    ronan_common.ensure_dirs()
    tmp = CONFIG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(cfg, fh, indent=2, ensure_ascii=False)
    os.replace(tmp, CONFIG_PATH)
    return cfg


FLY_PIE_PID_FILE = os.path.join(ronan_common.RUNTIME_DIR, "fly-pie.pid")


def signal_fly_pie(sig=signal.SIGUSR2):
    if not os.path.isfile(FLY_PIE_PID_FILE):
        return False
    try:
        with open(FLY_PIE_PID_FILE, "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
        if pid <= 1:
            raise ValueError
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            cmdline = fh.read()
        if b"fly-pie.py" not in cmdline:
            os.remove(FLY_PIE_PID_FILE)
            return False
        os.kill(pid, sig)
        return True
    except (OSError, ValueError):
        try:
            os.remove(FLY_PIE_PID_FILE)
        except OSError:
            pass
        return False


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", (name or "cat").lower()).strip("-")
    return s or "category"


def hex_to_rgb(hex_color, fallback=(0.80, 0.65, 0.97)):
    s = (hex_color or "").lstrip("#")
    if len(s) != 6:
        return fallback
    try:
        return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)
    except ValueError:
        return fallback


def load_item_pixbuf(item, size=28):
    """Resolve a crisp GdkPixbuf for a desktop app item (or None for Nerd Font command items)."""
    if item.get("type") != "app":
        return None
    app_info = resolve_app_info(item.get("desktop_id"))
    if app_info is None:
        return None
    gicon = app_info.get_icon()
    if gicon is None:
        return None
    if isinstance(gicon, Gio.FileIcon):
        fpath = gicon.get_file().get_path()
        if fpath and os.path.isfile(fpath):
            try:
                return GdkPixbuf.Pixbuf.new_from_file_at_scale(fpath, size, size, True)
            except GLib.Error:
                pass
    theme = Gtk.IconTheme.get_default()
    info = theme.lookup_by_gicon(gicon, size, Gtk.IconLookupFlags.FORCE_SIZE)
    if info is not None:
        try:
            pix = info.load_icon()
            if pix is not None and (pix.get_width() > size or pix.get_height() > size):
                pix = pix.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
            return pix
        except GLib.Error:
            pass
    return None


def list_os_apps(include_hidden=False):
    """Return all installed desktop apps sorted by name (non-BlackArch curated first)."""
    apps = []
    for app in Gio.AppInfo.get_all():
        did = app.get_id() or ""
        if not did:
            continue
        if not include_hidden and not app.should_show():
            continue
        name = app.get_name() or did
        cats = app.get_categories() or "" if hasattr(app, "get_categories") else ""
        is_sec = did.startswith(("ba-", "blue-team-", "pentoo-"))
        apps.append(
            {
                "desktop_id": did,
                "name": name,
                "categories": cats,
                "app_info": app,
                "is_sec": is_sec,
            }
        )
    apps.sort(key=lambda a: (a["is_sec"], a["name"].lower()))
    return apps
