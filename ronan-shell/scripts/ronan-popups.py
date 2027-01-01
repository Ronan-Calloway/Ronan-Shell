#!/usr/bin/python3
"""Dedicated zero-idle-CPU GTK3/LayerShell daemon hosting pooled interactive Ronan Shell popups."""
import importlib.util
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

import gi

from gi.repository import Gio, GLib

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import ronan_common
import ronan_theme
import shell_config

Gtk = None


def _ensure_gtk_loaded():
    global Gtk
    if Gtk is not None:
        return Gtk
    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    gi.require_version("GtkLayerShell", "0.1")
    from gi.repository import Gtk as _Gtk
    Gtk = _Gtk
    return Gtk


def _load_module(name, filename):
    path = os.path.join(SCRIPTS_DIR, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module spec: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class PopupDaemon:
    """Host interactive popups in an isolated GTK main loop using resident pooled windows."""

    SUPPORTED = (
        "launcher",
        "cyber-launcher",
        "app-grid",
        "kali-launcher",
        "db-launcher",
        "nix-launcher",
        "bsd-launcher",
        "quick-settings",
        "center",
        "wifi-popup",
        "bluetooth-popup",
        "ronan-settings",
    )
    FRESH_POPUPS = frozenset(
        {
            "ronan-settings",
        }
    )
    INSTANT_POPUPS = FRESH_POPUPS | frozenset(
        {"launcher", "cyber-launcher", "app-grid", "kali-launcher", "db-launcher", "nix-launcher", "bsd-launcher"}
    )
    APPS_CACHE_META = os.path.join(ronan_common.CACHE_DIR, "apps-menu-cache.json")

    _MOD_SPECS = {
        "launcher": ("ronan_launcher_mod", "launcher.py", "ronan-launcher"),
        "cyber-launcher": ("ronan_cyber_launcher_mod", "cyber-launcher.py", "ronan-cyber-launcher"),
        "app-grid": ("ronan_app_grid_mod", "app-grid.py", "ronan-app-grid"),
        "kali-launcher": ("ronan_kali_launcher_mod", "kali-launcher.py", "kali-launcher"),
        "db-launcher": ("ronan_db_launcher_mod", "db-launcher.py", "ronan-db-launcher"),
        "nix-launcher": ("ronan_nix_launcher_mod", "nix-launcher.py", "ronan-nix-launcher"),
        "bsd-launcher": ("ronan_bsd_launcher_mod", "bsd-launcher.py", "ronan-bsd-launcher"),
        "quick-settings": ("ronan_qs_mod", "quick-settings.py", "ronan-quick-settings"),
        "center": ("ronan_center_mod", "center-popup.py", "ronan-center"),
        "wifi-popup": ("ronan_wifi_mod", "wifi-popup.py", "ronan-wifi-popup"),
        "bluetooth-popup": ("ronan_bt_mod", "bluetooth-popup.py", "ronan-bluetooth-popup"),
        "ronan-settings": ("ronan_settings_mod", "ronan-settings.py", "ronan-settings"),
    }

    def __init__(self, main_loop=None):
        self._main_loop = main_loop
        self._gtk_ready = False
        self._mods = {}
        self._css_loaded_kinds = set()
        self.merged_css = b""
        self.css_provider = None
        self._extreme_battery = False

        self._pool = {}
        self._app_grid_index = None
        self._backdrop = None
        self._opened_at = 0.0
        self._active_popup = None
        self._close_seq = 0
        self._last_open_ms = None
        self._last_open_by_kind = {}

        self._menu_tree = None
        self._menu_sig = None
        self._launcher_apps = []
        self._cyber_apps = []
        self._kali_apps = []
        self._db_distroboxes = []
        self._db_host_map = {}
        self._db_container_apps = {}
        self._db_cache_sig = None
        self._icon_prewarm_queue = []
        self._icon_prewarm_timer = None
        self._srv_sock = None
        self._srv_watch = None
        self._shutting_down = False

        self._setup_control_socket()
        ronan_common.unix_signal_add(signal.SIGUSR2, self._on_sigusr2)
        ronan_common.unix_signal_add(signal.SIGTERM, self.shutdown)
        ronan_common.unix_signal_add(signal.SIGINT, self.shutdown)

    def _ensure_gtk(self):
        if not self._gtk_ready:
            _ensure_gtk_loaded()
            ronan_common.ensure_anim_css()
            self._gtk_ready = True

    def _get_mod(self, kind):
        self._ensure_gtk()
        mod = self._mods.get(kind)
        if mod is None:
            mname, fname, scope = self._MOD_SPECS[kind]
            mod = _load_module(mname, fname)
            self._mods[kind] = mod
            if kind not in self._css_loaded_kinds and hasattr(mod, "CSS"):
                self._css_loaded_kinds.add(kind)
                chunk = ronan_common.scope_css(mod.CSS, scope)
                self.merged_css = (self.merged_css + b"\n" + chunk) if self.merged_css else chunk
                self.css_provider = ronan_common.load_themed_css(self.merged_css, provider=self.css_provider)
        return mod

    @property
    def _launcher_mod(self):
        return self._get_mod("launcher")

    @property
    def _cyber_launcher_mod(self):
        return self._get_mod("cyber-launcher")

    @property
    def _app_grid_mod(self):
        return self._get_mod("app-grid")

    @property
    def _kali_launcher_mod(self):
        return self._get_mod("kali-launcher")

    @property
    def _db_launcher_mod(self):
        return self._get_mod("db-launcher")

    @property
    def _nix_launcher_mod(self):
        return self._get_mod("nix-launcher")

    @property
    def _bsd_launcher_mod(self):
        return self._get_mod("bsd-launcher")

    @property
    def _qs_mod(self):
        return self._get_mod("quick-settings")

    @property
    def _center_mod(self):
        return self._get_mod("center")

    @property
    def _wifi_mod(self):
        return self._get_mod("wifi-popup")

    @property
    def _bt_mod(self):
        return self._get_mod("bluetooth-popup")

    @property
    def _settings_mod(self):
        return self._get_mod("ronan-settings")

    def _reload_css(self):
        self._close_active(animate=False)
        for kind, entry in list(self._pool.items()):
            win = entry.get("win")
            if win is not None:
                try:
                    win.destroy()
                except Exception:
                    pass
        self._pool.clear()
        ronan_theme.invalidate_cache()
        ronan_common.clear_icon_cache()
        self._extreme_battery = False
        if self._gtk_ready and self.merged_css:
            self.css_provider = ronan_common.load_themed_css(self.merged_css, provider=self.css_provider)

    def _is_instant(self, kind):
        return kind in self.INSTANT_POPUPS or self._extreme_battery

    def _on_backdrop_dismiss(self):
        if (time.monotonic() - self._opened_at) < 0.10:
            return
        popup = self._active_popup
        animate = bool(
            popup is not None
            and not popup.get("fresh", False)
            and not self._is_instant(popup["kind"])
        )
        self._close_active(animate=animate)

    @staticmethod
    def _menu_mtime_sig():
        dirs = (
            "/usr/share/applications",
            os.path.expanduser("~/.local/share/applications"),
            "/etc/xdg/menus/applications-merged",
            os.path.expanduser("~/.config/menus/applications-merged"),
            "/usr/share/desktop-directories",
            os.path.expanduser("~/.local/share/desktop-directories"),
        )
        sig = []
        for d in dirs:
            try:
                sig.append(os.stat(d).st_mtime_ns)
            except OSError:
                sig.append(0)
        return tuple(sig)

    def _save_apps_cache_meta(self):
        ronan_common.ensure_dirs()
        payload = {
            "sig": list(self._menu_sig or ()),
            "apps_count": len(self._launcher_apps),
            "kali_count": len(self._kali_apps),
            "updated_at": time.time(),
        }
        tmp = self.APPS_CACHE_META + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh)
            os.replace(tmp, self.APPS_CACHE_META)
        except OSError:
            pass

    def _load_db_disk_caches(self, force=False):
        list_path = self._db_launcher_mod.DB_LIST_CACHE
        cache_dir = self._db_launcher_mod.DB_CACHE_DIR
        try:
            list_m = os.stat(list_path).st_mtime_ns if os.path.isfile(list_path) else 0
        except OSError:
            list_m = 0
        sig_parts = [list_m, self._menu_sig]
        dbs, _age = self._db_launcher_mod.load_cached_distroboxes()
        if dbs is not None:
            for db in dbs:
                p = os.path.join(cache_dir, f"{db['name']}.json")
                try:
                    sig_parts.append(os.stat(p).st_mtime_ns if os.path.isfile(p) else 0)
                except OSError:
                    sig_parts.append(0)
        sig = tuple(sig_parts)
        if not force and sig == self._db_cache_sig and self._db_host_map is not None:
            return
        self._db_distroboxes = dbs if dbs is not None else []
        self._db_host_map = self._db_launcher_mod.build_host_distro_map(
            self._db_distroboxes, tree=self._menu_tree
        )
        c_apps = {}
        for db in self._db_distroboxes:
            cname = db["name"]
            cp = os.path.join(cache_dir, f"{cname}.json")
            if os.path.isfile(cp):
                try:
                    with open(cp, "r", encoding="utf-8") as fh:
                        loaded = json.load(fh)
                    if isinstance(loaded, list):
                        c_apps[cname] = loaded
                except (OSError, json.JSONDecodeError):
                    pass
        self._db_container_apps = c_apps
        self._db_cache_sig = sig

    def _rebuild_cyber_apps(self):
        seen = set()
        cyber_apps = []
        for entry in self._launcher_apps:
            app = entry[0] if isinstance(entry, tuple) else entry
            if app is None:
                continue
            if hasattr(app, "should_show") and not app.should_show():
                continue
            key = app.get_id() or app.get_name() or repr(app)
            if key in seen:
                continue
            seen.add(key)
            cyber_apps.append(app)
        self._cyber_apps = cyber_apps

    def _get_cyber_apps(self):
        self._get_cached_menu()
        if not self._cyber_apps and self._launcher_apps:
            self._rebuild_cyber_apps()
        pins = set(ronan_common.load_pins())
        apps = list(self._cyber_apps)
        apps.sort(
            key=lambda a: (
                0 if (a.get_id() or "") in pins else 1,
                (a.get_display_name() or a.get_name() or "").lower(),
            )
        )
        return apps

    def _get_app_grid_index(self):
        if self._app_grid_index is None:
            tree, _, _ = self._get_cached_menu()
            self._app_grid_index = self._app_grid_mod.build_menu_index(tree)
        return self._app_grid_index

    def _rebuild_menu_caches(self, force=False):
        sig = self._menu_mtime_sig()
        root_ok = self._menu_tree is not None and self._menu_tree.get_root_directory() is not None
        if force or not root_ok or sig != self._menu_sig:
            self._app_grid_index = None
            tree = ronan_common.load_menu()
            root = tree.get_root_directory()
            self._launcher_apps = self._launcher_mod.collect_apps(root) if root is not None else []
            self._rebuild_cyber_apps()
            kali_dir = self._kali_launcher_mod._find_kali_directory(tree)
            self._kali_apps = (
                self._kali_launcher_mod.collect_apps(kali_dir) if kali_dir is not None else []
            )
            self._menu_tree = tree
            self._menu_sig = sig
            self._save_apps_cache_meta()
        self._load_db_disk_caches(force=force)

    def _get_cached_menu(self):
        if self._menu_tree is None or self._menu_tree.get_root_directory() is None:
            self._rebuild_menu_caches(force=True)
        return self._menu_tree, self._launcher_apps, self._kali_apps

    def _queue_app_icon_prewarm(self):
        if self._icon_prewarm_timer is not None:
            GLib.source_remove(self._icon_prewarm_timer)
            self._icon_prewarm_timer = None
        seen = set()
        queue = []
        for entry_list in (self._launcher_apps[:24], self._kali_apps[:16]):
            for app, _cat, _blob in entry_list:
                icon = app.get_icon() if hasattr(app, "get_icon") else None
                if icon is None:
                    continue
                try:
                    gkey = icon.to_string() or repr(icon)
                except Exception:
                    gkey = repr(icon)
                if gkey not in seen:
                    seen.add(gkey)
                    queue.append(icon)
        self._icon_prewarm_queue = queue
        if queue:
            self._icon_prewarm_timer = GLib.timeout_add(100, self._step_icon_prewarm)

    def _step_icon_prewarm(self):
        if self._shutting_down or not self._icon_prewarm_queue:
            self._icon_prewarm_timer = None
            return False
        if self._active_popup is not None:
            return True
        batch = self._icon_prewarm_queue[:4]
        self._icon_prewarm_queue = self._icon_prewarm_queue[4:]
        for icon in batch:
            try:
                ronan_common.get_cached_gicon_pixbuf(icon, size=16)
            except Exception:
                pass
        if not self._icon_prewarm_queue:
            self._icon_prewarm_timer = None
            return False
        return True

    def _prewarm_icons(self):
        tree, _all_apps, _kali_apps = self._get_cached_menu()
        ronan_common.get_cached_gicon_pixbuf(
            Gio.ThemedIcon.new("application-x-executable"), size=16
        )
        ronan_common.get_cached_gicon_pixbuf(
            Gio.ThemedIcon.new("distributor-logo-blackarch"), size=16
        )
        root = tree.get_root_directory() if tree is not None else None
        if root is not None:
            for is_dir, item in ronan_common.iter_children(root):
                if item is None:
                    continue
                ronan_common.get_cached_gicon_pixbuf(item.get_icon(), size=16)
                if is_dir and (item.get_name() or "") == "Kali Linux":
                    for _sub_d, sub_it in ronan_common.iter_children(item):
                        if sub_it is not None:
                            ronan_common.get_cached_gicon_pixbuf(sub_it.get_icon(), size=16)
        self._kali_launcher_mod._get_kali_logo_pixbuf()
        avatar = ronan_common.get_account_avatar()
        if avatar:
            ronan_common.circular_pixbuf(avatar, 40)

    def _prewarm_pool_item(self, kinds):
        if self._shutting_down or not kinds:
            return False
        kind = kinds[0]
        rest = kinds[1:]
        if kind not in self._pool and kind not in self.FRESH_POPUPS:
            try:
                self._ensure_pooled(kind)
            except Exception as exc:
                sys.stderr.write(f"[ronan-popups] prewarm pool {kind} error: {exc}\n")
        if rest:
            GLib.timeout_add(90, self._prewarm_pool_item, rest)
        return False

    def _prewarm(self):
        if self._shutting_down:
            return False
        try:
            self._prewarm_icons()
            self._queue_app_icon_prewarm()
            GLib.idle_add(self._prewarm_pool_item, ["center"])
        except Exception as exc:
            sys.stderr.write(f"[ronan-popups] prewarm error: {exc}\n")
        return False

    def _destroy_backdrop(self):
        if self._backdrop is not None:
            bd = self._backdrop
            self._backdrop = None
            try:
                bd.destroy()
            except Exception:
                pass

    def _show_fresh_backdrop(self):
        self._destroy_backdrop()
        bd = ronan_common.make_dismiss_backdrop(self._on_backdrop_dismiss)
        bd.connect("destroy", self._on_backdrop_destroyed)
        self._backdrop = bd
        bd.show_all()
        return bd

    def _on_backdrop_destroyed(self, bd, *_args):
        if self._backdrop is bd:
            self._backdrop = None

    def _on_pooled_destroyed(self, kind, win):
        entry = self._pool.get(kind)
        if entry is not None and entry.get("win") is win:
            del self._pool[kind]
        if self._active_popup is not None and self._active_popup.get("win") is win:
            self._active_popup = None
            self._destroy_backdrop()

    def _create_window(self, kind, arg=""):
        on_close = self._on_backdrop_dismiss

        def _set_backdrop_visible(visible):
            if visible:
                self._show_fresh_backdrop()
            else:
                self._destroy_backdrop()

        if kind == "launcher":
            tree, all_apps, _ = self._get_cached_menu()
            return self._launcher_mod.Launcher(on_close, tree=tree, precollected_apps=all_apps)
        if kind == "wifi-popup":
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-bar-popup.sh")
            if os.path.exists(toggle_sh):
                if self._active_popup is not None:
                    self._close_active(animate=False, update_occlusion=True)
                subprocess.Popen(
                    ["/bin/sh", toggle_sh, "wifi"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return False

        if kind == "cyber-launcher":
            return self._cyber_launcher_mod.CyberLauncher(
                on_close, precollected_apps=self._get_cyber_apps()
            )
        if kind == "app-grid":
            return self._app_grid_mod.AppGrid(on_close, menu_index=self._get_app_grid_index())
        if kind == "kali-launcher":
            tree, _, kali_apps = self._get_cached_menu()
            return self._kali_launcher_mod.KaliLauncher(on_close, tree=tree, precollected_apps=kali_apps)
        if kind == "db-launcher":
            self._load_db_disk_caches(force=False)
            return self._db_launcher_mod.DistroboxLauncher(
                on_close,
                auto_refresh=False,
                preloaded_dbs=list(self._db_distroboxes),
                preloaded_host_map=self._db_host_map,
                preloaded_container_apps=dict(self._db_container_apps),
            )
        if kind == "nix-launcher":
            return self._nix_launcher_mod.NixLauncher(on_close=on_close, load_css=False, auto_refresh=False)
        if kind == "bsd-launcher":
            return self._bsd_launcher_mod.BsdLauncher(on_close, auto_refresh=False)
        if kind == "quick-settings":
            return self._qs_mod.QuickSettings(
                on_close,
                initial_page="main",
                switch_popup=lambda next_k: GLib.idle_add(self._toggle_popup, next_k, ""),
                auto_refresh=False,
            )
        if kind == "center":
            return self._center_mod.CenterPopup(
                on_close,
                initial_page="calendar",
                set_backdrop_visible=_set_backdrop_visible,
                auto_start=False,
            )
        if kind == "ronan-settings":
            return self._settings_mod.RonanSettingsApp(
                on_close,
                initial_tab=arg or "wallpaper",
                css_provider=self.css_provider,
                backdrop=self._backdrop,
                css_source=self.merged_css,
            )
        if kind == "wifi-popup":
            return self._wifi_mod.WifiPopup(on_close, auto_refresh=False)
        return self._bt_mod.BluetoothPopup(on_close, auto_refresh=False)

    def _ensure_pooled(self, kind):
        entry = self._pool.get(kind)
        if entry is not None:
            return entry

        win = self._create_window(kind)
        win.connect("destroy", lambda w, k=kind: self._on_pooled_destroyed(k, w))
        entry = {"win": win, "shown_once": False}
        self._pool[kind] = entry
        return entry

    @staticmethod
    def _signal_desktop_occlusion(visible):
        command = "popup-visible" if visible else "popup-hidden"
        threading.Thread(
            target=ronan_common.send_daemon_cmd,
            args=(command,),
            kwargs={"timeout": 0.3},
            daemon=True,
        ).start()

    def _close_active(self, animate=True, update_occlusion=True):
        popup = self._active_popup
        if popup is None:
            self._destroy_backdrop()
            if update_occlusion:
                self._signal_desktop_occlusion(False)
            return False
        fresh = bool(popup.get("fresh", False) or popup.get("kind") in self.FRESH_POPUPS)
        if fresh:
            animate = False
        if popup["closing"] and animate:
            return False

        self._close_seq += 1
        seq = self._close_seq
        win = popup.get("win")

        def _hide_now():
            if seq != self._close_seq and not (self._active_popup is popup):
                return False
            if self._active_popup is popup:
                self._active_popup = None
            if win is not None:
                if hasattr(win, "on_close_hide"):
                    try:
                        win.on_close_hide()
                    except Exception:
                        pass
                try:
                    if fresh:
                        win.destroy()
                    else:
                        win.hide()
                except Exception:
                    pass
            self._destroy_backdrop()
            if update_occlusion:
                self._signal_desktop_occlusion(False)
            return False

        if not animate or win is None:
            _hide_now()
            return False

        popup["closing"] = True
        ronan_common.animate_popup_close(win, win.anim_widget, _hide_now, 110)
        return False

    @staticmethod
    def _use_quickshell_dashboard():
        backend = os.environ.get("RONAN_DASHBOARD_BACKEND", "quickshell").strip()
        cfg = os.path.expanduser("~/.config/ronan-shell/dashboard-backend")
        if os.path.isfile(cfg):
            try:
                with open(cfg, "r", encoding="utf-8") as fh:
                    backend = fh.read().strip() or "quickshell"
            except OSError:
                pass
        return backend == "quickshell"

    @staticmethod
    def _use_quickshell_quick_settings():
        backend = os.environ.get("RONAN_QUICK_SETTINGS_BACKEND", "quickshell").strip()
        cfg = os.path.expanduser("~/.config/ronan-shell/quick-settings-backend")
        if os.path.isfile(cfg):
            try:
                with open(cfg, "r", encoding="utf-8") as fh:
                    backend = fh.read().strip() or "quickshell"
            except OSError:
                pass
        if backend != "quickshell":
            return False
        return os.path.exists(os.path.join(SCRIPTS_DIR, "quickshell-quick-settings-toggle.sh"))

    @staticmethod
    def _use_quickshell_app_grid():
        backend = os.environ.get("RONAN_APP_GRID_BACKEND", "quickshell").strip()
        cfg = os.path.expanduser("~/.config/ronan-shell/app-grid-backend")
        if os.path.isfile(cfg):
            try:
                with open(cfg, "r", encoding="utf-8") as fh:
                    backend = fh.read().strip() or "quickshell"
            except OSError:
                pass
        if backend != "quickshell":
            return False
        return os.path.exists(os.path.join(SCRIPTS_DIR, "quickshell-app-grid-toggle.sh"))

    @staticmethod
    def _use_quickshell_settings():
        backend = os.environ.get("RONAN_SETTINGS_BACKEND", "quickshell").strip()
        cfg = os.path.expanduser("~/.config/ronan-shell/settings-backend")
        if os.path.isfile(cfg):
            try:
                with open(cfg, "r", encoding="utf-8") as fh:
                    backend = fh.read().strip() or "quickshell"
            except OSError:
                pass
        if backend != "quickshell":
            return False
        return os.path.exists(os.path.join(SCRIPTS_DIR, "quickshell-settings-toggle.sh"))

    def _toggle_popup(self, kind, arg=""):
        if kind not in self.SUPPORTED:
            return False

        if kind == "ronan-settings" and self._use_quickshell_settings():
            if self._active_popup is not None:
                self._close_active(animate=False, update_occlusion=True)
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-settings-toggle.sh")
            cmd = ["/bin/sh", toggle_sh]
            if arg:
                cmd.append(arg)
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return False

        if kind == "app-grid" and self._use_quickshell_app_grid():
            if self._active_popup is not None:
                self._close_active(animate=False, update_occlusion=True)
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-app-grid-toggle.sh")
            tab = arg if arg in ("home", "hacking", "distrobox", "bsd") else "home"
            subprocess.Popen(
                ["/bin/sh", toggle_sh, tab],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return False

        if kind == "launcher":
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-menu-toggle.sh")
            if os.path.exists(toggle_sh):
                if self._active_popup is not None:
                    self._close_active(animate=False, update_occlusion=True)
                subprocess.Popen(
                    ["/bin/sh", toggle_sh, "launcher"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return False

        if kind == "wifi-popup":
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-bar-popup.sh")
            if os.path.exists(toggle_sh):
                if self._active_popup is not None:
                    self._close_active(animate=False, update_occlusion=True)
                subprocess.Popen(
                    ["/bin/sh", toggle_sh, "wifi"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return False

        if kind == "cyber-launcher":
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-mini-launcher-toggle.sh")
            if os.path.exists(toggle_sh):
                if self._active_popup is not None:
                    self._close_active(animate=False, update_occlusion=True)
                subprocess.Popen(
                    ["/bin/sh", toggle_sh],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return False

        if kind == "quick-settings" and self._use_quickshell_quick_settings():
            if self._active_popup is not None:
                self._close_active(animate=False, update_occlusion=True)
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-quick-settings-toggle.sh")
            cmd = ["/bin/sh", toggle_sh]
            if arg:
                cmd.append(arg)
            subprocess.Popen(
                cmd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return False

        if kind == "center" and self._use_quickshell_dashboard():
            if self._active_popup is not None:
                self._close_active(animate=False, update_occlusion=True)
            toggle_sh = os.path.join(SCRIPTS_DIR, "quickshell-dashboard-toggle.sh")
            if os.path.exists(toggle_sh):
                subprocess.Popen(
                    ["/bin/sh", toggle_sh],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
            return False

        popup = self._active_popup
        if popup is not None:
            same_kind = popup["kind"] == kind
            same_arg = (not arg) or (popup.get("arg", "") == arg)
            was_closing = popup["closing"]
            do_anim = (
                same_kind
                and same_arg
                and not was_closing
                and not popup.get("fresh", False)
                and not self._is_instant(popup["kind"])
            )
            self._close_active(animate=do_anim, update_occlusion=same_kind and same_arg)
            if same_kind and same_arg and not was_closing:
                return False

        t0 = time.monotonic()
        ronan_common.close_other_popups(kind, notify_popups=False)
        self._close_seq += 1
        self._show_fresh_backdrop()
        self._signal_desktop_occlusion(True)
        self._opened_at = time.monotonic()

        if kind in self.FRESH_POPUPS:
            win = self._create_window(kind, arg=arg)
            self._active_popup = {
                "kind": kind,
                "arg": arg,
                "win": win,
                "closing": False,
                "fresh": True,
            }
            win.connect("destroy", lambda w, k=kind: self._on_pooled_destroyed(k, w))
            anim_w = getattr(win, "anim_widget", None)
            if anim_w is not None:
                try:
                    ctx = anim_w.get_style_context()
                    ctx.remove_class("ronan-anim")
                    ctx.remove_class("ronan-open")
                except Exception:
                    pass
            win.show_all()
            win.present()
            if hasattr(win, "search") and win.search is not None:
                GLib.idle_add(lambda s=win.search: (s.grab_focus(), False)[1])
        else:
            entry = self._ensure_pooled(kind)
            win = entry["win"]
            if kind in ("quick-settings", "center"):
                win.on_open(arg or ("main" if kind == "quick-settings" else "calendar"))
            else:
                win.on_open()

            self._active_popup = {
                "kind": kind,
                "arg": arg,
                "win": win,
                "closing": False,
                "fresh": False,
            }
            first_show = not entry["shown_once"]
            entry["shown_once"] = True
            if self._is_instant(kind):
                anim_w = getattr(win, "anim_widget", None)
                if anim_w is not None:
                    try:
                        ctx = anim_w.get_style_context()
                        ctx.remove_class("ronan-anim")
                        ctx.remove_class("ronan-open")
                    except Exception:
                        pass
                if first_show:
                    win.show_all()
                else:
                    win.show()
                win.present()
            else:
                anim_w = getattr(win, "anim_widget", None)
                if anim_w is not None:
                    try:
                        anim_w.get_style_context().add_class("ronan-anim")
                    except Exception:
                        pass
                ronan_common.animate_popup_open(win, win.anim_widget, 130, show_all=first_show)
        self._last_open_ms = round((time.monotonic() - t0) * 1000.0, 2)
        self._last_open_by_kind[kind] = self._last_open_ms
        return False

    def _setup_control_socket(self):
        ronan_common.ensure_dirs()
        sock_path = ronan_common.POPUPS_SOCK_PATH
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
                raw = conn.recv(512).decode("utf-8", errors="ignore").strip()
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
        if cmd.startswith("toggle "):
            spec = cmd[7:].strip()
            kind, _, arg = spec.partition(":")
            kind = kind.strip()
            arg = arg.strip()
            if kind not in self.SUPPORTED:
                return f"err unknown popup {kind}"
            GLib.idle_add(self._toggle_popup, kind, arg)
            return "ok"
        if cmd == "close-all":
            GLib.idle_add(self._close_active, False)
            return "ok"
        if cmd == "reload-theme":
            self._reload_css()
            return "ok"
        if cmd == "reload-menus":
            menu_windows = {
                "launcher", "cyber-launcher", "app-grid", "kali-launcher",
                "db-launcher", "nix-launcher", "bsd-launcher",
            }
            if self._active_popup and self._active_popup.get("kind") in menu_windows:
                self._close_active(animate=False)
            for kind in menu_windows:
                entry = self._pool.pop(kind, None)
                if entry is not None:
                    entry["win"].destroy()
            self._menu_tree = None
            self._menu_sig = None
            self._app_grid_index = None
            if self._gtk_ready and ("launcher" in self._mods or "kali-launcher" in self._mods):
                self._rebuild_menu_caches(force=True)
            return "ok"
        if cmd == "status":
            return "ok " + json.dumps(
                {
                    "pid": os.getpid(),
                    "active": self._active_popup["kind"] if self._active_popup else None,
                    "last_open_ms": self._last_open_ms,
                    "last_open_by_kind": dict(self._last_open_by_kind),
                    "pooled": sorted(self._pool.keys()),
                    "watchers": 0,
                    "menu_cached": (
                        self._menu_tree is not None
                        and self._menu_tree.get_root_directory() is not None
                    ),
                    "cached_apps": len(self._launcher_apps),
                    "cached_kali_apps": len(self._kali_apps),
                    "db_cached": len(self._db_distroboxes),
                    "icon_cache": len(ronan_common._ICON_PIXBUF_CACHE),
                    "icon_prewarm_left": len(self._icon_prewarm_queue),
                }
            )
        if cmd == "quit":
            GLib.idle_add(self.shutdown)
            return "ok"
        return "err unknown"

    def _on_sigusr2(self):
        self._reload_css()
        return True

    def shutdown(self):
        self._shutting_down = True
        if self._icon_prewarm_timer is not None:
            GLib.source_remove(self._icon_prewarm_timer)
            self._icon_prewarm_timer = None
        if self._srv_watch is not None:
            GLib.source_remove(self._srv_watch)
            self._srv_watch = None
        if self._srv_sock is not None:
            try:
                self._srv_sock.close()
            except OSError:
                pass
            self._srv_sock = None
        self._close_active(animate=False)
        for _k, entry in list(self._pool.items()):
            win = entry.get("win")
            if win is not None:
                try:
                    win.destroy()
                except Exception:
                    pass
        self._pool.clear()
        self._destroy_backdrop()
        for path in (ronan_common.POPUPS_SOCK_PATH, ronan_common.POPUPS_PID_FILE):
            try:
                if os.path.exists(path):
                    os.unlink(path)
            except OSError:
                pass
        if Gtk is not None and Gtk.main_level() > 0:
            Gtk.main_quit()
        if self._main_loop is not None and self._main_loop.is_running():
            self._main_loop.quit()
        return False


def main():
    ronan_common.ensure_dirs()
    with open(ronan_common.POPUPS_PID_FILE, "w", encoding="utf-8") as fh:
        fh.write(str(os.getpid()))

    main_loop = GLib.MainLoop()
    daemon = PopupDaemon(main_loop=main_loop)
    try:
        main_loop.run()
    except KeyboardInterrupt:
        pass
    finally:
        daemon.shutdown()
    return 0


if __name__ == "__main__":
    sys.exit(main())
