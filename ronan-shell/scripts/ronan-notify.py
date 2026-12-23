#!/usr/bin/python3
"""Ronan Shell Notification Daemon: Catppuccin Mocha glass toasts, inline reply, & reliable DND."""
import json
import os
import signal
import subprocess
import sys
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


NOTIF_HISTORY_FILE = os.path.join(ronan_common.RUNTIME_DIR, "notifications.json")
NOTIF_ICON_DIR = os.path.join(ronan_common.RUNTIME_DIR, "notif-icons")
NOTIF_IMAGE_DIR = os.path.join(ronan_common.RUNTIME_DIR, "notif-images")
DND_STATE_FILE = os.path.join(ronan_common.RUNTIME_DIR, "dnd.state")
PID_FILE = os.path.join(ronan_common.RUNTIME_DIR, "notify.pid")
MAX_VISIBLE = 4
DEFAULT_TIMEOUT_MS = 5500
SCREENSHOT_DIRS = (
    os.path.join(os.path.expanduser("~"), "Pictures", "tangkapan layar"),
    os.path.join(os.path.expanduser("~"), "Pictures", "Screenshots"),
)

DBUS_XML = """
<node>
  <interface name="org.freedesktop.Notifications">
    <method name="GetCapabilities">
      <arg type="as" name="capabilities" direction="out"/>
    </method>
    <method name="Notify">
      <arg type="s" name="app_name" direction="in"/>
      <arg type="u" name="replaces_id" direction="in"/>
      <arg type="s" name="app_icon" direction="in"/>
      <arg type="s" name="summary" direction="in"/>
      <arg type="s" name="body" direction="in"/>
      <arg type="as" name="actions" direction="in"/>
      <arg type="a{sv}" name="hints" direction="in"/>
      <arg type="i" name="expire_timeout" direction="in"/>
      <arg type="u" name="id" direction="out"/>
    </method>
    <method name="CloseNotification">
      <arg type="u" name="id" direction="in"/>
    </method>
    <method name="GetServerInformation">
      <arg type="s" name="name" direction="out"/>
      <arg type="s" name="vendor" direction="out"/>
      <arg type="s" name="version" direction="out"/>
      <arg type="s" name="spec_version" direction="out"/>
    </method>
    <signal name="NotificationClosed">
      <arg type="u" name="id"/>
      <arg type="u" name="reason"/>
    </signal>
    <signal name="ActionInvoked">
      <arg type="u" name="id"/>
      <arg type="s" name="action_key"/>
    </signal>
    <signal name="NotificationReplied">
      <arg type="u" name="id"/>
      <arg type="s" name="text"/>
    </signal>
  </interface>
</node>
"""


CSS = b"""
window#ronan-notifications {
  background-color: transparent;
}
.notif-toast {
  background-color: rgba(32, 35, 36, 0.92);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.36);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
  border-radius: 18px;
  padding: 12px 14px;
}
.notif-toast.urgency-critical {
  border-color: rgba(251, 73, 52, 0.78);
  background-color: rgba(34, 22, 34, 0.94);
}
.notif-app-pill {
  background-color: rgba(254, 128, 25, 0.16);
  color: #fe8019;
  border-radius: 99px;
  padding: 1px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: bold;
}
.notif-toast.urgency-critical .notif-app-pill {
  background-color: rgba(251, 73, 52, 0.22);
  color: #fb4934;
}
.notif-time {
  color: #a89984;
  font-size: 10px;
}
.notif-close {
  color: #bdae93;
  background-color: rgba(60, 56, 54, 0.65);
  border: 0;
  border-radius: 99px;
  min-width: 22px;
  min-height: 22px;
  padding: 0;
  font-size: 10.5px;
}
.notif-close:hover {
  background-color: rgba(251, 73, 52, 0.28);
  color: #fb4934;
}
.notif-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  font-weight: bold;
}
.notif-body {
  color: #d5c4a1;
  font-size: 11.5px;
}
.notif-action-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.78);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  padding: 3px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: 600;
}
.notif-action-btn:hover {
  background-color: rgba(254, 128, 25, 0.28);
  border-color: #fe8019;
  color: #fabd2f;
}
entry.notif-reply-entry {
  background-color: rgba(40, 40, 40, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.34);
  border-radius: 99px;
  padding: 4px 11px;
  font-size: 11.5px;
}
entry.notif-reply-entry:focus {
  border-color: #fe8019;
}
.notif-send-btn {
  background-color: #fe8019;
  color: #282828;
  border: 0;
  border-radius: 99px;
  min-width: 28px;
  min-height: 26px;
  padding: 0 9px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
}
.notif-send-btn:hover {
  background-color: #fabd2f;
}
"""


