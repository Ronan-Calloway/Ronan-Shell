#!/usr/bin/python3
"""Shared helpers for Ronan Shell scripts (Niri IPC, avatars, popups, pins, wallpaper)."""
import fcntl
import glob
import json
import os
import pwd
import re
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
from xml.sax.saxutils import escape

_GLIB_READY = False
_PIXBUF_READY = False
_CAIRO_READY = False
_GTK_READY = False
_MARQUEE_CLS = None


def _ensure_glib_gio():
    global _GLIB_READY, gi, Gio, GLib, DesktopAppInfo, _unix_signal_add
    if _GLIB_READY:
        return
    import gi as _gi
    from gi.repository import Gio as _Gio, GLib as _GLib

    try:
        _gi.require_version("GioUnix", "2.0")
        from gi.repository import GioUnix as _GioUnix
        _desktop_app_info = _GioUnix.DesktopAppInfo
    except (ValueError, ImportError):
        _desktop_app_info = _Gio.DesktopAppInfo

    try:
        _gi.require_version("GLibUnix", "2.0")
        from gi.repository import GLibUnix as _GLibUnix
        _sig_add = _GLibUnix.signal_add
    except (ValueError, ImportError, AttributeError):
        _sig_add = _GLib.unix_signal_add

    gi = _gi
    Gio = _Gio
    GLib = _GLib
    DesktopAppInfo = _desktop_app_info
    _unix_signal_add = _sig_add
    _GLIB_READY = True


def _ensure_pixbuf():
    global _PIXBUF_READY, GdkPixbuf
    if _PIXBUF_READY:
        return
    _ensure_glib_gio()
    gi.require_version("GdkPixbuf", "2.0")
    from gi.repository import GdkPixbuf as _GdkPixbuf

    GdkPixbuf = _GdkPixbuf
    _PIXBUF_READY = True


def _ensure_cairo():
    global _CAIRO_READY, cairo
    if _CAIRO_READY:
        return
    import cairo as _cairo

    cairo = _cairo
    _CAIRO_READY = True


def _ensure_gtk():
    global _GTK_READY, Gdk, Gtk, GtkLayerShell, Pango, PangoCairo
    if _GTK_READY:
        return
    _ensure_pixbuf()
    _ensure_cairo()
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    gi.require_version("Pango", "1.0")
    gi.require_version("PangoCairo", "1.0")
    from gi.repository import (
        Gdk as _Gdk,
        Gtk as _Gtk,
        GtkLayerShell as _GtkLayerShell,
        Pango as _Pango,
        PangoCairo as _PangoCairo,
    )

    Gdk = _Gdk
    Gtk = _Gtk
    GtkLayerShell = _GtkLayerShell
    Pango = _Pango
    PangoCairo = _PangoCairo
    _GTK_READY = True

RUNTIME_DIR = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"),
    "ronan-shell",
)
CONFIG_DIR = os.path.expanduser("~/.config/ronan-shell")
CACHE_DIR = os.path.expanduser("~/.cache/ronan-shell")
PINS_FILE = os.path.join(CONFIG_DIR, "dock-pins.json")
DAEMON_PID_FILE = os.path.join(RUNTIME_DIR, "daemon.pid")
DAEMON_SOCK_PATH = os.path.join(RUNTIME_DIR, "daemon.sock")
POPUPS_PID_FILE = os.path.join(RUNTIME_DIR, "popups.pid")
POPUPS_SOCK_PATH = os.path.join(RUNTIME_DIR, "popups.sock")
WALLPAPER_FILE = os.path.join(CONFIG_DIR, "current-wallpaper")
VIDEO_WALLPAPER_FILE = os.path.join(CONFIG_DIR, "current-video-wallpaper")
WALLPAPER_DIRS_FILE = os.path.join(CONFIG_DIR, "wallpaper-dirs.json")
GRID_FOLDERS_FILE = os.path.join(CONFIG_DIR, "app-grid-folders.json")
DEFAULT_WALLPAPER = "/usr/share/backgrounds/mate/abstract/Arc-Colors-Transparent-Wallpaper.png"

DEFAULT_PINS = [
    "kitty.desktop",
    "firefox.desktop",
    "org.kde.dolphin.desktop",
    "antigravity-ide.desktop",
]

POPUP_NAMES = (
    "launcher",
    "kali-launcher",
    "db-launcher",
    "nix-launcher",
    "bsd-launcher",
    "app-grid",
    "bsd-app-grid",
    "center",
    "quick-settings",
    "wifi-popup",
    "bluetooth-popup",
    "fly-pie-settings",
    "ronan-settings",
    "cyber-launcher",
)


def ensure_dirs():
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    os.makedirs(CONFIG_DIR, exist_ok=True)
    os.makedirs(CACHE_DIR, exist_ok=True)


def run_output(*args, timeout=1.5, env=None):
    try:
        res = subprocess.run(
            args,
            text=True,
            capture_output=True,
            timeout=timeout,
            env=env,
        )
        return res.stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


_AVATAR_PATH_CACHE = (0.0, "")
_CIRCULAR_PIXBUF_CACHE = {}


def get_account_avatar():
    """Resolve user avatar dynamically (cached 60s), preferring local files before D-Bus."""
    global _AVATAR_PATH_CACHE
    now = time.monotonic()
    cached_ts, cached_path = _AVATAR_PATH_CACHE
    if cached_path and (now - cached_ts) < 60.0 and os.path.isfile(cached_path):
        return cached_path

    uid = os.getuid()
    user = pwd.getpwuid(uid).pw_name
    for fast_path in (
        f"/var/lib/AccountsService/icons/{user}",
        os.path.expanduser("~/.face"),
        os.path.expanduser("~/.face.icon"),
    ):
        if os.path.isfile(fast_path):
            _AVATAR_PATH_CACHE = (now, fast_path)
            return fast_path

    obj_path = f"/org/freedesktop/Accounts/User{uid}"
    out = run_output(
        "dbus-send",
        "--system",
        "--print-reply",
        "--dest=org.freedesktop.Accounts",
        obj_path,
        "org.freedesktop.DBus.Properties.Get",
        "string:org.freedesktop.Accounts.User",
        "string:IconFile",
    )
    if 'string "' in out:
        candidate = out.split('string "', 1)[1].split('"', 1)[0]
        if candidate and os.path.isfile(candidate):
            _AVATAR_PATH_CACHE = (now, candidate)
            return candidate
    raw_cached = os.path.join(CACHE_DIR, "avatar")
    if os.path.isfile(raw_cached):
        _AVATAR_PATH_CACHE = (now, raw_cached)
        return raw_cached
    _AVATAR_PATH_CACHE = (now, "")
    return ""


