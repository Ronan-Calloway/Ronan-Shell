#!/usr/bin/python3
"""Unified live configuration store & applier for Ronan Shell (Bar, Dock, Widgets, Theme)."""
import copy
import glob
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common
import ronan_theme


SETTINGS_FILE = os.path.join(ronan_common.CONFIG_DIR, "shell-settings.json")
WAYBAR_CONFIG = os.path.expanduser("~/.config/waybar/config.jsonc")
WAYBAR_STYLE = os.path.expanduser("~/.config/waybar/style.css")
SCRIPTS_DIR = os.path.expanduser("~/.config/ronan-shell/scripts")
TDP_STATE_FILE = os.path.join(ronan_common.RUNTIME_DIR, "ryzen-tdp-state.json")
TDP_DAEMON_SCRIPT = os.path.join(SCRIPTS_DIR, "ryzen-tdp-daemon.py")
POWER_STATE_FILE = "/run/ronan-power/state.json"
INSTALL_POWER_SCRIPT = os.path.join(SCRIPTS_DIR, "install-power-daemon.sh")
_PERMANENT_NO_BLUR_NS = frozenset({
    "^ronan-dock$",
    "^ronan-launcher$",
    "^ronan-db-launcher$",
    "^ronan-nix-launcher$",
    "^ronan-bsd-launcher$",
    "^waybar$",
    "^ronan-widget-",
})

ACCENT_PRESETS = [
    ("Orange", "#fe8019"),
    ("Yellow", "#fabd2f"),
    ("Aqua", "#8ec07c"),
    ("Blue", "#83a598"),
    ("Green", "#b8bb26"),
    ("Red", "#fb4934"),
]

DEFAULT_SETTINGS = {
    "appearance": {
        "theme": "rayin-rpg",
        "theme_sync_wallpaper": True,
        "live_wallpaper": False,
        "live2d_alpine": False,
        "eye_tracker": False,
        "snow_fx": False,
        "snow_intensity": "balanced",
        "snow_avoid_center": True,
        "icon_sync_theme": True,
        "papirus_folder_color": "deeporange",
        "accent": "#f5bf56",
        "accent_name": "Amber Gold",
        "bar_opacity": 0.78,
        "dock_opacity": 0.76,
        "widget_opacity": 0.44,
    },
    "bar": {
        "enabled": True,
        "position": "top",
        "size": 30,
        "show_bsd_apps": True,
        "show_workspaces": True,
        "show_sysmon": True,
        "show_hermes": True,
        "show_clock": True,
    },
    "dock": {
        "enabled": True,
        "position": "bottom",
        "icon_size": 30,
        "zoom_max": 42,
        "magnification": True,
        "show_nav_pill": True,
    },
    "widgets": {
        "enabled": True,
        "style": "default",
        "show_clock": True,
        "show_calendar": True,
        "show_storage": True,
        "show_containers": True,
        "show_sysmon": True,
        "show_media": True,
        "show_visualizer": True,
        "show_lyrics": True,
        "show_processes": True,
        "show_actions": True,
        "show_weather": True,
        "show_notes": True,
        "show_todo": True,
        "show_holiday": True,
        "layout": "balanced",
        "actions": ["terminal", "screenshot", "dnd", "lock", "suspend"],
        "notes": "",
        "todos": [],
    },
    "tdp": {
        "enabled": False,
        "interval": 5,
    },
    "power": {
        "extreme_battery": False,
        "interval": 5,
        "saved_effects": {},
    },
    "idle": {
        "lock_timeout": 300,
        "dpms_timeout": 600,
        "lock_before_sleep": True,
    },
}


def _deep_merge(base, override):
    out = copy.deepcopy(base)
    if not isinstance(override, dict):
        return out
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings():
    ronan_common.ensure_dirs()
    if os.path.isfile(SETTINGS_FILE):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            return _deep_merge(DEFAULT_SETTINGS, data)
        except (OSError, json.JSONDecodeError):
            pass
    cfg = copy.deepcopy(DEFAULT_SETTINGS)
    save_settings(cfg)
    return cfg


def save_settings(cfg):
    ronan_common.ensure_dirs()
    merged = _deep_merge(DEFAULT_SETTINGS, cfg)
    tmp = SETTINGS_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(merged, fh, indent=2)
    os.replace(tmp, SETTINGS_FILE)
    return merged