def _hex_to_rgb_tuple(hex_color, fallback=(20, 18, 16)):
    s = str(hex_color or "").strip().lstrip("#")
    if len(s) == 6:
        try:
            return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            pass
    return fallback


def _build_modern_css():
    pal_path = os.path.join(os.path.expanduser("~"), ".cache", "ronan-shell", "wallswitch-palette.json")
    pal = {}
    try:
        with open(pal_path, "r", encoding="utf-8") as fh:
            pal = json.load(fh) or {}
    except (OSError, ValueError):
        pass

    surface = pal.get("surface") or "#141210"
    surface_card = pal.get("surface_container") or "#1d1a16"
    surface_hi = pal.get("surface_container_high") or "#2a251e"
    on_surface = pal.get("on_surface") or "#f5f1e6"
    on_variant = pal.get("on_surface_variant") or "#c4bba8"
    primary = pal.get("primary") or "#f5bf56"
    on_primary = pal.get("on_primary") or "#141210"
    tertiary = pal.get("tertiary") or "#ffe084"
    outline = pal.get("outline") or "#524738"

    sr, sg, sb = _hex_to_rgb_tuple(surface, (20, 18, 16))
    hr, hg, hb = _hex_to_rgb_tuple(surface_hi, (42, 37, 30))
    pr, pg, pb = _hex_to_rgb_tuple(primary, (245, 191, 86))
    orr, org, orb = _hex_to_rgb_tuple(outline, (82, 71, 56))

    return f"""
window#ronan-notifications {{
  background-color: transparent;
}}
.notif-toast {{
  background-color: rgba({sr}, {sg}, {sb}, 0.96);
  color: {on_surface};
  border: 1px solid rgba({pr}, {pg}, {pb}, 0.34);
  box-shadow: inset 0 1px 0 rgba({pr}, {pg}, {pb}, 0.14);
  border-radius: 16px;
  padding: 12px 14px;
}}
.notif-toast.urgency-critical {{
  border-color: rgba(239, 116, 128, 0.78);
  background-color: rgba(34, 18, 20, 0.96);
}}
.notif-app-pill {{
  background-color: rgba({pr}, {pg}, {pb}, 0.16);
  color: {primary};
  border-radius: 99px;
  padding: 2px 9px;
  font-family: "Adwaita Sans", "Noto Sans", sans-serif;
  font-size: 10px;
  font-weight: bold;
}}
.notif-toast.urgency-critical .notif-app-pill {{
  background-color: rgba(239, 116, 128, 0.22);
  color: #ef7480;
}}
.notif-time {{
  color: #8c8270;
  font-family: "JetBrainsMono Nerd Font", monospace;
  font-size: 10px;
}}
.notif-close {{
  color: {on_variant};
  background-color: rgba({hr}, {hg}, {hb}, 0.85);
  border: 1px solid rgba({orr}, {org}, {orb}, 0.38);
  border-radius: 99px;
  min-width: 22px;
  min-height: 22px;
  padding: 0;
  font-size: 10.5px;
}}
.notif-close:hover {{
  background-color: rgba(239, 116, 128, 0.26);
  border-color: rgba(239, 116, 128, 0.65);
  color: #ef7480;
}}
.notif-title {{
  color: {on_surface};
  font-family: "Adwaita Sans", "Noto Sans", sans-serif;
  font-size: 12.5px;
  font-weight: bold;
}}
.notif-body {{
  color: {on_variant};
  font-family: "Adwaita Sans", "Noto Sans", sans-serif;
  font-size: 11.5px;
}}
.notif-action-btn {{
  color: {on_surface};
  background-color: {surface_card};
  border: 1px solid rgba({orr}, {org}, {orb}, 0.45);
  border-radius: 99px;
  padding: 3px 10px;
  font-family: "Adwaita Sans", "Noto Sans", sans-serif;
  font-size: 10.5px;
  font-weight: 600;
}}
.notif-action-btn:hover {{
  background-color: rgba({pr}, {pg}, {pb}, 0.22);
  border-color: {primary};
  color: {tertiary};
}}
entry.notif-reply-entry {{
  background-color: {surface_hi};
  color: {on_surface};
  border: 1px solid rgba({pr}, {pg}, {pb}, 0.34);
  border-radius: 99px;
  padding: 4px 11px;
  font-size: 11.5px;
}}
entry.notif-reply-entry:focus {{
  border-color: {primary};
}}
.notif-send-btn {{
  background-color: {primary};
  color: {on_primary};
  border: 0;
  border-radius: 99px;
  min-width: 28px;
  min-height: 26px;
  padding: 0 9px;
  font-family: "Adwaita Sans", "Noto Sans", sans-serif;
  font-size: 12px;
  font-weight: bold;
}}
.notif-send-btn:hover {{
  background-color: {tertiary};
}}
""".encode("utf-8")


