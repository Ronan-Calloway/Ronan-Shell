#!/usr/bin/python3
"""Modular Settings Page: Cursor themes (with live XCursor preview) & Icon Themes."""
import io
import os
import re
import shutil
import struct
import subprocess

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk, Pango
from PIL import Image

from . import ui_helpers

XCURSOR_IMAGE_TYPE = 0xFFFD0002
ICON_SEARCH_DIRS = (
    os.path.expanduser("~/.local/share/icons"),
    os.path.expanduser("~/.icons"),
    "/usr/share/icons",
)


def read_xcursor_pixbuf(cursor_path, target_size=40):
    """Decode the best image frame from a Linux XCursor binary into a GdkPixbuf."""
    try:
        with open(cursor_path, "rb") as fh:
            hdr = fh.read(16)
            if len(hdr) < 16:
                return None
            magic, _hsize, _ver, ntoc = struct.unpack("<4sIII", hdr)
            if magic != b"Xcur" or ntoc == 0 or ntoc > 4096:
                return None
            candidates = []
            for _ in range(ntoc):
                entry = fh.read(12)
                if len(entry) < 12:
                    break
                ctype, subtype, pos = struct.unpack("<III", entry)
                if ctype == XCURSOR_IMAGE_TYPE:
                    candidates.append((subtype, pos))
            if not candidates:
                return None
            # Pick chunk closest to 48/64px (first frame for that size)
            best_sub = min(candidates, key=lambda item: abs(item[0] - 56))[0]
            pos = next(p for s, p in candidates if s == best_sub)
            fh.seek(pos)
            ch_hdr = fh.read(36)
            if len(ch_hdr) < 36:
                return None
            _csz, _ct, _sub, _cver, w, h, _xh, _yh, _delay = struct.unpack("<IIIIIIIII", ch_hdr)
            if w <= 0 or h <= 0 or w > 512 or h > 512:
                return None
            raw = fh.read(w * h * 4)
            if len(raw) < w * h * 4:
                return None
    except OSError:
        return None

    # Convert premultiplied ARGB32 little-endian (B, G, R, A) to straight RGBA
    out = bytearray(w * h * 4)
    for i in range(0, len(raw), 4):
        b, g, r, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
        if a == 255:
            out[i], out[i + 1], out[i + 2], out[i + 3] = r, g, b, 255
        elif a > 0:
            out[i] = min(255, (r * 255 + a // 2) // a)
            out[i + 1] = min(255, (g * 255 + a // 2) // a)
            out[i + 2] = min(255, (b * 255 + a // 2) // a)
            out[i + 3] = a

    im = Image.frombytes("RGBA", (w, h), bytes(out))
    im = im.resize((target_size, target_size), Image.Resampling.NEAREST if w <= 64 else Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    loader = GdkPixbuf.PixbufLoader.new_with_type("png")
    loader.write(buf.getvalue())
    loader.close()
    return loader.get_pixbuf()


def discover_cursor_themes():
    """Return deduplicated list of (name, path, sample_cursor_file) for installed XCursor themes."""
    seen = {}
    for root in ICON_SEARCH_DIRS:
        if not os.path.isdir(root):
            continue
        try:
            entries = sorted(os.listdir(root))
        except OSError:
            continue
        for name in entries:
            if name in ("default", "hicolor") or name.startswith(".") or name in seen:
                continue
            theme_dir = os.path.join(root, name)
            cdir = os.path.join(theme_dir, "cursors")
            if not os.path.isdir(cdir):
                continue
            sample = None
            for cand in ("default", "left_ptr", "arrow"):
                cp = os.path.join(cdir, cand)
                if os.path.isfile(cp):
                    sample = cp
                    break
            if sample is None:
                continue
            seen[name] = (name, os.path.realpath(theme_dir), sample)
    return sorted(seen.values(), key=lambda x: (0 if any(k in x[0] for k in ("Fursona", "Rory", "Dragon", "Bat")) else 1, x[0].lower()))


def discover_icon_themes():
    """Return deduplicated list of installed desktop Icon Theme names."""
    seen = set()
    for root in ICON_SEARCH_DIRS:
        if not os.path.isdir(root):
            continue
        try:
            for name in os.listdir(root):
                if name in ("default", "hicolor") or name.startswith("."):
                    continue
                idx = os.path.join(root, name, "index.theme")
                if not os.path.isfile(idx):
                    continue
                try:
                    with open(idx, "r", encoding="utf-8", errors="replace") as fh:
                        txt = fh.read(2048)
                    if "Directories=" in txt:
                        seen.add(name)
                except OSError:
                    pass
        except OSError:
            pass
    return sorted(seen, key=lambda s: s.lower())


def get_current_cursor_settings():
    """Read current active cursor theme & size from GTK3 / gsettings / niri."""
    theme = "Ronan-Fursona-Pixel"
    size = 64
    gtk3 = os.path.expanduser("~/.config/gtk-3.0/settings.ini")
    if os.path.isfile(gtk3):
        try:
            with open(gtk3, "r", encoding="utf-8") as fh:
                txt = fh.read()
            m_t = re.search(r"^gtk-cursor-theme-name=(.+)$", txt, re.MULTILINE)
            m_s = re.search(r"^gtk-cursor-theme-size=(\d+)$", txt, re.MULTILINE)
            if m_t:
                theme = m_t.group(1).strip()
            if m_s:
                size = int(m_s.group(1))
        except Exception:
            pass
    try:
        out = subprocess.check_output(
            ["gsettings", "get", "org.gnome.desktop.interface", "cursor-theme"],
            stderr=subprocess.DEVNULL,
            timeout=1.5,
        ).decode().strip().strip("'")
        if out:
            theme = out
    except Exception:
        pass
    return theme, size


def get_current_icon_theme():
    gtk3 = os.path.expanduser("~/.config/gtk-3.0/settings.ini")
    if os.path.isfile(gtk3):
        try:
            with open(gtk3, "r", encoding="utf-8") as fh:
                m = re.search(r"^gtk-icon-theme-name=(.+)$", fh.read(), re.MULTILINE)
            if m:
                return m.group(1).strip()
        except Exception:
            pass
    return "Colorful-Dark-Icons"


def _sub_file(path, patterns):
    p = os.path.expanduser(path)
    if not os.path.isfile(p):
        return
    with open(p, "r", encoding="utf-8") as fh:
        text = fh.read()
    for pat, rep in patterns:
        text = re.sub(pat, rep, text, flags=re.MULTILINE)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)


def apply_cursor_global(theme_name, size):
    """Persist cursor theme & size across Niri, GTK2/3/4, KDE, X11, Flatpak, and gsettings."""
    sz = str(int(size))
    _sub_file("~/.config/niri/config.kdl", [
        (r'(xcursor-theme\s+)"[^"]+"', rf'\g<1>"{theme_name}"'),
        (r'(xcursor-size\s+)\d+', rf'\g<1>{sz}'),
        (r'(XCURSOR_THEME\s+)"[^"]+"', rf'\g<1>"{theme_name}"'),
        (r'(XCURSOR_SIZE\s+)"[^"]+"', rf'\g<1>"{sz}"'),
    ])
    for ini in ("~/.config/gtk-3.0/settings.ini", "~/.config/gtk-4.0/settings.ini"):
        _sub_file(ini, [
            (r"^(gtk-cursor-theme-name=).*$", rf"\g<1>{theme_name}"),
            (r"^(gtk-cursor-theme-size=).*$", rf"\g<1>{sz}"),
        ])
    _sub_file("~/.gtkrc-2.0", [
        (r"^(gtk-cursor-theme-name=).*$", rf'\g<1>"{theme_name}"'),
        (r"^(gtk-cursor-theme-size=).*$", rf"\g<1>{sz}"),
    ])
    _sub_file("~/.config/kcminputrc", [
        (r"^(cursorTheme=).*$", rf"\g<1>{theme_name}"),
        (r"^(cursorSize=).*$", rf"\g<1>{sz}"),
    ])
    _sub_file("~/.config/environment.d/90-cursor.conf", [
        (r"^(XCURSOR_THEME=).*$", rf"\g<1>{theme_name}"),
        (r"^(XCURSOR_SIZE=).*$", rf"\g<1>{sz}"),
    ])
    _sub_file("~/.Xresources", [
        (r"^(Xcursor\.theme:\s*).*$", rf"\g<1>{theme_name}"),
        (r"^(Xcursor\.size:\s*).*$", rf"\g<1>{sz}"),
    ])
    for idx in ("~/.local/share/icons/default/index.theme", "~/.icons/default/index.theme"):
        _sub_file(idx, [(r"^(Inherits=).*$", rf"\g<1>{theme_name}")])

    if shutil.which("gsettings"):
        subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "cursor-theme", theme_name], stderr=subprocess.DEVNULL)
        subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "cursor-size", sz], stderr=subprocess.DEVNULL)
    if shutil.which("flatpak"):
        subprocess.run(
            ["flatpak", "override", "--user", f"--env=XCURSOR_THEME={theme_name}", f"--env=XCURSOR_SIZE={sz}"],
            stderr=subprocess.DEVNULL,
        )
    if shutil.which("xrdb") and os.path.isfile(os.path.expanduser("~/.Xresources")):
        subprocess.run(["xrdb", "-merge", os.path.expanduser("~/.Xresources")], stderr=subprocess.DEVNULL)

    val = subprocess.run(["niri", "validate"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if val.returncode == 0:
        subprocess.run(["niri", "msg", "action", "load-config-file"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True, "ok"
    return False, (val.stderr or val.stdout or "niri validate failed").strip()


def apply_icon_theme(icon_theme):
    """Apply GTK icon theme cleanly."""
    for ini in ("~/.config/gtk-3.0/settings.ini", "~/.config/gtk-4.0/settings.ini"):
        _sub_file(ini, [(r"^(gtk-icon-theme-name=).*$", rf"\g<1>{icon_theme}")])
    _sub_file("~/.gtkrc-2.0", [(r"^(gtk-icon-theme-name=).*$", rf'\g<1>"{icon_theme}"')])
    if shutil.which("gsettings"):
        subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "icon-theme", icon_theme], stderr=subprocess.DEVNULL)


class CursorPage:
    def __init__(self, app):
        self.app = app
        self.cards = {}
        self.active_badge = None
        self.cur_theme, self.cur_size = ("Ronan-Fursona-Pixel", 64)
        self._icons_loaded = False
        self.icon_combo = None
        self.widget = self._build()

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()

        g1, c1 = ui_helpers.make_group("Active Pointer Configuration")
        self.active_badge = ui_helpers.make_badge(f"{self.cur_theme} ({self.cur_size}px)", "ok")
        ui_helpers.add_row(c1, "Current Global Cursor", self.active_badge, "Synced across Niri, GTK, KDE, X11, Flatpak")
        ui_helpers.add_row(
            c1,
            "Cursor Size",
            ui_helpers.make_slider(self.app, 24, 96, 8, self.cur_size, "px", self._on_size_changed),
            "HiDPI recommended: 48-64px",
            last=True,
        )
        vbox.pack_start(g1, False, False, 0)

        g2, c2 = ui_helpers.make_group("Desktop Icon Theme")
        self.icon_combo = Gtk.ComboBoxText()
        self.icon_combo.connect("changed", self._on_icon_changed)
        ui_helpers.add_row(c2, "System Icon Pack", self.icon_combo, "Applies to GTK apps, dock & menus", last=True)
        vbox.pack_start(g2, False, False, 0)

        ttl = Gtk.Label(label="Installed Cursor Themes", xalign=0)
        ttl.get_style_context().add_class("rs-group-title")
        vbox.pack_start(ttl, False, False, 0)

        self.flow = Gtk.FlowBox()
        self.flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.flow.set_max_children_per_line(3)
        self.flow.set_column_spacing(10)
        self.flow.set_row_spacing(10)
        vbox.pack_start(self.flow, False, False, 0)

        return sw

    def _populate_cursor_cards(self):
        for ch in self.flow.get_children():
            self.flow.remove(ch)
        self.cards.clear()
        self.cur_theme, self.cur_size = get_current_cursor_settings()
        if self.active_badge is not None:
            self.active_badge.set_text(f"{self.cur_theme} ({self.cur_size}px)")

        for name, _path, sample in discover_cursor_themes():
            btn = Gtk.Button()
            btn.get_style_context().add_class("rs-cursor-card")
            if name == self.cur_theme:
                btn.get_style_context().add_class("active")

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
            row.set_size_request(196, 48)
            img = Gtk.Image()
            pb = read_xcursor_pixbuf(sample, 40)
            if pb is not None:
                img.set_from_pixbuf(pb)
            else:
                img.set_from_icon_name("input-mouse", Gtk.IconSize.DND)
            row.pack_start(img, False, False, 0)

            meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            meta.set_valign(Gtk.Align.CENTER)
            nl = Gtk.Label(label=name, xalign=0)
            nl.get_style_context().add_class("rs-row-title")
            nl.set_ellipsize(Pango.EllipsizeMode.END)
            nl.set_max_width_chars(16)
            sub = Gtk.Label(label="Custom Pixel Pack" if any(k in name for k in ("Dragon", "Bat")) else ("Custom Fursona" if any(k in name for k in ("Fursona", "Rory")) else "System Pack"), xalign=0)
            sub.get_style_context().add_class("rs-row-desc")
            meta.pack_start(nl, False, False, 0)
            meta.pack_start(sub, False, False, 0)
            row.pack_start(meta, True, True, 0)

            btn.add(row)
            btn.connect("clicked", lambda *_, nm=name: self._select_cursor(nm))
            self.cards[name] = btn
            self.flow.add(btn)
        self.flow.show_all()

    def _select_cursor(self, name):
        self.cur_theme = name
        for k, b in self.cards.items():
            ctx = b.get_style_context()
            if k == name:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        ok, err = apply_cursor_global(self.cur_theme, self.cur_size)
        self.active_badge.set_text(f"{self.cur_theme} ({self.cur_size}px)")
        if ok:
            self.app._flash_status(f"Cursor applied: {name}")
        else:
            self.app._flash_status(f"Cursor error: {err[:45]}")

    def _on_size_changed(self, v):
        self.cur_size = int(round(v))
        ok, err = apply_cursor_global(self.cur_theme, self.cur_size)
        self.active_badge.set_text(f"{self.cur_theme} ({self.cur_size}px)")
        self.app._flash_status(f"Cursor size: {self.cur_size}px" if ok else f"Error: {err[:45]}")

    def _on_icon_changed(self, combo):
        if getattr(self.app, "_updating", False):
            return
        nm = combo.get_active_text()
        if nm:
            apply_icon_theme(nm)
            self.app._flash_status(f"Icon theme: {nm}")

    def _populate_icon_combo(self):
        if self._icons_loaded or self.icon_combo is None:
            return
        self._icons_loaded = True
        prev = getattr(self.app, "_updating", False)
        self.app._updating = True
        try:
            themes = discover_icon_themes()
            cur_icon = get_current_icon_theme()
            for idx, nm in enumerate(themes):
                self.icon_combo.append_text(nm)
                if nm == cur_icon:
                    self.icon_combo.set_active(idx)
        finally:
            self.app._updating = prev

    def on_enter(self):
        self._populate_icon_combo()
        self._populate_cursor_cards()

    def on_leave(self):
        pass

    def header_actions(self, box):
        box.pack_start(ui_helpers.make_action_btn("󰑐  Refresh", self._populate_cursor_cards), False, False, 0)


def create_page(app):
    return {
        "key": "cursor",
        "title": "Cursor & Icons",
        "nav_label": "Cursor & Icons",
        "icon": "󰳽",
        "category": "Appearance",
        "subtitle": "Preview installed XCursor themes, adjust pointer scale, and switch icon packs",
        "keywords": ["cursor", "mouse", "pointer", "icon", "theme", "size", "fursona", "pixel"],
        "controller": CursorPage(app),
    }
