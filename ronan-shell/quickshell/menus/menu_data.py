#!/usr/bin/env python3
"""Hierarchical JSON menu builder for Ronan Shell Quickshell Menus.

Produces exact XDG/GMenu & container hierarchies matching the original Python
launchers (`launcher.py`, `kali-launcher.py`, `db-launcher.py`, `nix-launcher.py`,
`bsd-launcher.py`) with resolved `file://` icon paths and no empty directories.
"""
import glob
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(HOME, ".cache", "ronan-shell")
CACHE_VERSION = 3

_GTK_READY = False
Gio = None
GLib = None
Gtk = None
ronan_common = None
_ICON_THEME = None
_CANDY_THEME = None

_CANDY_ALIASES = {
    "vscode": ("code", "visual-studio-code", "vscode"),
    "visual-studio-code": ("code", "visual-studio-code", "vscode"),
    "org.telegram.desktop": ("telegram", "telegram-desktop", "org.telegram.desktop"),
    "signal-desktop": ("signal", "signal-desktop"),
    "org.gnome.nautilus": ("org.gnome.Nautilus", "system-file-manager", "nautilus"),
    "applications-graphics": ("applications-graphics", "graphics-viewer-document", "preferences-desktop-color"),
    "help-about": ("help-about", "help-info", "help-browser"),
}


def _ensure_gtk():
    global _GTK_READY, Gio, GLib, Gtk, ronan_common, _ICON_THEME, _CANDY_THEME
    if _GTK_READY:
        return
    for _p in (
        "/home/ronancalloway/Ronan-Shell-Modern/ronan-shell/scripts",
        os.path.join(HOME, ".config", "ronan-shell", "scripts"),
    ):
        if os.path.isdir(_p) and _p not in sys.path:
            sys.path.insert(0, _p)
    import gi
    gi.require_version("Gio", "2.0")
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gio as _Gio, GLib as _GLib, Gtk as _Gtk
    import ronan_common as _rc
    Gio = _Gio
    GLib = _GLib
    Gtk = _Gtk
    ronan_common = _rc
    try:
        Gtk.init_check([])
    except Exception:
        pass
    _ICON_THEME = Gtk.IconTheme.get_default()
    try:
        ct = Gtk.IconTheme()
        ct.set_custom_theme("candy-icons")
        _CANDY_THEME = ct
    except Exception:
        _CANDY_THEME = None
    _GTK_READY = True


def compute_menu_signature(kind="launcher", extra_paths=()):
    """Compute a fast per-kind signature across ONLY the desktop/cache paths that affect this menu.

    Crucially, `launcher` and `kali-launcher` do NOT hash `bsd-cache` or `/run/systemd/machines`
    so background VM polling (`bsd-waybar.py`) never invalidates the Applications menu cache.
    """
    desktop_stat_paths = [
        os.path.abspath(__file__),
        "/usr/share/applications",
        "/usr/local/share/applications",
        os.path.join(HOME, ".local", "share", "applications"),
        "/var/lib/flatpak/exports/share/applications",
        os.path.join(HOME, ".local", "share", "flatpak", "exports", "share", "applications"),
        "/etc/xdg/menus",
        os.path.join(HOME, ".config", "menus"),
    ]
    stat_paths = [os.path.abspath(__file__)]
    content_paths = []

    if kind == "launcher":
        stat_paths.extend(desktop_stat_paths)
        content_paths.extend([
            os.path.join(CACHE_DIR, "db-list-cache.json"),
            os.path.join(CACHE_DIR, "nix-apps.json"),
        ])
        db_dir = os.path.join(CACHE_DIR, "db-cache")
        if os.path.isdir(db_dir):
            try:
                for fn in sorted(os.listdir(db_dir)):
                    if fn.endswith(".json"):
                        content_paths.append(os.path.join(db_dir, fn))
            except OSError:
                pass
    elif kind == "kali-launcher":
        stat_paths.extend(desktop_stat_paths)
    elif kind == "db-launcher":
        stat_paths.append(os.path.join(HOME, ".local", "share", "applications"))
        content_paths.append(os.path.join(CACHE_DIR, "db-list-cache.json"))
        db_dir = os.path.join(CACHE_DIR, "db-cache")
        if os.path.isdir(db_dir):
            try:
                for fn in sorted(os.listdir(db_dir)):
                    if fn.endswith(".json"):
                        content_paths.append(os.path.join(db_dir, fn))
            except OSError:
                pass
    elif kind == "nix-launcher":
        stat_paths.append("/run/systemd/machines")
        content_paths.append(os.path.join(CACHE_DIR, "nix-apps.json"))
    elif kind == "bsd-launcher":
        bsd_dir = os.path.join(CACHE_DIR, "bsd-cache")
        if os.path.isdir(bsd_dir):
            try:
                for fn in sorted(os.listdir(bsd_dir)):
                    if fn.endswith(".json"):
                        content_paths.append(os.path.join(bsd_dir, fn))
            except OSError:
                pass
    else:
        stat_paths.extend(desktop_stat_paths)

    for p in extra_paths:
        if p.endswith(".json"):
            content_paths.append(p)
        else:
            stat_paths.append(p)

    h = hashlib.sha256()
    h.update(f"v{CACHE_VERSION}|{kind}\n".encode("utf-8"))
    for p in sorted(set(stat_paths)):
        try:
            st = os.stat(p)
            h.update(f"S|{p}|{st.st_mtime_ns}|{st.st_size}\n".encode("utf-8"))
        except OSError:
            h.update(f"S|{p}|missing\n".encode("utf-8"))
    for p in sorted(set(content_paths)):
        try:
            with open(p, "rb") as fh:
                data = fh.read()
            h.update(f"C|{p}|{len(data)}|".encode("utf-8"))
            h.update(data)
            h.update(b"\n")
        except OSError:
            h.update(f"C|{p}|missing\n".encode("utf-8"))
    return h.hexdigest()


