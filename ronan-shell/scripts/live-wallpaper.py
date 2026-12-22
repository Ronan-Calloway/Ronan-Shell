#!/usr/bin/python3
"""Ronan Shell Live Wallpaper controller managing native Wayland-EGL renderer and Niri auto-pause."""
import json
import os
import subprocess
import sys

from gi.repository import GLib

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import ronan_theme
import shell_config

LIVE_BG_BIN = os.path.join(SCRIPTS_DIR, "ronan-live-bg")
TRANSPARENT_APPS = {
    "kitty",
    "alacritty",
    "foot",
    "wezterm",
    "org.wezfurlong.wezterm",
}


class LiveWallpaperWindow:
    """Thin controller coordinating native `ronan-live-bg` GPU overlay with smart Niri auto-pause."""

    def __init__(self, audio_provider=None, on_pause_change=None):
        self._alive = True
        self._audio_provider = audio_provider
        self._on_pause_change = on_pause_change
        self._last_cb_state = None
        self._logical_w = 1536.0
        self._logical_h = 960.0

        self._active_ws_id = None
        self._ws_idx_map = {}
        self._windows = {}
        self._focused_id = None
        self._target_parallax = 0.0

        self._paused = True
        self._pause_reason = "init"
        self._bat_low = False
        self._locked = False
        self._theme_enabled = False
        self._last_sent = None

        self._proc = None
        self._feed_timer = None
        self._slow_timer = None
        self._stream_proc = None
        self._stream_watch = None

        self._seed_niri_state()
        self._start_niri_stream()
        self._poll_system_guards()
        self._slow_timer = GLib.timeout_add_seconds(5, self._poll_system_guards)
        self.refresh_theme()

    def _send_cmd(self, line):
        if self._proc is None or self._proc.poll() is not None or self._proc.stdin is None:
            return
        try:
            self._proc.stdin.write(line)
            self._proc.stdin.flush()
        except (BrokenPipeError, OSError):
            self._stop_renderer()

    def _ensure_renderer(self):
        if self._proc is not None and self._proc.poll() is None:
            return
        if not os.path.isfile(LIVE_BG_BIN):
            return
        cmd = [LIVE_BG_BIN]
        if self._paused:
            cmd.append("--paused")
        try:
            self._proc = subprocess.Popen(
                cmd,
                stdin=subprocess.PIPE,
                stdout=subprocess.DEVNULL,
                stderr=None,
                text=True,
                bufsize=1,
            )
        except OSError:
            self._proc = None

    def _stop_renderer(self):
        if self._feed_timer is not None:
            GLib.source_remove(self._feed_timer)
            self._feed_timer = None
        if self._proc is None:
            return
        proc = self._proc
        self._proc = None
        try:
            if proc.stdin is not None:
                proc.stdin.write("q\n")
                proc.stdin.flush()
                proc.stdin.close()
        except OSError:
            pass
        try:
            proc.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            proc.terminate()
            try:
                proc.wait(timeout=0.5)
            except subprocess.TimeoutExpired:
                proc.kill()

    def _seed_niri_state(self):
        try:
            out_raw = subprocess.check_output(["niri", "msg", "-j", "outputs"], timeout=1.5)
            for info in json.loads(out_raw).values():
                log = info.get("logical") or {}
                if log.get("width") and log.get("height"):
                    self._logical_w = float(log["width"])
                    self._logical_h = float(log["height"])
                    break
        except Exception:
            pass
        try:
            ws_raw = subprocess.check_output(["niri", "msg", "-j", "workspaces"], timeout=1.5)
            self._apply_workspaces(json.loads(ws_raw))
        except Exception:
            pass
        try:
            win_raw = subprocess.check_output(["niri", "msg", "-j", "windows"], timeout=1.5)
            self._apply_windows(json.loads(win_raw))
        except Exception:
            pass

    def _apply_workspaces(self, workspaces):
        self._ws_idx_map = {}
        for ws in workspaces:
            wid = ws.get("id")
            if wid is not None:
                self._ws_idx_map[wid] = ws.get("idx", 1)
            if ws.get("is_active") or ws.get("is_focused"):
                self._active_ws_id = wid
                self._target_parallax = max(-0.4, min(0.8, (ws.get("idx", 1) - 1) * 0.08))

    def _apply_windows(self, windows):
        self._windows = {}
        self._focused_id = None
        for win in windows:
            wid = win.get("id")
            if wid is not None:
                self._windows[wid] = win
                if win.get("is_focused"):
                    self._focused_id = wid

    def _start_niri_stream(self):
        try:
            self._stream_proc = subprocess.Popen(
                ["niri", "msg", "-j", "event-stream"],
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
        except OSError:
            self._stream_proc = None
            return
        if self._stream_proc.stdout is not None:
            self._stream_watch = GLib.io_add_watch(
                self._stream_proc.stdout,
                GLib.IOCondition.IN | GLib.IOCondition.HUP | GLib.IOCondition.ERR,
                self._on_stream_io,
            )

    def _on_stream_io(self, source, condition):
        if not self._alive:
            return False
        if condition & (GLib.IOCondition.HUP | GLib.IOCondition.ERR):
            self._stream_watch = None
            return False
        line = source.readline()
        if not line:
            self._stream_watch = None
            return False
        try:
            ev = json.loads(line)
        except ValueError:
            return True

        changed = False
        if "WorkspacesChanged" in ev:
            self._apply_workspaces(ev["WorkspacesChanged"].get("workspaces", []))
            changed = True
        elif "WorkspaceActivated" in ev:
            wid = ev["WorkspaceActivated"].get("id")
            if wid is not None:
                self._active_ws_id = wid
                idx = self._ws_idx_map.get(wid, 1)
                self._target_parallax = max(-0.4, min(0.8, (idx - 1) * 0.08))
                changed = True
        elif "WindowsChanged" in ev:
            self._apply_windows(ev["WindowsChanged"].get("windows", []))
            changed = True
        elif "WindowOpenedOrChanged" in ev:
            win = ev["WindowOpenedOrChanged"].get("window")
            if isinstance(win, dict) and win.get("id") is not None:
                wid = win["id"]
                self._windows[wid] = win
                if win.get("is_focused"):
                    for other_id, other in self._windows.items():
                        if other_id != wid:
                            other["is_focused"] = False
                    self._focused_id = wid
                changed = True
        elif "WindowClosed" in ev:
            wid = ev["WindowClosed"].get("id")
            if wid in self._windows:
                del self._windows[wid]
            if self._focused_id == wid:
                self._focused_id = None
            changed = True
        elif "WindowFocusChanged" in ev:
            fid = ev["WindowFocusChanged"].get("id")
            self._focused_id = fid
            for wid, win in self._windows.items():
                win["is_focused"] = wid == fid
            changed = True

        if changed:
            self._evaluate_pause_state()
        return True

    def _poll_system_guards(self):
        if not self._alive:
            self._slow_timer = None
            return False

        bat_low = False
        ps_dir = "/sys/class/power_supply"
        if os.path.isdir(ps_dir):
            try:
                for entry in os.listdir(ps_dir):
                    if not entry.startswith("BAT"):
                        continue
                    bdir = os.path.join(ps_dir, entry)
                    with open(os.path.join(bdir, "status"), "r", encoding="utf-8") as fh:
                        status = fh.read().strip()
                    with open(os.path.join(bdir, "capacity"), "r", encoding="utf-8") as fh:
                        cap = int(fh.read().strip())
                    if status == "Discharging" and cap < 20:
                        bat_low = True
                        break
            except Exception:
                pass

        locked = False
        try:
            for pid_dir in os.listdir("/proc"):
                if not pid_dir.isdigit():
                    continue
                try:
                    with open(f"/proc/{pid_dir}/comm", "r", encoding="utf-8") as fh:
                        if fh.read().strip() == "hyprlock":
                            locked = True
                            break
                except OSError:
                    continue
        except OSError:
            pass

        if bat_low != self._bat_low or locked != self._locked:
            self._bat_low = bat_low
            self._locked = locked
            self._evaluate_pause_state()
        return True

    def _is_occluded_by_window(self):
        if self._active_ws_id is None:
            return False
        focused_win = self._windows.get(self._focused_id)
        focused_col = None
        if focused_win and focused_win.get("workspace_id") == self._active_ws_id:
            pos = focused_win.get("layout", {}).get("pos_in_scrolling_layout")
            if isinstance(pos, list) and pos:
                focused_col = pos[0]

        min_w = self._logical_w * 0.90
        min_h = self._logical_h * 0.78
        col_widths = {}
        for win in self._windows.values():
            if win.get("workspace_id") != self._active_ws_id:
                continue
            app_id = (win.get("app_id") or "").lower()
            if app_id in TRANSPARENT_APPS:
                continue
            layout = win.get("layout") or {}
            sz = layout.get("window_size") or [0, 0]
            if len(sz) < 2 or sz[1] < min_h:
                continue
            pos = layout.get("pos_in_scrolling_layout")
            col = pos[0] if isinstance(pos, list) and pos else None
            if sz[0] >= min_w and (
                win.get("is_focused") or (focused_col is not None and col == focused_col) or focused_win is None
            ):
                return True
            if col is not None:
                col_widths[col] = max(col_widths.get(col, 0.0), float(sz[0]))

        if col_widths:
            threshold = self._logical_w * 0.88
            if focused_col is not None and focused_col in col_widths:
                total = col_widths[focused_col]
                c = focused_col - 1
                while c in col_widths:
                    total += col_widths[c]
                    c -= 1
                c = focused_col + 1
                while c in col_widths:
                    total += col_widths[c]
                    c += 1
                if total >= threshold:
                    return True
            elif focused_win is None:
                run = 0.0
                prev_c = None
                for c in sorted(col_widths):
                    run = (run + col_widths[c]) if (prev_c is not None and c == prev_c + 1) else col_widths[c]
                    if run >= threshold:
                        return True
                    prev_c = c
        return False

    def _evaluate_pause_state(self):
        if not self._theme_enabled:
            reason = "theme_inactive"
            paused = True
        elif self._locked:
            reason = "locked"
            paused = True
        elif self._bat_low:
            reason = "battery_low"
            paused = True
        elif self._is_occluded_by_window():
            reason = "window_occluded"
            paused = True
        else:
            reason = "active"
            paused = False

        self._paused = paused
        self._pause_reason = reason
        if self._on_pause_change is not None and (paused, reason) != self._last_cb_state:
            self._last_cb_state = (paused, reason)
            try:
                self._on_pause_change(paused, reason)
            except Exception:
                pass

        if not self._theme_enabled:
            self._stop_renderer()
            return

        self._ensure_renderer()
        self._send_cmd("p 1\n" if paused else "p 0\n")

        if paused:
            self._last_sent = None
            if self._feed_timer is not None:
                GLib.source_remove(self._feed_timer)
                self._feed_timer = None
            return

        self._on_feed_tick()
        if self._feed_timer is None:
            self._feed_timer = GLib.timeout_add(50, self._on_feed_tick)

    def _on_feed_tick(self):
        if not self._alive or self._paused or not self._theme_enabled:
            self._feed_timer = None
            return False
        bass = 0.0
        if self._audio_provider is not None:
            try:
                bass = max(0.0, min(1.0, float(self._audio_provider())))
            except Exception:
                bass = 0.0
        key = (round(bass, 3), round(self._target_parallax, 3))
        if key != self._last_sent:
            self._last_sent = key
            self._send_cmd(f"u {key[0]:.3f} {key[1]:.3f}\n")
        return True

    def refresh_theme(self):
        theme = ronan_theme.get_theme()
        cfg = shell_config.load_settings()
        live_pref = bool(cfg.get("appearance", {}).get("live_wallpaper", True))
        self._theme_enabled = (theme.get("id") != "moonlit-pack") and live_pref
        self._evaluate_pause_state()

    def status_dict(self):
        return {
            "enabled": self._theme_enabled,
            "paused": self._paused,
            "reason": self._pause_reason,
            "workspace_id": self._active_ws_id,
            "renderer_pid": self._proc.pid if (self._proc and self._proc.poll() is None) else None,
        }

    def stop(self):
        self._alive = False
        if self._slow_timer is not None:
            GLib.source_remove(self._slow_timer)
            self._slow_timer = None
        if self._stream_watch is not None:
            GLib.source_remove(self._stream_watch)
            self._stream_watch = None
        if self._stream_proc is not None:
            try:
                self._stream_proc.terminate()
            except Exception:
                pass
            self._stream_proc = None
        self._stop_renderer()

    def destroy(self):
        self.stop()
