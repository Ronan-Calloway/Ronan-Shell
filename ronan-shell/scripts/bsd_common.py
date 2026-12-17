#!/usr/bin/python3
"""Shared FreeBSD (bsdctl) instance discovery, live .desktop scanning, icon sync, and X11 app launching."""
import base64
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, Gtk

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


BSDCTL_BIN = shutil.which("bsdctl") or os.path.expanduser("~/.local/bin/bsdctl")
BSD_CACHE_DIR = os.path.join(ronan_common.CACHE_DIR, "bsd-cache")
BSD_ICON_CACHE = os.path.join(ronan_common.CACHE_DIR, "bsd-icons")
BSD_INSTANCES_CACHE = os.path.join(BSD_CACHE_DIR, "instances.json")

SCAN_BSD_SH = r"""
for d in /usr/local/share/applications "$HOME/.local/share/applications"; do
  [ -d "$d" ] || continue
  for f in "$d"/*.desktop; do
    [ -f "$f" ] || continue
    awk '
      BEGIN { in_entry=0; name=""; exec=""; icon=""; cats=""; term="false"; nodisp="false"; }
      /^\[Desktop Entry\]/ { in_entry=1; next }
      /^\[/ { if (in_entry) exit }
      in_entry {
        if ($0 ~ /^Name=/ && name=="") { sub(/^Name=/, ""); name=$0 }
        else if ($0 ~ /^Exec=/ && exec=="") { sub(/^Exec=/, ""); exec=$0 }
        else if ($0 ~ /^Icon=/ && icon=="") { sub(/^Icon=/, ""); icon=$0 }
        else if ($0 ~ /^Categories=/ && cats=="") { sub(/^Categories=/, ""); cats=$0 }
        else if ($0 ~ /^Terminal=/) { sub(/^Terminal=/, ""); term=tolower($0) }
        else if ($0 ~ /^NoDisplay=/) { sub(/^NoDisplay=/, ""); nodisp=tolower($0) }
      }
      END {
        if (nodisp != "true" && name != "" && exec != "") {
          gsub(/\t/, " ", name); gsub(/\t/, " ", exec); gsub(/\t/, " ", icon); gsub(/\t/, " ", cats);
          printf "%s\t%s\t%s\t%s\t%s\t%s\n", name, exec, icon, cats, term, f
        }
      }
    ' f="$f" "$f"
  done
done
"""

CAT_MAP = (
    ("Security", ("security", "pentest", "forensics", "wireshark", "nmap", "burp")),
    ("Development", ("development", "ide", "debugger", "programming", "qt", "build", "compiler")),
    ("Network", ("network", "internet", "webbrowser", "email", "chat", "messaging")),
    ("System", ("system", "monitor", "terminalemulator", "filemanager", "tools", "package")),
    ("Graphics", ("graphics", "2dgraphics", "3dgraphics", "photography", "viewer")),
    ("Multimedia", ("audiovideo", "audio", "video", "music", "player")),
    ("Office", ("office", "texteditor", "documentation", "publishing")),
    ("Settings", ("settings", "desktopsettings", "preferences")),
    ("Utilities", ("utility", "accessories", "archiving")),
)


def map_category(raw_cats):
    low = (raw_cats or "").lower()
    for label, keywords in CAT_MAP:
        if any(k in low for k in keywords):
            return label
    return "Other"


def clean_exec(raw_exec):
    field_codes = {"%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%i", "%c", "%k", "%v", "%m"}
    try:
        tokens = shlex.split(raw_exec)
    except ValueError:
        tokens = (raw_exec or "").split()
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