def _signal_pid(pid_path, sig=signal.SIGUSR1):
    if not os.path.isfile(pid_path):
        return False
    try:
        with open(pid_path, "r", encoding="utf-8") as fh:
            pid = int(fh.read().strip())
        os.kill(pid, sig)
        return True
    except (OSError, ValueError):
        return False


def _bar_uses_quickshell():
    p = os.path.join(ronan_common.CONFIG_DIR, "bar-backend")
    if os.path.isfile(p):
        try:
            return open(p, "r", encoding="utf-8").read().strip().lower() == "quickshell"
        except OSError:
            pass
    return True


def _notify_quickshell_theme():
    qs_host = os.path.join(ronan_common.CONFIG_DIR, "quickshell")
    if os.path.exists("/usr/bin/qs") and os.path.isfile(os.path.join(qs_host, "shell.qml")):
        ronan_common.run_output("/usr/bin/qs", "-p", qs_host, "ipc", "call", "theme", "reload")


def _wait_for_waybar_layer(timeout=1.5):
    """Poll Niri layer-shell surfaces until Waybar maps so dock strut registers afterward."""
    if not ronan_common.niri_socket():
        return
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        layers = ronan_common.niri_json("layers")
        if isinstance(layers, list) and any(
            isinstance(item, dict) and item.get("namespace") == "waybar"
            for item in layers
        ):
            return
        time.sleep(0.08)


def _is_proc_running(pattern):
    out = ronan_common.run_output("pgrep", "-u", str(os.getuid()), "-f", pattern)
    return bool(out.strip())


def _is_proc_exact(name):
    out = ronan_common.run_output("pgrep", "-u", str(os.getuid()), "-x", name)
    return bool(out.strip())


