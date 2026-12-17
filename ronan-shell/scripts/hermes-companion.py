#!/usr/bin/python3
"""Hermes 2D Companion & GUI Wrapper for ronan-shell (Niri + GTK3 + gtk-layer-shell)."""
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell  # noqa: E402

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)
import ronan_common  # noqa: E402

EXPR_DIR = os.path.expanduser("~/Pictures/expression")
HERMES_BIN = os.path.expanduser("~/.hermes/hermes-agent/.hermes/bin/hermes")
HERMES_DIR = os.path.expanduser("~/.hermes")
CONFIG_YAML = os.path.join(HERMES_DIR, "config.yaml")
GATEWAY_STATE = os.path.join(HERMES_DIR, "gateway_state.json")
STATE_DB = os.path.join(HERMES_DIR, "state.db")
SOUL_MD = os.path.join(HERMES_DIR, "SOUL.md")

POS_CACHE = os.path.join(ronan_common.CACHE_DIR, "hermes-pos.json")
LOCK_FILE = os.path.join(ronan_common.RUNTIME_DIR, "hermes-companion.lock")

SPRITE_SIZE = 230
BUBBLE_W = 395
BUBBLE_H = 340
DEFAULT_RIGHT = 22
DEFAULT_BOTTOM = 84

CSS = """
window.sprite-win {
  background-color: transparent;
}
.reopen-pill {
  background-color: rgba(40, 40, 40, 0.88);
  color: #fe8019;
  border: 1px solid rgba(254, 128, 25, 0.45);
  border-radius: 99px;
  min-width: 28px;
  min-height: 28px;
  padding: 2px 6px;
  font-size: 13px;
  font-weight: 700;
}
.reopen-pill:hover {
  background-color: rgba(254, 128, 25, 0.28);
  color: #ebdbb2;
}
window.bubble-win {
  background-color: transparent;
}
.bubble-card {
  background-color: rgba(32, 35, 36, 0.78);
  border: 1px solid rgba(254, 128, 25, 0.30);
  border-radius: 16px;
  padding: 10px 12px;
}
.bubble-header {
  padding-bottom: 4px;
}
.usage-bar {
  background-color: rgba(60, 56, 54, 0.50);
  border: 1px solid rgba(235, 219, 178, 0.08);
  border-radius: 8px;
  padding: 3px 8px;
}
.usage-lbl {
  color: #b8bb26;
  font-size: 10.5px;
  font-weight: 600;
}
.session-lbl {
  color: #d79921;
  font-size: 10.5px;
  font-weight: 700;
}
.bubble-title {
  color: #fe8019;
  font-size: 13px;
  font-weight: 700;
}
.expr-badge {
  background-color: rgba(142, 192, 124, 0.16);
  color: #8ec07c;
  border-radius: 99px;
  padding: 1px 8px;
  font-size: 10.5px;
  font-weight: 700;
}
.model-badge {
  color: #bdae93;
  font-size: 10.5px;
}
.hdr-btn {
  background-color: rgba(60, 56, 54, 0.55);
  color: #ebdbb2;
  border: 0;
  border-radius: 8px;
  min-width: 25px;
  min-height: 24px;
  padding: 0 6px;
  font-size: 11.5px;
  font-weight: 700;
}
.hdr-btn:hover {
  background-color: rgba(254, 128, 25, 0.26);
  color: #fabd2f;
}
.hdr-btn.active {
  background-color: rgba(254, 128, 25, 0.34);
  color: #fabd2f;
}
.msg-user {
  background-color: rgba(254, 128, 25, 0.20);
  border: 1px solid rgba(254, 128, 25, 0.28);
  border-radius: 12px;
  padding: 7px 10px;
  color: #ebdbb2;
  font-size: 12px;
}
.msg-ai {
  background-color: rgba(60, 56, 54, 0.65);
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 12px;
  padding: 8px 10px;
  color: #ebdbb2;
  font-size: 12px;
}
.msg-meta {
  color: #8ec07c;
  font-size: 10px;
  font-weight: 700;
}
.msg-tok {
  color: #b8bb26;
  font-size: 9.5px;
}
.mini-btn {
  background-color: rgba(80, 73, 69, 0.55);
  color: #d5c4a1;
  border: 0;
  border-radius: 6px;
  padding: 2px 7px;
  font-size: 10px;
}
.mini-btn:hover {
  background-color: rgba(254, 128, 25, 0.28);
  color: #ebdbb2;
}
.new-sess-btn {
  background-color: rgba(184, 187, 38, 0.18);
  color: #b8bb26;
  border: 1px solid rgba(184, 187, 38, 0.35);
  border-radius: 9px;
  padding: 6px 10px;
  font-size: 11.5px;
  font-weight: 700;
}
.new-sess-btn:hover {
  background-color: rgba(184, 187, 38, 0.30);
}
.sess-row {
  background-color: rgba(60, 56, 54, 0.52);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 9px;
  padding: 6px 9px;
}
.sess-row.current {
  border-color: rgba(254, 128, 25, 0.50);
  background-color: rgba(254, 128, 25, 0.16);
}
.chat-entry {
  background-color: rgba(60, 56, 54, 0.72);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.25);
  border-radius: 10px;
  padding: 6px 10px;
  font-size: 12px;
}
.send-btn {
  background-color: rgba(254, 128, 25, 0.28);
  color: #fabd2f;
  border: 1px solid rgba(254, 128, 25, 0.35);
  border-radius: 10px;
  padding: 0 12px;
  font-weight: 700;
}
.send-btn:hover {
  background-color: rgba(254, 128, 25, 0.44);
}
.cfg-card {
  background-color: rgba(60, 56, 54, 0.52);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 10px;
  padding: 8px 10px;
}
.cfg-title {
  color: #d79921;
  font-size: 11.5px;
  font-weight: 700;
}
.cfg-sub {
  color: #bdae93;
  font-size: 10.5px;
}
"""


