#!/usr/bin/python3
"""Centralized Theme Engine for Ronan Shell (Waybar, GTK, Cairo, Niri, Wofi, Mako, Kitty, Hyprlock, Starship, Fastfetch)."""
import copy
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import time

import ronan_common

THEMES_DIR = os.path.join(ronan_common.CONFIG_DIR, "themes")
SETTINGS_FILE = os.path.join(ronan_common.CONFIG_DIR, "shell-settings.json")
ACTIVE_THEME_CACHE = os.path.join(ronan_common.CACHE_DIR, "active-theme.json")

DEFAULT_THEME_ID = "rayin-rpg"

THEME_ORDER = [
    "rayin-rpg",
    "moonlit-pack",
    "rune-dragon",
    "gruvbox-bar",
    "crimson-fang",
    "bloodmoon-drake",
    "sunlit-glade",
    "amber-studio",
    "skybound-duo",
]

BUILTIN_THEMES = {
    "moonlit-pack": {
        "id": "moonlit-pack",
        "name": "Moonlit Pack",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Lunar Tactical Cyber-HUD · cobalt & moonlight glow (4K)",
        "wallpaper": os.path.expanduser("~/Pictures/moonlit-pack-4k.png"),
        "bg_deep": "#090e1a",
        "bg_surface": "#0d1524",
        "bg_card": "#121d30",
        "bg_card_alt": "#18253d",
        "bg_hover": "#213354",
        "bg_muted": "#31466d",
        "text": "#e6eef8",
        "text_bright": "#f5e6d8",
        "subtext_hi": "#c5d4e8",
        "subtext": "#9bb0cc",
        "muted": "#7c92b3",
        "dim": "#627899",
        "accent": "#00e5ff",
        "accent_name": "Cyber Cyan",
        "accent_dark": "#0099cc",
        "secondary": "#f5e6d8",
        "tertiary": "#6cb6ff",
        "aqua": "#00f0ff",
        "green": "#6ee0a8",
        "blue": "#60a5fa",
        "red": "#ff4d6d",
        "niri_grad_from": "#00f0ff",
        "niri_grad_to": "#0088cc",
        "niri_inactive": "#004c5c88",
        "preview_colors": ["#051118", "#00e5ff", "#00f0ff", "#f5e6d8", "#ff4d6d"],
        "accent_presets": [
            ("Cyber Cyan", "#00e5ff"),
            ("Electric Aqua", "#00f0ff"),
            ("Lunar Ivory", "#f5e6d8"),
            ("Cobalt", "#3898ff"),
            ("Aurora", "#6ee0a8"),
            ("Crimson", "#ff4d6d"),
        ],
        "kitty": {
            "label": "Moonlit Pack (Cyber-HUD Edition)",
            "opacity": "0.88",
            "foreground": "#e6eef8",
            "background": "#051118",
            "selection_foreground": "#051118",
            "selection_background": "#00e5ff",
            "cursor": "#00f0ff",
            "cursor_text_color": "#051118",
            "url_color": "#00f0ff",
            "active_border_color": "#00f0ff",
            "inactive_border_color": "#004c5c",
            "bell_border_color": "#f5e6d8",
            "active_tab_foreground": "#051118",
            "active_tab_background": "#00e5ff",
            "inactive_tab_foreground": "#8ae8f2",
            "inactive_tab_background": "#081c26",
            "tab_bar_background": "#040d14",
            "palette": [
                "#0b1c26", "#f26d85", "#6ee0a8", "#f0d8c8",
                "#3898ff", "#9d8cff", "#00e5ff", "#c5d4e8",
                "#244757", "#ff859d", "#87ebb9", "#f5e6d8",
                "#6cb6ff", "#b8a9ff", "#00f0ff", "#e6eef8",
            ],
        },
    },
    "rune-dragon": {
        "id": "rune-dragon",
        "name": "Rune Dragon",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Eclipse Tactical Cyber-HUD · obsidian slate & flame rune",
        "wallpaper": os.path.expanduser("~/Pictures/Wallpapers/08-rune-dragon.png"),
        "bg_deep": "#0a0f18",
        "bg_surface": "#0e1522",
        "bg_card": "#141d2d",
        "bg_card_alt": "#1a2538",
        "bg_hover": "#233149",
        "bg_muted": "#364866",
        "text": "#e8eef7",
        "text_bright": "#fff0de",
        "subtext_hi": "#c8d4e5",
        "subtext": "#9eacc2",
        "muted": "#7d8ca6",
        "dim": "#61708a",
        "accent": "#ff7a29",
        "accent_name": "Flame Rune",
        "accent_dark": "#d9540f",
        "secondary": "#ffd7a8",
        "tertiary": "#7ea6db",
        "aqua": "#ff9e44",
        "green": "#6ee0a8",
        "blue": "#7ea6db",
        "red": "#ff5252",
        "niri_grad_from": "#ff7a29",
        "niri_grad_to": "#ffd7a8",
        "niri_inactive": "#2a364c88",
        "preview_colors": ["#0a0f18", "#ff7a29", "#ff9e44", "#ffd7a8", "#7ea6db"],
        "accent_presets": [
            ("Flame Rune", "#ff7a29"),
            ("Eclipse Gold", "#ffd7a8"),
            ("Solar Amber", "#ff9e44"),
            ("Moonlit Steel", "#7ea6db"),
            ("Ochre Glow", "#d7854b"),
            ("Crimson Ember", "#ff5252"),
        ],
        "kitty": {
            "label": "Rune Dragon (Obsidian Cyber-HUD Edition)",
            "opacity": "0.88",
            "foreground": "#e8eef7",
            "background": "#090e16",
            "selection_foreground": "#090e16",
            "selection_background": "#ff7a29",
            "cursor": "#ff9e44",
            "cursor_text_color": "#090e16",
            "url_color": "#ffd7a8",
            "active_border_color": "#ff7a29",
            "inactive_border_color": "#2a364c",
            "bell_border_color": "#ffd7a8",
            "active_tab_foreground": "#090e16",
            "active_tab_background": "#ff7a29",
            "inactive_tab_foreground": "#c8d4e5",
            "inactive_tab_background": "#0e1522",
            "tab_bar_background": "#070b12",
            "palette": [
                "#141d2d", "#ff5252", "#6ee0a8", "#ffd7a8",
                "#7ea6db", "#b388ff", "#ff9e44", "#c8d4e5",
                "#364866", "#ff7676", "#87ebb9", "#fff0de",
                "#9bc0ee", "#cbb0ff", "#ffb366", "#e8eef7",
            ],
        },
    },
    "gruvbox-bar": {
        "id": "gruvbox-bar",
        "name": "Gruvbox Amber",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Warm tavern amber & soft dark earth",
        "wallpaper": os.path.expanduser("~/Pictures/wintom-bar-16x10.png"),
        "bg_deep": "#1d2021",
        "bg_surface": "#202324",
        "bg_card": "#282828",
        "bg_card_alt": "#3c3836",
        "bg_hover": "#504945",
        "bg_muted": "#665c54",
        "text": "#ebdbb2",
        "text_bright": "#fbf1c7",
        "subtext_hi": "#d5c4a1",
        "subtext": "#bdae93",
        "muted": "#a89984",
        "dim": "#928374",
        "accent": "#fe8019",
        "accent_name": "Orange",
        "accent_dark": "#d65d0e",
        "secondary": "#fabd2f",
        "tertiary": "#d79921",
        "aqua": "#8ec07c",
        "green": "#b8bb26",
        "blue": "#83a598",
        "red": "#fb4934",
        "niri_grad_from": "#fe8019",
        "niri_grad_to": "#fabd2f",
        "niri_inactive": "#50494588",
        "preview_colors": ["#282828", "#fe8019", "#fabd2f", "#8ec07c", "#fb4934"],
        "accent_presets": [
            ("Orange", "#fe8019"),
            ("Yellow", "#fabd2f"),
            ("Aqua", "#8ec07c"),
            ("Blue", "#83a598"),
            ("Green", "#b8bb26"),
            ("Red", "#fb4934"),
        ],
        "kitty": {
            "label": "Kitty Gruvbox Material Dark (Soft Ricing)",
            "opacity": "0.88",
            "foreground": "#ddc7a1",
            "background": "#282828",
            "selection_foreground": "#282828",
            "selection_background": "#d8a657",
            "cursor": "#ddc7a1",
            "cursor_text_color": "#282828",
            "url_color": "#d8a657",
            "active_border_color": "#e78a4e",
            "inactive_border_color": "#5a524c",
            "bell_border_color": "#d8a657",
            "active_tab_foreground": "#1d2021",
            "active_tab_background": "#d8a657",
            "inactive_tab_foreground": "#d4be98",
            "inactive_tab_background": "#202324",
            "tab_bar_background": "#1d2021",
            "palette": [
                "#32302f", "#ea6962", "#a9b665", "#d8a657",
                "#7daea3", "#d3869b", "#89b482", "#d4be98",
                "#7c6f64", "#ea6962", "#a9b665", "#d8a657",
                "#7daea3", "#d3869b", "#89b482", "#ddc7a1",
            ],
        },
    },
    "crimson-fang": {
        "id": "crimson-fang",
        "name": "Crimson Fang",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Noir charcoal shadow, slate beam & crimson eye",
        "wallpaper": os.path.expanduser("~/Pictures/Wallpapers/03-crimson-fang.png"),
        "bg_deep": "#0c0e10",
        "bg_surface": "#121518",
        "bg_card": "#191d22",
        "bg_card_alt": "#22272e",
        "bg_hover": "#2d343d",
        "bg_muted": "#424c57",
        "text": "#e6eaee",
        "text_bright": "#f5f7fa",
        "subtext_hi": "#c6cfd6",
        "subtext": "#9ea9b3",
        "muted": "#7d8994",
        "dim": "#626e78",
        "accent": "#ef3b4a",
        "accent_name": "Crimson",
        "accent_dark": "#c92836",
        "secondary": "#88b8c4",
        "tertiary": "#c94c5a",
        "aqua": "#62b6cb",
        "green": "#7ca8a0",
        "blue": "#7ba3c4",
        "red": "#ff4d5a",
        "niri_grad_from": "#ef3b4a",
        "niri_grad_to": "#88b8c4",
        "niri_inactive": "#2d343d99",
        "preview_colors": ["#121518", "#ef3b4a", "#88b8c4", "#62b6cb", "#c94c5a"],
        "accent_presets": [
            ("Crimson", "#ef3b4a"),
            ("Slate Ice", "#88b8c4"),
            ("Teal Beam", "#62b6cb"),
            ("Rose Splatter", "#c94c5a"),
            ("Scarlet", "#ff4d5a"),
            ("Steel Blue", "#7ba3c4"),
        ],
        "kitty": {
            "label": "Crimson Fang (Noir Charcoal & Scarlet)",
            "opacity": "0.88",
            "foreground": "#e6eaee",
            "background": "#121518",
            "selection_foreground": "#0c0e10",
            "selection_background": "#ef3b4a",
            "cursor": "#ef3b4a",
            "cursor_text_color": "#0c0e10",
            "url_color": "#88b8c4",
            "active_border_color": "#ef3b4a",
            "inactive_border_color": "#424c57",
            "bell_border_color": "#88b8c4",
            "active_tab_foreground": "#0c0e10",
            "active_tab_background": "#ef3b4a",
            "inactive_tab_foreground": "#c6cfd6",
            "inactive_tab_background": "#121518",
            "tab_bar_background": "#0c0e10",
            "palette": [
                "#191d22", "#ef3b4a", "#7ca8a0", "#d9a97c",
                "#7ba3c4", "#c94c5a", "#62b6cb", "#c6cfd6",
                "#424c57", "#ff5c6a", "#92bdb5", "#ebbf94",
                "#94bad9", "#de6674", "#88b8c4", "#f5f7fa",
            ],
        },
    },
    "bloodmoon-drake": {
        "id": "bloodmoon-drake",
        "name": "Bloodmoon Drake",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Eclipse plum night, crimson moon & cyan wings",
        "wallpaper": os.path.expanduser("~/Pictures/Wallpapers/04-bloodmoon-drake.png"),
        "bg_deep": "#110c14",
        "bg_surface": "#18111d",
        "bg_card": "#221728",
        "bg_card_alt": "#2f1f38",
        "bg_hover": "#412b4d",
        "bg_muted": "#593e69",
        "text": "#f4e6f2",
        "text_bright": "#fff5ec",
        "subtext_hi": "#d9c2d9",
        "subtext": "#b89bb8",
        "muted": "#947696",
        "dim": "#755978",
        "accent": "#ff4778",
        "accent_name": "Bloodmoon",
        "accent_dark": "#d42654",
        "secondary": "#4ce0d2",
        "tertiary": "#ffb84d",
        "aqua": "#4ce0d2",
        "green": "#6ad4b8",
        "blue": "#9b8cff",
        "red": "#ff5468",
        "niri_grad_from": "#ff4778",
        "niri_grad_to": "#4ce0d2",
        "niri_inactive": "#412b4d99",
        "preview_colors": ["#18111d", "#ff4778", "#4ce0d2", "#ffb84d", "#6ad4b8"],
        "accent_presets": [
            ("Bloodmoon", "#ff4778"),
            ("Wing Cyan", "#4ce0d2"),
            ("Solar Horn", "#ffb84d"),
            ("Nebula Violet", "#9b8cff"),
            ("Crimson", "#ff5468"),
            ("Teal Mist", "#6ad4b8"),
        ],
        "kitty": {
            "label": "Bloodmoon Drake (Eclipse Plum & Wing Cyan)",
            "opacity": "0.88",
            "foreground": "#f4e6f2",
            "background": "#160f1b",
            "selection_foreground": "#110c14",
            "selection_background": "#ff4778",
            "cursor": "#4ce0d2",
            "cursor_text_color": "#110c14",
            "url_color": "#4ce0d2",
            "active_border_color": "#ff4778",
            "inactive_border_color": "#593e69",
            "bell_border_color": "#ffb84d",
            "active_tab_foreground": "#110c14",
            "active_tab_background": "#ff4778",
            "inactive_tab_foreground": "#d9c2d9",
            "inactive_tab_background": "#18111d",
            "tab_bar_background": "#110c14",
            "palette": [
                "#221728", "#ff5468", "#6ad4b8", "#ffb84d",
                "#9b8cff", "#ff4778", "#4ce0d2", "#d9c2d9",
                "#593e69", "#ff7585", "#86e6cc", "#ffd07a",
                "#b5a8ff", "#ff6e95", "#76ece0", "#fff5ec",
            ],
        },
    },
    "sunlit-glade": {
        "id": "sunlit-glade",
        "name": "Sunlit Glade",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Misty pine-teal forest & sunlit chartreuse canopy",
        "wallpaper": os.path.expanduser("~/Pictures/Wallpapers/05-sunlit-glade.png"),
        "bg_deep": "#10191e",
        "bg_surface": "#152128",
        "bg_card": "#1c2c34",
        "bg_card_alt": "#253942",
        "bg_hover": "#314b56",
        "bg_muted": "#456370",
        "text": "#e8f3ec",
        "text_bright": "#f4fbe4",
        "subtext_hi": "#c6ded2",
        "subtext": "#9bbab0",
        "muted": "#789990",
        "dim": "#5e7d76",
        "accent": "#b8e868",
        "accent_name": "Sunleaf",
        "accent_dark": "#8fc244",
        "secondary": "#6ec6d4",
        "tertiary": "#e6b55c",
        "aqua": "#62d0be",
        "green": "#9fe070",
        "blue": "#6cb0d4",
        "red": "#ef767a",
        "niri_grad_from": "#b8e868",
        "niri_grad_to": "#6ec6d4",
        "niri_inactive": "#314b5699",
        "preview_colors": ["#152128", "#b8e868", "#6ec6d4", "#e6b55c", "#62d0be"],
        "accent_presets": [
            ("Sunleaf", "#b8e868"),
            ("Forest Mist", "#6ec6d4"),
            ("Glade Mint", "#62d0be"),
            ("Meadow", "#9fe070"),
            ("Ear Amber", "#e6b55c"),
            ("Stream Blue", "#6cb0d4"),
        ],
        "kitty": {
            "label": "Sunlit Glade (Pine Teal & Sunleaf)",
            "opacity": "0.88",
            "foreground": "#e8f3ec",
            "background": "#131e24",
            "selection_foreground": "#10191e",
            "selection_background": "#b8e868",
            "cursor": "#b8e868",
            "cursor_text_color": "#10191e",
            "url_color": "#6ec6d4",
            "active_border_color": "#b8e868",
            "inactive_border_color": "#456370",
            "bell_border_color": "#e6b55c",
            "active_tab_foreground": "#10191e",
            "active_tab_background": "#b8e868",
            "inactive_tab_foreground": "#c6ded2",
            "inactive_tab_background": "#152128",
            "tab_bar_background": "#10191e",
            "palette": [
                "#1c2c34", "#ef767a", "#9fe070", "#e6b55c",
                "#6cb0d4", "#c59be6", "#62d0be", "#c6ded2",
                "#456370", "#f59396", "#b8e868", "#f2cb7e",
                "#88c7e6", "#d6b5f0", "#7ee3d2", "#f4fbe4",
            ],
        },
    },
    "amber-studio": {
        "id": "amber-studio",
        "name": "Amber Studio",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Studio marigold gold, royal indigo & auburn",
        "wallpaper": os.path.expanduser("~/Pictures/Wallpapers/06-amber-studio.png"),
        "bg_deep": "#111422",
        "bg_surface": "#171b2e",
        "bg_card": "#1f243b",
        "bg_card_alt": "#29304d",
        "bg_hover": "#374066",
        "bg_muted": "#4d5885",
        "text": "#eef0f9",
        "text_bright": "#fff8e8",
        "subtext_hi": "#cbd1e8",
        "subtext": "#a1aac9",
        "muted": "#7d88ab",
        "dim": "#626c8c",
        "accent": "#ffb830",
        "accent_name": "Marigold",
        "accent_dark": "#d99316",
        "secondary": "#5c85ff",
        "tertiary": "#e08262",
        "aqua": "#5cc8d4",
        "green": "#74cf8e",
        "blue": "#6e94ff",
        "red": "#f06575",
        "niri_grad_from": "#ffb830",
        "niri_grad_to": "#5c85ff",
        "niri_inactive": "#37406699",
        "preview_colors": ["#171b2e", "#ffb830", "#5c85ff", "#e08262", "#74cf8e"],
        "accent_presets": [
            ("Marigold", "#ffb830"),
            ("Hoodie Blue", "#5c85ff"),
            ("Auburn", "#e08262"),
            ("Royal Sky", "#6e94ff"),
            ("Teal Ink", "#5cc8d4"),
            ("Emerald", "#74cf8e"),
        ],
        "kitty": {
            "label": "Amber Studio (Marigold & Royal Indigo)",
            "opacity": "0.88",
            "foreground": "#eef0f9",
            "background": "#15192b",
            "selection_foreground": "#111422",
            "selection_background": "#ffb830",
            "cursor": "#ffb830",
            "cursor_text_color": "#111422",
            "url_color": "#5c85ff",
            "active_border_color": "#ffb830",
            "inactive_border_color": "#4d5885",
            "bell_border_color": "#e08262",
            "active_tab_foreground": "#111422",
            "active_tab_background": "#ffb830",
            "inactive_tab_foreground": "#cbd1e8",
            "inactive_tab_background": "#171b2e",
            "tab_bar_background": "#111422",
            "palette": [
                "#1f243b", "#f06575", "#74cf8e", "#ffb830",
                "#5c85ff", "#b08cff", "#5cc8d4", "#cbd1e8",
                "#4d5885", "#f58592", "#91dba6", "#ffcc66",
                "#7da0ff", "#c4a8ff", "#7fd7e0", "#fff8e8",
            ],
        },
    },
    "skybound-duo": {
        "id": "skybound-duo",
        "name": "Skybound Duo",
        "ui_style": "rpg",
        "bar_style": "golden-glass",
        "description": "Cerulean sky wings, canyon flame & crimson cloak",
        "wallpaper": os.path.expanduser("~/Pictures/Wallpapers/07-skybound-duo-8K.png"),
        "bg_deep": "#111520",
        "bg_surface": "#171d2b",
        "bg_card": "#1f2738",
        "bg_card_alt": "#2a344a",
        "bg_hover": "#384561",
        "bg_muted": "#4f5f82",
        "text": "#ebf1f8",
        "text_bright": "#fff6ed",
        "subtext_hi": "#cad6e8",
        "subtext": "#9eb0cc",
        "muted": "#7c8fab",
        "dim": "#60718c",
        "accent": "#4ca6ff",
        "accent_name": "Skywing",
        "accent_dark": "#2680db",
        "secondary": "#f2a649",
        "tertiary": "#e85d63",
        "aqua": "#5ad4c8",
        "green": "#75d98e",
        "blue": "#6fb8ff",
        "red": "#f05a65",
        "niri_grad_from": "#4ca6ff",
        "niri_grad_to": "#f2a649",
        "niri_inactive": "#38456199",
        "preview_colors": ["#171d2b", "#4ca6ff", "#f2a649", "#e85d63", "#75d98e"],
        "accent_presets": [
            ("Skywing", "#4ca6ff"),
            ("Wing Gold", "#f2a649"),
            ("Cloak Red", "#e85d63"),
            ("Aero Cyan", "#5ad4c8"),
            ("Slime Green", "#75d98e"),
            ("Cerulean", "#6fb8ff"),
        ],
        "widget_palette": {
            "aqua": "#86a8c4",
            "secondary": "#cfa068",
            "tertiary": "#c47276",
            "accent": "#7e9cc0",
            "green": "#82ad98",
            "blue": "#8fb2cd",
            "red": "#cc7479",
        },
        "kitty": {
            "label": "Skybound Duo (Cerulean Wings & Canyon Flame)",
            "opacity": "0.88",
            "foreground": "#ebf1f8",
            "background": "#151b29",
            "selection_foreground": "#111520",
            "selection_background": "#4ca6ff",
            "cursor": "#f2a649",
            "cursor_text_color": "#111520",
            "url_color": "#5ad4c8",
            "active_border_color": "#4ca6ff",
            "inactive_border_color": "#4f5f82",
            "bell_border_color": "#f2a649",
            "active_tab_foreground": "#111520",
            "active_tab_background": "#4ca6ff",
            "inactive_tab_foreground": "#cad6e8",
            "inactive_tab_background": "#171d2b",
            "tab_bar_background": "#111520",
            "palette": [
                "#1f2738", "#e85d63", "#75d98e", "#f2a649",
                "#4ca6ff", "#a98cff", "#5ad4c8", "#cad6e8",
                "#4f5f82", "#f2797e", "#91e3a5", "#f7bd72",
                "#6fb8ff", "#bea8ff", "#7be0d6", "#fff6ed",
            ],
        },
    },
}

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def hex_to_rgb_tuple(hx):
    h = hx.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def hex_to_rgb_float(hx):
    r, g, b = hex_to_rgb_tuple(hx)
    return r / 255.0, g / 255.0, b / 255.0


def hex_to_rgb_css(hx):
    r, g, b = hex_to_rgb_tuple(hx)
    return f"{r}, {g}, {b}"


def _atomic_write(path, content):
    real = os.path.realpath(os.path.expanduser(path))
    parent = os.path.dirname(real)
    os.makedirs(parent, exist_ok=True)
    tmp = real + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write(content)
    os.replace(tmp, real)


_SETTINGS_CACHE = (0.0, None, {})  # (last_stat_ts, mtime_ns, data)
_THEME_CACHE = (0.0, None, None, None)  # (last_stat_ts, settings_mtime_ns, active_cache_mtime_ns, dict)
_ALL_THEMES_CACHE = None


def invalidate_cache():
    """Clear in-memory settings and active theme caches after theme/settings mutations."""
    global _SETTINGS_CACHE, _THEME_CACHE, _ALL_THEMES_CACHE
    _SETTINGS_CACHE = (0.0, None, {})
    _THEME_CACHE = (0.0, None, None, None)
    _ALL_THEMES_CACHE = None


def _file_mtime_ns(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return None


def _read_settings_raw():
    global _SETTINGS_CACHE
    now = time.monotonic()
    last_ts, cached_mtime, cached_data = _SETTINGS_CACHE
    if now - last_ts < 0.5 and cached_mtime is not None:
        return cached_data

    mtime = _file_mtime_ns(SETTINGS_FILE)
    if mtime is not None and mtime == cached_mtime:
        _SETTINGS_CACHE = (now, mtime, cached_data)
        return cached_data

    if mtime is not None:
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict):
                _SETTINGS_CACHE = (now, mtime, data)
                return data
        except (OSError, json.JSONDecodeError):
            pass
    _SETTINGS_CACHE = (now, mtime, {})
    return {}


def _merge_theme(base, override):
    out = copy.deepcopy(base)
    if not isinstance(override, dict):
        return out
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge_theme(out[k], v)
        else:
            out[k] = v
    return out


def _load_all_themes_map():
    themes = {k: copy.deepcopy(v) for k, v in BUILTIN_THEMES.items()}
    for _theme in themes.values():
        if not _theme.get("ui_style"):
            _theme["ui_style"] = "rpg"
        if not _theme.get("bar_style"):
            _theme["bar_style"] = "golden-glass"
    if os.path.isdir(THEMES_DIR):
        for path in sorted(glob.glob(os.path.join(THEMES_DIR, "*.json"))):
            try:
                with open(path, "r", encoding="utf-8") as fh:
                    raw = json.load(fh)
                if not isinstance(raw, dict):
                    continue
                tid = str(raw.get("id") or os.path.splitext(os.path.basename(path))[0]).strip()
                if not tid:
                    continue
                base = themes.get(tid, BUILTIN_THEMES["gruvbox-bar"])
                merged = _merge_theme(base, raw)
                merged["id"] = tid
                if not merged.get("ui_style"):
                    merged["ui_style"] = "rpg"
                if not merged.get("bar_style"):
                    merged["bar_style"] = "golden-glass"
                if not merged.get("name"):
                    merged["name"] = tid.replace("-", " ").title()
                themes[tid] = merged
            except (OSError, json.JSONDecodeError):
                continue
    return themes


def list_themes():
    themes_map = _load_all_themes_map()
    ordered = []
    seen = set()
    for tid in THEME_ORDER:
        if tid in themes_map:
            ordered.append(themes_map[tid])
            seen.add(tid)
    for tid in sorted(themes_map.keys()):
        if tid not in seen:
            ordered.append(themes_map[tid])
    return ordered


def get_active_theme_id():
    app = _read_settings_raw().get("appearance", {})
    tid = app.get("theme", DEFAULT_THEME_ID)
    themes_map = _load_all_themes_map()
    if tid in themes_map:
        return tid
    return DEFAULT_THEME_ID if DEFAULT_THEME_ID in themes_map else "gruvbox-bar"