def apply_bar_settings(cfg=None, plugin_bar_modules=None):
    """Update Waybar config.jsonc + style.css for position, modules, accent, and bar plugins."""
    cfg = cfg or load_settings()
    bar = cfg["bar"]
    app = cfg["appearance"]
    pos = bar.get("position", "top")
    if pos not in ("top", "bottom", "left", "right"):
        pos = "top"
    vertical = pos in ("left", "right")

    theme_hint = {}
    try:
        theme_hint = ronan_theme.get_theme(app.get("theme"))
    except Exception:
        theme_hint = {}

    if plugin_bar_modules is None:
        import plugin_manager
        plugin_bar_modules = plugin_manager.get_enabled_bar_modules()

    try:
        with open(WAYBAR_CONFIG, "r", encoding="utf-8") as fh:
            old_wb_raw = fh.read()
        wb = json.loads(old_wb_raw)
    except (OSError, json.JSONDecodeError):
        return False

    # Preserve the Modern Slanted Segmented Bar layout and custom Quickshell click actions on theme reloads.
    all_mods = list(wb.get("modules-left") or []) + list(wb.get("modules-center") or []) + list(wb.get("modules-right") or [])
    is_slanted_bar = (not vertical) and any(
        (isinstance(m, str) and m.startswith("custom/sep-")) for m in all_mods
    )
    if is_slanted_bar:
        wb_config_changed = False
        try:
            theme = ronan_theme.get_theme(app.get("theme"))
            accent = app.get("accent")
            if isinstance(accent, str) and re.match(r"^#[0-9a-fA-F]{6}$", accent):
                theme["accent"] = accent
            alpha = max(0.35, min(0.98, float(app.get("bar_opacity", 0.78))))
            css = ronan_theme.render_waybar_css(
                theme,
                bar_pos=pos,
                bar_opacity=alpha,
                plugin_bar_modules=plugin_bar_modules,
            )
            real_css = os.path.realpath(WAYBAR_STYLE)
            tmp_css = real_css + ".tmp"
            with open(tmp_css, "w", encoding="utf-8") as fh:
                fh.write(css)
            os.replace(tmp_css, real_css)
        except OSError:
            pass
        if _bar_uses_quickshell():
            ronan_common.run_output("pkill", "-u", str(os.getuid()), "-x", "waybar")
            _notify_quickshell_theme()
            return True
        if not bar.get("enabled", True):
            ronan_common.run_output("pkill", "-u", str(os.getuid()), "-x", "waybar")
        elif _is_proc_exact("waybar"):
            ronan_common.run_output("pkill", "-SIGUSR2", "-u", str(os.getuid()), "-x", "waybar")
        else:
            if shutil.which("waybar"):
                ronan_common.launch_detached(["waybar"])
                _wait_for_waybar_layer(1.5)
        return True

    # Remove old dynamic plugin keys first
    for k in list(wb.keys()):
        if k.startswith("custom/plugin-"):
            del wb[k]

    media_cmd = "/usr/bin/python3 ~/.config/ronan-shell/scripts/media-waybar.py"
    wb["custom/media"] = {
        "exec": media_cmd,
        "return-type": "json",
        "interval": 1,
        "tooltip": True,
        "on-click": f"{media_cmd} --action play-pause",
        "on-click-middle": f"{media_cmd} --action previous",
        "on-click-right": f"{media_cmd} --action next",
        "on-scroll-up": f"{media_cmd} --action seek+5",
        "on-scroll-down": f"{media_cmd} --action seek-5",
    }
    wb["position"] = pos
    bar_size = max(24, min(52, int(bar.get("size", 24) or 24)))
    rot = 90 if pos == "left" else 270
    if vertical:
        wb.pop("height", None)
        wb["width"] = bar_size
    else:
        wb.pop("width", None)
        wb["height"] = bar_size

    mod_left = ["custom/launcher"]
    if bar.get("show_bsd_apps", True):
        mod_left.append("custom/bsd-apps")
    if bar.get("show_workspaces", True):
        mod_left.append("niri/workspaces")

    if "custom/media" not in mod_left:
        mod_left.append("custom/media")

    mod_center = []
    if bar.get("show_clock", True):
        mod_center.append("clock")

    mod_right = []
    if bar.get("show_hermes", True):
        mod_right.append("custom/hermes")
    if bar.get("show_sysmon", True):
        mod_right.append("custom/sysmon")
    for pmod in plugin_bar_modules:
        key = f"custom/plugin-{pmod['id']}"
        mod_right.append(key)
        entry = {
            "exec": pmod["exec"],
            "return-type": "json",
            "interval": int(pmod.get("interval", 5)),
        }
        if pmod.get("on_click"):
            entry["on-click"] = pmod["on_click"]
        if pmod.get("on_click_right"):
            entry["on-click-right"] = pmod["on_click_right"]
        if vertical:
            entry["rotate"] = rot
        wb[key] = entry

    mod_right.extend(["custom/network", "bluetooth", "pulseaudio", "battery", "custom/profile", "custom/quick-settings"])

    wb["modules-left"] = mod_left
    wb["modules-center"] = mod_center
    wb["modules-right"] = mod_right

    ronan_ctl = "~/.config/ronan-shell/scripts/ronan-ctl"
    if "custom/launcher" in wb and isinstance(wb["custom/launcher"], dict):
        wb["custom/launcher"]["format"] = "󰣇 Apps"
        wb["custom/launcher"]["on-click"] = f"{ronan_ctl} toggle launcher"
        if vertical:
            wb["custom/launcher"]["rotate"] = rot
        else:
            wb["custom/launcher"].pop("rotate", None)

    if not isinstance(wb.get("custom/kali-apps"), dict):
        wb["custom/kali-apps"] = {
            "exec": "/usr/bin/python3 ~/.config/ronan-shell/scripts/kali-waybar.py",
            "return-type": "json",
            "interval": 15,
            "on-click": f"{ronan_ctl} toggle kali-launcher",
        }
    else:
        wb["custom/kali-apps"]["on-click"] = f"{ronan_ctl} toggle kali-launcher"

    for key, base_script in (
        ("custom/db-apps", "db-waybar.py"),
        ("custom/nix-apps", "nix-waybar.py"),
        ("custom/bsd-apps", "bsd-waybar.py"),
        ("custom/kali-apps", "kali-waybar.py"),
        ("custom/sysmon", "sysmon-waybar.py"),
        ("custom/hermes", "hermes-waybar.py"),
    ):
        if key in wb and isinstance(wb[key], dict):
            suffix = " --watch" if base_script == "bsd-waybar.py" else ""
            wb[key]["exec"] = f"/usr/bin/python3 ~/.config/ronan-shell/scripts/{base_script}{suffix}"
            if base_script == "bsd-waybar.py":
                wb[key].pop("interval", None)
            if vertical:
                wb[key]["rotate"] = rot
            else:
                wb[key].pop("rotate", None)

    for key, popup_kind in (
        ("custom/db-apps", "db-launcher"),
        ("custom/nix-apps", "nix-launcher"),
        ("custom/bsd-apps", "bsd-launcher"),
    ):
        if key in wb and isinstance(wb[key], dict):
            wb[key]["on-click"] = f"{ronan_ctl} toggle {popup_kind}"

    if "custom/sysmon" in wb and isinstance(wb["custom/sysmon"], dict):
        wb["custom/sysmon"]["on-click"] = f"{ronan_ctl} toggle center"

    if "custom/profile" in wb and isinstance(wb["custom/profile"], dict):
        wb["custom/profile"].pop("rotate", None)
        wb["custom/profile"]["on-click"] = f"{ronan_ctl} toggle quick-settings"

    if "custom/quick-settings" in wb and isinstance(wb["custom/quick-settings"], dict):
        wb["custom/quick-settings"].pop("rotate", None)
        wb["custom/quick-settings"]["format"] = (
            "󰅂" if pos == "left" else ("󰅁" if pos == "right" else ("󰅃" if pos == "bottom" else "󰅀"))
        )
        wb["custom/quick-settings"]["on-click"] = f"{ronan_ctl} toggle quick-settings"

    if "clock" in wb and isinstance(wb["clock"], dict):
        wb["clock"]["format"] = (
            "<span foreground='#f5bf56'>󰃭</span> {0:%a %d %b}  "
            "<span foreground='#f5bf56'>󰥔</span> "
            "<span weight='bold' foreground='#fff6de'>{0:%H:%M}</span>"
        )
        wb["clock"]["on-click"] = f"{ronan_ctl} toggle center"
        if vertical:
            wb["clock"]["rotate"] = rot
        else:
            wb["clock"].pop("rotate", None)

    if "battery" in wb and isinstance(wb["battery"], dict):
        wb["battery"]["format"] = "{icon} {capacity}%"
        wb["battery"]["format-charging"] = "󰂄 {capacity}%"
        wb["battery"]["format-plugged"] = "󰚥 {capacity}%"
        wb["battery"]["on-click"] = f"{ronan_ctl} toggle quick-settings"
        if vertical:
            wb["battery"]["rotate"] = rot
        else:
            wb["battery"].pop("rotate", None)

    wb.pop("network", None)
    net_cmd = "/usr/bin/python3 ~/.config/ronan-shell/scripts/net-waybar.py" + (" --vertical" if vertical else "")
    wb["custom/network"] = {
        "exec": net_cmd,
        "return-type": "json",
        "restart-interval": 5,
        "on-click": f"{ronan_ctl} toggle quick-settings",
        "on-click-right": f"{ronan_ctl} toggle wifi-popup",
    }

    if "bluetooth" in wb and isinstance(wb["bluetooth"], dict):
        wb["bluetooth"]["format-connected"] = "󰂱" if vertical else "󰂱  {device_alias}"
        wb["bluetooth"]["on-click"] = f"{ronan_ctl} toggle quick-settings"
        wb["bluetooth"]["on-click-right"] = f"{ronan_ctl} toggle bluetooth-popup"
        wb["bluetooth"].pop("rotate", None)

    if "pulseaudio" in wb and isinstance(wb["pulseaudio"], dict):
        wb["pulseaudio"]["on-click"] = f"{ronan_ctl} toggle quick-settings"
        if vertical:
            wb["pulseaudio"]["format"] = "{icon} {volume}%"
            wb["pulseaudio"]["format-muted"] = "󰝟 Muted"
            wb["pulseaudio"]["rotate"] = rot
        else:
            wb["pulseaudio"]["format"] = "{icon}  {volume}%"
            wb["pulseaudio"]["format-muted"] = "󰝟  Muted"
            wb["pulseaudio"].pop("rotate", None)

    align_targets = (
        "custom/launcher",
        "custom/bsd-apps",
        "custom/sysmon",
        "custom/hermes",
        "clock",
        "custom/network",
        "bluetooth",
        "pulseaudio",
        "battery",
        "custom/profile",
        "custom/quick-settings",
    )
    for key in align_targets:
        if key in wb and isinstance(wb[key], dict):
            if vertical:
                wb[key]["align"] = 0.5
                wb[key]["justify"] = "center"
            else:
                wb[key].pop("align", None)
                wb[key].pop("justify", None)

    new_wb_raw = json.dumps(wb, indent=2, ensure_ascii=False)
    wb_config_changed = new_wb_raw != old_wb_raw
    if wb_config_changed:
        tmp_wb = WAYBAR_CONFIG + ".tmp"
        with open(tmp_wb, "w", encoding="utf-8") as fh:
            fh.write(new_wb_raw)
        os.replace(tmp_wb, WAYBAR_CONFIG)

    # Update Waybar CSS from active theme, accent, bar opacity & edge border
    try:
        theme = ronan_theme.get_theme(app.get("theme"))
        accent = app.get("accent")
        if isinstance(accent, str) and re.match(r"^#[0-9a-fA-F]{6}$", accent):
            theme["accent"] = accent
        alpha = max(0.35, min(0.98, float(app.get("bar_opacity", 0.78))))
        css = ronan_theme.render_waybar_css(
            theme,
            bar_pos=pos,
            bar_opacity=alpha,
            plugin_bar_modules=plugin_bar_modules,
        )
        real_css = os.path.realpath(WAYBAR_STYLE)
        tmp_css = real_css + ".tmp"
        with open(tmp_css, "w", encoding="utf-8") as fh:
            fh.write(css)
        os.replace(tmp_css, real_css)
    except OSError:
        pass

    if _bar_uses_quickshell():
        ronan_common.run_output("pkill", "-u", str(os.getuid()), "-x", "waybar")
        _notify_quickshell_theme()
        return True

    if not bar.get("enabled", True):
        ronan_common.run_output("pkill", "-u", str(os.getuid()), "-x", "waybar")
    elif not wb_config_changed and _is_proc_exact("waybar"):
        ronan_common.run_output("pkill", "-SIGUSR2", "-u", str(os.getuid()), "-x", "waybar")
    else:
        ronan_common.run_output("pkill", "-u", str(os.getuid()), "-x", "waybar")
        if shutil.which("waybar"):
            ronan_common.launch_detached(["waybar"])
            _wait_for_waybar_layer(1.5)
            if not ronan_common.send_daemon_cmd("dock-reload-settings"):
                _signal_pid(os.path.join(ronan_common.RUNTIME_DIR, "dock.pid"), signal.SIGUSR2)
    return True