_ICON_CACHE = {}
_FIELD_CODE_RE = re.compile(r"\s+%[fFuUdDnNickvm]")
_KALI_GENERIC_LOGO = os.path.join(HOME, ".config", "ronan-shell", "assets", "kali-logo.svg")

_KALI_SUBCAT_ICONS = [
    ("01", "edit-find"),
    ("02", "security-high"),
    ("03", "applications-internet"),
    ("04", "drive-multidisk"),
    ("05", "dialog-password"),
    ("06", "network-wireless"),
    ("07", "applications-engineering"),
    ("08", "system-run"),
    ("09", "network-wired"),
    ("10", "network-server"),
    ("11", "drive-harddisk"),
    ("12", "x-office-document"),
    ("13", "system-users"),
    ("14", "preferences-system"),
    ("15", "applications-other"),
    ("web", "applications-internet"),
    ("cms", "internet-web-browser"),
    ("proxy", "network-workgroup"),
    ("proxies", "network-workgroup"),
    ("crawler", "edit-find"),
    ("shell", "utilities-terminal"),
    ("fuzzer", "utilities-terminal"),
    ("scanner", "security-medium"),
    ("dns", "network-server"),
    ("osint", "edit-find"),
    ("ssl", "security-high"),
    ("smb", "folder-remote"),
    ("snmp", "network-wired"),
    ("voip", "audio-headset"),
    ("wireless", "network-wireless"),
    ("bluetooth", "bluetooth"),
    ("rfid", "media-flash"),
    ("password", "dialog-password"),
    ("hash", "dialog-password"),
    ("database", "drive-multidisk"),
    ("sql", "drive-multidisk"),
    ("forensic", "drive-harddisk"),
    ("reverse", "applications-engineering"),
    ("debug", "applications-development"),
    ("exploit", "system-run"),
    ("sniff", "network-wired"),
    ("spoof", "network-wired"),
    ("report", "x-office-document"),
]


def _kali_fallback_icon(label, is_dir=False, parent_icon=""):
    low = (label or "").lower()
    # Try matching the tool/category name directly in the system icon theme first
    if not is_dir:
        for cand in (low, low.replace(" ", "-"), low.split()[0] if low.split() else ""):
            if cand and not cand.startswith("kali-"):
                uri = _lookup_icon_name(cand)
                if uri:
                    return uri
    for key, icon_name in _KALI_SUBCAT_ICONS:
        if key in low:
            uri = _lookup_icon_name(icon_name)
            if uri:
                return uri
    if is_dir:
        return _lookup_icon_name("folder-visiting") or _lookup_icon_name("folder")
    if parent_icon:
        return parent_icon
    return _lookup_icon_name("utilities-terminal") or _lookup_icon_name("application-x-executable")


def _clean_exec(raw):
    if not raw:
        return ""
    return _FIELD_CODE_RE.sub("", raw).strip()


def _to_file_uri(path):
    if not path:
        return ""
    if path.startswith("file://"):
        return path
    return "file://" + path


def _custom_pin_id(label, exec_cmd):
    raw = f"{(label or '').strip().lower()}|{(exec_cmd or '').strip()}"
    slug = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:10]
    return f"ronan-pin-{slug}.desktop"


def _expand_icon_names(name):
    cands = []
    seen = set()
    raws = [name]
    if name.endswith("-symbolic"):
        raws = [name[:-9], name]
    for r in raws:
        for item in (r, r.lower()) + tuple(_CANDY_ALIASES.get(r.lower(), ())):
            if item and item not in seen:
                seen.add(item)
                cands.append(item)
    return cands