def load_cached_instances():
    if os.path.isfile(BSD_INSTANCES_CACHE):
        try:
            with open(BSD_INSTANCES_CACHE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return []


def save_cached_instances(instances):
    os.makedirs(BSD_CACHE_DIR, exist_ok=True)
    tmp = BSD_INSTANCES_CACHE + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(instances, fh, indent=2)
        os.replace(tmp, BSD_INSTANCES_CACHE)
    except OSError:
        pass


def list_bsd_instances():
    """Query bsdctl list and return normalized VM dicts."""
    if not BSDCTL_BIN or not os.path.exists(BSDCTL_BIN):
        return []
    try:
        res = subprocess.run(
            [BSDCTL_BIN, "list"],
            text=True,
            capture_output=True,
            timeout=4,
        )
        if res.returncode != 0:
            return load_cached_instances()
    except (OSError, subprocess.SubprocessError):
        return load_cached_instances()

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
        # STATE may be 'Running (804269)' or 'Stopped'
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
        running = state_tok.lower().startswith("running")
        instances.append(
            {
                "name": name,
                "default": is_default,
                "state": state_tok,
                "running": running,
                "ssh": ssh_addr,
                "gui": gui_mode,
                "cpus": cpus,
                "mem_mib": mem_mib,
            }
        )
    if instances:
        save_cached_instances(instances)
    return instances


def load_cached_apps(vm_name):
    cache_path = os.path.join(BSD_CACHE_DIR, f"{vm_name}.json")
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return []


def save_cached_apps(vm_name, apps):
    os.makedirs(BSD_CACHE_DIR, exist_ok=True)
    cache_path = os.path.join(BSD_CACHE_DIR, f"{vm_name}.json")
    tmp = cache_path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(apps, fh, indent=2)
        os.replace(tmp, cache_path)
    except OSError:
        pass


def scan_bsd_apps_live(vm_name, timeout=10):
    """Real-time scan of installed .desktop apps inside the running FreeBSD VM via bsdctl exec."""
    if not BSDCTL_BIN or not os.path.exists(BSDCTL_BIN):
        return None
    try:
        res = subprocess.run(
            [BSDCTL_BIN, "exec", vm_name, "--", "sh", "-c", SCAN_BSD_SH],
            text=True,
            capture_output=True,
            timeout=timeout,
        )
        if res.returncode != 0:
            return None
    except (OSError, subprocess.SubprocessError):
        return None

    apps = []
    seen = set()
    for line in res.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        name, raw_exec, icon, cats, term = [p.strip() for p in parts[:5]]
        desktop_path = parts[5].strip() if len(parts) > 5 else ""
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
                "raw_categories": cats,
                "terminal": term == "true",
                "desktop": desktop_path,
                "vm": vm_name,
            }
        )
    apps.sort(key=lambda a: a["name"].lower())
    save_cached_apps(vm_name, apps)
    return apps


def _icon_cache_path(icon_name):
    os.makedirs(BSD_ICON_CACHE, exist_ok=True)
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in icon_name)
    for ext in (".svg", ".png", ".xpm"):
        p = os.path.join(BSD_ICON_CACHE, safe + ext)
        if os.path.isfile(p):
            return p
    return ""


def _host_has_icon(icon_name):
    if not icon_name:
        return False
    if os.path.isabs(icon_name) and os.path.isfile(icon_name):
        return True
    theme = Gtk.IconTheme.get_default()
    if theme is None:
        return False
    return any(
        theme.has_icon(c)
        for c in (icon_name, icon_name.lower(), f"{icon_name.lower()}-symbolic")
    )