def apply_dock_settings(cfg=None):
    """Apply dock enable/disable, position, size, zoom & nav pill live."""
    cfg = cfg or load_settings()
    dock = cfg["dock"]
    stop_flag = os.path.join(ronan_common.RUNTIME_DIR, "dock.stop")
    pid_file = os.path.join(ronan_common.RUNTIME_DIR, "dock.pid")

    if not dock.get("enabled", True):
        ronan_common.ensure_dirs()
        open(stop_flag, "w", encoding="utf-8").close()
        if ronan_common.send_daemon_cmd("dock-disable"):
            return True
        _signal_pid(pid_file, signal.SIGTERM)
        ronan_common.run_output("pkill", "-u", str(os.getuid()), "-f", "^/usr/bin/python3 .*/ronan-dock\\.py")
        return True

    if os.path.isfile(stop_flag):
        try:
            os.remove(stop_flag)
        except OSError:
            pass

    if ronan_common.send_daemon_cmd("dock-enable"):
        return True
    if not _signal_pid(pid_file, signal.SIGUSR2):
        ronan_common.launch_detached(["/usr/bin/python3", os.path.join(SCRIPTS_DIR, "ronan-dock.py")])
    return True


def apply_widgets_settings(cfg=None):
    """Apply desktop widgets visibility & card toggles live."""
    cfg = cfg or load_settings()
    widgets = cfg["widgets"]
    pid_file = os.path.join(ronan_common.RUNTIME_DIR, "widgets.pid")

    if not widgets.get("enabled", True):
        if ronan_common.send_daemon_cmd("widgets-disable"):
            return True
        _signal_pid(pid_file, signal.SIGTERM)
        ronan_common.run_output("pkill", "-u", str(os.getuid()), "-f", "^/usr/bin/python3 .*/desktop-widgets\\.py")
        return True

    if ronan_common.send_daemon_cmd("widgets-enable"):
        return True
    if not _signal_pid(pid_file, signal.SIGUSR1):
        ronan_common.launch_detached(["/usr/bin/python3", os.path.join(SCRIPTS_DIR, "desktop-widgets.py")])
    return True