def circular_pixbuf(path, size, fit="cover"):
    """Load an image file and clip it into a crisp circular GdkPixbuf of size x size (cached).

    fit="cover" fills the circle (may clip edges); fit="full" fits the whole image inside
    the circle without cropping, filling the backdrop with the image corner color.
    """
    _ensure_gtk()
    if not path or not os.path.isfile(path):
        return None
    try:
        mtime = os.stat(path).st_mtime_ns
    except OSError:
        mtime = 0
    ckey = (path, int(size), mtime, fit)
    if ckey in _CIRCULAR_PIXBUF_CACHE:
        return _CIRCULAR_PIXBUF_CACHE[ckey]
    try:
        fmt, src_w, src_h = GdkPixbuf.Pixbuf.get_file_info(path)
    except Exception:
        fmt, src_w, src_h = None, 0, 0
    try:
        target_pre = size * 4
        if fmt is not None and src_w > 0 and src_h > 0 and (src_w > target_pre or src_h > target_pre):
            pre_scale = max(target_pre / src_w, target_pre / src_h)
            pre_w = max(target_pre, int(round(src_w * pre_scale)))
            pre_h = max(target_pre, int(round(src_h * pre_scale)))
            src = GdkPixbuf.Pixbuf.new_from_file_at_size(path, pre_w, pre_h)
        else:
            src = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error:
        return None
    w, h = src.get_width(), src.get_height()
    if w <= 0 or h <= 0:
        return None
    if fit == "full":
        scale = size / ((w * w + h * h) ** 0.5)
        scaled_w = max(1, int(w * scale))
        scaled_h = max(1, int(h * scale))
    else:
        scale = max(size / w, size / h)
        scaled_w = max(size, int(round(w * scale)))
        scaled_h = max(size, int(round(h * scale)))
    scaled = src.scale_simple(scaled_w, scaled_h, GdkPixbuf.InterpType.HYPER)
    if scaled is None:
        return None

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
    cr = cairo.Context(surface)
    cr.set_antialias(cairo.ANTIALIAS_BEST)
    if fit == "full":
        try:
            px = bytes(src.get_pixels())
            stride = src.get_rowstride()
            nc = src.get_n_channels()
            if src.get_bits_per_sample() == 8 and nc >= 3:
                r, g, b = px[0], px[1], px[2]
                a = px[3] / 255.0 if nc == 4 else 1.0
                cr.set_source_rgba(r / 255.0, g / 255.0, b / 255.0, a)
                cr.arc(size / 2.0, size / 2.0, size / 2.0, 0, 2.0 * 3.141592653589793)
                cr.fill()
        except Exception:
            pass
    cr.arc(size / 2.0, size / 2.0, size / 2.0, 0, 2.0 * 3.141592653589793)
    cr.clip()
    ox = (size - scaled_w) / 2.0
    oy = (size - scaled_h) / 2.0
    Gdk.cairo_set_source_pixbuf(cr, scaled, ox, oy)
    cr.paint()
    pix = Gdk.pixbuf_get_from_surface(surface, 0, 0, size, size)
    if pix is not None:
        if len(_CIRCULAR_PIXBUF_CACHE) > 32:
            _CIRCULAR_PIXBUF_CACHE.clear()
        _CIRCULAR_PIXBUF_CACHE[ckey] = pix
    return pix


def circular_surface(path, size, device_scale=2):
    """Render a crisp HiDPI circular Cairo surface backed by (size*device_scale) pixels."""
    _ensure_gtk()
    phys_size = max(1, int(round(size * device_scale)))
    pix = circular_pixbuf(path, phys_size)
    if pix is None:
        return None
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, phys_size, phys_size)
    cr = cairo.Context(surf)
    cr.set_antialias(cairo.ANTIALIAS_BEST)
    Gdk.cairo_set_source_pixbuf(cr, pix, 0, 0)
    cr.paint()
    surf.set_device_scale(float(device_scale), float(device_scale))
    return surf


def rounded_pixbuf(path, width, height, radius=12):
    """Load an image file, aspect-fill crop to width x height, and clip to rounded corners."""
    _ensure_gtk()
    if not path or not os.path.isfile(path):
        return None
    try:
        fmt, src_w, src_h = GdkPixbuf.Pixbuf.get_file_info(path)
    except Exception:
        fmt, src_w, src_h = None, 0, 0
    try:
        if fmt is not None and src_w > 0 and src_h > 0 and (src_w > width * 2 or src_h > height * 2):
            pre_scale = max(width / src_w, height / src_h)
            pre_w = max(width, int(round(src_w * pre_scale)))
            pre_h = max(height, int(round(src_h * pre_scale)))
            src = GdkPixbuf.Pixbuf.new_from_file_at_size(path, pre_w, pre_h)
        else:
            src = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error:
        return None
    w, h = src.get_width(), src.get_height()
    if w <= 0 or h <= 0:
        return None
    scale = max(width / w, height / h)
    scaled_w = max(width, int(round(w * scale)))
    scaled_h = max(height, int(round(h * scale)))
    scaled = src.scale_simple(scaled_w, scaled_h, GdkPixbuf.InterpType.BILINEAR)
    if scaled is None:
        return None

    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, width, height)
    cr = cairo.Context(surface)
    r = min(radius, width / 2.0, height / 2.0)
    pi = 3.141592653589793
    cr.new_sub_path()
    cr.arc(width - r, r, r, -pi / 2.0, 0)
    cr.arc(width - r, height - r, r, 0, pi / 2.0)
    cr.arc(r, height - r, r, pi / 2.0, pi)
    cr.arc(r, r, r, pi, 1.5 * pi)
    cr.close_path()
    cr.clip()
    ox = (width - scaled_w) / 2.0
    oy = (height - scaled_h) / 2.0
    Gdk.cairo_set_source_pixbuf(cr, scaled, ox, oy)
    cr.paint()
    return Gdk.pixbuf_get_from_surface(surface, 0, 0, width, height)


def sync_avatar_cache():
    """Sync AccountsService avatar into ~/.cache/ronan-shell/ for Waybar CSS."""
    ensure_dirs()
    avatar = get_account_avatar()
    raw_dest = os.path.join(CACHE_DIR, "avatar")
    circle_dest = os.path.join(CACHE_DIR, "avatar-circle.png")
    if not avatar:
        return ""
    try:
        src_mtime = os.stat(avatar).st_mtime_ns
        if (
            os.path.isfile(circle_dest)
            and os.path.isfile(raw_dest)
            and os.stat(circle_dest).st_mtime_ns >= src_mtime
        ):
            return circle_dest
    except OSError:
        pass
    _ensure_pixbuf()
    try:
        shutil.copyfile(avatar, raw_dest)
    except OSError:
        pass
    native_sz = 512
    try:
        orig = GdkPixbuf.Pixbuf.new_from_file(avatar)
        if orig is not None:
            native_sz = max(256, min(orig.get_width(), orig.get_height()))
    except GLib.Error:
        pass
    pix = circular_pixbuf(avatar, native_sz, fit="cover")
    if pix is not None:
        try:
            pix.savev(circle_dest, "png", [], [])
        except GLib.Error:
            pass
    return circle_dest if os.path.isfile(circle_dest) else raw_dest


def niri_socket():
    sock = os.environ.get("NIRI_SOCKET", "")
    if sock and os.path.exists(sock):
        return sock
    runtime = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    matches = sorted(glob.glob(os.path.join(runtime, "niri*.sock")))
    return matches[0] if matches else ""


def niri_env():
    env = os.environ.copy()
    sock = niri_socket()
    if sock:
        env["NIRI_SOCKET"] = sock
    return env


def niri_msg(*args, timeout=2.0):
    sock = niri_socket()
    if not sock:
        return ""
    return run_output("niri", "msg", *args, timeout=timeout, env=niri_env())


