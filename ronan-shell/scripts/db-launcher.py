#!/usr/bin/python3
"""Hierarchical side-by-side Distrobox Apps launcher with automatic container app detection."""
import glob
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _s.sendall(b"toggle db-launcher\n")
            if _s.recv(128).startswith(b"ok"):
                sys.exit(0)
        except OSError:
            pass
        finally:
            try:
                _s.close()
            except OSError:
                pass

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


CSS = b"""
window#ronan-db-launcher {
  background-color: transparent;
}
window#ronan-db-launcher viewport,
window#ronan-db-launcher scrolledwindow {
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
}
.launcher-panel {
  background-color: rgba(20, 24, 36, 0.92);
  color: #d4af37;
  border: 2px solid rgba(212, 175, 55, 0.3);
  border-radius: 12px;
  padding: 12px;
  box-shadow: 0 0 20px rgba(212, 175, 55, 0.15), inset 0 0 10px rgba(0, 0, 0, 0.5);
}
.launcher-col {
  background-color: transparent;
  border-right: 1px solid rgba(212, 175, 55, 0.2);
  padding-right: 8px;
}
.launcher-heading {
  color: #f5d76e;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
  padding: 8px;
  text-shadow: 0 2px 4px rgba(0, 0, 0, 0.8), 0 0 8px rgba(212, 175, 55, 0.2);
  letter-spacing: 0.5px;
}
.launcher-row {
  color: #d4af37;
  background: transparent;
  border: 1px solid transparent;
  box-shadow: none;
  border-radius: 6px;
  padding: 8px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.7);
  transition: all 0.2s ease;
}
.launcher-row:hover,
.launcher-row:focus,
.launcher-row.selected {
  background-color: rgba(212, 175, 55, 0.15);
  color: #f5d76e;
  border: 1px solid rgba(212, 175, 55, 0.3);
  box-shadow: 0 0 8px rgba(212, 175, 55, 0.15);
}
.launcher-arrow {
  color: #c99f4a;
  font-weight: bold;
}
.launcher-search {
  background-color: rgba(32, 38, 56, 0.85);
  color: #d4af37;
  border: 1.5px solid rgba(212, 175, 55, 0.3);
  border-radius: 8px;
  padding: 8px 14px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  caret-color: #f5d76e;
  box-shadow: inset 0 2px 4px rgba(0, 0, 0, 0.6);
}
.launcher-search:focus {
  border-color: #f5d76e;
  background-color: rgba(32, 38, 56, 0.95);
  box-shadow: 0 0 10px rgba(212, 175, 55, 0.2), inset 0 2px 4px rgba(0, 0, 0, 0.6);
}
.act-btn {
  color: #d4af37;
  background-color: rgba(212, 175, 55, 0.12);
  border: 1px solid rgba(212, 175, 55, 0.3);
  border-radius: 6px;
  padding: 6px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: 600;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.7);
  transition: all 0.2s ease;
}
.act-btn:hover {
  background-color: rgba(212, 175, 55, 0.22);
  color: #f5d76e;
  box-shadow: 0 0 8px rgba(212, 175, 55, 0.15);
}
.launcher-cat-tag {
  color: #c99f4a;
  font-size: 10.5px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.7);
}
.db-icon {
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
}
.db-status-up {
  color: #a3d977;
  font-size: 10px;
}
.db-status-down {
  color: #6b5d4f;
  font-size: 10px;
}
.term-btn {
  color: #d4af37;
  background-color: rgba(212, 175, 55, 0.12);
  border: 1px solid rgba(212, 175, 55, 0.25);
  border-radius: 6px;
  padding: 6px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.7);
  transition: all 0.2s ease;
}
.term-btn:hover {
  background-color: rgba(212, 175, 55, 0.20);
  color: #f5d76e;
  box-shadow: 0 0 8px rgba(212, 175, 55, 0.15);
}
"""