def get_tdp_status():
    """Return live running state and telemetry for the Ryzen 15W TDP repeat daemon."""
    data = {}
    if os.path.isfile(TDP_STATE_FILE) and not os.path.islink(TDP_STATE_FILE):
        try:
            with open(TDP_STATE_FILE, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError):
            pass

    running = False
    pid = data.get("pid")
    if isinstance(pid, int) and pid > 1 and data.get("active", False):
        alive = False
        try:
            os.kill(pid, 0)
            alive = True
        except PermissionError:
            alive = True
        except OSError:
            alive = False
        if alive:
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as fh:
                    cmd = fh.read().decode(errors="ignore")
                if "ryzen-tdp-daemon.py" in cmd:
                    running = True
            except OSError:
                pass

    cfg_tdp = load_settings().get("tdp", {})
    if not running and bool(cfg_tdp.get("enabled", False)):
        pwr_st = get_power_status()
        if pwr_st["service_running"]:
            return {
                "running": True,
                "pid": pwr_st["pid"],
                "interval": 0,
                "apply_count": pwr_st["apply_count"],
                "last_applied_ts": pwr_st["last_applied_ts"],
                "last_ok": pwr_st["last_ok"],
                "last_error": pwr_st["last_error"],
            }

    return {
        "running": running,
        "pid": pid if running else None,
        "interval": int(data.get("interval", cfg_tdp.get("interval", 5)) or 5),
        "apply_count": int(data.get("apply_count", 0) or 0),
        "last_applied_ts": float(data.get("last_applied_ts", 0.0) or 0.0),
        "last_ok": bool(data.get("last_ok", False)),
        "last_error": str(data.get("last_error", "") or ""),
    }