def sync_missing_icons_async(vm_name, apps, on_done=None):
    """Fetch icons that exist only inside FreeBSD VM in one fast batched command."""
    missing = []
    for app in apps:
        ico = app.get("icon", "")
        if not ico or ico == "application-x-executable":
            continue
        if _host_has_icon(ico) or _icon_cache_path(ico):
            continue
        if ico not in missing:
            missing.append(ico)
    if not missing or not BSDCTL_BIN or not os.path.exists(BSDCTL_BIN):
        return

    def worker():
        names_arg = " ".join(shlex.quote(m) for m in missing[:30])
        remote_sh = (
            "for name in " + names_arg + "; do "
            "  found=''; "
            "  if [ -f \"$name\" ]; then found=\"$name\"; fi; "
            "  if [ -z \"$found\" ]; then "
            "    for base in /usr/local/share/icons/hicolor /usr/local/share/icons/Papirus /usr/local/share/icons /usr/local/share/pixmaps; do "
            "      [ -d \"$base\" ] || continue; "
            "      cand=$(find \"$base\" -maxdepth 5 -type f \\( -name \"$name.svg\" -o -name \"$name.png\" -o -name \"$name.xpm\" \\) 2>/dev/null | head -n 1); "
            "      if [ -n \"$cand\" ]; then found=\"$cand\"; break; fi; "
            "    done; "
            "  fi; "
            "  if [ -n \"$found\" ] && [ -f \"$found\" ]; then "
            "    ext=${found##*.}; "
            "    b64=$(base64 < \"$found\" | tr -d '\\n'); "
            "    printf '%s\\t%s\\t%s\\n' \"$name\" \"$ext\" \"$b64\"; "
            "  fi; "
            "done"
        )
        try:
            res = subprocess.run(
                [BSDCTL_BIN, "exec", vm_name, "--", "sh", "-c", remote_sh],
                text=True,
                capture_output=True,
                timeout=12,
            )
            if res.returncode != 0:
                return
            changed = False
            os.makedirs(BSD_ICON_CACHE, exist_ok=True)
            for line in res.stdout.splitlines():
                parts = line.split("\t")
                if len(parts) != 3:
                    continue
                ico_name, ext, b64_data = parts
                ext = ext.lower()
                if ext not in ("svg", "png", "xpm"):
                    continue
                safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in ico_name)
                dest = os.path.join(BSD_ICON_CACHE, f"{safe}.{ext}")
                try:
                    raw = base64.b64decode(b64_data.encode("ascii"))
                    with open(dest, "wb") as fh:
                        fh.write(raw)
                    changed = True
                except Exception:
                    pass
            if changed and on_done is not None:
                on_done()
        except (OSError, subprocess.SubprocessError):
            pass

    threading.Thread(target=worker, daemon=True).start()


def make_bsd_app_icon(icon_name, size=24, terminal=False):
    """Build Gtk.Image checking local theme, FreeBSD cached icons, and clean fallbacks."""
    if icon_name:
        cached = _icon_cache_path(icon_name)
        if cached:
            try:
                pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(cached, size, size, True)
                return Gtk.Image.new_from_pixbuf(pb)
            except Exception:
                pass
        theme = Gtk.IconTheme.get_default()
        if theme is not None:
            for cand in (icon_name, icon_name.lower()):
                if theme.has_icon(cand):
                    img = Gtk.Image.new_from_icon_name(cand, Gtk.IconSize.DIALOG)
                    img.set_pixel_size(size)
                    return img
    fallback = "utilities-terminal" if terminal else "distributor-logo-freebsd"
    return ronan_common.make_app_icon(fallback_name=fallback, size=size)


def launch_bsd_app(vm_name, app):
    """Launch a FreeBSD app seamlessly via bsdctl gui --backend x11 (or kitty for Terminal=true)."""
    tokens = clean_exec(app.get("exec", ""))
    if not tokens:
        return
    env = os.environ.copy()
    if not env.get("DISPLAY"):
        env["DISPLAY"] = ":0"

    if app.get("terminal"):
        term = shutil.which("kitty") or "kitty"
        cmd_str = " ".join(shlex.quote(t) for t in tokens)
        cmd = [
            term,
            "--title",
            f"FreeBSD ({vm_name}) · {app.get('name', tokens[0])}",
            "-e",
            BSDCTL_BIN,
            "exec",
            vm_name,
            "--tty",
            "--",
            "sh",
            "-lc",
            cmd_str,
        ]
    else:
        # bsdctl gui parses --backend x11 BEFORE positional VM name and '--'.
        cmd = [BSDCTL_BIN, "gui", "--backend", "x11", vm_name, "--", *tokens]

    subprocess.Popen(
        cmd,
        env=env,
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def open_bsd_terminal(vm_name):
    """Open interactive WSL2-style FreeBSD shell inside kitty."""
    term = shutil.which("kitty") or "kitty"
    subprocess.Popen(
        [term, "--title", f"FreeBSD ({vm_name})", "-e", BSDCTL_BIN, "-d", vm_name],
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def start_or_stop_vm(vm_name, currently_running, on_done=None):
    """Start or gracefully stop a FreeBSD VM asynchronously."""
    def worker():
        args = (
            [BSDCTL_BIN, "stop", vm_name, "--timeout", "20"]
            if currently_running
            else [BSDCTL_BIN, "start", vm_name, "--wait"]
        )
        try:
            subprocess.run(args, capture_output=True, text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            pass
        if on_done is not None:
            on_done()

    threading.Thread(target=worker, daemon=True).start()