def _lookup_icon_name(name, size=24):
    _ensure_gtk()
    if not name:
        return ""
    if name in _ICON_CACHE:
        return _ICON_CACHE[name]
    if os.path.isabs(name) and os.path.isfile(name):
        uri = _to_file_uri(name)
        _ICON_CACHE[name] = uri
        return uri
    uri = ""
    cands = _expand_icon_names(name)
    # 1. Prefer candy-icons for app & menu icons (excluding plain folder/places which stay Papirus-Dark-Ronan)
    is_folder_like = name in ("folder", "folder-visiting", "inode-directory") or name.startswith("folder-")
    if _CANDY_THEME is not None and not is_folder_like:
        for cand in cands:
            try:
                info = _CANDY_THEME.lookup_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
                if info is not None:
                    fn = info.get_filename()
                    if fn and os.path.isfile(fn) and "/candy-icons/" in fn:
                        uri = _to_file_uri(fn)
                        break
            except Exception:
                pass
    # 2. Fallback to active GTK theme (non-symbolic names first so category icons stay colorful)
    if not uri and _ICON_THEME is not None:
        for cand in cands:
            try:
                info = _ICON_THEME.lookup_icon(cand, size, Gtk.IconLookupFlags.FORCE_SIZE)
                if info is not None:
                    fn = info.get_filename()
                    if fn and os.path.isfile(fn):
                        uri = _to_file_uri(fn)
                        break
            except Exception:
                pass
    _ICON_CACHE[name] = uri
    return uri


def _resolve_icon(gicon_or_name, size=24):
    _ensure_gtk()
    if not gicon_or_name:
        return ""
    if isinstance(gicon_or_name, str):
        return _lookup_icon_name(gicon_or_name, size=size)

    try:
        key = gicon_or_name.to_string() or repr(gicon_or_name)
    except Exception:
        key = repr(gicon_or_name)
    cache_key = ("gicon", key, size)
    if cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]

    uri = ""
    if isinstance(gicon_or_name, Gio.FileIcon):
        try:
            fp = gicon_or_name.get_file().get_path()
            if fp and os.path.isfile(fp):
                uri = _to_file_uri(fp)
        except Exception:
            pass

    if not uri and isinstance(gicon_or_name, Gio.ThemedIcon):
        for n in gicon_or_name.get_names() or []:
            uri = _lookup_icon_name(n, size=size)
            if uri:
                break

    if not uri and _ICON_THEME is not None:
        try:
            info = _ICON_THEME.lookup_by_gicon(
                gicon_or_name,
                size,
                Gtk.IconLookupFlags.FORCE_SIZE,
            )
            if info is not None:
                fn = info.get_filename()
                if fn and os.path.isfile(fn):
                    uri = _to_file_uri(fn)
        except Exception:
            pass

    if not uri and isinstance(key, str) and os.path.isabs(key) and os.path.isfile(key):
        uri = _to_file_uri(key)

    _ICON_CACHE[cache_key] = uri
    return uri


def _prune(items):
    out = []
    for it in items:
        if it.get("type") == "dir":
            kids = _prune(it.get("children", []))
            if kids:
                it = dict(it)
                it["children"] = kids
                it["count"] = len(kids)
                out.append(it)
        else:
            out.append(it)
    return out


def _app_node_from_gio(app_info, fallback_glyph="󰣆", sub_override="", kali_parent_icon=""):
    _ensure_gtk()
    name = app_info.get_display_name() or app_info.get_name() or ""
    raw_exec = ""
    if hasattr(app_info, "get_string"):
        try:
            raw_exec = app_info.get_string("Exec") or ""
        except Exception:
            raw_exec = ""
    if not raw_exec and hasattr(app_info, "get_commandline"):
        raw_exec = app_info.get_commandline() or ""
    exec_cmd = _clean_exec(raw_exec)
    if not name or not exec_cmd:
        return None
    terminal = False
    if hasattr(app_info, "get_boolean"):
        try:
            terminal = bool(app_info.get_boolean("Terminal"))
        except Exception:
            terminal = False
    sub = sub_override or (app_info.get_description() or "")
    gicon = app_info.get_icon()
    icon_path = _resolve_icon(gicon)
    if icon_path == _to_file_uri(_KALI_GENERIC_LOGO) and name not in ("Kali Linux Terminal", "Sync Kali Tools Menu"):
        icon_path = _kali_fallback_icon(name + " " + sub, is_dir=False, parent_icon=kali_parent_icon)
    if not icon_path:
        icon_path = _resolve_icon("application-x-executable")
    did = (app_info.get_id() or "").strip() if hasattr(app_info, "get_id") else ""
    return {
        "type": "app",
        "label": name,
        "sub": sub,
        "icon_path": icon_path,
        "glyph": fallback_glyph,
        "exec": exec_cmd,
        "terminal": terminal,
        "desktop_id": did,
        "pin_id": did or _custom_pin_id(name, exec_cmd),
    }