def niri_json(*args, timeout=2.0):
    out = niri_msg("-j", *args, timeout=timeout)
    if not out:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def launch_detached(argv):
    """Spawn a command completely detached from ronan-shell.service cgroup."""
    if not argv:
        return False
    sock = niri_socket()
    if sock and shutil.which("niri"):
        try:
            res = subprocess.run(
                ["niri", "msg", "action", "spawn", "--", *argv],
                env=niri_env(),
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            if res.returncode == 0:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    if shutil.which("systemd-run"):
        try:
            subprocess.Popen(
                ["systemd-run", "--user", "--scope", "--quiet", "--", *argv],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True
        except OSError:
            pass
    try:
        subprocess.Popen(
            argv,
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except OSError:
        return False


def _desktop_exec_argv(app_info):
    """Build clean argv from a GioUnix.DesktopAppInfo, handling field codes & Terminal=true."""
    raw_exec = None
    if hasattr(app_info, "get_string"):
        raw_exec = app_info.get_string("Exec")
    if not raw_exec:
        raw_exec = app_info.get_commandline()
    if not raw_exec:
        return []

    tokens = shlex.split(raw_exec)
    argv = []
    field_codes = {"%f", "%F", "%u", "%U", "%d", "%D", "%n", "%N", "%i", "%c", "%k", "%v", "%m"}
    for tok in tokens:
        if tok in field_codes:
            continue
        cleaned = tok.replace("%%", "%")
        for fc in field_codes:
            cleaned = cleaned.replace(fc, "")
        if cleaned:
            argv.append(cleaned)

    if not argv:
        return []

    if os.path.basename(argv[0]) == "wezterm" and "--" in argv and (app_info.get_id() or "") != "org.wezfurlong.wezterm.desktop":
        sep = argv.index("--")
        if sep + 1 < len(argv):
            kitty_bin = shutil.which("kitty")
            if kitty_bin:
                argv = [kitty_bin, "-e", *argv[sep + 1 :]]

    is_terminal = False
    if hasattr(app_info, "get_boolean"):
        try:
            is_terminal = bool(app_info.get_boolean("Terminal"))
        except Exception:
            is_terminal = False
    if is_terminal:
        term = shutil.which("kitty") or shutil.which("wezterm") or shutil.which("alacritty")
        if term:
            if os.path.basename(term) == "kitty":
                argv = [term, "-e", *argv]
            else:
                argv = [term, "-e", *argv]
    return argv


def launch_desktop_app(app_info):
    """Launch a Gio/GioUnix DesktopAppInfo detached via Niri."""
    if app_info is None:
        return False
    argv = _desktop_exec_argv(app_info)
    if argv:
        return launch_detached(argv)
    _ensure_gtk()
    try:
        context = Gdk.Display.get_default().get_app_launch_context()
        return bool(app_info.launch([], context))
    except GLib.Error:
        return False


def _popup_lock_path(name):
    return os.path.join(RUNTIME_DIR, f"popup-{name}.lock")


def close_other_popups(current_name, notify_popups=True):
    """Terminate any other open Ronan Shell popup so popups stay mutually exclusive."""
    ensure_dirs()
    if notify_popups:
        send_popup_cmd("close-all", timeout=0.15)
    for name in POPUP_NAMES:
        if name == current_name:
            continue
        path = _popup_lock_path(name)
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                pid_str = fh.read().strip()
            if pid_str:
                pid = int(pid_str)
                if pid != os.getpid():
                    os.kill(pid, signal.SIGTERM)
        except (OSError, ValueError):
            pass


def acquire_popup_lock(name):
    """Single-instance toggle lock for popups. Returns file handle or None if toggled off."""
    ensure_dirs()
    path = _popup_lock_path(name)
    lock = open(path, "a+", encoding="utf-8")
    try:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        lock.seek(0)
        try:
            pid = int(lock.read().strip())
            if pid != os.getpid():
                os.kill(pid, signal.SIGTERM)
        except (OSError, ValueError):
            pass
        lock.close()
        return None
    lock.seek(0)
    lock.truncate()
    lock.write(str(os.getpid()))
    lock.flush()
    close_other_popups(name)
    return lock


def unix_signal_add(sig, callback):
    _ensure_glib_gio()
    return _unix_signal_add(GLib.PRIORITY_DEFAULT, sig, callback)


def install_sigterm_quit(on_quit=None):
    def _handler():
        if on_quit is not None:
            on_quit()
        else:
            _ensure_gtk()
            if Gtk.main_level() > 0:
                Gtk.main_quit()
        return False

    unix_signal_add(signal.SIGTERM, _handler)
    unix_signal_add(signal.SIGINT, _handler)


def setup_rgba_window(win):
    win.set_decorated(False)
    win.set_app_paintable(True)
    screen = win.get_screen()
    visual = screen.get_rgba_visual()
    if visual is not None:
        win.set_visual(visual)
    win.connect("draw", clear_cairo_background)


def clear_cairo_background(_widget, cr):
    _ensure_cairo()
    cr.save()
    cr.set_operator(cairo.OPERATOR_CLEAR)
    cr.paint()
    cr.restore()
    return False


def make_dismiss_backdrop(on_dismiss):
    """Fullscreen invisible layer-shell backdrop to dismiss popups on outside click."""
    _ensure_gtk()
    backdrop = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
    setup_rgba_window(backdrop)
    backdrop.set_skip_taskbar_hint(True)
    backdrop.set_skip_pager_hint(True)
    backdrop.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
    backdrop.connect("button-press-event", lambda *_: (on_dismiss(), True)[1])
    if GtkLayerShell.is_supported():
        GtkLayerShell.init_for_window(backdrop)
        GtkLayerShell.set_namespace(backdrop, "ronan-dismiss")
        GtkLayerShell.set_layer(backdrop, GtkLayerShell.Layer.TOP)
        for edge in (
            GtkLayerShell.Edge.TOP,
            GtkLayerShell.Edge.BOTTOM,
            GtkLayerShell.Edge.LEFT,
            GtkLayerShell.Edge.RIGHT,
        ):
            GtkLayerShell.set_anchor(backdrop, edge, True)
        GtkLayerShell.set_exclusive_zone(backdrop, 0)
    return backdrop


_ANIM_CSS_LOADED = False


def ensure_anim_css():
    global _ANIM_CSS_LOADED
    if _ANIM_CSS_LOADED:
        return
    _ensure_gtk()
    screen = Gdk.Screen.get_default()
    if screen is None:
        return
    provider = Gtk.CssProvider()
    provider.load_from_data(b"""
        .ronan-anim {
            opacity: 0.0;
            transition: opacity 130ms cubic-bezier(0.22, 1, 0.36, 1);
        }
        .ronan-anim.ronan-open {
            opacity: 1.0;
        }
    """)
    Gtk.StyleContext.add_provider_for_screen(
        screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
    )
    _ANIM_CSS_LOADED = True


def _strip_css_comments(text):
    out = []
    i = 0
    n = len(text)
    in_str = None
    while i < n:
        ch = text[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
            i += 1
        elif ch in ('"', "'"):
            in_str = ch
            out.append(ch)
            i += 1
        elif ch == "/" and i + 1 < n and text[i + 1] == "*":
            end = text.find("*/", i + 2)
            i = n if end == -1 else end + 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _split_css_selectors(header):
    parts = []
    cur = []
    paren = 0
    bracket = 0
    in_str = None
    i = 0
    n = len(header)
    while i < n:
        ch = header[i]
        if in_str:
            cur.append(ch)
            if ch == "\\" and i + 1 < n:
                cur.append(header[i + 1])
                i += 2
                continue
            if ch == in_str:
                in_str = None
        else:
            if ch in ('"', "'"):
                in_str = ch
                cur.append(ch)
            elif ch == "(":
                paren += 1
                cur.append(ch)
            elif ch == ")":
                paren = max(0, paren - 1)
                cur.append(ch)
            elif ch == "[":
                bracket += 1
                cur.append(ch)
            elif ch == "]":
                bracket = max(0, bracket - 1)
                cur.append(ch)
            elif ch == "," and paren == 0 and bracket == 0:
                parts.append("".join(cur))
                cur = []
                i += 1
                continue
            else:
                cur.append(ch)
        i += 1
    parts.append("".join(cur))
    return parts


def scope_css(css_bytes, window_id):
    """Scope generic GTK CSS selectors under `window#<window_id>` to avoid multi-popup collisions."""
    text = _strip_css_comments(
        css_bytes.decode("utf-8") if isinstance(css_bytes, (bytes, bytearray)) else str(css_bytes)
    )
    prefix = f"window#{window_id}"
    out = []
    i = 0
    n = len(text)
    in_str = None
    while i < n:
        start = i
        brace = -1
        while i < n:
            ch = text[i]
            if in_str:
                if ch == "\\" and i + 1 < n:
                    i += 2
                    continue
                if ch == in_str:
                    in_str = None
            elif ch in ('"', "'"):
                in_str = ch
            elif ch == "{":
                brace = i
                break
            elif ch == ";" and text[start:i].lstrip().startswith("@"):
                out.append(text[start : i + 1])
                start = i + 1
            i += 1
        if brace == -1:
            tail = text[start:].strip()
            if tail:
                out.append(tail)
            break

        header = text[start:brace].strip()
        depth = 1
        j = brace + 1
        in_str = None
        while j < n and depth > 0:
            ch = text[j]
            if in_str:
                if ch == "\\" and j + 1 < n:
                    j += 2
                    continue
                if ch == in_str:
                    in_str = None
            elif ch in ('"', "'"):
                in_str = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            j += 1
        body = text[brace + 1 : j - 1] if depth == 0 else text[brace + 1 :]
        if header.startswith("@"):
            out.append(f"{header} {{{body}}}")
        elif header:
            scoped = []
            for raw_sel in _split_css_selectors(header):
                sel = " ".join(raw_sel.split())
                if not sel:
                    continue
                if (
                    sel.startswith(("window#", "@", "tooltip"))
                    or re.match(r"^menu(?:item)?(?:$|[\s.:>#+\[~])", sel)
                ):
                    scoped.append(sel)
                else:
                    scoped.append(f"{prefix} {sel}")
            if scoped:
                out.append(",\n".join(scoped) + " {" + body + "}")
        i = j
    return ("\n".join(out) + "\n").encode("utf-8")


def load_themed_css(css_bytes, provider=None):
    """Apply active shell theme tokens to GTK CSS and load/reload on default screen."""
    _ensure_gtk()
    scripts_dir = os.path.dirname(os.path.abspath(__file__))
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import ronan_theme

    themed = ronan_theme.apply_css_theme(css_bytes)
    data = themed if isinstance(themed, (bytes, bytearray)) else str(themed).encode("utf-8")
    if provider is None:
        provider = Gtk.CssProvider()
        provider.load_from_data(data)
        screen = Gdk.Screen.get_default()
        if screen is not None:
            Gtk.StyleContext.add_provider_for_screen(
                screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION
            )
    else:
        provider.load_from_data(data)
    return provider


def setup_popup_anim(widget):
    """Attach smooth CSS fade+slide class to a popup's root container."""
    ensure_anim_css()
    widget.get_style_context().add_class("ronan-anim")
    return widget


def animate_popup_open(win, anim_widget=None, _duration_ms=130, show_all=True):
    """Show a layer-shell popup and trigger smooth CSS open transition after Frame 0."""
    _ensure_glib_gio()
    if anim_widget is not None:
        try:
            anim_widget.get_style_context().remove_class("ronan-open")
        except Exception:
            pass
        triggered = {"done": False}
        hid = {"id": None}

        def _open_now():
            if triggered["done"]:
                return False
            triggered["done"] = True
            if hid["id"] is not None:
                try:
                    win.disconnect(hid["id"])
                except Exception:
                    pass
                hid["id"] = None
            if not win.get_visible():
                return False
            try:
                anim_widget.get_style_context().add_class("ronan-open")
            except Exception:
                pass
            return False

        def _after_first_draw(_w, _cr):
            if hid["id"] is not None:
                try:
                    win.disconnect(hid["id"])
                except Exception:
                    pass
                hid["id"] = None
            GLib.idle_add(_open_now)
            return False

        hid["id"] = win.connect_after("draw", _after_first_draw)
        GLib.timeout_add(25, _open_now)
    if show_all:
        win.show_all()
    else:
        win.show()
    win.present()


def animate_popup_close(_win, anim_widget=None, on_done=None, duration_ms=110):
    """Trigger smooth CSS close transition before destroying popup."""
    _ensure_glib_gio()
    if anim_widget is not None:
        try:
            anim_widget.get_style_context().remove_class("ronan-open")
        except Exception:
            pass
    if on_done is not None:
        GLib.timeout_add(duration_ms, lambda: (on_done(), False)[1])


def load_pins():
    ensure_dirs()
    if os.path.isfile(PINS_FILE):
        try:
            with open(PINS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return [str(x) for x in data if isinstance(x, str) and x]
        except (OSError, json.JSONDecodeError):
            pass

    _ensure_glib_gio()
    pins = []
    for desktop_id in DEFAULT_PINS:
        try:
            if DesktopAppInfo.new(desktop_id) is not None:
                pins.append(desktop_id)
        except Exception:
            pass
    save_pins(pins, notify_dock=False)
    return pins


def save_pins(pins, notify_dock=True):
    ensure_dirs()
    deduped = []
    for item in pins:
        if item and item not in deduped:
            deduped.append(item)
    tmp = PINS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(deduped, fh, indent=2)
    os.replace(tmp, PINS_FILE)
    if notify_dock:
        signal_dock_reload()
    return deduped


def toggle_pin(desktop_id):
    if not desktop_id:
        return False
    pins = load_pins()
    if desktop_id in pins:
        pins = [p for p in pins if p != desktop_id]
        save_pins(pins)
        return False
    pins.append(desktop_id)
    save_pins(pins)
    return True


def _send_unix_cmd(sock_path, cmd, timeout=0.8):
    if not os.path.exists(sock_path):
        return False
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(sock_path)
        sock.sendall((cmd.strip() + "\n").encode("utf-8"))
        resp = sock.recv(256).decode("utf-8", errors="ignore").strip()
        return resp.startswith("ok")
    except OSError:
        return False
    finally:
        try:
            sock.close()
        except OSError:
            pass


def _is_pid_file_alive(pid_file, sock_path):
    if not os.path.isfile(pid_file) or not os.path.exists(sock_path):
        return False
    try:
        with open(pid_file, "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
        if pid <= 1:
            return False
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def is_daemon_running():
    """Return True if the unified ronan-daemon process and control socket are live."""
    return _is_pid_file_alive(DAEMON_PID_FILE, DAEMON_SOCK_PATH)


def is_popups_running():
    """Return True if the dedicated ronan-popups process and control socket are live."""
    return _is_pid_file_alive(POPUPS_PID_FILE, POPUPS_SOCK_PATH)


def send_daemon_cmd(cmd, timeout=0.8):
    """Send a control command to ronan-daemon over its Unix socket; return True if handled."""
    return _send_unix_cmd(DAEMON_SOCK_PATH, cmd, timeout=timeout)


def send_popup_cmd(cmd, timeout=0.8):
    """Send a control command to ronan-popups over its Unix socket; return True if handled."""
    return _send_unix_cmd(POPUPS_SOCK_PATH, cmd, timeout=timeout)


def signal_dock_reload():
    if send_daemon_cmd("dock-reload-pins"):
        return
    pid_file = os.path.join(RUNTIME_DIR, "dock.pid")
    if not os.path.isfile(pid_file):
        return
    try:
        with open(pid_file, "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
        os.kill(pid, signal.SIGUSR1)
    except (OSError, ValueError):
        pass


def load_wallpaper_dirs():
    ensure_dirs()
    defaults = [
        os.path.expanduser("~/Pictures/Wallpapers"),
        os.path.expanduser("~/Pictures"),
        "/usr/share/backgrounds",
        "/usr/share/wallpapers",
    ]
    if os.path.isfile(WALLPAPER_DIRS_FILE):
        try:
            with open(WALLPAPER_DIRS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                custom = [str(p) for p in data if isinstance(p, str) and os.path.isdir(p)]
                merged = []
                for p in custom + defaults:
                    if p not in merged and os.path.isdir(p):
                        merged.append(p)
                return merged
        except (OSError, json.JSONDecodeError):
            pass
    return [p for p in defaults if os.path.isdir(p)]


def add_wallpaper_dir(path):
    if not path or not os.path.isdir(path):
        return load_wallpaper_dirs()
    ensure_dirs()
    real = os.path.realpath(path)
    existing = []
    if os.path.isfile(WALLPAPER_DIRS_FILE):
        try:
            with open(WALLPAPER_DIRS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                existing = [str(p) for p in data if isinstance(p, str) and os.path.isdir(p)]
        except (OSError, json.JSONDecodeError):
            pass
    updated = [real] + [p for p in existing if os.path.realpath(p) != real]
    tmp = WALLPAPER_DIRS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(updated, fh, indent=2)
    os.replace(tmp, WALLPAPER_DIRS_FILE)
    return load_wallpaper_dirs()


def get_current_wallpaper():
    if os.path.isfile(WALLPAPER_FILE):
        try:
            with open(WALLPAPER_FILE, "r", encoding="utf-8") as fh:
                path = fh.read().strip()
            if path and os.path.isfile(path):
                return path
        except OSError:
            pass
    user_wp = os.path.expanduser("~/Pictures/wallpaper.png")
    if os.path.isfile(user_wp):
        return user_wp
    if os.path.isfile(DEFAULT_WALLPAPER):
        return DEFAULT_WALLPAPER
    return ""


VIDEO_EXTS = (".mp4", ".webm", ".mkv", ".mov")


def _kill_proc_pids(name):
    out = run_output("pgrep", "-u", str(os.getuid()), "-x", name)
    for line in out.splitlines():
        try:
            os.kill(int(line.strip()), signal.SIGTERM)
        except (OSError, ValueError):
            pass


def _stop_video_wallpaper(clear_state=True):
    """Terminate running mpvpaper instances and optionally clear video wallpaper pointer."""
    pid_file = os.path.join(RUNTIME_DIR, "mpvpaper.pid")
    if os.path.isfile(pid_file):
        try:
            with open(pid_file, "r", encoding="utf-8") as fh:
                pid = int(fh.read().strip())
            os.kill(pid, signal.SIGTERM)
        except (OSError, ValueError):
            pass
        try:
            os.remove(pid_file)
        except OSError:
            pass
    _kill_proc_pids("mpvpaper")
    if clear_state and os.path.isfile(VIDEO_WALLPAPER_FILE):
        try:
            os.remove(VIDEO_WALLPAPER_FILE)
        except OSError:
            pass


def apply_video_wallpaper(video_path, poster_path=None, auto_pause=True):
    """Start mpvpaper with VA-API + auto-pause for a video wallpaper and retire swaybg."""
    video_path = os.path.expanduser(video_path or "")
    if not video_path or not os.path.isfile(video_path) or not shutil.which("mpvpaper"):
        return False
    ensure_dirs()
    if poster_path:
        poster_exp = os.path.expanduser(poster_path)
        if os.path.isfile(poster_exp):
            with open(WALLPAPER_FILE, "w", encoding="utf-8") as fh:
                fh.write(poster_exp + "\n")
    with open(VIDEO_WALLPAPER_FILE, "w", encoding="utf-8") as fh:
        fh.write(video_path + "\n")

    old_mpv_pids = []
    for line in run_output("pgrep", "-u", str(os.getuid()), "-x", "mpvpaper").splitlines():
        try:
            old_mpv_pids.append(int(line.strip()))
        except ValueError:
            pass

    mpv_opts = "no-audio loop-file=inf hwdec=vaapi profile=fast panscan=1.0"
    cmd = ["mpvpaper"]
    if auto_pause:
        cmd.append("-p")
    cmd.extend(["-o", mpv_opts, "*", video_path])

    log_path = os.path.join(RUNTIME_DIR, "mpvpaper.log")
    try:
        log_fh = open(log_path, "a", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            start_new_session=True,
            stdout=log_fh,
            stderr=log_fh,
        )
        with open(os.path.join(RUNTIME_DIR, "mpvpaper.pid"), "w", encoding="utf-8") as pf:
            pf.write(str(proc.pid))
    except OSError:
        return False

    time.sleep(0.35)
    for pid in old_mpv_pids:
        if pid != proc.pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
    _kill_proc_pids("swaybg")
    return True


def _fast_wp_proxy(path, target_w=1920, target_h=1200):
    """Return a fast 1920x1200 cached proxy for huge (e.g. 8K) wallpapers so GPU transitions start in <20ms."""
    if not path or not os.path.isfile(path):
        return path
    try:
        rp = os.path.realpath(path)
        st = os.stat(rp)
        # Small files (<1.5MB) already decode fast directly
        if st.st_size < 1_500_000:
            return rp
        import hashlib
        key = hashlib.sha1(f"{rp}:{st.st_mtime_ns}:{st.st_size}:{target_w}x{target_h}".encode("utf-8")).hexdigest()[:16]
        cache_dir = os.path.join(CACHE_DIR, "wp-fast")
        proxy = os.path.join(cache_dir, f"{key}.jpg")
        if os.path.isfile(proxy) and os.path.getsize(proxy) > 4096:
            return proxy
        os.makedirs(cache_dir, exist_ok=True)
        magick = shutil.which("magick")
        if magick:
            tmp = proxy + ".tmp.jpg"
            subprocess.Popen(
                [
                    "/bin/sh", "-c",
                    'magick "$1" -resize "${3}x${4}^" -gravity center -extent "${3}x${4}" -quality 93 "$2" && mv -f "$2" "$5"',
                    "wp-proxy", rp, tmp, str(target_w), str(target_h), proxy,
                ],
                start_new_session=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    except OSError:
        pass
    return path


def apply_wallpaper(path, accent=None, animate=True):
    """Switch swaybg wallpaper with GPU-accelerated Quickshell transition (fallback: Cairo / direct swaybg)."""
    if not path or not os.path.isfile(path):
        return False
    if path.lower().endswith(VIDEO_EXTS):
        return apply_video_wallpaper(path)
    ensure_dirs()
    old_path = get_current_wallpaper()
    had_video = os.path.isfile(VIDEO_WALLPAPER_FILE) or bool(run_output("pgrep", "-u", str(os.getuid()), "-x", "mpvpaper").strip())
    if os.path.isfile(VIDEO_WALLPAPER_FILE):
        try:
            os.remove(VIDEO_WALLPAPER_FILE)
        except OSError:
            pass
    with open(WALLPAPER_FILE, "w", encoding="utf-8") as fh:
        fh.write(path + "\n")

    # Prefer zero-latency GPU ShaderEffect transition inside the running Quickshell host
    qs_host = os.path.join(CONFIG_DIR, "quickshell")
    qs_bin = shutil.which("qs") or "/usr/bin/qs"
    if (
        animate
        and not had_video
        and old_path
        and os.path.isfile(old_path)
        and os.path.realpath(old_path) != os.path.realpath(path)
        and os.path.isfile(os.path.join(qs_host, "wp-transition", "Module.qml"))
        and os.path.exists(qs_bin)
    ):
        try:
            old_disp = _fast_wp_proxy(old_path)
            new_disp = _fast_wp_proxy(path)
            res = subprocess.run(
                [
                    qs_bin, "-p", qs_host, "ipc", "call", "wp-transition", "play",
                    old_disp, new_disp, path, "auto", accent or "#3898ff", "560",
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=1.5,
            )
            if res.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            pass

    transition_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wallpaper-transition.py")
    if (
        animate
        and not had_video
        and old_path
        and os.path.isfile(old_path)
        and os.path.realpath(old_path) != os.path.realpath(path)
        and os.path.isfile(transition_script)
        and (_ensure_gtk() or True)
        and GtkLayerShell.is_supported()
    ):
        try:
            log_path = os.path.join(RUNTIME_DIR, "wp-transition.log")
            log_fh = open(log_path, "a", encoding="utf-8")
            subprocess.Popen(
                [
                    "/usr/bin/python3",
                    transition_script,
                    old_path,
                    path,
                    "--effect",
                    "auto",
                    "--accent",
                    accent or "#3898ff",
                ],
                start_new_session=True,
                stdout=log_fh,
                stderr=log_fh,
            )
            return True
        except OSError:
            pass

    old_pids = []
    pgrep_out = run_output("pgrep", "-u", str(os.getuid()), "-x", "swaybg")
    for line in pgrep_out.splitlines():
        try:
            old_pids.append(int(line.strip()))
        except ValueError:
            pass

    log_path = os.path.join(RUNTIME_DIR, "swaybg.log")
    try:
        log_fh = open(log_path, "a", encoding="utf-8")
        proc = subprocess.Popen(
            ["swaybg", "-i", path, "-m", "fill"],
            start_new_session=True,
            stdout=log_fh,
            stderr=log_fh,
        )
        with open(os.path.join(RUNTIME_DIR, "swaybg.pid"), "w", encoding="utf-8") as pf:
            pf.write(str(proc.pid))
    except OSError:
        return False

    time.sleep(0.25)
    for pid in old_pids:
        if pid != proc.pid:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
    _stop_video_wallpaper(clear_state=True)
    return True


def load_menu():
    """Read-only merge of Plasma + XDG menus preserving Pentoo/Blue Team/BlackArch trees."""
    _ensure_glib_gio()
    gi.require_version("GMenu", "3.0")
    from gi.repository import GMenu

    config_home = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
    config_dirs = os.environ.get("XDG_CONFIG_DIRS", "/etc/xdg").split(":")
    base = next(
        (
            os.path.join(p, "menus", "plasma-applications.menu")
            for p in [config_home] + config_dirs
            if os.path.isfile(os.path.join(p, "menus", "plasma-applications.menu"))
        ),
        None,
    )
    if not base:
        base = next(
            (
                os.path.join(p, "menus", "applications.menu")
                for p in [config_home] + config_dirs
                if os.path.isfile(os.path.join(p, "menus", "applications.menu"))
            ),
            None,
        )
    if not base:
        raise RuntimeError("No applications menu found in XDG config directories")

    merged = {}
    for root in reversed([config_home] + config_dirs):
        for path in sorted(glob.glob(os.path.join(root, "menus", "applications-merged", "*.menu"))):
            merged[os.path.basename(path)] = path
    user_menu = os.path.join(config_home, "menus", "applications-kmenuedit.menu")
    paths = [base] + ([user_menu] if os.path.isfile(user_menu) else []) + list(merged.values())
    xml = (
        "<Menu><Name>Applications</Name><DefaultAppDirs/><DefaultDirectoryDirs/>"
        + "".join("<MergeFile>" + escape(p) + "</MergeFile>" for p in paths)
        + "</Menu>"
    )
    ensure_dirs()
    merged_path = os.path.join(CACHE_DIR, "merged-applications.menu")
    existing = ""
    if os.path.isfile(merged_path):
        try:
            with open(merged_path, "r", encoding="utf-8") as fh:
                existing = fh.read()
        except OSError:
            pass
    if existing != xml:
        tmp_path = f"{merged_path}.tmp.{os.getpid()}"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(xml)
        os.replace(tmp_path, merged_path)
    tree = GMenu.Tree.new_for_path(merged_path, GMenu.TreeFlags.NONE)
    tree.load_sync()
    return tree


def iter_children(directory):
    _ensure_glib_gio()
    gi.require_version("GMenu", "3.0")
    from gi.repository import GMenu

    iterator = directory.iter()
    while True:
        kind = iterator.next()
        if kind == GMenu.TreeItemType.INVALID:
            break
        if kind == GMenu.TreeItemType.DIRECTORY:
            yield (True, iterator.get_directory())
        elif kind == GMenu.TreeItemType.ENTRY:
            yield (False, iterator.get_entry().get_app_info())
        elif kind == GMenu.TreeItemType.ALIAS:
            alias = iterator.get_alias()
            aliased_type = alias.get_aliased_item_type()
            if aliased_type == GMenu.TreeItemType.DIRECTORY:
                yield (True, alias.get_aliased_directory())
            elif aliased_type == GMenu.TreeItemType.ENTRY:
                yield (False, alias.get_aliased_entry().get_app_info())


def load_grid_folders():
    """Load custom app-grid folders: list of {'id': str, 'name': str, 'apps': [desktop_id, ...]}."""
    ensure_dirs()
    if os.path.isfile(GRID_FOLDERS_FILE):
        try:
            with open(GRID_FOLDERS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                cleaned = []
                for item in data:
                    if isinstance(item, dict) and item.get("name"):
                        cleaned.append(
                            {
                                "id": str(item.get("id") or item["name"]),
                                "name": str(item["name"]),
                                "apps": [str(a) for a in item.get("apps", []) if isinstance(a, str)],
                            }
                        )
                return cleaned
        except (OSError, json.JSONDecodeError):
            pass
    return []


def save_grid_folders(folders):
    ensure_dirs()
    tmp = GRID_FOLDERS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(folders, fh, indent=2)
    os.replace(tmp, GRID_FOLDERS_FILE)
    return folders


def distro_badge(name, image=""):
    """Return (nerd_font_icon, catppuccin_hex) for a distrobox container/image."""
    hay = f"{name} {image}".lower()
    if "ubuntu" in hay:
        return ("", "#fe8019")
    if "blueteam" in hay or "fedora" in hay:
        return ("", "#83a598")
    if "alma" in hay:
        return ("󰌾", "#d4af37")
    if "chimera" in hay:
        return ("", "#fabd2f")
    if "pentoo" in hay or "gentoo" in hay:
        return ("", "#fe8019")
    if "kali" in hay:
        return ("", "#83a598")
    if "debian" in hay or "osint" in hay:
        return ("", "#fb4934")
    if "alpine" in hay:
        return ("", "#8ec07c")
    if "almalinux" in hay or "alma linux" in hay or "alma" in hay:
        return ("", "#b8bb26")
    if "arch" in hay:
        return ("󰣇", "#8ec07c")
    if "suse" in hay:
        return ("", "#b8bb26")
    if "void" in hay:
        return ("", "#b8bb26")
    if "nix" in hay:
        return ("", "#d79921")
    return ("󰆧", "#ebdbb2")


def list_distroboxes():
    """Parse `distrobox list` (rootless + rootful non-kali) into [{'name', 'status', 'up', 'image', 'icon', 'color', 'root'}]."""
    if not shutil.which("distrobox"):
        return []
    items = []
    seen = set()
    cmds = [
        (["distrobox", "list", "--no-color"], False),
        (["distrobox", "list", "--root", "--no-color"], True),
    ]
    for argv, is_root in cmds:
        out = run_output(*argv, timeout=4.0)
        for line in out.splitlines():
            if "|" not in line:
                continue
            parts = [p.strip() for p in line.split("|")]
            if len(parts) < 4 or parts[0].upper() == "ID" or parts[1].upper() == "NAME":
                continue
            name, status, image = parts[1], parts[2], parts[3]
            if not name or name in seen:
                continue
            if is_root and name.lower() == "kali":
                continue
            seen.add(name)
            icon, color = distro_badge(name, image)
            items.append(
                {
                    "name": name,
                    "status": status,
                    "up": status.lower().startswith("up"),
                    "image": image,
                    "icon": icon,
                    "color": color,
                    "root": is_root,
                }
            )
    return items


class AppCatalog:
    """Lookup map between Niri app_id strings and installed DesktopAppInfo entries."""

    def __init__(self):
        self.by_id = {}
        self.by_key = {}
        self.reload()

    @staticmethod
    def _app_keys(app, desktop_id):
        keys = {
            desktop_id.lower(),
            desktop_id.removesuffix(".desktop").lower(),
        }
        if hasattr(app, "get_startup_wm_class"):
            wm = app.get_startup_wm_class()
            if wm:
                keys.add(wm.lower())
        exe = app.get_executable()
        if exe:
            keys.add(os.path.basename(exe).lower())
        return keys

    def reload(self):
        _ensure_glib_gio()
        self.by_id.clear()
        self.by_key.clear()
        apps = sorted(
            Gio.AppInfo.get_all(),
            key=lambda a: (not a.should_show(), (a.get_id() or "").lower()),
        )
        for app in apps:
            desktop_id = app.get_id()
            if not desktop_id:
                continue
            self.by_id[desktop_id] = app
            for k in self._app_keys(app, desktop_id):
                self.by_key.setdefault(k, app)

    def resolve_desktop_id(self, desktop_id):
        _ensure_glib_gio()
        if desktop_id in self.by_id:
            return self.by_id[desktop_id]
        try:
            app = DesktopAppInfo.new(desktop_id)
            if app is not None:
                self.by_id[desktop_id] = app
                return app
        except Exception:
            pass
        return None

    def match_app_id(self, app_id, preferred_ids=()):
        if not app_id:
            return None
        low = app_id.lower()
        candidates = [low, f"{low}.desktop"]
        if "." in low:
            candidates.append(low.rsplit(".", 1)[-1])

        for did in preferred_ids:
            app = self.resolve_desktop_id(did)
            if app is None:
                continue
            keys = self._app_keys(app, did)
            if any(c in keys for c in candidates):
                return app

        for c in candidates:
            if c in self.by_key:
                return self.by_key[c]
        return None


_ICON_PIXBUF_CACHE = {}
_ICON_THEME_HOOKED = False


def clear_icon_cache():
    """Drop cached GdkPixbuf menu/launcher icons (e.g. on icon theme reload)."""
    _ICON_PIXBUF_CACHE.clear()


def _ensure_icon_theme_hook():
    global _ICON_THEME_HOOKED
    _ensure_gtk()
    theme = Gtk.IconTheme.get_default()
    if theme is not None and not _ICON_THEME_HOOKED:
        theme.connect("changed", lambda *_: clear_icon_cache())
        _ICON_THEME_HOOKED = True
    return theme


def get_cached_gicon_pixbuf(gicon, size=16):
    """Resolve and cache rasterized GdkPixbuf for a Gio.Icon at `size`."""
    _ensure_gtk()
    if gicon is None:
        gicon = Gio.ThemedIcon.new("application-x-executable")
    try:
        gkey = gicon.to_string()
    except Exception:
        gkey = None
    if not gkey:
        gkey = repr(gicon)
    cache_key = (gkey, int(size))
    if cache_key in _ICON_PIXBUF_CACHE:
        return _ICON_PIXBUF_CACHE[cache_key]

    theme = _ensure_icon_theme_hook()
    pix = None
    if theme is not None:
        try:
            info = theme.lookup_by_gicon(gicon, size, Gtk.IconLookupFlags.FORCE_SIZE)
            if info is not None:
                pix = info.load_icon()
        except GLib.Error:
            pix = None
    if pix is None and isinstance(gicon, Gio.FileIcon):
        try:
            fpath = gicon.get_file().get_path()
            if fpath and os.path.isfile(fpath):
                pix = GdkPixbuf.Pixbuf.new_from_file_at_scale(fpath, size, size, True)
        except GLib.Error:
            pix = None
    if pix is None and gkey != "application-x-executable":
        fallback = Gio.ThemedIcon.new("application-x-executable")
        if theme is not None:
            try:
                info = theme.lookup_by_gicon(fallback, size, Gtk.IconLookupFlags.FORCE_SIZE)
                if info is not None:
                    pix = info.load_icon()
            except GLib.Error:
                pix = None
    if pix is not None:
        if pix.get_width() > size or pix.get_height() > size:
            try:
                sc = min(size / pix.get_width(), size / pix.get_height())
                nw = max(1, int(round(pix.get_width() * sc)))
                nh = max(1, int(round(pix.get_height() * sc)))
                scaled = pix.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
                if scaled is not None:
                    pix = scaled
            except Exception:
                pass
        if len(_ICON_PIXBUF_CACHE) > 2000:
            _ICON_PIXBUF_CACHE.clear()
        _ICON_PIXBUF_CACHE[cache_key] = pix
    return pix


def make_cached_gicon_image(gicon, size=16):
    """Build a Gtk.Image backed by cached GdkPixbuf when available, else Gtk.Image.new_from_gicon."""
    _ensure_gtk()
    pix = get_cached_gicon_pixbuf(gicon, size=size)
    if pix is not None:
        return Gtk.Image.new_from_pixbuf(pix)
    img = Gtk.Image.new_from_gicon(
        gicon or Gio.ThemedIcon.new("application-x-executable"),
        Gtk.IconSize.MENU,
    )
    img.set_pixel_size(size)
    return img


def make_app_icon(app_info=None, fallback_name=None, size=30):
    """Build a scalable GIcon/IconName Gtk.Image for DesktopAppInfo or app_id (supports dock zoom)."""
    _ensure_gtk()
    theme = Gtk.IconTheme.get_default()
    if app_info is not None:
        gicon = app_info.get_icon()
        if gicon is not None:
            img = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DIALOG)
            img.set_pixel_size(size)
            return img
    if fallback_name:
        for candidate in (
            fallback_name,
            fallback_name.lower(),
            fallback_name.rsplit(".", 1)[-1].lower(),
        ):
            if theme is not None and theme.has_icon(candidate):
                img = Gtk.Image.new_from_icon_name(candidate, Gtk.IconSize.DIALOG)
                img.set_pixel_size(size)
                return img
    img = Gtk.Image.new_from_icon_name("application-x-executable", Gtk.IconSize.DIALOG)
    img.set_pixel_size(size)
    return img


def _build_marquee_label():
    global _MARQUEE_CLS
    if _MARQUEE_CLS is not None:
        return _MARQUEE_CLS
    _ensure_gtk()

    class MarqueeLabel(Gtk.DrawingArea):
        """Single-line themed label that scrolls horizontally when text exceeds available width."""

        def __init__(
            self,
            text="",
            style_class=None,
            xalign=0.0,
            speed_px_s=34.0,
            gap_px=44,
            pause_ms=1400,
            fade_px=12,
        ):
            super().__init__()
            self._text = text or ""
            self._xalign = float(xalign)
            self._speed_px_s = float(speed_px_s)
            self._gap_px = float(gap_px)
            self._pause_us = int(pause_ms) * 1000
            self._fade_px = float(fade_px)
            self._offset = 0.0
            self._last_tick_us = 0
            self._pause_until_us = GLib.get_monotonic_time() + self._pause_us
            self._timer_id = 0
            self._paused = False
            self._text_w = 0
            self._text_h = 0
            self._dirty_measure = True
            self._cached_layout = None

            self.set_hexpand(True)
            self.set_valign(Gtk.Align.CENTER)
            if self._text:
                self.set_tooltip_text(self._text)
            if style_class:
                classes = style_class if isinstance(style_class, (list, tuple)) else (style_class,)
                ctx = self.get_style_context()
                for cls in classes:
                    ctx.add_class(cls)

            self.connect("draw", self._on_draw)
            self.connect("size-allocate", self._on_size_alloc)
            self.connect("style-updated", self._on_style_updated)
            self.connect("map", lambda *_: self._sync_timer())
            self.connect("unmap", lambda *_: self._stop_timer())
            self.connect("destroy", lambda *_: self._stop_timer())

        def do_get_preferred_width(self):
            # Never force parent containers wider than their fixed layout width.
            return 0, 1

        def do_get_preferred_height(self):
            layout = self._get_layout(sample=self._text or "Ag")
            _w, h = layout.get_pixel_size()
            line_h = max(14, h + 2)
            return line_h, line_h

        def _get_layout(self, sample=None):
            if sample is not None:
                layout = self.create_pango_layout(sample)
            else:
                if self._cached_layout is not None:
                    return self._cached_layout
                layout = self.create_pango_layout(self._text)
                self._cached_layout = layout
            ctx = self.get_style_context()
            font_desc = ctx.get_property("font", ctx.get_state())
            if font_desc is not None:
                layout.set_font_description(font_desc)
            layout.set_single_paragraph_mode(True)
            return layout

        def _ensure_measured(self):
            if not self._dirty_measure:
                return
            if not self._text:
                self._text_w = 0
                self._text_h = 0
            else:
                layout = self._get_layout()
                self._text_w, self._text_h = layout.get_pixel_size()
            self._dirty_measure = False

        def get_text(self):
            return self._text

        def set_text(self, text):
            new_text = text or ""
            if new_text == self._text:
                return
            self._text = new_text
            self._offset = 0.0
            self._last_tick_us = 0
            self._pause_until_us = GLib.get_monotonic_time() + self._pause_us
            self._dirty_measure = True
            self._cached_layout = None
            self.set_tooltip_text(new_text or None)
            self.queue_resize()
            self._sync_timer()
            self.queue_draw()

        def set_paused(self, paused):
            p = bool(paused)
            if p == self._paused:
                return
            self._paused = p
            if p:
                self._stop_timer()
            else:
                self._last_tick_us = 0
                self._sync_timer()

        def _on_style_updated(self, *_args):
            self._dirty_measure = True
            self._cached_layout = None
            self.queue_resize()

        def _on_size_alloc(self, *_args):
            self._sync_timer()

        def _stop_timer(self):
            if self._timer_id:
                GLib.source_remove(self._timer_id)
                self._timer_id = 0

        def _sync_timer(self):
            alloc_w = self.get_allocated_width()
            self._ensure_measured()
            should_run = bool(
                not self._paused and self.get_mapped() and self._text and alloc_w > 4 and self._text_w > alloc_w
            )
            if should_run and not self._timer_id:
                self._last_tick_us = 0
                if self._offset == 0.0:
                    self._pause_until_us = GLib.get_monotonic_time() + self._pause_us
                self._timer_id = GLib.timeout_add(33, self._on_tick)
            elif not should_run:
                if not self._paused:
                    self._offset = 0.0
                self._stop_timer()

        def _on_tick(self):
            if self._paused or not self.get_mapped():
                self._timer_id = 0
                return False
            alloc_w = self.get_allocated_width()
            self._ensure_measured()
            if alloc_w <= 4 or not self._text or self._text_w <= alloc_w:
                self._offset = 0.0
                self._timer_id = 0
                self.queue_draw()
                return False

            now_us = GLib.get_monotonic_time()
            if now_us < self._pause_until_us:
                self._last_tick_us = now_us
                return True
            if self._last_tick_us == 0:
                self._last_tick_us = now_us
                return True

            dt = min(0.1, max(0.0, (now_us - self._last_tick_us) / 1_000_000.0))
            self._last_tick_us = now_us
            period = self._text_w + self._gap_px
            self._offset += self._speed_px_s * dt
            if self._offset >= period:
                self._offset = 0.0
                self._pause_until_us = now_us + self._pause_us
            self.queue_draw()
            return True

        def _on_draw(self, _widget, cr):
            alloc_w = self.get_allocated_width()
            alloc_h = self.get_allocated_height()
            if alloc_w <= 0 or alloc_h <= 0 or not self._text:
                return False

            ctx = self.get_style_context()
            color = ctx.get_color(ctx.get_state())
            layout = self._get_layout()
            PangoCairo.update_layout(cr, layout)
            if self._dirty_measure:
                self._text_w, self._text_h = layout.get_pixel_size()
                self._dirty_measure = False
            tw, th = self._text_w, self._text_h

            y = max(0.0, (alloc_h - th) / 2.0)
            if tw <= alloc_w:
                self._stop_timer()
                self._offset = 0.0
                x = max(0.0, (alloc_w - tw) * self._xalign)
                cr.set_source_rgba(color.red, color.green, color.blue, color.alpha)
                cr.move_to(x, y)
                PangoCairo.show_layout(cr, layout)
                return False

            if not self._paused and self.get_mapped() and not self._timer_id:
                self._sync_timer()

            period = tw + self._gap_px
            x1 = -self._offset
            x2 = x1 + period

            cr.push_group()
            cr.set_source_rgba(color.red, color.green, color.blue, color.alpha)
            cr.move_to(x1, y)
            PangoCairo.show_layout(cr, layout)
            if x2 < alloc_w:
                cr.move_to(x2, y)
                PangoCairo.show_layout(cr, layout)

            fade = min(self._fade_px, alloc_w * 0.14)
            if fade >= 2.0:
                pat = cairo.LinearGradient(0.0, 0.0, float(alloc_w), 0.0)
                if self._offset > 1.0:
                    pat.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 0.0)
                    pat.add_color_stop_rgba(fade / alloc_w, 0.0, 0.0, 0.0, 1.0)
                else:
                    pat.add_color_stop_rgba(0.0, 0.0, 0.0, 0.0, 1.0)
                pat.add_color_stop_rgba(1.0 - (fade / alloc_w), 0.0, 0.0, 0.0, 1.0)
                pat.add_color_stop_rgba(1.0, 0.0, 0.0, 0.0, 0.0)
                cr.set_operator(cairo.OPERATOR_DEST_IN)
                cr.set_source(pat)
                cr.paint()

            cr.pop_group_to_source()
            cr.set_operator(cairo.OPERATOR_OVER)
            cr.paint()
            return False

    _MARQUEE_CLS = MarqueeLabel
    return _MARQUEE_CLS


def __getattr__(name):
    if name in ("gi", "Gio", "GLib", "DesktopAppInfo", "_unix_signal_add"):
        _ensure_glib_gio()
        return globals()[name]
    if name == "GdkPixbuf":
        _ensure_pixbuf()
        return globals()[name]
    if name == "cairo":
        _ensure_cairo()
        return globals()[name]
    if name in ("Gdk", "Gtk", "GtkLayerShell", "Pango", "PangoCairo"):
        _ensure_gtk()
        return globals()[name]
    if name == "MarqueeLabel":
        cls = _build_marquee_label()
        globals()["MarqueeLabel"] = cls
        return cls
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