DB_CACHE_DIR = os.path.join(ronan_common.CACHE_DIR, "db-cache")
DB_LIST_CACHE = os.path.join(ronan_common.CACHE_DIR, "db-list-cache.json")
DB_CACHE_TTL = 5 * 60


def load_cached_distroboxes():
    if os.path.isfile(DB_LIST_CACHE):
        try:
            with open(DB_LIST_CACHE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return data, (time.time() - os.path.getmtime(DB_LIST_CACHE))
        except (OSError, json.JSONDecodeError):
            pass
    return None, 999999.0


def save_cached_distroboxes(items):
    os.makedirs(os.path.dirname(DB_LIST_CACHE), exist_ok=True)
    try:
        tmp = DB_LIST_CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(items, fh)
        os.replace(tmp, DB_LIST_CACHE)
    except OSError:
        pass

# Portable POSIX sh+awk script to extract desktop entries inside any container (incl. Alpine/Chimera/Debian)
CONTAINER_SCAN_SH = r"""
for d in /usr/share/applications /usr/local/share/applications; do
  [ -d "$d" ] || continue
  for f in "$d"/*.desktop; do
    [ -f "$f" ] || continue
    awk '
      BEGIN { in_entry=0; name=""; exec=""; icon=""; cats=""; term="false"; nodisp="false"; }
      /^\[Desktop Entry\]/ { in_entry=1; next; }
      /^\[/ { if (in_entry) exit; }
      in_entry && /^Name=/ && name=="" { name=substr($0,6); }
      in_entry && /^Exec=/ && exec=="" { exec=substr($0,6); }
      in_entry && /^Icon=/ && icon=="" { icon=substr($0,6); }
      in_entry && /^Categories=/ && cats=="" { cats=substr($0,12); }
      in_entry && /^Terminal=/ { term=tolower(substr($0,10)); }
      in_entry && /^NoDisplay=/ { nodisp=tolower(substr($0,11)); }
      END {
        if (nodisp != "true" && name != "" && exec != "") {
          gsub(/\t/, " ", name); gsub(/\t/, " ", exec); gsub(/\t/, " ", icon); gsub(/\t/, " ", cats);
          printf "%s\t%s\t%s\t%s\t%s\n", name, exec, icon, cats, term;
        }
      }
    ' "$f"
  done
done
"""

CAT_MAP = (
    ("Security", ("security", "pentest", "forensics", "osint", "blue", "pentoo", "blackarch")),
    ("Development", ("development", "ide", "debugger", "programming", "ros")),
    ("Network", ("network", "internet", "webbrowser", "email")),
    ("System", ("system", "settings", "monitor", "terminalemulator", "filemanager")),
    ("Graphics", ("graphics", "2dgraphics", "3dgraphics", "photography")),
    ("Multimedia", ("audiovideo", "audio", "video", "music")),
    ("Office", ("office", "viewer", "texteditor")),
    ("Utilities", ("utility", "accessories", "archiving")),
)


def map_category(raw_cats):
    low = raw_cats.lower()
    for label, keywords in CAT_MAP:
        if any(k in low for k in keywords):
            return label
    return "Other"


def clean_exec(raw_exec):
    field_codes = {"%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%i", "%c", "%k", "%v", "%m"}
    try:
        tokens = shlex.split(raw_exec)
    except ValueError:
        tokens = raw_exec.split()
    cleaned = []
    for tok in tokens:
        if tok in field_codes:
            continue
        t = tok.replace("%%", "%")
        for fc in field_codes:
            t = t.replace(fc, "")
        if t:
            cleaned.append(t)
    return cleaned


def scan_container_apps(container_name, force=False):
    os.makedirs(DB_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(DB_CACHE_DIR, f"{container_name}.json")
    if not force and os.path.isfile(cache_path):
        try:
            age = time.time() - os.path.getmtime(cache_path)
            with open(cache_path, "r", encoding="utf-8") as fh:
                cached = json.load(fh)
            if age < DB_CACHE_TTL and isinstance(cached, list):
                return cached
        except (OSError, json.JSONDecodeError):
            pass

    if not shutil.which("podman"):
        return []
    try:
        res = subprocess.run(
            ["podman", "exec", container_name, "sh", "-c", CONTAINER_SCAN_SH],
            text=True,
            capture_output=True,
            timeout=5,
        )
        if res.returncode != 0:
            return []
    except (OSError, subprocess.SubprocessError):
        return []

    apps = []
    seen = set()
    for line in res.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        name, raw_exec, icon, cats, term = [p.strip() for p in parts[:5]]
        key = name.lower()
        if not name or not raw_exec or key in seen:
            continue
        seen.add(key)
        apps.append(
            {
                "name": name,
                "exec": raw_exec,
                "icon": icon or "application-x-executable",
                "category": map_category(cats),
                "terminal": term == "true",
                "container": container_name,
            }
        )
    apps.sort(key=lambda a: a["name"].lower())
    try:
        with open(cache_path, "w", encoding="utf-8") as fh:
            json.dump(apps, fh)
    except OSError:
        pass
    return apps


def build_host_distro_map(distroboxes, tree=None):
    """Collect host-exported .desktop apps & XDG menu subtrees belonging to each distrobox."""
    by_db = {db["name"]: {"subdirs": [], "apps": []} for db in distroboxes}
    names_low = {db["name"].lower(): db["name"] for db in distroboxes}

    # Map top-level XDG menu directories if their name matches a distrobox (e.g. Pentoo, Ubuntu, Blue Team)
    try:
        if tree is None:
            tree = ronan_common.load_menu()
        root = tree.get_root_directory()
    except Exception:
        root = None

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

    # Also scan ~/.local/share/applications/*.desktop for `distrobox enter <name>`
    local_apps_dir = os.path.expanduser("~/.local/share/applications")
    for path in sorted(glob.glob(os.path.join(local_apps_dir, "*.desktop"))):
        try:
            app = ronan_common.DesktopAppInfo.new_from_filename(path)
        except Exception:
            app = None
        if app is None:
            continue
        raw_exec = app.get_string("Exec") if hasattr(app, "get_string") else ""
        if not raw_exec or "distrobox" not in raw_exec:
            continue
        norm_exec = " ".join(raw_exec.split())
        for db in distroboxes:
            cname = db["name"]
            if re.search(rf"distrobox[- ]enter (?:-n |--name )?{re.escape(cname)}(?: |$)", norm_exec):
                existing_names = {
                    (a[1].get_display_name() or a[1].get_name()).lower()
                    for a in by_db[cname]["apps"]
                    if a[0] == "gio"
                }
                aname = (app.get_display_name() or app.get_name() or "").lower()
                if aname and aname not in existing_names:
                    by_db[cname]["apps"].append(("gio", app))
                break

    return by_db


class DistroboxLauncher(Gtk.Window):
    def __init__(
        self,
        on_close,
        auto_refresh=False,
        preloaded_dbs=None,
        preloaded_host_map=None,
        preloaded_container_apps=None,
    ):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")
        self._on_close = on_close
        self._alive = True
        self._search_timer = None
        if preloaded_dbs is not None:
            self._distroboxes = list(preloaded_dbs)
            has_list_cache = bool(self._distroboxes) or os.path.isfile(DB_LIST_CACHE)
        else:
            cached_dbs, _cache_age = load_cached_distroboxes()
            self._distroboxes = cached_dbs if cached_dbs is not None else []
            has_list_cache = cached_dbs is not None
        self._host_map = (
            preloaded_host_map
            if preloaded_host_map is not None
            else build_host_distro_map(self._distroboxes)
        )
        self._container_apps = dict(preloaded_container_apps) if preloaded_container_apps else {}
        self._scanning = set()
        self._listing_distroboxes = False
        self._last_distrobox_refresh_at = 0.0
        self._columns = []
        self._first_search_entry = None

        self.set_name("ronan-db-launcher")
        self.set_title("Ronan Shell Distrobox Apps")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-db-launcher")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, 110)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._on_destroy)

        display = Gdk.Display.get_default()
        monitor = display.get_primary_monitor() or display.get_monitor(0)
        geom = monitor.get_geometry()
        self.max_width = max(280, geom.width - 140)
        self.max_height = max(180, geom.height - 150)

        self.panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.panel.get_style_context().add_class("launcher-panel")
        self.anim_widget = self.panel
        self.add(self.anim_widget)

        top_bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.search = Gtk.SearchEntry()
        self.search.set_placeholder_text("Search Distrobox apps or tools...")
        self.search.get_style_context().add_class("launcher-search")
        self.search.connect("search-changed", self._on_search_changed)
        self.search.connect("activate", self._on_search_activate)
        top_bar.pack_start(self.search, True, True, 0)

        self.sync_btn = Gtk.Button(label="↻")
        self.sync_btn.set_tooltip_text("Rescan Distrobox containers & apps")
        self.sync_btn.get_style_context().add_class("act-btn")
        self.sync_btn.connect("clicked", lambda *_: self._rescan_all())
        top_bar.pack_end(self.sync_btn, False, False, 0)
        self.panel.pack_start(top_bar, False, False, 0)

        self.horizontal = Gtk.ScrolledWindow()
        self.horizontal.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.horizontal.set_propagate_natural_width(True)
        self.horizontal.set_propagate_natural_height(True)
        self.horizontal.set_max_content_width(self.max_width)
        self.horizontal.set_max_content_height(self.max_height + 48)
        self.panel.pack_start(self.horizontal, True, True, 0)

        self.column_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.horizontal.add(self.column_box)

        self.search_scroll = Gtk.ScrolledWindow()
        self.search_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.search_scroll.set_size_request(360, -1)
        self.search_scroll.set_max_content_height(self.max_height + 24)
        self.search_scroll.set_propagate_natural_height(True)
        self.search_scroll.set_no_show_all(True)
        self.search_results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.search_scroll.add(self.search_results)
        self.panel.pack_start(self.search_scroll, True, True, 0)

        if not self._container_apps and self._distroboxes:
            self._load_cached_and_scan_up(scan=False)
        self._add_root_column()
        if not has_list_cache or (auto_refresh and not self._distroboxes):
            GLib.idle_add(self._refresh_distroboxes_async)
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def _cancel_search_timer(self):
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None

    def _on_destroy(self, *_args):
        self._alive = False
        self._cancel_search_timer()

    def _rescan_all(self):
        self._refresh_distroboxes_async(force_containers=True)

    def on_open(self):
        self._cancel_search_timer()
        while len(self._columns) > 1:
            self._columns.pop()[1].destroy()
        if self._columns:
            for other, _ in self._columns[0][2]:
                other.get_style_context().remove_class("selected")
        if self.search.get_text():
            self.search.set_text("")
        else:
            self.search_scroll.hide()
            self.horizontal.show_all()
        cached_dbs, _cache_age = load_cached_distroboxes()
        if cached_dbs is not None and not self._distroboxes:
            self._apply_fresh_distroboxes(cached_dbs, scan=False)
        self._load_cached_and_scan_up(scan=False)
        if cached_dbs is None:
            GLib.idle_add(self._refresh_distroboxes_async)
        hadj = self.horizontal.get_hadjustment()
        if hadj is not None:
            hadj.set_value(0)
        self.resize(1, 1)
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def on_close_hide(self):
        self._cancel_search_timer()
        while len(self._columns) > 1:
            self._columns.pop()[1].destroy()

    def _refresh_distroboxes_async(self, force_containers=False):
        now = time.monotonic()
        if self._listing_distroboxes:
            return False
        if not force_containers and now - self._last_distrobox_refresh_at < 30:
            return False
        self._listing_distroboxes = True
        self._last_distrobox_refresh_at = now

        def worker():
            try:
                fresh = ronan_common.list_distroboxes()
                save_cached_distroboxes(fresh)
                GLib.idle_add(self._apply_fresh_distroboxes, fresh, True, force_containers)
            finally:
                self._listing_distroboxes = False

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _apply_fresh_distroboxes(self, fresh, scan=True, force=False):
        if not self._alive:
            return False
        old_sig = [(d["name"], d["up"]) for d in self._distroboxes]
        new_sig = [(d["name"], d["up"]) for d in fresh]
        self._distroboxes = fresh
        if old_sig != new_sig:
            self._host_map = build_host_distro_map(self._distroboxes)
            while self._columns:
                self._columns.pop()[1].destroy()
            self._add_root_column()
        self._load_cached_and_scan_up(scan=scan, force=force)
        return False

    def _load_cached_and_scan_up(self, scan=False, force=False):
        for db in self._distroboxes:
            cname = db["name"]
            cache_path = os.path.join(DB_CACHE_DIR, f"{cname}.json")
            if not force and os.path.isfile(cache_path):
                try:
                    with open(cache_path, "r", encoding="utf-8") as fh:
                        self._container_apps[cname] = json.load(fh)
                except (OSError, json.JSONDecodeError):
                    pass
            if scan and db["up"]:
                self._trigger_scan(cname, force=force)

    def _trigger_scan(self, cname, force=False):
        if cname in self._scanning:
            return
        self._scanning.add(cname)

        def worker():
            apps = scan_container_apps(cname, force=force)
            self._container_apps[cname] = apps
            self._scanning.discard(cname)
            GLib.idle_add(self._on_scan_finished, cname)

        threading.Thread(target=worker, daemon=True).start()

    def _on_scan_finished(self, cname):
        if not self._alive:
            return False
        if len(self._columns) >= 2 and self._columns[1][0] == f"db:{cname}":
            db = next((d for d in self._distroboxes if d["name"] == cname), None)
            if db is not None:
                while len(self._columns) > 1:
                    self._columns.pop()[1].destroy()
                self._add_distrobox_column(db)
        return False

    def _add_root_column(self):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.get_style_context().add_class("launcher-col")
        col.set_size_request(238, -1)

        heading = Gtk.Label(label="Distrobox Containers", xalign=0)
        heading.get_style_context().add_class("launcher-heading")
        col.pack_start(heading, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(self.max_height)
        scroll.set_propagate_natural_height(True)
        col.pack_start(scroll, True, True, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(rows)

        buttons = []
        if not self._distroboxes:
            empty = Gtk.Label(label="No distrobox found", xalign=0.5)
            empty.get_style_context().add_class("launcher-cat-tag")
            rows.pack_start(empty, False, False, 8)
        else:
            for db in self._distroboxes:
                btn = Gtk.Button()
                btn.get_style_context().add_class("launcher-row")
                btn.set_tooltip_text(f"{db['image']} · {db['status']}")
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

                icon, color = ronan_common.distro_badge(db["name"], db.get("image", ""))
                ico = Gtk.Label()
                ico.set_markup(f"<span foreground='{color}'>{icon}</span>")
                ico.get_style_context().add_class("db-icon")
                row.pack_start(ico, False, False, 0)

                name_lbl = Gtk.Label(label=db["name"], xalign=0)
                name_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                row.pack_start(name_lbl, True, True, 0)

                dot = Gtk.Label(label="●")
                dot.get_style_context().add_class("db-status-up" if db["up"] else "db-status-down")
                row.pack_end(Gtk.Label(label="›"), False, False, 0)
                row.pack_end(dot, False, False, 2)
                btn.add(row)

                btn.connect("clicked", self._select_distrobox, db)
                btn.connect("enter-notify-event", self._hover_distrobox, db)
                rows.pack_start(btn, False, False, 0)
                buttons.append((btn, db))

        self.column_box.pack_start(col, False, False, 0)
        self._columns.append(("root", col, buttons))
        col.show_all()
        self.resize(1, 1)

    def _hover_distrobox(self, btn, _event, db):
        self._select_distrobox(btn, db)
        return False

    def _select_distrobox(self, btn, db):
        key = f"db:{db['name']}"
        if len(self._columns) > 1 and self._columns[1][0] == key:
            return
        while len(self._columns) > 1:
            self._columns.pop()[1].destroy()
        for other, _ in self._columns[0][2]:
            other.get_style_context().remove_class("selected")
        btn.get_style_context().add_class("selected")
        self._add_distrobox_column(db)
        GLib.idle_add(self._scroll_right)

    def _build_combined_tree_for_db(self, db):
        cname = db["name"]
        host_entry = self._host_map.get(cname, {"subdirs": [], "apps": []})
        subdirs = list(host_entry["subdirs"])
        direct_apps = list(host_entry["apps"])

        # Collect existing app names so container scan doesn't duplicate host entries
        seen_names = set()
        def _collect_names(slist, alist):
            for typ, item in alist:
                if typ == "gio":
                    seen_names.add((item.get_display_name() or item.get_name() or "").lower())
            for s in slist:
                _collect_names(s["subdirs"], s["apps"])
        _collect_names(subdirs, direct_apps)

        c_apps = self._container_apps.get(cname, [])
        by_cat = {}
        for ca in c_apps:
            if ca["name"].lower() in seen_names:
                continue
            by_cat.setdefault(ca["category"], []).append(("container", ca))

        for cat_name in sorted(by_cat.keys()):
            existing = next((s for s in subdirs if s["name"].lower() == cat_name.lower()), None)
            if existing is not None:
                existing["apps"].extend(by_cat[cat_name])
            else:
                subdirs.append({"name": cat_name, "icon": None, "subdirs": [], "apps": by_cat[cat_name]})

        return subdirs, direct_apps

    def _add_distrobox_column(self, db):
        cname = db["name"]
        subdirs, direct_apps = self._build_combined_tree_for_db(db)
        icon, _color = ronan_common.distro_badge(cname, db.get("image", ""))
        node = {"name": f"{icon}  {cname}", "subdirs": subdirs, "apps": direct_apps}
        self._add_node_column(node, depth=1, key=f"db:{cname}", db=db)

    def _add_node_column(self, node, depth, key, db=None):
        col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        col.get_style_context().add_class("launcher-col")
        col.set_size_request(242, -1)

        heading = Gtk.Label(label=node["name"], xalign=0)
        heading.get_style_context().add_class("launcher-heading")
        col.pack_start(heading, False, False, 0)

        if db is not None:
            tbtn = Gtk.Button(label=f"󰞷  Open {db['name']} Terminal")
            tbtn.get_style_context().add_class("term-btn")
            tbtn.connect("clicked", self._open_terminal, db["name"], bool(db.get("root", False)))
            col.pack_start(tbtn, False, False, 2)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_max_content_height(self.max_height)
        scroll.set_propagate_natural_height(True)
        col.pack_start(scroll, True, True, 0)

        rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(rows)

        buttons = []
        for sub in sorted(node["subdirs"], key=lambda s: s["name"].lower()):
            btn = self._make_item_row(sub["name"], sub.get("icon"), arrow=True)
            btn.connect("clicked", self._select_subdir, depth, sub)
            btn.connect("enter-notify-event", self._hover_subdir, depth, sub)
            rows.pack_start(btn, False, False, 0)
            buttons.append((btn, sub))

        for typ, item in node["apps"]:
            if typ == "gio":
                name = item.get_display_name() or item.get_name() or "App"
                btn = self._make_item_row(name, item.get_icon(), arrow=False)
                btn.connect("clicked", self._launch_entry, (typ, item))
            else:
                btn = self._make_item_row(item["name"], None, icon_name=item.get("icon"), arrow=False)
                btn.connect("clicked", self._launch_entry, (typ, item))
            rows.pack_start(btn, False, False, 0)
            buttons.append((btn, item))

        if db is not None and not node["subdirs"] and not node["apps"]:
            msg = "Scanning container apps..." if db["name"] in self._scanning else (
                "Container exited (open terminal to inspect)" if not db["up"] else "No GUI/menu apps detected"
            )
            lbl = Gtk.Label(label=msg, xalign=0.5)
            lbl.set_line_wrap(True)
            lbl.set_max_width_chars(24)
            lbl.get_style_context().add_class("launcher-cat-tag")
            rows.pack_start(lbl, False, False, 12)

        self.column_box.pack_start(col, False, False, 0)
        self._columns.append((key, col, buttons))
        col.show_all()
        self.resize(1, 1)

    @staticmethod
    def _make_item_row(label, gicon=None, icon_name=None, arrow=False):
        btn = Gtk.Button()
        btn.get_style_context().add_class("launcher-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        if gicon is not None:
            img = ronan_common.make_cached_gicon_image(gicon, size=16)
        elif icon_name:
            theme = Gtk.IconTheme.get_default()
            chosen = icon_name if theme.has_icon(icon_name) else "application-x-executable"
            img = Gtk.Image.new_from_icon_name(chosen, Gtk.IconSize.MENU)
            img.set_pixel_size(16)
        else:
            img = Gtk.Image.new_from_icon_name("folder" if arrow else "application-x-executable", Gtk.IconSize.MENU)
            img.set_pixel_size(16)
        box.pack_start(img, False, False, 0)

        lbl = Gtk.Label(label=label, xalign=0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(lbl, True, True, 0)
        if arrow:
            chev = Gtk.Label(label="›")
            chev.get_style_context().add_class("launcher-arrow")
            box.pack_end(chev, False, False, 0)
        btn.add(box)
        return btn

    def _hover_subdir(self, btn, _event, depth, sub):
        self._select_subdir(btn, depth, sub)
        return False

    def _select_subdir(self, btn, depth, sub):
        key = f"sub:{depth}:{sub['name']}"
        if len(self._columns) > depth + 1 and self._columns[depth + 1][0] == key:
            return
        while len(self._columns) > depth + 1:
            self._columns.pop()[1].destroy()
        for other, _ in self._columns[depth][2]:
            other.get_style_context().remove_class("selected")
        btn.get_style_context().add_class("selected")
        self._add_node_column(sub, depth + 1, key)
        GLib.idle_add(self._scroll_right)

    def _scroll_right(self):
        if not self._alive or not self.get_visible():
            return False
        adj = self.horizontal.get_hadjustment()
        if adj is not None:
            adj.set_value(max(0, adj.get_upper() - adj.get_page_size()))
        return False

    def _open_terminal(self, _btn, cname, is_root=False):
        kitty = shutil.which("kitty") or "kitty"
        cmd = [kitty, "-e", "distrobox", "enter"]
        if is_root:
            cmd.append("--root")
        cmd.append(cname)
        ronan_common.launch_detached(cmd)
        self._on_close()

    def _launch_entry(self, _btn, entry):
        typ, item = entry
        if typ == "gio":
            ronan_common.launch_desktop_app(item)
        else:
            argv = clean_exec(item["exec"])
            if argv:
                cname = item["container"]
                is_root = any(d["name"] == cname and d.get("root") for d in self._distroboxes)
                enter = ["distrobox", "enter"] + (["--root"] if is_root else []) + [cname, "--", *argv]
                if item.get("terminal"):
                    kitty = shutil.which("kitty") or "kitty"
                    ronan_common.launch_detached([kitty, "-e", *enter])
                else:
                    ronan_common.launch_detached(enter)
        self._on_close()

    def _all_searchable_entries(self):
        results = []
        seen = set()
        for db in self._distroboxes:
            cname = db["name"]
            subdirs, direct = self._build_combined_tree_for_db(db)

            def walk(slist, alist, prefix):
                for typ, item in alist:
                    if typ == "gio":
                        name = item.get_display_name() or item.get_name() or ""
                    else:
                        name = item["name"]
                    key = (cname, name.lower())
                    if name and key not in seen:
                        seen.add(key)
                        results.append((name, f"{cname} › {prefix}" if prefix else cname, (typ, item)))
                for s in slist:
                    walk(s["subdirs"], s["apps"], f"{prefix} › {s['name']}" if prefix else s["name"])

            walk(subdirs, direct, "")
        return results

    def _on_search_changed(self, entry):
        self._cancel_search_timer()
        query = entry.get_text().strip().lower()
        if not query:
            self._apply_search("")
            return
        self._search_timer = GLib.timeout_add(50, self._apply_search_debounced)

    def _apply_search_debounced(self):
        self._search_timer = None
        if self.get_visible():
            self._apply_search(self.search.get_text().strip().lower())
        return False

    def _apply_search(self, query):
        for c in self.search_results.get_children():
            self.search_results.remove(c)
        self._first_search_entry = None

        if not query:
            self.search_scroll.hide()
            self.horizontal.show_all()
            self.resize(1, 1)
            return

        self.horizontal.hide()
        matches = [
            (name, tag, ent)
            for name, tag, ent in self._all_searchable_entries()
            if query in name.lower() or query in tag.lower()
        ][:40]

        if not matches:
            empty = Gtk.Label(label="No matching Distrobox apps", xalign=0.5)
            empty.get_style_context().add_class("launcher-cat-tag")
            empty.set_margin_top(16)
            empty.set_margin_bottom(16)
            self.search_results.pack_start(empty, False, False, 0)
        else:
            self._first_search_entry = matches[0][2]
            for name, tag, ent in matches:
                typ, item = ent
                gicon = item.get_icon() if typ == "gio" else None
                iname = None if typ == "gio" else item.get("icon")
                btn = Gtk.Button()
                btn.get_style_context().add_class("launcher-row")
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                if gicon is not None:
                    img = ronan_common.make_cached_gicon_image(gicon, size=16)
                else:
                    theme = Gtk.IconTheme.get_default()
                    chosen = iname if (iname and theme.has_icon(iname)) else "application-x-executable"
                    img = Gtk.Image.new_from_icon_name(chosen, Gtk.IconSize.MENU)
                    img.set_pixel_size(16)
                row.pack_start(img, False, False, 0)
                lbl = Gtk.Label(label=name, xalign=0)
                lbl.set_ellipsize(Pango.EllipsizeMode.END)
                row.pack_start(lbl, True, True, 0)
                tag_lbl = Gtk.Label(label=tag, xalign=1)
                tag_lbl.set_ellipsize(Pango.EllipsizeMode.START)
                tag_lbl.set_max_width_chars(22)
                tag_lbl.get_style_context().add_class("launcher-cat-tag")
                row.pack_end(tag_lbl, False, False, 0)
                btn.add(row)
                btn.connect("clicked", self._launch_entry, ent)
                self.search_results.pack_start(btn, False, False, 0)

        self.search_scroll.show()
        self.search_results.show_all()
        self.resize(1, 1)

    def _on_search_activate(self, _entry):
        if self._first_search_entry is not None:
            self._launch_entry(None, self._first_search_entry)

    def _key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False


def main():
    lock = ronan_common.acquire_popup_lock("db-launcher")
    if lock is None:
        return 0

    ronan_common.load_themed_css(CSS)

    closed = {"done": False}
    windows = {}

    def destroy_all():
        for win in windows.values():
            try:
                win.destroy()
            except Exception:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    def close_all():
        if closed["done"]:
            return
        closed["done"] = True
        destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    try:
        backdrop = ronan_common.make_dismiss_backdrop(close_all)
        launcher = DistroboxLauncher(close_all)
    except (RuntimeError, GLib.Error) as err:
        print(f"db-launcher: {err}", file=sys.stderr)
        lock.close()
        return 1

    windows["backdrop"] = backdrop
    windows["launcher"] = launcher
    launcher.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    launcher.show_all()
    launcher.present()
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())

