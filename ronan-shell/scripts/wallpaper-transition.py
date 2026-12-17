#!/usr/bin/python3
"""60fps zero-idle-RAM Cairo wallpaper transition engine for Niri (Layer.BACKGROUND)."""
import argparse
import math
import os
import signal
import subprocess
import sys
import time

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common

EFFECTS = ("radial", "wipe", "bloom", "zoom")


def _parse_hex(hx):
    s = (hx or "").strip().lstrip("#")
    if len(s) != 6:
        return (0.22, 0.60, 1.0)
    try:
        return (int(s[0:2], 16) / 255.0, int(s[2:4], 16) / 255.0, int(s[4:6], 16) / 255.0)
    except ValueError:
        return (0.22, 0.60, 1.0)


def _next_effect():
    idx_file = os.path.join(ronan_common.RUNTIME_DIR, "wp-fx.idx")
    idx = 0
    try:
        with open(idx_file, "r", encoding="utf-8") as fh:
            idx = (int(fh.read().strip()) + 1) % len(EFFECTS)
    except (OSError, ValueError):
        idx = 0
    try:
        os.makedirs(ronan_common.RUNTIME_DIR, exist_ok=True)
        with open(idx_file, "w", encoding="utf-8") as fh:
            fh.write(f"{idx}\n")
    except OSError:
        pass
    return EFFECTS[idx], idx


def _render_fill_surface(path, width, height, scale_factor):
    """Decode and aspect-fill scale an image matching `swaybg -m fill` onto a Cairo surface."""
    pw = max(1, int(round(width * scale_factor)))
    ph = max(1, int(round(height * scale_factor)))
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, pw, ph)
    surf.set_device_scale(scale_factor, scale_factor)
    cr = cairo.Context(surf)
    cr.set_source_rgb(0.05, 0.06, 0.08)
    cr.paint()

    if not path or not os.path.isfile(path):
        return surf
    try:
        pb = GdkPixbuf.Pixbuf.new_from_file(path)
    except GLib.Error:
        return surf
    iw, ih = pb.get_width(), pb.get_height()
    if iw <= 0 or ih <= 0:
        return surf

    s = max(pw / iw, ph / ih)
    sw = max(pw, int(round(iw * s)))
    sh = max(ph, int(round(ih * s)))
    scaled = pb.scale_simple(sw, sh, GdkPixbuf.InterpType.BILINEAR)
    if scaled is None:
        return surf

    cr.save()
    cr.scale(1.0 / scale_factor, 1.0 / scale_factor)
    ox = (pw - sw) / 2.0
    oy = (ph - sh) / 2.0
    Gdk.cairo_set_source_pixbuf(cr, scaled, ox, oy)
    cr.paint()
    cr.restore()
    return surf


def _kill_previous_instance():
    pid_file = os.path.join(ronan_common.RUNTIME_DIR, "wp-transition.pid")
    if os.path.isfile(pid_file):
        try:
            with open(pid_file, "r", encoding="utf-8") as fh:
                old_pid = int(fh.read().strip())
            if old_pid > 0 and old_pid != os.getpid():
                os.kill(old_pid, signal.SIGTERM)
                time.sleep(0.05)
        except (OSError, ValueError):
            pass
    os.makedirs(ronan_common.RUNTIME_DIR, exist_ok=True)
    with open(pid_file, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))


def _cleanup_pid():
    pid_file = os.path.join(ronan_common.RUNTIME_DIR, "wp-transition.pid")
    try:
        if os.path.isfile(pid_file):
            with open(pid_file, "r", encoding="utf-8") as fh:
                if fh.read().strip() == str(os.getpid()):
                    os.remove(pid_file)
    except OSError:
        pass