def _walk_gmenu_directory(directory, fallback_glyph="󰣆", in_kali=False, parent_kali_icon=""):
    _ensure_gtk()
    dirs = []
    apps = []
    for is_dir, item in ronan_common.iter_children(directory):
        if item is None:
            continue
        if is_dir:
            dname = item.get_name() or "Category"
            is_kali_root = dname == "Kali Linux"
            next_in_kali = in_kali or is_kali_root
            icon_path = _resolve_icon(item.get_icon()) or _resolve_icon("folder")
            if in_kali and icon_path == _to_file_uri(_KALI_GENERIC_LOGO):
                icon_path = _kali_fallback_icon(dname, is_dir=True, parent_icon=parent_kali_icon)
            next_parent_icon = icon_path if (in_kali and icon_path != _to_file_uri(_KALI_GENERIC_LOGO)) else parent_kali_icon
            children = _walk_gmenu_directory(
                item,
                fallback_glyph=fallback_glyph,
                in_kali=next_in_kali,
                parent_kali_icon=next_parent_icon,
            )
            if not children:
                continue
            dirs.append({
                "type": "dir",
                "label": dname,
                "icon_path": icon_path,
                "glyph": "󰉋",
                "children": children,
                "count": len(children),
            })
        else:
            node = _app_node_from_gio(
                item,
                fallback_glyph=fallback_glyph,
                kali_parent_icon=parent_kali_icon if in_kali else "",
            )
            if node is not None:
                apps.append(node)
    return dirs + apps


def _build_launcher(tree):
    _ensure_gtk()
    root = tree.get_root_directory()
    items = _walk_gmenu_directory(root) if root is not None else []
    items = _prune(items)
    items.sort(key=lambda x: (0 if x.get("label") == "Kali Linux" else 1))

    # Integrate each Distrobox container as its own top-level category + NixOS right below BlackArch
    extra_cats = []
    db_data = _build_db(tree)
    db_items = db_data.get("items") or []
    if db_items:
        db_labels_low = {it.get("label", "").lower() for it in db_items}
        items = [it for it in items if it.get("label", "").lower() not in db_labels_low]
        extra_cats.extend(db_items)

    nix_data = _build_nix()
    if nix_data.get("items"):
        nix_svg = "/usr/share/icons/Papirus/64x64/apps/distributor-logo-nixos.svg"
        nix_icon = (
            _resolve_icon("distributor-logo-nixos")
            or _resolve_icon("nix-snowflake")
            or (_to_file_uri(nix_svg) if os.path.isfile(nix_svg) else "")
            or _resolve_icon("utilities-terminal")
        )
        extra_cats.append({
            "type": "dir",
            "label": "NixOS",
            "icon_path": nix_icon,
            "glyph": "",
            "children": nix_data["items"],
            "count": len(nix_data["items"]),
        })

    if extra_cats:
        insert_idx = next(
            (i + 1 for i, item in enumerate(items) if item.get("label") == "BlackArch"),
            next((i + 1 for i, item in enumerate(items) if item.get("label") == "Kali Linux"), 0),
        )
        items[insert_idx:insert_idx] = extra_cats

    blackarch_red = os.path.join(HOME, ".config", "ronan-shell", "assets", "blackarch-logo-red.png")
    blackarch_svg = "/usr/share/icons/Papirus/64x64/apps/distributor-logo-blackarch.svg"
    ba_icon = (
        _to_file_uri(blackarch_red) if os.path.isfile(blackarch_red)
        else (_to_file_uri(blackarch_svg) if os.path.isfile(blackarch_svg) else _resolve_icon("distributor-logo-blackarch"))
    )
    return {
        "kind": "launcher",
        "title": "Applications",
        "icon_path": ba_icon or _resolve_icon("distributor-logo-archlinux") or _resolve_icon("start-here"),
        "glyph": "󰣇",
        "items": items,
    }


def _build_kali(tree):
    _ensure_gtk()
    root = tree.get_root_directory()
    kali_dir = None
    if root is not None:
        for is_dir, item in ronan_common.iter_children(root):
            if is_dir and item is not None and (item.get_name() or "") == "Kali Linux":
                kali_dir = item
                break
    items = _walk_gmenu_directory(kali_dir, fallback_glyph="", in_kali=True) if kali_dir is not None else []
    kali_logo = os.path.join(HOME, ".config", "ronan-shell", "assets", "kali-logo.svg")
    return {
        "kind": "kali-launcher",
        "title": "Kali Linux Tools",
        "icon_path": _to_file_uri(kali_logo) if os.path.isfile(kali_logo) else _resolve_icon("kali-menu"),
        "glyph": "",
        "items": _prune(items),
    }