def _is_dnd():
    if os.path.isfile(DND_STATE_FILE):
        try:
            with open(DND_STATE_FILE, "r", encoding="utf-8") as fh:
                return fh.read().strip() == "1"
        except OSError:
            pass
    return False


def _load_history():
    if not os.path.isfile(NOTIF_HISTORY_FILE):
        return []
    try:
        with open(NOTIF_HISTORY_FILE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _save_history(items):
    ronan_common.ensure_dirs()
    tmp = NOTIF_HISTORY_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(items[:30], fh, indent=2)
    os.replace(tmp, NOTIF_HISTORY_FILE)


def _decode_image_data(variant):
    """Convert freedesktop image-data (iiibiiay) GVariant into a rounded GdkPixbuf."""
    try:
        unpacked = variant.unpack()
        if not isinstance(unpacked, (tuple, list)) or len(unpacked) < 7:
            return None
        w, h, rowstride, has_alpha, bps, _channels, raw_bytes = unpacked[:7]
        if w <= 0 or h <= 0 or not raw_bytes:
            return None
        data = bytes(raw_bytes)
        pix = GdkPixbuf.Pixbuf.new_from_data(
            data,
            GdkPixbuf.Colorspace.RGB,
            bool(has_alpha),
            int(bps),
            int(w),
            int(h),
            int(rowstride),
        )
        return pix
    except Exception:
        return None


def _round_pixbuf(pix, size=42, radius=10):
    if pix is None:
        return None
    try:
        import cairo

        scaled = pix.scale_simple(size, size, GdkPixbuf.InterpType.BILINEAR)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        cr = cairo.Context(surf)
        cr.new_sub_path()
        cr.arc(size - radius, radius, radius, -1.5708, 0)
        cr.arc(size - radius, size - radius, radius, 0, 1.5708)
        cr.arc(radius, size - radius, radius, 1.5708, 3.1416)
        cr.arc(radius, radius, radius, 3.1416, 4.7124)
        cr.close_path()
        cr.clip()
        Gdk.cairo_set_source_pixbuf(cr, scaled, 0, 0)
        cr.paint()
        return Gdk.pixbuf_get_from_surface(surf, 0, 0, size, size)
    except Exception:
        return pix


def _resolve_notif_pixbuf(app_icon, hints, size=42):
    for key in ("image-data", "image_data", "icon_data"):
        if key in hints:
            pix = _decode_image_data(hints[key])
            if pix is not None:
                return _round_pixbuf(pix, size=size, radius=10)
    for key in ("image-path", "image_path"):
        if key in hints:
            path = str(hints[key])
            if path.startswith("file://"):
                path = path[7:]
            if os.path.isfile(path):
                try:
                    return _round_pixbuf(GdkPixbuf.Pixbuf.new_from_file(path), size=size, radius=10)
                except GLib.Error:
                    pass
    if app_icon:
        if app_icon.startswith("file://"):
            app_icon = app_icon[7:]
        if os.path.isfile(app_icon):
            try:
                return _round_pixbuf(GdkPixbuf.Pixbuf.new_from_file(app_icon), size=size, radius=10)
            except GLib.Error:
                pass
        theme = Gtk.IconTheme.get_default()
        if theme is not None and theme.has_icon(app_icon):
            try:
                return _round_pixbuf(
                    theme.load_icon(app_icon, size, Gtk.IconLookupFlags.FORCE_SIZE),
                    size=size,
                    radius=10,
                )
            except GLib.Error:
                pass
    return None


def _save_pixbuf_png(pix, folder, nid, max_width=None):
    if pix is None:
        return ""
    try:
        os.makedirs(folder, exist_ok=True)
        out = pix
        if max_width and pix.get_width() > max_width:
            h = max(1, int(round(pix.get_height() * max_width / pix.get_width())))
            out = pix.scale_simple(max_width, h, GdkPixbuf.InterpType.BILINEAR)
        path = os.path.join(folder, f"{int(nid)}.png")
        out.savev(path, "png", [], [])
        return path
    except Exception:
        return ""


def _hint_string(hints, keys):
    for key in keys:
        if key in hints:
            try:
                val = hints[key].unpack()
            except Exception:
                val = hints[key]
            if isinstance(val, str) and val:
                return val
    return ""


def _icon_from_desktop_entry(entry):
    base = entry[:-8] if entry.endswith(".desktop") else entry
    dirs = (
        os.path.join(os.path.expanduser("~"), ".local/share/applications"),
        "/usr/share/applications",
        "/var/lib/flatpak/exports/share/applications",
        os.path.join(os.path.expanduser("~"), ".local/share/flatpak/exports/share/applications"),
    )
    for folder in dirs:
        path = os.path.join(folder, base + ".desktop")
        if not os.path.isfile(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                for line in fh:
                    if line.startswith("Icon="):
                        return line.split("=", 1)[1].strip()
        except OSError:
            pass
    return ""


def _resolve_app_icon_path(nid, app_name, app_icon, hints):
    theme = Gtk.IconTheme.get_default()

    def load_icon(name, size=48):
        if not name:
            return None
        name = str(name)
        if name.startswith("file://"):
            name = name[7:]
        if os.path.isfile(name):
            try:
                return GdkPixbuf.Pixbuf.new_from_file_at_size(name, size, size)
            except GLib.Error:
                return None
        if theme is not None and theme.has_icon(name):
            try:
                return theme.load_icon(name, size, Gtk.IconLookupFlags.FORCE_SIZE)
            except GLib.Error:
                return None
        return None

    pix = None
    descriptor = _hint_string(hints, ("desktop-entry", "desktop_entry"))
    if app_icon:
        pix = load_icon(app_icon)
    if pix is None and descriptor:
        pix = load_icon(_icon_from_desktop_entry(descriptor)) or load_icon(descriptor)
    if pix is None:
        app = (app_name or "").strip().lower()
        aliases = {
            "code": ["vscode", "code", "com.visualstudio.code"],
            "visual studio code": ["vscode", "code"],
            "firefox": ["firefox", "org.mozilla.firefox"],
            "google chrome": ["google-chrome", "chrome"],
            "chromium": ["chromium", "chromium-browser"],
            "whatsapp": ["whatsapp", "whatsapp-desktop"],
            "telegram": ["telegram", "telegram-desktop", "org.telegram.desktop"],
            "discord": ["discord"],
            "spotify": ["spotify", "com.spotify.Client"],
            "niri": ["niri", "video-display", "preferences-desktop-display"],
            "slack": ["slack"],
        }
        candidates = [app, app.replace(" ", "-"), app.replace(" ", "")]
        candidates += aliases.get(app, [])
        for cand in candidates:
            if not cand:
                continue
            pix = load_icon(cand)
            if pix is not None:
                break
    if pix is None:
        pix = load_icon("application-default-icon") or load_icon("dialog-information")
    return _save_pixbuf_png(pix, NOTIF_ICON_DIR, nid, max_width=64)


def _decode_notif_image_hint(hints):
    for key in ("image-data", "image_data", "icon_data"):
        if key in hints:
            pix = _decode_image_data(hints[key])
            if pix is not None and pix.get_width() >= 64 and pix.get_height() >= 32:
                return pix
    for key in ("image-path", "image_path"):
        if key in hints:
            path = str(hints[key].unpack()) if hasattr(hints[key], "unpack") else str(hints[key])
            if path.startswith("file://"):
                path = path[7:]
            if os.path.isfile(path):
                try:
                    pix = GdkPixbuf.Pixbuf.new_from_file(path)
                    if pix.get_width() >= 64 and pix.get_height() >= 32:
                        return pix
                except GLib.Error:
                    pass
    return None


def _latest_screenshot(ref_ts=None):
    best = ""
    best_m = 0.0
    for folder in SCREENSHOT_DIRS:
        if not os.path.isdir(folder):
            continue
        try:
            names = os.listdir(folder)
        except OSError:
            continue
        for name in names:
            if not name.lower().endswith((".png", ".jpg", ".jpeg", ".webp")):
                continue
            path = os.path.join(folder, name)
            try:
                mtime = os.path.getmtime(path)
            except OSError:
                continue
            if ref_ts is not None:
                if abs(mtime - ref_ts) <= 5.0 and mtime > best_m:
                    best_m = mtime
                    best = path
            elif mtime > best_m:
                best_m = mtime
                best = path
    if best:
        if ref_ts is not None:
            return best
        if (time.time() - best_m) <= 180:
            return best
    return ""


def _clipboard_image_pixbuf():
    if not subprocess or not os.path.exists("/usr/bin/wl-paste"):
        return None
    try:
        res = subprocess.run(
            ["wl-paste", "--no-newline", "--type", "image/png"],
            capture_output=True,
            timeout=1.2,
        )
        raw = res.stdout
        if not raw:
            return None
        loader = GdkPixbuf.PixbufLoader.new_with_type("png")
        loader.write(raw)
        loader.close()
        return loader.get_pixbuf()
    except Exception:
        return None


def _resolve_notif_image(nid, app_name, summary, body, hints, ref_ts=None):
    pix = _decode_notif_image_hint(hints)
    lower_app = (app_name or "").lower()
    lower_sum = (summary or "").lower()
    lower_body = (body or "").lower()
    looks_screenshot = (
        ("niri" in lower_app and "screenshot" in lower_sum)
        or "screenshot" in lower_sum
        or ("screenshot" in lower_body and "clipboard" in lower_body)
        or ("image" in lower_body and "clipboard" in lower_body)
    )
    if pix is None and looks_screenshot:
        shot = _latest_screenshot(ref_ts)
        if shot:
            try:
                pix = GdkPixbuf.Pixbuf.new_from_file(shot)
            except GLib.Error:
                pix = None
        if pix is None:
            pix = _clipboard_image_pixbuf()
    if pix is None:
        return ""
    return _save_pixbuf_png(pix, NOTIF_IMAGE_DIR, nid, max_width=480)


class NotificationDaemon(Gtk.Window):
    def __init__(self, register_signals=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")

        known_ids = [
            h.get("id")
            for h in _load_history()
            if isinstance(h, dict) and isinstance(h.get("id"), int)
        ]
        self._next_id = max(known_ids + [int(time.time()) % 100000]) + 1
        self._active = {}  # id -> dict
        self._conn = None
        self._node_info = Gio.DBusNodeInfo.new_for_xml(DBUS_XML)
        self._backfill_history_icons()

        self.set_name("ronan-notifications")
        self.set_title("Ronan Shell Notifications")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-notifications")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 42)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 12)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self.stack_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.stack_box.set_size_request(356, -1)
        self.add(self.stack_box)

        self._modern_css_provider = Gtk.CssProvider()
        self._modern_css_provider.load_from_data(_build_modern_css())
        _scr = Gdk.Screen.get_default()
        if _scr is not None:
            Gtk.StyleContext.add_provider_for_screen(
                _scr, self._modern_css_provider, Gtk.STYLE_PROVIDER_PRIORITY_USER
            )

        self._owner_id = Gio.bus_own_name(
            Gio.BusType.SESSION,
            "org.freedesktop.Notifications",
            Gio.BusNameOwnerFlags.REPLACE | Gio.BusNameOwnerFlags.ALLOW_REPLACEMENT,
            self._on_bus_acquired,
            None,
            self._on_name_lost,
        )
        if register_signals:
            ronan_common.unix_signal_add(signal.SIGUSR1, self._on_dnd_signal)

    def _backfill_history_icons(self):
        items = _load_history()
        if not items:
            return
        changed = False
        for entry in items:
            if not isinstance(entry, dict):
                continue
            nid = entry.get("id")
            if nid is None:
                continue
            if not entry.get("icon"):
                icon_path = _resolve_app_icon_path(nid, entry.get("app") or "", "", {})
                if icon_path:
                    entry["icon"] = icon_path
                    changed = True
            if not entry.get("image") and "screenshot" in str(entry.get("summary") or "").lower():
                ref_ts = entry.get("ts") if isinstance(entry.get("ts"), (int, float)) else None
                shot = _latest_screenshot(ref_ts)
                if shot:
                    image_path = _save_pixbuf_png(
                        GdkPixbuf.Pixbuf.new_from_file(shot), NOTIF_IMAGE_DIR, nid, max_width=480
                    )
                    if image_path:
                        entry["image"] = image_path
                        changed = True
            if "hasReply" not in entry:
                entry["hasReply"] = False
                entry["replyKey"] = "inline-reply"
                entry["actions"] = []
                changed = True
        if changed:
            _save_history(items)

    def _on_dnd_signal(self):
        if _is_dnd():
            for nid in list(self._active.keys()):
                self._dismiss_toast(nid, reason=1, emit=False)
        return True

    def _on_bus_acquired(self, conn, _name):
        self._conn = conn
        conn.register_object(
            "/org/freedesktop/Notifications",
            self._node_info.interfaces[0],
            self._handle_method,
            None,
            None,
        )

    def _on_name_lost(self, _conn, _name):
        pass

    def _emit(self, signal_name, variant):
        if self._conn is None:
            return
        try:
            self._conn.emit_signal(
                None,
                "/org/freedesktop/Notifications",
                "org.freedesktop.Notifications",
                signal_name,
                variant,
            )
        except GLib.Error:
            pass

    def _handle_method(self, _conn, _sender, _path, _iface, method_name, params, invocation):
        if method_name == "GetCapabilities":
            caps = ["actions", "body", "body-markup", "icon-static", "persistence", "inline-reply"]
            invocation.return_value(GLib.Variant("(as)", (caps,)))
        elif method_name == "GetServerInformation":
            invocation.return_value(
                GLib.Variant("(ssss)", ("ronan-notify", "Ronan Shell", "1.0", "1.2"))
            )
        elif method_name == "CloseNotification":
            nid = params.unpack()[0]
            self._dismiss_toast(nid, reason=3, emit=True)
            invocation.return_value(None)
        elif method_name == "Notify":
            app_name, replaces_id, app_icon, summary, body, actions, hints_raw, expire_ms = (
                params.get_child_value(i) for i in range(8)
            )
            app_s = app_name.get_string()
            rep_id = replaces_id.get_uint32()
            icon_s = app_icon.get_string()
            sum_s = summary.get_string()
            body_s = body.get_string()
            act_list = list(actions.unpack())
            exp = expire_ms.get_int32()

            hints = {}
            for k in hints_raw.keys():
                hints[k] = hints_raw.lookup_value(k, None)

            nid = rep_id if rep_id > 0 else self._next_id
            if rep_id == 0:
                self._next_id += 1

            self._handle_notify(nid, app_s, icon_s, sum_s, body_s, act_list, hints, exp)
            invocation.return_value(GLib.Variant("(u)", (nid,)))

    def _handle_notify(self, nid, app_name, app_icon, summary, body, actions, hints, expire_ms):
        # Parse actions pairs: [key, label, key, label, ...]
        parsed_actions = []
        has_inline_reply = False
        reply_key = "inline-reply"
        for i in range(0, len(actions) - 1, 2):
            ak, al = actions[i], actions[i + 1]
            if ak == "inline-reply":
                has_inline_reply = True
                reply_key = ak
            elif ak == "reply":
                has_inline_reply = True
                reply_key = ak
            elif ak != "default":
                parsed_actions.append((ak, al))

        icon_path = _resolve_app_icon_path(nid, app_name or "Notification", app_icon, hints)
        image_path = _resolve_notif_image(nid, app_name or "", summary or "", body or "", hints, ref_ts=time.time())

        # Always save enriched metadata to history for Quick Settings Notification Center
        hist = _load_history()
        hist = [h for h in hist if h.get("id") != nid]
        hist.insert(
            0,
            {
                "id": nid,
                "app": app_name or "Notification",
                "summary": summary,
                "body": body,
                "ts": time.time(),
                "icon": icon_path,
                "image": image_path,
                "actions": [{"key": k, "label": l} for k, l in parsed_actions],
                "hasReply": has_inline_reply,
                "replyKey": reply_key,
            },
        )
        _save_history(hist)

        # If Do Not Disturb is active, suppress popup completely!
        if _is_dnd():
            return

        urgency = 1
        if "urgency" in hints:
            try:
                urgency = int(hints["urgency"].unpack())
            except Exception:
                urgency = 1

        pix = _resolve_notif_pixbuf(app_icon, hints, size=42)

        if nid in self._active:
            self._dismiss_toast(nid, reason=0, emit=False)

        card = self._build_toast_card(
            nid,
            app_name or "Notification",
            summary,
            body,
            pix,
            parsed_actions,
            has_inline_reply,
            reply_key,
            urgency,
        )

        # Cap max visible toasts
        while len(self._active) >= MAX_VISIBLE:
            oldest = next(iter(self._active))
            self._dismiss_toast(oldest, reason=1, emit=True)

        timeout_ms = DEFAULT_TIMEOUT_MS if expire_ms <= 0 else max(2000, min(15000, expire_ms))
        if has_inline_reply and expire_ms <= 0:
            timeout_ms = 8000

        timer_id = GLib.timeout_add(timeout_ms, self._on_timeout, nid)
        self._active[nid] = {"widget": card, "timer": timer_id, "timeout_ms": timeout_ms, "reply_key": reply_key}
        self.stack_box.pack_start(card, False, False, 0)
        self.show_all()

    def invoke_history_action(self, nid, action_key):
        try:
            nid = int(nid)
        except (TypeError, ValueError):
            return False
        self._emit("ActionInvoked", GLib.Variant("(us)", (nid, str(action_key))))
        self._dismiss_toast(nid, reason=2, emit=True)
        return True

    def reply_to_history(self, nid, text):
        try:
            nid = int(nid)
        except (TypeError, ValueError):
            return False
        reply_key = "inline-reply"
        info = self._active.get(nid)
        if info and info.get("reply_key"):
            reply_key = info["reply_key"]
        else:
            for entry in _load_history():
                if isinstance(entry, dict) and entry.get("id") == nid:
                    reply_key = entry.get("replyKey") or reply_key
                    break
        self._emit("NotificationReplied", GLib.Variant("(us)", (nid, str(text))))
        self._emit("ActionInvoked", GLib.Variant("(us)", (nid, reply_key)))
        self._dismiss_toast(nid, reason=2, emit=True)
        return True

    def _build_toast_card(
        self, nid, app_name, summary, body, pix, actions, has_reply, reply_key, urgency
    ):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        outer.set_size_request(356, -1)
        ctx = outer.get_style_context()
        ctx.add_class("notif-toast")
        if urgency >= 2:
            ctx.add_class("urgency-critical")

        # Header row: App badge + Time + Close
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        app_lbl = Gtk.Label(label=app_name)
        app_lbl.get_style_context().add_class("notif-app-pill")
        hdr.pack_start(app_lbl, False, False, 0)

        t_lbl = Gtk.Label(label=time.strftime("%H:%M"))
        t_lbl.get_style_context().add_class("notif-time")
        hdr.pack_start(t_lbl, False, False, 0)

        cls_btn = Gtk.Button(label="✕")
        cls_btn.get_style_context().add_class("notif-close")
        cls_btn.connect("clicked", lambda *_: self._dismiss_toast(nid, reason=2, emit=True))
        hdr.pack_end(cls_btn, False, False, 0)
        outer.pack_start(hdr, False, False, 0)

        # Body row: Icon + Summary/Body
        content = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        if pix is not None:
            img = Gtk.Image.new_from_pixbuf(pix)
            img.set_valign(Gtk.Align.START)
            content.pack_start(img, False, False, 0)

        txt_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        if summary:
            s_lbl = Gtk.Label(label=summary, xalign=0)
            s_lbl.get_style_context().add_class("notif-title")
            s_lbl.set_line_wrap(True)
            s_lbl.set_max_width_chars(32)
            s_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            s_lbl.set_lines(2)
            txt_col.pack_start(s_lbl, False, False, 0)
        if body:
            b_lbl = Gtk.Label(label=body, xalign=0)
            b_lbl.get_style_context().add_class("notif-body")
            b_lbl.set_line_wrap(True)
            b_lbl.set_max_width_chars(34)
            b_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            b_lbl.set_lines(3)
            txt_col.pack_start(b_lbl, False, False, 0)
        content.pack_start(txt_col, True, True, 0)

        ev = Gtk.EventBox()
        ev.add(content)
        ev.connect("button-press-event", lambda *_: self._invoke_action(nid, "default"))
        outer.pack_start(ev, False, False, 0)

        # Action buttons row (if any non-reply actions exist)
        if actions:
            act_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            for ak, al in actions[:3]:
                b = Gtk.Button(label=al)
                b.get_style_context().add_class("notif-action-btn")
                b.connect("clicked", lambda *_, k=ak: self._invoke_action(nid, k))
                act_row.pack_start(b, False, False, 0)
            outer.pack_start(act_row, False, False, 0)

        # Inline Reply row (for notifications with inline-reply / reply capability)
        if has_reply:
            r_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            entry = Gtk.Entry()
            entry.get_style_context().add_class("notif-reply-entry")
            entry.set_placeholder_text("Write a reply...")
            entry.connect("focus-in-event", lambda *_: self._pause_timeout(nid, True))
            entry.connect("focus-out-event", lambda *_: self._pause_timeout(nid, False))

            def send_reply(*_):
                txt = entry.get_text().strip()
                if not txt:
                    return
                self._emit("NotificationReplied", GLib.Variant("(us)", (nid, txt)))
                self._emit("ActionInvoked", GLib.Variant("(us)", (nid, reply_key)))
                self._dismiss_toast(nid, reason=2, emit=True)

            entry.connect("activate", send_reply)
            send_btn = Gtk.Button(label="󰒊")
            send_btn.get_style_context().add_class("notif-send-btn")
            send_btn.set_tooltip_text("Send reply")
            send_btn.connect("clicked", send_reply)

            r_row.pack_start(entry, True, True, 0)
            r_row.pack_end(send_btn, False, False, 0)
            outer.pack_start(r_row, False, False, 0)

        return outer

    def _pause_timeout(self, nid, paused):
        info = self._active.get(nid)
        if not info:
            return False
        if paused:
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)
            if info["timer"] is not None:
                GLib.source_remove(info["timer"])
                info["timer"] = None
        else:
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
            if info["timer"] is None:
                info["timer"] = GLib.timeout_add(info["timeout_ms"], self._on_timeout, nid)
        return False

    def _invoke_action(self, nid, action_key):
        self._emit("ActionInvoked", GLib.Variant("(us)", (nid, action_key)))
        self._dismiss_toast(nid, reason=2, emit=True)
        return True

    def _on_timeout(self, nid):
        if nid in self._active:
            self._active[nid]["timer"] = None
            self._dismiss_toast(nid, reason=1, emit=True)
        return False

    def _dismiss_toast(self, nid, reason=2, emit=True):
        info = self._active.pop(nid, None)
        if info is None:
            return
        if info["timer"] is not None:
            GLib.source_remove(info["timer"])
        try:
            self.stack_box.remove(info["widget"])
        except Exception:
            pass
        if emit:
            self._emit("NotificationClosed", GLib.Variant("(uu)", (nid, reason)))
        if not self._active:
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
            self.hide()
            self.resize(1, 1)


def main():
    ronan_common.ensure_dirs()
    with open(PID_FILE, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    ronan_common.install_sigterm_quit()

    provider = ronan_common.load_themed_css(CSS)
    ronan_common.unix_signal_add(
        signal.SIGUSR2,
        lambda: (ronan_common.load_themed_css(CSS, provider=provider), True)[1],
    )

    _daemon = NotificationDaemon()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())

