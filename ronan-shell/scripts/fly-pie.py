#!/usr/bin/python3
"""Ronan Shell Fly-Pie: clean radial wheel with 1:1 smooth drag & desktop persistence."""
import math
import os
import shlex
import signal
import sys

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Pango", "1.0")
gi.require_version("PangoCairo", "1.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango, PangoCairo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fly_pie_store
import ronan_common
import ronan_theme


HUB_R = 44.0
CYBER_ROOT_R = 26.0
CYBER_HUB_R = 32.0
CYBER_ITEM_R = 22.0
FONT_FAMILY = "JetBrainsMono Nerd Font"
BOTTOM_PILL_W = 254.0
BOTTOM_PILL_H = 26.0
BOTTOM_PILL_GAP = 14.0
_FLY_SCANLINE_PAT = None
_NODE_PAD = 18.0


def _get_fly_scanline_pat():
    global _FLY_SCANLINE_PAT
    if _FLY_SCANLINE_PAT is None:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, 2, 4)
        pcr = cairo.Context(surf)
        pcr.set_source_rgba(0.337, 0.831, 0.867, 0.05)
        pcr.rectangle(0, 0, 2, 1)
        pcr.fill()
        pat = cairo.SurfacePattern(surf)
        pat.set_extend(cairo.EXTEND_REPEAT)
        _FLY_SCANLINE_PAT = pat
    return _FLY_SCANLINE_PAT


def _chamfer_rect_path(cr, x, y, w, h, cut=6.0):
    c = min(cut, w * 0.25, h * 0.5)
    cr.new_path()
    cr.move_to(x + c, y)
    cr.line_to(x + w - c, y)
    cr.line_to(x + w, y + c)
    cr.line_to(x + w, y + h - c)
    cr.line_to(x + w - c, y + h)
    cr.line_to(x + c, y + h)
    cr.line_to(x, y + h - c)
    cr.line_to(x, y + c)
    cr.close_path()


def _ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    inv = 1.0 - t
    return 1.0 - inv * inv * inv


def _draw_text(cr, text, cx, cy, font_desc, rgba, max_w=None):
    layout = PangoCairo.create_layout(cr)
    layout.set_font_description(Pango.FontDescription.from_string(font_desc))
    layout.set_text(text, -1)
    if max_w is not None:
        layout.set_width(int(max_w * Pango.SCALE))
        layout.set_ellipsize(Pango.EllipsizeMode.END)
    layout.set_alignment(Pango.Alignment.CENTER)
    w, h = layout.get_pixel_size()
    cr.save()
    cr.set_source_rgba(*rgba)
    x = cx - (max_w / 2.0 if max_w is not None else w / 2.0)
    cr.move_to(x, cy - h / 2.0)
    PangoCairo.show_layout(cr, layout)
    cr.new_path()
    cr.restore()