def _load_db_list():
    cache_path = os.path.join(CACHE_DIR, "db-list-cache.json")
    try:
        with open(cache_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
    except (OSError, ValueError):
        pass
    return []


def _convert_host_subdir_to_nodes(sub, is_root_flag=False):
    kids = []
    for s in sub.get("subdirs", []):
        skids = _convert_host_subdir_to_nodes(s)
        if skids:
            kids.append({
                "type": "dir",
                "label": s.get("name", "Category"),
                "icon_path": _resolve_icon(s.get("icon")) or _resolve_icon("folder"),
                "glyph": "󰉋",
                "children": skids,
                "count": len(skids),
            })
    for typ, item in sub.get("apps", []):
        if typ == "gio":
            node = _app_node_from_gio(item, fallback_glyph="󰆦")
            if node is not None:
                kids.append(node)
    return kids


def _build_db(tree):
    _ensure_gtk()
    dbs = _load_db_list()
    names_low = {db["name"].lower(): db["name"] for db in dbs if db.get("name")}
    by_db = {db["name"]: {"subdirs": [], "apps": []} for db in dbs if db.get("name")}

    def convert_menu_dir(directory):
        node = {"name": directory.get_name() or "Category", "icon": directory.get_icon(), "subdirs": [], "apps": []}
        for is_dir, item in ronan_common.iter_children(directory):
            if item is None:
                continue
            if is_dir:
                sub = convert_menu_dir(item)
                if sub["subdirs"] or sub["apps"]:
                    node["subdirs"].append(sub)
            else:
                node["apps"].append(("gio", item))
        return node

    root = tree.get_root_directory()
    if root is not None:
        for is_dir, item in ronan_common.iter_children(root):
            if not is_dir or item is None:
                continue
            dname = (item.get_name() or "").lower()
            norm = dname.replace(" ", "")
            target = names_low.get(dname) or names_low.get(norm)
            if target:
                converted = convert_menu_dir(item)
                by_db[target]["subdirs"].extend(converted["subdirs"])
                by_db[target]["apps"].extend(converted["apps"])

    # Scan ~/.local/share/applications/*.desktop for `distrobox enter <name>`
    local_apps_dir = os.path.join(HOME, ".local", "share", "applications")
    for path in sorted(glob.glob(os.path.join(local_apps_dir, "*.desktop"))):
        try:
            app = Gio.DesktopAppInfo.new_from_filename(path)
        except Exception:
            app = None
        if app is None:
            continue
        raw_exec = app.get_string("Exec") if hasattr(app, "get_string") else ""
        if not raw_exec or "distrobox" not in raw_exec:
            continue
        norm_exec = " ".join(raw_exec.split())
        for db in dbs:
            cname = db.get("name", "")
            if not cname:
                continue
            if re.search(rf"distrobox[- ]enter (?:-n |--name )?{re.escape(cname)}(?: |$)", norm_exec):
                existing = {
                    (a[1].get_display_name() or a[1].get_name()).lower()
                    for a in by_db[cname]["apps"]
                    if a[0] == "gio"
                }
                aname = (app.get_display_name() or app.get_name() or "").lower()
                if aname and aname not in existing:
                    by_db[cname]["apps"].append(("gio", app))
                break

    kitty = shutil.which("kitty") or "kitty"
    items = []
    for db in dbs:
        cname = db.get("name", "")
        if not cname:
            continue
        up = bool(db.get("up", False))
        is_root = bool(db.get("root", False))
        status = db.get("status", "Stopped")
        icon = db.get("icon") or "󰆦"
        enter_flags = "--root " if is_root else ""

        term_cmd = f"{shlex.quote(kitty)} -e distrobox enter {enter_flags}{shlex.quote(cname)}"
        term_lbl = f"Open {cname} Terminal"
        children = [
            {
                "type": "app",
                "label": term_lbl,
                "sub": status,
                "icon_path": _resolve_icon("utilities-terminal"),
                "glyph": "󰆍",
                "exec": term_cmd,
                "terminal": False,
                "desktop_id": "",
                "pin_id": _custom_pin_id(term_lbl, term_cmd),
            },
        ]

        # Build host-exported tree nodes (same hierarchy as db-launcher)
        host_entry = by_db.get(cname, {"subdirs": [], "apps": []})
        seen_names = set()
        for sub in host_entry["subdirs"]:
            skids = _convert_host_subdir_to_nodes(sub)
            if skids:
                children.append({
                    "type": "dir",
                    "label": sub["name"],
                    "icon_path": _resolve_icon(sub.get("icon")) or _resolve_icon("folder"),
                    "glyph": "󰉋",
                    "children": skids,
                    "count": len(skids),
                })
                for k in skids:
                    if k.get("type") == "app":
                        seen_names.add(k["label"].lower())

        for _typ, app_info in host_entry["apps"]:
            node = _app_node_from_gio(app_info, fallback_glyph="󰣆")
            if node and node["label"].lower() not in seen_names:
                seen_names.add(node["label"].lower())
                children.append(node)

        # Merge cached container apps if not already present
        app_cache = os.path.join(CACHE_DIR, "db-cache", f"{cname}.json")
        if os.path.isfile(app_cache):
            try:
                with open(app_cache, "r", encoding="utf-8") as fh:
                    capps = json.load(fh) or []
                grouped = {}
                for a in capps:
                    aname = a.get("name") or a.get("label") or ""
                    aexec = _clean_exec(a.get("exec", ""))
                    if not aname or not aexec or aname.lower() in seen_names:
                        continue
                    seen_names.add(aname.lower())
                    cat = a.get("category") or "Other"
                    cmd = aexec if "distrobox" in aexec else f"distrobox enter {enter_flags}{shlex.quote(cname)} -- {aexec}"
                    grouped.setdefault(cat, []).append({
                        "type": "app",
                        "label": aname,
                        "sub": cat,
                        "icon_path": _resolve_icon(a.get("icon")) or _resolve_icon("application-x-executable"),
                        "glyph": "󰣆",
                        "exec": cmd,
                        "terminal": bool(a.get("terminal", False)),
                        "desktop_id": "",
                        "pin_id": _custom_pin_id(aname, cmd),
                    })
                for cat in sorted(grouped):
                    cat_apps = sorted(grouped[cat], key=lambda x: x["label"].lower())
                    children.append({
                        "type": "dir",
                        "label": cat,
                        "icon_path": _resolve_icon("folder"),
                        "glyph": "󰉋",
                        "children": cat_apps,
                        "count": len(cat_apps),
                    })
            except (OSError, ValueError):
                pass

        if up:
            children.append({
                "type": "app",
                "label": f"Stop {cname}",
                "sub": "Stop running container",
                "icon_path": _resolve_icon("process-stop"),
                "glyph": "󰓛",
                "exec": f"distrobox stop --yes {shlex.quote(cname)}",
                "terminal": False,
            })
        else:
            children.append({
                "type": "app",
                "label": f"Start {cname}",
                "sub": "Boot container shell",
                "icon_path": _resolve_icon("media-playback-start"),
                "glyph": "󰐊",
                "exec": f"{shlex.quote(kitty)} -e distrobox enter {enter_flags}{shlex.quote(cname)}",
                "terminal": False,
            })

        cname_low = cname.lower()
        if "ubuntu" in cname_low:
            db_icon = _resolve_icon("distributor-logo-ubuntu")
        elif "fedora" in cname_low or "blue" in cname_low:
            db_icon = _resolve_icon("distributor-logo-fedora")
        elif "suse" in cname_low:
            db_icon = _resolve_icon("distributor-logo-opensuse")
        elif "alma" in cname_low:
            db_icon = (
                _resolve_icon("distributor-logo-almalinux")
                or _resolve_icon("distributor-logo-rhel")
                or _resolve_icon("distributor-logo-centos")
            )
        else:
            db_icon = ""
        items.append({
            "type": "dir",
            "label": cname,
            "sub": status,
            "icon_path": db_icon or _resolve_icon("utilities-terminal"),
            "glyph": icon,
            "children": children,
            "count": len(children),
        })

    return {
        "kind": "db-launcher",
        "title": "Distrobox Containers",
        "icon_path": "",
        "glyph": "󰆦",
        "items": _prune(items),
    }


def _build_nix():
    _ensure_gtk()
    running = False
    if shutil.which("machinectl"):
        try:
            res = subprocess.run(
                ["machinectl", "show", "nixos", "--property=State"],
                capture_output=True, text=True, timeout=2,
            )
            running = "State=running" in res.stdout
        except (OSError, subprocess.SubprocessError):
            pass

    kitty = shutil.which("kitty") or "kitty"
    items = [
        {
            "type": "app",
            "label": "NixOS Root Shell" if running else "Start NixOS & Shell",
            "sub": "Running · machinectl shell" if running else "Stopped · systemd-nspawn",
            "icon_path": _resolve_icon("utilities-terminal"),
            "glyph": "",
            "exec": (
                f"{shlex.quote(kitty)} -e sh -lc 'machinectl shell root@nixos /bin/sh -lc \"exec bash -i\" || sudo machinectl shell root@nixos /bin/sh -lc \"exec bash -i\"'"
                if running
                else f"{shlex.quote(kitty)} -e sh -lc 'sudo machinectl start nixos && sleep 1 && sudo machinectl shell root@nixos /bin/sh -lc \"exec bash -i\"'"
            ),
            "terminal": False,
        },
        {
            "type": "app",
            "label": "nixos-rebuild switch",
            "sub": "Rebuild NixOS configuration",
            "icon_path": _resolve_icon("system-software-update"),
            "glyph": "󰒓",
            "exec": f"{shlex.quote(kitty)} -e sh -lc 'sudo machinectl shell root@nixos /bin/sh -lc \"nixos-rebuild switch; read -p Done _\"'",
            "terminal": False,
        },
        {
            "type": "app",
            "label": "Scan / Open NixApps Manager",
            "sub": "Refresh NixOS desktop apps cache",
            "icon_path": _resolve_icon("view-refresh"),
            "glyph": "↻",
            "exec": f"python3 {shlex.quote(os.path.join(HOME, '.config/ronan-shell/scripts/nix-launcher.py'))} --standalone",
            "terminal": False,
        },
    ]

    nix_apps_path = os.path.join(CACHE_DIR, "nix-apps.json")
    if os.path.isfile(nix_apps_path):
        try:
            with open(nix_apps_path, "r", encoding="utf-8") as fh:
                napps = json.load(fh) or []
            grouped = {}
            for a in napps:
                aname = a.get("name", "")
                aexec = _clean_exec(a.get("exec", ""))
                if not aname or not aexec:
                    continue
                cat = a.get("category") or "Applications"
                if a.get("terminal"):
                    cmd = f"{shlex.quote(kitty)} -e sh -lc 'machinectl shell root@nixos /bin/sh -lc {shlex.quote(aexec)}'"
                else:
                    wdisp = os.environ.get("WAYLAND_DISPLAY", "wayland-1")
                    disp = os.environ.get("DISPLAY", ":0")
                    cmd = f"machinectl shell --setenv=WAYLAND_DISPLAY={shlex.quote(wdisp)} --setenv=DISPLAY={shlex.quote(disp)} root@nixos /bin/sh -lc {shlex.quote(aexec)}"
                grouped.setdefault(cat, []).append({
                    "type": "app",
                    "label": aname,
                    "sub": cat,
                    "icon_path": _resolve_icon(a.get("icon")) or _resolve_icon("application-x-executable"),
                    "glyph": "",
                    "exec": cmd,
                    "terminal": False,
                    "desktop_id": "",
                    "pin_id": _custom_pin_id(aname, cmd),
                })
            if grouped:
                for cat in sorted(grouped):
                    c_apps = sorted(grouped[cat], key=lambda x: x["label"].lower())
                    items.append({
                        "type": "dir",
                        "label": cat,
                        "icon_path": _resolve_icon("folder"),
                        "glyph": "󰉋",
                        "children": c_apps,
                        "count": len(c_apps),
                    })
        except (OSError, ValueError):
            pass

    if running:
        items.append({
            "type": "app",
            "label": "Poweroff NixOS",
            "sub": "Stop nixos container",
            "icon_path": _resolve_icon("system-shutdown"),
            "glyph": "󰐥",
            "exec": "pkexec machinectl poweroff nixos",
            "terminal": False,
        })

    return {
        "kind": "nix-launcher",
        "title": "NixOS",
        "icon_path": _resolve_icon("nix-snowflake"),
        "glyph": "",
        "items": _prune(items),
    }


def _resolve_bsd_icon(icon_name):
    if icon_name:
        bsd_icon_dir = os.path.join(CACHE_DIR, "bsd-icons")
        for ext in ("", ".png", ".svg", ".xpm"):
            cand = os.path.join(bsd_icon_dir, icon_name + ext)
            if os.path.isfile(cand):
                return _to_file_uri(cand)
        uri = _resolve_icon(icon_name)
        if uri:
            return uri
    return _resolve_icon("application-x-executable")


def _query_bsd_instances_fallback(bsdctl):
    """Query bsdctl list directly when instances.json is missing or empty."""
    if not bsdctl or not os.path.exists(bsdctl):
        return []
    try:
        res = subprocess.run(
            [bsdctl, "list"],
            text=True,
            capture_output=True,
            timeout=2,
        )
        if res.returncode != 0:
            return []
    except (OSError, subprocess.SubprocessError):
        return []

    instances = []
    for line in res.stdout.splitlines():
        s = line.strip()
        if not s or s.startswith("NAME ") or s.startswith("No "):
            continue
        parts = s.split()
        if len(parts) < 7:
            continue
        raw_name = parts[0]
        is_default = raw_name.endswith("*")
        name = raw_name.rstrip("*")
        idx = 1
        state_tok = parts[idx]
        idx += 1
        if idx < len(parts) and parts[idx].startswith("("):
            state_tok = f"{state_tok} {parts[idx]}"
            idx += 1
        ssh_addr = parts[idx] if idx < len(parts) else ""
        gui_mode = parts[idx + 1] if idx + 1 < len(parts) else "none"
        cpus = parts[idx + 2] if idx + 2 < len(parts) else ""
        mem_mib = parts[idx + 3] if idx + 3 < len(parts) else ""
        instances.append({
            "name": name,
            "default": is_default,
            "state": state_tok,
            "running": state_tok.lower().startswith("running"),
            "ssh": ssh_addr,
            "gui": gui_mode,
            "cpus": cpus,
            "mem_mib": mem_mib,
        })
    if instances:
        try:
            cache_dir = os.path.join(CACHE_DIR, "bsd-cache")
            os.makedirs(cache_dir, exist_ok=True)
            tmp = os.path.join(cache_dir, "instances.json.tmp")
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(instances, fh, indent=2)
            os.replace(tmp, os.path.join(cache_dir, "instances.json"))
        except OSError:
            pass
    return instances


def _build_bsd():
    _ensure_gtk()
    items = []
    inst_path = os.path.join(CACHE_DIR, "bsd-cache", "instances.json")
    instances = []
    try:
        with open(inst_path, "r", encoding="utf-8") as fh:
            instances = json.load(fh) or []
    except (OSError, ValueError):
        instances = []

    bsdctl = shutil.which("bsdctl") or os.path.join(HOME, ".local", "bin", "bsdctl")
    if not instances:
        instances = _query_bsd_instances_fallback(bsdctl)
    kitty = shutil.which("kitty") or "kitty"
    for inst in instances:
        name = inst.get("name", "default")
        running = bool(inst.get("running", False))
        state = inst.get("state", "Stopped")
        shell_exec = f"{shlex.quote(kitty)} -e {shlex.quote(bsdctl)} shell {shlex.quote(name)}"
        shell_lbl = f"SSH Shell ({name})"
        children = [
            {
                "type": "app",
                "label": shell_lbl,
                "sub": inst.get("ssh", "FreeBSD shell"),
                "icon_path": _resolve_icon("utilities-terminal"),
                "glyph": "󰆍",
                "exec": shell_exec,
                "terminal": False,
                "desktop_id": "",
                "pin_id": _custom_pin_id(shell_lbl, shell_exec),
            },
        ]
        apps_path = os.path.join(CACHE_DIR, "bsd-cache", f"{name}.json")
        if os.path.isfile(apps_path):
            try:
                with open(apps_path, "r", encoding="utf-8") as fh:
                    apps = json.load(fh) or []
                grouped = {}
                for a in apps:
                    aname = a.get("name", "")
                    aexec = _clean_exec(a.get("exec", ""))
                    if not aname or not aexec:
                        continue
                    cat = a.get("category") or "Other"
                    bcmd = f"{shlex.quote(bsdctl)} gui {shlex.quote(name)} -- {aexec}"
                    grouped.setdefault(cat, []).append({
                        "type": "app",
                        "label": aname,
                        "sub": cat,
                        "icon_path": _resolve_bsd_icon(a.get("icon", "")),
                        "glyph": "",
                        "exec": bcmd,
                        "terminal": False,
                        "desktop_id": "",
                        "pin_id": _custom_pin_id(aname, bcmd),
                    })
                for cat in sorted(grouped):
                    cat_apps = sorted(grouped[cat], key=lambda x: x["label"].lower())
                    children.append({
                        "type": "dir",
                        "label": cat,
                        "icon_path": _resolve_icon("folder"),
                        "glyph": "󰉋",
                        "children": cat_apps,
                        "count": len(cat_apps),
                    })
            except (OSError, ValueError):
                pass
        children.append({
            "type": "app",
            "label": f"{'Stop' if running else 'Start'} {name}",
            "sub": f"State: {state}",
            "icon_path": _resolve_icon("process-stop" if running else "media-playback-start"),
            "glyph": "󰓛" if running else "󰐊",
            "exec": f"{shlex.quote(bsdctl)} {'stop' if running else 'start'} {shlex.quote(name)}",
            "terminal": False,
        })
        items.append({
            "type": "dir",
            "label": f"{name}*" if inst.get("default") else name,
            "sub": state,
            "icon_path": _resolve_icon("distributor-logo-freebsd"),
            "glyph": "",
            "children": children,
            "count": len(children),
        })

    return {
        "kind": "bsd-launcher",
        "title": "FreeBSD VMs",
        "icon_path": _resolve_icon("distributor-logo-freebsd"),
        "glyph": "",
        "items": _prune(items),
    }


def _annotate_pin_ids(nodes):
    for node in nodes:
        if node.get("type") == "dir":
            _annotate_pin_ids(node.get("children") or [])
        elif node.get("type") == "app":
            if "desktop_id" not in node:
                node["desktop_id"] = ""
            if not node.get("pin_id"):
                node["pin_id"] = node["desktop_id"] or _custom_pin_id(node.get("label"), node.get("exec"))


def main():
    args = sys.argv[1:]
    force = "--refresh" in args
    ensure_only = "--ensure" in args
    pos_args = [a for a in args if not a.startswith("--")]
    kind = pos_args[0] if pos_args else "launcher"
    safe_kind = re.sub(r"[^a-zA-Z0-9_-]", "_", kind)
    cache_path = os.path.join(CACHE_DIR, f"menu-cache-{safe_kind}.json")
    sig = compute_menu_signature(kind)

    existing_cached = None
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            if isinstance(cached, dict) and isinstance(cached.get("data"), dict):
                existing_cached = cached
                existing_items = cached["data"].get("items") or []
                if not force and cached.get("sig") == sig and (len(existing_items) > 0 or kind == "bsd-launcher"):
                    if ensure_only:
                        print("UNCHANGED")
                    else:
                        print(json.dumps(cached["data"], ensure_ascii=False))
                    return
        except (OSError, ValueError):
            pass

    _ensure_gtk()
    if kind in ("launcher", "kali-launcher", "db-launcher"):
        tree = ronan_common.load_menu()
    else:
        tree = None

    if kind == "db-launcher":
        data = _build_db(tree)
    elif kind == "nix-launcher":
        data = _build_nix()
    elif kind == "bsd-launcher":
        data = _build_bsd()
    elif kind == "kali-launcher":
        data = _build_kali(tree)
    else:
        data = _build_launcher(tree)
    _annotate_pin_ids(data.get("items") or [])

    # Guard against poisoning a good disk cache with an unexpected empty scan
    if (
        not force
        and len(data.get("items") or []) == 0
        and existing_cached is not None
        and len((existing_cached.get("data") or {}).get("items") or []) > 0
    ):
        data = existing_cached["data"]
        if ensure_only:
            print("UNCHANGED")
        else:
            print(json.dumps(data, ensure_ascii=False))
        return

    try:
        os.makedirs(CACHE_DIR, exist_ok=True)
        tmp = f"{cache_path}.{os.getpid()}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({"sig": sig, "data": data}, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, cache_path)
    except OSError:
        pass

    if ensure_only:
        print("UPDATED")
    else:
        print(json.dumps(data, ensure_ascii=False))


if __name__ == "__main__":
    main()
