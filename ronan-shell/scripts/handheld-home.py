#!/usr/bin/python3
"""Ultra-minimalist SteamOS / Switch-style Handheld Console Home & Session Lock."""
import ctypes
import glob
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
CTL_SCRIPT = os.path.join(SCRIPTS_DIR, "handheld-ctl.sh")
RUNTIME_DIR = ronan_common.RUNTIME_DIR
VISIBLE_FLAG = os.path.join(RUNTIME_DIR, "handheld-home.visible")
MANUAL_PAUSE_FLAG = os.path.join(RUNTIME_DIR, "gamepad-desktop.manual-pause")
PAUSE_FLAG = os.path.join(RUNTIME_DIR, "gamepad-desktop.pause")

SKIP_STEAM_TERMS = ("proton", "steamworks", "steam linux runtime", "redistributable")
KNOWN_GAME_DESKTOPS = (
    "org.vinegarhq.Sober.desktop",
    "io.mrarm.mcpelauncher.desktop",
    "glimpseofmemory.desktop",
    "gradient-descent.desktop",
)

CSS = b"""
window#ronan-handheld-home {
  background-color: rgba(29, 32, 33, 0.92);
}
.hh-root {
  background-color: rgba(29, 32, 33, 0.88);
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
}
.hh-topbar {
  background-color: transparent;
  padding: 16px 32px 8px 32px;
}
.hh-tab {
  background: transparent;
  border: 0;
  border-radius: 99px;
  padding: 5px 14px;
  color: #928374;
  font-size: 13.5px;
  font-weight: bold;
}
.hh-tab.active {
  background-color: rgba(235, 219, 178, 0.12);
  color: #ebdbb2;
}
.hh-status {
  color: #d5c4a1;
  font-size: 12px;
  font-weight: bold;
  padding: 4px 10px;
}
.hh-pad-on {
  color: #b8bb26;
  font-size: 15px;
  padding: 4px 6px;
}
.hh-pad-off {
  color: #665c54;
  font-size: 15px;
  padding: 4px 6px;
}
.hh-qa-circle {
  background-color: rgba(60, 56, 54, 0.78);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  min-width: 34px;
  min-height: 34px;
  padding: 0 10px;
  color: #ebdbb2;
  font-size: 14px;
  font-weight: bold;
}
.hh-qa-circle:hover {
  background-color: rgba(142, 192, 124, 0.22);
  color: #8ec07c;
}
.hh-hero {
  background-color: rgba(40, 40, 40, 0.72);
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 24px;
  padding: 26px 30px;
  margin: 10px 32px 14px 32px;
}
.hh-hero-platform {
  background-color: rgba(142, 192, 124, 0.14);
  border-radius: 99px;
  padding: 3px 11px;
  color: #8ec07c;
  font-size: 11px;
  font-weight: bold;
}
.hh-hero-title {
  color: #ebdbb2;
  font-size: 30px;
  font-weight: bold;
}
.hh-hero-sub {
  color: #a89984;
  font-size: 12.5px;
}
.hh-play-btn {
  background-color: #ebdbb2;
  color: #1d2021;
  border: 0;
  border-radius: 99px;
  padding: 11px 26px;
  font-size: 13.5px;
  font-weight: bold;
}
.hh-play-btn:hover {
  background-color: #8ec07c;
}
.hh-sec-btn {
  background-color: rgba(60, 56, 54, 0.80);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 99px;
  padding: 11px 22px;
  font-size: 13px;
  font-weight: bold;
}
.hh-sec-btn:hover {
  background-color: rgba(80, 73, 69, 0.92);
}
.hh-section-lbl {
  color: #a89984;
  font-size: 11.5px;
  font-weight: bold;
  padding: 2px 36px;
}
.hh-card {
  background-color: rgba(40, 40, 40, 0.78);
  border: 2px solid rgba(235, 219, 178, 0.08);
  border-radius: 18px;
  padding: 10px;
}
.hh-card:hover {
  background-color: rgba(60, 56, 54, 0.85);
  border-color: rgba(235, 219, 178, 0.30);
}
.hh-card.selected {
  background-color: rgba(60, 56, 54, 0.96);
  border: 2px solid #ebdbb2;
  box-shadow: 0 0 20px rgba(142, 192, 124, 0.25);
}
.hh-card-title {
  color: #ebdbb2;
  font-size: 12.5px;
  font-weight: bold;
}
.hh-card-plat {
  color: #928374;
  font-size: 10.5px;
}
.hh-qa-panel {
  background-color: rgba(32, 35, 36, 0.95);
  border-left: 1px solid rgba(235, 219, 178, 0.12);
  padding: 20px 16px;
}
.hh-qa-hdr {
  color: #ebdbb2;
  font-size: 14px;
  font-weight: bold;
}
.hh-qa-lbl {
  color: #928374;
  font-size: 10.5px;
  font-weight: bold;
}
.hh-qa-card {
  background-color: rgba(60, 56, 54, 0.60);
  border: 1px solid rgba(235, 219, 178, 0.08);
  border-radius: 12px;
  padding: 10px 12px;
}
.hh-qa-seg {
  background-color: rgba(40, 40, 40, 0.85);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 8px;
  padding: 6px 8px;
  font-size: 11px;
  font-weight: bold;
}
.hh-qa-seg.active {
  background-color: rgba(142, 192, 124, 0.22);
  border-color: #8ec07c;
  color: #8ec07c;
}
.hh-top-exit {
  background-color: rgba(251, 73, 52, 0.16);
  border: 1px solid rgba(251, 73, 52, 0.34);
  border-radius: 10px;
  padding: 8px 12px;
  color: #fb4934;
  font-size: 12px;
  font-weight: bold;
}
.hh-top-exit:hover {
  background-color: rgba(251, 73, 52, 0.28);
}
.hh-legend {
  background-color: transparent;
  padding: 8px 36px 14px 36px;
  color: #928374;
  font-size: 11.5px;
  font-weight: bold;
}
"""


