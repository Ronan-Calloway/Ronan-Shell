#!/usr/bin/python3
"""Ronan Shell Volume & Brightness OSD pill above the bottom-center dock."""
import os
import signal
import stat
import sys

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


FIFO_PATH = os.path.join(ronan_common.RUNTIME_DIR, "osd.fifo")
AUTO_HIDE_MS = 1500
FADE_OUT_MS = 160


CSS = b"""
window#ronan-osd {
  background-color: transparent;
}
.osd-pill {
  background-color: rgba(32, 35, 36, 0.88);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.36);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.14);
  border-radius: 99px;
  padding: 10px 16px;
  opacity: 0.0;
  transition: opacity 130ms cubic-bezier(0.22, 1, 0.36, 1);
}
.osd-pill.osd-visible {
  opacity: 1.0;
}
.osd-icon {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 18px;
  min-width: 24px;
}
.osd-icon.muted {
  color: #a89984;
}
.osd-icon.bright {
  color: #fabd2f;
}
.osd-pct {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: bold;
  min-width: 44px;
}
.osd-pct.muted {
  color: #a89984;
}
progressbar.osd-bar trough {
  background-color: rgba(60, 56, 54, 0.85);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 99px;
  min-height: 10px;
}
progressbar.osd-bar progress {
  background: linear-gradient(90deg, #d79921, #fe8019);
  border-radius: 99px;
  min-height: 10px;
}
progressbar.osd-bar.bright progress {
  background: linear-gradient(90deg, #fabd2f, #fe8019);
}
progressbar.osd-bar.muted progress {
  background: #7c6f64;
}
progressbar.osd-bar.boosted progress {
  background: linear-gradient(90deg, #fe8019, #fb4934);
}
"""


class OsdWindow(Gtk.Window):
    def __init__(self, quit_on_destroy=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        if not GtkLayerShell.is_supported():
            raise RuntimeError("Wayland compositor does not support gtk-layer-shell")

        self._quit_on_destroy = quit_on_destroy
        self._hide_timer = None
        self._fade_timer = None
        self._fifo_fd = None
        self._fifo_watch_id = None

        self.set_name("ronan-osd")
        self.set_title("Ronan Shell OSD")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-osd")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.BOTTOM, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.BOTTOM, 82)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)

        self.connect("realize", lambda w: w.input_shape_combine_region(cairo.Region()))
        self.connect("destroy", self._on_destroy)

        self._build_ui()
        self._setup_fifo()

    def _build_ui(self):
        self.pill = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        self.pill.set_size_request(264, -1)
        self.pill.get_style_context().add_class("osd-pill")

        self.icon_lbl = Gtk.Label(label="󰕾")
        self.icon_lbl.get_style_context().add_class("osd-icon")
        self.pill.pack_start(self.icon_lbl, False, False, 0)

        self.bar = Gtk.ProgressBar()
        self.bar.get_style_context().add_class("osd-bar")
        self.bar.set_valign(Gtk.Align.CENTER)
        self.pill.pack_start(self.bar, True, True, 0)

        self.pct_lbl = Gtk.Label(label="0%", xalign=1)
        self.pct_lbl.get_style_context().add_class("osd-pct")
        self.pill.pack_end(self.pct_lbl, False, False, 0)

        self.add(self.pill)

    def _setup_fifo(self):
        ronan_common.ensure_dirs()
        if os.path.exists(FIFO_PATH) and not stat.S_ISFIFO(os.stat(FIFO_PATH).st_mode):
            os.unlink(FIFO_PATH)
        if not os.path.exists(FIFO_PATH):
            os.mkfifo(FIFO_PATH, 0o600)
        self._fifo_fd = os.open(FIFO_PATH, os.O_RDWR | os.O_NONBLOCK)
        self._fifo_watch_id = GLib.io_add_watch(self._fifo_fd, GLib.IO_IN, self._on_fifo_ready)

    def _on_destroy(self, *_args):
        if self._fifo_watch_id is not None:
            GLib.source_remove(self._fifo_watch_id)
            self._fifo_watch_id = None
        if self._fifo_fd is not None:
            try:
                os.close(self._fifo_fd)
            except OSError:
                pass
            self._fifo_fd = None
        if self._quit_on_destroy and Gtk.main_level() > 0:
            Gtk.main_quit()

    def _on_fifo_ready(self, fd, _condition):
        try:
            data = os.read(fd, 4096).decode("utf-8", errors="ignore")
        except OSError:
            return True
        lines = [ln.strip() for ln in data.splitlines() if ln.strip()]
        if lines:
            self._handle_command(lines[-1])
        return True

    def _handle_command(self, line):
        parts = line.split()
        if not parts:
            return
        kind = parts[0]
        try:
            pct = int(float(parts[1])) if len(parts) > 1 else 0
        except ValueError:
            pct = 0
        muted = len(parts) > 2 and parts[2] in ("1", "true", "MUTED")

        ictx = self.icon_lbl.get_style_context()
        bctx = self.bar.get_style_context()
        pctx = self.pct_lbl.get_style_context()
        for ctx in (ictx, bctx, pctx):
            ctx.remove_class("muted")
            ctx.remove_class("bright")
            ctx.remove_class("boosted")

        if kind == "volume":
            if muted:
                icon = "󰝟"
                ictx.add_class("muted")
                bctx.add_class("muted")
                pctx.add_class("muted")
                self.pct_lbl.set_text("Muted")
            else:
                if pct >= 66:
                    icon = "󰕾"
                elif pct >= 30:
                    icon = "󰖀"
                elif pct > 0:
                    icon = "󰕿"
                else:
                    icon = "󰖁"
                if pct > 100:
                    bctx.add_class("boosted")
                self.pct_lbl.set_text(f"{pct}%")
            self.icon_lbl.set_text(icon)
            self.bar.set_fraction(max(0.0, min(1.0, pct / 100.0)))
        elif kind == "brightness":
            ictx.add_class("bright")
            bctx.add_class("bright")
            if pct >= 70:
                icon = "󰃠"
            elif pct >= 35:
                icon = "󰃟"
            else:
                icon = "󰃞"
            self.icon_lbl.set_text(icon)
            self.pct_lbl.set_text(f"{pct}%")
            self.bar.set_fraction(max(0.0, min(1.0, pct / 100.0)))
        else:
            return

        self._show_and_schedule_hide()

    def _show_and_schedule_hide(self):
        if self._hide_timer is not None:
            GLib.source_remove(self._hide_timer)
            self._hide_timer = None
        if self._fade_timer is not None:
            GLib.source_remove(self._fade_timer)
            self._fade_timer = None

        self.show_all()
        GLib.idle_add(lambda: (self.pill.get_style_context().add_class("osd-visible"), False)[1])
        self._hide_timer = GLib.timeout_add(AUTO_HIDE_MS, self._begin_fade_out)

    def _begin_fade_out(self):
        self._hide_timer = None
        self.pill.get_style_context().remove_class("osd-visible")
        self._fade_timer = GLib.timeout_add(FADE_OUT_MS, self._finish_hide)
        return False

    def _finish_hide(self):
        self._fade_timer = None
        self.hide()
        return False


def main():
    ronan_common.ensure_dirs()
    with open(os.path.join(ronan_common.RUNTIME_DIR, "osd.pid"), "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))
    ronan_common.install_sigterm_quit()
    provider = ronan_common.load_themed_css(CSS)
    ronan_common.unix_signal_add(
        signal.SIGUSR2,
        lambda: (ronan_common.load_themed_css(CSS, provider=provider), True)[1],
    )

    _win = OsdWindow()
    Gtk.main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
