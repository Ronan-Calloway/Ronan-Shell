#!/usr/bin/env python3
"""Resolve dock pins, container-aware Niri windows, and pin-management actions for Quickshell Dock."""

import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
PINS_FILE = os.path.join(HOME, ".config", "ronan-shell", "dock-pins.json")
RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
os.makedirs(RUNTIME_DIR, exist_ok=True)
PINS_CACHE_FILE = os.path.join(RUNTIME_DIR, "dock-pins-resolved.json")
FALLBACK_APP_DIRS = [
    os.path.join(HOME, ".local", "share", "applications"),
    "/usr/share/applications",
    "/usr/local/share/applications",
]
KNOWN_CONTAINERS = ("opensuse", "ubuntu", "alma")

_GIO_READY = False
_Gio = None
_DesktopAppInfo = None
_UNPINNED_ICON_CACHE = {}
_ICON_INDEX_SIG = ""
_CANDY_INDEX = {}
_THEME_INDEX = {}

_ICON_EXT_PRIORITY = {".svg": 0, ".png": 1, ".xpm": 2}
_ICON_SEARCH_ROOTS = (
    os.path.join(HOME, ".local", "share", "icons"),
    os.path.join(HOME, ".icons"),
    os.path.join(HOME, ".local", "share", "flatpak", "exports", "share", "icons"),
    "/var/lib/flatpak/exports/share/icons",
    "/usr/local/share/icons",
    "/usr/share/icons",
)
_SIZE_PRIORITY = (
    "scalable", "64x64", "48x48", "128x128", "96x96", "256x256", "512x512",
    "64", "48", "128", "96", "256", "32x32", "32", "24x24", "22x22", "16x16", "16",
)
_CAT_PRIORITY = ("apps", "places", "categories", "devices", "preferences", "mimetypes", "status", "actions")

_CANDY_ALIASES = {
    "vscode": ("code", "visual-studio-code", "vscode"),
    "visual-studio-code": ("code", "visual-studio-code", "vscode"),
    "org.telegram.desktop": ("telegram", "telegram-desktop", "org.telegram.desktop"),
    "signal-desktop": ("signal", "signal-desktop"),
    "org.gnome.nautilus": ("org.gnome.Nautilus", "system-file-manager", "nautilus"),
    "steam": ("steam", "steam_icon"),
}


def _ensure_gio():
    global _GIO_READY, _Gio, _DesktopAppInfo
    if _GIO_READY:
        return
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio
    _Gio = Gio
    try:
        gi.require_version("GioUnix", "2.0")
        from gi.repository import GioUnix
        _DesktopAppInfo = GioUnix.DesktopAppInfo
    except (ValueError, ImportError):
        _DesktopAppInfo = Gio.DesktopAppInfo
    _GIO_READY = True


def _active_gtk_icon_theme():
    gtk3 = os.path.join(HOME, ".config", "gtk-3.0", "settings.ini")
    try:
        with open(gtk3, "r", encoding="utf-8", errors="replace") as fh:
            m = re.search(r"^gtk-icon-theme-name=(.+)$", fh.read(), re.MULTILINE)
            if m:
                return m.group(1).strip()
    except OSError:
        pass
    return "Papirus-Dark"


def _theme_inherits(theme_name):
    for root in _ICON_SEARCH_ROOTS:
        idx = os.path.join(root, theme_name, "index.theme")
        if os.path.isfile(idx):
            try:
                txt = open(idx, "r", encoding="utf-8", errors="replace").read(4096)
                m = re.search(r"^Inherits=(.+)$", txt, re.MULTILINE)
                if m:
                    return [x.strip() for x in m.group(1).split(",") if x.strip()]
            except OSError:
                pass
    return []


def _theme_chain(start_theme):
    chain = []
    seen = set()
    queue = [start_theme] if start_theme else []
    while queue:
        t = queue.pop(0)
        if not t or t in seen:
            continue
        seen.add(t)
        chain.append(t)
        for parent in _theme_inherits(t):
            if parent not in seen:
                queue.append(parent)
    if "hicolor" not in seen:
        chain.append("hicolor")
    return chain


def _scan_dir_into(index, dpath):
    if not os.path.isdir(dpath):
        return
    try:
        with os.scandir(dpath) as it:
            entries = sorted(
                (e for e in it if e.is_file(follow_symlinks=True)),
                key=lambda e: _ICON_EXT_PRIORITY.get(os.path.splitext(e.name)[1].lower(), 99),
            )
            for e in entries:
                stem, ext = os.path.splitext(e.name)
                if ext.lower() not in _ICON_EXT_PRIORITY:
                    continue
                if stem not in index:
                    index[stem] = e.path
                low = stem.lower()
                if low not in index:
                    index[low] = e.path
    except OSError:
        pass


