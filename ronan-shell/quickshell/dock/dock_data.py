#!/usr/bin/env python3
"""Resolve dock pins, desktop icons, and running Niri windows as JSON for Quickshell Dock."""

import json
import os
import shlex
import subprocess
import sys

import gi

gi.require_version("Gio", "2.0")
gi.require_version("Gtk", "3.0")
from gi.repository import Gio, Gtk

HOME = os.path.expanduser("~")
PINS_FILE = os.path.join(HOME, ".config", "ronan-shell", "dock-pins.json")
FALLBACK_APP_DIRS = [
    os.path.join(HOME, ".local", "share", "applications"),
    "/usr/share/applications",
    "/usr/local/share/applications",
]


def _resolve_icon(gicon, fallback_name=""):
    theme = Gtk.IconTheme.get_default()
    if theme is None:
        return ""
    if gicon is not None:
        info = theme.lookup_by_gicon(gicon, 64, Gtk.IconLookupFlags.FORCE_SVG)
        if info is not None:
            fn = info.get_filename()
            if fn and os.path.isfile(fn):
                return "file://" + fn
    for name in (fallback_name, fallback_name.lower(), fallback_name.rsplit(".", 1)[-1].lower()):
        if not name:
            continue
        if os.path.isabs(name) and os.path.isfile(name):
            return "file://" + name
        info = theme.lookup_icon(name, 64, Gtk.IconLookupFlags.FORCE_SVG)
        if info is not None:
            fn = info.get_filename()
            if fn and os.path.isfile(fn):
                return "file://" + fn
    return ""


def _load_desktop(desktop_id):
    try:
        app = Gio.DesktopAppInfo.new(desktop_id)
        if app is not None:
            return app
    except Exception:
        pass
    for d in FALLBACK_APP_DIRS:
        p = os.path.join(d, desktop_id)
        if os.path.isfile(p):
            try:
                app = Gio.DesktopAppInfo.new_from_filename(p)
                if app is not None:
                    return app
            except Exception:
                pass
    return None


def _clean_exec(raw):
    if not raw:
        return ""
    parts = [p for p in shlex.split(raw) if not p.startswith("%")]
    return " ".join(shlex.quote(p) for p in parts)


def _niri_windows():
    try:
        out = subprocess.check_output(["niri", "msg", "-j", "windows"], text=True, stderr=subprocess.DEVNULL)
        data = json.loads(out)
        return data if isinstance(data, list) else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def main():
    pins = []
    try:
        with open(PINS_FILE, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if isinstance(raw, list):
            pins = [x for x in raw if isinstance(x, str)]
    except (OSError, ValueError):
        pass

    windows = _niri_windows()
    win_by_app = {}
    for w in windows:
        aid = (w.get("app_id") or "").lower()
        if not aid:
            continue
        win_by_app.setdefault(aid, []).append(w)

    items = []
    matched_aids = set()

    for did in pins:
        app = _load_desktop(did)
        if app is None:
            continue
        name = app.get_display_name() or app.get_name() or did.replace(".desktop", "")
        raw_exec = app.get_string("Exec") or ""
        cmd = _clean_exec(raw_exec)
        terminal = bool(app.get_boolean("Terminal")) if hasattr(app, "get_boolean") else False
        if terminal and cmd:
            cmd = f"kitty -e {cmd}"
        icon = _resolve_icon(app.get_icon(), did.replace(".desktop", ""))

        base_id = did.replace(".desktop", "").lower()
        short_id = base_id.rsplit(".", 1)[-1]
        startup_wm = (app.get_string("StartupWMClass") or "").lower()

        matched_wins = []
        for cand in (base_id, short_id, startup_wm):
            if cand and cand in win_by_app:
                matched_wins.extend(win_by_app[cand])
                matched_aids.add(cand)

        focused = any(bool(w.get("is_focused")) for w in matched_wins)
        win_id = matched_wins[0].get("id") if matched_wins else 0

        items.append({
            "id": did,
            "name": name,
            "icon": icon,
            "exec": cmd,
            "running": len(matched_wins) > 0,
            "focused": focused,
            "win_id": win_id or 0,
            "pinned": True,
        })

    # Append unpinned running windows
    for aid, wlist in win_by_app.items():
        if aid in matched_aids or aid.rsplit(".", 1)[-1] in matched_aids:
            continue
        app = _load_desktop(aid + ".desktop")
        name = (app.get_display_name() if app else None) or wlist[0].get("title") or aid
        icon = _resolve_icon(app.get_icon() if app else None, aid)
        focused = any(bool(w.get("is_focused")) for w in wlist)
        win_id = wlist[0].get("id") or 0
        items.append({
            "id": aid,
            "name": name[:28],
            "icon": icon,
            "exec": "",
            "running": True,
            "focused": focused,
            "win_id": win_id,
            "pinned": False,
        })

    print(json.dumps({"items": items}, separators=(",", ":")))


if __name__ == "__main__":
    main()

