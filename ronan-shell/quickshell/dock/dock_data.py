#!/usr/bin/env python3
"""Resolve dock pins, container-aware Niri windows, and pin-management actions for Quickshell Dock."""

import json
import os
import re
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
KNOWN_CONTAINERS = ("opensuse", "ubuntu", "blueteam", "alma")


def _load_pins():
    try:
        with open(PINS_FILE, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        if isinstance(raw, list):
            return [x for x in raw if isinstance(x, str)]
    except (OSError, ValueError):
        pass
    return []


def _save_pins(pins):
    os.makedirs(os.path.dirname(PINS_FILE), exist_ok=True)
    with open(PINS_FILE, "w", encoding="utf-8") as fh:
        json.dump(pins, fh, indent=2)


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


def _detect_pin_container(desktop_id, raw_exec):
    did_low = desktop_id.lower()
    exec_low = (raw_exec or "").lower()
    for c in KNOWN_CONTAINERS:
        if did_low.startswith(c + "-") or f"distrobox-{c}-home" in exec_low:
            return c
        if re.search(rf"distrobox[- ]enter\s+(?:-n\s+|--name\s+)?{re.escape(c)}(?:\s|$)", exec_low):
            return c
    return ""


def _detect_pid_container(pid):
    if not pid:
        return ""
    try:
        with open(f"/proc/{int(pid)}/environ", "rb") as fh:
            env_bytes = fh.read()
        for entry in env_bytes.split(b"\x00"):
            if entry.startswith(b"CONTAINER_ID="):
                return entry.split(b"=", 1)[1].decode("utf-8", errors="ignore").strip().lower()
            if entry.startswith(b"HOME=") and b"distrobox-" in entry:
                m = re.search(rb"distrobox-([a-z0-9_-]+)-home", entry)
                if m:
                    return m.group(1).decode("utf-8", errors="ignore").lower()
    except OSError:
        pass
    return ""


def _niri_windows():
    try:
        out = subprocess.check_output(["niri", "msg", "-j", "windows"], text=True, stderr=subprocess.DEVNULL)
        data = json.loads(out)
        return data if isinstance(data, list) else []
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def _build_payload():
    pins = _load_pins()
    windows = _niri_windows()

    # Key: (container_name, app_id_lower) -> list of windows
    win_by_key = {}
    for w in windows:
        aid = (w.get("app_id") or "").lower()
        if not aid:
            continue
        w_cont = _detect_pid_container(w.get("pid"))
        w["_container"] = w_cont
        win_by_key.setdefault((w_cont, aid), []).append(w)

    items = []
    matched_keys = set()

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

        pin_cont = _detect_pin_container(did, raw_exec)
        base_id = did.replace(".desktop", "").lower()
        stripped_id = base_id[len(pin_cont) + 1:] if (pin_cont and base_id.startswith(pin_cont + "-")) else base_id
        short_id = stripped_id.rsplit(".", 1)[-1]
        startup_wm = (app.get_string("StartupWMClass") or "").lower()
        startup_wm_dash = startup_wm.replace(" ", "-")

        matched_wins = []
        for cand in dict.fromkeys((base_id, stripped_id, short_id, startup_wm, startup_wm_dash)):
            if not cand:
                continue
            k = (pin_cont, cand)
            if k in win_by_key:
                matched_wins.extend(win_by_key[k])
                matched_keys.add(k)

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
            "container": pin_cont,
        })

    # Append unpinned running windows
    for (w_cont, aid), wlist in win_by_key.items():
        if (w_cont, aid) in matched_keys or (w_cont, aid.rsplit(".", 1)[-1]) in matched_keys:
            continue
        did_cand = f"{w_cont}-{aid}.desktop" if w_cont else f"{aid}.desktop"
        app = _load_desktop(did_cand) or _load_desktop(f"{aid}.desktop")
        name = (app.get_display_name() if app else None) or wlist[0].get("title") or aid
        if w_cont and w_cont not in name.lower():
            name = f"{name} ({w_cont})"
        icon = _resolve_icon(app.get_icon() if app else None, aid)
        focused = any(bool(w.get("is_focused")) for w in wlist)
        win_id = wlist[0].get("id") or 0
        raw_exec = (app.get_string("Exec") or "") if app else ""
        items.append({
            "id": did_cand,
            "name": name[:30],
            "icon": icon,
            "exec": _clean_exec(raw_exec),
            "running": True,
            "focused": focused,
            "win_id": win_id,
            "pinned": False,
            "container": w_cont,
        })

    return {"items": items}


def main():
    if len(sys.argv) >= 4 and sys.argv[1] == "--move":
        src = int(sys.argv[2])
        dst = int(sys.argv[3])
        pins = _load_pins()
        if 0 <= src < len(pins) and 0 <= dst < len(pins) and src != dst:
            item = pins.pop(src)
            pins.insert(dst, item)
            _save_pins(pins)
    elif len(sys.argv) >= 3 and sys.argv[1] == "--pin":
        did = sys.argv[2]
        pins = _load_pins()
        if did and did not in pins:
            pins.append(did)
            _save_pins(pins)
    elif len(sys.argv) >= 3 and sys.argv[1] == "--unpin":
        did = sys.argv[2]
        pins = _load_pins()
        if did in pins:
            pins = [p for p in pins if p != did]
            _save_pins(pins)

    print(json.dumps(_build_payload(), separators=(",", ":")))


if __name__ == "__main__":
    main()