def _index_single_theme(index, theme_name):
    for root in _ICON_SEARCH_ROOTS:
        tdir = os.path.join(root, theme_name)
        if not os.path.isdir(tdir):
            continue
        # Handle both `<size>/<cat>` (Papirus/hicolor) and `<cat>/<size>` (candy-icons)
        for cat in _CAT_PRIORITY:
            for sz in _SIZE_PRIORITY:
                _scan_dir_into(index, os.path.join(tdir, sz, cat))
                _scan_dir_into(index, os.path.join(tdir, cat, sz))


def _ensure_icon_indexes():
    global _ICON_INDEX_SIG, _CANDY_INDEX, _THEME_INDEX
    sig = _icon_theme_sig()
    if sig == _ICON_INDEX_SIG and (_CANDY_INDEX or _THEME_INDEX):
        return
    _ICON_INDEX_SIG = sig
    candy = {}
    _index_single_theme(candy, "candy-icons")
    _CANDY_INDEX = candy

    theme_idx = {}
    for tname in _theme_chain(_active_gtk_icon_theme()):
        _index_single_theme(theme_idx, tname)
    for flat_dir in (
        os.path.join(HOME, ".local", "share", "icons"),
        "/usr/share/pixmaps",
    ):
        _scan_dir_into(theme_idx, flat_dir)
    _THEME_INDEX = theme_idx


def _lookup_index(index, name):
    if not name or not index:
        return ""
    hit = index.get(name) or index.get(name.lower())
    if hit and os.path.isfile(hit):
        return "file://" + hit
    return ""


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
    tmp = PINS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(pins, fh, indent=2)
    os.replace(tmp, PINS_FILE)


def custom_pin_id(name, exec_cmd):
    raw = f"{(name or '').strip().lower()}|{(exec_cmd or '').strip()}"
    slug = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    return f"ronan-pin-{slug}.desktop"


def _ensure_custom_desktop(pin_id, name, exec_cmd, icon_path, terminal=False):
    local_dir = os.path.join(HOME, ".local", "share", "applications")
    os.makedirs(local_dir, exist_ok=True)
    dest = os.path.join(local_dir, pin_id)
    icon_val = (icon_path or "").strip()
    if icon_val.startswith("file://"):
        icon_val = icon_val[7:]
    if not icon_val:
        icon_val = "application-x-executable"
    safe_name = (name or pin_id).replace("\n", " ").strip()
    safe_exec = (exec_cmd or "").replace("\n", " ").strip()
    lines = [
        "[Desktop Entry]",
        "Type=Application",
        "Version=1.0",
        f"Name={safe_name}",
        f"Exec={safe_exec}",
        f"Icon={icon_val}",
        f"Terminal={'true' if terminal else 'false'}",
        "NoDisplay=true",
    ]
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    os.replace(tmp, dest)


def _expand_icon_names(names):
    out = []
    seen = set()
    for raw in names:
        if not raw:
            continue
        cands = []
        if raw.endswith("-symbolic"):
            cands.append(raw[:-9])
        cands.append(raw)
        low = raw.lower()
        if low != raw:
            cands.append(low)
        for alias in _CANDY_ALIASES.get(low, ()):
            cands.append(alias)
        for c in cands:
            if c and c not in seen:
                seen.add(c)
                out.append(c)
    return out


def _resolve_icon(gicon, fallback_name=""):
    _ensure_gio()
    if gicon is not None and isinstance(gicon, _Gio.FileIcon):
        try:
            fp = gicon.get_file().get_path()
            if fp and os.path.isfile(fp):
                return "file://" + fp
        except Exception:
            pass

    gicon_names = []
    if gicon is not None and isinstance(gicon, _Gio.ThemedIcon):
        gicon_names.extend(gicon.get_names() or [])
    for n in gicon_names:
        if n and os.path.isabs(n) and os.path.isfile(n):
            return "file://" + n

    _ensure_icon_indexes()
    gicon_cands = _expand_icon_names(gicon_names)

    # 1. Prefer candy-icons for the app's explicit gicon names
    for name in gicon_cands:
        hit = _lookup_index(_CANDY_INDEX, name)
        if hit:
            return hit

    # 2. Check active GTK icon theme / hicolor / pixmaps for explicit gicon names
    if gicon_names:
        for name in gicon_cands:
            hit = _lookup_index(_THEME_INDEX, name)
            if hit:
                return hit

    # 3. Fallback to app_id / desktop_id name (candy-icons first, then active theme)
    fb_names = []
    if fallback_name:
        if os.path.isabs(fallback_name) and os.path.isfile(fallback_name):
            return "file://" + fallback_name
        fb_names.extend([fallback_name, fallback_name.lower(), fallback_name.rsplit(".", 1)[-1].lower()])
    fb_cands = _expand_icon_names(fb_names)

    for name in fb_cands:
        hit = _lookup_index(_CANDY_INDEX, name)
        if hit:
            return hit

    for name in fb_cands:
        hit = _lookup_index(_THEME_INDEX, name)
        if hit:
            return hit
    return ""