class FlyPieWindow(Gtk.Window):
    def __init__(self, cyber_expanded=False, branch_idx=None, hidden=False):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")

        self._alive = True
        self._visible = False
        self.cfg = fly_pie_store.load_config()
        self.categories = self.cfg.get("categories", [])
        self._active_cat = None
        self._summoned = False
        self._cyber_open = bool(cyber_expanded)
        self._trail = []
        self._branch_idx = branch_idx

        # Wheel center in fixed fullscreen surface coordinates -> 1:1 cursor tracking!
        self._cx = float(self.cfg.get("pos_x", 768))
        self._cy = float(self.cfg.get("pos_y", 440))
        if self._cx < 200 and self._cy < 200:
            self._cx, self._cy = 768.0, 440.0
        self._cyber_hx = self._cx
        self._cyber_hy = self._cy

        self._hover_idx = None
        self._hover_hub = False
        self._hover_trail_idx = None
        self._hover_grip = False
        self._hover_cfg = False
        self._hover_pin = False
        self._hover_close = False
        self._grip_rect = (0, 0, 0, 0)
        self._cfg_rect = (0, 0, 0, 0)
        self._pin_rect = (0, 0, 0, 0)
        self._close_rect = (0, 0, 0, 0)

        self._ring_progress = 1.0
        self._slice_pops = []
        self._anim_timer = None
        self._preload_timer = None
        self._preload_queue = []
        self._last_tick_us = 0
        self._last_bbox = None
        self._pixbuf_cache = {}

        # Drag state (pure surface-local math + click-vs-drag threshold)
        self._dragging = False
        self._maybe_drag = False
        self._drag_start_x = 0.0
        self._drag_start_y = 0.0
        self._drag_off_x = 0.0
        self._drag_off_y = 0.0

        self.set_name("ronan-fly-pie")
        self.set_title("Ronan Shell Fly-Pie")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-fly-pie")
        for edge in (
            GtkLayerShell.Edge.TOP,
            GtkLayerShell.Edge.BOTTOM,
            GtkLayerShell.Edge.LEFT,
            GtkLayerShell.Edge.RIGHT,
        ):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_exclusive_zone(self, -1)

        self.area = Gtk.DrawingArea()
        self.area.add_events(
            Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
        )
        self.area.connect("draw", self._on_draw)
        self.area.connect("motion-notify-event", self._on_motion)
        self.area.connect("leave-notify-event", self._on_leave)
        self.area.connect("button-press-event", self._on_button_press)
        self.area.connect("button-release-event", self._on_button_release)
        self.area.connect("size-allocate", lambda *_: self._update_input_shape())
        self.add(self.area)

        self.connect("key-press-event", self._on_key_press)
        self.connect("realize", lambda *_: self._update_input_shape())
        self.connect("destroy", self._on_destroy)

        if self._is_cyber() and self._branch_idx is not None:
            idx = max(0, min(len(self.categories) - 1, int(self._branch_idx)))
            if self.categories:
                self._cyber_open = True
                self._enter_cyber_category(idx, animate=False)
        if not hidden:
            self._apply_layer_and_visibility()
        self._preload_pixbufs()

        ronan_common.unix_signal_add(signal.SIGUSR1, self._on_sigusr1_toggle)
        ronan_common.unix_signal_add(signal.SIGUSR2, self._on_sigusr2_reload)

    def _on_destroy(self, *_args):
        self._alive = False
        if self._anim_timer is not None:
            GLib.source_remove(self._anim_timer)
            self._anim_timer = None
        if self._preload_timer is not None:
            GLib.source_remove(self._preload_timer)
            self._preload_timer = None
        if os.path.isfile(fly_pie_store.FLY_PIE_PID_FILE):
            try:
                with open(fly_pie_store.FLY_PIE_PID_FILE, "r", encoding="utf-8") as fh:
                    if fh.read().strip() == str(os.getpid()):
                        os.remove(fly_pie_store.FLY_PIE_PID_FILE)
            except OSError:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    def _ensure_category_pixbufs(self, cat):
        if not cat:
            return
        icon_sz = 22 if self._is_cyber() else 26
        for item in cat.get("items", []):
            did = item.get("desktop_id")
            if item.get("type") == "app" and did and did not in self._pixbuf_cache:
                pix = fly_pie_store.load_item_pixbuf(item, size=icon_sz)
                if pix is not None:
                    self._pixbuf_cache[did] = pix

    def _preload_idle_step(self):
        if not self._alive or not self._preload_queue:
            self._preload_timer = None
            return False
        icon_sz = 22 if self._is_cyber() else 26
        active_id = self._active_cat.get("id") if self._active_cat is not None else None
        loaded_active = False
        for _ in range(4):
            if not self._preload_queue:
                break
            cid, item = self._preload_queue.pop(0)
            did = item.get("desktop_id")
            if did and did not in self._pixbuf_cache:
                pix = fly_pie_store.load_item_pixbuf(item, size=icon_sz)
                if pix is not None:
                    self._pixbuf_cache[did] = pix
                    if active_id is not None and cid == active_id:
                        loaded_active = True
        if loaded_active and self.get_realized():
            self._queue_dirty_redraw()
        if not self._preload_queue:
            self._preload_timer = None
            return False
        return True

    def _preload_pixbufs(self):
        if self._preload_timer is not None:
            GLib.source_remove(self._preload_timer)
            self._preload_timer = None
        self._pixbuf_cache.clear()
        if self._active_cat is not None:
            self._ensure_category_pixbufs(self._active_cat)
        self._preload_queue = []
        for cat in self.categories:
            cid = cat.get("id")
            for item in cat.get("items", []):
                did = item.get("desktop_id")
                if item.get("type") == "app" and did and did not in self._pixbuf_cache:
                    self._preload_queue.append((cid, item))
        if self._preload_queue:
            self._preload_timer = GLib.idle_add(self._preload_idle_step)

    def _is_cyber(self):
        return ronan_theme.get_theme().get("ui_style") == "cyber-hud"

    def _current_slices(self):
        if self._active_cat is None:
            return self.categories
        return self._active_cat.get("items", [])

    def _cyber_orbit_r(self, slices):
        n = max(1, len(slices))
        return min(max(86.0, (n * 54.0) / (2.0 * math.pi)), 104.0)

    def _cyber_hub_pos(self):
        if self._active_cat is None:
            return self._cx, self._cy
        return self._cyber_hx, self._cyber_hy

    def _cyber_child_positions(self, slices=None, progress=1.0):
        if slices is None:
            slices = self._current_slices()
        n = len(slices)
        if n == 0:
            return [], 86.0
        hx, hy = self._cyber_hub_pos()
        orbit_r = self._cyber_orbit_r(slices)
        step = (2.0 * math.pi) / n
        if self._trail:
            prev = self._trail[-1]
            back_ang = math.atan2(prev["y"] - hy, prev["x"] - hx)
            start_ang = back_ang + step / 2.0
        else:
            start_ang = -math.pi / 2.0
        pts = []
        for i in range(n):
            ang = start_ang + i * step
            tx = hx + math.cos(ang) * orbit_r * progress
            ty = hy + math.sin(ang) * orbit_r * progress
            pts.append((tx, ty, ang))
        return pts, orbit_r

    def _cyber_toolbar_pos(self):
        alloc = self.area.get_allocation()
        w = alloc.width if alloc.width > 10 else 1920
        h = alloc.height if alloc.height > 10 else 1200
        hx, hy = self._cyber_hub_pos()
        orbit_r = self._cyber_orbit_r(self._current_slices())
        px = min(max(12.0, hx - BOTTOM_PILL_W / 2.0), max(12.0, w - BOTTOM_PILL_W - 12.0))
        max_orb_y = hy + orbit_r + CYBER_ITEM_R + 24.0
        for node in self._trail:
            max_orb_y = max(max_orb_y, node["y"] + node["r"] + 22.0)
        py = min(max(12.0, max_orb_y + BOTTOM_PILL_GAP), max(12.0, h - BOTTOM_PILL_H - 12.0))
        return px, py

    def _ring_geometry(self):
        if self._is_cyber():
            if not self._cyber_open:
                return CYBER_ROOT_R, CYBER_ROOT_R
            orbit_r = self._cyber_orbit_r(self._current_slices())
            return orbit_r, orbit_r + CYBER_ITEM_R + 22.0
        slices = self._current_slices()
        n = max(1, len(slices))
        base_r = float(
            self.cfg.get("radius", 148)
            if self._active_cat is None
            else self.cfg.get("sub_radius", 136)
        )
        item_r = min(max(base_r, 144.0, (n * 56.0) / (2.0 * math.pi)), 220.0)
        outer_r = item_r + 42.0
        return item_r, outer_r

    def _clamp_center(self):
        alloc = self.area.get_allocation()
        if alloc.width < 400 or alloc.height < 400:
            return
        w, h = alloc.width, alloc.height
        if self._is_cyber():
            if not self._cyber_open:
                pad = CYBER_ROOT_R + 22.0
                self._cx = max(pad, min(max(pad, w - pad), self._cx))
                self._cy = max(pad, min(max(pad, h - pad - 24.0), self._cy))
                return
            _, outer_r = self._ring_geometry()
            pad_x = outer_r + 18.0
            pad_top = outer_r + 18.0
            pad_bot = outer_r + BOTTOM_PILL_GAP + BOTTOM_PILL_H + 30.0
            self._cx = max(pad_x, min(max(pad_x, w - pad_x), self._cx))
            self._cy = max(pad_top, min(max(pad_top, h - pad_bot), self._cy))
            if self._active_cat is not None:
                orbit_2 = self._cyber_orbit_r(self._current_slices())
                p2 = orbit_2 + CYBER_ITEM_R + 26.0
                self._cyber_hx = max(p2, min(max(p2, w - p2), self._cyber_hx))
                self._cyber_hy = max(p2, min(max(p2, h - p2 - BOTTOM_PILL_GAP - BOTTOM_PILL_H - 18.0), self._cyber_hy))
            return
        _, outer_r = self._ring_geometry()
        pad_x = outer_r + 22.0
        pad_top = outer_r + 44.0
        pad_bot = outer_r + BOTTOM_PILL_GAP + BOTTOM_PILL_H + 80.0
        self._cx = max(pad_x, min(max(pad_x, w - pad_x), self._cx))
        self._cy = max(pad_top, min(max(pad_top, h - pad_bot), self._cy))

    def _content_bbox(self):
        alloc = self.area.get_allocation()
        aw = alloc.width if alloc.width > 10 else 1920
        ah = alloc.height if alloc.height > 10 else 1200
        if self._is_cyber():
            if not self._cyber_open:
                r = CYBER_ROOT_R + 48.0
                return (
                    max(0.0, self._cx - r),
                    max(0.0, self._cy - r),
                    min(float(aw), r * 2.0 + 40.0),
                    min(float(ah), r * 2.0 + 48.0),
                )
            hx, hy = self._cyber_hub_pos()
            orbit_r = self._cyber_orbit_r(self._current_slices())
            margin = CYBER_ITEM_R + 46.0
            min_x = hx - orbit_r - margin
            min_y = hy - orbit_r - margin
            max_x = hx + orbit_r + margin
            max_y = hy + orbit_r + margin
            for node in self._trail:
                nr = node["r"] + 34.0
                min_x = min(min_x, node["x"] - nr)
                min_y = min(min_y, node["y"] - nr)
                max_x = max(max_x, node["x"] + nr)
                max_y = max(max_y, node["y"] + nr)
            px, py = self._cyber_toolbar_pos()
            min_x = min(min_x, px - 12.0)
            min_y = min(min_y, py - 12.0)
            max_x = max(max_x, px + BOTTOM_PILL_W + 12.0)
            max_y = max(max_y, py + BOTTOM_PILL_H + 12.0)
            x0 = max(0.0, min_x)
            y0 = max(0.0, min_y)
            x1 = min(float(aw), max_x)
            y1 = min(float(ah), max_y)
            return (x0, y0, max(1.0, x1 - x0), max(1.0, y1 - y0))

        _, outer_r = self._ring_geometry()
        pad = outer_r + 36.0
        x0 = max(0.0, self._cx - pad)
        y0 = max(0.0, self._cy - pad)
        x1 = min(float(aw), self._cx + pad)
        y1 = min(float(ah), self._cy + outer_r + BOTTOM_PILL_GAP + BOTTOM_PILL_H + 20.0)
        return (x0, y0, max(1.0, x1 - x0), max(1.0, y1 - y0))

    def _queue_dirty_redraw(self):
        alloc = self.area.get_allocation()
        if alloc.width <= 1 or alloc.height <= 1:
            return
        cur = self._content_bbox()
        if self._last_bbox is not None:
            lx, ly, lw, lh = self._last_bbox
            cx, cy, cw, ch = cur
            x0 = max(0, int(math.floor(min(lx, cx))) - 4)
            y0 = max(0, int(math.floor(min(ly, cy))) - 4)
            x1 = min(alloc.width, int(math.ceil(max(lx + lw, cx + cw))) + 4)
            y1 = min(alloc.height, int(math.ceil(max(ly + lh, cy + ch))) + 4)
        else:
            x0 = max(0, int(math.floor(cur[0])) - 4)
            y0 = max(0, int(math.floor(cur[1])) - 4)
            x1 = min(alloc.width, int(math.ceil(cur[0] + cur[2])) + 4)
            y1 = min(alloc.height, int(math.ceil(cur[1] + cur[3])) + 4)
        self._last_bbox = cur
        if x1 > x0 and y1 > y0:
            self.area.queue_draw_area(x0, y0, x1 - x0, y1 - y0)

    def _update_input_shape(self):
        if not self.get_realized():
            return
        if self._dragging:
            # While dragging, capture pointer anywhere on screen cleanly at 1:1 speed.
            self.input_shape_combine_region(None)
            return
        alloc = self.area.get_allocation()
        w, h = alloc.width, alloc.height
        if w <= 1 or h <= 1:
            return
        self._clamp_center()

        surf = cairo.ImageSurface(cairo.FORMAT_A1, w, h)
        cr = cairo.Context(surf)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_source_rgba(1, 1, 1, 1)

        if self._is_cyber():
            if not self._cyber_open:
                cr.arc(self._cx, self._cy, CYBER_ROOT_R + 12.0, 0, 2.0 * math.pi)
                cr.fill()
            else:
                hx, hy = self._cyber_hub_pos()
                cr.arc(hx, hy, CYBER_HUB_R + 8.0, 0, 2.0 * math.pi)
                cr.fill()
                for ox, oy, _ang in self._cyber_child_positions()[0]:
                    cr.arc(ox, oy, CYBER_ITEM_R + 16.0, 0, 2.0 * math.pi)
                    cr.fill()
                for node in self._trail:
                    cr.arc(node["x"], node["y"], node["r"] + 12.0, 0, 2.0 * math.pi)
                    cr.fill()
                px, py = self._cyber_toolbar_pos()
                cr.rectangle(int(px - 4), int(py - 3), int(BOTTOM_PILL_W + 8), int(BOTTOM_PILL_H + 6))
                cr.fill()
        else:
            _, outer_r = self._ring_geometry()
            r_mask = int(outer_r + 22)
            cr.arc(self._cx, self._cy, r_mask, 0, 2.0 * math.pi)
            cr.fill()
            px = int(self._cx - BOTTOM_PILL_W / 2.0 - 4)
            py = int(self._cy + outer_r + BOTTOM_PILL_GAP - 3)
            cr.rectangle(px, py, int(BOTTOM_PILL_W + 8), int(BOTTOM_PILL_H + 6))
            cr.fill()

        region = Gdk.cairo_region_create_from_surface(surf)
        self.input_shape_combine_region(region)

    def _apply_layer_and_visibility(self):
        pref_layer = self.cfg.get("layer", "top")
        target_layer = (
            GtkLayerShell.Layer.TOP
            if pref_layer == "top"
            else GtkLayerShell.Layer.BOTTOM
        )
        GtkLayerShell.set_layer(self, target_layer)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
        self._visible = True
        self.show_all()
        self._update_input_shape()

    def _hide_surface(self):
        self._visible = False
        self._cyber_open = False
        self._active_cat = None
        self._trail = []
        self._hover_idx = None
        self._hover_hub = False
        self._hover_trail_idx = None
        self._hover_grip = False
        self._hover_cfg = False
        self._hover_pin = False
        self._hover_close = False
        self._maybe_drag = False
        self._dragging = False
        self._ring_progress = 1.0
        self._slice_pops = []
        if self._anim_timer is not None:
            GLib.source_remove(self._anim_timer)
            self._anim_timer = None
        self.hide()

    def _pointer_center(self):
        try:
            display = Gdk.Display.get_default()
            seat = display.get_default_seat() if display is not None else None
            pointer = seat.get_pointer() if seat is not None else None
            if pointer is not None:
                _screen, px, py = pointer.get_position()
                return float(px), float(py)
        except Exception:
            pass
        return None

    def _show_from_summon(self):
        if self.cfg.get("trigger_mode", "cursor") == "cursor":
            pos = self._pointer_center()
            if pos is not None and (abs(pos[0]) > 1.0 or abs(pos[1]) > 1.0):
                self._cx, self._cy = pos
                self._cyber_hx, self._cyber_hy = pos
        self._cyber_open = False
        self._active_cat = None
        self._trail = []
        self._hover_idx = None
        self._hover_hub = False
        self._hover_trail_idx = None
        self._maybe_drag = False
        self._dragging = False
        self._apply_layer_and_visibility()
        self._queue_dirty_redraw()

    def _on_sigusr1_toggle(self):
        if self._visible:
            self._hide_surface()
        else:
            self._show_from_summon()
        return True

    def _on_sigusr2_reload(self):
        self.cfg = fly_pie_store.load_config()
        self.categories = self.cfg.get("categories", [])
        self._cx = float(self.cfg.get("pos_x", self._cx))
        self._cy = float(self.cfg.get("pos_y", self._cy))
        if self._active_cat is not None:
            cid = self._active_cat.get("id")
            self._active_cat = next((c for c in self.categories if c.get("id") == cid), None)
        self._preload_pixbufs()
        if self._visible:
            self._apply_layer_and_visibility()
        self._queue_dirty_redraw()
        return True

    def _start_anim_loop(self):
        if self._anim_timer is None:
            self._last_tick_us = GLib.get_monotonic_time()
            self._anim_timer = GLib.timeout_add(16, self._tick_anim)

    def _tick_anim(self):
        if not self._alive:
            self._anim_timer = None
            return False
        now_us = GLib.get_monotonic_time()
        dt = min(0.05, max(0.008, (now_us - self._last_tick_us) / 1_000_000.0))
        self._last_tick_us = now_us
        moving = False
        if self._ring_progress < 1.0:
            self._ring_progress = min(1.0, self._ring_progress + dt * 5.6)
            moving = True

        n = len(self._current_slices())
        if len(self._slice_pops) != n:
            self._slice_pops = [0.0] * n
        alpha_k = min(1.0, dt * 18.0)
        for i in range(n):
            target = 1.0 if (i == self._hover_idx and not self._dragging) else 0.0
            diff = target - self._slice_pops[i]
            if abs(diff) > 0.015:
                self._slice_pops[i] += diff * alpha_k
                moving = True
            else:
                self._slice_pops[i] = target

        self._queue_dirty_redraw()
        if not moving:
            self._anim_timer = None
            return False
        return True

    def _hit_test(self, x, y):
        if self._is_cyber():
            if not self._cyber_open:
                if math.hypot(x - self._cx, y - self._cy) <= CYBER_ROOT_R + 10.0:
                    return None, True, None
                return None, False, None

            for rect, tag in (
                (self._grip_rect, "grip"),
                (self._cfg_rect, "cfg"),
                (self._pin_rect, "pin"),
                (self._close_rect, "close"),
            ):
                rx, ry, rw, rh = rect
                if rx <= x <= rx + rw and ry <= y <= ry + rh:
                    return None, False, tag

            hx, hy = self._cyber_hub_pos()
            if math.hypot(x - hx, y - hy) <= CYBER_HUB_R + 4.0:
                return None, True, None

            for idx_k in range(len(self._trail) - 1, -1, -1):
                node = self._trail[idx_k]
                if math.hypot(x - node["x"], y - node["y"]) <= node["r"] + 8.0:
                    return None, False, f"trail:{idx_k}"

            for i, (ox, oy, _ang) in enumerate(self._cyber_child_positions()[0]):
                if math.hypot(x - ox, y - oy) <= CYBER_ITEM_R + 12.0:
                    return i, False, None
            return None, False, None

        for rect, tag in (
            (self._grip_rect, "grip"),
            (self._cfg_rect, "cfg"),
            (self._pin_rect, "pin"),
            (self._close_rect, "close"),
        ):
            rx, ry, rw, rh = rect
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                return None, False, tag

        dx = x - self._cx
        dy = y - self._cy
        dist = math.hypot(dx, dy)
        if dist <= HUB_R:
            return None, True, None

        _, outer_r = self._ring_geometry()
        if dist > outer_r + 12.0:
            return None, False, None

        slices = self._current_slices()
        n = len(slices)
        if n == 0:
            return None, False, None
        step = (2.0 * math.pi) / n
        ang = (math.atan2(dy, dx) + math.pi / 2.0 + step / 2.0) % (2.0 * math.pi)
        idx = min(n - 1, int(ang / step))
        return idx, False, None

    def _on_leave(self, *_args):
        if not self._dragging:
            self._hover_idx = None
            self._hover_hub = False
            self._hover_trail_idx = None
            self._hover_grip = False
            self._hover_cfg = False
            self._hover_pin = False
            self._hover_close = False
            self._start_anim_loop()
        return False

    def _on_motion(self, _widget, event):
        if self._maybe_drag and not self._dragging:
            if math.hypot(event.x - self._drag_start_x, event.y - self._drag_start_y) > 5.0:
                self._dragging = True
                self._maybe_drag = False
                self._hover_idx = None
                self._update_input_shape()
        if self._dragging:
            nx = event.x - self._drag_off_x
            ny = event.y - self._drag_off_y
            dx = nx - self._cx
            dy = ny - self._cy
            self._cx = nx
            self._cy = ny
            self._cyber_hx += dx
            self._cyber_hy += dy
            for node in self._trail:
                node["x"] += dx
                node["y"] += dy
            self._clamp_center()
            self._queue_dirty_redraw()
            return True

        idx, hub, pill_tag = self._hit_test(event.x, event.y)
        trail_idx = None
        if pill_tag and pill_tag.startswith("trail:"):
            trail_idx = int(pill_tag.split(":", 1)[1])
        h_grip = pill_tag == "grip"
        h_cfg = pill_tag == "cfg"
        h_pin = pill_tag == "pin"
        h_close = pill_tag == "close"
        if (
            idx != self._hover_idx
            or hub != self._hover_hub
            or trail_idx != self._hover_trail_idx
            or h_grip != self._hover_grip
            or h_cfg != self._hover_cfg
            or h_pin != self._hover_pin
            or h_close != self._hover_close
        ):
            self._hover_idx = idx
            self._hover_hub = hub
            self._hover_trail_idx = trail_idx
            self._hover_grip = h_grip
            self._hover_cfg = h_cfg
            self._hover_pin = h_pin
            self._hover_close = h_close
            self._start_anim_loop()
        return False

    def _on_button_press(self, _widget, event):
        if event.button == 3:
            if self._active_cat is not None:
                self._go_back()
            elif self._is_cyber() and self._cyber_open:
                self._collapse_cyber()
            else:
                self._open_settings()
            return True
        if event.button != 1:
            return False

        idx, hub, pill_tag = self._hit_test(event.x, event.y)
        if self._is_cyber():
            if pill_tag == "grip":
                self._dragging = True
                self._drag_off_x = event.x - self._cx
                self._drag_off_y = event.y - self._cy
                self._hover_idx = None
                self._update_input_shape()
                self._queue_dirty_redraw()
                return True
            if hub and (not self._cyber_open or self._active_cat is None):
                self._maybe_drag = True
                self._drag_start_x = event.x
                self._drag_start_y = event.y
                self._drag_off_x = event.x - self._cx
                self._drag_off_y = event.y - self._cy
                return True
            if pill_tag and pill_tag.startswith("trail:"):
                k = int(pill_tag.split(":", 1)[1])
                self._go_back(to_trail_idx=k)
                return True
        # Dedicated drag handles: bottom Move grip, OR center hub on main ring!
        elif pill_tag == "grip" or (hub and self._active_cat is None):
            self._dragging = True
            self._drag_off_x = event.x - self._cx
            self._drag_off_y = event.y - self._cy
            self._hover_idx = None
            self._update_input_shape()
            self._queue_dirty_redraw()
            return True

        if pill_tag == "cfg":
            self._open_settings()
            return True
        if pill_tag == "pin":
            self._toggle_pin_layer()
            return True
        if pill_tag == "close":
            self._hide_surface()
            return True
        if hub and self._active_cat is not None:
            self._go_back()
            return True
        if idx is not None:
            self._activate_slice(idx)
            return True
        return True

    def _on_button_release(self, _widget, event):
        if event.button == 1 and self._maybe_drag:
            self._maybe_drag = False
            if self._is_cyber():
                if not self._cyber_open:
                    self._cyber_open = True
                    self._trail = []
                    self._active_cat = None
                    self._ring_progress = 0.0
                    self._slice_pops = []
                    self._update_input_shape()
                    self._start_anim_loop()
                else:
                    self._collapse_cyber()
            return True
        if event.button == 1 and self._dragging:
            self._dragging = False
            self._update_input_shape()
            self.cfg["pos_x"] = int(round(self._cx))
            self.cfg["pos_y"] = int(round(self._cy))
            fly_pie_store.save_config(self.cfg)
            self._queue_dirty_redraw()
            return True
        return False

    def _collapse_cyber(self):
        self._cyber_open = False
        self._active_cat = None
        self._trail = []
        self._hover_idx = None
        self._hover_trail_idx = None
        self._ring_progress = 1.0
        self._slice_pops = []
        self._update_input_shape()
        self._queue_dirty_redraw()

    def _on_key_press(self, _widget, event):
        kv = event.keyval
        if kv == Gdk.KEY_Escape:
            if self._active_cat is not None:
                self._go_back()
            elif self._is_cyber() and self._cyber_open:
                self._collapse_cyber()
            elif self._summoned:
                self._summoned = False
                self._apply_layer_and_visibility()
            return True
        if kv == Gdk.KEY_BackSpace and self._active_cat is not None:
            self._go_back()
            return True
        if kv in (Gdk.KEY_s, Gdk.KEY_S):
            self._open_settings()
            return True
        if Gdk.KEY_1 <= kv <= Gdk.KEY_9:
            idx = kv - Gdk.KEY_1
            if idx < len(self._current_slices()):
                self._activate_slice(idx)
            return True
        return False

    def _pick_branch_hub_pos(self, ang, orbit_2):
        alloc = self.area.get_allocation()
        w = alloc.width if alloc.width > 400 else 1920.0
        h = alloc.height if alloc.height > 400 else 1200.0
        p2 = orbit_2 + CYBER_ITEM_R + 28.0
        max_x = max(p2, w - p2)
        max_y = max(p2, h - p2 - BOTTOM_PILL_GAP - BOTTOM_PILL_H - 18.0)
        branch_len = orbit_2 + 86.0
        to_center_ang = math.atan2(h / 2.0 - self._cy, w / 2.0 - self._cx)
        best = None
        best_dist = -1.0
        for cand_ang in (ang, to_center_ang, ang + math.pi, ang + math.pi / 2.0, ang - math.pi / 2.0):
            hx = max(p2, min(max_x, self._cx + math.cos(cand_ang) * branch_len))
            hy = max(p2, min(max_y, self._cy + math.sin(cand_ang) * branch_len))
            d = math.hypot(hx - self._cx, hy - self._cy)
            if d >= orbit_2 + 64.0:
                return hx, hy
            if d > best_dist:
                best_dist = d
                best = (hx, hy)
        return best or (self._cx, self._cy)

    def _enter_cyber_category(self, idx, animate=True):
        if idx < 0 or idx >= len(self.categories):
            return
        entry = self.categories[idx]
        self._ensure_category_pixbufs(entry)
        n = max(1, len(self.categories))
        step = (2.0 * math.pi) / n
        ang = -math.pi / 2.0 + idx * step
        orbit_2 = self._cyber_orbit_r(entry.get("items", []))
        self._cyber_hx, self._cyber_hy = self._pick_branch_hub_pos(ang, orbit_2)
        self._trail = [
            {
                "x": self._cx,
                "y": self._cy,
                "r": 21.0,
                "icon": "󰀻",
                "label": "ROOT",
                "color": None,
                "cat": None,
            }
        ]
        self._active_cat = entry
        self._hover_idx = None
        self._hover_trail_idx = None
        self._ring_progress = 0.0 if animate else 1.0
        self._slice_pops = [0.0] * len(entry.get("items", []))
        self._update_input_shape()
        if animate:
            self._start_anim_loop()
        else:
            self._queue_dirty_redraw()

    def _go_back(self, to_trail_idx=None):
        if self._is_cyber():
            if to_trail_idx is not None and to_trail_idx <= 0:
                self._trail = []
            elif self._trail:
                self._trail.pop()
            self._active_cat = None
            self._cyber_hx = self._cx
            self._cyber_hy = self._cy
        else:
            self._active_cat = None
        self._hover_idx = None
        self._hover_trail_idx = None
        self._ring_progress = 0.0
        self._slice_pops = []
        self._update_input_shape()
        self._start_anim_loop()

    def _activate_slice(self, idx):
        slices = self._current_slices()
        if idx < 0 or idx >= len(slices):
            return
        entry = slices[idx]
        if self._active_cat is None:
            if self._is_cyber():
                self._enter_cyber_category(idx, animate=True)
                return
            self._ensure_category_pixbufs(entry)
            self._active_cat = entry
            self._hover_idx = None
            self._ring_progress = 0.0
            self._slice_pops = []
            self._update_input_shape()
            self._start_anim_loop()
            return

        if entry.get("type") == "app":
            app_info = fly_pie_store.resolve_app_info(entry.get("desktop_id"))
            if app_info is not None:
                ronan_common.launch_desktop_app(app_info)
        elif entry.get("type") == "command":
            cmd = entry.get("command", "").strip()
            if cmd:
                try:
                    ronan_common.launch_detached(shlex.split(cmd))
                except ValueError:
                    pass

        if not self.cfg.get("persistent", True):
            self.destroy()
            return
        self._active_cat = None
        self._trail = []
        self._cyber_hx = self._cx
        self._cyber_hy = self._cy
        if self._is_cyber():
            self._cyber_open = False
        self._hover_idx = None
        self._hover_trail_idx = None
        self._update_input_shape()
        self._queue_dirty_redraw()

    def _toggle_pin_layer(self):
        cur = self.cfg.get("layer", "desktop")
        self.cfg["layer"] = "top" if cur == "desktop" else "desktop"
        fly_pie_store.save_config(self.cfg)
        self._summoned = False
        self._apply_layer_and_visibility()
        self.area.queue_draw()

    def _open_settings(self):
        if self._summoned:
            self._summoned = False
            self._apply_layer_and_visibility()
        ronan_common.launch_detached(
            ["/usr/bin/python3", os.path.expanduser("~/.config/ronan-shell/scripts/fly-pie-settings.py")]
        )

    def _draw_cyber_node_graph(self, cr, t, alpha, ring_e):
        deep_r, deep_g, deep_b = ronan_theme.hex_to_rgb_float(t["bg_deep"])
        txt_r, txt_g, txt_b = ronan_theme.hex_to_rgb_float(t["text"])
        sub_r, sub_g, sub_b = ronan_theme.hex_to_rgb_float(t["subtext"])
        acc_r, acc_g, acc_b = ronan_theme.hex_to_rgb_float(t["accent"])
        sec_r, sec_g, sec_b = ronan_theme.hex_to_rgb_float(t["secondary"])
        aq_r, aq_g, aq_b = ronan_theme.hex_to_rgb_float(t["aqua"])
        grn_r, grn_g, grn_b = ronan_theme.hex_to_rgb_float(t["green"])
        red_r, red_g, red_b = ronan_theme.hex_to_rgb_float(t["red"])

        if not self._cyber_open:
            cx, cy = self._cx, self._cy
            r = CYBER_ROOT_R
            hov = 1.0 if (self._hover_hub or self._dragging) else 0.0

            # Outer subtle cyber ring + cardinal reticle ticks
            cr.new_path()
            cr.arc(cx, cy, r + 6.0 + 2.0 * hov, 0, 2.0 * math.pi)
            cr.set_line_width(1.4)
            cr.set_source_rgba(aq_r, aq_g, aq_b, 0.34 + 0.42 * hov)
            cr.stroke()

            cr.set_line_width(1.5)
            cr.set_source_rgba(sec_r, sec_g, sec_b, 0.55 + 0.35 * hov)
            for ang in (0.0, math.pi / 2.0, math.pi, 1.5 * math.pi):
                cr.move_to(cx + math.cos(ang) * (r + 2.5), cy + math.sin(ang) * (r + 2.5))
                cr.line_to(cx + math.cos(ang) * (r + 8.5), cy + math.sin(ang) * (r + 8.5))
            cr.stroke()

            # Main single icon orb
            cr.new_path()
            cr.arc(cx, cy, r, 0, 2.0 * math.pi)
            cr.set_source_rgba(deep_r, deep_g, deep_b, 0.94)
            cr.fill_preserve()
            cr.set_line_width(2.0 + 0.6 * hov)
            cr.set_source_rgba(
                sec_r if hov else aq_r,
                sec_g if hov else aq_g,
                sec_b if hov else aq_b,
                0.96,
            )
            cr.stroke()

            # Inner segmented arc
            cr.set_line_width(1.1)
            cr.set_source_rgba(aq_r, aq_g, aq_b, 0.48)
            for s in range(4):
                a0 = s * (math.pi / 2.0) + 0.25
                a1 = (s + 1) * (math.pi / 2.0) - 0.25
                cr.new_path()
                cr.arc(cx, cy, r - 5.5, a0, a1)
                cr.stroke()
            cr.new_path()

            _draw_text(
                cr,
                "󰇜" if self._dragging else "󰀻",
                cx,
                cy,
                f"{FONT_FAMILY} 16",
                (sec_r, sec_g, sec_b, 1.0) if hov else (aq_r, aq_g, aq_b, 1.0),
            )
            if hov > 0.0:
                tip = "MOVE" if self._dragging else "FLY-PIE"
                bw, bh = 68.0, 17.0
                _chamfer_rect_path(cr, cx - bw / 2.0, cy + r + 11.0, bw, bh, cut=4.0)
                cr.set_source_rgba(deep_r, deep_g, deep_b, 0.88)
                cr.fill_preserve()
                cr.set_line_width(1.0)
                cr.set_source_rgba(aq_r, aq_g, aq_b, 0.65)
                cr.stroke()
                cr.new_path()
                _draw_text(cr, tip, cx, cy + r + 19.5, f"{FONT_FAMILY} Bold 6.5", (aq_r, aq_g, aq_b, 1.0))
            return False

        hx, hy = self._cyber_hub_pos()
        slices = self._current_slices()
        n = len(slices)
        pts, orbit_r = self._cyber_child_positions(slices, progress=ring_e)
        cat_hex = (
            self._active_cat.get("color", t["aqua"])
            if self._active_cat is not None
            else t["aqua"]
        )
        cat_r, cat_g, cat_b = fly_pie_store.hex_to_rgb(cat_hex)

        # 1. Ancestor branching connector traces (GNOME Fly-Pie trail)
        if self._trail:
            chain = [(nd["x"], nd["y"]) for nd in self._trail] + [(hx, hy)]
            for k in range(len(chain) - 1):
                x0, y0 = chain[k]
                tx, ty = chain[k + 1]
                if k == len(chain) - 2:
                    x1 = x0 + (tx - x0) * ring_e
                    y1 = y0 + (ty - y0) * ring_e
                else:
                    x1, y1 = tx, ty
                # Outer soft cyan halo -> mid beam -> electric ivory filament
                cr.set_line_cap(cairo.LINE_CAP_ROUND)
                cr.move_to(x0, y0)
                cr.line_to(x1, y1)
                cr.set_line_width(8.5)
                cr.set_source_rgba(aq_r, aq_g, aq_b, 0.18 * alpha)
                cr.stroke()

                cr.move_to(x0, y0)
                cr.line_to(x1, y1)
                cr.set_line_width(3.2)
                cr.set_source_rgba(cat_r, cat_g, cat_b, 0.80 * alpha)
                cr.stroke()

                cr.move_to(x0, y0)
                cr.line_to(x1, y1)
                cr.set_line_width(1.2)
                cr.set_source_rgba(sec_r, sec_g, sec_b, 0.94 * alpha)
                cr.stroke()

                # Midpoint cyber node pip
                mx, my = (x0 + x1) * 0.5, (y0 + y1) * 0.5
                cr.new_path()
                cr.move_to(mx, my - 4.0)
                cr.line_to(mx + 4.0, my)
                cr.line_to(mx, my + 4.0)
                cr.line_to(mx - 4.0, my)
                cr.close_path()
                cr.set_source_rgba(sec_r, sec_g, sec_b, 0.90 * alpha)
                cr.fill()
            cr.set_line_cap(cairo.LINE_CAP_BUTT)

        # 2. Subtle cyber orbit track ring
        cr.save()
        cr.set_dash([5.0, 5.0])
        cr.new_path()
        cr.arc(hx, hy, max(8.0, orbit_r * ring_e), 0, 2.0 * math.pi)
        cr.set_line_width(1.0)
        cr.set_source_rgba(aq_r, aq_g, aq_b, 0.22 * alpha)
        cr.stroke()
        cr.restore()

        # 3. Radial spokes from active hub to each child orb
        for i, (ox, oy, _ang) in enumerate(pts):
            pop = self._slice_pops[i] if i < len(self._slice_pops) else 0.0
            accent_hex = slices[i].get("color", cat_hex) if self._active_cat is None else cat_hex
            ar, ag, ab = fly_pie_store.hex_to_rgb(accent_hex)
            if pop > 0.05:
                cr.move_to(hx, hy)
                cr.line_to(ox, oy)
                cr.set_line_width(5.5)
                cr.set_source_rgba(ar, ag, ab, 0.24 * pop * alpha)
                cr.stroke()

                cr.move_to(hx, hy)
                cr.line_to(ox, oy)
                cr.set_line_width(2.2)
                cr.set_source_rgba(ar, ag, ab, 0.88 * alpha)
                cr.stroke()

                cr.move_to(hx, hy)
                cr.line_to(ox, oy)
                cr.set_line_width(0.9)
                cr.set_source_rgba(sec_r, sec_g, sec_b, 0.95 * alpha)
                cr.stroke()
            else:
                cr.move_to(hx, hy)
                cr.line_to(ox, oy)
                cr.set_line_width(1.3)
                cr.set_source_rgba(aq_r, aq_g, aq_b, 0.34 * alpha)
                cr.stroke()

        # 4. Ancestor trail circular orbs
        for k, node in enumerate(self._trail):
            nx, ny, nr = node["x"], node["y"], node["r"]
            nhov = 1.0 if self._hover_trail_idx == k else 0.0
            if nhov:
                cr.new_path()
                cr.arc(nx, ny, nr + 5.0, 0, 2.0 * math.pi)
                cr.set_line_width(1.6)
                cr.set_source_rgba(sec_r, sec_g, sec_b, 0.88 * alpha)
                cr.stroke()
            cr.new_path()
            cr.arc(nx, ny, nr, 0, 2.0 * math.pi)
            cr.set_source_rgba(deep_r, deep_g, deep_b, 0.94 * alpha)
            cr.fill_preserve()
            cr.set_line_width(2.2 if nhov else 1.7)
            cr.set_source_rgba(
                sec_r if nhov else aq_r,
                sec_g if nhov else aq_g,
                sec_b if nhov else aq_b,
                0.92 * alpha,
            )
            cr.stroke()
            cr.new_path()
            _draw_text(
                cr,
                "󰁍" if nhov else node.get("icon", "󰀻"),
                nx,
                ny,
                f"{FONT_FAMILY} 13",
                (sec_r, sec_g, sec_b, alpha) if nhov else (aq_r, aq_g, aq_b, alpha),
            )
            tlw, tlh = 50.0, 14.0
            tly = ny + nr + 2.0
            _chamfer_rect_path(cr, nx - tlw / 2.0, tly, tlw, tlh, cut=3.5)
            cr.set_source_rgba(deep_r, deep_g, deep_b, (0.90 if nhov else 0.84) * alpha)
            cr.fill_preserve()
            cr.set_line_width(1.2 if nhov else 0.9)
            cr.set_source_rgba(
                sec_r if nhov else aq_r,
                sec_g if nhov else aq_g,
                sec_b if nhov else aq_b,
                (0.92 if nhov else 0.55) * alpha,
            )
            cr.stroke()
            cr.new_path()
            _draw_text(
                cr,
                "BACK" if nhov else node.get("label", "ROOT"),
                nx,
                tly + tlh / 2.0,
                f"{FONT_FAMILY} Bold 6.5",
                (sec_r, sec_g, sec_b, alpha) if nhov else (txt_r, txt_g, txt_b, 0.96 * alpha),
                max_w=44.0,
            )

        # 5. Child circular icon orbs
        for i, entry in enumerate(slices):
            ox, oy, _ang = pts[i]
            pop = self._slice_pops[i] if i < len(self._slice_pops) else 0.0
            r_orb = CYBER_ITEM_R * (1.0 + 0.13 * pop)
            accent_hex = entry.get("color", cat_hex) if self._active_cat is None else cat_hex
            ar, ag, ab = fly_pie_store.hex_to_rgb(accent_hex)

            if pop > 0.02:
                cr.new_path()
                cr.arc(ox, oy, r_orb + 5.5, 0, 2.0 * math.pi)
                cr.set_source_rgba(ar, ag, ab, 0.16 * pop * alpha)
                cr.fill()
                cr.set_line_width(1.6)
                cr.set_source_rgba(sec_r, sec_g, sec_b, 0.88 * pop * alpha)
                for seg in (-0.35, math.pi - 0.35):
                    cr.new_path()
                    cr.arc(ox, oy, r_orb + 5.5, seg, seg + 0.70)
                    cr.stroke()

            cr.new_path()
            cr.arc(ox, oy, r_orb, 0, 2.0 * math.pi)
            tint = 0.25 * pop
            cr.set_source_rgba(
                deep_r + (ar - deep_r) * tint,
                deep_g + (ag - deep_g) * tint,
                deep_b + (ab - deep_b) * tint,
                0.94 * alpha,
            )
            cr.fill_preserve()
            cr.set_line_width(1.6 + 0.9 * pop)
            cr.set_source_rgba(
                ar if pop > 0.05 else aq_r,
                ag if pop > 0.05 else aq_g,
                ab if pop > 0.05 else aq_b,
                (0.76 + 0.24 * pop) * alpha,
            )
            cr.stroke()
            cr.new_path()

            if self._active_cat is None:
                _draw_text(
                    cr,
                    entry.get("icon", "󰀻"),
                    ox,
                    oy,
                    f"{FONT_FAMILY} 14",
                    (sec_r, sec_g, sec_b, alpha) if pop > 0.35 else (ar, ag, ab, alpha),
                )
                label_txt = entry.get("name", "Group")
            else:
                did = entry.get("desktop_id")
                pix = self._pixbuf_cache.get(did) if did else None
                if pix is not None:
                    pw, ph = pix.get_width(), pix.get_height()
                    cr.save()
                    cr.arc(ox, oy, r_orb - 4.0, 0, 2.0 * math.pi)
                    cr.clip()
                    Gdk.cairo_set_source_pixbuf(cr, pix, ox - pw / 2.0, oy - ph / 2.0)
                    cr.paint_with_alpha(alpha)
                    cr.restore()
                else:
                    _draw_text(
                        cr,
                        entry.get("icon", "󰀻"),
                        ox,
                        oy,
                        f"{FONT_FAMILY} 13",
                        (ar, ag, ab, alpha),
                    )
                label_txt = entry.get("label", "App")

            # Concise dark micro pill below orb
            lw, lh = 64.0, 14.0
            ly = oy + r_orb + 2.5
            _chamfer_rect_path(cr, ox - lw / 2.0, ly, lw, lh, cut=3.5)
            cr.set_source_rgba(deep_r, deep_g, deep_b, (0.80 + 0.14 * pop) * alpha)
            cr.fill_preserve()
            cr.set_line_width(0.8 + 0.4 * pop)
            cr.set_source_rgba(
                sec_r if pop > 0.2 else aq_r,
                sec_g if pop > 0.2 else aq_g,
                sec_b if pop > 0.2 else aq_b,
                (0.32 + 0.55 * pop) * alpha,
            )
            cr.stroke()
            cr.new_path()
            _draw_text(
                cr,
                label_txt,
                ox,
                ly + lh / 2.0,
                f"{FONT_FAMILY} Bold 6.5",
                (txt_r, txt_g, txt_b, alpha),
                max_w=58.0,
            )

        # 6. Active Center Hub orb
        hr = CYBER_HUB_R
        cr.new_path()
        cr.arc(hx, hy, hr + 5.5, 0, 2.0 * math.pi)
        cr.set_line_width(1.1)
        cr.set_source_rgba(aq_r, aq_g, aq_b, 0.36 * alpha)
        cr.stroke()
        cr.set_line_width(1.4)
        cr.set_source_rgba(sec_r, sec_g, sec_b, 0.65 * alpha)
        for ang in (0.0, math.pi / 2.0, math.pi, 1.5 * math.pi):
            cr.move_to(hx + math.cos(ang) * (hr + 2.0), hy + math.sin(ang) * (hr + 2.0))
            cr.line_to(hx + math.cos(ang) * (hr + 7.5), hy + math.sin(ang) * (hr + 7.5))
        cr.stroke()

        cr.new_path()
        cr.arc(hx, hy, hr, 0, 2.0 * math.pi)
        cr.set_source_rgba(deep_r, deep_g, deep_b, 0.95 * alpha)
        cr.fill_preserve()
        cr.set_line_width(2.3 if (self._hover_hub or self._dragging) else 1.8)
        cr.set_source_rgba(
            sec_r if (self._hover_hub or self._dragging) else aq_r,
            sec_g if (self._hover_hub or self._dragging) else aq_g,
            sec_b if (self._hover_hub or self._dragging) else aq_b,
            0.96 * alpha,
        )
        cr.stroke()
        cr.new_path()

        if self._dragging:
            _draw_text(cr, "MOVE", hx, hy - 5.0, f"{FONT_FAMILY} Bold 8", (sec_r, sec_g, sec_b, alpha))
            _draw_text(cr, "// DROP", hx, hy + 8.0, f"{FONT_FAMILY} 6.5", (aq_r, aq_g, aq_b, alpha))
        elif self._hover_idx is not None and self._hover_idx < n:
            hovered = slices[self._hover_idx]
            title = hovered.get("name") if self._active_cat is None else hovered.get("label", "")
            sub = f"// {len(hovered.get('items', []))}" if self._active_cat is None else "// RUN"
            _draw_text(cr, title or "", hx, hy - 5.0, f"{FONT_FAMILY} Bold 7", (sec_r, sec_g, sec_b, alpha), max_w=54.0)
            _draw_text(cr, sub, hx, hy + 8.0, f"{FONT_FAMILY} 6.5", (aq_r, aq_g, aq_b, alpha), max_w=54.0)
        elif self._hover_trail_idx is not None:
            _draw_text(cr, "󰁍 BACK", hx, hy - 5.0, f"{FONT_FAMILY} Bold 7.5", (sec_r, sec_g, sec_b, alpha))
            _draw_text(cr, "// ROOT", hx, hy + 8.0, f"{FONT_FAMILY} 6.5", (aq_r, aq_g, aq_b, alpha))
        elif self._active_cat is not None:
            _draw_text(cr, self._active_cat.get("name", ""), hx, hy - 5.0, f"{FONT_FAMILY} Bold 7", (sec_r, sec_g, sec_b, alpha), max_w=54.0)
            _draw_text(cr, "󰁍 BACK", hx, hy + 8.0, f"{FONT_FAMILY} 6.5", (aq_r, aq_g, aq_b, alpha))
        else:
            _draw_text(cr, "CYBER", hx, hy - 5.0, f"{FONT_FAMILY} Bold 7.5", (sec_r, sec_g, sec_b, alpha))
            _draw_text(cr, "HIDE" if self._hover_hub else f"{n} NODES", hx, hy + 8.0, f"{FONT_FAMILY} 6.5", (aq_r, aq_g, aq_b, alpha))

        # 7. Compact Cyber bottom pill toolbar
        pill_w, pill_h = BOTTOM_PILL_W, BOTTOM_PILL_H
        px, py = self._cyber_toolbar_pos()
        self._grip_rect = (px, py, 64.0, pill_h)
        self._cfg_rect = (px + 64.0, py, 78.0, pill_h)
        self._pin_rect = (px + 142.0, py, 82.0, pill_h)
        self._close_rect = (px + 224.0, py, 30.0, pill_h)

        _chamfer_rect_path(cr, px, py, pill_w, pill_h, cut=6.0)
        cr.set_source_rgba(deep_r, deep_g, deep_b, 0.90)
        cr.fill_preserve()
        cr.set_line_width(1.3)
        cr.set_source_rgba(aq_r, aq_g, aq_b, 0.65)
        cr.stroke()
        cr.set_line_width(1.0)
        cr.set_source_rgba(aq_r, aq_g, aq_b, 0.25)
        for div_x in (px + 64.0, px + 142.0, px + 224.0):
            cr.move_to(div_x, py + 5.0)
            cr.line_to(div_x, py + pill_h - 5.0)
        cr.stroke()
        cr.new_path()

        _draw_text(cr, "󰇜 Move", px + 34.0, py + pill_h / 2.0, f"{FONT_FAMILY} Bold 8",
                   (acc_r, acc_g, acc_b, 1.0) if (self._hover_grip or self._dragging) else (sub_r, sub_g, sub_b, 0.95))
        _draw_text(cr, "󰒓 Config", px + 104.0, py + pill_h / 2.0, f"{FONT_FAMILY} Bold 8",
                   (sec_r, sec_g, sec_b, 1.0) if self._hover_cfg else (txt_r, txt_g, txt_b, 0.95))
        is_top = self.cfg.get("layer", "top") == "top"
        _draw_text(cr, "󰒃 On Top" if is_top else "󰐃 Desktop", px + 182.0, py + pill_h / 2.0, f"{FONT_FAMILY} Bold 8",
                   (grn_r, grn_g, grn_b, 1.0) if (is_top or self._hover_pin) else (sub_r, sub_g, sub_b, 0.92))
        _draw_text(cr, "✕", px + 237.0, py + pill_h / 2.0, f"{FONT_FAMILY} Bold 9",
                   (red_r, red_g, red_b, 1.0) if self._hover_close else (sub_r, sub_g, sub_b, 0.85))
        return False

    def _on_draw(self, _widget, cr):
        self._clamp_center()

        # Pure transparent canvas — zero screen darkening!
        cr.save()
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0.0, 0.0, 0.0, 0.0)
        cr.paint()
        cr.restore()

        ring_e = _ease_out_cubic(self._ring_progress)
        alpha = 0.25 + 0.75 * ring_e
        t = ronan_theme.get_theme()
        if t.get("ui_style") == "cyber-hud":
            return self._draw_cyber_node_graph(cr, t, alpha, ring_e)

        scale = 0.88 + 0.12 * ring_e
        cx, cy = self._cx, self._cy
        item_r, outer_r = self._ring_geometry()
        slices = self._current_slices()
        n = len(slices)
        is_cyber = False
        deep_r, deep_g, deep_b = ronan_theme.hex_to_rgb_float(t["bg_deep"])
        surf_r, surf_g, surf_b = ronan_theme.hex_to_rgb_float(t["bg_surface"])
        base_r, base_g, base_b = ronan_theme.hex_to_rgb_float(t["bg_card"])
        txt_r, txt_g, txt_b = ronan_theme.hex_to_rgb_float(t["text"])
        sub_r, sub_g, sub_b = ronan_theme.hex_to_rgb_float(t["subtext"])
        acc_r, acc_g, acc_b = ronan_theme.hex_to_rgb_float(t["accent"])
        sec_r, sec_g, sec_b = ronan_theme.hex_to_rgb_float(t["secondary"])
        aq_r, aq_g, aq_b = ronan_theme.hex_to_rgb_float(t["aqua"])
        grn_r, grn_g, grn_b = ronan_theme.hex_to_rgb_float(t["green"])
        red_r, red_g, red_b = ronan_theme.hex_to_rgb_float(t["red"])

        cr.save()
        cr.translate(cx, cy)
        cr.scale(scale, scale)

        cat_hex = (
            self._active_cat.get("color", t["accent"])
            if self._active_cat is not None
            else t["accent"]
        )

        if is_cyber:
            # Outer tactical halo ring
            cr.new_path()
            cr.arc(0, 0, outer_r + 16.0, 0, 2.0 * math.pi)
            cr.set_source_rgba(deep_r, deep_g, deep_b, 0.36 * alpha)
            cr.fill()

            # 72 crisp radar degree ticks
            cr.set_line_width(1.0)
            for tk in range(72):
                ang = -math.pi / 2.0 + (2.0 * math.pi * tk / 72.0)
                major = (tk % 6) == 0
                r0 = outer_r + 10.0
                r1 = r0 + (6.0 if major else 3.0)
                if major:
                    cr.set_source_rgba(sec_r, sec_g, sec_b, 0.72 * alpha)
                else:
                    cr.set_source_rgba(aq_r, aq_g, aq_b, 0.36 * alpha)
                cr.move_to(math.cos(ang) * r0, math.sin(ang) * r0)
                cr.line_to(math.cos(ang) * r1, math.sin(ang) * r1)
                cr.stroke()

            # 4 curved outer targeting brackets at cardinal angles
            cr.set_line_width(2.0)
            cr.set_source_rgba(aq_r, aq_g, aq_b, 0.85 * alpha)
            for ang in (0.0, math.pi / 2.0, math.pi, 1.5 * math.pi):
                cr.new_path()
                cr.arc(0, 0, outer_r + 18.0, ang - 0.24, ang + 0.24)
                cr.stroke()
            cr.new_path()
        else:
            # Clean soft backing ring
            cr.new_path()
            cr.arc(0, 0, outer_r + 3.0, 0, 2.0 * math.pi)
            cr.set_source_rgba(surf_r, surf_g, surf_b, 0.38 * alpha)
            cr.fill()

        if n > 0:
            step = (2.0 * math.pi) / n
            gap_rad = min(0.088, 8.0 / max(1.0, item_r)) if is_cyber else min(0.048, 4.5 / max(1.0, item_r))
            for i, entry in enumerate(slices):
                pop = self._slice_pops[i] if i < len(self._slice_pops) else 0.0
                a_mid = -math.pi / 2.0 + i * step
                a0 = a_mid - step / 2.0 + gap_rad / 2.0
                a1 = a_mid + step / 2.0 - gap_rad / 2.0
                r_in = HUB_R + (9.0 if is_cyber else 6.0)
                r_out = outer_r + pop * 7.0

                accent_hex = entry.get("color", cat_hex) if self._active_cat is None else cat_hex
                ar, ag, ab = fly_pie_store.hex_to_rgb(accent_hex)

                # Always reset path before each wedge!
                cr.new_path()
                cr.arc(0, 0, r_out, a0, a1)
                cr.arc_negative(0, 0, r_in, a1, a0)
                cr.close_path()

                if is_cyber:
                    tint = 0.24 * pop
                    cr.set_source_rgba(
                        deep_r + (ar - deep_r) * tint,
                        deep_g + (ag - deep_g) * tint,
                        deep_b + (ab - deep_b) * tint,
                        (0.80 + 0.14 * pop) * alpha,
                    )
                    cr.fill_preserve()

                    cr.save()
                    cr.clip_preserve()
                    cr.set_source(_get_fly_scanline_pat())
                    cr.paint()
                    cr.restore()

                    cr.set_line_width(1.2 + 0.9 * pop)
                    cr.set_source_rgba(
                        ar if pop > 0.05 else aq_r,
                        ag if pop > 0.05 else aq_g,
                        ab if pop > 0.05 else aq_b,
                        (0.28 + 0.68 * pop) * alpha,
                    )
                    cr.stroke()

                    # Outer accent arc & inner cyan rim
                    cr.new_path()
                    cr.arc(0, 0, r_out - 2.0, a0 + 0.03, a1 - 0.03)
                    cr.set_line_width(2.2 + 1.5 * pop)
                    cr.set_source_rgba(ar, ag, ab, (0.45 + 0.55 * pop) * alpha)
                    cr.stroke()

                    cr.new_path()
                    cr.arc(0, 0, r_in + 1.5, a0 + 0.04, a1 - 0.04)
                    cr.set_line_width(1.0)
                    cr.set_source_rgba(aq_r, aq_g, aq_b, (0.28 + 0.45 * pop) * alpha)
                    cr.stroke()

                    if pop > 0.05:
                        # Lock-on outer ivory arc + radial laser line + corner pips
                        cr.new_path()
                        cr.arc(0, 0, outer_r + 10.5, a0, a1)
                        cr.set_line_width(2.0)
                        cr.set_source_rgba(sec_r, sec_g, sec_b, 0.92 * pop * alpha)
                        cr.stroke()

                        cr.set_line_width(1.5)
                        cr.set_source_rgba(sec_r, sec_g, sec_b, 0.85 * pop * alpha)
                        cr.move_to(math.cos(a_mid) * (HUB_R + 1.5), math.sin(a_mid) * (HUB_R + 1.5))
                        cr.line_to(math.cos(a_mid) * r_in, math.sin(a_mid) * r_in)
                        cr.stroke()

                        for corner_a in (a0, a1):
                            cr.new_path()
                            cr.arc(math.cos(corner_a) * r_out, math.sin(corner_a) * r_out, 2.0, 0, 2.0 * math.pi)
                            cr.set_source_rgba(sec_r, sec_g, sec_b, 0.95 * pop * alpha)
                            cr.fill()
                    cr.new_path()
                else:
                    # Keep hover background rich dark glass with 22% accent tint so text/icon stay sharp!
                    tint = 0.22 * pop
                    cr.set_source_rgba(
                        base_r + (ar - base_r) * tint,
                        base_g + (ag - base_g) * tint,
                        base_b + (ab - base_b) * tint,
                        (0.76 + 0.14 * pop) * alpha,
                    )
                    cr.fill_preserve()

                    cr.set_line_width(1.1 + 0.7 * pop)
                    cr.set_source_rgba(
                        ar if pop > 0.05 else txt_r,
                        ag if pop > 0.05 else txt_g,
                        ab if pop > 0.05 else txt_b,
                        (0.14 + 0.66 * pop) * alpha,
                    )
                    cr.stroke()

                    # Glowing outer rim arc
                    cr.new_path()
                    cr.arc(0, 0, r_out - 2.0, a0 + 0.03, a1 - 0.03)
                    cr.set_line_width(2.2 + 1.4 * pop)
                    cr.set_source_rgba(ar, ag, ab, (0.34 + 0.66 * pop) * alpha)
                    cr.stroke()
                    cr.new_path()

                r_cur = item_r + pop * 5.0
                ix = math.cos(a_mid) * r_cur
                iy = math.sin(a_mid) * r_cur

                if self._active_cat is None:
                    _draw_text(
                        cr,
                        entry.get("icon", "󰀻"),
                        ix,
                        iy - 10.0,
                        f"{FONT_FAMILY} 17",
                        (ar, ag, ab, alpha),
                    )
                    _draw_text(
                        cr,
                        entry.get("name", "Category"),
                        ix,
                        iy + 13.0,
                        f"{FONT_FAMILY} Bold 8",
                        (txt_r, txt_g, txt_b, alpha),
                        max_w=104.0,
                    )
                else:
                    did = entry.get("desktop_id")
                    pix = self._pixbuf_cache.get(did) if did else None
                    if pix is not None:
                        pw, ph = pix.get_width(), pix.get_height()
                        cr.save()
                        Gdk.cairo_set_source_pixbuf(cr, pix, ix - pw / 2.0, iy - 12.0 - ph / 2.0)
                        cr.paint_with_alpha(alpha)
                        cr.new_path()
                        cr.restore()
                    else:
                        _draw_text(
                            cr,
                            entry.get("icon", "󰀻"),
                            ix,
                            iy - 11.0,
                            f"{FONT_FAMILY} 16",
                            (ar, ag, ab, alpha),
                        )
                    _draw_text(
                        cr,
                        entry.get("label", "App"),
                        ix,
                        iy + 13.0,
                        f"{FONT_FAMILY} Bold 8",
                        (txt_r, txt_g, txt_b, alpha),
                        max_w=90.0,
                    )

        # Center Hub
        hr, hg, hb = fly_pie_store.hex_to_rgb(cat_hex)
        cr.new_path()
        cr.arc(0, 0, HUB_R, 0, 2.0 * math.pi)
        if is_cyber:
            cr.set_source_rgba(deep_r, deep_g, deep_b, 0.94 * alpha)
            cr.fill_preserve()
            cr.set_line_width(2.2 if (self._hover_hub or self._dragging) else 1.8)
            cr.set_source_rgba(
                sec_r if (self._hover_hub or self._dragging) else aq_r,
                sec_g if (self._hover_hub or self._dragging) else aq_g,
                sec_b if (self._hover_hub or self._dragging) else aq_b,
                0.92 * alpha,
            )
            cr.stroke()

            # Inner segmented reticle + 4 crosshair ticks
            seg_step = (2.0 * math.pi) / 8.0
            for s in range(8):
                sa0 = s * seg_step + 0.14
                sa1 = (s + 1) * seg_step - 0.14
                cr.new_path()
                cr.arc(0, 0, HUB_R - 5.5, sa0, sa1)
                cr.set_line_width(1.2)
                cr.set_source_rgba(
                    sec_r if s % 2 == 0 else aq_r,
                    sec_g if s % 2 == 0 else aq_g,
                    sec_b if s % 2 == 0 else aq_b,
                    0.52 * alpha,
                )
                cr.stroke()

            cr.set_line_width(1.4)
            cr.set_source_rgba(sec_r, sec_g, sec_b, 0.72 * alpha)
            for ang in (0.0, math.pi / 2.0, math.pi, 1.5 * math.pi):
                cr.move_to(math.cos(ang) * (HUB_R - 9.0), math.sin(ang) * (HUB_R - 9.0))
                cr.line_to(math.cos(ang) * (HUB_R - 2.0), math.sin(ang) * (HUB_R - 2.0))
            cr.stroke()
            cr.new_path()
        else:
            cr.set_source_rgba(surf_r, surf_g, surf_b, 0.90 * alpha)
            cr.fill_preserve()
            cr.set_line_width(2.0 if (self._hover_hub or self._dragging) else 1.4)
            cr.set_source_rgba(hr, hg, hb, (0.95 if (self._hover_hub or self._dragging) else 0.50) * alpha)
            cr.stroke()
            cr.new_path()

        if self._dragging:
            _draw_text(
                cr,
                "󰇜 MOVE" if is_cyber else "󰇜 Move",
                0,
                -5.0,
                f"{FONT_FAMILY} Bold 9.5",
                (sec_r, sec_g, sec_b, alpha) if is_cyber else (hr, hg, hb, alpha),
            )
            _draw_text(
                cr,
                "// RELEASE" if is_cyber else "Release to pin",
                0,
                11.0,
                f"{FONT_FAMILY} 7",
                (aq_r, aq_g, aq_b, alpha) if is_cyber else (sub_r, sub_g, sub_b, alpha),
            )
        elif self._hover_idx is not None and self._hover_idx < len(slices):
            hovered = slices[self._hover_idx]
            title = hovered.get("name") if self._active_cat is None else hovered.get("label", "")
            if is_cyber:
                sub = f"// {len(hovered.get('items', []))} NODES" if self._active_cat is None else "// LAUNCH"
            else:
                sub = f"{len(hovered.get('items', []))} apps" if self._active_cat is None else "Click to launch"
            _draw_text(
                cr,
                title or "",
                0,
                -6.0,
                f"{FONT_FAMILY} Bold 8.5",
                (sec_r, sec_g, sec_b, alpha) if is_cyber else (txt_r, txt_g, txt_b, alpha),
                max_w=72.0,
            )
            _draw_text(
                cr,
                sub,
                0,
                11.0,
                f"{FONT_FAMILY} 7",
                (aq_r, aq_g, aq_b, alpha) if is_cyber else (hr, hg, hb, alpha),
                max_w=72.0,
            )
        elif self._active_cat is not None:
            _draw_text(
                cr,
                "󰁍 BACK" if is_cyber else "󰁍 Back",
                0,
                -6.0,
                f"{FONT_FAMILY} Bold 9.5",
                (sec_r, sec_g, sec_b, alpha) if is_cyber else (hr, hg, hb, alpha),
            )
            _draw_text(
                cr,
                self._active_cat.get("name", ""),
                0,
                11.0,
                f"{FONT_FAMILY} 7",
                (aq_r, aq_g, aq_b, alpha) if is_cyber else (sub_r, sub_g, sub_b, alpha),
                max_w=72.0,
            )
        else:
            _draw_text(
                cr,
                "CYBER-PIE" if is_cyber else "Fly-Pie",
                0,
                -6.0,
                f"{FONT_FAMILY} Bold 8.5" if is_cyber else f"{FONT_FAMILY} Bold 9.5",
                (sec_r, sec_g, sec_b, alpha) if is_cyber else (txt_r, txt_g, txt_b, alpha),
            )
            _draw_text(
                cr,
                ("// DRAG HUB" if self._hover_hub else f"// {len(slices)} NODES")
                if is_cyber
                else ("Drag hub" if self._hover_hub else f"{len(slices)} groups"),
                0,
                11.0,
                f"{FONT_FAMILY} 7",
                (aq_r, aq_g, aq_b, alpha) if is_cyber else (hr, hg, hb, alpha),
            )

        cr.restore()

        # Bottom compact toolbar: [ 󰇜 Move | 󰒓 Config | 󰒃 On Top | ✕ ]
        pill_w, pill_h = BOTTOM_PILL_W, BOTTOM_PILL_H
        px = cx - pill_w / 2.0
        py = cy + outer_r + BOTTOM_PILL_GAP
        self._grip_rect = (px, py, 64.0, pill_h)
        self._cfg_rect = (px + 64.0, py, 78.0, pill_h)
        self._pin_rect = (px + 142.0, py, 82.0, pill_h)
        self._close_rect = (px + 224.0, py, 30.0, pill_h)

        cr.save()
        if is_cyber:
            _chamfer_rect_path(cr, px, py, pill_w, pill_h, cut=6.0)
            cr.set_source_rgba(deep_r, deep_g, deep_b, 0.88)
            cr.fill_preserve()
            cr.set_line_width(1.2)
            cr.set_source_rgba(aq_r, aq_g, aq_b, 0.55)
            cr.stroke()

            cr.set_line_width(1.2)
            cr.set_source_rgba(sec_r, sec_g, sec_b, 0.55)
            cr.move_to(px + 8.0, py + 0.8)
            cr.line_to(px + pill_w - 8.0, py + 0.8)
            cr.stroke()

            cr.set_line_width(1.0)
            cr.set_source_rgba(aq_r, aq_g, aq_b, 0.25)
            for div_x in (px + 64.0, px + 142.0, px + 224.0):
                cr.move_to(div_x, py + 5.0)
                cr.line_to(div_x, py + pill_h - 5.0)
            cr.stroke()
            cr.new_path()
        else:
            r = pill_h / 2.0
            cr.new_path()
            cr.arc(px + pill_w - r, py + r, r, -math.pi / 2.0, math.pi / 2.0)
            cr.arc(px + r, py + r, r, math.pi / 2.0, 3.0 * math.pi / 2.0)
            cr.close_path()
            cr.set_source_rgba(surf_r, surf_g, surf_b, 0.84)
            cr.fill_preserve()
            cr.set_line_width(1.1)
            cr.set_source_rgba(acc_r, acc_g, acc_b, 0.34)
            cr.stroke()
            cr.new_path()

        _draw_text(
            cr,
            "󰇜 Move",
            px + 34.0,
            py + pill_h / 2.0,
            f"{FONT_FAMILY} Bold 8",
            (acc_r, acc_g, acc_b, 1.0)
            if (self._hover_grip or self._dragging)
            else (sub_r, sub_g, sub_b, 0.95),
        )
        _draw_text(
            cr,
            "󰒓 Config",
            px + 104.0,
            py + pill_h / 2.0,
            f"{FONT_FAMILY} Bold 8",
            (sec_r, sec_g, sec_b, 1.0)
            if self._hover_cfg
            else (txt_r, txt_g, txt_b, 0.95),
        )
        is_top = self.cfg.get("layer", "top") == "top"
        pin_lbl = "󰒃 On Top" if is_top else "󰐃 Desktop"
        _draw_text(
            cr,
            pin_lbl,
            px + 182.0,
            py + pill_h / 2.0,
            f"{FONT_FAMILY} Bold 8",
            (grn_r, grn_g, grn_b, 1.0)
            if (is_top or self._hover_pin)
            else (sub_r, sub_g, sub_b, 0.92),
        )
        _draw_text(
            cr,
            "✕",
            px + 237.0,
            py + pill_h / 2.0,
            f"{FONT_FAMILY} Bold 9",
            (red_r, red_g, red_b, 1.0)
            if self._hover_close
            else (sub_r, sub_g, sub_b, 0.85),
        )
        cr.restore()
        return False