def _load_active_theme_cached():
    global _THEME_CACHE
    now = time.monotonic()
    last_ts, cached_s_mtime, cached_a_mtime, cached_theme = _THEME_CACHE
    if cached_theme is not None and (now - last_ts) < 0.5:
        return cached_theme

    s_mtime = _file_mtime_ns(SETTINGS_FILE)
    a_mtime = _file_mtime_ns(ACTIVE_THEME_CACHE)
    if (
        cached_theme is not None
        and s_mtime == cached_s_mtime
        and a_mtime == cached_a_mtime
    ):
        _THEME_CACHE = (now, s_mtime, a_mtime, cached_theme)
        return cached_theme

    app = _read_settings_raw().get("appearance", {})
    target_id = app.get("theme", DEFAULT_THEME_ID)
    theme = None
    if a_mtime is not None:
        try:
            with open(ACTIVE_THEME_CACHE, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            if (
                isinstance(cached, dict)
                and cached.get("id") == target_id
                and "bar_style" in cached
                and "ui_style" in cached
                and "bg_deep" in cached
            ):
                theme = cached
        except (OSError, json.JSONDecodeError):
            pass
    if theme is None:
        themes_map = _load_all_themes_map()
        theme = copy.deepcopy(
            themes_map.get(target_id, themes_map.get(DEFAULT_THEME_ID, themes_map["gruvbox-bar"]))
        )
    custom_accent = app.get("accent", "")
    if isinstance(custom_accent, str) and _HEX_RE.match(custom_accent):
        theme = dict(theme)
        theme["accent"] = custom_accent
        if app.get("accent_name"):
            theme["accent_name"] = app["accent_name"]
    _THEME_CACHE = (now, s_mtime, a_mtime, theme)
    return theme


def get_theme_fast():
    """Return read-only mtime-cached active theme dict with zero disk I/O within 0.5s window."""
    return _load_active_theme_cached()


def get_theme(theme_id=None):
    if theme_id is None:
        return dict(_load_active_theme_cached())

    themes_map = _load_all_themes_map()
    return copy.deepcopy(
        themes_map.get(theme_id, themes_map.get(DEFAULT_THEME_ID, themes_map["gruvbox-bar"]))
    )


def get_accent_presets(theme_id=None):
    theme = get_theme(theme_id)
    presets = theme.get("accent_presets") or BUILTIN_THEMES["gruvbox-bar"]["accent_presets"]
    return [(str(name), str(hx)) for name, hx in presets]


_CSS_TOKEN_RE = re.compile(
    r"#[0-9a-fA-F]{6}\b"
    r"|rgba\(\s*\d{1,3}\s*,\s*\d{1,3}\s*,\s*\d{1,3}\s*,",
    re.IGNORECASE,
)


def apply_css_theme(css, theme=None):
    """Map canonical Gruvbox hex & rgba tokens in GTK CSS to the active theme in a single pass."""
    is_bytes = isinstance(css, (bytes, bytearray))
    text = css.decode("utf-8") if is_bytes else str(css)
    t = theme or get_theme()

    hex_map = {
        "#fe8019": t["accent"],
        "#d65d0e": t["accent_dark"],
        "#fabd2f": t["secondary"],
        "#d8a657": t["secondary"],
        "#d79921": t["tertiary"],
        "#8ec07c": t["aqua"],
        "#89b482": t["aqua"],
        "#b8bb26": t["green"],
        "#a9b665": t["green"],
        "#83a598": t["blue"],
        "#7ebae4": t["blue"],
        "#7daea3": t["blue"],
        "#fb4934": t["red"],
        "#ea6962": t["red"],
        "#ebdbb2": t["text"],
        "#ddc7a1": t["text"],
        "#e6edf3": t["text"],
        "#fbf1c7": t["text_bright"],
        "#d5c4a1": t["subtext_hi"],
        "#bdae93": t["subtext"],
        "#a89984": t["muted"],
        "#928374": t["dim"],
        "#7c6f64": t["dim"],
        "#665c54": t["bg_muted"],
        "#504945": t["bg_hover"],
        "#3c3836": t["bg_card_alt"],
        "#32302f": t["bg_card_alt"],
        "#282828": t["bg_card"],
        "#1c1e2b": t["bg_card"],
        "#1c1e29": t["bg_card"],
        "#202324": t["bg_surface"],
        "#1d2021": t["bg_deep"],
        "#111218": t["bg_deep"],
    }

    rgba_map = {
        (254, 128, 25): hex_to_rgb_css(t["accent"]),
        (203, 166, 247): hex_to_rgb_css(t["accent"]),
        (250, 189, 47): hex_to_rgb_css(t["secondary"]),
        (215, 153, 33): hex_to_rgb_css(t["tertiary"]),
        (142, 192, 124): hex_to_rgb_css(t["aqua"]),
        (184, 187, 38): hex_to_rgb_css(t["green"]),
        (131, 165, 152): hex_to_rgb_css(t["blue"]),
        (126, 186, 228): hex_to_rgb_css(t["blue"]),
        (251, 73, 52): hex_to_rgb_css(t["red"]),
        (235, 219, 178): hex_to_rgb_css(t["text"]),
        (189, 174, 147): hex_to_rgb_css(t["subtext"]),
        (102, 92, 84): hex_to_rgb_css(t["bg_muted"]),
        (80, 73, 69): hex_to_rgb_css(t["bg_hover"]),
        (60, 56, 54): hex_to_rgb_css(t["bg_card_alt"]),
        (40, 40, 40): hex_to_rgb_css(t["bg_card"]),
        (32, 35, 36): hex_to_rgb_css(t["bg_surface"]),
        (29, 32, 33): hex_to_rgb_css(t["bg_deep"]),
        (20, 22, 23): hex_to_rgb_css(t["bg_deep"]),
        (21, 22, 30): hex_to_rgb_css(t["bg_deep"]),
    }

    def _replace(match):
        tok = match.group(0)
        if tok.startswith("#"):
            return hex_map.get(tok.lower(), tok)
        nums = tuple(int(x) for x in re.findall(r"\d{1,3}", tok)[:3])
        if nums in rgba_map:
            return f"rgba({rgba_map[nums]},"
        return tok

    out = _CSS_TOKEN_RE.sub(_replace, text)
    if t.get("ui_style") == "cyber-hud":
        out = out + "\n" + _render_cyber_hud_gtk_css(t)
    elif t.get("ui_style") == "vector-hud":
        out = out + "\n" + _render_vector_hud_gtk_css(t)
    else:
        out = out + "\n" + _render_rpg_hud_gtk_css(t)
        out = out + "\n" + _render_rpg_launcher_search_css(t)
    if t.get("bar_style") == "golden-glass" and t.get("ui_style") not in ("cyber-hud", "vector-hud"):
        out = out + "\n" + _render_golden_glass_popup_css(t)
    if t.get("id") == "skybound-duo" and t.get("widget_palette"):
        out = out + "\n" + _render_skybound_widget_palette_css(t)
    widgets_cfg = _read_settings_raw().get("widgets", {})
    if isinstance(widgets_cfg, dict) and widgets_cfg.get("style") == "cloud-glass":
        out = out + "\n" + _render_sky_glass_widget_css(t)
    return out.encode("utf-8") if is_bytes else out


def _render_rpg_hud_gtk_css(t):
    """Bespoke Rayin RPG "Gilded Tome" parchment/indigo widget theme (Cinzel + JetBrainsMono, scoped to ui_style=rpg)."""
    deep = hex_to_rgb_css(t["bg_deep"])
    surf = hex_to_rgb_css(t["bg_surface"])
    card = hex_to_rgb_css(t["bg_card"])
    card_alt = hex_to_rgb_css(t["bg_card_alt"])
    acc = hex_to_rgb_css(t["accent"])
    acc_dk = hex_to_rgb_css(t["accent_dark"])
    sec = hex_to_rgb_css(t["secondary"])
    ter = hex_to_rgb_css(t["tertiary"])
    sub = hex_to_rgb_css(t["subtext"])
    red = hex_to_rgb_css(t["red"])
    wop = max(0.40, min(0.62, _widget_opacity() + 0.08))
    return f"""
/* === RONAN SHELL RAYIN RPG · GILDED TOME WIDGET THEME === */
.w-clock-card {{
  background-color: rgba(18, 14, 11, {wop:.2f});
  background-image: linear-gradient(180deg, rgba(110, 75, 29, 0.22) 0%, rgba(34, 25, 16, 0.12) 46%, rgba(8, 7, 6, 0.38) 100%);
  border: 1.5px solid rgba({acc}, 0.62);
  border-top: 2px solid rgba({ter}, 0.78);
  border-left: 4px solid rgba({acc}, 0.90);
  border-bottom: 2px solid rgba({sec}, 0.68);
  border-radius: 3px;
  box-shadow: inset 0 0 0 1px rgba(8, 7, 6, 0.55), inset 0 1px 0 rgba({ter}, 0.18), inset 0 -1px 0 rgba({acc_dk}, 0.35);
  padding: 14px 16px;
}}
.w-glass-card {{
  background-color: rgba(18, 14, 11, {wop:.2f});
  background-image: linear-gradient(180deg, rgba(110, 75, 29, 0.18) 0%, rgba(34, 25, 16, 0.10) 48%, rgba(8, 7, 6, 0.34) 100%);
  border: 1.5px solid rgba({acc}, 0.48);
  border-top: 2px solid rgba({acc}, 0.72);
  border-bottom: 2px solid rgba({sec}, 0.58);
  border-radius: 3px;
  box-shadow: inset 0 0 0 1px rgba(8, 7, 6, 0.48), inset 0 1px 0 rgba({ter}, 0.13), inset 0 -1px 0 rgba({acc_dk}, 0.24);
  padding: 12px 15px;
  transition: background-color 180ms ease, border-color 180ms ease;
}}
.w-action-bar {{
  padding: 8px 10px;
}}
.w-media-card {{
  background-color: rgba(18, 14, 11, {wop:.2f});
  background-image: linear-gradient(180deg, rgba(110, 75, 29, 0.20) 0%, rgba(34, 25, 16, 0.12) 45%, rgba(8, 7, 6, 0.38) 100%);
  border-top: 2px solid rgba({ter}, 0.62);
  padding: 12px 14px;
}}
.w-weather-card {{
  border-left: 3px solid rgba({acc}, 0.78);
  padding: 10px 14px;
}}
.w-holiday-card {{
  border-left: 3px solid rgba({sec}, 0.82);
  padding: 10px 14px;
}}
.w-time {{
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 40px;
  font-weight: 700;
  color: {t["tertiary"]};
  letter-spacing: 2px;
  text-shadow: 0 2px 0 rgba({deep}, 0.95);
}}
.w-date {{
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 10.5px;
  font-weight: 700;
  color: {t["accent"]};
  letter-spacing: 1.6px;
  margin-top: 1px;
}}
.w-greet {{
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 11px;
  font-weight: 600;
  color: {t["text_bright"]};
  letter-spacing: 0.5px;
}}
.w-arch-line {{
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 9.5px;
  font-weight: 600;
  color: {t["secondary"]};
  letter-spacing: 0.5px;
  border-top: 1px solid rgba({acc}, 0.28);
  padding-top: 4px;
  margin-top: 3px;
}}
.w-card-hdr {{
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 10px;
  font-weight: 700;
  color: {t["accent"]};
  letter-spacing: 1.8px;
  border-bottom: 1px solid rgba({acc}, 0.36);
  padding-bottom: 4px;
  margin-bottom: 2px;
  text-shadow: 0 1px 0 rgba({deep}, 0.92);
}}
.w-sub {{
  color: {t["subtext"]};
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 10px;
}}
.w-val {{
  color: {t["text_bright"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.2px;
}}
.w-cal-dow {{
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  color: {t["secondary"]};
  font-size: 8.5px;
  font-weight: 700;
  letter-spacing: 0.8px;
}}
.w-cal-day {{
  color: {t["subtext_hi"]};
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 10px;
  padding: 2px 0;
}}
.w-cal-today {{
  background-color: {t["accent"]};
  background-image: linear-gradient(180deg, {t["tertiary"]} 0%, {t["accent"]} 100%);
  color: {t["bg_deep"]};
  border: 1px solid {t["tertiary"]};
  border-radius: 3px;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 9.5px;
  font-weight: 700;
  padding: 2px 0;
  box-shadow: inset 0 0 0 1px rgba({deep}, 0.25);
}}
.w-disk-bar trough,
.w-media-bar trough {{
  background-color: rgba({deep}, 0.92);
  background-image: none;
  border: 1px solid rgba({acc_dk}, 0.60);
  border-radius: 2px;
  box-shadow: inset 0 1px 2px rgba({deep}, 0.95);
}}
.w-disk-bar trough {{ min-height: 9px; }}
.w-media-bar trough {{ min-height: 6px; }}
.w-disk-bar progress,
.w-media-bar progress {{
  background-color: {t["secondary"]};
  background-image: linear-gradient(90deg, {t["secondary"]} 0%, {t["accent"]} 55%, {t["tertiary"]} 100%);
  border: 1px solid rgba({ter}, 0.32);
  border-radius: 1px;
  box-shadow: inset 0 1px 0 rgba({ter}, 0.35);
}}
.w-disk-bar progress {{ min-height: 7px; }}
.w-media-bar progress {{ min-height: 4px; }}
.w-ctr-pill {{
  background-color: rgba({deep}, 0.80);
  background-image: linear-gradient(180deg, rgba({card_alt}, 0.55) 0%, rgba({deep}, 0.55) 100%);
  border: 1px solid rgba({sec}, 0.45);
  border-top-color: rgba({acc}, 0.52);
  border-radius: 3px;
  color: {t["subtext"]};
  padding: 2px 8px;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 8.5px;
  font-weight: 700;
  letter-spacing: 0.4px;
}}
.w-ctr-pill.up {{
  background-color: rgba({acc}, 0.18);
  border-color: rgba({acc}, 0.66);
  border-top-color: rgba({ter}, 0.78);
  color: {t["tertiary"]};
}}
.w-media-btn {{
  background-color: rgba({deep}, 0.85);
  background-image: linear-gradient(180deg, rgba({card_alt}, 0.70) 0%, rgba({deep}, 0.80) 100%);
  border: 1px solid rgba({acc}, 0.50);
  border-top-color: rgba({ter}, 0.72);
  border-bottom-color: rgba({acc_dk}, 0.85);
  border-radius: 99px;
  min-width: 25px;
  min-height: 25px;
  padding: 0;
  color: {t["tertiary"]};
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 11px;
  box-shadow: inset 0 0 0 1px rgba({deep}, 0.80), inset 0 1px 0 rgba({ter}, 0.20);
  transition: background-color 160ms ease, color 160ms ease, border-color 160ms ease;
}}
.w-media-btn:hover {{
  background-color: {t["accent"]};
  background-image: linear-gradient(180deg, {t["tertiary"]} 0%, {t["accent"]} 100%);
  border-color: {t["tertiary"]};
  color: {t["bg_deep"]};
}}
.w-media-btn:active {{
  background-color: {t["secondary"]};
  background-image: none;
  border-color: {t["secondary"]};
  color: {t["bg_deep"]};
}}
.w-action-btn {{
  background-color: rgba({deep}, 0.82);
  background-image: linear-gradient(180deg, rgba({card_alt}, 0.60) 0%, rgba({deep}, 0.72) 100%);
  border: 1px solid rgba({acc}, 0.42);
  border-top-color: rgba({ter}, 0.62);
  border-bottom-color: rgba({acc_dk}, 0.76);
  border-radius: 4px;
  min-height: 30px;
  padding: 5px 4px;
  color: {t["tertiary"]};
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 12px;
  font-weight: 700;
  box-shadow: inset 0 1px 0 rgba({ter}, 0.10), inset 0 -1px 0 rgba({deep}, 0.70);
  transition: background-color 160ms ease, color 160ms ease, border-color 160ms ease;
}}
.w-action-btn:hover {{
  background-color: rgba({acc}, 0.24);
  background-image: linear-gradient(180deg, rgba({acc}, 0.22) 0%, rgba({sec}, 0.16) 100%);
  border-color: {t["tertiary"]};
  color: {t["text_bright"]};
}}
.w-action-btn:active {{
  background-color: {t["secondary"]};
  background-image: none;
  border-color: {t["secondary"]};
  color: {t["bg_deep"]};
}}
.w-dnd-btn {{
  border-left-color: rgba({red}, 0.72);
}}
.w-track {{
  color: {t["text_bright"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.4px;
}}
.w-artist {{
  color: {t["secondary"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 9.5px;
  letter-spacing: 0.5px;
}}
.w-lyrics-box {{
  background-color: rgba({card_alt}, 0.22);
  border: 1px solid rgba({acc}, 0.18);
  border-top: 1px solid rgba({acc}, 0.36);
  border-radius: 3px;
  padding: 6px 8px 4px 8px;
  margin-top: 3px;
}}
.w-lyric-dim {{
  color: rgba({sub}, 0.58);
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 9.5px;
}}
.w-lyric-cur {{
  color: {t["tertiary"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.3px;
}}
.w-lyric-meta {{
  color: rgba({sec}, 0.90);
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 8px;
  font-weight: 700;
  letter-spacing: 0.5px;
}}
.w-lyric-meta.est {{
  color: {t["accent"]};
}}
.w-mini-btn {{
  min-width: 22px;
  min-height: 20px;
  padding: 0 5px;
  border-radius: 99px;
  background-color: rgba({deep}, 0.82);
  border: 1px solid rgba({acc}, 0.42);
  color: {t["accent"]};
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 10px;
}}
.w-mini-btn:hover {{
  background-color: rgba({acc}, 0.24);
  border-color: {t["tertiary"]};
  color: {t["text_bright"]};
}}
.w-player-pill {{
  background-color: rgba({deep}, 0.74);
  color: {t["subtext"]};
  border: 1px solid rgba({sec}, 0.40);
  border-radius: 3px;
  padding: 1px 8px;
  min-height: 20px;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 8.5px;
  font-weight: 700;
  letter-spacing: 0.5px;
}}
.w-player-pill:hover {{
  background-color: rgba({acc}, 0.16);
  border-color: {t["accent"]};
  color: {t["text_bright"]};
}}
.w-player-pill.active {{
  background-color: {t["accent"]};
  background-image: linear-gradient(180deg, {t["tertiary"]} 0%, {t["accent"]} 100%);
  border-color: {t["tertiary"]};
  color: {t["bg_deep"]};
}}
.w-player-pill.pinned {{
  background-color: rgba({sec}, 0.34);
  border-color: {t["secondary"]};
  color: {t["tertiary"]};
}}
.w-proc-row {{
  color: {t["text"]};
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 10px;
}}
.w-weather-ico {{
  background-color: rgba({deep}, 0.82);
  background-image: linear-gradient(180deg, rgba({card_alt}, 0.50) 0%, rgba({deep}, 0.72) 100%);
  color: {t["tertiary"]};
  border: 1px solid rgba({acc}, 0.58);
  border-top-color: rgba({ter}, 0.78);
  border-radius: 99px;
  min-width: 28px;
  min-height: 28px;
  padding: 3px;
  font-family: "JetBrainsMono Nerd Font", "Cinzel", serif;
  font-size: 15px;
}}
.w-holiday-sub {{
  color: {t["accent"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 9px;
  font-weight: 700;
  letter-spacing: 0.6px;
}}

/* === RAYIN RPG · LAUNCHER, SUBMENU & POPUP OVERRIDES === */
window#ronan-launcher .launcher-top-card,
window#ronan-launcher .launcher-col,
window#ronan-launcher .launcher-search-card,
window#kali-launcher .launcher-top-card,
window#kali-launcher .launcher-col,
window#kali-launcher .launcher-search-card,
window#ronan-db-launcher .launcher-panel,
window#ronan-bsd-launcher .launcher-panel,
window#ronan-nix-launcher .nix-panel,
.wifi-popup,
.bt-popup {{
  background-color: rgba(22, 18, 14, 0.94);
  background-image: linear-gradient(
    180deg,
    rgba(245, 191, 86, 0.06) 0%,
    rgba(22, 18, 14, 0.0) 26%,
    rgba(0, 0, 0, 0.16) 100%
  );
  color: #f3efe2;
  border: 1.5px solid rgba(182, 128, 100, 0.42);
  border-top: 2px solid rgba(245, 191, 86, 0.62);
  border-radius: 10px;
  box-shadow:
    0 16px 36px rgba(0, 0, 0, 0.56),
    inset 0 1px 0 rgba(243, 239, 226, 0.07);
}}
window#ronan-db-launcher .launcher-col,
window#ronan-bsd-launcher .launcher-col {{
  background-color: transparent;
  background-image: none;
  border: none;
  border-right: 1px solid rgba(182, 128, 100, 0.24);
  border-radius: 0;
  box-shadow: none;
}}
window#ronan-launcher .launcher-search-card entry,
window#kali-launcher .launcher-search-card entry,
window#ronan-db-launcher entry,
window#ronan-bsd-launcher entry,
window#ronan-nix-launcher entry {{
  background-color: rgba(36, 29, 22, 0.88);
  color: #f3efe2;
  border: 1px solid rgba(245, 191, 86, 0.44);
  border-radius: 8px;
  caret-color: #f5bf56;
}}
.launcher-heading,
.nix-title,
.kali-title {{
  color: #f5bf56;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 12px;
  font-weight: 700;
  letter-spacing: 0.5px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.72);
}}
.launcher-row,
.nix-row {{
  color: #f3efe2;
  border: 1px solid transparent;
  border-radius: 8px;
  font-family: "Adwaita Sans", "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  text-shadow: none;
}}
.launcher-row:hover,
.launcher-row:selected,
.launcher-row.active,
.launcher-row.selected,
.nix-row:hover,
.nix-row:selected,
.nix-row.active {{
  background-color: rgba(245, 191, 86, 0.14);
  border-color: rgba(245, 191, 86, 0.42);
  color: #fff6de;
}}

/* === RAYIN RPG · QUICK SETTINGS OVERRIDES === */
window#ronan-quick-settings .qs-popup {{
  background-color: rgba(22, 18, 14, 0.94);
  background-image: linear-gradient(
    180deg,
    rgba({acc}, 0.08) 0%,
    rgba(22, 18, 14, 0.0) 24%,
    rgba(0, 0, 0, 0.22) 100%
  );
  color: {t["text"]};
  border: 1.5px solid rgba({sec}, 0.46);
  border-top: 2px solid rgba({acc}, 0.72);
  border-radius: 12px;
  box-shadow:
    0 20px 44px rgba(0, 0, 0, 0.62),
    inset 0 1px 0 rgba(243, 239, 226, 0.09),
    inset 0 0 0 1px rgba({sec}, 0.16);
  padding: 15px 17px 17px 17px;
}}
window#ronan-quick-settings .android-clock {{
  color: {t["accent"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 0.4px;
}}
window#ronan-quick-settings .android-date {{
  color: {t["subtext"]};
  font-size: 11px;
  font-weight: 500;
}}
window#ronan-quick-settings .battery-pill {{
  background-color: rgba(36, 29, 22, 0.90);
  color: {t["green"]};
  border: 1px solid rgba({sec}, 0.38);
  border-radius: 7px;
  padding: 3px 9px;
}}
window#ronan-quick-settings .circle-btn,
window#ronan-quick-settings .media-mini-btn,
window#ronan-quick-settings .qs-pill-btn,
window#ronan-quick-settings .qs-pager-btn {{
  background-color: rgba(36, 29, 22, 0.88);
  color: {t["text"]};
  border: 1px solid rgba({sec}, 0.36);
  border-radius: 8px;
  box-shadow: inset 0 1px 0 rgba(243, 239, 226, 0.06);
}}
window#ronan-quick-settings .circle-btn:hover,
window#ronan-quick-settings .media-mini-btn:hover,
window#ronan-quick-settings .qs-pill-btn:hover,
window#ronan-quick-settings .qs-pager-btn:hover {{
  background-color: rgba({acc}, 0.18);
  border-color: rgba({acc}, 0.65);
  color: {t["accent"]};
}}
window#ronan-quick-settings .circle-btn.danger:hover {{
  background-color: rgba({red}, 0.22);
  border-color: rgba({red}, 0.72);
  color: {t["red"]};
}}
window#ronan-quick-settings .qs-profile-card,
window#ronan-quick-settings .qs-sliders-card,
window#ronan-quick-settings .mixer-card,
window#ronan-quick-settings .media-mini-card,
window#ronan-quick-settings .notif-card {{
  background-color: rgba(36, 29, 22, 0.88);
  background-image: linear-gradient(180deg, rgba({acc}, 0.04) 0%, transparent 45%);
  border: 1px solid rgba({sec}, 0.32);
  border-top-color: rgba({acc}, 0.38);
  border-radius: 10px;
  box-shadow: inset 0 1px 0 rgba(243, 239, 226, 0.06);
}}
window#ronan-quick-settings .qs-title,
window#ronan-quick-settings .mixer-title,
window#ronan-quick-settings .mixer-app-name,
window#ronan-quick-settings .notif-summary {{
  color: {t["text"]};
  font-family: "Adwaita Sans", "JetBrainsMono Nerd Font", sans-serif;
}}
window#ronan-quick-settings .qs-subtitle,
window#ronan-quick-settings .mixer-app-sub,
window#ronan-quick-settings .notif-body {{
  color: {t["subtext"]};
}}
window#ronan-quick-settings .qs-section {{
  color: {t["accent"]};
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.9px;
}}
window#ronan-quick-settings .notif-badge {{
  background-color: rgba({acc}, 0.18);
  color: {t["accent"]};
  border: 1px solid rgba({acc}, 0.42);
  border-radius: 6px;
}}
window#ronan-quick-settings .notif-app {{
  color: {t["accent"]};
  font-weight: 700;
}}
window#ronan-quick-settings scale.android-slider trough {{
  background-color: rgba(14, 11, 8, 0.90);
  border: 1px solid rgba({sec}, 0.34);
  border-radius: 8px;
  min-height: 22px;
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.65);
}}
window#ronan-quick-settings scale.android-slider highlight {{
  background: linear-gradient(90deg, rgba({sec}, 0.95), rgba({acc}, 0.96), rgba({ter}, 0.98));
  border-radius: 7px;
  min-height: 22px;
}}
window#ronan-quick-settings scale.android-slider slider {{
  background-color: #fff6de;
  border: 2.5px solid {t["accent"]};
  border-radius: 6px;
  min-width: 15px;
  min-height: 18px;
  box-shadow: 0 0 8px rgba({acc}, 0.38);
}}
window#ronan-quick-settings scale.android-slider.boosted highlight {{
  background: linear-gradient(90deg, rgba({acc}, 0.96), rgba({red}, 0.96));
}}
window#ronan-quick-settings .qs-tile {{
  color: {t["text"]};
  background-color: rgba(36, 29, 22, 0.86);
  border: 1px solid rgba({sec}, 0.32);
  border-radius: 9px;
  padding: 9px 11px;
  box-shadow: inset 0 1px 0 rgba(243, 239, 226, 0.05);
}}
window#ronan-quick-settings .qs-tile:hover {{
  background-color: rgba(52, 41, 30, 0.94);
  border-color: rgba({acc}, 0.48);
}}
window#ronan-quick-settings .qs-tile:checked,
window#ronan-quick-settings .qs-tile.tile-active {{
  background-color: {t["accent"]};
  background-image: linear-gradient(135deg, rgba({ter}, 0.30), rgba({sec}, 0.20));
  color: #1a140d;
  border: 1px solid rgba({ter}, 0.82);
  box-shadow:
    inset 0 1px 0 rgba(255, 248, 225, 0.45),
    0 2px 10px rgba({acc}, 0.22);
}}
window#ronan-quick-settings .qs-tile:checked .tile-icon-wrap,
window#ronan-quick-settings .qs-tile.tile-active .tile-icon-wrap {{
  background-color: rgba(26, 20, 13, 0.14);
  border-radius: 7px;
}}
window#ronan-quick-settings .tile-icon-wrap {{
  background-color: rgba(243, 239, 226, 0.08);
  border-radius: 7px;
}}
window#ronan-quick-settings .qs-page-dot {{
  color: rgba({sec}, 0.42);
}}
window#ronan-quick-settings .qs-page-dot.active {{
  color: {t["accent"]};
}}
window#ronan-quick-settings .warn-card {{
  background-color: rgba(26, 21, 16, 0.98);
  border: 1.5px solid rgba({acc}, 0.58);
  border-radius: 12px;
}}
"""


def _render_golden_glass_popup_css(t):
    """Golden Glass center-dashboard skin (rayin-rpg only, appended after RPG overrides)."""
    deep_rgb = hex_to_rgb_css(t["bg_deep"])
    surf_rgb = hex_to_rgb_css(t["bg_deep"])
    card_rgb = hex_to_rgb_css(t["bg_card"])
    alt_rgb = hex_to_rgb_css(t["bg_card_alt"])
    hover_rgb = hex_to_rgb_css(t["bg_hover"])
    muted_rgb = hex_to_rgb_css(t["muted"])
    text_rgb = hex_to_rgb_css(t["text"])
    sub_rgb = hex_to_rgb_css(t["subtext"])
    acc_rgb = hex_to_rgb_css(t["accent"])
    sec_rgb = hex_to_rgb_css(t["secondary"])
    ter_rgb = hex_to_rgb_css(t["tertiary"])
    green_rgb = hex_to_rgb_css(t["green"])
    blue_rgb = hex_to_rgb_css(t["blue"])
    red_rgb = hex_to_rgb_css(t["red"])
    violet = "#c3b0e0"
    violet_rgb = hex_to_rgb_css(violet)
    sky_text = "#a3b5ee"
    mint_text = "#9fca96"
    rose_text = "#d5a486"
    red_text = "#e28379"
    font_ui = '"Adwaita Sans", "Noto Sans", "JetBrainsMono Nerd Font", sans-serif'
    font_icon = '"JetBrainsMono Nerd Font Mono", "Adwaita Sans", sans-serif'
    font_mono = '"JetBrainsMono Nerd Font Mono", "JetBrainsMono Nerd Font", monospace'

    tokens = {
        "__DEEP__": t["bg_deep"],
        "__SURF__": t["bg_surface"],
        "__CARD__": t["bg_card"],
        "__ALT__": t["bg_card_alt"],
        "__ACC__": t["accent"],
        "__ACC_DK__": t["accent_dark"],
        "__SEC__": t["secondary"],
        "__TER__": t["tertiary"],
        "__TEXT__": t["text"],
        "__TEXT_BR__": t["text_bright"],
        "__SUB__": t["subtext"],
        "__MUTED__": t["muted"],
        "__GREEN__": t["green"],
        "__BLUE__": t["blue"],
        "__RED__": t["red"],
        "__VIOLET__": violet,
        "__SKY_TEXT__": sky_text,
        "__MINT_TEXT__": mint_text,
        "__ROSE_TEXT__": rose_text,
        "__RED_TEXT__": red_text,
        "__DEEP_RGB__": deep_rgb,
        "__SURF_RGB__": surf_rgb,
        "__CARD_RGB__": card_rgb,
        "__ALT_RGB__": alt_rgb,
        "__HOVER_RGB__": hover_rgb,
        "__MUTED_RGB__": muted_rgb,
        "__TEXT_RGB__": text_rgb,
        "__SUB_RGB__": sub_rgb,
        "__ACC_RGB__": acc_rgb,
        "__SEC_RGB__": sec_rgb,
        "__TER_RGB__": ter_rgb,
        "__GREEN_RGB__": green_rgb,
        "__BLUE_RGB__": blue_rgb,
        "__RED_RGB__": red_rgb,
        "__VIOLET_RGB__": violet_rgb,
        "__FONT_UI__": font_ui,
        "__FONT_ICON__": font_icon,
        "__FONT_MONO__": font_mono,
    }

    template = r"""
/* === Rayin RPG · Golden Glass Center Dashboard (rayin-rpg / golden-glass only) === */
.center-popup {
  background-color: rgba(__DEEP_RGB__, 0.78);
  background-image: linear-gradient(160deg, rgba(__ALT_RGB__, 0.54) 0%, rgba(__CARD_RGB__, 0.34) 45%, rgba(__DEEP_RGB__, 0.82) 100%);
  color: __TEXT__;
  border: 1px solid rgba(__ACC_RGB__, 0.30);
  border-top-color: rgba(__TER_RGB__, 0.42);
  border-radius: 24px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.10), inset 0 -1px 0 rgba(__ACC_RGB__, 0.10), 0 16px 36px rgba(0, 0, 0, 0.34);
  padding: 12px 14px 14px 14px;
  font-family: __FONT_UI__;
}
.center-popup label {
  font-family: __FONT_UI__;
}
.center-popup .icon {
  font-family: __FONT_ICON__;
}
.center-popup .mono {
  font-family: __FONT_MONO__;
}
.gg-header {
  padding: 0;
}
.gg-user-name {
  color: __TEXT_BR__;
  font-size: 14.5px;
  font-weight: 800;
}
.gg-user-meta {
  color: __SUB__;
  font-size: 10px;
  font-weight: 600;
}
.gg-avatar-fallback {
  background-color: rgba(__CARD_RGB__, 0.60);
  border: 1px solid rgba(__ACC_RGB__, 0.34);
  border-radius: 99px;
  color: __ACC__;
  min-width: 38px;
  min-height: 38px;
  font-family: __FONT_ICON__;
  font-size: 18px;
}
.gg-spotify-btn {
  background-color: rgba(__GREEN_RGB__, 0.14);
  background-image: linear-gradient(135deg, rgba(__GREEN_RGB__, 0.24), rgba(__ACC_RGB__, 0.12));
  border: 1px solid rgba(__GREEN_RGB__, 0.38);
  border-radius: 99px;
  color: __TEXT_BR__;
  padding: 6px 12px;
  min-height: 0;
  font-size: 11px;
  font-weight: 700;
  box-shadow: none;
  text-shadow: none;
}
.gg-spotify-btn:hover {
  background-image: linear-gradient(135deg, rgba(__GREEN_RGB__, 0.36), rgba(__ACC_RGB__, 0.20));
  border-color: rgba(__GREEN_RGB__, 0.62);
}
.gg-spotify-btn .icon {
  color: __GREEN__;
  font-size: 14px;
}
.gg-clock {
  color: __TEXT_BR__;
  font-family: __FONT_MONO__;
  font-size: 25px;
  font-weight: 700;
}
.gg-clock-sec {
  color: __ACC__;
  font-family: __FONT_MONO__;
  font-size: 12px;
  font-weight: 600;
}
.gg-header-date {
  color: __SUB__;
  font-size: 10.5px;
  font-weight: 500;
}
.gg-nav-row {
  padding: 0;
}
.gg-nav-arrow {
  background-color: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 99px;
  color: __MUTED__;
  min-width: 22px;
  min-height: 34px;
  padding: 0;
  font-family: __FONT_ICON__;
  font-size: 17px;
  box-shadow: none;
  text-shadow: none;
}
.gg-nav-arrow:hover {
  background-color: rgba(__TEXT_RGB__, 0.07);
  border-color: rgba(__TEXT_RGB__, 0.10);
  color: __TEXT_BR__;
}
.gg-tabs {
  background-color: transparent;
  background-image: none;
  border: none;
  border-radius: 0;
  padding: 0;
  box-shadow: none;
}
.gg-tab {
  background-color: transparent;
  background-image: none;
  border: none;
  border-radius: 0;
  color: __MUTED__;
  padding: 3px 6px 0 6px;
  min-height: 0;
  box-shadow: none;
  text-shadow: none;
}
.gg-tab:hover {
  background-color: transparent;
  color: __TEXT__;
}
.gg-tab:hover .icon { color: __TEXT__; }
.gg-tab.active {
  background-color: transparent;
  background-image: none;
  border: none;
  color: __TEXT_BR__;
  box-shadow: none;
}
.gg-tab .icon {
  font-size: 20px;
  color: __MUTED__;
}
.gg-tab-label {
  font-size: 9.5px;
  font-weight: 700;
  color: inherit;
}
.gg-tab-underline {
  min-height: 2px;
  min-width: 22px;
  border-radius: 99px;
  background-color: transparent;
  margin-top: 2px;
}
.gg-tab.active .gg-tab-underline {
  background-color: __ACC__;
  background-image: linear-gradient(90deg, __ACC__, __TER__);
}
.gg-tab.tab-calendar.active .gg-tab-underline { background-color: __TER__; background-image: none; }
.gg-tab.tab-weather.active .gg-tab-underline { background-color: __SKY_TEXT__; background-image: none; }
.gg-tab.tab-media.active .gg-tab-underline { background-color: __MINT_TEXT__; background-image: none; }
.gg-tab.tab-monitor.active .gg-tab-underline { background-color: __ROSE_TEXT__; background-image: none; }
.gg-tab.tab-wallpapers.active .gg-tab-underline { background-color: __VIOLET__; background-image: none; }
.gg-tab.tab-calendar .icon { color: __MUTED__; }
.gg-tab.tab-weather .icon { color: __MUTED__; }
.gg-tab.tab-media .icon { color: __MUTED__; }
.gg-tab.tab-monitor .icon { color: __MUTED__; }
.gg-tab.tab-wallpapers .icon { color: __MUTED__; }
.gg-tab.active .icon { color: __TEXT_BR__; }
.gg-tab.tab-calendar.active .icon { color: __TER__; }
.gg-tab.tab-weather.active .icon { color: __SKY_TEXT__; }
.gg-tab.tab-media.active .icon { color: __MINT_TEXT__; }
.gg-tab.tab-monitor.active .icon { color: __ROSE_TEXT__; }
.gg-tab.tab-wallpapers.active .icon { color: __VIOLET__; }
.gg-card {
  background-color: rgba(__CARD_RGB__, 0.44);
  background-image: linear-gradient(155deg, rgba(__ALT_RGB__, 0.44) 0%, rgba(__CARD_RGB__, 0.26) 58%, rgba(__DEEP_RGB__, 0.38) 100%);
  border: 1px solid rgba(__TEXT_RGB__, 0.09);
  border-radius: 16px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
  padding: 10px;
}
.gg-card.tint-blue {
  background-image: linear-gradient(155deg, rgba(__BLUE_RGB__, 0.22), rgba(__CARD_RGB__, 0.28) 56%, rgba(__DEEP_RGB__, 0.40));
  border-color: rgba(__BLUE_RGB__, 0.24);
}
.gg-card.tint-green {
  background-image: linear-gradient(155deg, rgba(__GREEN_RGB__, 0.20), rgba(__CARD_RGB__, 0.28) 56%, rgba(__DEEP_RGB__, 0.40));
  border-color: rgba(__GREEN_RGB__, 0.24);
}
.gg-section-title {
  color: __ACC__;
  font-size: 9.5px;
  font-weight: 800;
}
.gg-subtitle {
  color: __SUB__;
  font-size: 11px;
}
.gg-muted {
  color: __MUTED__;
  font-size: 10px;
}
.gg-scroll {
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
}
.gg-scroll viewport {
  background-color: transparent;
  border: none;
}
.gg-scroll scrollbar {
  background: transparent;
  border: none;
  min-width: 6px;
}
.gg-scroll scrollbar slider {
  background-color: rgba(__ACC_RGB__, 0.32);
  border: none;
  border-radius: 99px;
  min-width: 5px;
  min-height: 22px;
}
.gg-scroll scrollbar slider:hover {
  background-color: rgba(__ACC_RGB__, 0.58);
}

/* --- Calendar two-column grid + agenda --- */
.gg-cal-month {
  color: __TEXT_BR__;
  font-size: 14.5px;
  font-weight: 800;
}
.gg-cal-nav {
  background-color: rgba(__CARD_RGB__, 0.50);
  background-image: none;
  border: 1px solid rgba(__TEXT_RGB__, 0.10);
  border-radius: 9px;
  color: __SUB__;
  min-width: 27px;
  min-height: 25px;
  padding: 0 6px;
  font-family: __FONT_ICON__;
  font-size: 13px;
  box-shadow: none;
  text-shadow: none;
}
.gg-cal-nav:hover {
  background-color: rgba(__ACC_RGB__, 0.20);
  border-color: rgba(__ACC_RGB__, 0.42);
  color: __TER__;
}
.gg-today-btn {
  background-color: rgba(__ACC_RGB__, 0.14);
  background-image: linear-gradient(135deg, rgba(__ACC_RGB__, 0.20), rgba(__SEC_RGB__, 0.08));
  border: 1px solid rgba(__ACC_RGB__, 0.34);
  border-radius: 99px;
  color: __ACC__;
  padding: 3px 10px;
  min-height: 0;
  font-size: 10px;
  font-weight: 700;
  box-shadow: none;
  text-shadow: none;
}
.gg-today-btn:hover {
  background-color: rgba(__ACC_RGB__, 0.28);
  color: __TEXT_BR__;
}
.gg-cal-dow {
  color: __SUB__;
  font-size: 9.5px;
  font-weight: 700;
  padding: 0;
}
.gg-cal-dow.sunday {
  color: __RED_TEXT__;
}
.gg-cal-day {
  background-color: transparent;
  background-image: none;
  border: 1px solid transparent;
  border-radius: 9px;
  color: __TEXT__;
  min-width: 36px;
  min-height: 31px;
  padding: 1px 0;
  font-size: 11.5px;
  font-weight: 600;
  box-shadow: none;
  text-shadow: none;
}
.gg-cal-day:hover {
  background-color: rgba(__TEXT_RGB__, 0.10);
  border-color: rgba(__ACC_RGB__, 0.24);
}
.gg-cal-day.muted {
  opacity: 0.28;
}
.gg-cal-day.sunday {
  color: __RED_TEXT__;
}
.gg-cal-day.holiday {
  color: __RED_TEXT__;
  background-color: rgba(__RED_RGB__, 0.16);
  border-color: rgba(__RED_RGB__, 0.34);
  font-weight: 700;
}
.gg-cal-day.cuti {
  color: __TER__;
  background-color: rgba(__ACC_RGB__, 0.14);
  border-color: rgba(__ACC_RGB__, 0.30);
  font-weight: 700;
}
.gg-cal-day.selected {
  border: 1.5px solid __ACC__;
  background-color: rgba(__ACC_RGB__, 0.14);
}
.gg-cal-day.today {
  background-color: __ACC__;
  background-image: linear-gradient(135deg, __TER__ 0%, __ACC__ 58%, __SEC__ 100%);
  color: __DEEP__;
  border-color: __ACC__;
  font-weight: 800;
  box-shadow: 0 2px 8px rgba(__ACC_RGB__, 0.30);
}
.gg-cal-day.today.sunday,
.gg-cal-day.today.holiday {
  border: 1.5px solid __RED_TEXT__;
}
.gg-cal-dot {
  font-size: 5px;
  min-height: 4px;
  padding: 0;
}
.gg-cal-dot.holiday { color: __RED_TEXT__; }
.gg-cal-dot.cuti { color: __TER__; }
.gg-cal-day.today .gg-cal-dot { color: __DEEP__; }
.gg-legend {
  color: __MUTED__;
  font-size: 9.5px;
}
.gg-legend-dot {
  font-size: 7px;
}
.gg-legend-dot.holiday { color: __RED_TEXT__; }
.gg-legend-dot.cuti { color: __TER__; }
.gg-notice {
  background-color: rgba(__CARD_RGB__, 0.42);
  background-image: linear-gradient(150deg, rgba(__ALT_RGB__, 0.38), rgba(__DEEP_RGB__, 0.34));
  border: 1px solid rgba(__TEXT_RGB__, 0.09);
  border-radius: 14px;
  padding: 9px 11px;
}
.gg-notice.holiday {
  background-image: linear-gradient(150deg, rgba(__RED_RGB__, 0.22), rgba(__CARD_RGB__, 0.32));
  border-color: rgba(__RED_RGB__, 0.36);
}
.gg-notice.cuti {
  background-image: linear-gradient(150deg, rgba(__ACC_RGB__, 0.20), rgba(__CARD_RGB__, 0.32));
  border-color: rgba(__ACC_RGB__, 0.36);
}
.gg-notice-title {
  color: __TEXT_BR__;
  font-size: 11.5px;
  font-weight: 800;
}
.gg-notice.holiday .gg-notice-title { color: __RED_TEXT__; }
.gg-notice.cuti .gg-notice-title { color: __TER__; }
.gg-notice-sub {
  color: __SUB__;
  font-size: 10.5px;
  font-weight: 500;
}
.gg-hol-row {
  background-color: rgba(__CARD_RGB__, 0.38);
  background-image: none;
  border: 1px solid rgba(__TEXT_RGB__, 0.07);
  border-radius: 11px;
  padding: 6px 8px;
  box-shadow: none;
  text-shadow: none;
}
.gg-hol-row:hover {
  background-color: rgba(__ACC_RGB__, 0.12);
  border-color: rgba(__ACC_RGB__, 0.29);
}
.gg-hol-date {
  background-color: rgba(__RED_RGB__, 0.18);
  color: __RED_TEXT__;
  border: 1px solid rgba(__RED_RGB__, 0.26);
  border-radius: 8px;
  padding: 3px 5px;
  font-family: __FONT_MONO__;
  font-size: 9px;
  font-weight: 700;
}
.gg-hol-date.cuti {
  background-color: rgba(__ACC_RGB__, 0.16);
  color: __TER__;
  border-color: rgba(__ACC_RGB__, 0.28);
}
.gg-hol-name {
  color: __TEXT__;
  font-size: 10.5px;
  font-weight: 600;
}
.gg-hol-meta {
  color: __MUTED__;
  font-size: 9px;
}

/* --- Weather hero + forecast bars + dense metric tiles (reference-inspired) --- */
.gg-weather-hero {
  background-color: rgba(__CARD_RGB__, 0.44);
  background-image: linear-gradient(135deg, rgba(__BLUE_RGB__, 0.26) 0%, rgba(__ALT_RGB__, 0.40) 48%, rgba(__ACC_RGB__, 0.14) 100%);
  border: 1px solid rgba(__BLUE_RGB__, 0.24);
  border-radius: 18px;
  padding: 10px 13px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07);
}
.gg-weather-icon {
  color: __TER__;
  font-family: __FONT_ICON__;
  font-size: 40px;
}
.gg-weather-loc {
  color: __TEXT_BR__;
  font-size: 14px;
  font-weight: 800;
}
.gg-weather-desc {
  color: __SUB__;
  font-size: 10.5px;
  font-weight: 500;
}
.gg-weather-temp {
  color: __TEXT_BR__;
  font-family: __FONT_MONO__;
  font-size: 34px;
  font-weight: 700;
}
.gg-weather-hilo {
  color: __SUB__;
  font-family: __FONT_MONO__;
  font-size: 9.5px;
  font-weight: 600;
}
.gg-weather-badge {
  color: __SKY_TEXT__;
  background-color: rgba(__BLUE_RGB__, 0.16);
  border: 1px solid rgba(__BLUE_RGB__, 0.28);
  border-radius: 99px;
  padding: 1px 7px;
  font-size: 8.5px;
  font-weight: 700;
}
.gg-weather-detail {
  background-color: rgba(__CARD_RGB__, 0.42);
  background-image: linear-gradient(150deg, rgba(__ALT_RGB__, 0.40), rgba(__DEEP_RGB__, 0.34));
  border: 1px solid rgba(__TEXT_RGB__, 0.09);
  border-radius: 18px;
  padding: 9px 11px;
}
.gg-weather-detail-loc {
  color: __SUB__;
  font-size: 9.5px;
  font-weight: 600;
}
.gg-temp-legend {
  background-image: linear-gradient(90deg, __BLUE__ 0%, __GREEN__ 30%, __ACC__ 62%, __RED__ 100%);
  border-radius: 99px;
  min-height: 6px;
}
.gg-refresh-icon {
  background-color: rgba(__CARD_RGB__, 0.46);
  background-image: none;
  border: 1px solid rgba(__TEXT_RGB__, 0.10);
  border-radius: 99px;
  color: __SUB__;
  min-width: 26px;
  min-height: 26px;
  padding: 0;
  box-shadow: none;
  text-shadow: none;
}
.gg-refresh-icon:hover {
  background-color: rgba(__ACC_RGB__, 0.16);
  border-color: rgba(__ACC_RGB__, 0.38);
  color: __TER__;
}
.gg-refresh-icon .icon { font-size: 13px; }
.gg-metric-card {
  background-color: rgba(__CARD_RGB__, 0.42);
  background-image: linear-gradient(150deg, rgba(__ALT_RGB__, 0.40), rgba(__CARD_RGB__, 0.22) 60%, rgba(__DEEP_RGB__, 0.34));
  border: 1px solid rgba(__TEXT_RGB__, 0.09);
  border-radius: 13px;
  padding: 7px 9px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
}
.gg-w-tile {
  padding: 6px 8px;
}
.gg-metric-card.tint-amber {
  background-image: linear-gradient(150deg, rgba(__ACC_RGB__, 0.20), rgba(__CARD_RGB__, 0.26) 60%, rgba(__DEEP_RGB__, 0.34));
  border-color: rgba(__ACC_RGB__, 0.22);
}
.gg-metric-card.tint-blue {
  background-image: linear-gradient(150deg, rgba(__BLUE_RGB__, 0.20), rgba(__CARD_RGB__, 0.26) 60%, rgba(__DEEP_RGB__, 0.34));
  border-color: rgba(__BLUE_RGB__, 0.22);
}
.gg-metric-card.tint-green {
  background-image: linear-gradient(150deg, rgba(__GREEN_RGB__, 0.20), rgba(__CARD_RGB__, 0.26) 60%, rgba(__DEEP_RGB__, 0.34));
  border-color: rgba(__GREEN_RGB__, 0.22);
}
.gg-metric-card.tint-rose {
  background-image: linear-gradient(150deg, rgba(__RED_RGB__, 0.20), rgba(__CARD_RGB__, 0.26) 60%, rgba(__DEEP_RGB__, 0.34));
  border-color: rgba(__RED_RGB__, 0.22);
}
.gg-metric-icon {
  border-radius: 8px;
  min-width: 26px;
  min-height: 26px;
  padding: 0;
  font-family: __FONT_ICON__;
  font-size: 14px;
}
.gg-metric-icon.tint-amber { background-color: rgba(__ACC_RGB__, 0.18); color: __TER__; }
.gg-metric-icon.tint-blue { background-color: rgba(__BLUE_RGB__, 0.18); color: __SKY_TEXT__; }
.gg-metric-icon.tint-green { background-color: rgba(__GREEN_RGB__, 0.18); color: __MINT_TEXT__; }
.gg-metric-icon.tint-rose { background-color: rgba(__RED_RGB__, 0.18); color: __RED_TEXT__; }
.gg-metric-title {
  color: __MUTED__;
  font-size: 8px;
  font-weight: 700;
}
.gg-metric-value {
  color: __TEXT_BR__;
  font-family: __FONT_MONO__;
  font-size: 12.5px;
  font-weight: 700;
}
.gg-forecast-row {
  background-color: rgba(__CARD_RGB__, 0.34);
  background-image: linear-gradient(150deg, rgba(__ALT_RGB__, 0.28), rgba(__DEEP_RGB__, 0.22));
  border: 1px solid rgba(__TEXT_RGB__, 0.06);
  border-radius: 11px;
  padding: 5px 10px;
}
.gg-forecast-day {
  color: __TEXT__;
  font-size: 10.5px;
  font-weight: 700;
}
.gg-forecast-icon {
  color: __TER__;
  font-family: __FONT_ICON__;
  font-size: 16px;
}
.gg-forecast-min {
  color: __SKY_TEXT__;
  font-family: __FONT_MONO__;
  font-size: 10px;
  font-weight: 600;
}
.gg-forecast-max {
  color: __ROSE_TEXT__;
  font-family: __FONT_MONO__;
  font-size: 10px;
  font-weight: 700;
}
.gg-refresh-btn {
  background-color: rgba(__CARD_RGB__, 0.42);
  background-image: none;
  border: 1px solid rgba(__TEXT_RGB__, 0.10);
  border-radius: 99px;
  color: __SUB__;
  padding: 4px 10px;
  min-height: 0;
  font-size: 10px;
  font-weight: 600;
  box-shadow: none;
  text-shadow: none;
}
.gg-refresh-btn:hover {
  background-color: rgba(__ACC_RGB__, 0.16);
  border-color: rgba(__ACC_RGB__, 0.38);
  color: __TEXT_BR__;
}

/* --- Monitor gradient cards + sparklines + process bars --- */
.gg-mon-card {
  background-color: rgba(__CARD_RGB__, 0.42);
  border: 1px solid rgba(__TEXT_RGB__, 0.09);
  border-radius: 16px;
  padding: 11px 13px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05);
}
.gg-mon-card.cpu {
  background-image: linear-gradient(135deg, rgba(__ACC_RGB__, 0.22), rgba(__CARD_RGB__, 0.28) 58%, rgba(__DEEP_RGB__, 0.36));
  border-color: rgba(__ACC_RGB__, 0.24);
}
.gg-mon-card.gpu {
  background-image: linear-gradient(135deg, rgba(__RED_RGB__, 0.22), rgba(__CARD_RGB__, 0.28) 58%, rgba(__DEEP_RGB__, 0.36));
  border-color: rgba(__RED_RGB__, 0.24);
}
.gg-mon-card.ram {
  background-image: linear-gradient(135deg, rgba(__BLUE_RGB__, 0.22), rgba(__CARD_RGB__, 0.28) 58%, rgba(__DEEP_RGB__, 0.36));
  border-color: rgba(__BLUE_RGB__, 0.24);
}
.gg-mon-card.ssd {
  background-image: linear-gradient(135deg, rgba(__GREEN_RGB__, 0.22), rgba(__CARD_RGB__, 0.28) 58%, rgba(__DEEP_RGB__, 0.36));
  border-color: rgba(__GREEN_RGB__, 0.24);
}
.gg-mon-card.cpu .gg-mon-icon { color: __ACC__; }
.gg-mon-card.gpu .gg-mon-icon { color: __RED_TEXT__; }
.gg-mon-card.ram .gg-mon-icon { color: __SKY_TEXT__; }
.gg-mon-card.ssd .gg-mon-icon { color: __MINT_TEXT__; }
.gg-mon-title {
  color: __SUB__;
  font-size: 9.5px;
  font-weight: 800;
}
.gg-mon-icon {
  font-family: __FONT_ICON__;
  font-size: 15px;
}
.gg-mon-value {
  color: __TEXT_BR__;
  font-family: __FONT_MONO__;
  font-size: 22px;
  font-weight: 700;
}
.gg-mon-sub {
  color: __SUB__;
  font-size: 10px;
}
.gg-mon-progress trough {
  background-color: rgba(__DEEP_RGB__, 0.62);
  border: none;
  border-radius: 99px;
  min-height: 4px;
}
.gg-mon-progress progress {
  background-color: __ACC__;
  background-image: linear-gradient(90deg, __GREEN__, __ACC__ 55%, __RED__);
  border-radius: 99px;
  min-height: 4px;
}
.gg-sort-pill {
  background-color: rgba(__CARD_RGB__, 0.44);
  background-image: none;
  border: 1px solid transparent;
  border-radius: 99px;
  color: __SUB__;
  padding: 3px 10px;
  min-height: 0;
  font-size: 9.5px;
  font-weight: 700;
  box-shadow: none;
  text-shadow: none;
}
.gg-sort-pill:hover {
  color: __TEXT__;
  background-color: rgba(__TEXT_RGB__, 0.08);
}
.gg-sort-pill.active {
  background-color: rgba(__ACC_RGB__, 0.18);
  background-image: linear-gradient(135deg, rgba(__ACC_RGB__, 0.22), rgba(__SEC_RGB__, 0.10));
  border-color: rgba(__ACC_RGB__, 0.42);
  color: __TER__;
}
.gg-proc-card {
  padding: 10px 12px;
}
.gg-proc-hdr {
  color: __SUB__;
  font-size: 9px;
  font-weight: 800;
}
.gg-proc-row {
  background-color: transparent;
  background-image: none;
  border: none;
  border-radius: 8px;
  color: __TEXT__;
  padding: 3px 4px;
}
.gg-proc-row:hover {
  background-color: rgba(__ACC_RGB__, 0.10);
}
.gg-proc-name {
  color: __TEXT__;
  font-size: 10.5px;
  font-weight: 600;
}
.gg-proc-pid {
  color: __MUTED__;
  font-family: __FONT_MONO__;
  font-size: 9.5px;
}
.gg-proc-val {
  color: __TEXT__;
  font-family: __FONT_MONO__;
  font-size: 9.5px;
  font-weight: 600;
}
.gg-proc-val.muted {
  color: __MUTED__;
}
.gg-cpu-bar trough {
  background-color: rgba(__DEEP_RGB__, 0.64);
  background-image: none;
  border: none;
  border-radius: 99px;
  min-height: 4px;
}
.gg-cpu-bar progress {
  background-color: __ACC__;
  background-image: linear-gradient(90deg, __GREEN__, __ACC__ 60%, __RED__);
  border: none;
  border-radius: 99px;
  min-height: 4px;
}

/* --- Media page: ambient album backdrop, art, visualizer, transport, lyrics --- */
.gg-media-page {
  background-color: transparent;
  border-radius: 18px;
}
.gg-media-badge {
  background-color: rgba(__GREEN_RGB__, 0.86);
  background-image: linear-gradient(135deg, __GREEN__ 0%, __MINT_TEXT__ 100%);
  border: 1px solid rgba(__GREEN_RGB__, 0.72);
  border-radius: 99px;
  color: __DEEP__;
  padding: 1px 7px;
  font-size: 8px;
  font-weight: 800;
}
.gg-media-status {
  color: __SUB__;
  background-color: rgba(__DEEP_RGB__, 0.46);
  border: 1px solid rgba(__TEXT_RGB__, 0.10);
  border-radius: 99px;
  padding: 1px 7px;
  font-size: 8px;
  font-weight: 700;
}
.gg-media-status.playing {
  color: __MINT_TEXT__;
  background-color: rgba(__GREEN_RGB__, 0.13);
  border-color: rgba(__GREEN_RGB__, 0.34);
}
.gg-media-status.paused {
  color: __TER__;
  background-color: rgba(__ACC_RGB__, 0.12);
  border-color: rgba(__ACC_RGB__, 0.32);
}
.gg-media-status.offline {
  color: __MUTED__;
  border-color: rgba(__TEXT_RGB__, 0.10);
}
.gg-media-title {
  color: __TEXT_BR__;
  font-family: __FONT_UI__;
  font-size: 15px;
  font-weight: 800;
}
.gg-media-artist {
  color: __TER__;
  font-family: __FONT_UI__;
  font-size: 11.5px;
  font-weight: 700;
}
.gg-media-album {
  color: __SUB__;
  font-size: 9.5px;
  font-weight: 500;
}
.gg-media-empty-btn {
  background-color: __ACC__;
  background-image: linear-gradient(135deg, __TER__ 0%, __ACC__ 55%, __SEC__ 100%);
  border: 1px solid rgba(__TER_RGB__, 0.72);
  border-radius: 99px;
  color: __DEEP__;
  padding: 6px 13px;
  min-height: 0;
  font-size: 10.5px;
  font-weight: 800;
  box-shadow: 0 4px 12px rgba(__ACC_RGB__, 0.22);
  text-shadow: none;
}
.gg-media-empty-btn:hover {
  background-image: linear-gradient(135deg, __TER__ 0%, __ACC__ 100%);
  color: __DEEP__;
}
.gg-media-empty-btn .icon { color: __DEEP__; }
.gg-time {
  color: __SUB__;
  font-family: __FONT_MONO__;
  font-size: 9.5px;
  font-weight: 600;
  min-width: 30px;
}
scale.gg-media-seek {
  padding: 0;
  margin: 0;
  min-height: 16px;
}
scale.gg-media-seek trough {
  background-color: rgba(__DEEP_RGB__, 0.62);
  border: 1px solid rgba(__TEXT_RGB__, 0.08);
  border-radius: 99px;
  min-height: 4px;
}
scale.gg-media-seek highlight {
  background-color: __ACC__;
  background-image: linear-gradient(90deg, __ACC__ 0%, __SEC__ 100%);
  border-radius: 99px;
  border: none;
  min-height: 4px;
}
scale.gg-media-seek slider {
  background-color: __TEXT_BR__;
  border: 2px solid __ACC__;
  border-radius: 99px;
  min-width: 10px;
  min-height: 10px;
  margin: -5px;
  box-shadow: 0 0 6px rgba(__ACC_RGB__, 0.42);
}
scale.gg-media-seek slider:hover {
  background-color: __TER__;
  border-color: __SEC__;
}
scale.gg-media-seek:disabled {
  opacity: 0.35;
}
.gg-media-ctl {
  background-color: rgba(__CARD_RGB__, 0.58);
  background-image: linear-gradient(160deg, rgba(__ALT_RGB__, 0.54), rgba(__DEEP_RGB__, 0.34));
  border: 1px solid rgba(__TEXT_RGB__, 0.12);
  border-radius: 99px;
  color: __TEXT__;
  padding: 0;
  min-width: 30px;
  min-height: 30px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.07), 0 3px 10px rgba(0, 0, 0, 0.18);
  text-shadow: none;
}
.gg-media-ctl .icon {
  font-size: 14px;
  color: __TEXT__;
}
.gg-media-ctl:hover {
  background-color: rgba(__ACC_RGB__, 0.18);
  background-image: linear-gradient(160deg, rgba(__ACC_RGB__, 0.22), rgba(__SEC_RGB__, 0.12));
  border-color: rgba(__ACC_RGB__, 0.46);
  color: __TEXT_BR__;
}
.gg-media-ctl:hover .icon { color: __TEXT_BR__; }
.gg-media-ctl:disabled {
  opacity: 0.34;
}
.gg-media-ctl.small {
  min-width: 27px;
  min-height: 27px;
  background-color: rgba(__CARD_RGB__, 0.38);
  border-color: rgba(__TEXT_RGB__, 0.08);
  color: __SUB__;
}
.gg-media-ctl.small .icon {
  color: __SUB__;
  font-size: 12px;
}
.gg-media-ctl.small.active {
  background-color: rgba(__ACC_RGB__, 0.16);
  background-image: linear-gradient(135deg, rgba(__ACC_RGB__, 0.24), rgba(__SEC_RGB__, 0.12));
  border-color: rgba(__ACC_RGB__, 0.42);
  color: __TER__;
}
.gg-media-ctl.small.active .icon { color: __TER__; }
.gg-media-ctl.play {
  min-width: 44px;
  min-height: 44px;
  background-color: __ACC__;
  background-image: linear-gradient(135deg, __TER__ 0%, __ACC__ 52%, __SEC__ 100%);
  border: 1px solid rgba(__TER_RGB__, 0.76);
  color: __DEEP__;
  box-shadow: 0 4px 12px rgba(__ACC_RGB__, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.45);
}
.gg-media-ctl.play .icon {
  color: __DEEP__;
  font-size: 19px;
}
.gg-media-ctl.play:hover {
  background-image: linear-gradient(135deg, __TER__ 0%, __ACC__ 100%);
  border-color: __TER__;
}
.gg-media-ctl.play:hover .icon { color: __DEEP__; }
.gg-lyrics-card {
  background-color: rgba(__DEEP_RGB__, 0.48);
  background-image: linear-gradient(160deg, rgba(__ALT_RGB__, 0.38), rgba(__DEEP_RGB__, 0.30));
  border: 1px solid rgba(__TEXT_RGB__, 0.09);
  border-radius: 16px;
  padding: 8px 10px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
}
.gg-lyrics-meta {
  color: __MUTED__;
  font-size: 9px;
  font-weight: 600;
}
.gg-mini-btn {
  background-color: rgba(__CARD_RGB__, 0.40);
  background-image: none;
  border: 1px solid rgba(__TEXT_RGB__, 0.10);
  border-radius: 99px;
  color: __SUB__;
  min-width: 24px;
  min-height: 22px;
  padding: 0 7px;
  font-size: 9.5px;
  font-weight: 700;
  box-shadow: none;
  text-shadow: none;
}
.gg-mini-btn:hover {
  background-color: rgba(__ACC_RGB__, 0.16);
  border-color: rgba(__ACC_RGB__, 0.38);
  color: __TER__;
}
.gg-lyric-line {
  color: __SUB__;
  font-size: 12px;
  font-weight: 500;
  padding: 3px 8px;
  border-radius: 8px;
  border-left: 2px solid transparent;
}
.gg-lyric-line.active {
  color: __TEXT_BR__;
  font-size: 13.5px;
  font-weight: 800;
  background-color: rgba(__ACC_RGB__, 0.10);
  background-image: linear-gradient(90deg, rgba(__ACC_RGB__, 0.22), rgba(__ACC_RGB__, 0.02));
  border-left-color: __ACC__;
}
.gg-lyrics-empty {
  color: __SUB__;
  font-size: 11.5px;
}
.gg-lyrics-empty-icon {
  color: __ACC__;
  font-family: __FONT_ICON__;
  font-size: 26px;
}
.gg-art-fallback {
  color: __ACC__;
  background-color: rgba(__CARD_RGB__, 0.40);
  border: 1px solid rgba(__ACC_RGB__, 0.20);
  border-radius: 14px;
  font-family: __FONT_ICON__;
  font-size: 46px;
}

/* --- Wallpapers larger grid with hover filename + active badge --- */
.gg-wp-count {
  color: __SUB__;
  font-size: 11px;
  font-weight: 600;
}
.gg-wp-btn {
  background-color: rgba(__CARD_RGB__, 0.44);
  background-image: linear-gradient(150deg, rgba(__ALT_RGB__, 0.38), rgba(__DEEP_RGB__, 0.30));
  border: 1px solid rgba(__TEXT_RGB__, 0.10);
  border-radius: 99px;
  color: __TEXT__;
  padding: 5px 11px;
  min-height: 0;
  font-size: 10.5px;
  font-weight: 700;
  box-shadow: none;
  text-shadow: none;
}
.gg-wp-btn:hover {
  background-color: rgba(__ACC_RGB__, 0.16);
  background-image: linear-gradient(150deg, rgba(__ACC_RGB__, 0.22), rgba(__SEC_RGB__, 0.10));
  border-color: rgba(__ACC_RGB__, 0.40);
  color: __TEXT_BR__;
}
.gg-wp-btn .icon {
  color: __ACC__;
  font-size: 13px;
}
.gg-wall-thumb {
  background-color: rgba(__CARD_RGB__, 0.42);
  background-image: none;
  border: 2px solid transparent;
  border-radius: 16px;
  padding: 3px;
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04);
  text-shadow: none;
}
.gg-wall-thumb:hover {
  border-color: rgba(__ACC_RGB__, 0.56);
  background-color: rgba(__ACC_RGB__, 0.10);
}
.gg-wall-thumb.active {
  border-color: __ACC__;
  background-color: rgba(__ACC_RGB__, 0.16);
  box-shadow: 0 0 0 1px rgba(__ACC_RGB__, 0.22), 0 6px 18px rgba(0, 0, 0, 0.22);
}
.gg-wp-placeholder {
  background-color: rgba(__DEEP_RGB__, 0.42);
  border-radius: 12px;
  color: __MUTED__;
  font-family: __FONT_ICON__;
  font-size: 24px;
}
.gg-wp-overlay {
  background-image: linear-gradient(180deg, rgba(__DEEP_RGB__, 0.0) 0%, rgba(__DEEP_RGB__, 0.90) 100%);
  padding: 14px 8px 7px 8px;
  border-radius: 0 0 13px 13px;
  opacity: 0;
  transition: opacity 150ms ease;
}
.gg-wall-thumb:hover .gg-wp-overlay {
  opacity: 1;
}
.gg-wp-filename {
  color: __TEXT_BR__;
  font-size: 10.5px;
  font-weight: 700;
}
.gg-wp-badge {
  background-color: __ACC__;
  background-image: linear-gradient(135deg, __TER__ 0%, __ACC__ 100%);
  color: __DEEP__;
  border: 1px solid rgba(__TER_RGB__, 0.75);
  border-radius: 99px;
  padding: 2px 7px;
  font-size: 8px;
  font-weight: 800;
}
"""
    out = template
    for key, val in tokens.items():
        out = out.replace(key, val)
    return ronan_common.scope_css(out.encode("utf-8"), "ronan-center").decode("utf-8")


def _widget_opacity():
    try:
        raw = _read_settings_raw()
        v = float(raw.get("appearance", {}).get("widget_opacity", 0.44))
        return max(0.12, min(0.92, v))
    except Exception:
        return 0.44


def _render_skybound_widget_palette_css(t):
    """Muted wallpaper-matched widget palette override for skybound-duo cyber HUD."""
    wp = t.get("widget_palette") or {}
    aq = hex_to_rgb_css(wp.get("aqua", t["aqua"]))
    sec = hex_to_rgb_css(wp.get("secondary", t["secondary"]))
    acc = hex_to_rgb_css(wp.get("accent", t["accent"]))
    grn = hex_to_rgb_css(wp.get("green", t["green"]))
    deep = hex_to_rgb_css(t["bg_deep"])
    return f"""
/* === RONAN SHELL SKYBOUND-DUO MUTED WIDGET PALETTE === */
.w-glass-card {{
  border-color: rgba({aq}, 0.30);
  box-shadow: inset 0 1px 0 rgba({sec}, 0.14), inset 0 -1px 0 rgba({acc}, 0.12);
}}
.w-clock-card {{
  border-color: rgba({aq}, 0.34);
}}
.w-time {{ color: {t["secondary"]}; }}
.w-date {{ color: {t["text"]}; }}
.w-greet {{ color: {t["text"]}; }}
.w-arch-line {{ color: {t["aqua"]}; }}
.w-card-hdr {{ color: {t["aqua"]}; border-bottom-color: rgba({aq}, 0.22); }}
.w-cal-today {{ background-color: {t["secondary"]}; color: {t["bg_deep"]}; }}
.w-disk-bar trough,
.w-media-bar trough {{ background-color: rgba({aq}, 0.14); }}
.w-disk-bar progress,
.w-media-bar progress {{ background-image: linear-gradient(90deg, {t["aqua"]}, {t["secondary"]}, {t["accent"]}); }}
.w-ctr-chip,
.w-player-pill,
.w-media-btn,
.w-mini-btn,
.w-action-btn {{ border-color: rgba({aq}, 0.28); }}
.w-player-pill.active {{ border-color: rgba({sec}, 0.70); color: {t["secondary"]}; }}
.w-cyber-actions-bare {{ border-bottom-color: rgba({aq}, 0.60); }}
.w-cyber-actions-bare .w-action-btn {{
  background-color: rgba({deep}, 0.58);
  border-color: rgba({aq}, 0.46);
  border-top-color: rgba({sec}, 0.62);
  color: {t["aqua"]};
}}
.w-cyber-actions-bare .w-action-btn:hover {{
  border-color: {t["secondary"]};
  color: {t["secondary"]};
}}
"""


def _render_rpg_launcher_search_css(t):
    """Final RPG skin for all application launcher search bars and panels."""
    acc = t["accent"]
    acc_rgb = hex_to_rgb_css(t["accent"])
    deep = hex_to_rgb_css(t["bg_deep"])
    card = hex_to_rgb_css(t["bg_card"])
    text = t["text"]
    return r"""
/* === Ronan RPG · Unified App Launcher Search === */
window#ronan-nix-launcher .nix-panel,
window#ronan-app-grid .launchpad-bg {
  background-color: rgba(__DEEP__, 0.96);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.07), transparent 24%, rgba(0, 0, 0, 0.16));
  color: __TEXT__;
  border: 1.5px solid rgba(182, 128, 100, 0.48);
  border-top: 2px solid rgba(__ACC_RGB__, 0.68);
  border-radius: 10px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.58), inset 0 1px 0 rgba(243, 239, 226, 0.08);
}
window#ronan-launcher .launcher-col,
window#kali-launcher .launcher-col,
window#ronan-db-launcher .launcher-col,
window#ronan-bsd-launcher .launcher-col,
window#ronan-nix-launcher .nix-row {
  background-color: rgba(__CARD__, 0.72);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.045), rgba(0, 0, 0, 0.08));
  color: __TEXT__;
  border: 1px solid rgba(182, 128, 100, 0.30);
  border-left: 2px solid rgba(215, 181, 109, 0.34);
  border-radius: 8px;
}
window#ronan-launcher entry.launcher-search,
window#kali-launcher entry.launcher-search,
window#ronan-db-launcher entry.launcher-search,
window#ronan-bsd-launcher entry.launcher-search,
window#ronan-nix-launcher entry.nix-search,
window#ronan-app-grid entry.lp-search {
  background-color: rgba(32, 27, 22, 0.96);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.30), rgba(32, 27, 22, 0.96));
  color: __TEXT__;
  border: 1.5px solid rgba(182, 128, 100, 0.52);
  border-top: 2px solid rgba(__ACC_RGB__, 0.58);
  border-radius: 8px;
  box-shadow: inset 0 1px 0 rgba(243, 239, 226, 0.05);
  caret-color: __ACC__;
}
window#ronan-launcher entry.launcher-search:focus,
window#kali-launcher entry.launcher-search:focus,
window#ronan-db-launcher entry.launcher-search:focus,
window#ronan-bsd-launcher entry.launcher-search:focus,
window#ronan-nix-launcher entry.nix-search:focus,
window#ronan-app-grid entry.lp-search:focus {
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.10), rgba(32, 27, 22, 0.96));
  border-color: __ACC__;
  border-top-color: __ACC__;
  box-shadow: 0 0 0 1px rgba(__ACC_RGB__, 0.18), inset 0 1px 0 rgba(243, 239, 226, 0.08);
}
window#ronan-launcher .launcher-heading,
window#kali-launcher .launcher-heading,
window#ronan-db-launcher .launcher-heading,
window#ronan-bsd-launcher .launcher-heading,
window#ronan-nix-launcher .nix-title,
window#ronan-app-grid .lp-title {
  color: __ACC__;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-weight: 700;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.72);
}
window#ronan-launcher .launcher-row:hover,
window#ronan-launcher .launcher-row.selected,
window#kali-launcher .launcher-row:hover,
window#kali-launcher .launcher-row.selected,
window#ronan-db-launcher .launcher-row:hover,
window#ronan-db-launcher .launcher-row.selected,
window#ronan-bsd-launcher .launcher-row:hover,
window#ronan-bsd-launcher .launcher-row.selected,
window#ronan-nix-launcher .nix-row:hover,
window#ronan-app-grid .grid-tile:hover {
  background-color: rgba(__ACC_RGB__, 0.16);
  background-image: linear-gradient(90deg, rgba(__ACC_RGB__, 0.18), rgba(78, 61, 43, 0.52));
  border: 1px solid rgba(__ACC_RGB__, 0.48);
  color: __ACC__;
}
window#ronan-db-launcher .launcher-panel {
  background-color: rgba(22, 18, 14, 0.96);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.07), transparent 20%, rgba(0, 0, 0, 0.18));
  border: 1.5px solid rgba(182, 128, 100, 0.48);
  border-top: 2px solid rgba(__ACC_RGB__, 0.68);
  border-radius: 10px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.58), inset 0 1px 0 rgba(243, 239, 226, 0.08);
}
window#ronan-db-launcher .launcher-col {
  background-color: rgba(32, 27, 22, 0.86);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.18), rgba(32, 27, 22, 0.92));
  border: 1px solid rgba(182, 128, 100, 0.28);
  border-right: 1px solid rgba(182, 128, 100, 0.30);
  border-radius: 8px;
  padding: 7px 7px 8px 7px;
}
window#ronan-db-launcher .launcher-heading {
  color: __ACC__;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 11.5px;
  font-weight: 700;
  letter-spacing: 0.4px;
  border-bottom: 1px solid rgba(182, 128, 100, 0.20);
}
window#ronan-db-launcher .launcher-row {
  background-color: rgba(49, 40, 31, 0.88);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.38), rgba(43, 35, 27, 0.92));
  color: __TEXT__;
  border: 1px solid rgba(182, 128, 100, 0.30);
  border-left: 2px solid rgba(215, 181, 109, 0.38);
  border-radius: 7px;
  box-shadow: none;
  padding: 6px 8px;
  margin: 1px 0;
}
window#ronan-db-launcher .launcher-row:hover,
window#ronan-db-launcher .launcher-row:focus,
window#ronan-db-launcher .launcher-row.selected {
  background-color: rgba(__ACC_RGB__, 0.16);
  background-image: linear-gradient(90deg, rgba(__ACC_RGB__, 0.20), rgba(78, 61, 43, 0.72));
  color: __ACC__;
  border: 1px solid rgba(__ACC_RGB__, 0.58);
  border-left: 2px solid __ACC__;
}
window#ronan-db-launcher .launcher-cat-tag,
window#ronan-db-launcher .launcher-arrow {
  color: #c7b58a;
}
window#ronan-db-launcher .db-icon {
  color: __ACC__;
}
window#ronan-db-launcher .db-status-up {
  color: #d7b56d;
}
window#ronan-db-launcher .db-status-down {
  color: #a99570;
}
window#ronan-db-launcher .act-btn,
window#ronan-db-launcher .term-btn {
  background-color: rgba(49, 40, 31, 0.94);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.88), rgba(43, 35, 27, 0.92));
  color: #d7c8a5;
  border: 1px solid rgba(182, 128, 100, 0.42);
  border-radius: 7px;
}
window#ronan-db-launcher .act-btn:hover,
window#ronan-db-launcher .term-btn:hover {
  background-color: rgba(__ACC_RGB__, 0.18);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.20), rgba(78, 61, 43, 0.92));
  color: __ACC__;
  border-color: rgba(__ACC_RGB__, 0.68);
}
window#ronan-db-launcher entry.launcher-search,
window#ronan-db-launcher .launcher-panel entry {
  background-color: rgba(32, 27, 22, 0.96);
  color: __TEXT__;
  border: 1.5px solid rgba(182, 128, 100, 0.52);
  border-top: 2px solid rgba(__ACC_RGB__, 0.58);
  border-radius: 8px;
  caret-color: __ACC__;
}
window#ronan-db-launcher scrollbar slider {
  background-color: rgba(182, 128, 100, 0.68);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.64), rgba(182, 128, 100, 0.88));
  border: 1px solid rgba(__ACC_RGB__, 0.42);
  border-radius: 3px;
  min-width: 4px;
}

/* === GLOBAL RPG LAUNCHER CASCADE · ALL APPS BAR MENUS === */
window#ronan-nix-launcher .nix-panel,
window#ronan-app-grid .launchpad-bg {
  background-color: rgba(22, 18, 14, 0.96);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.075), transparent 22%, rgba(0, 0, 0, 0.18));
  color: __TEXT__;
  border: 1.5px solid rgba(182, 128, 100, 0.48);
  border-top: 2px solid rgba(__ACC_RGB__, 0.68);
  border-radius: 10px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.58), inset 0 1px 0 rgba(243, 239, 226, 0.08);
}
window#ronan-launcher .launcher-col,
window#kali-launcher .launcher-col,
window#ronan-db-launcher .launcher-col,
window#ronan-bsd-launcher .launcher-col {
  background-color: rgba(32, 27, 22, 0.92);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.30), rgba(32, 27, 22, 0.94));
  color: __TEXT__;
  border: 1px solid rgba(182, 128, 100, 0.30);
  border-left: 2px solid rgba(215, 181, 109, 0.38);
  border-right: 1px solid rgba(182, 128, 100, 0.30);
  border-radius: 8px;
}
window#ronan-launcher .launcher-heading,
window#kali-launcher .launcher-heading,
window#ronan-db-launcher .launcher-heading,
window#ronan-bsd-launcher .launcher-heading,
window#ronan-nix-launcher .nix-title {
  color: __ACC__;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-weight: 700;
  letter-spacing: 0.35px;
  border-bottom: 1px solid rgba(182, 128, 100, 0.20);
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.72);
}
window#ronan-launcher .launcher-row,
window#kali-launcher .launcher-row,
window#ronan-db-launcher .launcher-row,
window#ronan-bsd-launcher .launcher-row,
window#ronan-nix-launcher .nix-row {
  background-color: rgba(49, 40, 31, 0.88);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.34), rgba(43, 35, 27, 0.92));
  color: __TEXT__;
  border: 1px solid rgba(182, 128, 100, 0.30);
  border-left: 2px solid rgba(215, 181, 109, 0.38);
  border-radius: 7px;
  box-shadow: none;
  margin: 1px 0;
}
window#ronan-launcher .launcher-row:hover,
window#ronan-launcher .launcher-row:focus,
window#ronan-launcher .launcher-row.selected,
window#kali-launcher .launcher-row:hover,
window#kali-launcher .launcher-row:focus,
window#kali-launcher .launcher-row.selected,
window#ronan-db-launcher .launcher-row:hover,
window#ronan-db-launcher .launcher-row:focus,
window#ronan-db-launcher .launcher-row.selected,
window#ronan-bsd-launcher .launcher-row:hover,
window#ronan-bsd-launcher .launcher-row:focus,
window#ronan-bsd-launcher .launcher-row.selected,
window#ronan-nix-launcher .nix-row:hover,
window#ronan-nix-launcher .nix-row:focus,
window#ronan-app-grid .grid-tile:hover {
  background-color: rgba(__ACC_RGB__, 0.16);
  background-image: linear-gradient(90deg, rgba(__ACC_RGB__, 0.20), rgba(78, 61, 43, 0.72));
  color: __ACC__;
  border: 1px solid rgba(__ACC_RGB__, 0.58);
  border-left: 2px solid __ACC__;
}
window#ronan-launcher entry.launcher-search,
window#kali-launcher entry.launcher-search,
window#ronan-db-launcher entry.launcher-search,
window#ronan-bsd-launcher entry.launcher-search,
window#ronan-nix-launcher entry.nix-search,
window#ronan-app-grid entry.lp-search {
  background-color: rgba(32, 27, 22, 0.96);
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.32), rgba(32, 27, 22, 0.96));
  color: __TEXT__;
  border: 1.5px solid rgba(182, 128, 100, 0.52);
  border-top: 2px solid rgba(__ACC_RGB__, 0.58);
  border-radius: 8px;
  box-shadow: inset 0 1px 0 rgba(243, 239, 226, 0.05);
  caret-color: __ACC__;
}
window#ronan-launcher entry.launcher-search:focus,
window#kali-launcher entry.launcher-search:focus,
window#ronan-db-launcher entry.launcher-search:focus,
window#ronan-bsd-launcher entry.launcher-search:focus,
window#ronan-nix-launcher entry.nix-search:focus,
window#ronan-app-grid entry.lp-search:focus {
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.10), rgba(32, 27, 22, 0.96));
  border-color: __ACC__;
  border-top-color: __ACC__;
  box-shadow: 0 0 0 1px rgba(__ACC_RGB__, 0.18), inset 0 1px 0 rgba(243, 239, 226, 0.08);
}
window#ronan-launcher scrollbar slider,
window#kali-launcher scrollbar slider,
window#ronan-db-launcher scrollbar slider,
window#ronan-bsd-launcher scrollbar slider,
window#ronan-nix-launcher scrollbar slider,
window#ronan-app-grid scrollbar slider {
  background-color: rgba(182, 128, 100, 0.68);
  background-image: linear-gradient(180deg, rgba(__ACC_RGB__, 0.64), rgba(182, 128, 100, 0.88));
  border: 1px solid rgba(__ACC_RGB__, 0.42);
  border-radius: 3px;
  min-width: 4px;
}

/* Wrapper panels stay invisible so only the visible menu columns draw a box. */
window#ronan-launcher .launcher-panel,
window#kali-launcher .kali-panel,
window#ronan-db-launcher .launcher-panel,
window#ronan-bsd-launcher .launcher-panel {
  background-color: transparent;
  background-image: none;
  border: none;
  border-radius: 0;
  box-shadow: none;
  padding: 0;
}
""".replace("__DEEP__", deep).replace("__ACC_RGB__", acc_rgb).replace("__ACC__", acc).replace("__CARD__", card).replace("__TEXT__", text)

def _render_cyber_hud_gtk_css(t):
    """Bespoke Lunar Tactical Cyber-HUD overrides applied strictly to cyber-hud themes."""
    deep = hex_to_rgb_css(t["bg_deep"])
    wop = _widget_opacity()
    acc = hex_to_rgb_css(t["accent"])
    aqua = hex_to_rgb_css(t["aqua"])
    sec = hex_to_rgb_css(t["secondary"])
    red = hex_to_rgb_css(t["red"])
    return f"""
/* === RONAN SHELL LUNAR CYBER-HUD OVERLAY (moonlit-pack only) === */
.w-glass-card {{
  background-color: rgba({deep}, {wop:.2f});
  border: 1px solid rgba({aqua}, 0.24);
  border-radius: 4px;
  box-shadow: inset 0 1px 0 rgba({sec}, 0.14), inset 0 -1px 0 rgba({acc}, 0.12);
}}
.w-clock-card {{
  background-color: rgba({deep}, {max(0.10, wop - 0.06):.2f});
  border: 1px solid rgba({aqua}, 0.28);
  border-top: 2px solid rgba({sec}, 0.55);
  border-radius: 4px;
  box-shadow: inset 0 1px 0 rgba({aqua}, 0.18);
}}
.w-time {{
  color: {t["secondary"]};
  letter-spacing: 2px;
}}
.w-date {{
  color: {t["aqua"]};
  letter-spacing: 1.4px;
}}
.w-greet {{
  color: {t["text"]};
}}
.w-arch-line {{
  color: {t["accent"]};
  letter-spacing: 0.6px;
}}
.w-card-hdr {{
  color: {t["aqua"]};
  letter-spacing: 1.5px;
  border-bottom: 1px solid rgba({aqua}, 0.18);
  padding-bottom: 4px;
}}
.w-cal-today {{
  background-color: {t["secondary"]};
  color: {t["bg_deep"]};
  border-radius: 3px;
}}
.w-disk-bar trough,
.w-media-bar trough {{
  border-radius: 2px;
  background-color: rgba({aqua}, 0.12);
}}
.w-disk-bar progress,
.w-media-bar progress {{
  border-radius: 2px;
  background-image: linear-gradient(90deg, {t["aqua"]}, {t["accent"]}, {t["secondary"]});
}}
.w-ctr-chip,
.w-player-pill,
.w-media-btn,
.w-mini-btn,
.w-action-btn {{
  border-radius: 3px;
  border-color: rgba({aqua}, 0.22);
}}
.w-ctr-chip:hover,
.w-player-pill:hover,
.w-media-btn:hover,
.w-mini-btn:hover,
.w-action-btn:hover {{
  border-color: rgba({sec}, 0.65);
  background-color: rgba({acc}, 0.22);
}}
.w-player-pill.active {{
  border-color: rgba({sec}, 0.70);
  color: {t["secondary"]};
  background-color: rgba({acc}, 0.22);
}}
.w-cyber-media {{
  background-color: transparent;
  border: none;
  border-radius: 0;
  padding: 12px 15px;
  box-shadow: none;
}}
.w-cyber-actions-bare {{
  background-color: transparent;
  border: none;
  border-bottom: 1.5px solid rgba({aqua}, 0.55);
  border-radius: 0;
  padding: 2px 4px 7px 4px;
  box-shadow: none;
}}
.w-cyber-actions-bare .w-action-btn {{
  background-color: rgba({deep}, {max(0.10, wop + 0.06):.2f});
  border: 1px solid rgba({aqua}, 0.42);
  border-top: 1.5px solid rgba({sec}, 0.60);
  border-radius: 2px 9px 2px 9px;
  color: {t["aqua"]};
  padding: 5px 6px;
}}
.w-cyber-actions-bare .w-action-btn:hover {{
  background-color: rgba({acc}, 0.28);
  border-color: {t["secondary"]};
  color: {t["secondary"]};
}}

/* Gilded RPG Dock Frame */
.dock-container {{
  background-color: rgba(9, 8, 7, 0.98);
  background-image:
    linear-gradient(180deg, rgba({sec}, 0.12), transparent 18%, transparent 82%, rgba(190, 133, 48, 0.12));
  border: 2px solid rgba({sec}, 0.78);
  border-left: 3px solid rgba(190, 133, 48, 0.90);
  border-right: 3px solid rgba(190, 133, 48, 0.90);
  border-radius: 6px;
  box-shadow:
    inset 0 0 0 1px rgba({t["text"]}, 0.16),
    inset 0 0 12px rgba(190, 133, 48, 0.14),
    0 3px 12px rgba(8, 10, 14, 0.48);
  padding: 2px 6px;
}}
.dock-sep {{
  background-color: rgba({sec}, 0.48);
}}
.dock-item {{
  background-color: rgba(14, 11, 8, 0.98);
  background-image: linear-gradient(145deg, rgba({sec}, 0.08), rgba(9, 8, 7, 0.15) 58%, rgba(190, 133, 48, 0.08));
  border: 1px solid rgba({sec}, 0.20);
  border-radius: 5px;
}}
.dock-item:hover {{
  background-color: rgba(74, 49, 16, 0.98);
  background-image: linear-gradient(145deg, rgba({sec}, 0.20), transparent 65%);
  border-color: rgba({sec}, 0.90);
  box-shadow: inset 0 0 8px rgba({sec}, 0.20);
}}
.dock-dot {{
  min-width: 6px;
  min-height: 3px;
  border-radius: 1px;
}}
.dock-dot.running {{
  background-color: {t["secondary"]};
}}
.dock-dot.focused {{
  min-width: 18px;
  background-color: {t["secondary"]};
}}
.android-nav-btn {{
  color: {t["text"]};
  background-color: rgba(14, 11, 8, 0.98);
  background-image: none;
  border: 1px solid rgba({sec}, 0.20);
  border-radius: 5px;
}}

/* Tactical Popups, Quick Settings, Notifications, OSD & Edge Drawer */
.center-popup,
.qs-popup,
.wifi-popup,
.bt-popup {{
  background-color: rgba({deep}, 0.84);
  border: 1px solid rgba({aqua}, 0.32);
  border-top: 2px solid rgba({sec}, 0.55);
  border-radius: 6px;
  box-shadow: inset 0 1px 0 rgba({aqua}, 0.18);
}}
window#ronan-launcher .launcher-top-card,
window#ronan-launcher .launcher-col,
window#ronan-launcher .launcher-search-card,
window#kali-launcher .launcher-top-card,
window#kali-launcher .launcher-col,
window#kali-launcher .launcher-search-card {{
  background-color: rgba({deep}, 0.90);
  border: 1px solid rgba({aqua}, 0.34);
  border-top: 2px solid rgba({sec}, 0.55);
  border-radius: 6px;
  box-shadow: none;
}}
window#ronan-db-launcher .launcher-panel,
window#ronan-bsd-launcher .launcher-panel,
window#ronan-nix-launcher .nix-panel {{
  background-color: rgba({deep}, 0.90);
  border: 1px solid rgba({aqua}, 0.34);
  border-top: 2px solid rgba({sec}, 0.55);
  border-radius: 6px;
  box-shadow: none;
}}
window#ronan-db-launcher .launcher-col,
window#ronan-bsd-launcher .launcher-col {{
  background-color: transparent;
  border: none;
  border-right: 1px solid rgba({aqua}, 0.16);
  border-radius: 0;
  box-shadow: none;
}}
.launcher-row,
.launcher-heading,
.nix-row,
.nix-title,
.kali-title {{
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}}
.center-card,
.cal-card,
.lyrics-card,
.cal-notice,
.cal-hol-row,
.qs-profile-card,
.qs-sliders-card,
.media-mini-card,
.mixer-card,
.notif-card,
.qs-tile,
.mode-card,
.pad-status {{
  border-radius: 4px;
  border-color: rgba({aqua}, 0.20);
}}
.qs-tile:hover,
.media-btn:hover,
.nav-arrow:hover,
.cal-nav-btn:hover,
.cal-hol-row:hover {{
  border-color: rgba({sec}, 0.62);
}}
.cal-day {{
  border-radius: 3px;
}}
.cal-day.today {{
  background-color: {t["secondary"]};
  color: {t["bg_deep"]};
  border-color: {t["secondary"]};
}}
.nav-arrow,
.nav-pill,
.today-btn,
.media-btn,
.qs-pill-btn,
.circle-btn,
.media-mini-btn {{
  border-radius: 4px;
}}
.nav-pill.active {{
  background-color: rgba({acc}, 0.24);
  border-color: rgba({sec}, 0.55);
  color: {t["secondary"]};
}}
scale.android-slider trough,
scale.android-slider highlight {{
  border-radius: 3px;
}}
scale.android-slider slider {{
  border-radius: 3px;
}}
.osd-pill {{
  background-color: rgba({deep}, 0.88);
  border: 1px solid rgba({aqua}, 0.42);
  border-top: 1.5px solid rgba({sec}, 0.62);
  border-radius: 5px;
}}
progressbar.osd-bar trough,
progressbar.osd-bar progress {{
  border-radius: 2px;
}}
.notif-toast {{
  background-color: rgba({deep}, 0.88);
  border: 1px solid rgba({aqua}, 0.30);
  border-left: 3px solid {t["aqua"]};
  border-radius: 5px;
}}
.notif-toast.critical {{
  border-left-color: {t["red"]};
  border-color: rgba({red}, 0.45);
}}
.edge-panel {{
  background-color: rgba({deep}, 0.88);
  border: 1px solid rgba({aqua}, 0.36);
  border-radius: 6px 0 0 6px;
}}
.edge-handle-pill {{
  background-color: rgba({aqua}, 0.42);
  border-color: rgba({sec}, 0.45);
  border-radius: 2px;
}}

/* Tactical App Grid / Launchpad */
.launchpad-bg {{
  background-color: rgba({deep}, 0.86);
  border-top: 2px solid rgba({aqua}, 0.55);
  border-bottom: 1px solid rgba({aqua}, 0.35);
}}
.lp-title {{
  color: {t["secondary"]};
  letter-spacing: 1.5px;
}}
.lp-search {{
  background-color: rgba({deep}, 0.72);
  border: 1px solid rgba({aqua}, 0.34);
  border-radius: 4px;
  caret-color: {t["secondary"]};
}}
.lp-search:focus {{
  border-color: {t["secondary"]};
  background-color: rgba({deep}, 0.90);
}}
.lp-action-btn {{
  background-color: rgba({deep}, 0.62);
  border: 1px solid rgba({aqua}, 0.28);
  border-radius: 4px;
}}
.lp-action-btn:hover {{
  border-color: {t["secondary"]};
  background-color: rgba({acc}, 0.24);
}}
.cat-pill {{
  background-color: rgba({deep}, 0.50);
  border: 1px solid rgba({aqua}, 0.20);
  border-radius: 3px;
}}
.cat-pill:hover {{
  border-color: rgba({aqua}, 0.55);
  background-color: rgba({acc}, 0.16);
}}
.cat-pill.active {{
  background-color: {t["secondary"]};
  border-color: {t["secondary"]};
  color: {t["bg_deep"]};
}}
.grid-tile {{
  border-radius: 5px;
  border: 1px solid transparent;
  transition: background-color 60ms linear, border-color 60ms linear;
}}
.grid-tile:hover,
.grid-tile:focus {{
  background-color: rgba({acc}, 0.16);
  border-color: rgba({aqua}, 0.55);
}}
.folder-box {{
  background-color: rgba({deep}, 0.72);
  border: 1px solid rgba({aqua}, 0.30);
  border-radius: 5px;
}}
.folder-box.category-folder {{
  border-color: rgba({sec}, 0.38);
}}
.folder-modal,
.prompt-card {{
  background-color: rgba({deep}, 0.94);
  border: 1px solid rgba({aqua}, 0.42);
  border-top: 2px solid rgba({sec}, 0.65);
  border-radius: 6px;
}}
"""


def _render_vector_hud_gtk_css(t):
    """Tactical Vector HUD translucent glass theme synced with the top bar palette (scoped to ui_style=vector-hud)."""
    deep = hex_to_rgb_css(t["bg_deep"])
    surf = hex_to_rgb_css(t["bg_surface"])
    card = hex_to_rgb_css(t["bg_card"])
    acc = hex_to_rgb_css(t["accent"])
    sec = hex_to_rgb_css(t["secondary"])
    aqua = hex_to_rgb_css(t["aqua"])
    txt = hex_to_rgb_css(t["text"])
    wop = _widget_opacity()
    card_a = max(0.32, min(0.64, wop + 0.08))
    card_hi = max(0.38, min(0.72, card_a + 0.09))
    clock_a = max(0.28, min(0.58, card_a - 0.05))
    return f"""
/* === RONAN SHELL TACTICAL VECTOR-HUD THEME (ui_style=vector-hud) === */
.w-glass-card {{
  background-color: rgba({deep}, {card_a:.2f});
  background-image: linear-gradient(162deg, rgba({surf}, {card_hi:.2f}) 0%, rgba({deep}, {card_a:.2f}) 68%, rgba({acc}, 0.12) 100%);
  border: 1px solid rgba({acc}, 0.36);
  border-top: 1.5px solid rgba({acc}, 0.68);
  border-radius: 3px;
  padding: 12px 15px;
  box-shadow:
    inset 0 1px 0 rgba({txt}, 0.08),
    inset 0 -1px 0 rgba({sec}, 0.18),
    0 6px 20px rgba(0, 0, 0, 0.32);
}}
.w-clock-card {{
  background-color: rgba({deep}, {clock_a:.2f});
  background-image: linear-gradient(155deg, rgba({surf}, {min(0.70, clock_a + 0.10):.2f}) 0%, rgba({deep}, {clock_a:.2f}) 72%, rgba({sec}, 0.11) 100%);
  border: 1px solid rgba({acc}, 0.42);
  border-top: 2px solid rgba({sec}, 0.78);
  border-radius: 3px;
  padding: 13px 16px;
  box-shadow:
    inset 0 1px 0 rgba({sec}, 0.18),
    0 6px 20px rgba(0, 0, 0, 0.30);
}}
.w-time {{
  color: {t["text_bright"]};
  font-family: "JetBrainsMono Nerd Font", "CaskaydiaCove Nerd Font", monospace;
  font-weight: 800;
  letter-spacing: 2.2px;
  text-shadow: 0 0 14px rgba({acc}, 0.35), 0 1px 3px rgba(0, 0, 0, 0.70);
}}
.w-date {{
  color: {t["secondary"]};
  font-family: "JetBrainsMono Nerd Font", "CaskaydiaCove Nerd Font", monospace;
  font-weight: 700;
  letter-spacing: 1.5px;
}}
.w-greet {{
  color: {t["text"]};
  font-family: "JetBrainsMono Nerd Font", "CaskaydiaCove Nerd Font", monospace;
}}
.w-arch-line {{
  color: {t["aqua"]};
  font-family: "JetBrainsMono Nerd Font", "CaskaydiaCove Nerd Font", monospace;
  letter-spacing: 0.7px;
}}
.w-card-hdr {{
  color: {t["secondary"]};
  font-family: "JetBrainsMono Nerd Font", "CaskaydiaCove Nerd Font", monospace;
  font-weight: 700;
  letter-spacing: 1.6px;
  border-bottom: 1px solid rgba({acc}, 0.28);
  padding-bottom: 4px;
}}
.w-cal-today {{
  background-color: {t["accent"]};
  color: {t["text_bright"]};
  border-radius: 2px;
  font-weight: 800;
}}
.w-disk-bar trough,
.w-media-bar trough {{
  border-radius: 2px;
  background-color: rgba({txt}, 0.10);
}}
.w-disk-bar progress,
.w-media-bar progress {{
  border-radius: 2px;
  background-image: linear-gradient(90deg, {t["accent"]}, {t["secondary"]});
}}
.w-ctr-chip,
.w-player-pill,
.w-media-btn,
.w-mini-btn,
.w-action-btn {{
  background-color: rgba({card}, {min(0.84, card_a + 0.18):.2f});
  border: 1px solid rgba({acc}, 0.28);
  border-radius: 2px;
}}
.w-ctr-chip:hover,
.w-player-pill:hover,
.w-media-btn:hover,
.w-mini-btn:hover,
.w-action-btn:hover {{
  border-color: rgba({sec}, 0.78);
  background-color: rgba({acc}, 0.26);
  color: {t["text_bright"]};
}}
.w-player-pill.active {{
  border-color: rgba({sec}, 0.80);
  color: {t["secondary"]};
  background-color: rgba({acc}, 0.24);
}}

/* Vector HUD Translucent Dock synced with Top Bar */
.dock-container {{
  background-color: rgba({deep}, 0.78);
  background-image: linear-gradient(180deg, rgba({surf}, 0.84) 0%, rgba({deep}, 0.80) 100%);
  border: 1px solid rgba({acc}, 0.44);
  border-top: 2px solid rgba({acc}, 0.80);
  border-bottom: 1.5px solid rgba({sec}, 0.55);
  border-radius: 4px;
  box-shadow:
    inset 0 1px 0 rgba({txt}, 0.10),
    0 6px 22px rgba(0, 0, 0, 0.46);
  padding: 2px 7px;
}}
.dock-sep {{
  background-color: rgba({acc}, 0.45);
}}
.dock-item {{
  background-color: rgba({card}, 0.55);
  border: 1px solid rgba({acc}, 0.22);
  border-radius: 3px;
}}
.dock-item:hover {{
  background-color: rgba({acc}, 0.28);
  border-color: rgba({sec}, 0.88);
  box-shadow: inset 0 0 8px rgba({acc}, 0.25);
}}
.dock-dot {{
  min-width: 6px;
  min-height: 3px;
  border-radius: 1px;
}}
.dock-dot.running {{
  background-color: {t["accent"]};
}}
.dock-dot.focused {{
  min-width: 18px;
  background-color: {t["secondary"]};
}}
.android-nav-btn {{
  color: {t["text"]};
  background-color: rgba({card}, 0.60);
  background-image: none;
  border: 1px solid rgba({acc}, 0.26);
  border-radius: 3px;
}}

/* Vector HUD Popups, Quick Settings, Launchers & Prompts */
.center-popup,
.qs-popup,
.wifi-popup,
.bt-popup {{
  background-color: rgba({deep}, 0.82);
  border: 1px solid rgba({acc}, 0.40);
  border-top: 2px solid rgba({sec}, 0.72);
  border-radius: 4px;
  box-shadow: inset 0 1px 0 rgba({txt}, 0.08), 0 8px 26px rgba(0, 0, 0, 0.45);
}}
window#ronan-launcher .launcher-top-card,
window#ronan-launcher .launcher-col,
window#ronan-launcher .launcher-search-card,
window#kali-launcher .launcher-top-card,
window#kali-launcher .launcher-col,
window#kali-launcher .launcher-search-card,
window#ronan-db-launcher .launcher-panel,
window#ronan-bsd-launcher .launcher-panel,
window#ronan-nix-launcher .nix-panel {{
  background-color: rgba({deep}, 0.86);
  border: 1px solid rgba({acc}, 0.42);
  border-top: 2px solid rgba({sec}, 0.72);
  border-radius: 4px;
  box-shadow: 0 8px 24px rgba(0, 0, 0, 0.45);
}}
.center-card,
.cal-card,
.lyrics-card,
.cal-notice,
.cal-hol-row,
.qs-profile-card,
.qs-sliders-card,
.media-mini-card,
.mixer-card,
.notif-card,
.qs-tile,
.mode-card,
.pad-status {{
  border-radius: 3px;
  border-color: rgba({acc}, 0.24);
}}
.qs-tile:hover,
.media-btn:hover,
.nav-arrow:hover,
.cal-nav-btn:hover,
.cal-hol-row:hover {{
  border-color: rgba({sec}, 0.75);
}}
.cal-day {{
  border-radius: 2px;
}}
.cal-day.today {{
  background-color: {t["accent"]};
  color: {t["text_bright"]};
  border-color: {t["secondary"]};
}}
.prompt-card {{
  background-color: rgba({deep}, 0.90);
  border: 1px solid rgba({acc}, 0.46);
  border-top: 2px solid rgba({sec}, 0.75);
  border-radius: 4px;
}}
"""


def _render_sky_glass_widget_css(t):
    """Soft 'Skybound Glass' desktop-widget overrides (Cloud Glass, translucent) for skybound-duo."""
    wop = _widget_opacity()
    card_a = max(0.10, min(0.75, wop * 0.78))
    clock_a = max(0.08, min(0.70, wop * 0.68))
    return f"""
/* === RONAN SHELL SKYBOUND GLASS DESKTOP WIDGETS (Cloud Glass) === */
.w-glass-card {{
  background-color: rgba(203, 219, 236, {card_a:.2f});
  border: 1px solid rgba(255, 255, 255, 0.34);
  border-radius: 18px;
  padding: 13px 16px;
  box-shadow: 0 6px 18px rgba(27, 34, 51, 0.16), inset 0 1px 0 rgba(255, 255, 255, 0.30);
}}
.w-clock-card {{
  background-color: rgba(203, 219, 236, {clock_a:.2f});
  border: 1px solid rgba(255, 255, 255, 0.32);
  border-radius: 18px;
  padding: 13px 16px;
  box-shadow: 0 6px 18px rgba(27, 34, 51, 0.14), inset 0 1px 0 rgba(255, 255, 255, 0.28);
}}
.w-time {{
  color: #1b2233;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 44px;
  font-weight: 700;
  letter-spacing: 0;
}}
.w-date {{
  color: #8a5310;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  letter-spacing: 0.4px;
}}
.w-greet {{
  color: #174f85;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
}}
.w-arch-line {{
  color: #33415c;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10.5px;
  letter-spacing: 0.2px;
}}
.w-card-hdr {{
  color: #1b2233;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
  letter-spacing: 0.2px;
  padding-bottom: 2px;
}}
.w-sub {{
  color: #33415c;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10.5px;
}}
.w-val {{
  color: #1b2233;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}}
.w-cal-dow {{
  color: #8a5310;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: bold;
}}
.w-cal-day {{
  color: #1b2233;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10.5px;
  padding: 2px 0;
}}
.w-cal-today {{
  background-color: #3f8fd8;
  color: #ffffff;
  border-radius: 99px;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
  padding: 1px 0;
  margin: 1px 5px;
}}
.w-disk-bar trough,
.w-media-bar trough {{
  min-height: 6px;
  border-radius: 99px;
  background-color: rgba(27, 34, 51, 0.14);
}}
.w-disk-bar progress,
.w-media-bar progress {{
  min-height: 6px;
  border-radius: 99px;
  background-image: linear-gradient(90deg, #3f8fd8, #c9822a);
}}
.w-ctr-pill {{
  background-color: rgba(255, 255, 255, 0.14);
  border: 1px solid rgba(27, 34, 51, 0.14);
  border-radius: 99px;
  padding: 3px 10px;
  color: #43506b;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10px;
}}
.w-ctr-pill.up {{
  border-color: rgba(46, 125, 82, 0.45);
  background-color: rgba(46, 125, 82, 0.12);
  color: #2e7d52;
}}
.w-track {{
  color: #1b2233;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 13px;
  font-weight: bold;
}}
.w-artist {{
  color: #43506b;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10.5px;
}}
.w-media-btn {{
  background-color: rgba(255, 255, 255, 0.15);
  border: 1px solid rgba(27, 34, 51, 0.14);
  border-radius: 99px;
  color: #1b2233;
}}
.w-media-btn:hover {{
  background-color: rgba(63, 143, 216, 0.18);
  border-color: rgba(63, 143, 216, 0.55);
  color: #2f6fae;
}}
.w-proc-row {{
  color: #1b2233;
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 10.5px;
}}
.w-action-btn {{
  background-color: rgba(255, 255, 255, 0.15);
  border: 1px solid rgba(27, 34, 51, 0.14);
  border-radius: 14px;
  color: #1b2233;
}}
.w-action-btn:hover {{
  background-color: rgba(63, 143, 216, 0.18);
  border-color: rgba(63, 143, 216, 0.55);
  color: #2f6fae;
}}
.w-lyrics-box {{
  border-top: 1px solid rgba(27, 34, 51, 0.12);
}}
.w-lyric-dim {{
  color: rgba(51, 65, 92, 0.72);
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 10px;
}}
.w-lyric-cur {{
  color: #c9822a;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}}
.w-lyric-meta {{
  color: rgba(67, 80, 107, 0.80);
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
  font-size: 9px;
  font-weight: bold;
}}
.w-player-pill {{
  background-color: rgba(255, 255, 255, 0.12);
  border: 1px solid rgba(27, 34, 51, 0.14);
  border-radius: 99px;
  color: #43506b;
  font-family: "CaskaydiaCove Nerd Font", sans-serif;
}}
.w-player-pill:hover {{
  background-color: rgba(63, 143, 216, 0.14);
  color: #1b2233;
}}
.w-player-pill.active {{
  background-color: rgba(63, 143, 216, 0.20);
  border-color: rgba(63, 143, 216, 0.55);
  color: #2f6fae;
}}
.w-player-pill.pinned {{
  background-color: rgba(46, 125, 82, 0.16);
  border-color: rgba(46, 125, 82, 0.45);
  color: #2e7d52;
}}
.w-mini-btn {{
  background-color: rgba(255, 255, 255, 0.20);
  border: 1px solid rgba(27, 34, 51, 0.14);
  border-radius: 99px;
  color: #43506b;
}}
.w-mini-btn:hover {{
  background-color: rgba(63, 143, 216, 0.18);
  border-color: rgba(63, 143, 216, 0.55);
  color: #2f6fae;
}}
"""


def _render_waybar_split_tone_css(t):
    """Option A: Full-Transparent Frameless Adaptive Waybar matching diagonal split wallpapers (scoped to waybar_split_tone=true)."""
    acc = t.get("accent", "#3b82f6")
    acc_dark = t.get("accent_dark", acc)
    acc_rgb = hex_to_rgb_css(acc)
    sec = t.get("secondary", acc)
    bg_deep = t.get("bg_deep", "#0b0e14")
    dark_shadow = "0 0 3px rgba(0, 0, 0, 0.98), 0 0 6px rgba(0, 0, 0, 0.90), 0 1px 2px rgba(0, 0, 0, 0.98)"
    light_shadow = "0 0 4px rgba(255, 255, 255, 0.96), 0 0 8px rgba(255, 255, 255, 0.88)"
    return f"""
/* === RONAN SHELL ADAPTIVE SPLIT-TONE WAYBAR — OPTION A FULL TRANSPARENT (waybar_split_tone=true) === */
window#waybar,
.modules-left,
.modules-center,
.modules-right {{
  background: transparent;
}}
#custom-sep-accent-out,
#custom-sep-s1-in,
#custom-sep-s1-out,
#custom-sep-s2-in,
#custom-sep-s2-out,
#custom-sep-s3-in,
#custom-sep-s3-out,
#custom-sep-s4-in,
#custom-sep-s4-out,
#custom-sep-c-in,
#custom-sep-c-out,
#custom-sep-r1-in,
#custom-sep-r1-out,
#custom-sep-r2-in {{
  background: transparent;
  min-width: 6px;
  margin-right: 0;
}}
/* Left dark zone */
#custom-launcher {{
  background: transparent;
  color: {acc};
  font-weight: 800;
  text-shadow: 0 0 4px rgba(0, 0, 0, 0.95);
}}
#custom-launcher:hover {{
  background: transparent;
  color: {sec};
  border-bottom: 2px solid {acc};
}}
#custom-db-apps,
#custom-nix-apps,
#custom-bsd-apps,
#custom-kali-apps {{
  background: transparent;
  color: #f4f7fc;
  text-shadow: 0 0 3px rgba(0, 0, 0, 0.95), 0 1px 2px rgba(0, 0, 0, 0.95);
}}
#custom-db-apps.stopped,
#custom-nix-apps.stopped,
#custom-bsd-apps.stopped,
#custom-kali-apps.stopped {{
  background: transparent;
  color: #b8c4d9;
}}
#custom-db-apps:hover,
#custom-nix-apps:hover,
#custom-bsd-apps:hover,
#custom-kali-apps:hover {{
  background: transparent;
  color: {acc};
}}
/* Diagonal boundary — Workspaces compact micro-chips */
#workspaces {{
  background: transparent;
}}
#workspaces button {{
  background: rgba(10, 12, 18, 0.48);
  color: #eef3fb;
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 3px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.95);
}}
#workspaces button:hover {{
  background: rgba({acc_rgb}, 0.35);
  color: #ffffff;
  border-color: rgba({acc_rgb}, 0.72);
}}
#workspaces button.active,
#workspaces button.focused {{
  background: {acc};
  color: {bg_deep};
  border-color: {acc};
  font-weight: 800;
  text-shadow: none;
}}
/* Media player — single seamless translucent dark micro-chip over zebra stripes */
#custom-media-prev,
#custom-media-play,
#custom-media-next,
#custom-media-repeat,
#custom-media-bar {{
  background: rgba(10, 12, 18, 0.74);
  border-top: 1px solid rgba(255, 255, 255, 0.15);
  border-bottom: 1px solid rgba(255, 255, 255, 0.15);
  margin: 2px 0;
  color: #f4f7fc;
  text-shadow: 0 1px 1px rgba(0, 0, 0, 0.75);
}}
#custom-media-prev {{
  border-left: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 4px 0 0 4px;
  padding: 0 5px 0 8px;
}}
#custom-media-play {{
  color: {acc};
}}
#custom-media-play.idle {{
  color: #8c98ad;
}}
#custom-media-repeat {{
  color: {acc};
}}
#custom-media-repeat.off,
#custom-media-repeat.idle {{
  color: #8c98ad;
}}
#custom-media-bar {{
  border-right: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 0 4px 4px 0;
  padding: 0 9px 0 5px;
  color: #e6edf8;
  font-weight: 700;
}}
#custom-media-bar.playing {{
  color: {acc};
  font-weight: 700;
}}
#custom-media-bar.idle {{
  color: #8c98ad;
}}
/* Center bright white zone */
#clock {{
  background: transparent;
  color: #111520;
  font-weight: 800;
  letter-spacing: 0.6px;
  text-shadow: 0 0 4px rgba(255, 255, 255, 0.96), 0 1px 6px rgba(255, 255, 255, 0.90);
}}
#clock:hover {{
  color: {acc_dark};
}}
#taskbar {{
  background: transparent;
}}
#taskbar button:hover {{
  background: rgba({acc_rgb}, 0.14);
  border-radius: 3px;
}}
#taskbar button.active {{
  background: rgba({acc_rgb}, 0.16);
  border-bottom: 2px solid {acc};
  border-radius: 3px;
}}
/* Right dark zone — floating text/icons, except sysinfo micro-chip */
#pulseaudio,
#bluetooth,
#battery,
#custom-network {{
  background: transparent;
  color: #f4f7fc;
  text-shadow: {dark_shadow};
}}
#custom-sysinfo {{
  background: rgba(10, 12, 18, 0.74);
  border: 1px solid rgba(255, 255, 255, 0.15);
  border-radius: 4px;
  margin: 2px 5px 2px 0;
  padding: 0 8px;
  color: #f4f7fc;
  text-shadow: 0 1px 1px rgba(0, 0, 0, 0.75);
}}
#custom-sysinfo.warm {{
  color: {sec};
}}
#custom-sysinfo.hot {{
  color: {t.get("red", "#ef5b6c")};
}}
#pulseaudio {{
  color: {acc};
}}
#pulseaudio.muted {{
  color: #9aa7bd;
}}
#bluetooth {{
  color: #e6edf8;
}}
#bluetooth.connected {{
  color: {sec};
}}
/* Far right corner — floating avatar & arrow only */
#custom-profile {{
  background-color: transparent;
  border-radius: 999px;
}}
#custom-quick-settings {{
  background: transparent;
  color: {acc};
  text-shadow: 0 0 4px rgba(0, 0, 0, 0.95);
}}
#custom-quick-settings:hover {{
  color: {sec};
}}
"""


def render_waybar_css(theme, bar_pos="top", bar_opacity=0.78, plugin_bar_modules=None):
    """Render complete Waybar style.css using the active theme palette."""
    t = theme or get_theme()
    pos = bar_pos if bar_pos in ("top", "bottom", "left", "right") else "top"
    vertical = pos in ("left", "right")
    # Prefer the Modern Slanted Segmented Bar template so theme switches never revert Waybar to legacy layouts.
    if not vertical:
        slanted_candidates = (
            "/home/ronancalloway/Ronan-Shell-Workspace/waybar/style.css",
            os.path.expanduser("~/.config/waybar/style.slanted.css"),
        )
        for tpl in slanted_candidates:
            try:
                if os.path.isfile(tpl):
                    with open(tpl, "r", encoding="utf-8") as fh:
                        raw = fh.read()
                    if "Modern Slanted Segmented Bar" in raw:
                        acc = t.get("accent") or "#f5bf56"
                        if t.get("id") == "rayin-rpg":
                            if acc.lower() != "#f5bf56":
                                acc_rgb = hex_to_rgb_css(acc)
                                raw = raw.replace("rgba(245, 191, 86,", f"rgba({acc_rgb},")
                                raw = raw.replace("#f5bf56", acc)
                            return raw
                        surf_rgb = hex_to_rgb_css(t["bg_surface"])
                        card_rgb = hex_to_rgb_css(t["bg_card"])
                        deep_rgb = hex_to_rgb_css(t["bg_deep"])
                        acc_rgb = hex_to_rgb_css(acc)
                        hex_map = {
                            "#f5bf56": acc,
                            "#ffe084": t["tertiary"],
                            "#141210": t["bg_deep"],
                            "#f5f1e6": t["text"],
                            "#faf6eb": t["text_bright"],
                            "#e2d8c5": t["subtext_hi"],
                            "#d6ceb8": t["subtext_hi"],
                            "#c4bba8": t["subtext"],
                            "#b8ae9c": t["muted"],
                            "#8c8270": t["dim"],
                            "#7a7060": t["dim"],
                            "#6e6658": t["dim"],
                            "#e2b88f": t["secondary"],
                            "#a9d19b": t["green"],
                            "#d46a5f": t["red"],
                            "#e07a6f": t["red"],
                        }
                        rgba_map = {
                            (29, 26, 22): surf_rgb,
                            (42, 37, 30): card_rgb,
                            (20, 18, 16): deep_rgb,
                            (245, 191, 86): acc_rgb,
                        }
                        def _recolor_slanted(match):
                            tok = match.group(0)
                            if tok.startswith("#"):
                                return hex_map.get(tok.lower(), tok)
                            nums = tuple(int(x) for x in re.findall(r"\d{1,3}", tok)[:3])
                            if nums in rgba_map:
                                return f"rgba({rgba_map[nums]},"
                            return tok
                        rendered = _CSS_TOKEN_RE.sub(_recolor_slanted, raw)
                        if t.get("waybar_split_tone"):
                            rendered = rendered + "\n" + _render_waybar_split_tone_css(t)
                        return rendered
            except OSError:
                pass
    # Always preserve Modern Slanted Segmented Bar; fall back directly to generated CSS only for vertical bars or missing template.
    alpha = max(0.35, min(0.98, float(bar_opacity)))
    border_prop = {
        "top": "border-bottom",
        "bottom": "border-top",
        "left": "border-right",
        "right": "border-left",
    }[pos]
    inset_shadow = {
        "top": "inset 0 -1px 0 rgba(255, 255, 255, 0.06)",
        "bottom": "inset 0 1px 0 rgba(255, 255, 255, 0.06)",
        "left": "inset -1px 0 0 rgba(255, 255, 255, 0.06)",
        "right": "inset 1px 0 0 rgba(255, 255, 255, 0.06)",
    }[pos]

    surf_rgb = hex_to_rgb_css(t["bg_surface"])
    card_rgb = hex_to_rgb_css(t["bg_card"])
    alt_rgb = hex_to_rgb_css(t["bg_card_alt"])
    muted_rgb = hex_to_rgb_css(t["bg_muted"])
    text_rgb = hex_to_rgb_css(t["text"])
    acc_rgb = hex_to_rgb_css(t["accent"])
    aqua_rgb = hex_to_rgb_css(t["aqua"])
    blue_rgb = hex_to_rgb_css(t["blue"])
    red_rgb = hex_to_rgb_css(t["red"])
    avatar_path = os.path.expanduser("~/.cache/ronan-shell/avatar-circle.png")

    base_font = "10.5px" if vertical else "11.5px"
    mod_min_w = ""
    mod_pad = "4px 0" if vertical else "0 6px"
    mod_margin = "1px 3px" if vertical else "3px 1px"
    pill_pad = "7px 0" if vertical else "0 8px"
    sysmon_pad = "8px 0" if vertical else "0 10px"
    sysmon_font = "10.5px" if vertical else "11.5px"
    hermes_pad = "8px 0" if vertical else "0 10px"
    hermes_font = "10.5px" if vertical else "11.5px"
    launcher_font = "10.5px" if vertical else "11.5px"
    ws_margin = "2px 2px" if vertical else "3px 2px"
    ws_pad = "2px 1px" if vertical else "0 2px"
    ws_radius = "99px"
    ws_min_w = ""
    ws_btn_w = "0"
    ws_btn_h = "18px"
    ws_btn_pad = "1px 5px" if vertical else "0 5px"
    ws_btn_margin = "1.5px 1px" if vertical else "2px 1.5px"
    ws_btn_radius = "99px"
    clock_pad = "6px 0" if vertical else "0 8px"
    clock_font = "10.5px" if vertical else "11.5px"
    bat_pad = "5px 0" if vertical else "0 6px"
    bat_font = "10.5px" if vertical else "11.5px"
    net_pad = "4px 0" if vertical else "0 7px"
    qs_pad = "4px 0" if vertical else "0 6px"
    prof_w = "26px" if vertical else "30px"
    prof_h = "26px" if vertical else "26px"
    prof_pad = "2px 0" if vertical else "0 3px"
    prof_sz = "25px 25px"

    lines = [
        f"@define-color base {t['bg_card']};",
        f"@define-color surface0 {t['bg_card_alt']};",
        f"@define-color surface1 {t['bg_hover']};",
        f"@define-color text {t['text']};",
        f"@define-color subtext0 {t['subtext']};",
        f"@define-color mauve {t['accent']};",
        f"@define-color pink {t['secondary']};",
        f"@define-color lavender {t['tertiary']};",
        f"@define-color sky {t['aqua']};",
        "",
        "* {",
        '  font-family: "JetBrainsMono Nerd Font", sans-serif;',
        f"  font-size: {base_font};",
        "  font-weight: 600;",
        "  min-width: 0;",
        "  min-height: 0;",
        "}",
        "",
        "window#waybar {",
        f"  background: rgba({surf_rgb}, {alpha:.2f});",
        "  color: @text;",
        f"  {border_prop}: 1px solid rgba({acc_rgb}, 0.28);",
        f"  box-shadow: {inset_shadow};",
        "}",
        "",
        ".modules-left {",
        f"  margin: {'8px 0' if vertical else '0 8px'};",
        "}",
        ".modules-center {",
        f"  margin: {'6px 0' if vertical else '0 8px'};",
        "}",
        ".modules-right {",
        f"  margin: {'8px 0' if vertical else '0 8px'};",
        "}",
        "",
        "#custom-launcher,",
        "#custom-db-apps,",
        "#custom-nix-apps,",
        "#custom-bsd-apps,",
        "#custom-kali-apps,",
        "#custom-sysmon,",
        "#custom-hermes,",
        "#network,",
        "#custom-network,",
        "#bluetooth,",
        "#pulseaudio,",
        "#clock,",
        "#battery,",
        "#custom-profile,",
        "#custom-quick-settings {",
        f"  {mod_min_w.rstrip()}" if mod_min_w else "",
        f"  padding: {mod_pad};",
        f"  margin: {mod_margin};",
        "  border-radius: 6px;",
        "  background: transparent;",
        "  color: @text;",
        "  transition: background-color 150ms ease, color 150ms ease;",
        "}",
        "",
        "#custom-launcher {",
        f"  background: rgba({acc_rgb}, 0.18);",
        "  color: @mauve;",
        f"  padding: {pill_pad};",
        f"  font-size: {launcher_font};",
        "}",
        "",
        "#custom-db-apps {",
        f"  background: rgba({aqua_rgb}, 0.16);",
        "  color: @sky;",
        f"  padding: {pill_pad};",
        "}",
        "",
        "#custom-nix-apps {",
        f"  background: rgba({blue_rgb}, 0.16);",
        f"  color: {t['blue']};",
        f"  padding: {pill_pad};",
        "}",
        "",
        "#custom-nix-apps.stopped {",
        f"  background: rgba({muted_rgb}, 0.25);",
        "  color: @subtext0;",
        "}",
        "",
        "#custom-bsd-apps {",
        f"  background: rgba({red_rgb}, 0.16);",
        f"  color: {t['red']};",
        f"  padding: {pill_pad};",
        "}",
        "",
        "#custom-bsd-apps.stopped {",
        f"  background: rgba({muted_rgb}, 0.25);",
        "  color: @subtext0;",
        "}",
        "",
        "#custom-kali-apps {",
        f"  background: rgba({blue_rgb}, 0.18);",
        f"  color: {t['blue']};",
        f"  padding: {pill_pad};",
        "}",
        "",
        "#custom-kali-apps.stopped {",
        f"  background: rgba({muted_rgb}, 0.25);",
        "  color: @subtext0;",
        "}",
        "",
        "#workspaces {",
        f"  {ws_min_w.rstrip()}" if ws_min_w else "",
        f"  margin: {ws_margin};",
        f"  padding: {ws_pad};",
        f"  background: rgba({alt_rgb}, 0.48);",
        f"  border: 1px solid rgba({text_rgb}, 0.10);",
        f"  border-radius: {ws_radius};",
        "}",
        "",
        "#workspaces button {",
        "  all: unset;",
        f"  min-width: {ws_btn_w};",
        f"  min-height: {ws_btn_h};",
        f"  padding: {ws_btn_pad};",
        f"  margin: {ws_btn_margin};",
        f"  border-radius: {ws_btn_radius};",
        "  background: transparent;",
        "  color: @subtext0;",
        "  font-size: 10.5px;",
        "  font-weight: 700;",
        "  transition: background-color 150ms ease, color 150ms ease;",
        "}",
        "",
        "#workspaces button label {",
        "  padding: 0;",
        "  margin: 0;",
        "}",
        "",
        "#workspaces button:hover {",
        f"  background: rgba({acc_rgb}, 0.22);",
        "  color: @text;",
        "}",
        "",
        "#workspaces button.active {",
        "  background: @mauve;",
        f"  color: {t['bg_deep']};",
        "}",
        "",
        "#workspaces button.urgent {",
        f"  background: {t['red']};",
        f"  color: {t['bg_deep']};",
        "}",
        "",
        "#custom-sysmon {",
        f"  background: rgba({alt_rgb}, 0.48);",
        f"  border: 1px solid rgba({text_rgb}, 0.10);",
        f"  color: {t['green']};",
        f"  font-size: {sysmon_font};",
        f"  padding: {sysmon_pad};",
        "}",
        "",
        "#custom-sysmon.warm {",
        f"  color: {t['secondary']};",
        "}",
        "",
        "#custom-sysmon.critical {",
        f"  color: {t['red']};",
        "}",
        "",
        "#custom-hermes {",
        f"  background: rgba({acc_rgb}, 0.14);",
        f"  border: 1px solid rgba({acc_rgb}, 0.28);",
        "  color: @mauve;",
        f"  font-size: {hermes_font};",
        f"  padding: {hermes_pad};",
        "}",
        "",
        "#custom-hermes.stopped {",
        "  color: @subtext0;",
        f"  border-color: rgba({text_rgb}, 0.12);",
        "}",
        "",
        "#custom-hermes:hover {",
        f"  background: rgba({acc_rgb}, 0.26);",
        "  color: @text;",
        "}",
        "",
        "#network,",
        "#custom-network {",
        "  color: @lavender;",
        f"  padding: {net_pad};",
        "}",
        "",
        "#network.disconnected,",
        "#network.disabled,",
        "#custom-network.disconnected,",
        "#custom-network.disabled {",
        f"  color: {t['red']};",
        "}",
        "",
        "#custom-network.no-internet,",
        "#custom-network.portal {",
        f"  color: {t['secondary']};",
        "}",
        "",
        "#bluetooth {",
        "  color: @sky;",
        "}",
        "",
        "#pulseaudio {",
        "  color: @pink;",
        "}",
        "",
        "#clock {",
        "  color: @text;",
        "  font-weight: 700;",
        f"  font-size: {clock_font};",
        f"  padding: {clock_pad};",
        "}",
        "",
        "#battery {",
        f"  color: {t['text']};",
        f"  font-size: {bat_font};",
        f"  padding: {bat_pad};",
        "}",
        "",
        "#battery.charging,",
        "#battery.plugged {",
        f"  color: {t['green']};",
        "}",
        "",
        "#battery.warning:not(.charging) {",
        f"  color: {t['secondary']};",
        "}",
        "",
        "#battery.critical:not(.charging) {",
        f"  color: {t['red']};",
        "}",
        "",
        "#custom-profile {",
        "  color: @text;",
        f"  min-width: {prof_w};",
        f"  min-height: {prof_h};",
        f"  padding: {prof_pad};",
        f'  background-image: url("{avatar_path}");',
        "  background-repeat: no-repeat;",
        f"  background-size: {prof_sz};",
        "  background-position: center;",
        "}",
        "",
        "#custom-quick-settings {",
        "  color: @mauve;",
        f"  padding: {qs_pad};",
        "}",
        "",
        "#custom-launcher:hover {",
        f"  background: rgba({acc_rgb}, 0.30);",
        "  color: @text;",
        "}",
        "",
        "#custom-db-apps:hover {",
        f"  background: rgba({aqua_rgb}, 0.28);",
        "  color: @text;",
        "}",
        "",
        "#custom-bsd-apps:hover {",
        f"  background: rgba({red_rgb}, 0.28);",
        "  color: @text;",
        "}",
        "",
        "#custom-kali-apps:hover {",
        f"  background: rgba({blue_rgb}, 0.30);",
        "  color: @text;",
        "}",
        "",
        "#custom-sysmon:hover,",
        "#network:hover,",
        "#custom-network:hover,",
        "#bluetooth:hover,",
        "#pulseaudio:hover,",
        "#clock:hover,",
        "#battery:hover,",
        "#custom-profile:hover,",
        "#custom-quick-settings:hover {",
        f"  background: rgba({text_rgb}, 0.12);",
        "  color: @text;",
        "}",
        "",
        "tooltip {",
        f"  background: rgba({card_rgb}, 0.94);",
        "  color: @text;",
        f"  border: 1px solid rgba({acc_rgb}, 0.36);",
        "  border-radius: 9px;",
        "}",
        "",
        "tooltip label {",
        "  color: @text;",
        "  padding: 2px 4px;",
        "}",
    ]

    if plugin_bar_modules:
        lines.append("")
        lines.append("/* === RONAN PLUGINS === */")
        for pmod in plugin_bar_modules:
            sel = f"#custom-plugin-{pmod['id']}"
            lines.append(
                f"{sel} {{\n"
                f"  background: rgba({alt_rgb}, 0.56);\n"
                f"  border: 1px solid rgba({text_rgb}, 0.12);\n"
                "  border-radius: 7px;\n"
                "  padding: 0 9px;\n"
                "  margin: 4px 2px;\n"
                "  color: @mauve;\n"
                "}\n"
                f"{sel}:hover {{\n"
                f"  background: rgba({text_rgb}, 0.12);\n"
                "  color: @text;\n"
                "}"
            )
    if t.get("ui_style") == "cyber-hud" and not vertical:
        deep_rgb = hex_to_rgb_css(t["bg_deep"])
        sec_rgb = hex_to_rgb_css(t["secondary"])
        lines.extend(
            [
                "",
                "/* === RONAN SHELL LUNAR CYBER-HUD SPLIT WAYBAR (moonlit-pack only) === */",
                "window#waybar {",
                "  background: transparent;",
                "  border: none;",
                "  box-shadow: none;",
                "}",
                ".modules-left,",
                ".modules-right {",
                f"  background: rgba({deep_rgb}, 0.84);",
                f"  border: 1px solid rgba({aqua_rgb}, 0.30);",
                f"  border-bottom: 1.5px solid rgba({acc_rgb}, 0.58);",
                "  border-radius: 4px;",
                "  margin: 3px 6px 0 6px;",
                "  padding: 0 4px;",
                "}",
                ".modules-center {",
                f"  background: rgba({deep_rgb}, 0.78);",
                f"  border: 1px solid rgba({sec_rgb}, 0.34);",
                f"  border-bottom: 1.5px solid rgba({sec_rgb}, 0.65);",
                "  border-radius: 4px;",
                "  margin: 3px 6px 0 6px;",
                "  padding: 0 6px;",
                "}",
                "#custom-launcher,",
                "#custom-db-apps,",
                "#custom-nix-apps,",
                "#custom-bsd-apps,",
                "#custom-kali-apps,",
                "#workspaces,",
                "#custom-sysmon,",
                "#custom-hermes,",
                "#clock,",
                "#network,",
                "#custom-network,",
                "#bluetooth,",
                "#pulseaudio,",
                "#battery,",
                "#custom-profile,",
                "#custom-quick-settings {",
                "  border-radius: 3px;",
                "}",
                "#clock {",
                f"  color: {t['secondary']};",
                "  letter-spacing: 0.8px;",
                "}",
                "#workspaces button {",
                "  border-radius: 2px;",
                "}",
                "#workspaces button.focused {",
                f"  background: {t['secondary']};",
                f"  color: {t['bg_deep']};",
                "}",
                "tooltip {",
                f"  background: rgba({deep_rgb}, 0.94);",
                f"  border: 1px solid rgba({aqua_rgb}, 0.45);",
                "  border-radius: 4px;",
                "}",
            ]
        )
    elif t.get("ui_style") == "vector-hud" and not vertical:
        deep_rgb = hex_to_rgb_css(t["bg_deep"])
        surf_rgb = hex_to_rgb_css(t["bg_surface"])
        sec_rgb = hex_to_rgb_css(t["secondary"])
        bar_a = max(0.58, min(0.86, float(alpha)))
        center_a = max(0.52, min(0.82, bar_a - 0.05))
        lines.extend(
            [
                "",
                "/* === RONAN SHELL TACTICAL VECTOR-HUD SPLIT WAYBAR === */",
                "window#waybar {",
                "  background: transparent;",
                "  border: none;",
                "  box-shadow: none;",
                "}",
                ".modules-left,",
                ".modules-right {",
                f"  background: linear-gradient(180deg, rgba({surf_rgb}, {min(0.90, bar_a + 0.06):.2f}), rgba({deep_rgb}, {bar_a:.2f}));",
                f"  border: 1px solid rgba({acc_rgb}, 0.38);",
                f"  border-bottom: 2px solid rgba({acc_rgb}, 0.82);",
                "  border-radius: 3px;",
                "  margin: 3px 6px 0 6px;",
                "  padding: 0 5px;",
                "}",
                ".modules-center {",
                f"  background: linear-gradient(180deg, rgba({surf_rgb}, {min(0.88, center_a + 0.06):.2f}), rgba({deep_rgb}, {center_a:.2f}));",
                f"  border: 1px solid rgba({sec_rgb}, 0.42);",
                f"  border-bottom: 2px solid rgba({sec_rgb}, 0.85);",
                "  border-radius: 3px;",
                "  margin: 3px 6px 0 6px;",
                "  padding: 0 8px;",
                "}",
                "#custom-launcher,",
                "#custom-db-apps,",
                "#custom-nix-apps,",
                "#custom-bsd-apps,",
                "#custom-kali-apps,",
                "#workspaces,",
                "#custom-sysmon,",
                "#custom-hermes,",
                "#clock,",
                "#network,",
                "#custom-network,",
                "#bluetooth,",
                "#pulseaudio,",
                "#battery,",
                "#custom-profile,",
                "#custom-quick-settings {",
                "  border-radius: 2px;",
                "}",
                "#clock {",
                f"  color: {t['secondary']};",
                "  font-weight: 700;",
                "  letter-spacing: 0.9px;",
                "}",
                "#workspaces button {",
                "  border-radius: 2px;",
                "}",
                "#workspaces button.focused {",
                f"  background: {t['accent']};",
                f"  color: {t['text_bright']};",
                "}",
                "tooltip {",
                f"  background: rgba({deep_rgb}, 0.92);",
                f"  border: 1px solid rgba({acc_rgb}, 0.50);",
                "  border-radius: 3px;",
                "}",
            ]
        )

    return "\n".join(lines) + "\n"


def _replace_css_rule_color(css, selector, prop, new_val):
    """Replace a color property inside a specific CSS selector block without changing layout or fonts."""
    pat = re.compile(rf"({re.escape(selector)}\s*\{{)([^}}]*)(\}})", re.DOTALL)

    def _patch(match):
        body = match.group(2)
        if prop == "border":
            body = re.sub(
                r"(border\s*:\s*[^;]*?)(#[0-9a-fA-F]{6}|rgba\([^)]+\))",
                rf"\g<1>{new_val}",
                body,
                count=1,
            )
        else:
            body = re.sub(
                rf"((?<![-\w]){re.escape(prop)}\s*:\s*)([^;]+)",
                rf"\g<1>{new_val}",
                body,
                count=1,
            )
        return match.group(1) + body + match.group(3)

    return pat.sub(_patch, css, count=1)


def apply_wofi_theme(theme):
    path = os.path.expanduser("~/.config/wofi/style.css")
    if not os.path.isdir(os.path.dirname(os.path.realpath(path))):
        return
    card_rgb = hex_to_rgb_css(theme["bg_card"])
    alt_rgb = hex_to_rgb_css(theme["bg_card_alt"])
    acc_rgb = hex_to_rgb_css(theme["accent"])
    sec_rgb = hex_to_rgb_css(theme["secondary"])
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                css = fh.read()
        except OSError:
            return
        css = _replace_css_rule_color(css, "window", "background-color", f"rgba({card_rgb}, 0.90)")
        css = _replace_css_rule_color(css, "window", "color", theme["text"])
        css = _replace_css_rule_color(css, "window", "border", f"rgba({acc_rgb}, 0.36)")
        css = _replace_css_rule_color(css, "#input", "background-color", f"rgba({alt_rgb}, 0.88)")
        css = _replace_css_rule_color(css, "#input", "color", theme["text"])
        css = _replace_css_rule_color(css, "#input", "border", f"rgba({sec_rgb}, 0.35)")
        css = _replace_css_rule_color(css, "#entry", "color", theme["text"])
        css = _replace_css_rule_color(css, "#entry:selected", "background-color", f"rgba({acc_rgb}, 0.22)")
        css = _replace_css_rule_color(css, "#entry:selected", "color", theme["secondary"])
        css = _replace_css_rule_color(css, "#entry:selected", "border", f"rgba({acc_rgb}, 0.32)")
        css = _replace_css_rule_color(css, "#text:selected", "color", theme["secondary"])
        _atomic_write(path, css)
        return
    css = (
        "* {\n"
        '  font-family: "Departure Mono", "JetBrainsMono Nerd Font", sans-serif;\n'
        "  font-size: 13.5px;\n"
        "}\n\n"
        "window {\n"
        f"  background-color: rgba({card_rgb}, 0.90);\n"
        f"  color: {theme['text']};\n"
        f"  border: 1.5px solid rgba({acc_rgb}, 0.36);\n"
        "  border-radius: 12px;\n"
        "}\n\n"
        "#input {\n"
        "  margin: 12px;\n"
        "  padding: 10px 14px;\n"
        f"  background-color: rgba({alt_rgb}, 0.88);\n"
        f"  color: {theme['text']};\n"
        f"  border: 1px solid rgba({sec_rgb}, 0.35);\n"
        "  border-radius: 8px;\n"
        "}\n\n"
        "#inner-box {\n"
        "  margin: 4px 12px 12px;\n"
        "}\n\n"
        "#entry {\n"
        "  padding: 8px 10px;\n"
        "  border-radius: 6px;\n"
        f"  color: {theme['text']};\n"
        "}\n\n"
        "#entry:selected {\n"
        f"  background-color: rgba({acc_rgb}, 0.22);\n"
        f"  color: {theme['secondary']};\n"
        "}\n\n"
        "#text:selected {\n"
        f"  color: {theme['secondary']};\n"
        "}\n"
    )
    _atomic_write(path, css)


def apply_mako_theme(theme):
    path = os.path.expanduser("~/.config/mako/config")
    if not os.path.isdir(os.path.dirname(os.path.realpath(path))):
        return
    updates = {
        "background-color": f"{theme['bg_deep']}e6",
        "text-color": theme["text"],
        "border-color": f"{theme['accent']}58",
        "progress-color": f"over {theme['accent']}",
    }
    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except OSError:
            return
        seen = set()
        out = []
        in_section = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("["):
                in_section = True
            if not in_section and "=" in line and not stripped.startswith("#"):
                key = line.split("=", 1)[0].strip()
                if key in updates:
                    out.append(f"{key}={updates[key]}")
                    seen.add(key)
                    continue
            out.append(line)
        missing = [f"{k}={v}" for k, v in updates.items() if k not in seen]
        if missing:
            insert_at = next((i for i, l in enumerate(out) if l.strip().startswith("[")), len(out))
            out[insert_at:insert_at] = missing
        _atomic_write(path, "\n".join(out) + "\n")
        return
    cfg = (
        "font=Departure Mono 10\n"
        f"background-color={updates['background-color']}\n"
        f"text-color={updates['text-color']}\n"
        f"border-color={updates['border-color']}\n"
        f"progress-color={updates['progress-color']}\n"
        "border-size=1\n"
        "border-radius=16\n"
        "padding=14\n"
        "margin=0\n"
        "width=350\n"
        "height=160\n"
        "icons=1\n"
        "icon-location=left\n"
        "max-visible=4\n"
        "default-timeout=5000\n"
        "anchor=top-right\n"
        "layer=overlay\n\n"
        "[mode=do-not-disturb]\n"
        "invisible=1\n"
    )
    _atomic_write(path, cfg)
    if shutil.which("makoctl"):
        ronan_common.run_output("makoctl", "reload")


_CYBER_OPEN_SHADER = '''    window-open {
        duration-ms 150
        curve "ease-out-expo"
        custom-shader r"
            vec4 open_color(vec3 coords_geo, vec3 size_geo) {
                if (coords_geo.x < 0.0 || coords_geo.x > 1.0 || coords_geo.y < 0.0 || coords_geo.y > 1.0) {
                    return vec4(0.0);
                }
                float p = niri_clamped_progress;
                float sweep = p * 1.12;
                if (coords_geo.y > sweep) {
                    return vec4(0.0);
                }
                vec3 coords_tex = niri_geo_to_tex * coords_geo;
                vec4 color = texture2D(niri_tex, coords_tex.st);
                float edge = smoothstep(sweep - 0.12, sweep, coords_geo.y);
                vec3 holo = mix(vec3(0.0, 0.941, 1.0), vec3(0.961, 0.902, 0.847), edge);
                color.rgb = mix(color.rgb, holo, edge * (1.0 - p) * 0.65);
                color *= smoothstep(0.0, 0.25, p);
                return color;
            }
        "
    }'''

_DEFAULT_OPEN_BLOCK = '''    window-open {
        duration-ms 160
        curve "ease-out-expo"
    }'''

_CYBER_CLOSE_SHADER = '''    window-close {
        duration-ms 130
        curve "ease-out-quad"
        custom-shader r"
            vec4 close_color(vec3 coords_geo, vec3 size_geo) {
                if (coords_geo.x < 0.0 || coords_geo.x > 1.0 || coords_geo.y < 0.0 || coords_geo.y > 1.0) {
                    return vec4(0.0);
                }
                float p = niri_clamped_progress;
                float cut = 1.0 - p * 1.08;
                if (coords_geo.y > cut) {
                    return vec4(0.0);
                }
                vec3 coords_tex = niri_geo_to_tex * coords_geo;
                vec4 color = texture2D(niri_tex, coords_tex.st);
                float edge = smoothstep(cut - 0.12, cut, coords_geo.y);
                vec3 holo = vec3(0.0, 0.941, 1.0);
                color.rgb = mix(color.rgb, holo, edge * 0.60);
                color *= (1.0 - p * 0.85);
                return color;
            }
        "
    }'''

_DEFAULT_CLOSE_BLOCK = '''    window-close {
        duration-ms 140
        curve "ease-out-quad"
    }'''

def _cyber_border_block(theme):
    grad_from = theme.get("niri_grad_from", theme.get("aqua", "#00f0ff"))
    grad_to = theme.get("niri_grad_to", theme.get("accent_dark", "#00a3cc"))
    acc = theme.get("accent", "#00e5ff")
    red = theme.get("red", "#ff4d6d")
    return f'''    border {{
        on
        width 2
        active-gradient from="{grad_from}" to="{grad_to}" angle=135
        inactive-color "{acc}50"
        urgent-color "{red}"
    }}'''


_DEFAULT_BORDER_BLOCK = '''    border {
        off
        width 4
        active-color   "#707070"
        inactive-color "#d0d0d0"
        urgent-color   "#cc4444"
    }'''


def _cyber_shadow_block(theme):
    acc = theme.get("accent", "#00e5ff")
    bg_card = theme.get("bg_card", "#005566")
    return f'''    shadow {{
        on
        softness 14
        spread 3
        offset x=0 y=0
        color "{acc}78"
        inactive-color "{bg_card}44"
    }}'''

_DEFAULT_SHADOW_BLOCK = '''    shadow {
        on
        softness 36
        spread 2
        offset x=0 y=8
        color "#00000066"
    }'''

_CYBER_TAB_BLOCK = '''    tab-indicator {
        width 5
        gap 4
        length total-proportion=0.72
        active-color "#00f0ff"
        inactive-color "#00e5ff44"
        corner-radius 1
    }'''

_DEFAULT_LAYER_NOISE = {
    "^ronan-widget-": "0.015",
    "^ronan-settings$": "0.015",
}

_LAYER_RADII = {
    "^ronan-notifications$": (5, 18),
    "^ronan-dock$": (6, 20),
    "^ronan-edge-drawer$": (6, 20),
    "^ronan-widget-": (4, 20),
    "^ronan-center$": (6, 18),
    "^ronan-quick-settings$": (6, 26),
    "^ronan-wifi-popup$": (6, 24),
    "^ronan-bluetooth-popup$": (6, 24),
    "^ronan-osd$": (5, 99),
    "^ronan-cyber-launcher$": (6, 16),
}


def _find_matching_brace(text, open_idx):
    """Return index of matching '}' for '{' at `open_idx`, respecting strings and comments."""
    depth = 0
    i = open_idx
    n = len(text)
    in_str = False
    while i < n:
        ch = text[i]
        if in_str:
            if ch == "\\" and i + 1 < n:
                i += 2
                continue
            if ch == '"':
                in_str = False
        else:
            if ch == "/" and i + 1 < n and text[i + 1] == "/":
                nl = text.find("\n", i)
                if nl == -1:
                    return -1
                i = nl + 1
                continue
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return i
        i += 1
    return -1


def _replace_kdl_blocks(kdl, block_name, transform_fn):
    """Apply `transform_fn(block_str)` to each top-level or indented `block_name { ... }` block."""
    pattern = re.compile(rf"(^[ \t]*{re.escape(block_name)}\s*\{{)", re.MULTILINE)
    out = []
    pos = 0
    while True:
        m = pattern.search(kdl, pos)
        if not m:
            out.append(kdl[pos:])
            break
        start = m.start(1)
        brace_open = m.end(1) - 1
        brace_close = _find_matching_brace(kdl, brace_open)
        if brace_close == -1:
            out.append(kdl[pos:])
            break
        out.append(kdl[pos:start])
        out.append(transform_fn(kdl[start : brace_close + 1]))
        pos = brace_close + 1
    return "".join(out)


def apply_niri_theme(theme, config_path=None):
    path = config_path or os.path.expanduser("~/.config/niri/config.kdl")
    real = os.path.realpath(path)
    if not os.path.isfile(real):
        return
    try:
        with open(real, "r", encoding="utf-8") as fh:
            kdl = fh.read()
    except OSError:
        return

    def _patch_focus_ring(match):
        block = match.group(0)
        block = re.sub(
            r'active-gradient\s+from="[^"]*"\s+to="[^"]*"',
            f'active-gradient from="{theme["niri_grad_from"]}" to="{theme["niri_grad_to"]}"',
            block,
        )
        block = re.sub(
            r'inactive-color\s+"[^"]*"',
            f'inactive-color "{theme["niri_inactive"]}"',
            block,
        )
        return block

    # Only recolor focus-ring; preserve border, shadow, animations, shaders, radii, and layer-rules.
    updated = re.sub(r"focus-ring\s*\{[^}]*\}", _patch_focus_ring, kdl, count=1)

    if updated != kdl:
        if shutil.which("niri"):
            tmp_check = real + ".validate.tmp"
            _atomic_write(tmp_check, updated)
            try:
                res = subprocess.run(
                    ["niri", "validate", "-c", tmp_check],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=5,
                )
            finally:
                try:
                    os.unlink(tmp_check)
                except OSError:
                    pass
            if res.returncode != 0:
                raise RuntimeError(f"niri validate failed: {res.stderr.strip()}")
        _atomic_write(real, updated)
    if config_path is None and shutil.which("niri") and ronan_common.niri_socket():
        ronan_common.niri_msg("action", "load-config-file")


def apply_kitty_theme(theme):
    path = os.path.expanduser("~/.config/kitty/kitty.conf")
    if not os.path.isdir(os.path.dirname(os.path.realpath(path))):
        return
    k = theme.get("kitty") or BUILTIN_THEMES["gruvbox-bar"]["kitty"]
    pal = k["palette"]
    updates = {
        "background_opacity": k.get("opacity", "0.88"),
        "foreground": k["foreground"],
        "background": k["background"],
        "selection_foreground": k["selection_foreground"],
        "selection_background": k["selection_background"],
        "cursor": k["cursor"],
        "cursor_text_color": k["cursor_text_color"],
        "url_color": k["url_color"],
        "active_border_color": k["active_border_color"],
        "inactive_border_color": k["inactive_border_color"],
        "bell_border_color": k["bell_border_color"],
        "active_tab_foreground": k["active_tab_foreground"],
        "active_tab_background": k["active_tab_background"],
        "inactive_tab_foreground": k["inactive_tab_foreground"],
        "inactive_tab_background": k["inactive_tab_background"],
        "tab_bar_background": k["tab_bar_background"],
    }
    for i in range(16):
        updates[f"color{i}"] = pal[i]

    if os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                lines = fh.read().splitlines()
        except OSError:
            return
        seen = set()
        out = []
        for line in lines:
            m = re.match(r"^(\s*)([A-Za-z0-9_]+)(\s+)(\S.*)$", line)
            if m and m.group(2) in updates:
                key = m.group(2)
                out.append(f"{m.group(1)}{key}{m.group(3)}{updates[key]}")
                seen.add(key)
                continue
            out.append(line)
        missing = [f"{k_name} {v}" for k_name, v in updates.items() if k_name not in seen]
        if missing:
            out.extend([""] + missing)
        _atomic_write(path, "\n".join(out) + "\n")
        ronan_common.run_output("pkill", "-USR1", "-u", str(os.getuid()), "-x", "kitty")
        return

    lines = [
        f"# Ronan Shell — {k.get('label', theme['name'])}",
        "font_family      Departure Mono",
        "bold_font        auto",
        "italic_font      auto",
        "bold_italic_font auto",
        "font_size        10.0",
        "",
        f"background_opacity         {updates['background_opacity']}",
        "dynamic_background_opacity yes",
        "window_padding_width       12",
        "confirm_os_window_close    0",
        "enable_audio_bell          no",
        "",
        f"# {theme['name']} Palette",
        f"foreground              {updates['foreground']}",
        f"background              {updates['background']}",
        f"selection_foreground    {updates['selection_foreground']}",
        f"selection_background    {updates['selection_background']}",
        "",
        f"cursor                  {updates['cursor']}",
        f"cursor_text_color       {updates['cursor_text_color']}",
        "cursor_shape            beam",
        "",
        f"url_color               {updates['url_color']}",
        f"active_border_color     {updates['active_border_color']}",
        f"inactive_border_color   {updates['inactive_border_color']}",
        f"bell_border_color       {updates['bell_border_color']}",
        "",
        "# Tabs",
        f"active_tab_foreground   {updates['active_tab_foreground']}",
        f"active_tab_background   {updates['active_tab_background']}",
        f"inactive_tab_foreground {updates['inactive_tab_foreground']}",
        f"inactive_tab_background {updates['inactive_tab_background']}",
        f"tab_bar_background      {updates['tab_bar_background']}",
        "",
        "# Normal",
    ]
    for i in range(8):
        lines.append(f"color{i:<2d} {pal[i]}")
    lines.extend(["", "# Bright"])
    for i in range(8, 16):
        lines.append(f"color{i:<2d} {pal[i]}")
    _atomic_write(path, "\n".join(lines) + "\n")
    ronan_common.run_output("pkill", "-USR1", "-u", str(os.getuid()), "-x", "kitty")


_GTK_CYBER_START = "/* RONAN-CYBER-WINDOW-START */"
_GTK_CYBER_END = "/* RONAN-CYBER-WINDOW-END */"
_GTK_TRAFFIC_START = "/* RONAN-TRAFFIC-LIGHTS-START */"
_GTK_TRAFFIC_END = "/* RONAN-TRAFFIC-LIGHTS-END */"
_GTK_EXCLUDES = (
    ":not(#ronan-bar):not(#ronan-dock):not(#ronan-app-grid):not(#ronan-bsd-app-grid)"
    ":not(#ronan-launcher):not(#ronan-db-launcher):not(#ronan-bsd-launcher)"
    ":not(#ronan-cyber-launcher):not(#ronan-center):not(#ronan-quick-settings)"
    ":not(#ronan-wifi-popup):not(#ronan-bluetooth-popup):not(#ronan-osd)"
    ":not(#ronan-notify):not(#ronan-edge-drawer):not(#ronan-fly-pie)"
    ":not(#ronan-fly-pie-settings):not(#ronan-settings):not(.launchpad-bg)"
)


def _strip_gtk_cyber_block(css_text):
    pattern = re.compile(
        rf"\n*{re.escape(_GTK_CYBER_START)}.*?{re.escape(_GTK_CYBER_END)}\n*",
        re.DOTALL,
    )
    cleaned = pattern.sub("\n", css_text or "")
    cleaned = cleaned.rstrip()
    return (cleaned + "\n") if cleaned else ""


def apply_gtk_cyber_window_theme(theme):
    """Apply or remove bright cyan cyber CSD frames/headerbars in GTK3 and GTK4 user CSS."""
    is_cyber = theme.get("ui_style") == "cyber-hud"
    targets = (
        (os.path.expanduser("~/.config/gtk-3.0/gtk.css"), 3),
        (os.path.expanduser("~/.config/gtk-4.0/gtk.css"), 4),
    )
    for css_path, ver in targets:
        parent = os.path.dirname(os.path.realpath(css_path))
        if not os.path.isdir(parent):
            continue
        existing = ""
        if os.path.isfile(css_path):
            try:
                with open(css_path, "r", encoding="utf-8") as fh:
                    existing = fh.read()
            except OSError:
                existing = ""
        base = _strip_gtk_cyber_block(existing)
        if not is_cyber:
            if base != existing:
                _atomic_write(css_path, base)
            continue

        aq = theme.get("aqua", "#00f0ff")
        acc = theme.get("accent", "#00e5ff")
        sec = theme.get("secondary", "#f5e6d8")
        txt = theme.get("text", "#e6eef8")
        acc_rgb = hex_to_rgb_css(acc)
        deep_rgb = hex_to_rgb_css(theme.get("bg_deep", "#051118"))
        frame_selector = (
            f"window.csd{_GTK_EXCLUDES} > decoration"
            if ver == 3
            else f"window.csd{_GTK_EXCLUDES}"
        )
        block = (
            f"{_GTK_CYBER_START}\n"
            f"{frame_selector} {{\n"
            f"  border: 2px solid {aq};\n"
            f"  border-radius: 6px;\n"
            f"  box-shadow: 0 0 12px rgba({acc_rgb}, 0.50), inset 0 0 8px rgba({acc_rgb}, 0.18);\n"
            f"}}\n"
            f"window.csd{_GTK_EXCLUDES} headerbar,\n"
            f"window.csd{_GTK_EXCLUDES} .titlebar {{\n"
            f"  background-image: linear-gradient(180deg, rgba({acc_rgb}, 0.16) 0%, rgba({deep_rgb}, 0.96) 100%);\n"
            f"  border-top: 2px solid {aq};\n"
            f"  border-bottom: 1px solid {acc};\n"
            f"  box-shadow: inset 0 1px 0 {sec};\n"
            f"  color: {txt};\n"
            f"}}\n"
            f"window.csd{_GTK_EXCLUDES} headerbar:backdrop,\n"
            f"window.csd{_GTK_EXCLUDES} .titlebar:backdrop {{\n"
            f"  border-top-color: rgba({acc_rgb}, 0.42);\n"
            f"  border-bottom-color: rgba({acc_rgb}, 0.24);\n"
            f"}}\n"
            f"{_GTK_CYBER_END}\n"
        )
        new_text = (base + "\n" + block) if base else block
        if new_text != existing:
            _atomic_write(css_path, new_text)


def _strip_gtk_traffic_block(css_text):
    pattern = re.compile(
        rf"\n*{re.escape(_GTK_TRAFFIC_START)}.*?{re.escape(_GTK_TRAFFIC_END)}\n*",
        re.DOTALL,
    )
    cleaned = pattern.sub("\n", css_text or "")
    cleaned = cleaned.rstrip()
    return (cleaned + "\n") if cleaned else ""


def apply_gtk_traffic_lights_theme(theme):
    """Apply wallpaper-matched GTK colors.css and crisp 14x14 macOS-style traffic light buttons."""
    bg_deep = theme.get("bg_deep", "#141524")
    bg_surface = theme.get("bg_surface", "#1b1d30")
    bg_card = theme.get("bg_card", "#24273e")
    bg_card_alt = theme.get("bg_card_alt", bg_card)
    txt = theme.get("text", "#f6ece4")
    txt_hi = theme.get("text_bright", txt)
    acc = theme.get("accent", "#f07c56")
    acc_rgb = hex_to_rgb_css(acc)
    red_c = theme.get("red", "#e05a58")
    green_c = theme.get("green", "#88c9a1")
    warn_c = theme.get("tertiary", "#f7c09a")

    close_c = acc
    min_c = warn_c
    max_c = theme.get("aqua", theme.get("secondary", green_c))
    glyph_c = bg_deep
    dim_c = theme.get("dim", "#6d687d")

    colors_css = (
        f"/* Ronan Shell Dynamic GTK3 / GTK4 / Libadwaita Palette — {theme.get('name', theme.get('id', ''))} */\n\n"
        f"@define-color accent_color {acc};\n"
        f"@define-color accent_bg_color {acc};\n"
        f"@define-color accent_fg_color {bg_deep};\n\n"
        f"@define-color destructive_color {red_c};\n"
        f"@define-color destructive_bg_color {red_c};\n"
        f"@define-color destructive_fg_color {bg_deep};\n\n"
        f"@define-color success_color {green_c};\n"
        f"@define-color success_bg_color {green_c};\n"
        f"@define-color success_fg_color {bg_deep};\n\n"
        f"@define-color warning_color {warn_c};\n"
        f"@define-color warning_bg_color {warn_c};\n"
        f"@define-color warning_fg_color {bg_deep};\n\n"
        f"@define-color error_color {red_c};\n"
        f"@define-color error_bg_color {red_c};\n"
        f"@define-color error_fg_color {bg_deep};\n\n"
        f"@define-color window_bg_color {bg_deep};\n"
        f"@define-color window_fg_color {txt};\n\n"
        f"@define-color view_bg_color {bg_surface};\n"
        f"@define-color view_fg_color {txt};\n\n"
        f"@define-color headerbar_bg_color {bg_surface};\n"
        f"@define-color headerbar_fg_color {txt};\n"
        f"@define-color headerbar_border_color rgba({acc_rgb}, 0.22);\n"
        f"@define-color headerbar_backdrop_color {bg_deep};\n"
        f"@define-color headerbar_shade_color rgba(0, 0, 0, 0.40);\n\n"
        f"@define-color card_bg_color {bg_card};\n"
        f"@define-color card_fg_color {txt};\n"
        f"@define-color card_shade_color rgba(0, 0, 0, 0.40);\n\n"
        f"@define-color dialog_bg_color {bg_surface};\n"
        f"@define-color dialog_fg_color {txt};\n\n"
        f"@define-color popover_bg_color {bg_surface};\n"
        f"@define-color popover_fg_color {txt};\n"
        f"@define-color popover_shade_color rgba(0, 0, 0, 0.48);\n\n"
        f"@define-color sidebar_bg_color {bg_surface};\n"
        f"@define-color sidebar_fg_color {txt};\n"
        f"@define-color sidebar_backdrop_color {bg_deep};\n"
        f"@define-color sidebar_border_color rgba({acc_rgb}, 0.16);\n\n"
        f"@define-color thumbnail_bg_color {bg_card_alt};\n"
        f"@define-color thumbnail_fg_color {txt};\n\n"
        f"@define-color shade_color rgba(0, 0, 0, 0.48);\n"
        f"@define-color scrollbar_outline_color rgba({acc_rgb}, 0.22);\n\n"
        f"popover contents,\n"
        f"popover > contents,\n"
        f"menu,\n"
        f".menu,\n"
        f".context-menu {{\n"
        f"  background-color: {bg_surface};\n"
        f"  color: {txt};\n"
        f"  border: 1px solid rgba({acc_rgb}, 0.28);\n"
        f"  border-radius: 10px;\n"
        f"}}\n\n"
        f"menuitem:hover,\n"
        f"modelbutton:hover,\n"
        f"menu menuitem:hover {{\n"
        f"  background-color: rgba({acc_rgb}, 0.20);\n"
        f"  color: {txt_hi};\n"
        f"}}\n\n"
        f"entry:focus,\n"
        f"textview:focus {{\n"
        f"  border-color: {acc};\n"
        f"  outline-color: rgba({acc_rgb}, 0.55);\n"
        f"}}\n\n"
        f"selection,\n"
        f"*:selected {{\n"
        f"  background-color: rgba({acc_rgb}, 0.28);\n"
        f"  color: {txt_hi};\n"
        f"}}\n\n"
        f"scrollbar slider {{\n"
        f"  background-color: rgba({acc_rgb}, 0.28);\n"
        f"  border-radius: 99px;\n"
        f"  min-width: 6px;\n"
        f"  min-height: 6px;\n"
        f"}}\n\n"
        f"scrollbar slider:hover {{\n"
        f"  background-color: rgba({acc_rgb}, 0.58);\n"
        f"}}\n"
    )

    def _circle_svg(fill, glyph="", fill_opacity="1.0"):
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" width="14" height="14" viewBox="0 0 14 14">\n'
            f'  <circle cx="7" cy="7" r="6.25" fill="{fill}" fill-opacity="{fill_opacity}" '
            'stroke="#000000" stroke-opacity="0.28" stroke-width="0.75"/>\n'
            f'{glyph}'
            '</svg>\n'
        )

    glyph_close = (
        f'  <path d="M4.6 4.6 L9.4 9.4 M9.4 4.6 L4.6 9.4" '
        f'stroke="{glyph_c}" stroke-width="1.45" stroke-linecap="round"/>\n'
    )
    glyph_min = (
        f'  <path d="M4.2 7 L9.8 7" '
        f'stroke="{glyph_c}" stroke-width="1.45" stroke-linecap="round"/>\n'
    )
    glyph_max = (
        f'  <path d="M4.4 7 L9.6 7 M7 4.4 L7 9.6" '
        f'stroke="{glyph_c}" stroke-width="1.45" stroke-linecap="round"/>\n'
    )

    svg_files = {
        "tl-close.svg": _circle_svg(close_c),
        "tl-close-hover.svg": _circle_svg(close_c, glyph_close),
        "tl-minimize.svg": _circle_svg(min_c),
        "tl-minimize-hover.svg": _circle_svg(min_c, glyph_min),
        "tl-maximize.svg": _circle_svg(max_c),
        "tl-maximize-hover.svg": _circle_svg(max_c, glyph_max),
        "tl-backdrop.svg": _circle_svg(dim_c, fill_opacity="0.45"),
    }

    targets = (
        os.path.expanduser("~/.config/gtk-3.0/gtk.css"),
        os.path.expanduser("~/.config/gtk-4.0/gtk.css"),
    )
    for css_path in targets:
        parent = os.path.dirname(os.path.realpath(css_path))
        if not os.path.isdir(parent):
            continue
        _atomic_write(os.path.join(parent, "colors.css"), colors_css)
        assets_dir = os.path.join(parent, "assets")
        os.makedirs(assets_dir, exist_ok=True)
        for fname, svg_content in svg_files.items():
            _atomic_write(os.path.join(assets_dir, fname), svg_content)

        def _u(name):
            return f'url("file://{assets_dir}/{name}")'

        block = (
            f"{_GTK_TRAFFIC_START}\n"
            f"windowcontrols {{\n"
            f"  border-spacing: 0;\n"
            f"}}\n"
            f"headerbar windowcontrols > button.close,\n"
            f"headerbar windowcontrols > button.minimize,\n"
            f"headerbar windowcontrols > button.maximize,\n"
            f"windowcontrols > button.close,\n"
            f"windowcontrols > button.minimize,\n"
            f"windowcontrols > button.maximize,\n"
            f"headerbar button.titlebutton.close,\n"
            f"headerbar button.titlebutton.minimize,\n"
            f"headerbar button.titlebutton.maximize,\n"
            f".titlebar button.titlebutton.close,\n"
            f".titlebar button.titlebutton.minimize,\n"
            f".titlebar button.titlebutton.maximize {{\n"
            f"  min-width: 20px;\n"
            f"  min-height: 20px;\n"
            f"  padding: 0;\n"
            f"  margin: 0 2px;\n"
            f"  border: none;\n"
            f"  border-radius: 999px;\n"
            f"  background-color: transparent;\n"
            f"  background-position: center;\n"
            f"  background-repeat: no-repeat;\n"
            f"  background-size: 14px 14px;\n"
            f"  box-shadow: none;\n"
            f"  outline: none;\n"
            f"  color: transparent;\n"
            f"  -gtk-icon-shadow: none;\n"
            f"  text-shadow: none;\n"
            f"}}\n"
            f"headerbar windowcontrols > button.close > image,\n"
            f"headerbar windowcontrols > button.minimize > image,\n"
            f"headerbar windowcontrols > button.maximize > image,\n"
            f"windowcontrols > button.close > image,\n"
            f"windowcontrols > button.minimize > image,\n"
            f"windowcontrols > button.maximize > image,\n"
            f"headerbar button.titlebutton.close > image,\n"
            f"headerbar button.titlebutton.minimize > image,\n"
            f"headerbar button.titlebutton.maximize > image,\n"
            f".titlebar button.titlebutton.close > image,\n"
            f".titlebar button.titlebutton.minimize > image,\n"
            f".titlebar button.titlebutton.maximize > image {{\n"
            f"  opacity: 0;\n"
            f"  min-width: 0;\n"
            f"  min-height: 0;\n"
            f"}}\n"
            f"headerbar windowcontrols > button.close,\n"
            f"headerbar windowcontrols > button.close:disabled,\n"
            f"windowcontrols > button.close,\n"
            f"windowcontrols > button.close:disabled,\n"
            f"headerbar button.titlebutton.close,\n"
            f".titlebar button.titlebutton.close {{\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-close.svg')};\n"
            f"}}\n"
            f"headerbar windowcontrols > button.close:hover,\n"
            f"headerbar windowcontrols > button.close:backdrop:hover,\n"
            f"windowcontrols > button.close:hover,\n"
            f"windowcontrols > button.close:backdrop:hover,\n"
            f"headerbar button.titlebutton.close:hover,\n"
            f"headerbar button.titlebutton.close:backdrop:hover,\n"
            f".titlebar button.titlebutton.close:hover,\n"
            f".titlebar button.titlebutton.close:backdrop:hover {{\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-close-hover.svg')};\n"
            f"}}\n"
            f"headerbar windowcontrols > button.minimize,\n"
            f"headerbar windowcontrols > button.minimize:disabled,\n"
            f"headerbar windowcontrols > button.minimize:disabled:not(:checked):not(.raised):not(.suggested-action):not(.destructive-action):not(.opaque),\n"
            f"windowcontrols > button.minimize,\n"
            f"windowcontrols > button.minimize:disabled,\n"
            f"windowcontrols > button.minimize:disabled:not(:checked),\n"
            f"headerbar button.titlebutton.minimize,\n"
            f"headerbar button.titlebutton.minimize:disabled,\n"
            f".titlebar button.titlebutton.minimize,\n"
            f".titlebar button.titlebutton.minimize:disabled {{\n"
            f"  filter: none;\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-minimize.svg')};\n"
            f"}}\n"
            f"headerbar windowcontrols > button.minimize:hover,\n"
            f"headerbar windowcontrols > button.minimize:disabled:hover,\n"
            f"headerbar windowcontrols > button.minimize:disabled:not(:checked):not(.raised):not(.suggested-action):not(.destructive-action):not(.opaque):hover,\n"
            f"headerbar windowcontrols > button.minimize:backdrop:hover,\n"
            f"windowcontrols > button.minimize:hover,\n"
            f"windowcontrols > button.minimize:backdrop:hover,\n"
            f"headerbar button.titlebutton.minimize:hover,\n"
            f"headerbar button.titlebutton.minimize:backdrop:hover,\n"
            f".titlebar button.titlebutton.minimize:hover,\n"
            f".titlebar button.titlebutton.minimize:backdrop:hover {{\n"
            f"  filter: none;\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-minimize-hover.svg')};\n"
            f"}}\n"
            f"headerbar windowcontrols > button.maximize,\n"
            f"headerbar windowcontrols > button.maximize:disabled,\n"
            f"windowcontrols > button.maximize,\n"
            f"windowcontrols > button.maximize:disabled,\n"
            f"headerbar button.titlebutton.maximize,\n"
            f".titlebar button.titlebutton.maximize {{\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-maximize.svg')};\n"
            f"}}\n"
            f"headerbar windowcontrols > button.maximize:hover,\n"
            f"headerbar windowcontrols > button.maximize:backdrop:hover,\n"
            f"windowcontrols > button.maximize:hover,\n"
            f"windowcontrols > button.maximize:backdrop:hover,\n"
            f"headerbar button.titlebutton.maximize:hover,\n"
            f"headerbar button.titlebutton.maximize:backdrop:hover,\n"
            f".titlebar button.titlebutton.maximize:hover,\n"
            f".titlebar button.titlebutton.maximize:backdrop:hover {{\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-maximize-hover.svg')};\n"
            f"}}\n"
            f"headerbar windowcontrols > button.close:backdrop,\n"
            f"headerbar windowcontrols > button.minimize:backdrop,\n"
            f"headerbar windowcontrols > button.maximize:backdrop,\n"
            f"windowcontrols > button.close:backdrop,\n"
            f"windowcontrols > button.minimize:backdrop,\n"
            f"windowcontrols > button.maximize:backdrop,\n"
            f"headerbar button.titlebutton.close:backdrop,\n"
            f"headerbar button.titlebutton.minimize:backdrop,\n"
            f"headerbar button.titlebutton.maximize:backdrop,\n"
            f".titlebar button.titlebutton.close:backdrop,\n"
            f".titlebar button.titlebutton.minimize:backdrop,\n"
            f".titlebar button.titlebutton.maximize:backdrop {{\n"
            f"  opacity: 1;\n"
            f"  background-color: transparent;\n"
            f"  background-image: {_u('tl-backdrop.svg')};\n"
            f"}}\n"
            f"{_GTK_TRAFFIC_END}\n"
        )

        existing = ""
        if os.path.isfile(css_path):
            try:
                with open(css_path, "r", encoding="utf-8") as fh:
                    existing = fh.read()
            except OSError:
                existing = ""
        base = _strip_gtk_traffic_block(existing)
        new_text = (base + "\n" + block) if base else block
        if new_text != existing:
            _atomic_write(css_path, new_text)

    # Sync wallpaper-matched traffic lights to Firefox userChrome.css
    import glob
    import urllib.parse

    ff_patterns = (
        os.path.expanduser("~/.config/mozilla/firefox/*/chrome/userChrome.css"),
        os.path.expanduser("~/.mozilla/firefox/*/chrome/userChrome.css"),
    )
    ff_block = (
        f"{_GTK_TRAFFIC_START}\n"
        f".titlebar-buttonbox {{\n"
        f"  align-items: center !important;\n"
        f"  gap: 7px !important;\n"
        f"  margin-inline: 10px 8px !important;\n"
        f"}}\n"
        f".titlebar-button {{\n"
        f"  appearance: none !important;\n"
        f"  -moz-appearance: none !important;\n"
        f"  width: 14px !important;\n"
        f"  height: 14px !important;\n"
        f"  min-width: 14px !important;\n"
        f"  min-height: 14px !important;\n"
        f"  max-width: 14px !important;\n"
        f"  max-height: 14px !important;\n"
        f"  padding: 0 !important;\n"
        f"  margin: 0 !important;\n"
        f"  border: none !important;\n"
        f"  border-radius: 999px !important;\n"
        f"  background-color: transparent !important;\n"
        f"  background-position: center !important;\n"
        f"  background-repeat: no-repeat !important;\n"
        f"  background-size: 14px 14px !important;\n"
        f"  box-shadow: none !important;\n"
        f"  list-style-image: none !important;\n"
        f"}}\n"
        f".titlebar-button > .toolbarbutton-icon {{\n"
        f"  display: none !important;\n"
        f"  opacity: 0 !important;\n"
        f"}}\n"
        f".titlebar-close {{\n"
        f"  background-image: url(\"assets/tl-close.svg\") !important;\n"
        f"}}\n"
        f".titlebar-close:hover,\n"
        f":-moz-window-inactive .titlebar-close:hover {{\n"
        f"  background-image: url(\"assets/tl-close-hover.svg\") !important;\n"
        f"}}\n"
        f".titlebar-min {{\n"
        f"  background-image: url(\"assets/tl-minimize.svg\") !important;\n"
        f"}}\n"
        f".titlebar-min:hover,\n"
        f":-moz-window-inactive .titlebar-min:hover {{\n"
        f"  background-image: url(\"assets/tl-minimize-hover.svg\") !important;\n"
        f"}}\n"
        f".titlebar-max,\n"
        f".titlebar-restore {{\n"
        f"  background-image: url(\"assets/tl-maximize.svg\") !important;\n"
        f"}}\n"
        f".titlebar-max:hover,\n"
        f".titlebar-restore:hover,\n"
        f":-moz-window-inactive .titlebar-max:hover,\n"
        f":-moz-window-inactive .titlebar-restore:hover {{\n"
        f"  background-image: url(\"assets/tl-maximize-hover.svg\") !important;\n"
        f"}}\n"
        f":-moz-window-inactive .titlebar-button {{\n"
        f"  background-image: url(\"assets/tl-backdrop.svg\") !important;\n"
        f"}}\n"
        f"{_GTK_TRAFFIC_END}\n"
    )
    for pat in ff_patterns:
        for uc_path in glob.glob(pat):
            chrome_dir = os.path.dirname(os.path.realpath(uc_path))
            ff_assets = os.path.join(chrome_dir, "assets")
            os.makedirs(ff_assets, exist_ok=True)
            for fname, svg_content in svg_files.items():
                _atomic_write(os.path.join(ff_assets, fname), svg_content)
            try:
                with open(uc_path, "r", encoding="utf-8") as fh:
                    existing_uc = fh.read()
            except OSError:
                existing_uc = ""
            base_uc = _strip_gtk_traffic_block(existing_uc)
            new_uc = (base_uc + "\n" + ff_block) if base_uc else ff_block
            if new_uc != existing_uc:
                _atomic_write(uc_path, new_uc)

    # Sync wallpaper-matched traffic lights to Vesktop quickCss.css
    vesktop_css = os.path.expanduser("~/.config/vesktop/settings/quickCss.css")
    if os.path.isdir(os.path.dirname(vesktop_css)):
        def _data_svg(name):
            return f'url("data:image/svg+xml,{urllib.parse.quote(svg_files[name].strip())}")'

        vk_block = (
            f"{_GTK_TRAFFIC_START}\n"
            f'div[class*="winButtons_"] {{\n'
            f"  gap: 8px !important;\n"
            f"  padding-inline: 10px !important;\n"
            f"  align-items: center !important;\n"
            f"}}\n"
            f'div[class*="winButton_"] {{\n'
            f"  width: 14px !important;\n"
            f"  height: 14px !important;\n"
            f"  border-radius: 999px !important;\n"
            f"  background-color: transparent !important;\n"
            f"  background-position: center !important;\n"
            f"  background-repeat: no-repeat !important;\n"
            f"  background-size: 14px 14px !important;\n"
            f"}}\n"
            f'div[class*="winButton_"] > svg {{\n'
            f"  display: none !important;\n"
            f"}}\n"
            f'div[class*="winButtonClose_"] {{\n'
            f"  background-image: {_data_svg('tl-close.svg')} !important;\n"
            f"}}\n"
            f'div[class*="winButtonClose_"]:hover {{\n'
            f"  background-image: {_data_svg('tl-close-hover.svg')} !important;\n"
            f"}}\n"
            f'div[class*="winButtonMinMax_"]:nth-of-type(2) {{\n'
            f"  background-image: {_data_svg('tl-maximize.svg')} !important;\n"
            f"}}\n"
            f'div[class*="winButtonMinMax_"]:nth-of-type(2):hover {{\n'
            f"  background-image: {_data_svg('tl-maximize-hover.svg')} !important;\n"
            f"}}\n"
            f'div[class*="winButtonMinMax_"]:nth-of-type(3) {{\n'
            f"  background-image: {_data_svg('tl-minimize.svg')} !important;\n"
            f"}}\n"
            f'div[class*="winButtonMinMax_"]:nth-of-type(3):hover {{\n'
            f"  background-image: {_data_svg('tl-minimize-hover.svg')} !important;\n"
            f"}}\n"
            f"{_GTK_TRAFFIC_END}\n"
        )
        try:
            with open(vesktop_css, "r", encoding="utf-8") as fh:
                existing_vk = fh.read()
        except OSError:
            existing_vk = ""
        base_vk = _strip_gtk_traffic_block(existing_vk)
        new_vk = (base_vk + "\n" + vk_block) if base_vk else vk_block
        if new_vk != existing_vk:
            _atomic_write(vesktop_css, new_vk)

    for ini_path in (
        os.path.expanduser("~/.config/gtk-3.0/settings.ini"),
        os.path.expanduser("~/.config/gtk-4.0/settings.ini"),
    ):
        if os.path.isfile(ini_path):
            try:
                with open(ini_path, "r", encoding="utf-8") as fh:
                    ini_txt = fh.read()
                new_ini = re.sub(
                    r"^gtk-decoration-layout=.*$",
                    "gtk-decoration-layout=close,minimize,maximize:",
                    ini_txt,
                    flags=re.MULTILINE,
                )
                if new_ini != ini_txt:
                    _atomic_write(ini_path, new_ini)
            except OSError:
                pass
    if shutil.which("gsettings"):
        ronan_common.run_output(
            "gsettings",
            "set",
            "org.gnome.desktop.wm.preferences",
            "button-layout",
            "close,minimize,maximize:",
        )