class TransitionWindow(Gtk.Window):
    def __init__(self, old_path, new_path, effect, fx_idx, accent_rgb, duration_ms):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.old_path = old_path
        self.new_path = new_path
        self.effect = effect
        self.fx_idx = fx_idx
        self.accent_rgb = accent_rgb
        self.duration_sec = max(0.25, duration_ms / 1000.0)

        self.surf_old = None
        self.surf_new = None
        self.width = 0
        self.height = 0
        self.t = 0.0
        self.start_ts = None
        self.done_handoff = False
        self.timer_id = None

        self.set_decorated(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_app_paintable(True)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-wp-transition")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.BACKGROUND)
        for edge in (
            GtkLayerShell.Edge.TOP,
            GtkLayerShell.Edge.BOTTOM,
            GtkLayerShell.Edge.LEFT,
            GtkLayerShell.Edge.RIGHT,
        ):
            GtkLayerShell.set_anchor(self, edge, True)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self.area = Gtk.DrawingArea()
        self.area.connect("draw", self._on_draw)
        self.add(self.area)

    def start(self):
        self.show_all()
        self.timer_id = GLib.timeout_add(16, self._tick)

    def _ensure_surfaces(self, w, h):
        if self.surf_new is not None and self.width == w and self.height == h:
            return
        self.width, self.height = w, h
        sf = max(1, self.get_scale_factor())
        self.surf_old = _render_fill_surface(self.old_path, w, h, sf)
        self.surf_new = _render_fill_surface(self.new_path, w, h, sf)

    def _tick(self):
        if self.start_ts is None:
            self.start_ts = time.monotonic()
            self.t = 0.0
        else:
            elapsed = time.monotonic() - self.start_ts
            self.t = min(1.0, elapsed / self.duration_sec)
        self.area.queue_draw()
        if self.t >= 1.0:
            self.timer_id = None
            if not self.done_handoff:
                self.done_handoff = True
                self._spawn_new_swaybg()
            return False
        return True

    def _spawn_new_swaybg(self):
        old_pids = []
        out = ronan_common.run_output("pgrep", "-u", str(os.getuid()), "-x", "swaybg")
        for ln in out.splitlines():
            try:
                old_pids.append(int(ln.strip()))
            except ValueError:
                pass

        new_pid = None
        try:
            log_path = os.path.join(ronan_common.RUNTIME_DIR, "swaybg.log")
            log_fh = open(log_path, "a", encoding="utf-8")
            proc = subprocess.Popen(
                ["swaybg", "-i", self.new_path, "-m", "fill"],
                start_new_session=True,
                stdout=log_fh,
                stderr=log_fh,
            )
            new_pid = proc.pid
            with open(os.path.join(ronan_common.RUNTIME_DIR, "swaybg.pid"), "w", encoding="utf-8") as pf:
                pf.write(str(new_pid))
        except OSError:
            Gtk.main_quit()
            return

        def finish():
            for pid in old_pids:
                if pid != new_pid:
                    try:
                        os.kill(pid, signal.SIGTERM)
                    except OSError:
                        pass
            Gtk.main_quit()
            return False

        # Keep 100% finished frame visible while swaybg maps cleanly beneath us.
        GLib.timeout_add(300, finish)

    def _on_draw(self, widget, cr):
        alloc = widget.get_allocation()
        w, h = max(1, alloc.width), max(1, alloc.height)
        self._ensure_surfaces(w, h)

        if self.t >= 1.0:
            cr.set_source_surface(self.surf_new, 0, 0)
            cr.paint()
            return False

        eased = 1.0 - (1.0 - self.t) ** 3
        ar, ag, ab = self.accent_rgb

        if self.effect == "radial":
            cr.set_source_surface(self.surf_old, 0, 0)
            cr.paint()

            focals = ((0.5, 0.5), (0.28, 0.42), (0.72, 0.45), (0.5, 0.65))
            fx, fy = focals[self.fx_idx % len(focals)]
            cx, cy = w * fx, h * fy
            max_r = math.hypot(max(cx, w - cx), max(cy, h - cy))
            feather = max(110.0, min(w, h) * 0.16)
            r_outer = eased * (max_r + feather)
            r_inner = max(0.0, r_outer - feather)

            if r_outer > 1.0:
                mask = cairo.RadialGradient(cx, cy, r_inner, cx, cy, r_outer)
                mask.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 1.0)
                mask.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
                cr.set_source_surface(self.surf_new, 0, 0)
                cr.mask(mask)

                halo = cairo.RadialGradient(
                    cx, cy, max(0.0, r_inner - feather * 0.2), cx, cy, r_outer + feather * 0.25
                )
                glow = 0.28 * (1.0 - eased * 0.7)
                halo.add_color_stop_rgba(0.0, ar, ag, ab, 0.0)
                halo.add_color_stop_rgba(0.5, ar, ag, ab, glow)
                halo.add_color_stop_rgba(1.0, ar, ag, ab, 0.0)
                cr.set_source(halo)
                cr.paint()

        elif self.effect == "wipe":
            cr.set_source_surface(self.surf_old, 0, 0)
            cr.paint()

            dx, dy = w * 0.88, h * 0.48
            norm = math.hypot(dx, dy)
            ux, uy = dx / norm, dy / norm
            span = abs(w * ux) + abs(h * uy)
            feather = max(160.0, span * 0.18)
            pos = -feather + eased * (span + 2.0 * feather)

            x0, y0 = ux * (pos - feather * 0.5), uy * (pos - feather * 0.5)
            x1, y1 = ux * (pos + feather * 0.5), uy * (pos + feather * 0.5)
            mask = cairo.LinearGradient(x0, y0, x1, y1)
            mask.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 1.0)
            mask.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
            cr.set_source_surface(self.surf_new, 0, 0)
            cr.mask(mask)

            sheen = cairo.LinearGradient(
                ux * (pos - feather * 0.65),
                uy * (pos - feather * 0.65),
                ux * (pos + feather * 0.65),
                uy * (pos + feather * 0.65),
            )
            glow = 0.26 * (1.0 - eased * 0.5)
            sheen.add_color_stop_rgba(0.0, ar, ag, ab, 0.0)
            sheen.add_color_stop_rgba(0.5, ar, ag, ab, glow)
            sheen.add_color_stop_rgba(1.0, ar, ag, ab, 0.0)
            cr.set_source(sheen)
            cr.paint()

        elif self.effect == "bloom":
            s_old = 1.0 + 0.025 * eased
            cr.save()
            cr.translate(w / 2.0, h / 2.0)
            cr.scale(s_old, s_old)
            cr.translate(-w / 2.0, -h / 2.0)
            cr.set_source_surface(self.surf_old, 0, 0)
            cr.paint()
            cr.restore()

            # Horizontal center-out symmetrical soft curtain reveal
            half_w = w / 2.0
            feather = max(120.0, w * 0.16)
            reach = eased * (half_w + feather)
            mask = cairo.LinearGradient(0, 0, w, 0)
            l_outer = max(0.0, min(0.5, (half_w - reach) / w))
            l_inner = max(0.0, min(0.5, (half_w - max(0.0, reach - feather)) / w))
            r_inner = max(0.5, min(1.0, (half_w + max(0.0, reach - feather)) / w))
            r_outer = max(0.5, min(1.0, (half_w + reach) / w))
            mask.add_color_stop_rgba(0.0, 1.0, 1.0, 1.0, 0.0)
            mask.add_color_stop_rgba(l_outer, 1.0, 1.0, 1.0, 0.0)
            mask.add_color_stop_rgba(l_inner, 1.0, 1.0, 1.0, 1.0)
            mask.add_color_stop_rgba(r_inner, 1.0, 1.0, 1.0, 1.0)
            mask.add_color_stop_rgba(r_outer, 1.0, 1.0, 1.0, 0.0)
            mask.add_color_stop_rgba(1.0, 1.0, 1.0, 1.0, 0.0)
            cr.set_source_surface(self.surf_new, 0, 0)
            cr.mask(mask)

        else:  # zoom crossfade
            cr.set_source_surface(self.surf_old, 0, 0)
            cr.paint()

            s_new = 1.045 - 0.045 * eased
            cr.save()
            cr.translate(w / 2.0, h / 2.0)
            cr.scale(s_new, s_new)
            cr.translate(-w / 2.0, -h / 2.0)
            cr.set_source_surface(self.surf_new, 0, 0)
            cr.paint_with_alpha(eased)
            cr.restore()

        return False


def main():
    parser = argparse.ArgumentParser(description="Animated wallpaper transition overlay.")
    parser.add_argument("old_path")
    parser.add_argument("new_path")
    parser.add_argument("--effect", default="auto", choices=("auto",) + EFFECTS)
    parser.add_argument("--accent", default="#3898ff")
    parser.add_argument("--duration", type=int, default=620)
    args = parser.parse_args()

    _kill_previous_instance()
    ronan_common.install_sigterm_quit(Gtk.main_quit)

    if args.effect == "auto":
        effect, fx_idx = _next_effect()
    else:
        effect = args.effect
        fx_idx = EFFECTS.index(effect)

    win = TransitionWindow(
        os.path.expanduser(args.old_path),
        os.path.expanduser(args.new_path),
        effect,
        fx_idx,
        _parse_hex(args.accent),
        args.duration,
    )
    win.start()
    try:
        Gtk.main()
    finally:
        _cleanup_pid()
    return 0


if __name__ == "__main__":
    sys.exit(main())