def start_tdp_daemon(cfg=None):
    """Enable TDP enforcement in config and start privileged daemon once via pkexec if needed."""
    cfg = copy.deepcopy(cfg or load_settings())
    cfg.setdefault("tdp", {})["enabled"] = True
    save_settings(cfg)

    if get_tdp_status()["running"] or get_power_status()["service_running"]:
        return None, True

    if not shutil.which("pkexec"):
        cfg["tdp"]["enabled"] = False
        save_settings(cfg)
        return None, False

    ronan_common.ensure_dirs()
    daemon_real = os.path.realpath(TDP_DAEMON_SCRIPT)
    cfg_real = os.path.realpath(SETTINGS_FILE)
    proc = subprocess.Popen(
        [
            "pkexec",
            "/usr/bin/python3",
            daemon_real,
            "--config",
            cfg_real,
            "--state",
            TDP_STATE_FILE,
            "--uid",
            str(os.getuid()),
            "--gid",
            str(os.getgid()),
        ],
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc, False


def stop_tdp_daemon(cfg=None):
    """Disable TDP enforcement in config so the running daemon stops cleanly without prompt."""
    cfg = copy.deepcopy(cfg or load_settings())
    cfg.setdefault("tdp", {})["enabled"] = False
    save_settings(cfg)
    return True


def _read_sysfs_str(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def get_power_status():
    """Return live ronan-power.service status plus direct sysfs GPU/CPU clock telemetry."""
    data = {}
    if os.path.isfile(POWER_STATE_FILE) and not os.path.islink(POWER_STATE_FILE):
        try:
            with open(POWER_STATE_FILE, "r", encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                data = loaded
        except (OSError, json.JSONDecodeError):
            pass

    running = False
    pid = data.get("pid")
    if isinstance(pid, int) and pid > 1 and data.get("active", False):
        alive = False
        try:
            os.kill(pid, 0)
            alive = True
        except PermissionError:
            alive = True
        except OSError:
            alive = False
        if alive:
            try:
                with open(f"/proc/{pid}/cmdline", "rb") as fh:
                    if "ronan-power-daemon" in fh.read().decode(errors="ignore"):
                        running = True
            except OSError:
                pass
    if not running and shutil.which("systemctl"):
        if ronan_common.run_output("systemctl", "is-active", "ronan-power.service") == "active":
            running = True

    gpu_level = ""
    gpu_sclk = ""
    for dev in sorted(glob.glob("/sys/class/drm/card*/device")):
        if _read_sysfs_str(os.path.join(dev, "vendor")).lower() == "0x1002":
            gpu_level = _read_sysfs_str(os.path.join(dev, "power_dpm_force_performance_level"))
            raw_sclk = _read_sysfs_str(os.path.join(dev, "pp_dpm_sclk"))
            for line in raw_sclk.splitlines():
                if "*" in line:
                    parts = line.replace("*", "").split(":", 1)
                    gpu_sclk = parts[1].strip() if len(parts) > 1 else line.strip()
                    break
            break

    cpu_base = "/sys/devices/system/cpu/cpu0/cpufreq"
    try:
        cpu_min_mhz = int(_read_sysfs_str(os.path.join(cpu_base, "scaling_min_freq")) or 0) // 1000
    except ValueError:
        cpu_min_mhz = 0
    try:
        cpu_max_mhz = int(_read_sysfs_str(os.path.join(cpu_base, "scaling_max_freq")) or 0) // 1000
    except ValueError:
        cpu_max_mhz = 0
    try:
        cpu_cur_mhz = int(_read_sysfs_str(os.path.join(cpu_base, "scaling_cur_freq")) or 0) // 1000
    except ValueError:
        cpu_cur_mhz = 0
    governor = _read_sysfs_str(os.path.join(cpu_base, "scaling_governor"))

    cfg_power = load_settings().get("power", {})
    extreme_cfg = bool(cfg_power.get("extreme_battery", False))
    mode = data.get("mode") if running else ("extreme_battery" if extreme_cfg else "performance")
    return {
        "service_running": running,
        "pid": pid if running else None,
        "mode": mode,
        "extreme_battery": extreme_cfg,
        "gpu_level": gpu_level or str(data.get("gpu_level", "") or ""),
        "gpu_sclk": gpu_sclk or str(data.get("gpu_sclk", "") or ""),
        "cpu_min_mhz": cpu_min_mhz or int(data.get("cpu_min_mhz", 0) or 0),
        "cpu_max_mhz": cpu_max_mhz or int(data.get("cpu_max_mhz", 0) or 0),
        "cpu_cur_mhz": cpu_cur_mhz,
        "governor": governor,
        "tdp_label": str(data.get("tdp_label", "") or ""),
        "apply_count": int(data.get("apply_count", 0) or 0),
        "last_applied_ts": float(data.get("last_applied_ts", 0.0) or 0.0),
        "last_ok": bool(data.get("last_ok", False)),
        "last_error": str(data.get("last_error", "") or ""),
    }


def _patch_niri_extreme_battery(enabled, saved_blur_ns=None):
    niri_path = os.path.realpath(os.path.expanduser("~/.config/niri/config.kdl"))
    if not os.path.isfile(niri_path):
        return []
    try:
        with open(niri_path, "r", encoding="utf-8") as fh:
            orig = fh.read()
    except OSError:
        return []

    blurred_before = []
    is_cyber = ronan_theme.get_theme().get("ui_style") == "cyber-hud"

    def _anim_tx(block):
        cleaned = re.sub(r"\n[ \t]*off\s*//\s*ronan-extreme-battery-anim-off\b[^\n]*", "", block)
        if enabled:
            cleaned = re.sub(
                r"(animations\s*\{)",
                r"\1\n    off // ronan-extreme-battery-anim-off",
                cleaned,
                count=1,
            )
        return cleaned

    def _layer_tx(block):
        ns_m = re.search(r'match\s+namespace="([^"]*)"', block)
        if not ns_m:
            return block
        ns = ns_m.group(1)
        if enabled:
            if re.search(r"\bblur\s+true\b", block):
                blurred_before.append(ns)
                return re.sub(r"(\bblur\s+)true\b", r"\g<1>false", block)
            return block
        restore_set = set(saved_blur_ns or ())
        if ns in restore_set and ns not in _PERMANENT_NO_BLUR_NS:
            if not (is_cyber and ns in ("^waybar$", "^ronan-widget-")):
                return re.sub(r"(\bblur\s+)false\b", r"\g<1>true", block)
        elif not restore_set and ns not in _PERMANENT_NO_BLUR_NS and "background-effect" in block:
            if not (is_cyber and ns in ("^waybar$", "^ronan-widget-")):
                return re.sub(r"(\bblur\s+)false\b", r"\g<1>true", block)
        return block

    updated = ronan_theme._replace_kdl_blocks(orig, "animations", _anim_tx)
    updated = ronan_theme._replace_kdl_blocks(updated, "layer-rule", _layer_tx)

    if updated != orig:
        if shutil.which("niri"):
            tmp_check = niri_path + ".power.tmp"
            with open(tmp_check, "w", encoding="utf-8") as fh:
                fh.write(updated)
            try:
                res = subprocess.run(
                    ["niri", "validate", "-c", tmp_check],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    text=True,
                    timeout=5,
                )
                if res.returncode != 0:
                    return blurred_before
            finally:
                try:
                    os.unlink(tmp_check)
                except OSError:
                    pass
        tmp_out = niri_path + ".tmp"
        with open(tmp_out, "w", encoding="utf-8") as fh:
            fh.write(updated)
        os.replace(tmp_out, niri_path)
        if ronan_common.niri_socket():
            ronan_common.niri_msg("action", "load-config-file")
    return blurred_before


def apply_extreme_battery_saver(enabled, cfg=None):
    """Toggle Extreme Battery Saver (ON) or restore default Performance/Overclock + effects (OFF)."""
    cfg = copy.deepcopy(cfg or load_settings())
    pwr = cfg.setdefault("power", {})
    was_enabled = bool(pwr.get("extreme_battery", False))
    saved = pwr.get("saved_effects")
    if not isinstance(saved, dict):
        saved = {}

    if enabled:
        if not was_enabled or not saved:
            saved = {
                "live_wallpaper": bool(cfg.get("appearance", {}).get("live_wallpaper", True)),
                "dock_magnification": bool(cfg.get("dock", {}).get("magnification", True)),
                "widgets_visualizer": bool(cfg.get("widgets", {}).get("show_visualizer", True)),
            }
        blurred = _patch_niri_extreme_battery(True)
        if blurred or "blur_namespaces" not in saved:
            saved["blur_namespaces"] = blurred
        pwr["saved_effects"] = saved
        pwr["extreme_battery"] = True
        cfg.setdefault("appearance", {})["live_wallpaper"] = False
        cfg.setdefault("dock", {})["magnification"] = False
        cfg.setdefault("widgets", {})["show_visualizer"] = False
    else:
        blur_ns = saved.get("blur_namespaces") if isinstance(saved, dict) else None
        _patch_niri_extreme_battery(False, saved_blur_ns=blur_ns)
        pwr["extreme_battery"] = False
        cfg.setdefault("appearance", {})["live_wallpaper"] = bool(saved.get("live_wallpaper", True))
        cfg.setdefault("dock", {})["magnification"] = bool(saved.get("dock_magnification", True))
        cfg.setdefault("widgets", {})["show_visualizer"] = bool(saved.get("widgets_visualizer", True))
        pwr["saved_effects"] = {}

    saved_cfg = save_settings(cfg)

    ppd = shutil.which("powerprofilesctl")
    if ppd:
        def _set_ppd():
            try:
                subprocess.run(
                    [ppd, "set", "power-saver" if enabled else "performance"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                )
            except (OSError, subprocess.SubprocessError):
                pass

        threading.Thread(target=_set_ppd, daemon=True).start()

    for cmd in ("reload-theme", "dock-reload-settings", "widgets-reload"):
        ronan_common.send_daemon_cmd(cmd)
    ronan_common.send_popup_cmd("reload-theme")
    return saved_cfg


def install_power_service():
    """Install and enable system-wide ronan-power.service via pkexec."""
    if not shutil.which("pkexec") or not os.path.isfile(INSTALL_POWER_SCRIPT):
        return None
    return subprocess.Popen(
        ["pkexec", "/bin/bash", os.path.realpath(INSTALL_POWER_SCRIPT)],
        start_new_session=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def apply_idle_settings(cfg=None):
    """Restart swayidle with configured lock, DPMS, and sleep timeouts."""
    cfg = cfg or load_settings()
    idle = cfg.get("idle", {})
    lock_sec = max(30, int(idle.get("lock_timeout", 300)))
    dpms_sec = max(60, int(idle.get("dpms_timeout", 600)))
    lock_before_sleep = bool(idle.get("lock_before_sleep", True))

    subprocess.run(["pkill", "-x", "swayidle"], stderr=subprocess.DEVNULL)
    if not shutil.which("swayidle"):
        return False

    lock_cmd = f"{os.path.join(SCRIPTS_DIR, 'lockscreen.sh')} --auto"
    cmd = ["swayidle"]
    if lock_sec > 0:
        cmd.extend(["timeout", str(lock_sec), lock_cmd])
    if dpms_sec > 0:
        cmd.extend([
            "timeout",
            str(dpms_sec),
            "niri msg action power-off-monitors",
            "resume",
            "niri msg action power-on-monitors",
        ])
    if lock_before_sleep:
        cmd.extend(["before-sleep", lock_cmd])

    log_path = os.path.join(ronan_common.RUNTIME_DIR, "swayidle.log")
    try:
        os.makedirs(ronan_common.RUNTIME_DIR, exist_ok=True)
        fh = open(log_path, "ab")
    except OSError:
        fh = subprocess.DEVNULL
    try:
        subprocess.Popen(
            cmd,
            start_new_session=True,
            stdin=subprocess.DEVNULL,
            stdout=fh,
            stderr=fh,
        )
    finally:
        if fh is not subprocess.DEVNULL:
            fh.close()
    return True


def apply_all(cfg=None):
    cfg = cfg or load_settings()
    apply_bar_settings(cfg)
    apply_dock_settings(cfg)
    apply_widgets_settings(cfg)
    return True

