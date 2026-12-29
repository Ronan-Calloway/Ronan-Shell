#!/usr/bin/env python3
"""Unified JSON backend & actions for Quickshell Floating Bento App Grid (Host, Hacking, Distrobox, BSD)."""
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys

HOME = os.path.expanduser("~")
CONFIG_DIR = os.path.join(HOME, ".config", "ronan-shell")
CACHE_DIR = os.path.join(HOME, ".cache", "ronan-shell")

PINS_FILE = os.path.join(CONFIG_DIR, "app-grid-pins.json")
PHOTOS_FILE = os.path.join(CONFIG_DIR, "app-grid-photos.json")
GRID_CACHE_FILE = os.path.join(CACHE_DIR, "app-grid-cache.json")
CACHE_VERSION = 2

_DEPS_READY = False
Gio = None
bsd_common = None
menu_data = None
ronan_common = None


def _ensure_deps():
    global _DEPS_READY, Gio, bsd_common, menu_data, ronan_common
    if _DEPS_READY:
        return
    script_dirs = (
        os.path.join(CONFIG_DIR, "scripts"),
        "/home/ronancalloway/Ronan-Shell-Workspace/ronan-shell/scripts",
        os.path.join(CONFIG_DIR, "quickshell", "menus"),
        "/home/ronancalloway/Ronan-Shell-Workspace/ronan-shell/quickshell/menus",
    )
    for _d in script_dirs:
        if os.path.isdir(_d) and _d not in sys.path:
            sys.path.insert(0, _d)
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio as _Gio
    import bsd_common as _bc
    import menu_data as _md
    import ronan_common as _rc
    Gio = _Gio
    bsd_common = _bc
    menu_data = _md
    ronan_common = _rc
    menu_data._ensure_gtk()
    _DEPS_READY = True


def _compute_grid_signature():
    import hashlib
    stat_paths = [
        os.path.abspath(__file__),
        "/usr/share/applications",
        "/usr/local/share/applications",
        os.path.join(HOME, ".local", "share", "applications"),
        "/var/lib/flatpak/exports/share/applications",
        os.path.join(HOME, ".local", "share", "flatpak", "exports", "share", "applications"),
        "/etc/xdg/menus",
        os.path.join(HOME, ".config", "menus"),
        "/run/systemd/machines",
        os.path.join(CONFIG_DIR, "quickshell", "menus", "menu_data.py"),
    ]
    content_paths = [
        PINS_FILE,
        PHOTOS_FILE,
        os.path.join(HOME, ".config", "gtk-3.0", "settings.ini"),
        os.path.join(CACHE_DIR, "db-list-cache.json"),
        os.path.join(CACHE_DIR, "nix-apps.json"),
    ]
    for sub_dir in (os.path.join(CACHE_DIR, "db-cache"), os.path.join(CACHE_DIR, "bsd-cache")):
        if os.path.isdir(sub_dir):
            try:
                for fn in sorted(os.listdir(sub_dir)):
                    if fn.endswith(".json"):
                        content_paths.append(os.path.join(sub_dir, fn))
            except OSError:
                pass
    h = hashlib.sha256()
    h.update(f"grid-v{CACHE_VERSION}\n".encode("utf-8"))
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


def _invalidate_grid_cache():
    try:
        os.remove(GRID_CACHE_FILE)
    except OSError:
        pass

# Default curated photo slots: only pick existing centered character assets; leave remaining slot(s) clean/empty.
_DEFAULT_PHOTO_CANDIDATES = [
    os.path.join(HOME, "Documents", "rayin-beast-avatar.png"),
    os.path.join(CONFIG_DIR, "assets", "monster-cover.jpg"),
    "",
]

_EXCLUDED_HOST_CATS = {"kali linux", "blackarch", "blue team", "nixos"}
_DEFAULT_PIN_IDS = [
    "firefox.desktop",
    "kitty.desktop",
    "org.gnome.Nautilus.desktop",
    "org.kde.dolphin.desktop",
    "antigravity-ide.desktop",
    "com.microsoft.VSCode.desktop",
    "spotify.desktop",
    "discord.desktop",
    "org.telegram.desktop.desktop",
    "steam.desktop",
    "octopi.desktop",
    "org.wireshark.Wireshark.desktop",
]