def _read_cmd(args, timeout=1.5):
    try:
        res = subprocess.run(args, text=True, capture_output=True, timeout=timeout)
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def find_steam_art(appid):
    base = os.path.expanduser(f"~/.local/share/Steam/appcache/librarycache/{appid}")
    if not os.path.isdir(base):
        return None, None
    all_imgs = sorted(
        glob.glob(os.path.join(base, "**", "*.jpg"), recursive=True)
        + glob.glob(os.path.join(base, "**", "*.png"), recursive=True)
    )
    cover = None
    hero = None
    for p in all_imgs:
        low = os.path.basename(p).lower()
        if "library_600x900" in low or "library_capsule" in low:
            cover = cover or p
        elif "library_hero" in low:
            hero = hero or p
        elif "header" in low:
            cover = cover or p
            hero = hero or p
    if not cover and all_imgs:
        cover = all_imgs[0]
    if not hero:
        hero = cover
    return cover, hero


def discover_games():
    games = []
    steam_running = bool(_read_cmd(["pgrep", "-u", str(os.getuid()), "-x", "steam"]))
    steam_bp_cmd = ["steam", "steam://open/bigpicture"] if steam_running else ["steam", "-gamepadui"]
    games.append(
        {
            "id": "steam-bigpicture",
            "title": "Steam Big Picture",
            "platform": "SteamOS UI",
            "subtitle": "Fullscreen Steam console interface",
            "cover_path": None,
            "hero_path": None,
            "icon_name": "steam",
            "launch_cmd": steam_bp_cmd,
            "is_bigpicture": True,
        }
    )

    manifests = sorted(glob.glob(os.path.expanduser("~/.local/share/Steam/steamapps/appmanifest_*.acf")))
    seen_titles = {"steam big picture"}
    for mf in manifests:
        try:
            txt = open(mf, "r", encoding="utf-8", errors="ignore").read()
        except OSError:
            continue
        m_id = re.search(r'"appid"\s+"([^"]+)"', txt)
        m_name = re.search(r'"name"\s+"([^"]+)"', txt)
        if not m_id or not m_name:
            continue
        appid, name = m_id.group(1).strip(), m_name.group(1).strip()
        if not appid or not name:
            continue
        low = name.lower()
        if any(t in low for t in SKIP_STEAM_TERMS):
            continue
        norm = " ".join(low.split())
        if norm in seen_titles:
            continue
        seen_titles.add(norm)
        cover, hero = find_steam_art(appid)
        games.append(
            {
                "id": f"steam-{appid}",
                "title": " ".join(name.split()),
                "platform": "Steam",
                "subtitle": f"Steam App {appid}",
                "cover_path": cover,
                "hero_path": hero,
                "icon_name": "steam",
                "launch_cmd": ["steam", f"steam://rungameid/{appid}"],
            }
        )

    app_dirs = [
        os.path.expanduser("~/.local/share/applications"),
        "/var/lib/flatpak/exports/share/applications",
        os.path.expanduser("~/.local/share/flatpak/exports/share/applications"),
        "/usr/share/applications",
    ]
    candidate_paths = []
    seen_files = set()
    for d in app_dirs:
        if not os.path.isdir(d):
            continue
        for known in KNOWN_GAME_DESKTOPS:
            p = os.path.join(d, known)
            if os.path.isfile(p) and known not in seen_files:
                candidate_paths.append(p)
                seen_files.add(known)
        for p in sorted(glob.glob(os.path.join(d, "*.desktop"))):
            bn = os.path.basename(p)
            if bn in seen_files or bn in ("steam.desktop", "steam-native.desktop"):
                continue
            try:
                info = Gio.DesktopAppInfo.new_from_filename(p)
            except Exception:
                info = None
            if info is None or info.get_nodisplay():
                continue
            cats = (info.get_categories() or "").lower()
            if "game" in cats.split(";"):
                candidate_paths.append(p)
                seen_files.add(bn)

    for p in candidate_paths:
        try:
            info = Gio.DesktopAppInfo.new_from_filename(p)
        except Exception:
            info = None
        if info is None:
            continue
        title = info.get_display_name() or info.get_name() or os.path.basename(p)
        norm = " ".join(title.lower().split())
        if norm in seen_titles:
            continue
        seen_titles.add(norm)
        gicon = info.get_icon()
        plat = "Flatpak" if "flatpak" in p else "Linux"
        games.append(
            {
                "id": os.path.basename(p),
                "title": title,
                "platform": plat,
                "subtitle": os.path.basename(p).replace(".desktop", ""),
                "cover_path": None,
                "hero_path": None,
                "gicon": gicon,
                "icon_name": "applications-games",
                "desktop_info": info,
            }
        )
    return games


