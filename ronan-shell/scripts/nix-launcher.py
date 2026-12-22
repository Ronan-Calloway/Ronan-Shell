#!/usr/bin/python3
"""NixApps — GTK Layer Shell launcher & manager for NixOS systemd-nspawn container."""
import json
import os
import shlex
import shutil
import subprocess
import sys
import threading
import time

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _s.sendall(b"toggle nix-launcher\n")
            if _s.recv(128).startswith(b"ok"):
                sys.exit(0)
        except OSError:
            pass
        finally:
            try:
                _s.close()
            except OSError:
                pass

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common

MACHINE_NAME = "nixos"
NIX_CACHE_FILE = os.path.expanduser("~/.cache/ronan-shell/nix-apps.json")
NIX_FASTFETCH_SRC = os.path.expanduser("~/.config/fastfetch/nixos.jsonc")

CSS = b"""
window#ronan-nix-launcher {
  background-color: transparent;
}
window#ronan-nix-launcher viewport,
window#ronan-nix-launcher scrolledwindow {
  background-color: transparent;
  background-image: none;
  border: none;
  box-shadow: none;
}
.nix-panel {
  background-color: rgba(18, 22, 30, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(126, 186, 228, 0.40);
  border-radius: 14px;
  padding: 12px;
}
.nix-title {
  color: #7ebae4;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
  font-weight: bold;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}
.nix-status-up {
  color: #b8bb26;
  background-color: rgba(184, 187, 38, 0.14);
  border: 1px solid rgba(184, 187, 38, 0.30);
  border-radius: 99px;
  padding: 2px 9px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}
.nix-status-down {
  color: #bdae93;
  background-color: rgba(102, 92, 84, 0.25);
  border: 1px solid rgba(189, 174, 147, 0.20);
  border-radius: 99px;
  padding: 2px 9px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
}
.nix-ctrl-btn {
  background-color: rgba(24, 30, 42, 0.82);
  color: #ebdbb2;
  border: 1px solid rgba(126, 186, 228, 0.25);
  border-radius: 8px;
  padding: 6px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
}
.nix-ctrl-btn:hover {
  background-color: rgba(126, 186, 228, 0.22);
  color: #83a598;
}
.nix-ctrl-danger {
  color: #fb4934;
  border-color: rgba(251, 73, 52, 0.30);
}
.nix-ctrl-danger:hover {
  background-color: rgba(251, 73, 52, 0.20);
  color: #fb4934;
}
.nix-search {
  background-color: rgba(24, 30, 42, 0.86);
  color: #ebdbb2;
  border: 1px solid rgba(126, 186, 228, 0.30);
  border-radius: 10px;
  padding: 6px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  caret-color: #7ebae4;
}
.nix-search:focus {
  border-color: #7ebae4;
  background-color: rgba(24, 30, 42, 0.96);
}
.nix-section-hdr {
  color: #7ebae4;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
  padding: 4px 4px 2px 4px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}
.nix-row {
  color: #ebdbb2;
  background: transparent;
  border: 0;
  box-shadow: none;
  border-radius: 8px;
  padding: 6px 8px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
}
.nix-row:hover,
.nix-row:focus {
  background-color: rgba(126, 186, 228, 0.20);
  color: #8ec07c;
}
.nix-sub {
  color: #bdae93;
  font-size: 10.5px;
}
"""

SCAN_NIX_SH = r"""
for d in /run/current-system/sw/share/applications /etc/profiles/per-user/*/share/applications /root/.nix-profile/share/applications; do
  [ -d "$d" ] || continue
  for f in "$d"/*.desktop; do
    [ -f "$f" ] || continue
    awk '
      BEGIN { in_entry=0; name=""; exec=""; icon=""; cats=""; term="false"; nodisp="false"; }
      /^\[Desktop Entry\]/ { in_entry=1; next }
      /^\[/ { if (in_entry) exit }
      in_entry {
        if ($0 ~ /^Name=/ && name=="") { sub(/^Name=/, ""); name=$0 }
        else if ($0 ~ /^Exec=/ && exec=="") { sub(/^Exec=/, ""); exec=$0 }
        else if ($0 ~ /^Icon=/ && icon=="") { sub(/^Icon=/, ""); icon=$0 }
        else if ($0 ~ /^Categories=/ && cats=="") { sub(/^Categories=/, ""); cats=$0 }
        else if ($0 ~ /^Terminal=/ ) { sub(/^Terminal=/, ""); term=tolower($0) }
        else if ($0 ~ /^NoDisplay=/ ) { sub(/^NoDisplay=/, ""); nodisp=tolower($0) }
      }
      END {
        if (nodisp != "true" && name != "" && exec != "") {
          gsub(/\t/, " ", name); gsub(/\t/, " ", exec); gsub(/\t/, " ", icon); gsub(/\t/, " ", cats);
          printf "%s\t%s\t%s\t%s\t%s\n", name, exec, icon, cats, term
        }
      }
    ' "$f"
  done
done
"""