def _default_photos():
    out = []
    for p in _DEFAULT_PHOTO_CANDIDATES:
        if p and os.path.isfile(p):
            out.append("file://" + p)
        else:
            out.append("")
    while len(out) < 3:
        out.append("")
    return out[:3]


def load_photos():
    if os.path.isfile(PHOTOS_FILE):
        try:
            with open(PHOTOS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                cleaned = []
                for idx in range(3):
                    val = str(data[idx]).strip() if idx < len(data) else ""
                    if val.startswith("file://") and os.path.isfile(val[7:]):
                        cleaned.append(val)
                    elif val and os.path.isfile(val):
                        cleaned.append("file://" + val)
                    else:
                        cleaned.append("")
                return cleaned
        except (OSError, ValueError):
            pass
    return _default_photos()


def save_photos(photos):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = PHOTOS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(photos[:3], fh, indent=2)
    os.replace(tmp, PHOTOS_FILE)


def load_pins(available_home_ids):
    if os.path.isfile(PINS_FILE):
        try:
            with open(PINS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return [str(x) for x in data if str(x)]
        except (OSError, ValueError):
            pass
    avail_set = set(available_home_ids)
    pins = [did for did in _DEFAULT_PIN_IDS if did in avail_set]
    if len(pins) < 8:
        for did in available_home_ids:
            if did not in pins:
                pins.append(did)
            if len(pins) >= 12:
                break
    return pins[:12]


def save_pins(pins):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    tmp = PINS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(pins, fh, indent=2)
    os.replace(tmp, PINS_FILE)


def _flatten_menu_nodes(nodes, source_label, cat_prefix="", out=None, seen=None):
    if out is None:
        out = []
    if seen is None:
        seen = set()
    for node in nodes:
        if node.get("type") == "dir":
            lbl = node.get("label") or ""
            next_cat = lbl if not cat_prefix else (cat_prefix if cat_prefix == lbl else cat_prefix)
            # For top-level hacking roots (Kali Linux -> subcats), preserve subcat name as category.
            if not cat_prefix:
                next_cat = lbl
            elif cat_prefix in ("Kali Linux", "BlackArch", "Blue Team"):
                next_cat = lbl
            _flatten_menu_nodes(node.get("children") or [], source_label, next_cat, out, seen)
        elif node.get("type") == "app":
            lbl = (node.get("label") or "").strip()
            ex = (node.get("exec") or "").strip()
            if not lbl or not ex:
                continue
            dedup_key = (source_label.lower(), lbl.lower(), ex)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            aid = f"{source_label.lower()}::{lbl.lower()}::{hashlib.sha1(ex.encode('utf-8')).hexdigest()[:8]}"
            out.append({
                "id": aid,
                "name": lbl,
                "sub": node.get("sub") or cat_prefix or source_label,
                "exec": ex,
                "terminal": bool(node.get("terminal", False)),
                "icon_path": node.get("icon_path") or "",
                "glyph": node.get("glyph") or "󰣆",
                "category": cat_prefix or source_label,
                "source": source_label,
                "pin_id": node.get("pin_id") or menu_data._custom_pin_id(lbl, ex),
            })
    return out


def _is_non_host_app(app_info, container_names_low):
    did = (app_info.get_id() or "").lower()
    raw_exec = ""
    if hasattr(app_info, "get_string"):
        raw_exec = (app_info.get_string("Exec") or "").lower()
    if not raw_exec and hasattr(app_info, "get_commandline"):
        raw_exec = (app_info.get_commandline() or "").lower()

    if did.startswith(("kali-db-", "blue-team-", "bsd-", "freebsd-")):
        return True
    if did == "freebsd-app-grid.desktop":
        return True
    if "distrobox" in raw_exec or "kali-exec" in raw_exec or "bsdctl" in raw_exec or "machinectl" in raw_exec:
        return True
    for cname in container_names_low:
        if did.startswith(cname + "-") or f"{cname}-" in did and "distrobox" in raw_exec:
            return True

    cats = ""
    if hasattr(app_info, "get_categories"):
        cats = (app_info.get_categories() or "").lower()
    if any(tag in cats for tag in ("kali", "blackarch", "x-kali", "x-blackarch")):
        return True
    return False


def _build_home_apps(tree, container_names_low):
    root = tree.get_root_directory()
    cat_by_did = {}
    hacking_dids = set()

    def walk_cat(directory, top_cat, is_hacking_branch):
        for is_dir, item in ronan_common.iter_children(directory):
            if item is None:
                continue
            if is_dir:
                dname = item.get_name() or ""
                dlow = dname.lower()
                next_top = top_cat or dname
                next_hack = is_hacking_branch or (dlow in _EXCLUDED_HOST_CATS) or (dlow in container_names_low)
                walk_cat(item, next_top, next_hack)
            else:
                did = item.get_id() or ""
                if not did:
                    continue
                if is_hacking_branch or (top_cat or "").lower() in _EXCLUDED_HOST_CATS or (top_cat or "").lower() in container_names_low:
                    hacking_dids.add(did)
                elif did not in cat_by_did:
                    cat_by_did[did] = top_cat or "Utilities"

    if root is not None:
        for is_dir, item in ronan_common.iter_children(root):
            if is_dir and item is not None:
                cname = item.get_name() or ""
                clow = cname.lower()
                walk_cat(item, cname, (clow in _EXCLUDED_HOST_CATS) or (clow in container_names_low))

    apps = []
    seen_ids = set()
    for app_info in Gio.AppInfo.get_all():
        if not app_info.should_show():
            continue
        did = app_info.get_id() or ""
        if not did or did in seen_ids or did in hacking_dids:
            continue
        if _is_non_host_app(app_info, container_names_low):
            continue
        node = menu_data._app_node_from_gio(app_info, fallback_glyph="󰣆")
        if node is None:
            continue
        seen_ids.add(did)
        apps.append({
            "id": did,
            "name": node["label"],
            "sub": node["sub"] or cat_by_did.get(did, "App"),
            "exec": node["exec"],
            "terminal": node["terminal"],
            "icon_path": node["icon_path"],
            "glyph": "󰣆",
            "category": cat_by_did.get(did, "Other"),
            "source": "Host",
            "pin_id": did,
        })

    apps.sort(key=lambda a: a["name"].lower())
    return apps


def _build_hacking_data(tree):
    apps = []
    seen = set()
    root = tree.get_root_directory()
    cats_found = []

    if root is not None:
        for is_dir, item in ronan_common.iter_children(root):
            if not is_dir or item is None:
                continue
            dname = item.get_name() or ""
            dlow = dname.lower()
            if dlow not in ("kali linux", "blackarch", "blue team"):
                continue
            is_kali = dlow == "kali linux"
            nodes = menu_data._walk_gmenu_directory(
                item,
                fallback_glyph="" if is_kali else "󰯅",
                in_kali=is_kali,
            )
            flat = _flatten_menu_nodes(nodes, dname, dname if not is_kali else "", [], seen)
            apps.extend(flat)
            cats_found.append(dname)

    # Sort nicely: BlackArch / Kali subcats / Blue Team
    subcats = sorted({a["category"] for a in apps if a.get("category")})
    # Keep Kali numbered order naturally and put BlackArch/Blue Team up front
    def cat_rank(c):
        if c == "BlackArch":
            return (0, c)
        if c == "Blue Team":
            return (1, c)
        return (2, c.lower())

    ordered_cats = ["All"] + sorted(subcats, key=cat_rank)
    apps.sort(key=lambda a: (0 if a["source"] == "Kali Linux" else 1, a["name"].lower()))
    return {
        "categories": ordered_cats,
        "apps": apps,
    }


def _build_distrobox_data(tree):
    db_data = menu_data._build_db(tree)
    nix_data = menu_data._build_nix()

    containers = []
    apps = []
    seen = set()

    for db in db_data.get("items") or []:
        cname = db.get("label") or ""
        if not cname:
            continue
        kids = db.get("children") or []
        term_exec = ""
        for k in kids:
            if k.get("type") == "app" and "terminal" in (k.get("label") or "").lower():
                term_exec = k.get("exec") or ""
                break
        flat = _flatten_menu_nodes(kids, cname, cname, [], seen)
        containers.append({
            "name": cname,
            "status": db.get("sub") or "Container",
            "up": "up" in (db.get("sub") or "").lower() or "running" in (db.get("sub") or "").lower(),
            "icon_path": db.get("icon_path") or "",
            "terminal_exec": term_exec,
            "count": len(flat),
        })
        apps.extend(flat)

    nix_items = nix_data.get("items") or []
    if nix_items:
        nix_flat = _flatten_menu_nodes(nix_items, "NixOS", "NixOS", [], seen)
        containers.append({
            "name": "NixOS",
            "status": "Container",
            "up": any("poweroff" in (a.get("name") or "").lower() for a in nix_flat),
            "icon_path": nix_data.get("icon_path") or "",
            "terminal_exec": next((a.get("exec") for a in nix_flat if "shell" in a["name"].lower()), ""),
            "count": len(nix_flat),
        })
        apps.extend(nix_flat)

    return {
        "containers": containers,
        "apps": apps,
    }


def _build_bsd_payload():
    instances = bsd_common.load_cached_instances()
    if not instances:
        instances = bsd_common.list_bsd_instances()

    bsdctl = bsd_common.BSDCTL_BIN or os.path.join(HOME, ".local", "bin", "bsdctl")
    kitty = shutil.which("kitty") or "kitty"

    vm_list = []
    all_apps = []
    cats_set = set()

    for inst in instances:
        vname = inst.get("name", "default")
        running = bool(inst.get("running", False))
        vm_list.append({
            "name": vname,
            "default": bool(inst.get("default", False)),
            "running": running,
            "state": inst.get("state", "Stopped"),
            "ssh": inst.get("ssh", ""),
            "shell_exec": f"{shlex.quote(kitty)} --title {shlex.quote(f'FreeBSD ({vname})')} -e {shlex.quote(bsdctl)} -d {shlex.quote(vname)}",
        })
        cached_apps = bsd_common.load_cached_apps(vname)
        for a in cached_apps:
            aname = (a.get("name") or "").strip()
            tokens = bsd_common.clean_exec(a.get("exec", ""))
            if not aname or not tokens:
                continue
            cat = a.get("category") or "Other"
            cats_set.add(cat)
            cmd_str = " ".join(shlex.quote(t) for t in tokens)
            if a.get("terminal"):
                exec_cmd = f"{shlex.quote(kitty)} --title {shlex.quote(f'FreeBSD ({vname}) · {aname}')} -e {shlex.quote(bsdctl)} exec {shlex.quote(vname)} --tty -- sh -lc {shlex.quote(cmd_str)}"
            else:
                exec_cmd = f"{shlex.quote(bsdctl)} gui --backend x11 {shlex.quote(vname)} -- {cmd_str}"

            icon_uri = menu_data._resolve_bsd_icon(a.get("icon", ""))
            if not icon_uri:
                icon_uri = menu_data._resolve_icon("utilities-terminal" if a.get("terminal") else "distributor-logo-freebsd")

            all_apps.append({
                "id": f"bsd::{vname}::{aname.lower()}",
                "name": aname,
                "sub": "TTY" if a.get("terminal") else cat,
                "exec": exec_cmd,
                "terminal": False,
                "icon_path": icon_uri,
                "glyph": "",
                "category": cat,
                "source": vname,
                "vm": vname,
                "pin_id": menu_data._custom_pin_id(aname, exec_cmd),
            })

    return {
        "instances": vm_list,
        "categories": ["All"] + sorted(cats_set),
        "apps": all_apps,
    }


def dump_all():
    _ensure_deps()
    tree = ronan_common.load_menu()
    dbs = menu_data._load_db_list()
    container_names_low = {db["name"].lower() for db in dbs if db.get("name")}
    container_names_low.add("nixos")

    home_apps = _build_home_apps(tree, container_names_low)
    home_ids = [a["id"] for a in home_apps]
    pinned_ids = load_pins(home_ids)
    photos = load_photos()
    hacking = _build_hacking_data(tree)
    distrobox = _build_distrobox_data(tree)
    bsd = _build_bsd_payload()

    return {
        "photos": photos,
        "pinned_ids": pinned_ids,
        "home_apps": home_apps,
        "hacking": hacking,
        "distrobox": distrobox,
        "bsd": bsd,
    }


def main():
    args = sys.argv[1:]
    if not args or args[0] == "--dump":
        force = "--refresh" in args
        sig = _compute_grid_signature()
        if not force and os.path.isfile(GRID_CACHE_FILE):
            try:
                with open(GRID_CACHE_FILE, "r", encoding="utf-8") as fh:
                    cached = json.load(fh)
                if isinstance(cached, dict) and cached.get("sig") == sig and isinstance(cached.get("data"), dict):
                    print(json.dumps(cached["data"], ensure_ascii=False))
                    return 0
            except (OSError, ValueError):
                pass
        data = dump_all()
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            tmp = GRID_CACHE_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({"sig": sig, "data": data}, fh, ensure_ascii=False, separators=(",", ":"))
            os.replace(tmp, GRID_CACHE_FILE)
        except OSError:
            pass
        print(json.dumps(data, ensure_ascii=False))
        return 0

    _ensure_deps()
    cmd = args[0]
    if cmd == "--toggle-pin" and len(args) >= 2:
        target_id = args[1]
        data = dump_all()
        pins = list(data["pinned_ids"])
        if target_id in pins:
            pins.remove(target_id)
        else:
            pins.append(target_id)
        save_pins(pins)
        _invalidate_grid_cache()
        print(json.dumps({"ok": True, "pinned_ids": pins}, ensure_ascii=False))
        return 0

    if cmd == "--set-photo" and len(args) >= 2:
        idx = max(0, min(2, int(args[1])))
        path = args[2] if len(args) >= 3 else ""
        photos = load_photos()
        if path and os.path.isfile(path.replace("file://", "")):
            clean = path if path.startswith("file://") else ("file://" + path)
            photos[idx] = clean
        else:
            photos[idx] = ""
        save_photos(photos)
        _invalidate_grid_cache()
        print(json.dumps({"ok": True, "photos": photos}, ensure_ascii=False))
        return 0

    if cmd == "--pick-photo" and len(args) >= 2:
        idx = max(0, min(2, int(args[1])))
        zenity = shutil.which("zenity")
        if not zenity:
            print(json.dumps({"ok": False, "error": "zenity not found"}))
            return 1
        start_dir = os.path.join(HOME, "Pictures")
        if not os.path.isdir(start_dir):
            start_dir = HOME
        res = subprocess.run(
            [
                zenity,
                "--file-selection",
                f"--title=Pilih Foto Widget Slot {idx + 1}",
                f"--filename={start_dir}/",
                "--file-filter=Image files | *.png *.jpg *.jpeg *.webp *.gif",
            ],
            capture_output=True,
            text=True,
        )
        photos = load_photos()
        if res.returncode == 0 and res.stdout.strip():
            chosen = res.stdout.strip()
            if os.path.isfile(chosen):
                photos[idx] = "file://" + chosen
                save_photos(photos)
                _invalidate_grid_cache()
                print(json.dumps({"ok": True, "changed": True, "photos": photos}, ensure_ascii=False))
                return 0
        print(json.dumps({"ok": True, "changed": False, "photos": photos}, ensure_ascii=False))
        return 0

    if cmd == "--refresh-bsd":
        fresh_vms = bsd_common.list_bsd_instances()
        for vm in fresh_vms:
            vname = vm.get("name")
            if vm.get("running") and vname:
                apps = bsd_common.scan_bsd_apps_live(vname)
                if apps:
                    bsd_common.sync_missing_icons_async(vname, apps)
        _invalidate_grid_cache()
        print(json.dumps(_build_bsd_payload(), ensure_ascii=False))
        return 0

    if cmd == "--bsd-power" and len(args) >= 3:
        vname = args[1]
        action = args[2]
        bsdctl = bsd_common.BSDCTL_BIN or os.path.join(HOME, ".local", "bin", "bsdctl")
        op_args = [bsdctl, "stop", vname, "--timeout", "20"] if action == "stop" else [bsdctl, "start", vname, "--wait"]
        try:
            subprocess.run(op_args, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
        bsd_common.list_bsd_instances()
        _invalidate_grid_cache()
        print(json.dumps(_build_bsd_payload(), ensure_ascii=False))
        return 0

    print(json.dumps({"error": "unknown command"}))
    return 1


if __name__ == "__main__":
    sys.exit(main())