def load_pixbuf_scaled(path, width, height):
    if not path or not os.path.isfile(path):
        return None
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
        pw, ph = pb.get_width(), pb.get_height()
        if pw <= 0 or ph <= 0:
            return None
        scale = min(width / pw, height / ph)
        nw = max(1, int(pw * scale))
        nh = max(1, int(ph * scale))
        return pb.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
    except Exception:
        return None


def make_icon_widget(game, size):
    img_pb = load_pixbuf_scaled(game.get("cover_path"), size, int(size * 1.15))
    if img_pb is not None:
        return Gtk.Image.new_from_pixbuf(img_pb)
    gicon = game.get("gicon")
    if gicon is not None:
        im = Gtk.Image.new_from_gicon(gicon, Gtk.IconSize.DIALOG)
        im.set_pixel_size(size)
        return im
    im = Gtk.Image.new_from_icon_name(game.get("icon_name") or "applications-games", Gtk.IconSize.DIALOG)
    im.set_pixel_size(size)
    return im


class HandheldHome(Gtk.Window):
    def __init__(self):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.set_name("ronan-handheld-home")
        ronan_common.setup_rgba_window(self)
        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-handheld-home")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM, GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.games = discover_games()
        self.selected_idx = 0
        self.cards = []
        self.qa_open = False
        self._alive = True
        self._active_game_win_id = None
        self._active_is_bp = False
        self._await_source_id = None

        self._build_ui()
        self._select_index(0)
        self._update_telemetry()
        self._sync_sliders()
        self._set_visible_flag(True)
        self._sync_pause_flag()

        self.connect("key-press-event", self._on_key_press)
        GLib.timeout_add(2000, self._update_telemetry)
        GLib.timeout_add(700, self._watch_active_game)

        threading.Thread(target=self._gamepad_loop, daemon=True).start()

    def _list_windows(self):
        out = _read_cmd(["niri", "msg", "-j", "windows"])
        if not out:
            return []
        try:
            data = json.loads(out)
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _list_window_ids(self):
        return {w.get("id") for w in self._list_windows() if w.get("id") is not None}

    def _output_logical_size(self):
        out = _read_cmd(["niri", "msg", "-j", "outputs"])
        if not out:
            return 1920, 1200
        try:
            data = json.loads(out)
            first = next(iter(data.values()), {})
            log = first.get("logical") or {}
            return int(log.get("width", 1920)), int(log.get("height", 1200))
        except Exception:
            return 1920, 1200

    def _is_win_fullscreen(self, win):
        layout = win.get("layout") or {}
        wsize = layout.get("window_size") or [0, 0]
        ow, oh = self._output_logical_size()
        return wsize[0] >= (ow - 8) and wsize[1] >= (oh - 8)

    def _focus_and_fullscreen(self, win):
        wid = win.get("id")
        if wid is None:
            return
        subprocess.run(["niri", "msg", "action", "focus-window", "--id", str(wid)], capture_output=True)
        if not self._is_win_fullscreen(win):
            subprocess.run(["niri", "msg", "action", "fullscreen-window"], capture_output=True)

    def _set_visible_flag(self, visible):
        os.makedirs(RUNTIME_DIR, exist_ok=True)
        try:
            if visible:
                open(VISIBLE_FLAG, "w").close()
            elif os.path.exists(VISIBLE_FLAG):
                os.remove(VISIBLE_FLAG)
        except OSError:
            pass

    def _sync_pause_flag(self):
        should_pause = (
            self.get_visible()
            or (self._active_game_win_id is not None)
            or os.path.exists(MANUAL_PAUSE_FLAG)
        )
        try:
            if should_pause:
                open(PAUSE_FLAG, "w").close()
            elif os.path.exists(PAUSE_FLAG):
                os.remove(PAUSE_FLAG)
        except OSError:
            pass

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.get_style_context().add_class("hh-root")
        self.add(root)

        # Ultra-Minimalist Top Bar
        topbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        topbar.get_style_context().add_class("hh-topbar")

        tab_home = Gtk.Label(label="Home")
        tab_home.get_style_context().add_class("hh-tab")
        tab_home.get_style_context().add_class("active")
        topbar.pack_start(tab_home, False, False, 0)

        tab_lib = Gtk.Label(label=f"Library · {len(self.games)}")
        tab_lib.get_style_context().add_class("hh-tab")
        topbar.pack_start(tab_lib, False, False, 0)

        spacer = Gtk.Box()
        topbar.pack_start(spacer, True, True, 0)

        self.pad_lbl = Gtk.Label(label="󰊴")
        self.pad_lbl.get_style_context().add_class("hh-pad-on")
        topbar.pack_start(self.pad_lbl, False, False, 0)

        self.sys_lbl = Gtk.Label(label="...")
        self.sys_lbl.get_style_context().add_class("hh-status")
        topbar.pack_start(self.sys_lbl, False, False, 0)

        qa_btn = Gtk.Button(label="⋯")
        qa_btn.get_style_context().add_class("hh-qa-circle")
        qa_btn.set_tooltip_text("Quick Menu")
        qa_btn.connect("clicked", lambda *_: self.toggle_qa())
        topbar.pack_start(qa_btn, False, False, 0)

        root.pack_start(topbar, False, False, 0)

        # Stage + Right Slide-over Quick Menu
        mid = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        root.pack_start(mid, True, True, 0)

        stage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        mid.pack_start(stage, True, True, 0)

        # Hero Showcase
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=26)
        hero.get_style_context().add_class("hh-hero")
        hero.set_size_request(-1, 255)

        self.hero_art_box = Gtk.Box()
        self.hero_art_box.set_size_request(220, 195)
        self.hero_art_box.set_valign(Gtk.Align.CENTER)
        hero.pack_start(self.hero_art_box, False, False, 0)

        hero_info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        hero_info.set_valign(Gtk.Align.CENTER)

        self.hero_plat = Gtk.Label(label="Steam")
        self.hero_plat.get_style_context().add_class("hh-hero-platform")
        self.hero_plat.set_halign(Gtk.Align.START)
        hero_info.pack_start(self.hero_plat, False, False, 0)

        self.hero_title = Gtk.Label(label="Game")
        self.hero_title.get_style_context().add_class("hh-hero-title")
        self.hero_title.set_xalign(0)
        self.hero_title.set_ellipsize(Pango.EllipsizeMode.END)
        hero_info.pack_start(self.hero_title, False, False, 0)

        self.hero_sub = Gtk.Label(label="")
        self.hero_sub.get_style_context().add_class("hh-hero-sub")
        self.hero_sub.set_xalign(0)
        hero_info.pack_start(self.hero_sub, False, False, 0)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        play_btn = Gtk.Button(label="󰐊  Play Now")
        play_btn.get_style_context().add_class("hh-play-btn")
        play_btn.connect("clicked", lambda *_: self.launch_selected())
        btn_row.pack_start(play_btn, False, False, 0)

        bp_btn = Gtk.Button(label="  Big Picture")
        bp_btn.get_style_context().add_class("hh-sec-btn")
        bp_btn.connect("clicked", lambda *_: self.launch_game(self.games[0]))
        btn_row.pack_start(bp_btn, False, False, 0)

        hero_info.pack_start(btn_row, False, False, 6)
        hero.pack_start(hero_info, True, True, 0)
        stage.pack_start(hero, False, False, 0)

        # Carousel Heading
        car_hdr = Gtk.Label(label="LIBRARY")
        car_hdr.get_style_context().add_class("hh-section-lbl")
        car_hdr.set_xalign(0)
        stage.pack_start(car_hdr, False, False, 2)

        # Horizontal Game Carousel
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.scroll.set_vexpand(True)
        self.carousel = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        self.carousel.set_margin_start(32)
        self.carousel.set_margin_end(32)
        self.carousel.set_margin_bottom(10)

        for idx, game in enumerate(self.games):
            card = self._make_card(idx, game)
            self.cards.append(card)
            self.carousel.pack_start(card, False, False, 0)

        self.scroll.add(self.carousel)
        stage.pack_start(self.scroll, True, True, 0)

        # Right Quick Access Panel
        self.qa_revealer = Gtk.Revealer()
        self.qa_revealer.set_transition_type(Gtk.RevealerTransitionType.SLIDE_LEFT)
        self.qa_revealer.set_transition_duration(240)
        self.qa_revealer.set_reveal_child(False)
        self.qa_revealer.add(self._build_qa_panel())
        mid.pack_end(self.qa_revealer, False, False, 0)

        # Minimalist Bottom Console Legend
        legend = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        legend.get_style_context().add_class("hh-legend")
        leg_lbl = Gtk.Label(label="A  Play      X  Steam      Y  Quick Menu      ←/→  Browse")
        leg_lbl.set_xalign(0)
        legend.pack_start(leg_lbl, True, True, 0)
        root.pack_end(legend, False, False, 0)

    def _make_card(self, idx, game):
        btn = Gtk.Button()
        btn.get_style_context().add_class("hh-card")
        btn.set_size_request(176, 224)
        btn.set_valign(Gtk.Align.START)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        art_wrap = Gtk.Box()
        art_wrap.set_size_request(152, 148)
        art_wrap.set_halign(Gtk.Align.CENTER)
        art_wrap.set_valign(Gtk.Align.CENTER)
        art_wrap.pack_start(make_icon_widget(game, 112), True, True, 0)
        box.pack_start(art_wrap, True, True, 0)

        title = Gtk.Label(label=game["title"])
        title.get_style_context().add_class("hh-card-title")
        title.set_xalign(0)
        title.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(title, False, False, 0)

        plat = Gtk.Label(label=game["platform"])
        plat.get_style_context().add_class("hh-card-plat")
        plat.set_xalign(0)
        box.pack_start(plat, False, False, 0)

        btn.add(box)
        btn.connect("clicked", lambda *_: self._on_card_click(idx))
        return btn

    def _on_card_click(self, idx):
        if idx == self.selected_idx:
            self.launch_selected()
        else:
            self._select_index(idx)

    def _build_qa_panel(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        panel.get_style_context().add_class("hh-qa-panel")
        panel.set_size_request(300, -1)

        hdr = Gtk.Label(label="Quick Menu")
        hdr.get_style_context().add_class("hh-qa-hdr")
        hdr.set_xalign(0)
        panel.pack_start(hdr, False, False, 0)

        p_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        p_card.get_style_context().add_class("hh-qa-card")
        p_lbl = Gtk.Label(label="POWER PROFILE")
        p_lbl.get_style_context().add_class("hh-qa-lbl")
        p_lbl.set_xalign(0)
        p_card.pack_start(p_lbl, False, False, 0)

        seg_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.prof_btns = {}
        for prof_id, label in (("power-saver", "Saver"), ("balanced", "Balanced"), ("performance", "Perf")):
            b = Gtk.Button(label=label)
            b.get_style_context().add_class("hh-qa-seg")
            b.connect("clicked", lambda _, p=prof_id: self._set_power_profile(p))
            self.prof_btns[prof_id] = b
            seg_row.pack_start(b, True, True, 0)
        p_card.pack_start(seg_row, False, False, 0)
        panel.pack_start(p_card, False, False, 0)

        vb_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vb_card.get_style_context().add_class("hh-qa-card")
        v_lbl = Gtk.Label(label="VOLUME")
        v_lbl.get_style_context().add_class("hh-qa-lbl")
        v_lbl.set_xalign(0)
        vb_card.pack_start(v_lbl, False, False, 0)
        self.vol_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.vol_scale.set_draw_value(True)
        self.vol_scale.connect("value-changed", self._on_vol_changed)
        vb_card.pack_start(self.vol_scale, False, False, 0)

        b_lbl = Gtk.Label(label="BRIGHTNESS")
        b_lbl.get_style_context().add_class("hh-qa-lbl")
        b_lbl.set_xalign(0)
        vb_card.pack_start(b_lbl, False, False, 0)
        self.bri_scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 5, 100, 5)
        self.bri_scale.set_draw_value(True)
        self.bri_scale.connect("value-changed", self._on_bri_changed)
        vb_card.pack_start(self.bri_scale, False, False, 0)
        panel.pack_start(vb_card, False, False, 0)

        self.pm_btn = Gtk.Button(label="󰍽  PadMouse Auto (ON)")
        self.pm_btn.get_style_context().add_class("hh-qa-seg")
        self.pm_btn.connect("clicked", self._toggle_manual_padmouse)
        panel.pack_start(self.pm_btn, False, False, 0)

        self.qa_tele = Gtk.Label(label="...")
        self.qa_tele.get_style_context().add_class("hh-qa-card")
        self.qa_tele.set_xalign(0)
        panel.pack_start(self.qa_tele, False, False, 0)

        spacer = Gtk.Box()
        panel.pack_start(spacer, True, True, 0)

        sys_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for lbl, act in (("󰤄 Sleep", ["systemctl", "suspend"]), ("󰜉 Reboot", ["systemctl", "reboot"]), ("󰐥 Off", ["systemctl", "poweroff"])):
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("hh-qa-seg")
            b.connect("clicked", lambda _, c=act: subprocess.Popen(c))
            sys_row.pack_start(b, True, True, 0)
        panel.pack_start(sys_row, False, False, 0)

        exit_pc = Gtk.Button(label="󰍹  Back to PC")
        exit_pc.get_style_context().add_class("hh-top-exit")
        exit_pc.connect("clicked", lambda *_: subprocess.Popen([CTL_SCRIPT, "exit"], start_new_session=True))
        panel.pack_start(exit_pc, False, False, 0)

        return panel

    def _sync_sliders(self):
        self._syncing = True
        vol_out = _read_cmd(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        m = re.search(r"([0-9]+\.[0-9]+)", vol_out)
        if m:
            self.vol_scale.set_value(min(100, int(round(float(m.group(1)) * 100))))
        cur_b = _read_cmd(["brightnessctl", "g"])
        max_b = _read_cmd(["brightnessctl", "m"])
        if cur_b.isdigit() and max_b.isdigit() and int(max_b) > 0:
            self.bri_scale.set_value(int(round(int(cur_b) * 100 / int(max_b))))
        active_p = _read_cmd(["powerprofilesctl", "get"])
        for pid, btn in self.prof_btns.items():
            ctx = btn.get_style_context()
            if pid == active_p:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        self._syncing = False

    def _on_vol_changed(self, scale):
        if getattr(self, "_syncing", False):
            return
        subprocess.Popen(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{int(scale.get_value())}%"])

    def _on_bri_changed(self, scale):
        if getattr(self, "_syncing", False):
            return
        subprocess.Popen(["brightnessctl", "set", f"{int(scale.get_value())}%"])

    def _set_power_profile(self, prof_id):
        subprocess.Popen(["powerprofilesctl", "set", prof_id])
        for pid, btn in self.prof_btns.items():
            ctx = btn.get_style_context()
            if pid == prof_id:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _toggle_manual_padmouse(self, *_):
        if os.path.exists(MANUAL_PAUSE_FLAG):
            try:
                os.remove(MANUAL_PAUSE_FLAG)
            except OSError:
                pass
            self.pm_btn.set_label("󰍽  PadMouse Auto (ON)")
        else:
            try:
                open(MANUAL_PAUSE_FLAG, "w").close()
            except OSError:
                pass
            self.pm_btn.set_label("󰍽  PadMouse Disabled")
        self._sync_pause_flag()

    def _select_index(self, idx):
        if not self.games:
            return
        idx = max(0, min(len(self.games) - 1, idx))
        self.selected_idx = idx
        for i, card in enumerate(self.cards):
            ctx = card.get_style_context()
            if i == idx:
                ctx.add_class("selected")
            else:
                ctx.remove_class("selected")

        game = self.games[idx]
        self.hero_plat.set_text(game["platform"])
        self.hero_title.set_text(game["title"])
        self.hero_sub.set_text(game.get("subtitle", ""))

        for c in self.hero_art_box.get_children():
            self.hero_art_box.remove(c)
        hero_pb = load_pixbuf_scaled(game.get("hero_path"), 220, 195)
        if hero_pb is not None:
            self.hero_art_box.pack_start(Gtk.Image.new_from_pixbuf(hero_pb), True, True, 0)
        else:
            self.hero_art_box.pack_start(make_icon_widget(game, 112), True, True, 0)
        self.hero_art_box.show_all()

        adj = self.scroll.get_hadjustment()
        target_x = max(0, idx * 190 - 220)
        adj.set_value(min(target_x, max(0, adj.get_upper() - adj.get_page_size())))

    def launch_selected(self):
        if self.games:
            self.launch_game(self.games[self.selected_idx])

    def launch_game(self, game):
        if self._await_source_id is not None:
            GLib.source_remove(self._await_source_id)
            self._await_source_id = None

        pre_ids = self._list_window_ids()
        is_bp = bool(game.get("is_bigpicture"))
        self._active_is_bp = is_bp
        self._active_game_win_id = None

        if "desktop_info" in game:
            try:
                game["desktop_info"].launch([], None)
            except Exception:
                pass
        elif game.get("launch_cmd"):
            subprocess.Popen(game["launch_cmd"], start_new_session=True)

        t0 = time.monotonic()

        def poll_new_window():
            elapsed = time.monotonic() - t0
            wins = self._list_windows()
            target = None
            for w in wins:
                wid = w.get("id")
                title_low = (w.get("title") or "").lower()
                if is_bp and "big picture" in title_low:
                    target = w
                    break
                if wid is not None and wid not in pre_ids:
                    if not is_bp or ("steam" in (w.get("app_id") or "").lower()):
                        target = w
                        break
            if target is not None:
                self._active_game_win_id = target.get("id")
                self._focus_and_fullscreen(target)
                self.hide_home()
                self._await_source_id = None
                return False
            if elapsed >= 3.5 and not self.get_visible():
                self._await_source_id = None
                return False
            if elapsed >= 4.0:
                self.hide_home()
                self._await_source_id = None
                return False
            return True

        self._await_source_id = GLib.timeout_add(250, poll_new_window)

    def _watch_active_game(self):
        if self._active_game_win_id is not None and not self.get_visible():
            wins = self._list_windows()
            alive = False
            for w in wins:
                if w.get("id") == self._active_game_win_id:
                    alive = True
                    break
                if self._active_is_bp and "big picture" in (w.get("title") or "").lower():
                    alive = True
                    break
            if not alive:
                self._active_game_win_id = None
                self._active_is_bp = False
                self.show_home()
        return True

    def toggle_qa(self):
        self.qa_open = not self.qa_open
        if self.qa_open:
            self._sync_sliders()
        self.qa_revealer.set_reveal_child(self.qa_open)

    def show_home(self):
        self._set_visible_flag(True)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)
        self.show_all()
        self.present()
        self._sync_pause_flag()

    def hide_home(self):
        self.qa_open = False
        self.qa_revealer.set_reveal_child(False)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        self._set_visible_flag(False)
        self.hide()
        self._sync_pause_flag()

    def toggle_home(self):
        if self.get_visible():
            self.hide_home()
        else:
            self.show_home()

    def _update_telemetry(self):
        now = time.strftime("%H:%M")
        temp = "?"
        for target in ("coretemp", "k10temp", "zenpower", "amdgpu"):
            for p in glob.glob("/sys/class/hwmon/hwmon*/name"):
                try:
                    if open(p).read().strip() == target:
                        t = int(open(p.replace("/name", "/temp1_input")).read().strip()) // 1000
                        temp = f"{t}°C"
                        break
                except OSError:
                    pass
            if temp != "?":
                break
        ram = "?"
        try:
            mt = ma = 0
            for line in open("/proc/meminfo"):
                if line.startswith("MemTotal:"):
                    mt = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    ma = int(line.split()[1])
            if mt:
                ram = f"{int((mt - ma) * 100 / mt)}%"
        except OSError:
            pass
        bat = "?"
        for p in sorted(glob.glob("/sys/class/power_supply/BAT*/capacity")):
            try:
                bat = f"{open(p).read().strip()}%"
                break
            except OSError:
                pass
        ssid = _read_cmd(["iwgetid", "-r"])
        net_ico = "󰖩" if ssid else "󰖪"
        has_pad = bool(glob.glob("/dev/input/js*"))
        pctx = self.pad_lbl.get_style_context()
        pctx.remove_class("hh-pad-on")
        pctx.remove_class("hh-pad-off")
        if has_pad:
            self.pad_lbl.set_text("󰊴")
            pctx.add_class("hh-pad-on")
        else:
            self.pad_lbl.set_text("󰊵")
            pctx.add_class("hh-pad-off")
        self.sys_lbl.set_text(f"{net_ico}   󰁹 {bat}   {now}")
        self.qa_tele.set_text(f"Temp: {temp}  ·  RAM: {ram}  ·  Bat: {bat}")
        return True

    def _on_key_press(self, _, event):
        kv = event.keyval
        if kv in (Gdk.KEY_Left, Gdk.KEY_a, Gdk.KEY_h):
            self._select_index(self.selected_idx - 1)
            return True
        if kv in (Gdk.KEY_Right, Gdk.KEY_d, Gdk.KEY_l):
            self._select_index(self.selected_idx + 1)
            return True
        if kv in (Gdk.KEY_Return, Gdk.KEY_KP_Enter, Gdk.KEY_space):
            self.launch_selected()
            return True
        if kv in (Gdk.KEY_Tab, Gdk.KEY_y):
            self.toggle_qa()
            return True
        if kv == Gdk.KEY_Escape:
            if self.qa_open:
                self.toggle_qa()
            else:
                self.hide_home()
            return True
        return False

    def _gamepad_loop(self):
        try:
            lib = ctypes.CDLL("libevdev.so.2")
        except OSError:
            return

        class InputEvent(ctypes.Structure):
            _fields_ = [
                ("tv_sec", ctypes.c_long),
                ("tv_usec", ctypes.c_long),
                ("type", ctypes.c_uint16),
                ("code", ctypes.c_uint16),
                ("value", ctypes.c_int32),
            ]

        lib.libevdev_get_name.restype = ctypes.c_char_p
        BTN_SOUTH, BTN_EAST, BTN_NORTH, BTN_WEST = 0x130, 0x131, 0x134, 0x133
        BTN_SELECT, BTN_START = 0x13A, 0x13B
        EV_KEY, EV_ABS = 1, 3
        ABS_X, ABS_HAT0X = 0x00, 0x10

        while self._alive:
            best_fd = -1
            best_dev = None
            best_score = 0
            for path in sorted(glob.glob("/dev/input/event*")):
                try:
                    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
                except OSError:
                    continue
                dev = ctypes.c_void_p()
                if lib.libevdev_new_from_fd(fd, ctypes.byref(dev)) < 0:
                    os.close(fd)
                    continue
                name = (lib.libevdev_get_name(dev) or b"").decode(errors="ignore")
                score = 0
                if lib.libevdev_has_event_code(dev, EV_KEY, BTN_SOUTH) and lib.libevdev_has_event_code(dev, EV_ABS, ABS_X):
                    score = 20 if "X-Box 360" in name else 10
                if score > best_score:
                    if best_fd >= 0:
                        lib.libevdev_free(best_dev)
                        os.close(best_fd)
                    best_fd, best_dev, best_score = fd, dev, score
                else:
                    lib.libevdev_free(dev)
                    os.close(fd)

            if best_fd < 0:
                time.sleep(1.5)
                continue

            sel_down = False
            start_down = False
            last_nav = 0.0
            stick_dir = 0
            amin = lib.libevdev_get_abs_minimum(best_dev, ABS_X)
            amax = lib.libevdev_get_abs_maximum(best_dev, ABS_X)
            mid = (amin + amax) / 2.0
            half = max(1.0, (amax - amin) / 2.0)

            ev = InputEvent()
            while self._alive:
                rc = lib.libevdev_next_event(best_dev, 2, ctypes.byref(ev))
                if rc == -11:
                    now = time.monotonic()
                    if stick_dir != 0 and self.get_visible() and (now - last_nav) >= 0.22:
                        last_nav = now
                        GLib.idle_add(self._select_index, self.selected_idx + stick_dir)
                    time.sleep(0.02)
                    continue
                if rc < 0:
                    break

                if ev.type == EV_KEY:
                    if ev.code == BTN_SELECT:
                        sel_down = bool(ev.value)
                    elif ev.code == BTN_START:
                        start_down = bool(ev.value)
                    if sel_down and start_down and ev.value == 1:
                        GLib.idle_add(self.toggle_home)
                        continue
                    if not self.get_visible() or ev.value != 1:
                        continue
                    if ev.code == BTN_SOUTH:
                        GLib.idle_add(self.launch_selected)
                    elif ev.code == BTN_WEST:
                        GLib.idle_add(self.launch_game, self.games[0])
                    elif ev.code == BTN_NORTH:
                        GLib.idle_add(self.toggle_qa)
                    elif ev.code == BTN_EAST:
                        if self.qa_open:
                            GLib.idle_add(self.toggle_qa)
                        else:
                            GLib.idle_add(self.hide_home)
                elif ev.type == EV_ABS and self.get_visible():
                    if ev.code == ABS_HAT0X and ev.value != 0:
                        GLib.idle_add(self._select_index, self.selected_idx + ev.value)
                    elif ev.code == ABS_X:
                        norm = (ev.value - mid) / half
                        new_dir = -1 if norm < -0.55 else (1 if norm > 0.55 else 0)
                        if new_dir != 0 and new_dir != stick_dir:
                            last_nav = time.monotonic()
                            GLib.idle_add(self._select_index, self.selected_idx + new_dir)
                        stick_dir = new_dir

            lib.libevdev_free(best_dev)
            os.close(best_fd)


def main():
    ronan_common.load_themed_css(CSS)
    win = HandheldHome()

    def _on_sigusr1(*_):
        GLib.idle_add(win.toggle_home)

    signal.signal(signal.SIGUSR1, _on_sigusr1)
    ronan_common.install_sigterm_quit(
        lambda: (
            win._set_visible_flag(False),
            os.path.exists(PAUSE_FLAG) and os.remove(PAUSE_FLAG),
            Gtk.main_quit(),
        )
    )
    win.show_all()
    Gtk.main()
    win._set_visible_flag(False)


if __name__ == "__main__":
    main()