def get_machine_info(machine=MACHINE_NAME):
    if not shutil.which("machinectl"):
        return False, ""
    try:
        res = subprocess.run(
            ["machinectl", "show", machine, "--property=State,Addresses"],
            text=True,
            capture_output=True,
            timeout=3,
        )
        if res.returncode == 0:
            props = {}
            for line in res.stdout.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    props[k.strip()] = v.strip()
            return props.get("State", "").lower() == "running", props.get("Addresses", "").strip()
    except (OSError, subprocess.SubprocessError):
        pass
    return False, ""


def load_cached_apps():
    if os.path.isfile(NIX_CACHE_FILE):
        try:
            with open(NIX_CACHE_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                return data
        except (OSError, json.JSONDecodeError):
            pass
    return []


def save_cached_apps(apps):
    os.makedirs(os.path.dirname(NIX_CACHE_FILE), exist_ok=True)
    try:
        with open(NIX_CACHE_FILE, "w", encoding="utf-8") as fh:
            json.dump(apps, fh, indent=2)
    except OSError:
        pass


def strip_field_codes(cmd):
    parts = []
    for tok in shlex.split(cmd):
        if tok.startswith("%") and len(tok) == 2:
            continue
        parts.append(tok)
    return " ".join(shlex.quote(p) for p in parts)


def open_kitty_cmd(title, inner_cmd):
    term = shutil.which("kitty") or "kitty"
    subprocess.Popen(
        [term, "--title", title, "-e", "sh", "-c", inner_cmd],
        start_new_session=True,
    )


class NixLauncher(Gtk.Window):
    def __init__(self, on_close=None, load_css=True, auto_refresh=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close or Gtk.main_quit
        self._alive = True
        self._search_timer = None
        self._status_refreshing = False
        self._last_status_refresh_at = 0.0
        self.set_name("ronan-nix-launcher")
        self.set_title("Ronan Shell NixOS Apps")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        GtkLayerShell.init_for_window(self)
        GtkLayerShell.set_namespace(self, "ronan-nix-launcher")
        GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.LEFT, True)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
        GtkLayerShell.set_margin(self, GtkLayerShell.Edge.LEFT, 168)
        GtkLayerShell.set_exclusive_zone(self, -1)
        GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        if load_css:
            ronan_common.load_themed_css(CSS)

        self.apps = load_cached_apps()
        self.running = False
        self.addrs = ""

        self._build_ui()
        self._populate_apps()
        if auto_refresh:
            self._refresh_status_async()
            GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", self._on_destroy)

    def _cancel_search_timer(self):
        if self._search_timer is not None:
            GLib.source_remove(self._search_timer)
            self._search_timer = None

    def _on_destroy(self, *_args):
        self._alive = False
        self._cancel_search_timer()

    def on_open(self):
        self._cancel_search_timer()
        self.apps = load_cached_apps()
        if self.search.get_text():
            self.search.set_text("")
        else:
            self._populate_apps()
        self._refresh_status_async()
        GLib.idle_add(lambda: (self.search.grab_focus(), False)[1])

    def on_close_hide(self):
        self._cancel_search_timer()

    def _build_ui(self):
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        panel.get_style_context().add_class("nix-panel")
        panel.set_size_request(430, 480)
        self.panel = panel
        self.anim_widget = panel
        self.add(panel)

        # Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title = Gtk.Label(label="  NixApps  (systemd-nspawn)")
        title.get_style_context().add_class("nix-title")
        title.set_xalign(0)
        hdr.pack_start(title, True, True, 0)

        self.status_lbl = Gtk.Label(label="...")
        hdr.pack_end(self.status_lbl, False, False, 0)
        panel.pack_start(hdr, False, False, 0)

        # Controls
        ctrls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        shell_btn = Gtk.Button(label="󰆍  Shell")
        shell_btn.get_style_context().add_class("nix-ctrl-btn")
        shell_btn.connect("clicked", self._on_open_shell)
        ctrls.pack_start(shell_btn, True, True, 0)

        self.power_btn = Gtk.Button(label="󰐥  Start")
        self.power_btn.get_style_context().add_class("nix-ctrl-btn")
        self.power_btn.connect("clicked", self._on_toggle_power)
        ctrls.pack_start(self.power_btn, True, True, 0)

        scan_btn = Gtk.Button(label="↻  Scan Apps")
        scan_btn.get_style_context().add_class("nix-ctrl-btn")
        scan_btn.connect("clicked", self._on_scan_apps)
        ctrls.pack_start(scan_btn, True, True, 0)

        ff_btn = Gtk.Button(label="󰚰  Fastfetch")
        ff_btn.get_style_context().add_class("nix-ctrl-btn")
        ff_btn.set_tooltip_text("Sync host Fastfetch config into NixOS container")
        ff_btn.connect("clicked", self._on_sync_fastfetch)
        ctrls.pack_start(ff_btn, True, True, 0)

        panel.pack_start(ctrls, False, False, 0)

        # Search
        self.search = Gtk.Entry()
        self.search.set_placeholder_text("Search NixOS apps or actions...")
        self.search.get_style_context().add_class("nix-search")
        self.search.connect("changed", self._on_search_changed)
        panel.pack_start(self.search, False, False, 0)

        # Scrollable list
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        self.list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        scroll.add(self.list_box)
        panel.pack_start(scroll, True, True, 0)

        self.footer_lbl = Gtk.Label(label="Click 'Scan Apps' to index .desktop apps inside NixOS")
        self.footer_lbl.get_style_context().add_class("nix-sub")
        self.footer_lbl.set_xalign(0)
        panel.pack_start(self.footer_lbl, False, False, 0)

    def _refresh_status_async(self):
        now = time.monotonic()
        if self._status_refreshing or now - self._last_status_refresh_at < 10:
            return
        self._status_refreshing = True
        self._last_status_refresh_at = now

        def worker():
            running, addrs = get_machine_info()
            GLib.idle_add(self._apply_status, running, addrs)

        threading.Thread(target=worker, daemon=True).start()

    def _apply_status(self, running, addrs):
        self._status_refreshing = False
        if not self._alive:
            return False
        self.running, self.addrs = running, addrs
        ctx = self.status_lbl.get_style_context()
        ctx.remove_class("nix-status-up")
        ctx.remove_class("nix-status-down")
        pctx = self.power_btn.get_style_context()
        pctx.remove_class("nix-ctrl-danger")
        if self.running:
            ip = self.addrs.split()[0] if self.addrs else ""
            self.status_lbl.set_text(f"● Running  {ip}".strip())
            ctx.add_class("nix-status-up")
            self.power_btn.set_label("󰐥  Poweroff")
            pctx.add_class("nix-ctrl-danger")
        else:
            self.status_lbl.set_text("○ Stopped")
            ctx.add_class("nix-status-down")
            self.power_btn.set_label("󰐥  Start")
        return False

    def _refresh_status(self):
        running, addrs = get_machine_info()
        return self._apply_status(running, addrs)

    def _on_search_changed(self, entry):
        self._cancel_search_timer()
        if not entry.get_text().strip():
            self._populate_apps()
            return
        self._search_timer = GLib.timeout_add(50, self._apply_search_debounced)

    def _apply_search_debounced(self):
        self._search_timer = None
        if self._alive and self.get_visible():
            self._populate_apps()
        return False

    def _make_row(self, icon_str, name, subtitle, callback):
        btn = Gtk.Button()
        btn.get_style_context().add_class("nix-row")
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ico = Gtk.Label(label=icon_str)
        ico.set_size_request(20, -1)
        box.pack_start(ico, False, False, 0)

        lbl = Gtk.Label(label=name)
        lbl.set_xalign(0)
        lbl.set_ellipsize(Pango.EllipsizeMode.END)
        box.pack_start(lbl, True, True, 0)

        if subtitle:
            sub = Gtk.Label(label=subtitle)
            sub.get_style_context().add_class("nix-sub")
            box.pack_end(sub, False, False, 0)

        btn.add(box)
        btn.connect("clicked", callback)
        return btn

    def _populate_apps(self):
        for child in self.list_box.get_children():
            self.list_box.remove(child)

        query = self.search.get_text().strip().lower()

        quick_actions = [
            ("", "NixOS Root Shell", "machinectl shell", self._on_open_shell),
            ("󰒓", "nixos-rebuild switch", "Rebuild NixOS", lambda *_: self._run_in_nix_term("NixOS Rebuild", "nixos-rebuild switch")),
            ("󰏖", "NixOS System Packages", "nix-store -q", lambda *_: self._run_in_nix_term("NixOS Packages", "nix-store -q --requisites /run/current-system/sw | sort -u | less")),
            ("󰄨", "NixOS Fastfetch", "Preview info", lambda *_: self._run_in_nix_term("NixOS Fastfetch", "fastfetch; echo; read -p 'Press Enter...' _")),
        ]

        q_hdr = Gtk.Label(label="QUICK ACTIONS")
        q_hdr.get_style_context().add_class("nix-section-hdr")
        q_hdr.set_xalign(0)
        self.list_box.pack_start(q_hdr, False, False, 0)

        for ico, name, sub, cb in quick_actions:
            if not query or query in name.lower() or query in sub.lower():
                self.list_box.pack_start(self._make_row(ico, name, sub, cb), False, False, 0)

        filtered = [a for a in self.apps if not query or query in a["name"].lower() or query in a.get("exec", "").lower()]
        a_hdr = Gtk.Label(label=f"NIXOS APPLICATIONS ({len(filtered)})")
        a_hdr.get_style_context().add_class("nix-section-hdr")
        a_hdr.set_xalign(0)
        self.list_box.pack_start(a_hdr, False, False, 4)

        if not filtered:
            empty = Gtk.Label(label="No .desktop apps cached yet — click 'Scan Apps' above" if not self.apps else "No matching NixOS apps")
            empty.get_style_context().add_class("nix-sub")
            empty.set_xalign(0)
            self.list_box.pack_start(empty, False, False, 4)
        else:
            for app in filtered:
                ico = "󰆍" if app.get("terminal") else "󰀻"
                row = self._make_row(ico, app["name"], app.get("category", "NixOS"), lambda _, a=app: self._launch_app(a))
                self.list_box.pack_start(row, False, False, 0)

        self.list_box.show_all()

    def _on_open_shell(self, *_):
        cfg_b64 = ""
        if os.path.isfile(NIX_FASTFETCH_SRC):
            import base64
            with open(NIX_FASTFETCH_SRC, "rb") as fh:
                cfg_b64 = base64.b64encode(fh.read()).decode("ascii")
        setup = (
            f"mkdir -p /root/.config/fastfetch && "
            f"printf '%s' {shlex.quote(cfg_b64)} | base64 -d > /root/.config/fastfetch/config.jsonc && "
            f"(grep -q 'fastfetch' /root/.bashrc 2>/dev/null || "
            f"printf '\\n[[ $- == *i* ]] && command -v fastfetch >/dev/null 2>&1 && fastfetch\\n' >> /root/.bashrc); "
        ) if cfg_b64 else ""
        inner = f"{setup}exec bash -i"
        q_inner = shlex.quote(inner)
        open_kitty_cmd(
            "NixOS Shell",
            f"machinectl shell root@{MACHINE_NAME} /bin/sh -lc {q_inner} || sudo machinectl shell root@{MACHINE_NAME} /bin/sh -lc {q_inner}",
        )
        self._on_close()

    def _run_in_nix_term(self, title, cmd):
        quoted = shlex.quote(cmd)
        open_kitty_cmd(
            title,
            f"machinectl shell root@{MACHINE_NAME} /bin/sh -lc {quoted} || sudo machinectl shell root@{MACHINE_NAME} /bin/sh -lc {quoted}",
        )
        self._on_close()

    def _launch_app(self, app):
        cmd = strip_field_codes(app["exec"])
        if app.get("terminal"):
            self._run_in_nix_term(app["name"], cmd)
            return
        wdisp = os.environ.get("WAYLAND_DISPLAY", "wayland-1")
        disp = os.environ.get("DISPLAY", ":0")
        subprocess.Popen(
            [
                "machinectl",
                "shell",
                f"--setenv=WAYLAND_DISPLAY={wdisp}",
                f"--setenv=DISPLAY={disp}",
                f"root@{MACHINE_NAME}",
                "/bin/sh",
                "-lc",
                cmd,
            ],
            start_new_session=True,
        )
        self._on_close()

    def _on_toggle_power(self, *_):
        action = "poweroff" if self.running else "start"
        self.footer_lbl.set_text(f"Running machinectl {action} {MACHINE_NAME}...")

        def worker():
            subprocess.run(["machinectl", action, MACHINE_NAME], capture_output=True)
            running, addrs = get_machine_info()
            GLib.idle_add(self._apply_status, running, addrs)
            GLib.idle_add(self.footer_lbl.set_text, f"Container {action} completed")

        threading.Thread(target=worker, daemon=True).start()

    def _on_scan_apps(self, *_):
        self.footer_lbl.set_text("Scanning .desktop apps inside NixOS...")

        def worker():
            try:
                res = subprocess.run(
                    ["machinectl", "shell", f"root@{MACHINE_NAME}", "/bin/sh", "-c", SCAN_NIX_SH],
                    text=True,
                    capture_output=True,
                    timeout=15,
                )
                if res.returncode != 0:
                    GLib.idle_add(self.footer_lbl.set_text, f"Scan failed (exit {res.returncode})")
                    return
                apps = []
                seen = set()
                for line in res.stdout.splitlines():
                    parts = line.split("\t")
                    if len(parts) < 5:
                        continue
                    name, raw_exec, icon, cats, term = [p.strip() for p in parts[:5]]
                    if not name or not raw_exec or name.lower() in seen:
                        continue
                    seen.add(name.lower())
                    cat = cats.split(";")[0] if cats else "NixOS"
                    apps.append({
                        "name": name,
                        "exec": raw_exec,
                        "icon": icon,
                        "category": cat or "NixOS",
                        "terminal": term == "true",
                    })
                apps.sort(key=lambda a: a["name"].lower())
                save_cached_apps(apps)
                self.apps = apps
                GLib.idle_add(self._populate_apps)
                GLib.idle_add(self.footer_lbl.set_text, f"Indexed {len(apps)} NixOS applications")
            except Exception as exc:
                GLib.idle_add(self.footer_lbl.set_text, f"Scan error: {exc}")

        threading.Thread(target=worker, daemon=True).start()

    def _on_sync_fastfetch(self, *_):
        if not os.path.isfile(NIX_FASTFETCH_SRC):
            self.footer_lbl.set_text("Missing ~/.config/fastfetch/nixos.jsonc")
            return
        cmd = (
            f"mkdir -p /var/lib/machines/{MACHINE_NAME}/root/.config/fastfetch && "
            f"cp -f {shlex.quote(NIX_FASTFETCH_SRC)} /var/lib/machines/{MACHINE_NAME}/root/.config/fastfetch/config.jsonc && "
            f"(grep -q 'fastfetch' /var/lib/machines/{MACHINE_NAME}/root/.bashrc 2>/dev/null || "
            f"printf '\\n[[ $- == *i* ]] && command -v fastfetch >/dev/null 2>&1 && fastfetch\\n' >> /var/lib/machines/{MACHINE_NAME}/root/.bashrc)"
        )
        open_kitty_cmd(
            "Sync NixOS Fastfetch",
            f"sudo sh -c {shlex.quote(cmd)} && echo 'Fastfetch NixOS synced!' || echo 'Failed'; sleep 1.5",
        )
        self._on_close()

    def _on_key_press(self, _, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        return False


def main():
    lock = ronan_common.acquire_popup_lock("nix-launcher")
    if lock is None:
        return 0
    windows = {}

    def close_all():
        for w in windows.values():
            try:
                w.destroy()
            except Exception:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    win = NixLauncher(on_close=close_all, load_css=True, auto_refresh=True)
    windows["backdrop"] = backdrop
    windows["win"] = win
    win.connect("destroy", lambda *_: close_all())
    ronan_common.install_sigterm_quit(close_all)
    backdrop.show_all()
    win.show_all()
    win.present()
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    main()