def apply_hyprlock_theme(theme):
    path = os.path.expanduser("~/.config/hypr/hyprlock.conf")
    if not os.path.isdir(os.path.dirname(os.path.realpath(path))):
        return

    import pwd

    t = dict(theme)
    try:
        pw = pwd.getpwuid(os.getuid())
        full_name = (pw.pw_gecos.split(",")[0] or pw.pw_name).strip()
    except Exception:
        full_name = "Ronan Calloway"

    scripts = os.path.expanduser("~/.config/ronan-shell/scripts")
    cache = os.path.expanduser("~/.cache/ronan-shell")

    # Read active PlasmaLogin/lockscreen preset (minimal / beast / ranger)
    preset = "minimal"
    preset_path = "/usr/local/lib/plasmalogin-redesign/ronan-preset"
    if os.path.isfile(preset_path):
        try:
            with open(preset_path, "r", encoding="utf-8") as fh:
                val = fh.read().strip().lower()
            if val in ("minimal", "beast", "ranger"):
                preset = val
        except OSError:
            pass

    if preset == "minimal":
        conf = f"""# Ronan Shell Minimal Dragon Lockscreen — {t['name']}
# preset=minimal
general {{
    hide_cursor = false
    ignore_empty_input = true
    fractional_scaling = 2
    immediate_render = true
}}

animations {{
    enabled = true
    bezier = linear, 1, 1, 0, 0
    animation = fadeIn, 1, 2, linear
    animation = fadeOut, 1, 2, linear
    animation = inputFieldDots, 0
    animation = inputFieldColors, 0
    animation = inputFieldWidth, 0
    animation = inputFieldFade, 0
}}

background {{
    monitor =
    path = {cache}/lock-wallpaper
    color = rgba(14, 18, 28, 1.0)
    blur_passes = 2
    blur_size = 7
    noise = 0
    contrast = 1.0
    brightness = 0.78
    vibrancy = 0.14
}}

# Full-screen Minimal Dragon Stage (1920x1200)
image {{
    monitor =
    path = {cache}/lock-min-stage-bg.png
    size = 1200
    rounding = 0
    border_size = 0
    position = 0, 0
    halign = center
    valign = center
    zindex = 1
}}

# Live Clock & Date (native Hyprlock labels — razor sharp, 0% overhead)
label {{
    monitor =
    text = cmd[update:1000] date +"%H:%M"
    color = rgb(246, 243, 238)
    font_size = 64
    font_family = JetBrains Mono Bold
    position = 968, -334
    halign = left
    valign = top
    zindex = 3
}}

label {{
    monitor =
    text = cmd[update:60000] date +"%A, %d %B"
    color = rgb(174, 183, 200)
    font_size = 17
    font_family = Plus Jakarta Sans Medium
    position = 968, -424
    halign = left
    valign = top
    zindex = 3
}}

# Compact Now Playing strip
image {{
    monitor =
    path = {cache}/lock-min-media.png
    size = 74
    rounding = 0
    border_size = 0
    position = 968, -578
    halign = left
    valign = top
    zindex = 3
    reload_time = 5
    reload_cmd = /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}

# Footer: Power Mode (Eco/Bal/Perf) + 4 generously spaced power buttons
image {{
    monitor =
    path = {cache}/lock-min-footer.png
    size = 52
    rounding = 0
    border_size = 0
    position = 968, -792
    halign = left
    valign = top
    zindex = 3
}}

# Clean Password Input
input-field {{
    monitor =
    size = 548, 52
    outline_thickness = 2
    dots_size = 0.24
    dots_spacing = 0.28
    dots_center = false
    dots_rounding = 2
    outer_color = rgba(255, 255, 255, 0.12)
    inner_color = rgba(14, 17, 24, 1.0)
    font_color = rgb(246, 243, 238)
    fade_on_empty = false
    placeholder_text = <span foreground="##7c8699">Enter password...</span>
    hide_input = false
    rounding = 12
    check_color = rgb(34, 197, 94)
    fail_color = rgb(196, 36, 61)
    fail_text = <b>Wrong password [$ATTEMPTS]</b>
    capslock_color = rgb(240, 154, 36)
    bothlock_color = rgb(240, 154, 36)
    numlock_color = -1
    position = 968, -678
    halign = left
    valign = top
    zindex = 5
}}

# Media hitboxes: Prev / Play-Pause / Next
shape {{
    monitor =
    size = 44, 44
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 980, -593
    halign = left
    valign = top
    zindex = 6
    onclick = playerctl previous; /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}
shape {{
    monitor =
    size = 44, 44
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1030, -593
    halign = left
    valign = top
    zindex = 6
    onclick = playerctl play-pause; /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}
shape {{
    monitor =
    size = 44, 44
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1080, -593
    halign = left
    valign = top
    zindex = 6
    onclick = playerctl next; /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}

# Power Mode hitboxes: Eco / Bal / Perf
shape {{
    monitor =
    size = 70, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 970, -795
    halign = left
    valign = top
    zindex = 6
    onclick = powerprofilesctl set power-saver; /usr/bin/python3 {scripts}/render-lock-hud.py --dynamic
}}
shape {{
    monitor =
    size = 70, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1041, -795
    halign = left
    valign = top
    zindex = 6
    onclick = powerprofilesctl set balanced; /usr/bin/python3 {scripts}/render-lock-hud.py --dynamic
}}
shape {{
    monitor =
    size = 70, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1112, -795
    halign = left
    valign = top
    zindex = 6
    onclick = powerprofilesctl set performance; /usr/bin/python3 {scripts}/render-lock-hud.py --dynamic
}}

# 4 Power Action hitboxes: Power Off / Reboot / Suspend / Hibernate
shape {{
    monitor =
    size = 46, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1284, -795
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl poweroff
}}
shape {{
    monitor =
    size = 46, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1346, -795
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl reboot
}}
shape {{
    monitor =
    size = 46, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1408, -795
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl suspend
}}
shape {{
    monitor =
    size = 46, 46
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1470, -795
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl hibernate
}}
"""
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(conf)
        return

    if preset == "ranger":
        outer_col = "168, 228, 57"
        inner_col = "255, 255, 255"
        font_col = "24, 48, 22"
        check_col = "159, 224, 51"
        placeholder_hex = "395b25"
        capslock_col = "228, 178, 102"
    else:
        outer_col = "94, 102, 153"
        inner_col = "255, 255, 255"
        font_col = "61, 44, 11"
        check_col = "242, 200, 92"
        placeholder_hex = "705626"
        capslock_col = "217, 119, 6"

    crimson = "198, 40, 40"

    # Stage geometry (1920x1200, card 1210x555 @ 1.15x -> FX=264.25, FY=288.875)
    conf = f"""# Ronan Shell PlasmaLogin-Style RPG Lockscreen — {t['name']}
# preset={preset}
general {{
    hide_cursor = false
    ignore_empty_input = true
    fractional_scaling = 2
    immediate_render = true
}}

animations {{
    enabled = true
    bezier = linear, 1, 1, 0, 0
    animation = fadeIn, 1, 2, linear
    animation = fadeOut, 1, 2, linear
    animation = inputFieldDots, 0
    animation = inputFieldColors, 0
    animation = inputFieldWidth, 0
    animation = inputFieldFade, 0
}}

background {{
    monitor =
    path = {cache}/lock-wallpaper
    color = rgba(10, 13, 18, 1.0)
    blur_passes = 1
    blur_size = 6
    noise = 0
    contrast = 1.02
    brightness = 0.88
    vibrancy = 0.16
}}

# ==========================================================
# FULL-SCREEN PLASMALOGIN-STYLE RPG STAGE (1920x1200 @2x)
# ==========================================================
image {{
    monitor =
    path = {cache}/lock-rpg-stage-bg.png
    size = 1200
    rounding = 0
    border_size = 0
    position = 0, 0
    halign = center
    valign = center
    zindex = 1
}}

# ==========================================================
# DYNAMIC LIVE OVERLAYS (Media, Clock, Uptime, Stats, Stance)
# ==========================================================
image {{
    monitor =
    path = {cache}/lock-rpg-top-right.png
    size = 44
    rounding = 0
    border_size = 0
    position = -36, -13
    halign = right
    valign = top
    zindex = 3
    reload_time = 5
    reload_cmd = /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}

image {{
    monitor =
    path = {cache}/lock-rpg-uptime.png
    size = 30
    rounding = 0
    border_size = 0
    position = 1449, -250
    halign = left
    valign = top
    zindex = 3
}}

image {{
    monitor =
    path = {cache}/lock-rpg-right-live.png
    size = 160
    rounding = 0
    border_size = 0
    position = 1036, -499
    halign = left
    valign = top
    zindex = 3
}}

image {{
    monitor =
    path = {cache}/lock-rpg-stances.png
    size = 154
    rounding = 0
    border_size = 0
    position = 1166, -786
    halign = left
    valign = top
    zindex = 3
}}

# ==========================================================
# LIVE PASSPHRASE INPUT PILL
# ==========================================================
input-field {{
    monitor =
    size = 432, 43
    outline_thickness = 2
    dots_size = 0.24
    dots_spacing = 0.30
    dots_center = true
    dots_rounding = 2
    outer_color = rgba({outer_col}, 1.0)
    inner_color = rgba({inner_col}, 0.94)
    font_color = rgb({font_col})
    fade_on_empty = false
    placeholder_text = <span foreground="##{placeholder_hex}">Speak passphrase to resume realm...</span>
    hide_input = false
    rounding = 21
    check_color = rgb({check_col})
    fail_color = rgb({crimson})
    fail_text = <b>Wrong passphrase [$ATTEMPTS]</b>
    capslock_color = rgb({capslock_col})
    bothlock_color = rgb({capslock_col})
    numlock_color = -1
    position = 1036, -658
    halign = left
    valign = top
    zindex = 5
}}

# ==========================================================
# INTERACTIVE HITBOXES (Media, Power Chips, Guard Stance)
# ==========================================================
# Top-right media pill: play/pause
shape {{
    monitor =
    size = 340, 34
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = -388, -18
    halign = right
    valign = top
    zindex = 6
    onclick = playerctl play-pause; /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}

# Left & right outer diamond buttons: Prev / Next track
shape {{
    monitor =
    size = 64, 64
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 175, -576
    halign = left
    valign = top
    zindex = 6
    onclick = playerctl previous; /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}
shape {{
    monitor =
    size = 64, 64
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1681, -576
    halign = left
    valign = top
    zindex = 6
    onclick = playerctl next; /usr/bin/python3 {scripts}/render-lock-hud.py --topbar
}}

# 4 Power Chips: QUIT REALM / RESPAWN / REST / STASIS
shape {{
    monitor =
    size = 134, 32
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1036, -711
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl poweroff
}}
shape {{
    monitor =
    size = 134, 32
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1180, -711
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl reboot
}}
shape {{
    monitor =
    size = 134, 32
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1324, -711
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl suspend
}}
shape {{
    monitor =
    size = 134, 32
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1468, -711
    halign = left
    valign = top
    zindex = 6
    onclick = systemctl hibernate
}}

# 3 GUARD STANCE cards: ECO / PERF / BALANCED
shape {{
    monitor =
    size = 116, 112
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1190, -808
    halign = left
    valign = top
    zindex = 6
    onclick = powerprofilesctl set power-saver; /usr/bin/python3 {scripts}/render-lock-hud.py --dynamic
}}
shape {{
    monitor =
    size = 116, 112
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1319, -808
    halign = left
    valign = top
    zindex = 6
    onclick = powerprofilesctl set performance; /usr/bin/python3 {scripts}/render-lock-hud.py --dynamic
}}
shape {{
    monitor =
    size = 116, 112
    color = rgba(0, 0, 0, 0.0)
    border_size = 0
    position = 1448, -808
    halign = left
    valign = top
    zindex = 6
    onclick = powerprofilesctl set balanced; /usr/bin/python3 {scripts}/render-lock-hud.py --dynamic
}}
"""
    _atomic_write(path, conf)

    # Regenerate HUD PNG assets to match the new theme palette when Cairo is available
    hud_script = os.path.join(scripts, "render-lock-hud.py")
    if os.path.isfile(hud_script):
        try:
            import subprocess
            subprocess.Popen(
                ["/usr/bin/python3", hud_script, "--static", "--force", "--dynamic"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception:
            pass


def apply_starship_theme(theme):
    targets = [os.path.expanduser("~/.config/starship.toml")]
    db_root = os.path.expanduser("~/distrobox")
    if os.path.isdir(db_root):
        for entry in sorted(os.listdir(db_root)):
            cand = os.path.join(db_root, entry, ".config", "starship.toml")
            if os.path.isfile(cand):
                targets.append(cand)
    toml = f"""add_newline = false

format = \"\"\"
[](fg:{theme['bg_hover']})\\
$os\\
$username\\
$hostname\\
[](fg:{theme['bg_hover']} bg:{theme['bg_card_alt']})\\
$directory\\
[](fg:{theme['bg_card_alt']} bg:{theme['bg_card']})\\
$git_branch\\
$time\\
[](fg:{theme['bg_card']}) \"\"\"

[os]
disabled = false
style = "bg:{theme['bg_hover']} fg:{theme['accent']} bold"
format = "[ $symbol ]($style)"

[os.symbols]
Arch = "󰣇"
Ubuntu = ""
Fedora = ""
Gentoo = ""
openSUSE = ""
Debian = ""
Kali = ""
Alpine = ""
NixOS = ""
FreeBSD = ""
AlmaLinux = ""

[username]
show_always = true
style_user = "bg:{theme['bg_hover']} fg:{theme['text_bright']} bold"
style_root = "bg:{theme['bg_hover']} fg:{theme['red']} bold"
format = "[$user]($style)"

[hostname]
ssh_only = false
style = "bg:{theme['bg_hover']} fg:{theme['text']} bold"
format = "[@$hostname ]($style)"

[directory]
style = "bg:{theme['bg_card_alt']} fg:{theme['secondary']} bold"
format = "[ $path ]($style)"
truncation_length = 3
truncation_symbol = "…/"

[git_branch]
symbol = ""
style = "bg:{theme['bg_card']} fg:{theme['green']} bold"
format = "[ $symbol $branch ]($style)"

[time]
disabled = false
time_format = "%H:%M"
style = "bg:{theme['bg_card']} fg:{theme['muted']} bold"
format = "[ 󰥔 $time ]($style)"
"""
    for path in targets:
        if os.path.isdir(os.path.dirname(os.path.realpath(path))):
            _atomic_write(path, toml)


def apply_fastfetch_theme(theme):
    ff_dirs = [os.path.expanduser("~/.config/fastfetch")]
    db_root = os.path.expanduser("~/distrobox")
    if os.path.isdir(db_root):
        for entry in sorted(os.listdir(db_root)):
            d = os.path.join(db_root, entry, ".config", "fastfetch")
            if os.path.isdir(d):
                ff_dirs.append(d)
    mod_colors = {
        "os": theme["blue"],
        "kernel": theme["tertiary"],
        "uptime": theme["aqua"],
        "wm": theme["secondary"],
        "terminal": theme["blue"],
        "shell": theme["green"],
        "cpu": theme["accent"],
        "gpu": theme["red"],
        "memory": theme["aqua"],
        "disk": theme["green"],
    }
    for ff_dir in ff_dirs:
        if not os.path.isdir(ff_dir):
            continue
        for fname in ("config.jsonc", "container.jsonc", "nixos.jsonc"):
            fpath = os.path.join(ff_dir, fname)
            if not os.path.isfile(fpath):
                continue
            try:
                with open(fpath, "r", encoding="utf-8") as fh:
                    data = json.load(fh)
            except (OSError, json.JSONDecodeError):
                continue
            disp = data.setdefault("display", {})
            disp["color"] = {
                "keys": theme["tertiary"],
                "title": theme["secondary"],
                "output": theme["text"],
                "separator": theme["bg_muted"],
            }
            for mod in data.get("modules", []):
                if isinstance(mod, dict) and mod.get("type") in mod_colors:
                    mod["keyColor"] = mod_colors[mod["type"]]
            _atomic_write(fpath, json.dumps(data, indent=2) + "\n")


def _signal_pid_file(filename, sig):
    path = os.path.join(ronan_common.RUNTIME_DIR, filename)
    if not os.path.isfile(path):
        return False
    try:
        with open(path, "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
        os.kill(pid, sig)
        return True
    except (OSError, ValueError):
        return False


def reload_shell_daemons(cfg=None):
    """Live-reload native Quickshell host and any optional legacy GTK/Waybar daemons."""
    import shell_config

    invalidate_cache()
    cfg = cfg or shell_config.load_settings()
    shell_config.apply_bar_settings(cfg)
    qs_host = os.path.join(ronan_common.CONFIG_DIR, "quickshell")
    if os.path.exists("/usr/bin/qs") and os.path.isfile(os.path.join(qs_host, "shell.qml")):
        ronan_common.run_output("/usr/bin/qs", "-p", qs_host, "ipc", "call", "theme", "reload")
    ronan_common.send_popup_cmd("reload-theme")
    if not ronan_common.send_daemon_cmd("reload-theme"):
        _signal_pid_file("widgets.pid", signal.SIGUSR1)
        _signal_pid_file("dock.pid", signal.SIGUSR2)
        _signal_pid_file("notify.pid", signal.SIGUSR2)
        _signal_pid_file("osd.pid", signal.SIGUSR2)
        _signal_pid_file("edge-drawer.pid", signal.SIGUSR2)
    _signal_pid_file("fly-pie.pid", signal.SIGUSR2)
    return True


def find_theme_by_wallpaper(path):
    """Return theme ID matching `path` by canonical realpath, or None."""
    if not path:
        return None
    target = os.path.realpath(os.path.expanduser(path))
    for t in list_themes():
        wp = t.get("wallpaper", "")
        if wp and os.path.realpath(os.path.expanduser(wp)) == target:
            return t["id"]
    return None


def _wallswitch_dir_match(wp_path):
    """Prefer matching path inside ~/Pictures/Wallpapers so wallswitch index matches."""
    real = os.path.realpath(os.path.expanduser(wp_path))
    ws_dir = os.path.expanduser("~/Pictures/Wallpapers")
    if os.path.isdir(ws_dir):
        for entry in sorted(os.listdir(ws_dir)):
            cand = os.path.join(ws_dir, entry)
            if os.path.realpath(cand) == real:
                return cand
    return os.path.abspath(os.path.expanduser(wp_path))


def sync_wallswitch_state(theme=None):
    """Sync wallswitch palette, friendly labels, theme metadata, and active wallpaper state."""
    t = theme or get_theme()
    pal_path = os.path.join(ronan_common.CACHE_DIR, "wallswitch-palette.json")
    labels_path = os.path.join(ronan_common.CACHE_DIR, "wallswitch-labels.json")
    meta_path = os.path.join(ronan_common.CACHE_DIR, "wallswitch-meta.json")
    state_path = os.path.expanduser("~/.local/state/wallswitch/wallpaper")

    pal = {
        "surface": t["bg_deep"],
        "surface_container": t["bg_surface"],
        "surface_container_high": t["bg_card"],
        "on_surface": t["text"],
        "on_surface_variant": t["subtext"],
        "primary": t["accent"],
        "on_primary": t["bg_deep"],
        "secondary": t["secondary"],
        "tertiary": t["tertiary"],
        "outline": t["bg_muted"],
    }
    _atomic_write(pal_path, json.dumps(pal, indent=2) + "\n")

    labels = {}
    meta = {}
    for item in list_themes():
        wp = item.get("wallpaper", "")
        if wp:
            real_wp = os.path.realpath(os.path.expanduser(wp))
            labels[real_wp] = f"{item['name']}  ·  {item.get('description', '')}"
            meta[real_wp] = {
                "id": item["id"],
                "name": item["name"],
                "description": item.get("description", ""),
                "accent": item["accent"],
                "secondary": item["secondary"],
                "bg_deep": item["bg_deep"],
                "preview_colors": list(item.get("preview_colors", [])),
            }
    _atomic_write(labels_path, json.dumps(labels, indent=2) + "\n")
    _atomic_write(meta_path, json.dumps(meta, indent=2) + "\n")

    active_wp = t.get("wallpaper", "") or ronan_common.get_current_wallpaper()
    if active_wp and os.path.exists(os.path.expanduser(active_wp)):
        _atomic_write(state_path, _wallswitch_dir_match(active_wp) + "\n")


def _rgb_to_hex(r, g, b):
    return f"#{max(0, min(255, int(round(r)))):02x}{max(0, min(255, int(round(g)))):02x}{max(0, min(255, int(round(b)))):02x}"


def _hsv_to_hex(h, s, v):
    import colorsys
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, max(0.0, min(1.0, s)), max(0.0, min(1.0, v)))
    return _rgb_to_hex(r * 255.0, g * 255.0, b * 255.0)


def sync_palette_from_wallpaper(wp_path, write=True):
    """Derive a dark-obsidian wallswitch palette from an arbitrary wallpaper image."""
    import colorsys

    fallback = {
        "surface": "#141210",
        "surface_container": "#1d1a16",
        "surface_container_high": "#2a251e",
        "on_surface": "#f5f1e6",
        "on_surface_variant": "#c4bba8",
        "primary": "#f5bf56",
        "on_primary": "#141210",
        "secondary": "#c9944a",
        "tertiary": "#ffe084",
        "outline": "#524738",
    }
    try:
        from PIL import Image
    except ImportError:
        if write:
            pal_path = os.path.join(ronan_common.CACHE_DIR, "wallswitch-palette.json")
            _atomic_write(pal_path, json.dumps(fallback, indent=2) + "\n")
        return fallback

    expanded = os.path.expanduser(wp_path or "")
    best_h, best_s, best_v = None, 0.0, 0.0
    best_score = -1.0
    try:
        with Image.open(expanded) as img:
            sample = img.convert("RGB").resize((64, 64))
            for r, g, b in sample.getdata():
                h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
                if v < 0.14 or v > 0.96 or s < 0.18:
                    continue
                score = (s ** 1.35) * v
                if score > best_score:
                    best_score = score
                    best_h, best_s, best_v = h, s, v
    except OSError:
        best_h = None

    if best_h is None:
        pal = fallback
    else:
        hue = best_h
        prim_s = max(0.55, min(0.88, best_s))
        prim_v = max(0.82, min(0.96, best_v))
        pal = {
            "surface": _hsv_to_hex(hue, 0.18, 0.08),
            "surface_container": _hsv_to_hex(hue, 0.20, 0.12),
            "surface_container_high": _hsv_to_hex(hue, 0.22, 0.17),
            "on_surface": _hsv_to_hex(hue, 0.08, 0.96),
            "on_surface_variant": _hsv_to_hex(hue, 0.14, 0.77),
            "primary": _hsv_to_hex(hue, prim_s, prim_v),
            "on_primary": _hsv_to_hex(hue, 0.22, 0.08),
            "secondary": _hsv_to_hex((hue + 0.04) % 1.0, max(0.45, prim_s * 0.85), max(0.70, prim_v * 0.85)),
            "tertiary": _hsv_to_hex((hue - 0.04) % 1.0, max(0.35, prim_s * 0.65), 0.98),
            "outline": _hsv_to_hex(hue, 0.24, 0.32),
        }

    if write:
        pal_path = os.path.join(ronan_common.CACHE_DIR, "wallswitch-palette.json")
        _atomic_write(pal_path, json.dumps(pal, indent=2) + "\n")
    return pal


def apply_theme(theme_id, sync_wallpaper=None, notify=False):
    """Apply a complete shell theme across settings, external tools, wallpaper, and live daemons."""
    import shell_config

    themes_map = _load_all_themes_map()
    if theme_id not in themes_map:
        raise ValueError(f"Unknown theme: {theme_id}")
    t = copy.deepcopy(themes_map[theme_id])

    cfg = shell_config.load_settings()
    cfg["appearance"]["theme"] = t["id"]
    cfg["appearance"]["accent"] = t["accent"]
    cfg["appearance"]["accent_name"] = t["accent_name"]
    cfg = shell_config.save_settings(cfg)
    _atomic_write(ACTIVE_THEME_CACHE, json.dumps(t, indent=2) + "\n")
    invalidate_cache()

    apply_wofi_theme(t)
    apply_mako_theme(t)
    apply_niri_theme(t)
    apply_kitty_theme(t)
    apply_gtk_cyber_window_theme(t)
    apply_gtk_traffic_lights_theme(t)
    apply_hyprlock_theme(t)
    apply_starship_theme(t)
    apply_fastfetch_theme(t)

    # Sync user-local Papirus-Dark-Ronan folder color with the active theme when enabled
    if bool(cfg["appearance"].get("icon_sync_theme", True)):
        try:
            import papirus_icon_manager

            cur_icon = ""
            gtk3 = os.path.expanduser("~/.config/gtk-3.0/settings.ini")
            if os.path.isfile(gtk3):
                with open(gtk3, "r", encoding="utf-8", errors="replace") as fh:
                    m = re.search(r"^gtk-icon-theme-name=(.+)$", fh.read(), re.MULTILINE)
                    if m:
                        cur_icon = m.group(1).strip()
            if cur_icon == papirus_icon_manager.RONAN_ICON_THEME:
                col = papirus_icon_manager.recommended_color_for_theme(t["id"])
                papirus_icon_manager.set_papirus_color(col, apply_global=False, clear_caches=True)
                cfg["appearance"]["papirus_folder_color"] = col
                cfg = shell_config.save_settings(cfg)
        except Exception:
            pass

    if sync_wallpaper is None:
        sync_wallpaper = bool(cfg["appearance"].get("theme_sync_wallpaper", True))
    wp = os.path.expanduser(t.get("wallpaper", "")) if t.get("wallpaper") else ""
    vwp = os.path.expanduser(t.get("video_wallpaper", "")) if t.get("video_wallpaper") else ""
    if sync_wallpaper:
        if vwp and os.path.isfile(vwp) and shutil.which("mpvpaper"):
            ronan_common.apply_video_wallpaper(
                vwp,
                poster_path=wp if (wp and os.path.isfile(wp)) else None,
            )
        elif wp and os.path.isfile(wp):
            ronan_common.apply_wallpaper(wp, accent=t["accent"])

    sync_wallswitch_state(t)
    reload_shell_daemons(cfg)

    if notify and shutil.which("notify-send"):
        time.sleep(0.12)
        try:
            subprocess.Popen(
                [
                    "notify-send",
                    "-a",
                    "Ronan Shell",
                    "-u",
                    "low",
                    "-t",
                    "2400",
                    f"Theme: {t['name']}",
                    t.get("description", ""),
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass
    return t


def cycle_theme(direction=1, sync_wallpaper=None, notify=True):
    themes = list_themes()
    if not themes:
        return None
    cur = get_active_theme_id()
    ids = [t["id"] for t in themes]
    idx = ids.index(cur) if cur in ids else 0
    nxt = ids[(idx + direction) % len(ids)]
    return apply_theme(nxt, sync_wallpaper=sync_wallpaper, notify=notify)