def main():
    expanded = "--expanded" in sys.argv
    hidden = "--hidden" in sys.argv and not expanded
    branch_idx = None
    if "--branch" in sys.argv:
        try:
            pos = sys.argv.index("--branch")
            branch_idx = int(sys.argv[pos + 1])
            expanded = True
        except (IndexError, ValueError):
            branch_idx = 0
            expanded = True

    # Toggle a resident instance instead of spawning duplicate Python processes.
    if not expanded:
        if hidden:
            if fly_pie_store.signal_fly_pie(signal.SIGUSR2):
                return 0
        elif fly_pie_store.signal_fly_pie(signal.SIGUSR1):
            return 0
    else:
        fly_pie_store.signal_fly_pie(signal.SIGTERM)
        import time
        time.sleep(0.08)

    ronan_common.ensure_dirs()
    ronan_common.install_sigterm_quit()
    _win = FlyPieWindow(cyber_expanded=expanded, branch_idx=branch_idx, hidden=hidden)
    with open(fly_pie_store.FLY_PIE_PID_FILE, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    Gtk.main()
    try:
        _win.destroy()
    except Exception:
        pass
    try:
        if os.path.isfile(fly_pie_store.FLY_PIE_PID_FILE):
            with open(fly_pie_store.FLY_PIE_PID_FILE, "r", encoding="utf-8") as fh:
                if fh.read().strip() == str(os.getpid()):
                    os.remove(fly_pie_store.FLY_PIE_PID_FILE)
    except OSError:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