def _load_desktop(desktop_id):
    _ensure_gio()
    try:
        app = _DesktopAppInfo.new(desktop_id)
        if app is not None:
            return app
    except Exception:
        pass
    for d in FALLBACK_APP_DIRS:
        p = os.path.join(d, desktop_id)
        if os.path.isfile(p):
            try:
                app = _DesktopAppInfo.new_from_filename(p)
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


def _icon_theme_sig():
    theme = ""
    gtk3 = os.path.join(HOME, ".config", "gtk-3.0", "settings.ini")
    try:
        with open(gtk3, "r", encoding="utf-8", errors="replace") as fh:
            m = re.search(r"^gtk-icon-theme-name=(.+)$", fh.read(), re.MULTILINE)
            if m:
                theme = m.group(1).strip()
    except OSError:
        pass
    folder_svg = os.path.join(HOME, ".local", "share", "icons", theme, "48x48", "places", "folder.svg")
    target = ""
    try:
        if theme and os.path.exists(folder_svg):
            target = os.path.realpath(folder_svg)
    except OSError:
        pass
    return f"candy-apps-v2|{theme}|{target}"


def _load_resolved_pins(force=False):
    icon_sig = _icon_theme_sig()
    try:
        st = os.stat(PINS_FILE)
        sig = f"{st.st_mtime_ns}:{st.st_size}:{icon_sig}"
    except OSError:
        sig = f"missing:{icon_sig}"

    if not force:
        try:
            with open(PINS_CACHE_FILE, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            if cached.get("sig") == sig and isinstance(cached.get("pins"), list):
                return cached["pins"]
        except (OSError, ValueError):
            pass

    pins = _load_pins()
    resolved = []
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
        cands = list(dict.fromkeys(c for c in (base_id, stripped_id, short_id, startup_wm, startup_wm_dash) if c))

        resolved.append({
            "id": did,
            "name": name,
            "icon": icon,
            "exec": cmd,
            "container": pin_cont,
            "cands": cands,
        })

    try:
        with open(PINS_CACHE_FILE, "w", encoding="utf-8") as fh:
            json.dump({"sig": sig, "pins": resolved}, fh, separators=(",", ":"))
    except OSError:
        pass
    return resolved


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


def _build_payload(force_pins=False):
    resolved_pins = _load_resolved_pins(force=force_pins)
    windows = _niri_windows()

    win_by_key = {}
    for w in windows:
        aid = (w.get("app_id") or "").lower()
        if not aid:
            continue
        w_cont = _detect_pid_container(w.get("pid"))
        win_by_key.setdefault((w_cont, aid), []).append(w)

    items = []
    matched_keys = set()

    for p in resolved_pins:
        pin_cont = p["container"]
        matched_wins = []
        for cand in p["cands"]:
            k = (pin_cont, cand)
            if k in win_by_key:
                matched_wins.extend(win_by_key[k])
                matched_keys.add(k)

        focused = any(bool(w.get("is_focused")) for w in matched_wins)
        win_id = matched_wins[0].get("id") if matched_wins else 0

        items.append({
            "id": p["id"],
            "name": p["name"],
            "icon": p["icon"],
            "exec": p["exec"],
            "running": len(matched_wins) > 0,
            "focused": focused,
            "win_id": win_id or 0,
            "pinned": True,
            "container": pin_cont,
        })

    for (w_cont, aid), wlist in win_by_key.items():
        if (w_cont, aid) in matched_keys or (w_cont, aid.rsplit(".", 1)[-1]) in matched_keys:
            continue
        cache_key = (w_cont, aid)
        if cache_key not in _UNPINNED_ICON_CACHE:
            did_cand = f"{w_cont}-{aid}.desktop" if w_cont else f"{aid}.desktop"
            app = _load_desktop(did_cand) or _load_desktop(f"{aid}.desktop")
            raw_exec = (app.get_string("Exec") or "") if app else ""
            _UNPINNED_ICON_CACHE[cache_key] = {
                "id": did_cand,
                "name": (app.get_display_name() if app else None) or "",
                "icon": _resolve_icon(app.get_icon() if app else None, aid),
                "exec": _clean_exec(raw_exec),
            }
        meta = _UNPINNED_ICON_CACHE[cache_key]
        name = meta["name"] or wlist[0].get("title") or aid
        if w_cont and w_cont not in name.lower():
            name = f"{name} ({w_cont})"
        focused = any(bool(w.get("is_focused")) for w in wlist)
        win_id = wlist[0].get("id") or 0
        items.append({
            "id": meta["id"],
            "name": name[:30],
            "icon": meta["icon"],
            "exec": meta["exec"],
            "running": True,
            "focused": focused,
            "win_id": win_id,
            "pinned": False,
            "container": w_cont,
        })

    return {"items": items}


def _watch_loop():
    last_out = ""
    def _emit(force=False):
        nonlocal last_out
        out = json.dumps(_build_payload(force_pins=force), separators=(",", ":"))
        if out != last_out:
            last_out = out
            print(out, flush=True)

    _emit(force=False)
    try:
        proc = subprocess.Popen(
            ["niri", "msg", "-j", "event-stream"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        for line in proc.stdout:
            if any(k in line for k in ("WindowOpenedOrChanged", "WindowClosed", "WindowFocusChanged", "WorkspaceActivated")):
                _emit(force=False)
    except (KeyboardInterrupt, BrokenPipeError, OSError):
        pass


def main():
    if len(sys.argv) >= 2 and sys.argv[1] == "--watch":
        _watch_loop()
        return

    force = False
    if len(sys.argv) >= 4 and sys.argv[1] == "--move-id":
        src_id = sys.argv[2]
        dst_id = sys.argv[3]
        pins = _load_pins()
        if src_id in pins and dst_id in pins and src_id != dst_id:
            src_i = pins.index(src_id)
            dst_i = pins.index(dst_id)
            item = pins.pop(src_i)
            pins.insert(dst_i, item)
            _save_pins(pins)
            force = True
    elif len(sys.argv) >= 4 and sys.argv[1] == "--move":
        src = int(sys.argv[2])
        dst = int(sys.argv[3])
        pins = _load_pins()
        if 0 <= src < len(pins) and 0 <= dst < len(pins) and src != dst:
            item = pins.pop(src)
            pins.insert(dst, item)
            _save_pins(pins)
            force = True
    elif len(sys.argv) >= 3 and sys.argv[1] == "--pin":
        did = sys.argv[2]
        pins = _load_pins()
        if did and did not in pins:
            pins.append(did)
            _save_pins(pins)
            force = True
    elif len(sys.argv) >= 3 and sys.argv[1] == "--unpin":
        did = sys.argv[2]
        pins = _load_pins()
        if did in pins:
            pins = [p for p in pins if p != did]
            _save_pins(pins)
            force = True

    elif len(sys.argv) >= 3 and sys.argv[1] in ("--toggle-pin-item", "--pin-item", "--unpin-item"):
        action = sys.argv[1]
        try:
            payload = json.loads(sys.argv[2])
        except ValueError:
            payload = {}
        name = (payload.get("name") or payload.get("label") or "").strip()
        exec_cmd = (payload.get("exec") or "").strip()
        icon_path = (payload.get("icon") or payload.get("icon_path") or "").strip()
        terminal = bool(payload.get("terminal", False))

        cand_did = (payload.get("desktop_id") or payload.get("pin_id") or payload.get("id") or "").strip()
        did = ""
        if cand_did.endswith(".desktop") and _load_desktop(cand_did) is not None:
            did = cand_did
        elif cand_did.startswith("ronan-pin-") and cand_did.endswith(".desktop"):
            did = cand_did
        else:
            did = custom_pin_id(name, exec_cmd)

        pins = _load_pins()
        currently_pinned = did in pins
        if action == "--pin-item":
            want_pin = True
        elif action == "--unpin-item":
            want_pin = False
        else:
            want_pin = not currently_pinned

        if want_pin:
            if not currently_pinned:
                if _load_desktop(did) is None and exec_cmd:
                    _ensure_custom_desktop(did, name, exec_cmd, icon_path, terminal=terminal)
                pins.append(did)
                _save_pins(pins)
                try:
                    os.remove(PINS_CACHE_FILE)
                except OSError:
                    pass
                force = True
            pinned_now = True
        else:
            if currently_pinned:
                pins = [p for p in pins if p != did]
                _save_pins(pins)
                if did.startswith("ronan-pin-"):
                    try:
                        os.remove(os.path.join(HOME, ".local", "share", "applications", did))
                    except OSError:
                        pass
                try:
                    os.remove(PINS_CACHE_FILE)
                except OSError:
                    pass
                force = True
            pinned_now = False

        print(json.dumps({"ok": True, "pinned": pinned_now, "pin_id": did, "pins": pins}, separators=(",", ":")))
        return

    print(json.dumps(_build_payload(force_pins=force), separators=(",", ":")))


if __name__ == "__main__":
    main()
