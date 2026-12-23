#!/usr/bin/env python3
"""Fast flat application list JSON for Quickshell Minimalist Launcher (Mod+Space)."""
import json
import os
import sys

HOME = os.path.expanduser("~")
CONFIG_DIR = os.path.join(HOME, ".config", "ronan-shell")

for _d in (
    os.path.join(CONFIG_DIR, "scripts"),
    os.path.join(CONFIG_DIR, "quickshell", "menus"),
    "/home/ronancalloway/Ronan-Shell-Workspace/ronan-shell/scripts",
    "/home/ronancalloway/Ronan-Shell-Workspace/ronan-shell/quickshell/menus",
):
    if os.path.isdir(_d) and _d not in sys.path:
        sys.path.insert(0, _d)

import gi

gi.require_version("Gio", "2.0")
from gi.repository import Gio

import menu_data


def main():
    apps = []
    seen = set()
    for app_info in Gio.AppInfo.get_all():
        if not app_info.should_show():
            continue
        node = menu_data._app_node_from_gio(app_info, fallback_glyph="󰣆")
        if node is None:
            continue
        key = (node["label"].lower(), node["exec"])
        if key in seen:
            continue
        seen.add(key)
        apps.append({
            "name": node["label"],
            "sub": node["sub"] or "",
            "exec": node["exec"],
            "terminal": node["terminal"],
            "icon_path": node["icon_path"],
            "glyph": "󰣆",
        })
    apps.sort(key=lambda a: a["name"].lower())
    print(json.dumps(apps, ensure_ascii=False))


if __name__ == "__main__":
    main()

