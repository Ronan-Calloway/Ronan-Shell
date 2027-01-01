#!/usr/bin/python3
"""Unified Ronan Shell daemon hosting all persistent GTK3/LayerShell components in one process."""
import base64
import importlib.util
import json
import os
import signal
import socket
import sys
import threading

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GLib, Gtk

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPTS_DIR)
import ronan_common
import ronan_theme
import shell_config

LEGACY_PID_FILES = (
    "dock.pid",
    "widgets.pid",
    "notify.pid",
    "osd.pid",
)


def _load_module(name, filename):
    path = os.path.join(SCRIPTS_DIR, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module spec: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RonanDaemon:
    """Host notification daemon, OSD, desktop widgets, and dock in one GTK loop."""

    def __init__(self):
        self._notify_mod = _load_module("ronan_notify_mod", "ronan-notify.py")
        self._osd_mod = _load_module("ronan_osd_mod", "osd.py")
        self._widgets_mod = None
        self._dock_mod = None
        self._live_bg_mod = _load_module("ronan_live_bg_mod", "live-wallpaper.py")

        self.merged_css = b"\n".join(
            (
                self._notify_mod.CSS,
                self._osd_mod.CSS,
            )
        )
        self.css_provider = ronan_common.load_themed_css(self.merged_css)
        self.catalog = None

        self.notify = self._notify_mod.NotificationDaemon(register_signals=False)
        self.osd = self._osd_mod.OsdWindow(quit_on_destroy=False)

        self.left_widgets = None
        self.right_widgets = None
        self.dock = None
        self.live_bg = None
        self._srv_sock = None
        self._srv_watch = None
        self._popup_occluded = False
        self._wallpaper_occluded = False

        cfg = shell_config.load_settings()
        self._start_live_bg()
        if cfg.get("widgets", {}).get("enabled", True):
            self._start_widgets()
        if self._should_run_dock(cfg):
            self._start_dock()

        self._setup_control_socket()
        ronan_common.unix_signal_add(signal.SIGUSR1, self._on_sigusr1)
        ronan_common.unix_signal_add(signal.SIGUSR2, self._on_sigusr2)
        ronan_common.install_sigterm_quit(self.shutdown)

    @staticmethod
    def _should_run_dock(cfg=None):
        cfg = cfg or shell_config.load_settings()
        if not cfg.get("dock", {}).get("enabled", True):
            return False
        backend_file = os.path.expanduser("~/.config/ronan-shell/dock-backend")
        try:
            with open(backend_file, "r", encoding="utf-8") as fh:
                if fh.read().strip().lower() == "quickshell":
                    return False
        except OSError:
            pass
        stop_flag = os.path.join(ronan_common.RUNTIME_DIR, "dock.stop")
        return not os.path.exists(stop_flag)

    def _reload_css(self):
        ronan_theme.invalidate_cache()
        ronan_common.clear_icon_cache()
        ronan_common.load_themed_css(self.merged_css, provider=self.css_provider)

    def _get_audio_bass(self):
        rw = self.right_widgets
        if rw is None or not getattr(rw, "_media_playing", False):
            return 0.0
        vis = getattr(rw, "visualizer", None)
        levels = getattr(vis, "_levels", None) if vis is not None else None
        if not levels:
            return 0.0
        head = levels[:6]
        return max(0.0, min(1.0, sum(head) / len(head)))

    def _on_desktop_pause_change(self, _paused, reason):
        self._wallpaper_occluded = reason in ("window_occluded", "locked")
        self._apply_desktop_occlusion()

    def _on_window_occlusion_change(self, occluded):
        self._wallpaper_occluded = bool(occluded)
        self._apply_desktop_occlusion()

    def _apply_desktop_occlusion(self):
        occluded = self._wallpaper_occluded or self._popup_occluded
        if self.left_widgets is not None:
            self.left_widgets.set_occluded(occluded)
        if self.right_widgets is not None:
            self.right_widgets.set_occluded(occluded)

    def _start_live_bg(self):
        if self.live_bg is not None:
            return
        try:
            self.live_bg = self._live_bg_mod.LiveWallpaperWindow(
                audio_provider=self._get_audio_bass,
                on_pause_change=self._on_desktop_pause_change,
                on_occlusion_change=self._on_window_occlusion_change,
            )
            st = self.live_bg.status_dict()
            self._on_desktop_pause_change(st.get("paused", False), st.get("reason", "active"))
            self._on_window_occlusion_change(st.get("paused", False) and st.get("reason") in ("window_occluded", "locked"))
        except Exception as exc:
            sys.stderr.write(f"[ronan-daemon] live-wallpaper init error: {exc}\n")
            self.live_bg = None

    def _ensure_widgets_mod(self):
        if self._widgets_mod is None:
            self._widgets_mod = _load_module("ronan_widgets_mod", "desktop-widgets.py")
            self.merged_css = self.merged_css + b"\n" + self._widgets_mod.CSS
            ronan_common.load_themed_css(self.merged_css, provider=self.css_provider)
        return self._widgets_mod

    def _ensure_dock_mod(self):
        if self._dock_mod is None:
            self._dock_mod = _load_module("ronan_dock_mod", "ronan-dock.py")
            self.merged_css = self.merged_css + b"\n" + self._dock_mod.CSS
            ronan_common.load_themed_css(self.merged_css, provider=self.css_provider)
        if self.catalog is None:
            self.catalog = ronan_common.AppCatalog()
        return self._dock_mod

    def _start_widgets(self):
        backend_file = os.path.expanduser("~/.config/ronan-shell/widgets-backend")
        try:
            with open(backend_file, "r", encoding="utf-8") as fh:
                if fh.read().strip().lower() == "quickshell":
                    return
        except OSError:
            pass
        if self.left_widgets is not None and self.right_widgets is not None:
            return
        wmod = self._ensure_widgets_mod()
        self.left_widgets = wmod.LeftDesktopWidgets()
        self.right_widgets = wmod.RightDesktopWidgets()
        self.left_widgets.show_all()
        self.right_widgets.show_all()
        self.left_widgets.apply_config()
        self.right_widgets.apply_config()
        if self.live_bg is not None:
            st = self.live_bg.status_dict()
            self._on_desktop_pause_change(st.get("paused", False), st.get("reason", "active"))

    def _stop_widgets(self):
        for attr in ("left_widgets", "right_widgets"):
            win = getattr(self, attr)
            if win is not None:
                try:
                    win.destroy()
                except Exception:
                    pass
                setattr(self, attr, None)

    def _reload_widgets(self):
        if self.left_widgets is None or self.right_widgets is None:
            if shell_config.load_settings().get("widgets", {}).get("enabled", True):
                self._start_widgets()
            return
        self.left_widgets.apply_config()
        self.left_widgets.refresh_theme()
        self.right_widgets.apply_config()
        self.right_widgets.refresh_theme()

    def _start_dock(self):
        if self.dock is not None:
            return
        dmod = self._ensure_dock_mod()
        self.dock = dmod.RonanDock(
            css_provider=self.css_provider,
            catalog=self.catalog,
            register_signals=False,
            write_pid=False,
            quit_on_destroy=False,
            reload_css_cb=self._reload_css,
        )
        self.dock.show_all()

    def _stop_dock(self):
        if self.dock is not None:
            try:
                self.dock.destroy()
            except Exception:
                pass
            self.dock = None

    def _reload_dock_settings(self):
        if self.dock is not None:
            self.dock._on_sigusr2_settings()
        elif self._should_run_dock():
            self._start_dock()

    @staticmethod
    def _forward_popup(cmd):
        threading.Thread(
            target=ronan_common.send_popup_cmd, args=(cmd, 0.3), daemon=True
        ).start()

    def _setup_control_socket(self):
        ronan_common.ensure_dirs()
        sock_path = ronan_common.DAEMON_SOCK_PATH
        if os.path.exists(sock_path):
            try:
                os.unlink(sock_path)
            except OSError:
                pass
        srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        srv.bind(sock_path)
        os.chmod(sock_path, 0o600)
        srv.listen(16)
        srv.setblocking(False)
        self._srv_sock = srv
        self._srv_watch = GLib.io_add_watch(srv.fileno(), GLib.IO_IN, self._on_socket_accept)

    def _on_socket_accept(self, _fd, _condition):
        if self._srv_sock is None:
            return False
        while True:
            try:
                conn, _addr = self._srv_sock.accept()
            except BlockingIOError:
                break
            except OSError:
                break
            try:
                conn.settimeout(0.3)
                raw = conn.recv(4096).decode("utf-8", errors="ignore").strip()
                resp = self._handle_cmd(raw)
                conn.sendall((resp + "\n").encode("utf-8"))
            except OSError:
                pass
            finally:
                try:
                    conn.close()
                except OSError:
                    pass
        return True

    def _handle_cmd(self, cmd):
        if cmd in ("popup-visible", "popup-hidden"):
            self._popup_occluded = cmd == "popup-visible"
            self._apply_desktop_occlusion()
            return "ok"
        if cmd == "reload-theme":
            self._reload_css()
            if self.dock is not None:
                self.dock._on_sigusr2_settings()
            if self.left_widgets is not None and self.right_widgets is not None:
                self._reload_widgets()
            if self.live_bg is not None:
                self.live_bg.refresh_theme()
            return "ok"
        if cmd == "dock-reload-pins":
            if self.dock is not None:
                self.dock._on_sigusr1()
            elif self.catalog is not None:
                self.catalog.reload()
            return "ok"
        if cmd == "dock-enable":
            if self.dock is None:
                self._start_dock()
            else:
                self.dock._on_sigusr2_settings()
            return "ok"
        if cmd == "dock-disable":
            self._stop_dock()
            return "ok"
        if cmd == "dock-reload-settings":
            self._reload_dock_settings()
            return "ok"
        if cmd == "widgets-enable":
            if self.left_widgets is None or self.right_widgets is None:
                self._start_widgets()
            else:
                self._reload_widgets()
            return "ok"
        if cmd == "widgets-disable":
            self._stop_widgets()
            return "ok"
        if cmd == "widgets-reload":
            self._reload_widgets()
            return "ok"
        if cmd == "notify-dnd":
            self.notify._on_dnd_signal()
            return "ok"
        if cmd.startswith("notify-reply "):
            parts = cmd.split(" ", 2)
            if len(parts) == 3:
                try:
                    nid = int(parts[1])
                    text = base64.b64decode(parts[2]).decode("utf-8", errors="replace")
                    self.notify.reply_to_history(nid, text)
                    return "ok"
                except Exception:
                    return "err"
            return "err"
        if cmd.startswith("notify-action "):
            parts = cmd.split(" ", 2)
            if len(parts) == 3:
                try:
                    nid = int(parts[1])
                    key = base64.b64decode(parts[2]).decode("utf-8", errors="replace")
                    self.notify.invoke_history_action(nid, key)
                    return "ok"
                except Exception:
                    return "err"
            return "err"
        if cmd == "launcher-toggle":
            self._forward_popup("toggle launcher")
            return "ok"
        if cmd == "kali-launcher-toggle":
            self._forward_popup("toggle kali-launcher")
            return "ok"
        if cmd == "close-popups":
            self._forward_popup("close-all")
            return "ok"
        if cmd == "reload-menus":
            self._forward_popup("reload-menus")
            return "ok"
        if cmd == "status":
            return "ok " + json.dumps(
                {
                    "pid": os.getpid(),
                    "dock": self.dock is not None,
                    "widgets": self.left_widgets is not None and self.right_widgets is not None,
                    "notify": True,
                    "edge_drawer": True,
                    "osd": True,
                    "popups_daemon": ronan_common.is_popups_running(),
                    "live_wallpaper": self.live_bg.status_dict() if self.live_bg is not None else None,
                }
            )
        if cmd == "quit":
            GLib.idle_add(self.shutdown)
            return "ok"
        return "err unknown"

    def _on_sigusr1(self):
        self.notify._on_dnd_signal()
        if self.dock is not None:
            self.dock._on_sigusr1()
        return True

    def _on_sigusr2(self):
        self._handle_cmd("reload-theme")
        return True

    def shutdown(self):
        if self._srv_watch is not None:
            GLib.source_remove(self._srv_watch)
            self._srv_watch = None
        if self._srv_sock is not None:
            try:
                self._srv_sock.close()
            except OSError:
                pass
            self._srv_sock = None
        self._stop_dock()
        self._stop_widgets()
        if self.live_bg is not None:
            try:
                self.live_bg.stop()
                self.live_bg.destroy()
            except Exception:
                pass
            self.live_bg = None
        for attr in ("osd", "notify"):
            win = getattr(self, attr, None)
            if win is not None:
                try:
                    win.destroy()
                except Exception:
                    pass
                setattr(self, attr, None)
        for path in (ronan_common.DAEMON_SOCK_PATH, ronan_common.DAEMON_PID_FILE):
            try:
                if os.path.exists(path):
                    os.unlink(path)
            except OSError:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()
        return False


def main():
    ronan_common.ensure_dirs()
    for stale in LEGACY_PID_FILES:
        path = os.path.join(ronan_common.RUNTIME_DIR, stale)
        if os.path.isfile(path):
            try:
                os.unlink(path)
            except OSError:
                pass

    with open(ronan_common.DAEMON_PID_FILE, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))

    daemon = RonanDaemon()
    try:
        Gtk.main()
    finally:
        daemon.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())