def fmt_tokens(n):
    n = int(n or 0)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return str(n)


def fmt_cost(usd):
    if usd is None:
        return ""
    val = float(usd)
    if val <= 0:
        return "$0.00"
    if val < 0.01:
        return f"${val:.4f}"
    return f"${val:.3f}"


def toggle_existing_instance():
    ronan_common.ensure_dirs()
    if os.path.isfile(LOCK_FILE):
        try:
            with open(LOCK_FILE, "r", encoding="utf-8") as fh:
                old_pid = int(fh.read().strip())
            if old_pid != os.getpid() and os.path.isdir(f"/proc/{old_pid}"):
                os.kill(old_pid, signal.SIGTERM)
                return True
        except (OSError, ValueError):
            pass
    with open(LOCK_FILE, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    return False


def cleanup_lock():
    try:
        if os.path.isfile(LOCK_FILE):
            with open(LOCK_FILE, "r", encoding="utf-8") as fh:
                if fh.read().strip() == str(os.getpid()):
                    os.remove(LOCK_FILE)
    except OSError:
        pass


def load_expressions():
    exprs = {}
    if not os.path.isdir(EXPR_DIR):
        return exprs
    for fn in sorted(os.listdir(EXPR_DIR)):
        if fn.lower().endswith(".png"):
            name = os.path.splitext(fn)[0].lower()
            exprs[name] = os.path.join(EXPR_DIR, fn)
    return exprs


def read_gateway_running():
    if not os.path.isfile(GATEWAY_STATE):
        return False, "stopped"
    try:
        with open(GATEWAY_STATE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        state = str(data.get("gateway_state", "stopped"))
        pid = data.get("pid")
        alive = bool(pid and os.path.isdir(f"/proc/{pid}"))
        return (alive and state == "running"), state
    except (OSError, ValueError):
        return False, "unknown"


def read_model_config():
    model = "unknown"
    provider = "custom"
    if not os.path.isfile(CONFIG_YAML):
        return model, provider
    in_model = False
    try:
        with open(CONFIG_YAML, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if re.match(r"^model:\s*$", line):
                    in_model = True
                    continue
                if in_model:
                    if line and not line[0].isspace() and not line.startswith("#"):
                        break
                    m_def = re.match(r'^\s+default:\s*["\']?([^"\'#\n]+)', line)
                    if m_def:
                        model = m_def.group(1).strip()
                    m_prov = re.match(r'^\s+provider:\s*["\']?([^"\'#\n]+)', line)
                    if m_prov:
                        provider = m_prov.group(1).strip()
    except OSError:
        pass
    return model, provider


def read_sessions(limit=15):
    if not os.path.isfile(STATE_DB):
        return []
    out = []
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True, timeout=1.5)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT id, COALESCE(NULLIF(title, ''), id), COALESCE(model, ''),
                   COALESCE(message_count, 0),
                   COALESCE(input_tokens, 0), COALESCE(output_tokens, 0),
                   actual_cost_usd, estimated_cost_usd
            FROM sessions
            WHERE COALESCE(source, '') != 'subagent' AND COALESCE(hidden, 0) = 0
            ORDER BY COALESCE(last_activity_at, started_at, 0) DESC
            LIMIT ?
            """,
            (limit,),
        )
        for sid, title, model, mcnt, in_tok, out_tok, act_cost, est_cost in cur.fetchall():
            cost = act_cost if act_cost is not None else est_cost
            out.append(
                {
                    "id": str(sid),
                    "title": str(title)[:38],
                    "model": str(model),
                    "msg_count": int(mcnt),
                    "in_tok": int(in_tok),
                    "out_tok": int(out_tok),
                    "cost": cost,
                }
            )
        conn.close()
    except sqlite3.Error:
        pass
    return out


def read_session_stats(session_id):
    if not session_id or not os.path.isfile(STATE_DB):
        return None
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True, timeout=1.5)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT COALESCE(NULLIF(title, ''), id),
                   COALESCE(input_tokens, 0), COALESCE(output_tokens, 0),
                   actual_cost_usd, estimated_cost_usd
            FROM sessions WHERE id = ?
            """,
            (session_id,),
        )
        row = cur.fetchone()
        conn.close()
        if row:
            cost = row[3] if row[3] is not None else row[4]
            return {
                "title": str(row[0])[:24],
                "in_tok": int(row[1]),
                "out_tok": int(row[2]),
                "cost": cost,
            }
    except sqlite3.Error:
        pass
    return None


def read_session_messages(session_id, limit=24):
    if not session_id or not os.path.isfile(STATE_DB):
        return []
    msgs = []
    try:
        conn = sqlite3.connect(f"file:{STATE_DB}?mode=ro", uri=True, timeout=1.5)
        cur = conn.cursor()
        cur.execute(
            """
            SELECT role, content, token_count
            FROM messages
            WHERE session_id = ? AND role IN ('user', 'assistant') AND COALESCE(content, '') != ''
            ORDER BY id DESC LIMIT ?
            """,
            (session_id, limit),
        )
        rows = cur.fetchall()
        conn.close()
        for role, content, tok in reversed(rows):
            msgs.append((role, str(content), tok))
    except sqlite3.Error:
        pass
    return msgs


def strip_expr_tag(text):
    m = re.match(r"^\s*\[expr:([a-zA-Z0-9_-]+)\]\s*", text)
    if m:
        return m.group(1).lower(), text[m.end():].strip()
    return None, text


class HermesCompanion:
    def __init__(self):
        self.exprs = load_expressions()
        self.current_expr = "idle"
        self.pixbuf_cache = {}
        self.bubble_visible = True
        self.busy = False
        self.active_page = "chat"

        self.active_session_id = None
        self.session_title = "New Session"
        self.total_in_tok = 0
        self.total_out_tok = 0
        self.total_cost = 0.0

        pos = self._load_pos()
        self.margin_right = pos[0]
        self.margin_bottom = pos[1]

        self._drag_active = False
        self._drag_moved = False
        self._drag_start_x = 0.0
        self._drag_start_y = 0.0
        self._drag_start_r = self.margin_right
        self._drag_start_b = self.margin_bottom

        ronan_common.load_themed_css(CSS)

        self._build_sprite_window()
        self._build_bubble_window()
        self._sync_positions()
        self._update_usage_bar()

        gw_up, _ = read_gateway_running()
        start_expr = "idle" if gw_up else ("sleepy" if "sleepy" in self.exprs else "idle")
        self.set_expression(start_expr)
        self._append_ai_message(
            "Hai! Aku siap bantu. Ketik pertanyaan di bawah, klik 💬 untuk daftar/buat session baru, atau ⚙ untuk pengaturan.",
            start_expr,
        )

    def _load_pos(self):
        try:
            if os.path.isfile(POS_CACHE):
                with open(POS_CACHE, "r", encoding="utf-8") as fh:
                    d = json.load(fh)
                return max(8, int(d.get("right", DEFAULT_RIGHT))), max(8, int(d.get("bottom", DEFAULT_BOTTOM)))
        except (OSError, ValueError):
            pass
        return DEFAULT_RIGHT, DEFAULT_BOTTOM

    def _save_pos(self):
        try:
            ronan_common.ensure_dirs()
            with open(POS_CACHE, "w", encoding="utf-8") as fh:
                json.dump({"right": self.margin_right, "bottom": self.margin_bottom}, fh)
        except OSError:
            pass

    def _build_sprite_window(self):
        self.sprite_win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.sprite_win.get_style_context().add_class("sprite-win")
        self.sprite_win.set_decorated(False)
        self.sprite_win.set_app_paintable(True)
        visual = self.sprite_win.get_screen().get_rgba_visual()
        if visual is not None:
            self.sprite_win.set_visual(visual)

        GtkLayerShell.init_for_window(self.sprite_win)
        GtkLayerShell.set_layer(self.sprite_win, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_namespace(self.sprite_win, "ronan-hermes-sprite")
        GtkLayerShell.set_anchor(self.sprite_win, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_anchor(self.sprite_win, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_keyboard_mode(self.sprite_win, GtkLayerShell.KeyboardMode.NONE)

        overlay = Gtk.Overlay()
        self.sprite_img = Gtk.Image()
        self.sprite_img.set_size_request(SPRITE_SIZE, SPRITE_SIZE)

        ebox = Gtk.EventBox()
        ebox.set_visible_window(False)
        ebox.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        ebox.connect("button-press-event", self._on_sprite_press)
        ebox.connect("motion-notify-event", self._on_sprite_motion)
        ebox.connect("button-release-event", self._on_sprite_release)
        ebox.add(self.sprite_img)
        overlay.add(ebox)

        self.reopen_btn = Gtk.Button(label="<")
        self.reopen_btn.set_tooltip_text("Tampilkan bubble chat Hermes")
        self.reopen_btn.get_style_context().add_class("reopen-pill")
        self.reopen_btn.set_halign(Gtk.Align.START)
        self.reopen_btn.set_valign(Gtk.Align.START)
        self.reopen_btn.set_margin_top(8)
        self.reopen_btn.set_margin_start(4)
        self.reopen_btn.connect("clicked", lambda *_: self.set_bubble_visible(True))
        overlay.add_overlay(self.reopen_btn)

        self.sprite_win.add(overlay)
        self.sprite_win.show_all()
        self.reopen_btn.hide()

    def _build_bubble_window(self):
        self.bubble_win = Gtk.Window(type=Gtk.WindowType.TOPLEVEL)
        self.bubble_win.get_style_context().add_class("bubble-win")
        self.bubble_win.set_decorated(False)
        self.bubble_win.set_app_paintable(True)
        visual = self.bubble_win.get_screen().get_rgba_visual()
        if visual is not None:
            self.bubble_win.set_visual(visual)

        GtkLayerShell.init_for_window(self.bubble_win)
        GtkLayerShell.set_layer(self.bubble_win, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_namespace(self.bubble_win, "ronan-hermes-bubble")
        GtkLayerShell.set_anchor(self.bubble_win, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_anchor(self.bubble_win, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_keyboard_mode(self.bubble_win, GtkLayerShell.KeyboardMode.ON_DEMAND)
        self.bubble_win.set_size_request(BUBBLE_W, BUBBLE_H)

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        card.get_style_context().add_class("bubble-card")
        card.set_size_request(BUBBLE_W, BUBBLE_H)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        hdr.get_style_context().add_class("bubble-header")
        title = Gtk.Label(label="󰚩 Hermes")
        title.get_style_context().add_class("bubble-title")
        hdr.pack_start(title, False, False, 0)

        self.expr_lbl = Gtk.Label(label="idle")
        self.expr_lbl.get_style_context().add_class("expr-badge")
        hdr.pack_start(self.expr_lbl, False, False, 0)

        model_name, _prov = read_model_config()
        self.model_lbl = Gtk.Label(label=model_name)
        self.model_lbl.get_style_context().add_class("model-badge")
        self.model_lbl.set_ellipsize(3)
        hdr.pack_start(self.model_lbl, True, True, 2)

        self.new_btn = Gtk.Button(label="+")
        self.new_btn.set_tooltip_text("New Session percakapan baru")
        self.new_btn.get_style_context().add_class("hdr-btn")
        self.new_btn.connect("clicked", lambda *_: self.start_new_session())
        hdr.pack_end(self.new_btn, False, False, 0)

        self.sess_btn = Gtk.Button(label="💬")
        self.sess_btn.set_tooltip_text("Daftar Session percakapan")
        self.sess_btn.get_style_context().add_class("hdr-btn")
        self.sess_btn.connect("clicked", lambda *_: self._switch_page("sessions"))
        hdr.pack_end(self.sess_btn, False, False, 0)

        self.cfg_btn = Gtk.Button(label="⚙")
        self.cfg_btn.set_tooltip_text("Konfigurasi Hermes")
        self.cfg_btn.get_style_context().add_class("hdr-btn")
        self.cfg_btn.connect("clicked", lambda *_: self._switch_page("config"))
        hdr.pack_end(self.cfg_btn, False, False, 0)

        hide_btn = Gtk.Button(label=">")
        hide_btn.set_tooltip_text("Sembunyikan bubble percakapan")
        hide_btn.get_style_context().add_class("hdr-btn")
        hide_btn.connect("clicked", lambda *_: self.set_bubble_visible(False))
        hdr.pack_end(hide_btn, False, False, 0)

        close_btn = Gtk.Button(label="×")
        close_btn.set_tooltip_text("Tutup Hermes Companion")
        close_btn.get_style_context().add_class("hdr-btn")
        close_btn.connect("clicked", lambda *_: self.quit())
        hdr.pack_end(close_btn, False, False, 0)

        card.pack_start(hdr, False, False, 0)

        # Session & Token/Cost Bar
        ubar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        ubar.get_style_context().add_class("usage-bar")
        self.sess_name_lbl = Gtk.Label(label="New Session")
        self.sess_name_lbl.get_style_context().add_class("session-lbl")
        self.sess_name_lbl.set_ellipsize(3)
        self.sess_name_lbl.set_xalign(0.0)
        ubar.pack_start(self.sess_name_lbl, True, True, 0)

        self.usage_lbl = Gtk.Label(label="0 tok · $0.00")
        self.usage_lbl.get_style_context().add_class("usage-lbl")
        ubar.pack_end(self.usage_lbl, False, False, 0)
        card.pack_start(ubar, False, False, 0)

        # Stack: Chat vs Sessions vs Config
        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.stack.set_transition_duration(140)

        # --- Chat Page ---
        chat_page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.chat_scroll = Gtk.ScrolledWindow()
        self.chat_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.chat_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.chat_box.set_margin_end(4)
        self.chat_scroll.add(self.chat_box)
        chat_page.pack_start(self.chat_scroll, True, True, 0)

        input_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.entry = Gtk.Entry()
        self.entry.set_placeholder_text("Tanya Hermes...")
        self.entry.get_style_context().add_class("chat-entry")
        self.entry.connect("activate", lambda *_: self._on_send())
        input_row.pack_start(self.entry, True, True, 0)

        self.send_btn = Gtk.Button(label="Kirim")
        self.send_btn.get_style_context().add_class("send-btn")
        self.send_btn.connect("clicked", lambda *_: self._on_send())
        input_row.pack_start(self.send_btn, False, False, 0)
        chat_page.pack_start(input_row, False, False, 0)
        self.stack.add_named(chat_page, "chat")

        # --- Sessions Page ---
        self.sess_scroll = Gtk.ScrolledWindow()
        self.sess_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.sess_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.sess_scroll.add(self.sess_list_box)
        self.stack.add_named(self.sess_scroll, "sessions")

        # --- Config Page ---
        self.cfg_scroll = Gtk.ScrolledWindow()
        self.cfg_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.cfg_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.cfg_scroll.add(self.cfg_box)
        self.stack.add_named(self.cfg_scroll, "config")

        card.pack_start(self.stack, True, True, 0)
        self.bubble_win.add(card)
        self.bubble_win.show_all()

    def _sync_positions(self):
        GtkLayerShell.set_margin(self.sprite_win, GtkLayerShell.Edge.RIGHT, self.margin_right)
        GtkLayerShell.set_margin(self.sprite_win, GtkLayerShell.Edge.BOTTOM, self.margin_bottom)
        GtkLayerShell.set_margin(
            self.bubble_win, GtkLayerShell.Edge.RIGHT, self.margin_right + SPRITE_SIZE + 8
        )
        GtkLayerShell.set_margin(self.bubble_win, GtkLayerShell.Edge.BOTTOM, self.margin_bottom)

    def _on_sprite_press(self, _widget, event):
        if event.button != 1:
            return False
        self._drag_active = True
        self._drag_moved = False
        self._drag_start_x = event.x_root
        self._drag_start_y = event.y_root
        self._drag_start_r = self.margin_right
        self._drag_start_b = self.margin_bottom
        return True

    def _on_sprite_motion(self, _widget, event):
        if not self._drag_active:
            return False
        dx = event.x_root - self._drag_start_x
        dy = event.y_root - self._drag_start_y
        if abs(dx) > 4 or abs(dy) > 4:
            self._drag_moved = True
        if not self._drag_moved:
            return True
        mon = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        geom = mon.get_geometry() if mon else None
        max_r = (geom.width - SPRITE_SIZE - 16) if geom else 1400
        max_b = (geom.height - SPRITE_SIZE - 48) if geom else 800
        self.margin_right = max(8, min(max_r, int(self._drag_start_r - dx)))
        self.margin_bottom = max(8, min(max_b, int(self._drag_start_b - dy)))
        self._sync_positions()
        return True

    def _on_sprite_release(self, _widget, event):
        if event.button != 1:
            return False
        self._drag_active = False
        if self._drag_moved:
            self._save_pos()
        else:
            self.set_bubble_visible(not self.bubble_visible)
        return True

    def set_bubble_visible(self, visible):
        self.bubble_visible = visible
        if visible:
            self.bubble_win.show_all()
            self.reopen_btn.hide()
            self.entry.grab_focus()
        else:
            self.bubble_win.hide()
            self.reopen_btn.show()

    def set_expression(self, name):
        key = name.lower().strip()
        if key not in self.exprs:
            key = "idle" if "idle" in self.exprs else next(iter(self.exprs), "")
        if not key:
            return
        self.current_expr = key
        self.expr_lbl.set_text(key)
        if key not in self.pixbuf_cache:
            try:
                self.pixbuf_cache[key] = GdkPixbuf.Pixbuf.new_from_file_at_scale(
                    self.exprs[key], SPRITE_SIZE, SPRITE_SIZE, True
                )
            except GLib.Error:
                return
        self.sprite_img.set_from_pixbuf(self.pixbuf_cache[key])

    def _update_usage_bar(self):
        self.sess_name_lbl.set_text(self.session_title)
        tot = self.total_in_tok + self.total_out_tok
        cost_str = fmt_cost(self.total_cost)
        txt = f"{fmt_tokens(tot)} tok ({fmt_tokens(self.total_in_tok)}↑ {fmt_tokens(self.total_out_tok)}↓)"
        if cost_str:
            txt += f" · {cost_str}"
        self.usage_lbl.set_text(txt)

    def _scroll_chat_bottom(self):
        adj = self.chat_scroll.get_vadjustment()
        adj.set_value(max(0.0, adj.get_upper() - adj.get_page_size()))
        return False

    def _clear_chat(self):
        for child in self.chat_box.get_children():
            self.chat_box.remove(child)

    def _append_user_message(self, text):
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        row.get_style_context().add_class("msg-user")
        row.set_halign(Gtk.Align.END)
        lbl = Gtk.Label(label=text)
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(40)
        lbl.set_xalign(0.0)
        lbl.set_selectable(True)
        row.pack_start(lbl, False, False, 0)
        self.chat_box.pack_start(row, False, False, 0)
        self.chat_box.show_all()
        GLib.idle_add(self._scroll_chat_bottom)

    def _append_ai_message(self, text, expr, tok_info=""):
        row = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        row.get_style_context().add_class("msg-ai")
        row.set_halign(Gtk.Align.START)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        meta = Gtk.Label(label=f"Hermes · {expr}")
        meta.get_style_context().add_class("msg-meta")
        top.pack_start(meta, False, False, 0)

        if tok_info:
            tlbl = Gtk.Label(label=tok_info)
            tlbl.get_style_context().add_class("msg-tok")
            top.pack_start(tlbl, False, False, 0)

        copy_btn = Gtk.Button(label="Copy")
        copy_btn.get_style_context().add_class("mini-btn")
        copy_btn.connect(
            "clicked",
            lambda *_: Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).set_text(text, -1),
        )
        top.pack_end(copy_btn, False, False, 0)
        row.pack_start(top, False, False, 0)

        lbl = Gtk.Label(label=text)
        lbl.set_line_wrap(True)
        lbl.set_max_width_chars(42)
        lbl.set_xalign(0.0)
        lbl.set_selectable(True)
        row.pack_start(lbl, False, False, 0)

        self.chat_box.pack_start(row, False, False, 0)
        self.chat_box.show_all()
        GLib.idle_add(self._scroll_chat_bottom)

    def start_new_session(self):
        if self.busy:
            return
        self.active_session_id = None
        self.session_title = "New Session"
        self.total_in_tok = 0
        self.total_out_tok = 0
        self.total_cost = 0.0
        self._update_usage_bar()
        self._clear_chat()
        self.set_expression("happy" if "happy" in self.exprs else "idle")
        self._append_ai_message("Session baru dimulai! Ada yang bisa kubantu?", "happy")
        self._switch_page("chat", force=True)
        self.entry.grab_focus()

    def _load_session(self, sess):
        if self.busy:
            return
        self.active_session_id = sess["id"]
        self.session_title = sess["title"][:24]
        self.total_in_tok = sess["in_tok"]
        self.total_out_tok = sess["out_tok"]
        self.total_cost = sess["cost"] if sess["cost"] is not None else 0.0
        self._update_usage_bar()
        self._clear_chat()

        msgs = read_session_messages(sess["id"], limit=20)
        if not msgs:
            self._append_ai_message(f"Session '{sess['title']}' dimuat. Lanjutkan percakapan di bawah!", "idle")
        else:
            for role, content, tok in msgs:
                if role == "user":
                    self._append_user_message(content)
                else:
                    expr, clean = strip_expr_tag(content)
                    tok_s = f"{fmt_tokens(tok)} tok" if tok else ""
                    self._append_ai_message(clean, expr or "idle", tok_s)
        self.set_expression("idle")
        self._switch_page("chat", force=True)

    def _on_send(self):
        if self.busy:
            return
        prompt = self.entry.get_text().strip()
        if not prompt:
            return
        self.entry.set_text("")
        self._append_user_message(prompt)
        self.busy = True
        self.send_btn.set_sensitive(False)
        self.set_expression("thinking")
        threading.Thread(
            target=self._run_hermes_query,
            args=(prompt, self.active_session_id),
            daemon=True,
        ).start()

    def _run_hermes_query(self, prompt, session_id):
        avail = ", ".join(sorted(self.exprs.keys())) or "idle, happy, confused, surprised, smug"
        wrapped = (
            f"[System note: Start your response with exactly one tag `[expr:NAME]` "
            f"where NAME is one of ({avail}) matching your tone/emotion, followed by a concise helpful answer.]\n\n"
            f"{prompt}"
        )
        fd, usage_path = tempfile.mkstemp(prefix="hermes-usage-", suffix=".json")
        os.close(fd)

        cmd = [HERMES_BIN, "-z", wrapped, "--usage-file", usage_path]
        if session_id:
            cmd.extend(["--resume", session_id])

        try:
            proc = subprocess.run(cmd, text=True, capture_output=True, timeout=90)
            raw = proc.stdout.strip() or proc.stderr.strip() or "(Tidak ada output)"
            ok = proc.returncode == 0
        except (OSError, subprocess.SubprocessError) as exc:
            raw = f"Gagal menjalankan Hermes: {exc}"
            ok = False

        usage = {}
        try:
            if os.path.isfile(usage_path) and os.path.getsize(usage_path) > 0:
                with open(usage_path, "r", encoding="utf-8") as fh:
                    usage = json.load(fh)
        except (OSError, ValueError):
            pass
        finally:
            try:
                os.remove(usage_path)
            except OSError:
                pass

        q_in = int(usage.get("input_tokens") or usage.get("prompt_tokens") or 0)
        q_out = int(usage.get("output_tokens") or usage.get("completion_tokens") or 0)
        q_cost = usage.get("actual_cost_usd")
        if q_cost is None:
            q_cost = usage.get("estimated_cost_usd") or usage.get("cost_usd") or usage.get("cost")

        # Resolve newest session id if this started a new session
        new_sid = session_id or usage.get("session_id")
        if not new_sid:
            recent = read_sessions(limit=1)
            if recent:
                new_sid = recent[0]["id"]

        sess_stats = read_session_stats(new_sid) if new_sid else None

        expr = "idle" if ok else ("surprised" if "surprised" in self.exprs else "confused")
        parsed_expr, clean_text = strip_expr_tag(raw)
        if parsed_expr and parsed_expr in self.exprs:
            expr = parsed_expr

        tok_info = ""
        if q_in or q_out:
            tok_info = f"{fmt_tokens(q_in + q_out)} tok"
            if q_cost is not None and float(q_cost) > 0:
                tok_info += f" · {fmt_cost(q_cost)}"

        def _finish():
            self.busy = False
            self.send_btn.set_sensitive(True)
            if new_sid:
                self.active_session_id = new_sid
            if sess_stats:
                self.session_title = sess_stats["title"]
                self.total_in_tok = sess_stats["in_tok"]
                self.total_out_tok = sess_stats["out_tok"]
                self.total_cost = sess_stats["cost"] if sess_stats["cost"] is not None else 0.0
            else:
                self.total_in_tok += q_in
                self.total_out_tok += q_out
                if q_cost is not None:
                    self.total_cost += float(q_cost)
            self._update_usage_bar()
            self.set_expression(expr)
            self._append_ai_message(clean_text, expr, tok_info)
            return False

        GLib.idle_add(_finish)

    def _switch_page(self, page, force=False):
        if not force and self.active_page == page:
            page = "chat"
        self.active_page = page
        self.sess_btn.get_style_context().remove_class("active")
        self.cfg_btn.get_style_context().remove_class("active")
        if page == "sessions":
            self.sess_btn.get_style_context().add_class("active")
            self._populate_sessions_view()
        elif page == "config":
            self.cfg_btn.get_style_context().add_class("active")
            self._populate_config_view()
        self.stack.set_visible_child_name(page)

    def _populate_sessions_view(self):
        for child in self.sess_list_box.get_children():
            self.sess_list_box.remove(child)

        new_btn = Gtk.Button(label="＋  New Session Percakapan Baru")
        new_btn.get_style_context().add_class("new-sess-btn")
        new_btn.connect("clicked", lambda *_: self.start_new_session())
        self.sess_list_box.pack_start(new_btn, False, False, 0)

        sessions = read_sessions(limit=15)
        if not sessions:
            empty = Gtk.Label(label="Belum ada riwayat session.")
            empty.get_style_context().add_class("cfg-sub")
            self.sess_list_box.pack_start(empty, False, False, 0)
        else:
            for s in sessions:
                card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
                card.get_style_context().add_class("sess-row")
                if s["id"] == self.active_session_id:
                    card.get_style_context().add_class("current")

                info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
                t_lbl = Gtk.Label(label=s["title"])
                t_lbl.get_style_context().add_class("cfg-title")
                t_lbl.set_xalign(0.0)
                t_lbl.set_ellipsize(3)
                info.pack_start(t_lbl, False, False, 0)

                tot = s["in_tok"] + s["out_tok"]
                c_str = fmt_cost(s["cost"])
                sub = f"{s['msg_count']} msg · {fmt_tokens(tot)} tok"
                if c_str:
                    sub += f" · {c_str}"
                s_lbl = Gtk.Label(label=sub)
                s_lbl.get_style_context().add_class("cfg-sub")
                s_lbl.set_xalign(0.0)
                info.pack_start(s_lbl, False, False, 0)
                card.pack_start(info, True, True, 0)

                open_btn = Gtk.Button(label="Buka")
                open_btn.get_style_context().add_class("mini-btn")
                open_btn.connect("clicked", lambda _w, sess=s: self._load_session(sess))
                card.pack_end(open_btn, False, False, 0)

                tui_btn = Gtk.Button(label="TUI")
                tui_btn.set_tooltip_text("Lanjutkan session di Kitty")
                tui_btn.get_style_context().add_class("mini-btn")
                tui_btn.connect(
                    "clicked",
                    lambda _w, sid=s["id"]: subprocess.Popen(["kitty", "-e", HERMES_BIN, "--resume", sid]),
                )
                card.pack_end(tui_btn, False, False, 0)

                self.sess_list_box.pack_start(card, False, False, 0)
        self.sess_list_box.show_all()

    def _populate_config_view(self):
        for child in self.cfg_box.get_children():
            self.cfg_box.remove(child)

        gw_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        gw_card.get_style_context().add_class("cfg-card")
        _running, state = read_gateway_running()
        gw_lbl = Gtk.Label(label=f"Gateway Status: {state}")
        gw_lbl.get_style_context().add_class("cfg-title")
        gw_lbl.set_xalign(0.0)
        gw_card.pack_start(gw_lbl, False, False, 0)

        gw_btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for act in ("start", "stop", "restart"):
            b = Gtk.Button(label=act.capitalize())
            b.get_style_context().add_class("mini-btn")
            b.connect("clicked", lambda _w, a=act: self._run_gateway_action(a))
            gw_btns.pack_start(b, False, False, 0)
        gw_card.pack_start(gw_btns, False, False, 0)
        self.cfg_box.pack_start(gw_card, False, False, 0)

        m_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        m_card.get_style_context().add_class("cfg-card")
        model, provider = read_model_config()
        m_lbl = Gtk.Label(label=f"Model ({provider}):")
        m_lbl.get_style_context().add_class("cfg-title")
        m_lbl.set_xalign(0.0)
        m_card.pack_start(m_lbl, False, False, 0)

        m_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        m_entry = Gtk.Entry()
        m_entry.set_text(model)
        m_entry.get_style_context().add_class("chat-entry")
        m_row.pack_start(m_entry, True, True, 0)
        save_m = Gtk.Button(label="Simpan")
        save_m.get_style_context().add_class("mini-btn")
        save_m.connect("clicked", lambda *_: self._save_model(m_entry.get_text().strip()))
        m_row.pack_start(save_m, False, False, 0)
        m_card.pack_start(m_row, False, False, 0)
        self.cfg_box.pack_start(m_card, False, False, 0)

        q_card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        q_card.get_style_context().add_class("cfg-card")
        tui_btn = Gtk.Button(label="Buka Hermes TUI")
        tui_btn.get_style_context().add_class("mini-btn")
        tui_btn.connect(
            "clicked",
            lambda *_: subprocess.Popen(["kitty", "-e", HERMES_BIN, "chat", "--continue"]),
        )
        q_card.pack_start(tui_btn, False, False, 0)

        soul_btn = Gtk.Button(label="Edit SOUL.md")
        soul_btn.get_style_context().add_class("mini-btn")
        soul_btn.connect(
            "clicked",
            lambda *_: subprocess.Popen(["kitty", "-e", "nano", SOUL_MD]),
        )
        q_card.pack_start(soul_btn, False, False, 0)
        self.cfg_box.pack_start(q_card, False, False, 0)
        self.cfg_box.show_all()

    def _run_gateway_action(self, action):
        def _worker():
            subprocess.run([HERMES_BIN, "gateway", action], capture_output=True, timeout=15)
            GLib.idle_add(lambda: (self._populate_config_view(), False)[1])

        threading.Thread(target=_worker, daemon=True).start()

    def _save_model(self, model_name):
        if not model_name:
            return

        def _worker():
            subprocess.run([HERMES_BIN, "config", "set", "model.default", model_name], capture_output=True, timeout=10)
            GLib.idle_add(lambda: (self.model_lbl.set_text(model_name), self._populate_config_view(), False)[2])

        threading.Thread(target=_worker, daemon=True).start()

    def quit(self):
        cleanup_lock()
        Gtk.main_quit()


def main():
    if toggle_existing_instance():
        return
    app = HermesCompanion()
    signal.signal(signal.SIGTERM, lambda *_: GLib.idle_add(app.quit))
    signal.signal(signal.SIGINT, lambda *_: GLib.idle_add(app.quit))
    try:
        Gtk.main()
    finally:
        cleanup_lock()


if __name__ == "__main__":
    main()
