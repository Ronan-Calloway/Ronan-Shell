#!/usr/bin/python3
"""Ronan Shell Settings: bespoke control center for Wallpaper, Bar, Dock, Widgets, Appearance & Plugins."""
import concurrent.futures
import glob
import hashlib
import os
import signal
import sys
import threading
import time

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _tab = ""
    if "--tab" in sys.argv:
        _ti = sys.argv.index("--tab")
        if _ti + 1 < len(sys.argv):
            _tab = sys.argv[_ti + 1].strip()
    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _cmd = f"toggle ronan-settings:{_tab}\n" if _tab else "toggle ronan-settings\n"
            _s.sendall(_cmd.encode("utf-8"))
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
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import plugin_manager
import ronan_common
import ronan_theme
import settings_pages
import shell_config


THUMB_CACHE_DIR = os.path.join(ronan_common.CACHE_DIR, "wp-thumbs")

CSS = b"""
window#ronan-settings {
  background-color: transparent;
}
.rs-shell {
  background-color: rgba(29, 32, 33, 0.96);
  color: #ebdbb2;
  border: 1px solid rgba(255, 255, 255, 0.09);
  border-radius: 16px;
}
.rs-sidebar {
  background-color: rgba(32, 35, 36, 0.96);
  border-right: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 16px 0 0 16px;
  padding: 20px 12px 16px 12px;
}
.rs-brand-title {
  color: #fbf1c7;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
  font-weight: 700;
}
.rs-brand-sub {
  color: #928374;
  font-size: 11px;
}
.rs-nav-btn {
  color: #bdae93;
  background-color: transparent;
  border: 1px solid transparent;
  border-radius: 8px;
  padding: 8px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  font-weight: 500;
  transition: background-color 120ms ease-out, color 120ms ease-out, border-color 120ms ease-out;
}
.rs-nav-btn:hover {
  background-color: rgba(255, 255, 255, 0.04);
  color: #fbf1c7;
}
.rs-nav-btn:active {
  background-color: rgba(255, 255, 255, 0.08);
}
.rs-nav-btn:focus {
  outline: 2px solid rgba(254, 128, 25, 0.72);
  outline-offset: 1px;
}
.rs-nav-btn.active {
  background-color: rgba(254, 128, 25, 0.12);
  border-color: rgba(254, 128, 25, 0.28);
  color: #fbf1c7;
  font-weight: 600;
}
.rs-nav-ico {
  min-width: 18px;
  font-size: 13.5px;
  color: #928374;
}
.rs-nav-btn.active .rs-nav-ico {
  color: #fe8019;
}
.rs-content-wrap {
  padding: 20px 24px 20px 24px;
}
.rs-page-title {
  color: #fbf1c7;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 18px;
  font-weight: 700;
}
.rs-page-sub {
  color: #a89984;
  font-size: 12px;
}
.rs-group-title {
  color: #d5c4a1;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12.5px;
  font-weight: 600;
}
.rs-group-card {
  background-color: #282828;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 12px;
  padding: 4px 16px;
}
.rs-row {
  padding: 11px 0;
  border-bottom: 1px solid rgba(255, 255, 255, 0.05);
}
.rs-row-last {
  padding: 11px 0;
}
.rs-row-title {
  color: #ebdbb2;
  font-size: 13px;
  font-weight: 500;
}
.rs-row-desc {
  color: #928374;
  font-size: 11.5px;
}
.rs-val-readout {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: 600;
  min-width: 44px;
}
.rs-btn {
  color: #ebdbb2;
  background-color: #3c3836;
  border: 1px solid rgba(255, 255, 255, 0.10);
  border-radius: 8px;
  padding: 6px 12px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: 500;
  transition: background-color 120ms ease-out, border-color 120ms ease-out;
}
.rs-btn:hover {
  background-color: #504945;
  border-color: rgba(255, 255, 255, 0.20);
}
.rs-btn:active {
  background-color: #202324;
}
.rs-btn:focus, .rs-close-btn:focus, .rs-seg-btn:focus, .rs-wp-card:focus, switch.rs-switch:focus {
  outline: 2px solid rgba(254, 128, 25, 0.75);
  outline-offset: 1px;
}
.rs-btn.primary {
  background-color: #fe8019;
  color: #1d2021;
  border-color: #fe8019;
  font-weight: 600;
}
.rs-btn.primary:hover {
  background-color: #fe8019;
  border-color: #fe8019;
}
.rs-btn.primary:active {
  background-color: #d65d0e;
  border-color: #d65d0e;
}
.rs-btn.danger:hover {
  background-color: rgba(251, 73, 52, 0.16);
  border-color: rgba(251, 73, 52, 0.45);
  color: #fb4934;
}
.rs-close-btn {
  color: #a89984;
  background-color: #32302f;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  min-width: 30px;
  min-height: 30px;
  padding: 0;
  font-size: 12px;
}
.rs-close-btn:hover {
  background-color: rgba(251, 73, 52, 0.18);
  border-color: rgba(251, 73, 52, 0.45);
  color: #fb4934;
}
.rs-seg-wrap {
  background-color: #1d2021;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  padding: 2px;
}
.rs-seg-btn {
  color: #a89984;
  background-color: transparent;
  border: 0;
  border-radius: 6px;
  padding: 4px 11px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 500;
}
.rs-seg-btn:hover {
  color: #ebdbb2;
}
.rs-seg-btn.active {
  background-color: #504945;
  color: #fe8019;
  font-weight: 600;
}
switch.rs-switch {
  background-color: #3c3836;
  border: 1px solid rgba(255, 255, 255, 0.10);
  border-radius: 99px;
  min-width: 42px;
  min-height: 22px;
}
switch.rs-switch:checked {
  background-color: #fe8019;
  border-color: #fe8019;
}
switch.rs-switch slider {
  background-color: #ebdbb2;
  border-radius: 99px;
  min-width: 16px;
  min-height: 16px;
  margin: 2px;
}
switch.rs-switch:checked slider {
  background-color: #1d2021;
}
scale.rs-scale trough {
  background-color: #32302f;
  min-height: 6px;
  border-radius: 99px;
}
scale.rs-scale highlight {
  background-color: #fe8019;
  min-height: 6px;
  border-radius: 99px;
}
scale.rs-scale slider {
  background-color: #fbf1c7;
  border: 2px solid #fe8019;
  border-radius: 99px;
  min-width: 14px;
  min-height: 14px;
}
.rs-wp-card {
  background-color: #282828;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  padding: 4px;
  transition: border-color 120ms ease-out;
}
.rs-wp-card:hover {
  border-color: rgba(255, 255, 255, 0.24);
}
.rs-wp-card:active {
  background-color: #3c3836;
}
.rs-wp-card.active {
  border: 2px solid #fe8019;
  padding: 3px;
}
.rs-wp-name {
  color: #bdae93;
  font-size: 11px;
  margin-top: 2px;
}
.rs-plugin-card {
  background-color: #282828;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 12px;
  padding: 12px 14px;
}
.rs-tag {
  background-color: #32302f;
  color: #bdae93;
  border: 1px solid rgba(255, 255, 255, 0.07);
  border-radius: 6px;
  padding: 2px 7px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.rs-tag.enabled {
  background-color: rgba(184, 187, 38, 0.14);
  border-color: rgba(184, 187, 38, 0.30);
  color: #b8bb26;
}
entry.rs-entry {
  background-color: #111218;
  color: #ebdbb2;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 8px;
  padding: 7px 10px;
  font-size: 12.5px;
}
entry.rs-entry:focus {
  border-color: #fe8019;
}
.rs-swatch {
  min-width: 26px;
  min-height: 26px;
  border-radius: 99px;
  border: 2px solid transparent;
  padding: 0;
}
.rs-swatch.active {
  border-color: #ffffff;
}
.rs-status-toast {
  background-color: #1c1e2b;
  border: 1px solid rgba(254, 128, 25, 0.32);
  border-radius: 8px;
  padding: 5px 11px;
  color: #ebdbb2;
  font-size: 11.5px;
}
.rs-dimmer {
  background-color: rgba(20, 22, 23, 0.72);
  border-radius: 16px;
}
.rs-modal {
  background-color: #282828;
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 12px;
  padding: 18px;
}
scrollbar {
  background-color: transparent;
  min-width: 6px;
  min-height: 6px;
}
scrollbar trough {
  background-color: rgba(32, 27, 22, 0.92);
  border: 1px solid rgba(182, 128, 100, 0.16);
  border-radius: 3px;
  min-width: 6px;
  min-height: 6px;
}
scrollbar slider {
  background-color: rgba(182, 128, 100, 0.72);
  border: 1px solid rgba(245, 191, 86, 0.38);
  border-radius: 3px;
  min-width: 4px;
  min-height: 24px;
}
scrollbar slider:hover {
  background-color: rgba(245, 191, 86, 0.72);
  border-color: #f5bf56;
}
.rs-theme-card {
  background-color: #282828;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 12px;
  padding: 10px 14px;
  transition: border-color 120ms ease-out, background-color 120ms ease-out;
}
.rs-theme-card:hover {
  background-color: #32302f;
  border-color: rgba(255, 255, 255, 0.22);
}
.rs-theme-card.active {
  border: 2px solid #fe8019;
  background-color: rgba(254, 128, 25, 0.09);
  padding: 9px 13px;
}
.rs-theme-card:focus {
  outline: 2px solid rgba(254, 128, 25, 0.75);
  outline-offset: 1px;
}
.rs-theme-thumb {
  background-color: #1d2021;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 9px;
}
.rs-theme-name {
  color: #fbf1c7;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  font-weight: 700;
}
.rs-theme-desc {
  color: #bdae93;
  font-size: 11.5px;
}
.rs-theme-wp {
  color: #928374;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
}
.rs-theme-dot {
  min-width: 14px;
  min-height: 14px;
  border-radius: 99px;
  border: 1px solid rgba(255, 255, 255, 0.22);
}
.rs-theme-badge {
  background-color: #3c3836;
  color: #bdae93;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 99px;
  padding: 4px 11px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: 600;
}
.rs-theme-card.active .rs-theme-badge {
  background-color: #fe8019;
  color: #1d2021;
  border-color: #fe8019;
}
entry.rs-search-entry {
  background-color: #1d2021;
  color: #ebdbb2;
  border: 1px solid rgba(255, 255, 255, 0.10);
  border-radius: 8px;
  min-height: 28px;
  padding: 4px 10px;
  margin: 0 2px 6px 2px;
  font-size: 12px;
}
entry.rs-search-entry:focus {
  border-color: #fe8019;
}
.rs-nav-cat {
  color: #928374;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: 700;
  margin: 10px 8px 3px 8px;
}
.rs-cursor-card {
  background-color: #282828;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 10px;
  padding: 6px 8px;
  transition: border-color 120ms ease-out, background-color 120ms ease-out;
}
.rs-cursor-card:hover {
  background-color: #32302f;
  border-color: rgba(255, 255, 255, 0.22);
}
.rs-cursor-card.active {
  border: 2px solid #fe8019;
  background-color: rgba(254, 128, 25, 0.10);
  padding: 5px 7px;
}
.rs-badge-ok {
  background-color: rgba(184, 187, 38, 0.16);
  border-color: rgba(184, 187, 38, 0.35);
  color: #b8bb26;
}
.rs-badge-warn {
  background-color: rgba(254, 128, 25, 0.15);
  border-color: rgba(254, 128, 25, 0.35);
  color: #fe8019;
}
.rs-diag-row {
  padding: 9px 0;
}

/* Final RPG skin: Gilded Tome / Golden Glass control panel */
window#ronan-settings .rs-shell {
  background-color: rgba(22, 18, 14, 0.97);
  background-image: linear-gradient(135deg, rgba(245, 191, 86, 0.07), transparent 28%, rgba(182, 128, 100, 0.04));
  color: #f3efe2;
  border: 1.5px solid rgba(182, 128, 100, 0.48);
  border-top: 2px solid rgba(245, 191, 86, 0.68);
  border-left: 3px solid rgba(182, 128, 100, 0.42);
  border-radius: 10px;
  box-shadow: 0 18px 44px rgba(0, 0, 0, 0.58), inset 0 1px 0 rgba(243, 239, 226, 0.08);
}
window#ronan-settings .rs-sidebar {
  background-color: rgba(32, 27, 22, 0.96);
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.055), transparent 18%, rgba(0, 0, 0, 0.12));
  border-right: 1px solid rgba(182, 128, 100, 0.32);
  border-radius: 9px 0 0 9px;
  padding: 18px 10px 14px 10px;
}
window#ronan-settings .rs-brand-title,
window#ronan-settings .rs-page-title,
window#ronan-settings .rs-theme-name {
  color: #f5bf56;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.72);
}
window#ronan-settings .rs-brand-sub,
window#ronan-settings .rs-page-sub,
window#ronan-settings .rs-row-desc,
window#ronan-settings .rs-theme-desc,
window#ronan-settings .rs-theme-wp {
  color: #c7b58a;
}
window#ronan-settings .rs-content-wrap {
  background-color: transparent;
  padding: 18px 22px 18px 22px;
}
window#ronan-settings .rs-nav-cat {
  color: #a99570;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  letter-spacing: 0.5px;
}
window#ronan-settings .rs-nav-btn {
  color: #d7c8a5;
  background-color: transparent;
  border: 1px solid transparent;
  border-left: 2px solid transparent;
  border-radius: 7px;
  padding: 7px 9px;
}
window#ronan-settings .rs-nav-btn:hover {
  background-color: rgba(78, 61, 43, 0.62);
  border-color: rgba(182, 128, 100, 0.30);
  color: #f3efe2;
}
window#ronan-settings .rs-nav-btn.active {
  background-image: linear-gradient(90deg, rgba(245, 191, 86, 0.20), rgba(78, 61, 43, 0.64));
  border: 1px solid rgba(245, 191, 86, 0.48);
  border-left: 2px solid #f5bf56;
  color: #fff1c2;
}
window#ronan-settings .rs-nav-ico,
window#ronan-settings .rs-nav-btn.active .rs-nav-ico {
  color: #d7b56d;
}
window#ronan-settings .rs-group-title {
  color: #d7b56d;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  letter-spacing: 0.35px;
}
window#ronan-settings .rs-group-card,
window#ronan-settings .rs-plugin-card,
window#ronan-settings .rs-modal,
window#ronan-settings .rs-theme-card,
window#ronan-settings .rs-cursor-card {
  background-image: linear-gradient(180deg, rgba(49, 40, 31, 0.92), rgba(32, 27, 22, 0.92));
  border: 1px solid rgba(182, 128, 100, 0.32);
  border-radius: 8px;
}
window#ronan-settings .rs-row,
window#ronan-settings .rs-row-last {
  border-bottom-color: rgba(182, 128, 100, 0.16);
}
window#ronan-settings .rs-row-title,
window#ronan-settings .rs-theme-name {
  color: #f3efe2;
}
window#ronan-settings .rs-btn,
window#ronan-settings .rs-close-btn,
window#ronan-settings .rs-seg-btn {
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.92), rgba(43, 35, 27, 0.92));
  color: #d7c8a5;
  border: 1px solid rgba(182, 128, 100, 0.42);
  border-radius: 7px;
}
window#ronan-settings .rs-btn:hover,
window#ronan-settings .rs-close-btn:hover,
window#ronan-settings .rs-seg-btn:hover {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.20), rgba(78, 61, 43, 0.92));
  color: #f5bf56;
  border-color: rgba(245, 191, 86, 0.64);
}
window#ronan-settings .rs-btn.primary,
window#ronan-settings .rs-theme-card.active .rs-theme-badge {
  background-image: linear-gradient(180deg, #f5bf56, #b68064);
  color: #17100a;
  border-color: #f5bf56;
}
window#ronan-settings .rs-seg-wrap {
  background-color: rgba(32, 27, 22, 0.96);
  border: 1px solid rgba(182, 128, 100, 0.34);
  border-radius: 7px;
}
window#ronan-settings .rs-seg-btn.active {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.30), rgba(182, 128, 100, 0.16));
  color: #fff1c2;
  border: 1px solid rgba(245, 191, 86, 0.48);
}
window#ronan-settings switch.rs-switch {
  background-image: linear-gradient(180deg, rgba(49, 40, 31, 0.96), rgba(32, 27, 22, 0.96));
  border: 1px solid rgba(182, 128, 100, 0.46);
  border-radius: 6px;
}
window#ronan-settings switch.rs-switch:checked {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.76), rgba(182, 128, 100, 0.82));
  border-color: #f5bf56;
}
window#ronan-settings switch.rs-switch slider {
  background-image: linear-gradient(180deg, #d7c8a5, #9d8660);
  border: 1px solid rgba(243, 239, 226, 0.38);
  border-radius: 5px;
}
window#ronan-settings entry.rs-entry,
window#ronan-settings entry.rs-search-entry {
  background-color: rgba(32, 27, 22, 0.92);
  color: #f3efe2;
  border: 1px solid rgba(182, 128, 100, 0.38);
  border-radius: 7px;
}
window#ronan-settings entry.rs-entry:focus,
window#ronan-settings entry.rs-search-entry:focus {
  border-color: #f5bf56;
}
window#ronan-settings .rs-wp-card,
window#ronan-settings .rs-theme-thumb {
  background-image: linear-gradient(135deg, rgba(49, 40, 31, 0.94), rgba(32, 27, 22, 0.94));
  border: 1px solid rgba(182, 128, 100, 0.28);
  border-radius: 7px;
}
window#ronan-settings .rs-wp-card:hover,
window#ronan-settings .rs-theme-card:hover,
window#ronan-settings .rs-cursor-card:hover {
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.92), rgba(43, 35, 27, 0.92));
  border-color: rgba(245, 191, 86, 0.58);
}
window#ronan-settings .rs-wp-card.active,
window#ronan-settings .rs-theme-card.active,
window#ronan-settings .rs-cursor-card.active {
  background-image: linear-gradient(135deg, rgba(245, 191, 86, 0.16), rgba(78, 61, 43, 0.68));
  border: 2px solid #f5bf56;
}
window#ronan-settings .rs-wp-name {
  color: #c7b58a;
}
window#ronan-settings .rs-tag {
  background-color: rgba(49, 40, 31, 0.94);
  color: #c7b58a;
  border: 1px solid rgba(182, 128, 100, 0.30);
  border-radius: 5px;
}
window#ronan-settings .rs-status-toast {
  background-color: rgba(49, 40, 31, 0.96);
  color: #f3efe2;
  border: 1px solid rgba(245, 191, 86, 0.42);
  border-left: 2px solid #f5bf56;
  border-radius: 7px;
}
window#ronan-settings .rs-dimmer {
  background-color: rgba(12, 9, 7, 0.78);
  border-radius: 10px;
}
window#ronan-settings scrollbar {
  background-color: transparent;
  min-width: 6px;
  min-height: 6px;
}
window#ronan-settings scrollbar trough {
  background-color: rgba(32, 27, 22, 0.92);
  border: 1px solid rgba(182, 128, 100, 0.18);
  border-radius: 3px;
  min-width: 6px;
  min-height: 6px;
}
window#ronan-settings scrollbar slider {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.72), rgba(182, 128, 100, 0.88));
  background-color: rgba(182, 128, 100, 0.88);
  border: 1px solid rgba(245, 191, 86, 0.52);
  border-radius: 3px;
  min-width: 4px;
  min-height: 24px;
}
window#ronan-settings scrollbar slider:hover {
  background-image: linear-gradient(180deg, #f5bf56, #b68064);
  border-color: #f5bf56;
}
"""


def _list_wallpapers():
    exts = ("*.png", "*.jpg", "*.jpeg", "*.webp")
    found = []
    seen = set()
    for d in ronan_common.load_wallpaper_dirs():
        for ext in exts:
            for p in sorted(glob.glob(os.path.join(d, ext))):
                rp = os.path.realpath(p)
                if rp not in seen and os.path.isfile(rp):
                    seen.add(rp)
                    found.append(p)
    return found[:36]


def _make_thumb_pixbuf(path, w=178, h=104):
    os.makedirs(THUMB_CACHE_DIR, exist_ok=True)
    key = hashlib.sha1(f"{path}:{os.path.getmtime(path)}".encode()).hexdigest()
    cpath = os.path.join(THUMB_CACHE_DIR, f"{key}-{w}x{h}.png")
    if os.path.isfile(cpath):
        try:
            return GdkPixbuf.Pixbuf.new_from_file(cpath)
        except GLib.Error:
            pass
    try:
        src = GdkPixbuf.Pixbuf.new_from_file(path)
        sw, sh = src.get_width(), src.get_height()
        if sw <= 0 or sh <= 0:
            return None
        scale = max(w / sw, h / sh)
        nw, nh = int(round(sw * scale)), int(round(sh * scale))
        scaled = src.scale_simple(nw, nh, GdkPixbuf.InterpType.BILINEAR)
        x0 = max(0, (nw - w) // 2)
        y0 = max(0, (nh - h) // 2)
        cropped = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, scaled.get_has_alpha(), 8, w, h)
        scaled.copy_area(x0, y0, min(w, nw - x0), min(h, nh - y0), cropped, 0, 0)
        cropped.savev(cpath, "png", [], [])
        return cropped
    except (OSError, GLib.Error):
        return None


class RonanSettingsApp(Gtk.Window):
    def __init__(self, on_close, initial_tab="wallpaper", css_provider=None, backdrop=None, css_source=None):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._css_provider = css_provider
        self._css_source = css_source
        self._backdrop = backdrop
        self._alive = True
        self._updating = False
        self._applying_theme = False
        self.cfg = shell_config.load_settings()
        self._requested_tab = initial_tab
        self._active_tab = None
        self._nav_buttons = {}
        self._nav_cat_widgets = {}
        self._pages = {}
        self._wp_cards = {}
        self._theme_cards = {}
        self._theme_thumbs = {}
        self._status_timer = None
        self._tdp_poll_id = None
        self._tdp_auth_id = None
        self._pwr_auth_id = None

        self.set_name("ronan-settings")
        self.set_title("Ronan Shell Settings")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-settings")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", self._on_destroy)
        self._build_ui()

    def _on_destroy(self, *_args):
        self._alive = False
        for spec in self._pages.values():
            try:
                spec["controller"].on_leave()
            except Exception:
                pass
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None
        if self._tdp_poll_id is not None:
            GLib.source_remove(self._tdp_poll_id)
            self._tdp_poll_id = None
        if self._tdp_auth_id is not None:
            GLib.source_remove(self._tdp_auth_id)
            self._tdp_auth_id = None
        if self._pwr_auth_id is not None:
            GLib.source_remove(self._pwr_auth_id)
            self._pwr_auth_id = None

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if self.modal_dimmer.get_visible():
                self.modal_dimmer.hide()
                return True
            self._on_close()
            return True
        return False

    def _flash_status(self, text):
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None
        self.status_pill.set_text(text)
        self.status_pill.show()
        self._status_timer = GLib.timeout_add(2400, self._hide_status)

    def _hide_status(self):
        self._status_timer = None
        if self._alive:
            self.status_pill.hide()
        return False

    def _save(self):
        self.cfg = shell_config.save_settings(self.cfg)

    def _reload_theme_css(self):
        if self._css_provider is not None:
            ronan_common.load_themed_css(CSS, provider=self._css_provider)

    def _enter_power_tab(self):
        self._refresh_power_status()
        if self._tdp_poll_id is None:
            self._tdp_poll_id = GLib.timeout_add(1500, self._poll_power_status)

    def _leave_power_tab(self):
        if self._tdp_poll_id is not None:
            GLib.source_remove(self._tdp_poll_id)
            self._tdp_poll_id = None

    def _wallpaper_header_actions(self, box):
        add_dir = Gtk.Button(label="+ Add Folder")
        add_dir.get_style_context().add_class("rs-btn")
        add_dir.connect("clicked", self._on_add_wp_folder)
        box.pack_start(add_dir, False, False, 0)

    def _plugins_header_actions(self, box):
        new_b = Gtk.Button(label="+ New Plugin")
        new_b.get_style_context().add_class("rs-btn")
        new_b.connect("clicked", lambda *_: self._open_scaffold_modal())
        inst_b = Gtk.Button(label="+ Install Plugin")
        inst_b.get_style_context().add_class("rs-btn")
        inst_b.get_style_context().add_class("primary")
        inst_b.connect("clicked", lambda *_: self._open_install_modal())
        box.pack_start(new_b, False, False, 0)
        box.pack_start(inst_b, False, False, 0)

    def _enter_themes_tab(self):
        self.cfg = shell_config.load_settings()
        self._refresh_theme_cards()

    def _build_legacy_pages(self):
        Legacy = settings_pages.LegacyPageAdapter
        return [
            {
                "key": "wallpaper",
                "title": "Wallpaper",
                "nav_label": "Wallpaper",
                "icon": "\U000f0e09",
                "category": "Appearance",
                "subtitle": "Choose backdrop or register a wallpaper folder",
                "keywords": ["wallpaper", "backdrop", "image", "folder", "pictures"],
                "controller": Legacy(
                    self._build_wallpaper_page(),
                    on_enter_cb=self._load_wallpaper_grid_async,
                    header_cb=self._wallpaper_header_actions,
                ),
            },
            {
                "key": "themes",
                "title": "Shell Themes",
                "nav_label": "Themes",
                "icon": "\U000f050e",
                "category": "Appearance",
                "subtitle": "Switch full color palette, terminal, compositor, and wallpaper in one click",
                "keywords": ["theme", "palette", "gruvbox", "catppuccin", "cyber", "moonlit", "kitty"],
                "controller": Legacy(self._build_themes_page(), on_enter_cb=self._enter_themes_tab),
            },
            {
                "key": "appearance",
                "title": "Appearance",
                "nav_label": "Appearance",
                "icon": "\U000f03d8",
                "category": "Appearance",
                "subtitle": "Accent tokens and surface transparency across shell surfaces",
                "keywords": ["accent", "opacity", "transparency", "color", "alpha"],
                "controller": Legacy(self._build_appearance_page()),
            },
            {
                "key": "bar",
                "title": "Bar Layout",
                "nav_label": "Bar Layout",
                "icon": "\U000f0614",
                "category": "Shell Layout",
                "subtitle": "Move the system bar edge and control active modules",
                "keywords": ["bar", "waybar", "top", "bottom", "position", "clock", "hermes"],
                "controller": Legacy(self._build_bar_page()),
            },
            {
                "key": "dock",
                "title": "Dock",
                "nav_label": "Dock",
                "icon": "\U000f003b",
                "category": "Shell Layout",
                "subtitle": "Configure dock placement, icon scale, zoom, and pinned apps",
                "keywords": ["dock", "pin", "magnification", "zoom", "icon"],
                "controller": Legacy(self._build_dock_page(), on_enter_cb=self._refresh_dock_pins),
            },
            {
                "key": "widgets",
                "title": "Desktop Widgets",
                "nav_label": "Widgets",
                "icon": "\U000f056e",
                "category": "Shell Layout",
                "subtitle": "Toggle desktop cards, visualizer, and synced lyrics",
                "keywords": ["widget", "clock", "calendar", "visualizer", "lyrics", "media", "storage"],
                "controller": Legacy(self._build_widgets_page()),
            },
            {
                "key": "power",
                "title": "Power & Performance",
                "nav_label": "Power & Perf",
                "icon": "\U000f050f",
                "category": "Compositor & System",
                "subtitle": "Default battery performance unlock (overclock) and Extreme Battery Saver mode",
                "keywords": [
                    "power",
                    "thermal",
                    "tdp",
                    "ryzen",
                    "cpu",
                    "watts",
                    "temperature",
                    "overclock",
                    "battery",
                    "saver",
                    "hemat",
                    "baterai",
                    "ekstrem",
                    "gpu",
                    "performance",
                ],
                "controller": Legacy(
                    self._build_power_page(),
                    on_enter_cb=self._enter_power_tab,
                    on_leave_cb=self._leave_power_tab,
                ),
            },
            {
                "key": "plugins",
                "title": "Community Plugins",
                "nav_label": "Plugins",
                "icon": "\U000f0431",
                "category": "Recovery & Extensions",
                "subtitle": "Install, enable, or scaffold third-party modules",
                "keywords": ["plugin", "extension", "community", "install", "scaffold"],
                "controller": Legacy(
                    self._build_plugins_page(),
                    on_enter_cb=self._refresh_plugins_list,
                    header_cb=self._plugins_header_actions,
                ),
            },
        ]

    def _build_ui(self):
        self.overlay = Gtk.Overlay()
        self.anim_widget = ronan_common.setup_popup_anim(self.overlay)
        self.add(self.anim_widget)

        shell = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        shell.set_size_request(980, 660)
        shell.get_style_context().add_class("rs-shell")
        self.overlay.add(shell)

        # Left Navigation Rail
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        sidebar.set_size_request(234, -1)
        sidebar.get_style_context().add_class("rs-sidebar")

        brand = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        brand.set_margin_bottom(8)
        brand.set_margin_start(6)
        b_title = Gtk.Label(label="Ronan Shell", xalign=0)
        b_title.get_style_context().add_class("rs-brand-title")
        b_sub = Gtk.Label(label="Modular Control Center", xalign=0)
        b_sub.get_style_context().add_class("rs-brand-sub")
        brand.pack_start(b_title, False, False, 0)
        brand.pack_start(b_sub, False, False, 0)
        sidebar.pack_start(brand, False, False, 0)

        self.search_entry = Gtk.Entry()
        self.search_entry.get_style_context().add_class("rs-search-entry")
        self.search_entry.set_placeholder_text("\U000f0349  Search settings...")
        self.search_entry.connect("changed", self._on_search_changed)
        self.search_entry.connect("activate", self._on_search_activate)
        sidebar.pack_start(self.search_entry, False, False, 0)

        nav_scroll = Gtk.ScrolledWindow()
        nav_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        nav_vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        nav_scroll.add(nav_vbox)

        pages = settings_pages.discover_pages(self, self._build_legacy_pages())
        self.page_stack = Gtk.Stack()
        self.page_stack.set_transition_type(Gtk.StackTransitionType.NONE)

        by_cat = {}
        for spec in pages:
            self._pages[spec["key"]] = spec
            w = spec["controller"].widget
            w.set_no_show_all(True)
            self.page_stack.add_named(w, spec["key"])
            by_cat.setdefault(spec.get("category", "Recovery & Extensions"), []).append(spec)

        for cat_name, cat_pages in by_cat.items():
            cat_lbl = Gtk.Label(label=cat_name.upper(), xalign=0)
            cat_lbl.get_style_context().add_class("rs-nav-cat")
            cat_lbl.set_no_show_all(True)
            cat_lbl.show()
            nav_vbox.pack_start(cat_lbl, False, False, 0)

            cat_btns = []
            for spec in cat_pages:
                key = spec["key"]
                btn = Gtk.Button()
                btn.get_style_context().add_class("rs-nav-btn")
                row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
                il = Gtk.Label(label=spec.get("icon", "\U000f0493"))
                il.get_style_context().add_class("rs-nav-ico")
                tl = Gtk.Label(label=spec.get("nav_label", spec["title"]), xalign=0)
                row.pack_start(il, False, False, 0)
                row.pack_start(tl, True, True, 0)
                btn.add(row)
                row.show_all()
                btn.show_all()
                btn.set_no_show_all(True)
                btn.connect("clicked", lambda *_, k=key: self._switch_tab(k))
                self._nav_buttons[key] = btn
                cat_btns.append((key, spec, btn))
                nav_vbox.pack_start(btn, False, False, 0)
            self._nav_cat_widgets[cat_name] = (cat_lbl, cat_btns)

        sidebar.pack_start(nav_scroll, True, True, 0)

        # Sidebar footer actions
        foot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        restart_btn = Gtk.Button(label="\U000f0450  Reload Shell")
        restart_btn.get_style_context().add_class("rs-btn")
        restart_btn.connect("clicked", self._on_reload_shell)
        foot.pack_start(restart_btn, False, False, 0)

        dir_btn = Gtk.Button(label="\U000f024b  Config Folder")
        dir_btn.get_style_context().add_class("rs-btn")
        dir_btn.connect(
            "clicked",
            lambda *_: ronan_common.launch_detached(["xdg-open", ronan_common.CONFIG_DIR]),
        )
        foot.pack_start(dir_btn, False, False, 0)
        sidebar.pack_end(foot, False, False, 0)
        shell.pack_start(sidebar, False, False, 0)

        # Right Page Canvas
        content_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        content_wrap.get_style_context().add_class("rs-content-wrap")

        # Unified Page Header
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        h_left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.page_title = Gtk.Label(label="Wallpaper", xalign=0)
        self.page_title.get_style_context().add_class("rs-page-title")
        self.page_sub = Gtk.Label(label="", xalign=0)
        self.page_sub.get_style_context().add_class("rs-page-sub")
        h_left.pack_start(self.page_title, False, False, 0)
        h_left.pack_start(self.page_sub, False, False, 0)
        hdr.pack_start(h_left, True, True, 0)

        self.status_pill = Gtk.Label(label="")
        self.status_pill.get_style_context().add_class("rs-status-toast")
        self.status_pill.set_no_show_all(True)
        self.status_pill.set_valign(Gtk.Align.CENTER)
        hdr.pack_start(self.status_pill, False, False, 0)

        self.header_actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.header_actions.set_valign(Gtk.Align.CENTER)
        hdr.pack_start(self.header_actions, False, False, 0)

        cls_btn = Gtk.Button(label="\u2715")
        cls_btn.set_valign(Gtk.Align.CENTER)
        cls_btn.get_style_context().add_class("rs-close-btn")
        cls_btn.connect("clicked", lambda *_: self._on_close())
        hdr.pack_end(cls_btn, False, False, 0)
        content_wrap.pack_start(hdr, False, False, 0)

        content_wrap.pack_start(self.page_stack, True, True, 0)
        shell.pack_start(content_wrap, True, True, 0)

        # Centered Modal Overlay
        self.modal_dimmer = Gtk.EventBox()
        self.modal_dimmer.get_style_context().add_class("rs-dimmer")
        self.modal_dimmer.set_no_show_all(True)
        self.modal_holder = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.modal_holder.set_halign(Gtk.Align.CENTER)
        self.modal_holder.set_valign(Gtk.Align.CENTER)
        self.modal_dimmer.add(self.modal_holder)
        self.overlay.add_overlay(self.modal_dimmer)

        self.page_stack.show()
        nav_scroll.show_all()
        initial = self._requested_tab if self._requested_tab in self._pages else "wallpaper"
        self._switch_tab(initial)

    def _on_search_changed(self, entry):
        q = entry.get_text().strip().lower()
        for cat_lbl, cat_btns in self._nav_cat_widgets.values():
            any_vis = False
            for key, spec, btn in cat_btns:
                hay = " ".join([
                    key,
                    spec.get("title", ""),
                    spec.get("nav_label", ""),
                    spec.get("subtitle", ""),
                    " ".join(spec.get("keywords", ())),
                ]).lower()
                match = (not q) or (q in hay)
                if match:
                    btn.show()
                    any_vis = True
                else:
                    btn.hide()
            if any_vis:
                cat_lbl.show()
            else:
                cat_lbl.hide()

    def _on_search_activate(self, _entry):
        for _cat_lbl, cat_btns in self._nav_cat_widgets.values():
            for key, _spec, btn in cat_btns:
                if btn.get_visible():
                    self._switch_tab(key)
                    return

    def _switch_tab(self, key):
        if key not in self._pages:
            key = "wallpaper"
        if self._active_tab and self._active_tab in self._pages and self._active_tab != key:
            try:
                self._pages[self._active_tab]["controller"].on_leave()
            except Exception:
                pass

        self._active_tab = key
        for k, btn in self._nav_buttons.items():
            ctx = btn.get_style_context()
            if k == key:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

        spec = self._pages[key]
        w = spec["controller"].widget
        if not w.get_visible():
            w.set_no_show_all(False)
            w.show_all()
        self.page_stack.set_visible_child_name(key)

        for c in self.header_actions.get_children():
            self.header_actions.remove(c)

        self.page_title.set_text(spec["title"])
        self.page_sub.set_text(spec.get("subtitle", ""))

        ctrl = spec["controller"]
        try:
            ctrl.header_actions(self.header_actions)
        except Exception:
            pass
        try:
            ctrl.on_enter()
        except Exception:
            pass

        self.header_actions.show_all()

    # ---------- Shared Clean Row Helpers ----------
    @staticmethod
    def _wrap_page():
        sw = Gtk.ScrolledWindow()
        sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        vbox.set_margin_end(6)
        sw.add(vbox)
        return sw, vbox

    @staticmethod
    def _make_group(title_text=None):
        wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        if title_text:
            lbl = Gtk.Label(label=title_text, xalign=0)
            lbl.get_style_context().add_class("rs-group-title")
            wrap.pack_start(lbl, False, False, 0)
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.get_style_context().add_class("rs-group-card")
        wrap.pack_start(card, False, False, 0)
        return wrap, card

    @staticmethod
    def _add_row(card, title, control_widget, desc=None, last=False):
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.get_style_context().add_class("rs-row-last" if last else "rs-row")
        left = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        left.set_valign(Gtk.Align.CENTER)
        tl = Gtk.Label(label=title, xalign=0)
        tl.get_style_context().add_class("rs-row-title")
        left.pack_start(tl, False, False, 0)
        if desc:
            dl = Gtk.Label(label=desc, xalign=0)
            dl.get_style_context().add_class("rs-row-desc")
            dl.set_ellipsize(Pango.EllipsizeMode.END)
            left.pack_start(dl, False, False, 0)
        row.pack_start(left, True, True, 0)
        control_widget.set_valign(Gtk.Align.CENTER)
        row.pack_end(control_widget, False, False, 0)
        card.pack_start(row, False, False, 0)
        return row

    def _make_switch(self, active, on_change):
        sw = Gtk.Switch()
        sw.get_style_context().add_class("rs-switch")
        sw.set_active(bool(active))
        sw.connect("notify::active", lambda w, _ps: on_change(w.get_active()) if not self._updating else None)
        return sw

    def _make_segmented(self, options, current, on_select):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=2)
        box.get_style_context().add_class("rs-seg-wrap")
        btns = {}

        def select(val):
            for k, b in btns.items():
                ctx = b.get_style_context()
                if k == val:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")
            on_select(val)

        for val, lbl in options:
            b = Gtk.Button(label=lbl)
            b.get_style_context().add_class("rs-seg-btn")
            if val == current:
                b.get_style_context().add_class("active")
            b.connect("clicked", lambda *_, v=val: select(v))
            btns[val] = b
            box.pack_start(b, False, False, 0)
        return box

    def _make_slider(self, lo, hi, step, val, unit, on_change):
        wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        sc = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, lo, hi, step)
        sc.set_draw_value(False)
        sc.set_size_request(156, -1)
        sc.get_style_context().add_class("rs-scale")
        sc.set_value(val)
        readout = Gtk.Label(label=f"{int(round(val))}{unit}", xalign=1)
        readout.get_style_context().add_class("rs-val-readout")
        timer = {"id": None}

        def _commit(v):
            timer["id"] = None
            on_change(v)
            return False

        def _changed(s):
            v = s.get_value()
            readout.set_text(f"{int(round(v))}{unit}")
            if self._updating:
                return
            if timer["id"] is not None:
                GLib.source_remove(timer["id"])
            timer["id"] = GLib.timeout_add(140, _commit, v)

        sc.connect("value-changed", _changed)
        wrap.pack_start(sc, False, False, 0)
        wrap.pack_start(readout, False, False, 0)
        return wrap

    # ---------- Page 1: Wallpaper ----------
    def _build_wallpaper_page(self):
        sw, vbox = self._wrap_page()
        self.wp_flow = Gtk.FlowBox()
        self.wp_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        self.wp_flow.set_max_children_per_line(3)
        self.wp_flow.set_column_spacing(12)
        self.wp_flow.set_row_spacing(12)
        vbox.pack_start(self.wp_flow, False, False, 0)
        return sw

    def _load_wallpaper_grid_async(self):
        for c in self.wp_flow.get_children():
            self.wp_flow.remove(c)
        self._wp_cards.clear()
        current_wp = os.path.realpath(ronan_common.get_current_wallpaper() or "")
        paths = _list_wallpapers()

        for p in paths:
            card = Gtk.Button()
            card.get_style_context().add_class("rs-wp-card")
            if os.path.realpath(p) == current_wp:
                card.get_style_context().add_class("active")

            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            img = Gtk.Image()
            img.set_size_request(186, 106)
            lbl = Gtk.Label(label=os.path.basename(p), xalign=0)
            lbl.set_ellipsize(Pango.EllipsizeMode.END)
            lbl.set_max_width_chars(22)
            lbl.get_style_context().add_class("rs-wp-name")
            inner.pack_start(img, False, False, 0)
            inner.pack_start(lbl, False, False, 0)
            card.add(inner)
            card.connect("clicked", lambda *_, path=p: self._apply_wallpaper(path))
            self._wp_cards[p] = (card, img)
            self.wp_flow.add(card)
        self.wp_flow.show_all()

        def worker():
            with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
                futs = {pool.submit(_make_thumb_pixbuf, p, 186, 106): p for p in paths}
                for fut in concurrent.futures.as_completed(futs):
                    path = futs[fut]
                    pix = fut.result()
                    if pix is not None and self._alive:
                        GLib.idle_add(self._set_wp_thumb, path, pix)

        threading.Thread(target=worker, daemon=True).start()

    def _set_wp_thumb(self, path, pix):
        if not self._alive or self._active_tab != "wallpaper":
            return False
        pair = self._wp_cards.get(path)
        if pair:
            pair[1].set_from_pixbuf(pix)
        return False

    def _apply_wallpaper(self, path):
        for p, (card, _img) in self._wp_cards.items():
            ctx = card.get_style_context()
            if os.path.realpath(p) == os.path.realpath(path):
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        threading.Thread(target=lambda: ronan_common.apply_wallpaper(path), daemon=True).start()
        self._flash_status(f"Applied {os.path.basename(path)}")

    def _on_add_wp_folder(self, _btn):
        dlg = Gtk.FileChooserDialog(
            title="Choose Wallpaper Folder",
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dlg.add_buttons("_Cancel", Gtk.ResponseType.CANCEL, "_Add", Gtk.ResponseType.OK)
        if dlg.run() == Gtk.ResponseType.OK:
            folder = dlg.get_filename()
            if folder:
                ronan_common.add_wallpaper_dir(folder)
                self._load_wallpaper_grid_async()
                self._flash_status("Wallpaper folder added")
        dlg.destroy()

    # ---------- Page 1B: Themes ----------
    def _build_themes_page(self):
        sw, vbox = self._wrap_page()
        app = self.cfg["appearance"]
        active_id = app.get("theme", ronan_theme.get_active_theme_id())

        gallery_hdr = Gtk.Label(label="Theme Presets", xalign=0)
        gallery_hdr.get_style_context().add_class("rs-group-title")
        vbox.pack_start(gallery_hdr, False, False, 0)

        gallery = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self._theme_cards.clear()
        self._theme_thumbs.clear()
        thumb_paths = []

        for t in ronan_theme.list_themes():
            tid = t["id"]
            is_active = tid == active_id
            card = Gtk.Button()
            card.get_style_context().add_class("rs-theme-card")
            if is_active:
                card.get_style_context().add_class("active")

            row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)

            wp = t.get("wallpaper", "")
            if wp and os.path.isfile(wp):
                thumb_wrap = Gtk.Box()
                thumb_wrap.set_size_request(168, 96)
                thumb_wrap.get_style_context().add_class("rs-theme-thumb")
                img = Gtk.Image()
                img.set_size_request(168, 96)
                thumb_wrap.pack_start(img, True, True, 0)
                self._theme_thumbs[tid] = (wp, img)
                thumb_paths.append((tid, wp))
                row.pack_start(thumb_wrap, False, False, 0)
            else:
                fb = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                fb.set_size_request(168, 96)
                fb_prov = Gtk.CssProvider()
                fb_prov.load_from_data(
                    (
                        f"box {{ background: linear-gradient(135deg, {t['bg_deep']}, {t['bg_card_alt']}); "
                        f"border: 1px solid rgba(255, 255, 255, 0.10); border-radius: 9px; }}"
                    ).encode("utf-8")
                )
                fb.get_style_context().add_provider(fb_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
                ico = Gtk.Label(label="󰔎")
                ico_prov = Gtk.CssProvider()
                ico_prov.load_from_data(
                    f'label {{ color: {t["accent"]}; font-size: 28px; font-family: "JetBrainsMono Nerd Font", sans-serif; }}'.encode("utf-8")
                )
                ico.get_style_context().add_provider(ico_prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
                fb.pack_start(ico, True, True, 0)
                row.pack_start(fb, False, False, 0)

            mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
            mid.set_valign(Gtk.Align.CENTER)

            name_lbl = Gtk.Label(label=t["name"], xalign=0)
            name_lbl.get_style_context().add_class("rs-theme-name")
            mid.pack_start(name_lbl, False, False, 0)

            desc_lbl = Gtk.Label(label=t.get("description", ""), xalign=0)
            desc_lbl.get_style_context().add_class("rs-theme-desc")
            desc_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            mid.pack_start(desc_lbl, False, False, 0)

            dots = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            dots.set_margin_top(2)
            for hx in t.get("preview_colors", []):
                dot = Gtk.Box()
                dot.set_size_request(14, 14)
                dot.get_style_context().add_class("rs-theme-dot")
                dprov = Gtk.CssProvider()
                dprov.load_from_data(f"box {{ background-color: {hx}; }}".encode("utf-8"))
                dot.get_style_context().add_provider(dprov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
                dots.pack_start(dot, False, False, 0)
            mid.pack_start(dots, False, False, 0)

            wp_text = f"󰸉  {os.path.basename(wp)}" if (wp and os.path.isfile(wp)) else "󰸉  Keeps current wallpaper"
            wp_lbl = Gtk.Label(label=wp_text, xalign=0)
            wp_lbl.get_style_context().add_class("rs-theme-wp")
            wp_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            mid.pack_start(wp_lbl, False, False, 0)

            row.pack_start(mid, True, True, 0)

            badge = Gtk.Label(label="✓ Active" if is_active else "Apply")
            badge.set_valign(Gtk.Align.CENTER)
            badge.get_style_context().add_class("rs-theme-badge")
            row.pack_end(badge, False, False, 0)

            card.add(row)
            card.connect("clicked", lambda *_, theme_id=tid: self._apply_theme(theme_id))
            self._theme_cards[tid] = (card, badge)
            gallery.pack_start(card, False, False, 0)

        vbox.pack_start(gallery, False, False, 0)

        w2, c2 = self._make_group("Theme Behavior & Shortcuts")
        self.theme_sync_sw = self._make_switch(
            app.get("theme_sync_wallpaper", True),
            self._set_theme_sync_wallpaper,
        )
        self._add_row(
            c2,
            "Sync Wallpaper with Theme",
            self.theme_sync_sw,
            "Automatically switch desktop & lockscreen wallpaper when changing themes",
        )
        actions_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ws_btn = Gtk.Button(label="󰸉  Wallswitch Carousel")
        ws_btn.get_style_context().add_class("rs-btn")
        ws_btn.connect(
            "clicked",
            lambda *_: ronan_common.launch_detached([os.path.expanduser("~/.local/bin/wallswitch"), "carousel"]),
        )
        actions_box.pack_start(ws_btn, False, False, 0)
        next_btn = Gtk.Button(label="󰒭  Next Theme")
        next_btn.get_style_context().add_class("rs-btn")
        next_btn.connect("clicked", lambda *_: self._cycle_next_theme())
        actions_box.pack_start(next_btn, False, False, 0)
        self._add_row(
            c2,
            "Quick Switch Shortcuts",
            actions_box,
            "Mod+Shift+T opens Wallswitch Carousel · Mod+Alt+T opens this page",
            last=True,
        )
        vbox.pack_start(w2, False, False, 0)

        if thumb_paths:
            def load_thumbs():
                for tid, wp_path in thumb_paths:
                    pix = _make_thumb_pixbuf(wp_path, 168, 96)
                    if pix is not None and self._alive:
                        GLib.idle_add(self._set_theme_thumb, tid, pix)

            threading.Thread(target=load_thumbs, daemon=True).start()

        return sw

    def _set_theme_thumb(self, tid, pix):
        if not self._alive:
            return False
        pair = self._theme_thumbs.get(tid)
        if pair:
            pair[1].set_from_pixbuf(pix)
        return False

    def _refresh_theme_cards(self):
        cur = self.cfg.get("appearance", {}).get("theme", ronan_theme.get_active_theme_id())
        for tid, (card, badge) in self._theme_cards.items():
            ctx = card.get_style_context()
            if tid == cur:
                ctx.add_class("active")
                badge.set_text("✓ Active")
            else:
                ctx.remove_class("active")
                badge.set_text("Apply")
        if hasattr(self, "theme_sync_sw"):
            self._updating = True
            self.theme_sync_sw.set_active(bool(self.cfg.get("appearance", {}).get("theme_sync_wallpaper", True)))
            self._updating = False

    def _set_theme_sync_wallpaper(self, val):
        self.cfg["appearance"]["theme_sync_wallpaper"] = bool(val)
        self._save()
        self._flash_status("Wallpaper sync enabled" if val else "Wallpaper sync disabled")

    def _cycle_next_theme(self):
        themes = ronan_theme.list_themes()
        if not themes:
            return
        ids = [t["id"] for t in themes]
        cur = self.cfg.get("appearance", {}).get("theme", ronan_theme.get_active_theme_id())
        idx = ids.index(cur) if cur in ids else 0
        self._apply_theme(ids[(idx + 1) % len(ids)])

    def _apply_theme(self, theme_id):
        if self._applying_theme:
            return
        self._applying_theme = True
        target = ronan_theme.get_theme(theme_id)
        for tid, (card, badge) in self._theme_cards.items():
            ctx = card.get_style_context()
            if tid == theme_id:
                ctx.add_class("active")
                badge.set_text("Applying...")
            else:
                ctx.remove_class("active")
                badge.set_text("Apply")
        self._flash_status(f"Applying {target['name']}...")

        def worker():
            err = None
            applied = None
            try:
                applied = ronan_theme.apply_theme(theme_id, notify=False)
            except Exception as exc:
                err = str(exc)

            def done():
                self._applying_theme = False
                if not self._alive:
                    return False
                self.cfg = shell_config.load_settings()
                self._reload_theme_css()
                self._refresh_theme_cards()
                self._rebuild_accent_swatches()
                if err:
                    self._flash_status(f"Theme error: {err}")
                elif applied:
                    self._flash_status(f"Theme switched to {applied['name']}")
                return False

            GLib.idle_add(done)

        threading.Thread(target=worker, daemon=True).start()

    # ---------- Page 2: Bar Layout ----------
    def _build_bar_page(self):
        sw, vbox = self._wrap_page()
        bar = self.cfg["bar"]

        w1, c1 = self._make_group("Placement & Geometry")
        self._add_row(
            c1,
            "Enable System Bar",
            self._make_switch(bar["enabled"], lambda v: self._set_bar("enabled", v)),
            "Show Waybar on screen edge",
        )
        self._add_row(
            c1,
            "Edge Position",
            self._make_segmented(
                (("top", "Top"), ("bottom", "Bottom"), ("left", "Left"), ("right", "Right")),
                bar["position"],
                lambda v: self._set_bar("position", v),
            ),
            "Adapts horizontal or vertical layout automatically",
        )
        self._add_row(
            c1,
            "Bar Thickness",
            self._make_slider(28, 52, 1, bar["size"], "px", lambda v: self._set_bar("size", int(round(v)))),
            "Height on top/bottom or width on left/right",
            last=True,
        )
        vbox.pack_start(w1, False, False, 0)

        w2, c2 = self._make_group("Modules")
        mods = (
            ("show_workspaces", "Workspaces", "Niri workspace indicator strip"),
            ("show_clock", "Clock", "Center date & time readout"),
            ("show_sysmon", "System Telemetry", "CPU, GPU, RAM and thermal readout"),
            ("show_hermes", "Hermes Status", "Companion daemon status pill"),
            ("show_db_apps", "DB Apps", "Distrobox container switcher"),
            ("show_nix_apps", "NixApps", "NixOS systemd-nspawn launcher"),
            ("show_bsd_apps", "BSD Apps", "FreeBSD WSL2 VM hierarchical X11 app menu"),
            ("show_kali_apps", "Kali Apps", "Standalone Kali Linux pentest app menu pill"),
        )
        for idx, (key, ttl, desc) in enumerate(mods):
            self._add_row(
                c2,
                ttl,
                self._make_switch(bar[key], lambda v, k=key: self._set_bar(k, v)),
                desc,
                last=(idx == len(mods) - 1),
            )
        vbox.pack_start(w2, False, False, 0)
        return sw

    def _set_bar(self, key, val):
        self.cfg["bar"][key] = val
        self._save()
        shell_config.apply_bar_settings(self.cfg)
        shell_config.apply_dock_settings(self.cfg)
        shell_config.apply_widgets_settings(self.cfg)
        self._flash_status("Bar layout updated")

    # ---------- Page 3: Dock ----------
    def _build_dock_page(self):
        sw, vbox = self._wrap_page()
        dock = self.cfg["dock"]

        w1, c1 = self._make_group("Dock Behavior")
        self._add_row(
            c1,
            "Enable Floating Dock",
            self._make_switch(dock["enabled"], lambda v: self._set_dock("enabled", v)),
            "Reserves working area automatically",
        )
        self._add_row(
            c1,
            "Dock Edge",
            self._make_segmented(
                (("bottom", "Bottom"), ("left", "Left"), ("right", "Right")),
                dock["position"],
                lambda v: self._set_dock("position", v),
            ),
            "Switch between bottom shelf and vertical side rail",
        )
        self._add_row(
            c1,
            "Base Icon Size",
            self._make_slider(24, 42, 1, dock["icon_size"], "px", lambda v: self._set_dock("icon_size", int(round(v)))),
        )
        self._add_row(
            c1,
            "Hover Magnification",
            self._make_switch(dock["magnification"], lambda v: self._set_dock("magnification", v)),
            "Smooth wave zoom when hovering icons",
        )
        self._add_row(
            c1,
            "Zoom Peak Size",
            self._make_slider(32, 56, 1, dock["zoom_max"], "px", lambda v: self._set_dock("zoom_max", int(round(v)))),
        )
        self._add_row(
            c1,
            "Navigation Strip",
            self._make_switch(dock["show_nav_pill"], lambda v: self._set_dock("show_nav_pill", v)),
            "Back, Home, and Overview buttons at dock tail",
            last=True,
        )
        vbox.pack_start(w1, False, False, 0)

        w2, c2 = self._make_group("Pinned Applications")
        self.pins_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        c2.pack_start(self.pins_box, False, False, 0)
        vbox.pack_start(w2, False, False, 0)
        return sw

    def _set_dock(self, key, val):
        self.cfg["dock"][key] = val
        self._save()
        shell_config.apply_dock_settings(self.cfg)
        shell_config.apply_widgets_settings(self.cfg)
        self._flash_status("Dock updated")

    def _refresh_dock_pins(self):
        for c in self.pins_box.get_children():
            self.pins_box.remove(c)
        pins = ronan_common.load_pins()
        cat = ronan_common.AppCatalog()
        for idx, did in enumerate(pins):
            app = cat.resolve_desktop_id(did)
            name = (app.get_display_name() or app.get_name()) if app else did
            ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            up_b = Gtk.Button(label="↑")
            up_b.get_style_context().add_class("rs-btn")
            up_b.set_sensitive(idx > 0)
            up_b.connect("clicked", lambda *_, i=idx: self._move_pin(i, -1))
            dn_b = Gtk.Button(label="↓")
            dn_b.get_style_context().add_class("rs-btn")
            dn_b.set_sensitive(idx < len(pins) - 1)
            dn_b.connect("clicked", lambda *_, i=idx: self._move_pin(i, 1))
            rm_b = Gtk.Button(label="Unpin")
            rm_b.get_style_context().add_class("rs-btn")
            rm_b.get_style_context().add_class("danger")
            rm_b.connect("clicked", lambda *_, d=did: self._unpin_app(d))
            ctrl.pack_start(up_b, False, False, 0)
            ctrl.pack_start(dn_b, False, False, 0)
            ctrl.pack_start(rm_b, False, False, 0)
            self._add_row(self.pins_box, name, ctrl, did, last=(idx == len(pins) - 1))
        self.pins_box.show_all()

    def _move_pin(self, idx, delta):
        pins = ronan_common.load_pins()
        nxt = idx + delta
        if 0 <= nxt < len(pins):
            pins[idx], pins[nxt] = pins[nxt], pins[idx]
            ronan_common.save_pins(pins, notify_dock=True)
            self._refresh_dock_pins()

    def _unpin_app(self, did):
        pins = [p for p in ronan_common.load_pins() if p != did]
        ronan_common.save_pins(pins, notify_dock=True)
        self._refresh_dock_pins()

    # ---------- Page 4: Desktop Widgets ----------
    def _build_widgets_page(self):
        sw, vbox = self._wrap_page()
        w = self.cfg["widgets"]

        w0, c0 = self._make_group("Widget Layer")
        self._add_row(
            c0,
            "Enable Desktop Widgets",
            self._make_switch(w["enabled"], lambda v: self._set_widget("enabled", v)),
            "Transparent dashboard pinned directly above wallpaper",
        )
        self._add_row(
            c0,
            "Widget Style",
            self._make_segmented(
                (
                    ("default", "Theme Default"),
                    ("cloud-glass", "Cloud Glass"),
                ),
                w.get("style", "default"),
                self._set_widget_style,
            ),
            "Theme Default follows each theme's HUD style · Cloud Glass uses soft translucent cards",
        )
        self._add_row(
            c0,
            "Widget Opacity",
            self._make_slider(
                12,
                92,
                2,
                int(round(float(self.cfg["appearance"].get("widget_opacity", 0.44)) * 100)),
                "%",
                self._set_widget_opacity,
            ),
            "Card translucency for desktop widgets",
        )
        self._add_row(
            c0,
            "Widget Layout",
            self._make_segmented(
                (
                    ("compact", "Compact"),
                    ("balanced", "Balanced"),
                    ("full", "Full"),
                ),
                w.get("layout", "balanced"),
                self._set_widget_layout,
            ),
            "Compact hides extra cards · Full shows everything",
            last=True,
        )
        vbox.pack_start(w0, False, False, 0)

        w1, c1 = self._make_group("Left Column Cards")
        left_items = (
            ("show_clock", "Clock & Greeting", "Large clock, date, and kernel summary"),
            ("show_calendar", "Monthly Calendar", "Calendar grid with current-day highlight"),
            ("show_storage", "Storage & Network", "Disk bar, active Wi-Fi, and live RX/TX speeds"),
            ("show_containers", "Containers", "Running Distrobox & NixOS status badges"),
        )
        left_extra = (
            ("show_weather", "Weather", "Compact weather card from wttr.in cache"),
            ("show_holiday", "Upcoming Holiday", "Next Indonesian public holiday countdown"),
            ("show_notes", "Quick Notes", "Scratchpad text shown on the desktop"),
            ("show_todo", "Todo List", "Simple checklist shown on the desktop"),
        )
        left_all = left_items + left_extra
        for idx, (key, ttl, desc) in enumerate(left_all):
            self._add_row(
                c1,
                ttl,
                self._make_switch(w[key], lambda v, k=key: self._set_widget(k, v)),
                desc,
                last=(idx == len(left_all) - 1),
            )
        vbox.pack_start(w1, False, False, 0)

        # Notes & Todo editors
        w1b, c1b = self._make_group("Notes & Todo Content")
        notes_e = Gtk.Entry()
        notes_e.get_style_context().add_class("rs-entry")
        notes_e.set_placeholder_text("Write a quick note...")
        notes_e.set_text(w.get("notes", "") or "")
        notes_e.connect("changed", lambda e: self._set_widget_text("notes", e.get_text()))
        self._add_row(c1b, "Quick Note", notes_e, "Saved live to shell settings")
        todo_e = Gtk.Entry()
        todo_e.get_style_context().add_class("rs-entry")
        todo_e.set_placeholder_text("One item per line · prefix [x] for done")
        todo_e.set_text("\n".join(w.get("todos") or []))
        todo_e.connect("changed", lambda e: self._set_widget_todos(e.get_text()))
        self._add_row(c1b, "Todo Items", todo_e, "One item per line; [x] marks done", last=True)
        vbox.pack_start(w1b, False, False, 0)

        # Quick actions selection
        w1c, c1c = self._make_group("Quick Actions")
        self._act_checks = {}
        act_opts = (
            ("terminal", "Terminal"),
            ("screenshot", "Screenshot"),
            ("handheld", "Handheld"),
            ("dnd", "Do Not Disturb"),
            ("lock", "Lock"),
            ("suspend", "Suspend"),
            ("settings", "Settings"),
            ("theme", "Next Theme"),
            ("media", "Play/Pause"),
            ("wifi", "Wi-Fi"),
            ("quick", "Quick Settings"),
            ("center", "Center"),
        )
        cur_acts = w.get("actions") or ["terminal", "screenshot", "handheld", "dnd", "lock", "suspend"]
        act_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        for key, lbl in act_opts[:6]:
            chk = Gtk.CheckButton(label=lbl)
            chk.set_active(key in cur_acts)
            chk.connect("toggled", self._on_action_toggle, key)
            self._act_checks[key] = chk
            act_box.pack_start(chk, False, False, 0)
        self._add_row(c1c, "Visible Buttons", act_box, "Choose which quick actions appear", last=True)
        vbox.pack_start(w1c, False, False, 0)

        w2, c2 = self._make_group("Right Column & Media")
        right_items = (
            ("show_sysmon", "System Monitor", "CPU, GPU, RAM, Battery gauges and sparkline"),
            ("show_media", "Music Player", "Active MPRIS player card with cover art"),
            ("show_visualizer", "Audio Visualizer", "24-bar real-time Cava spectrum inside music card"),
            ("show_lyrics", "Synced Lyrics", "Time-synced LRC lyrics from lrclib.net"),
            ("show_processes", "Top Processes", "Live top CPU/MEM consumers"),
            ("show_actions", "Quick Actions", "Bottom desktop shortcut strip"),
        )
        for idx, (key, ttl, desc) in enumerate(right_items):
            self._add_row(
                c2,
                ttl,
                self._make_switch(w[key], lambda v, k=key: self._set_widget(k, v)),
                desc,
                last=(idx == len(right_items) - 1),
            )
        vbox.pack_start(w2, False, False, 0)
        return sw

    def _set_widget(self, key, val):
        self.cfg["widgets"][key] = val
        self._save()
        shell_config.apply_widgets_settings(self.cfg)
        self._flash_status("Widgets updated")

    def _set_widget_style(self, val):
        self.cfg["widgets"]["style"] = val
        self._save()
        if not ronan_common.send_daemon_cmd("reload-theme"):
            shell_config.apply_widgets_settings(self.cfg)
        self._flash_status("Widget style: Cloud Glass" if val == "cloud-glass" else "Widget style: Theme Default")

    def _set_widget_opacity(self, val):
        self.cfg["appearance"]["widget_opacity"] = round(val, 2)
        self._save()
        if not ronan_common.send_daemon_cmd("reload-theme"):
            shell_config.apply_widgets_settings(self.cfg)
        self._flash_status(f"Widget opacity: {int(round(val * 100))}%")

    def _set_widget_layout(self, val):
        self.cfg["widgets"]["layout"] = val
        self._save()
        shell_config.apply_widgets_settings(self.cfg)
        self._flash_status(f"Widget layout: {val.title()}")

    def _set_widget_text(self, key, val):
        self.cfg["widgets"][key] = val
        self._save()
        shell_config.apply_widgets_settings(self.cfg)

    def _set_widget_todos(self, raw):
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        self.cfg["widgets"]["todos"] = lines
        self._save()
        shell_config.apply_widgets_settings(self.cfg)

    def _on_action_toggle(self, chk, key):
        if getattr(self, "_updating", False):
            return
        acts = list(self.cfg["widgets"].get("actions") or [])
        if chk.get_active() and key not in acts:
            acts.append(key)
        elif not chk.get_active() and key in acts:
            acts.remove(key)
        self.cfg["widgets"]["actions"] = acts
        self._save()
        shell_config.apply_widgets_settings(self.cfg)

    # ---------- Page 5: Appearance ----------
    def _build_appearance_page(self):
        sw, vbox = self._wrap_page()
        app = self.cfg["appearance"]

        w1, c1 = self._make_group("Color & Surface")
        self.swatch_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._rebuild_accent_swatches()

        self._add_row(c1, "Accent Token", self.swatch_box, "Primary highlight color for bar and active indicators")
        self._add_row(
            c1,
            "Bar Opacity",
            self._make_slider(
                40,
                98,
                2,
                int(round(app["bar_opacity"] * 100)),
                "%",
                lambda v: self._set_bar_opacity(v / 100.0),
            ),
            "Background alpha behind the frosted Waybar surface",
            last=True,
        )
        vbox.pack_start(w1, False, False, 0)

        w2, c2 = self._make_group("Related Tools")
        fp_btn = Gtk.Button(label="Open Fly-Pie Settings")
        fp_btn.get_style_context().add_class("rs-btn")
        fp_btn.connect(
            "clicked",
            lambda *_: ronan_common.launch_detached(
                ["/usr/bin/python3", os.path.expanduser("~/.config/ronan-shell/scripts/fly-pie-settings.py")]
            ),
        )
        self._add_row(c2, "Radial Fly-Pie", fp_btn, "Configure categories and apps for Mod+P")

        rst_btn = Gtk.Button(label="Restore Defaults")
        rst_btn.get_style_context().add_class("rs-btn")
        rst_btn.get_style_context().add_class("danger")
        rst_btn.connect("clicked", self._reset_all_defaults)
        self._add_row(c2, "Reset Shell Settings", rst_btn, "Restore bar, dock, widgets, and accent defaults", last=True)
        vbox.pack_start(w2, False, False, 0)
        return sw

    def _rebuild_accent_swatches(self):
        if not hasattr(self, "swatch_box"):
            return
        for child in self.swatch_box.get_children():
            self.swatch_box.remove(child)
        app = self.cfg["appearance"]
        presets = ronan_theme.get_accent_presets(app.get("theme"))
        swatch_btns = {}

        def select_accent(name, hx):
            for k, b in swatch_btns.items():
                ctx = b.get_style_context()
                if k == hx:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")
            self.cfg["appearance"]["accent"] = hx
            self.cfg["appearance"]["accent_name"] = name
            self._save()
            ronan_theme.reload_shell_daemons(self.cfg)
            self._reload_theme_css()
            self._flash_status(f"Accent set to {name}")

        for name, hx in presets:
            b = Gtk.Button()
            b.set_tooltip_text(name)
            b.get_style_context().add_class("rs-swatch")
            if hx.lower() == app.get("accent", "").lower():
                b.get_style_context().add_class("active")
            prov = Gtk.CssProvider()
            prov.load_from_data(f"button {{ background-color: {hx}; }}".encode())
            b.get_style_context().add_provider(prov, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
            b.connect("clicked", lambda *_, n=name, h=hx: select_accent(n, h))
            swatch_btns[hx] = b
            self.swatch_box.pack_start(b, False, False, 0)
        self.swatch_box.show_all()

    def _set_bar_opacity(self, val):
        self.cfg["appearance"]["bar_opacity"] = round(val, 2)
        self._save()
        shell_config.apply_bar_settings(self.cfg)
        self._flash_status("Bar opacity updated")

    def _reset_all_defaults(self, _btn):
        import copy
        self.cfg = copy.deepcopy(shell_config.DEFAULT_SETTINGS)
        self._save()
        ronan_theme.apply_theme(self.cfg["appearance"]["theme"], notify=False)
        self.cfg = shell_config.load_settings()
        shell_config.apply_all(self.cfg)
        self._reload_theme_css()
        self._refresh_theme_cards()
        self._rebuild_accent_swatches()
        self._flash_status("Restored default settings")

    # ---------- Page 6: Power & Performance ----------
    def _build_power_page(self):
        sw, vbox = self._wrap_page()
        pwr_cfg = self.cfg.get("power", {})
        pwr_st = shell_config.get_power_status()
        tdp_cfg = self.cfg.get("tdp", {})
        st = shell_config.get_tdp_status()
        interval = max(2, min(30, int(tdp_cfg.get("interval", 5) or 5)))

        w0, c0 = self._make_group("System Power Profile & Telemetry")

        srv_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._pwr_srv_lbl = Gtk.Label(
            label="Active" if pwr_st["service_running"] else "Not Installed",
            xalign=1,
        )
        self._pwr_srv_lbl.get_style_context().add_class("rs-val-readout")
        self._pwr_install_btn = Gtk.Button(
            label="Reinstall Service" if pwr_st["service_running"] else "Install / Start Service"
        )
        self._pwr_install_btn.get_style_context().add_class("rs-btn")
        self._pwr_install_btn.get_style_context().add_class("primary")
        self._pwr_install_btn.connect("clicked", self._on_install_power_service)
        srv_box.pack_start(self._pwr_srv_lbl, False, False, 0)
        srv_box.pack_start(self._pwr_install_btn, False, False, 0)
        self._add_row(
            c0,
            "Hardware Power Daemon (ronan-power.service)",
            srv_box,
            "Restores native Balanced defaults and applies optional 15W limit once (no polling)",
        )

        self._pwr_mode_lbl = Gtk.Label(label="--", xalign=1)
        self._pwr_mode_lbl.get_style_context().add_class("rs-val-readout")
        self._add_row(c0, "Active Mode", self._pwr_mode_lbl, "System Default (Balanced) or 15W Thermal Limit")

        self._pwr_gpu_lbl = Gtk.Label(label="--", xalign=1)
        self._pwr_gpu_lbl.get_style_context().add_class("rs-val-readout")
        self._add_row(c0, "iGPU Clock & DPM", self._pwr_gpu_lbl, "Live AMDGPU SCLK & performance level")

        self._pwr_cpu_lbl = Gtk.Label(label="--", xalign=1)
        self._pwr_cpu_lbl.get_style_context().add_class("rs-val-readout")
        self._add_row(
            c0,
            "CPU Frequency Bounds",
            self._pwr_cpu_lbl,
            "Live scaling min / current / max MHz",
            last=True,
        )
        vbox.pack_start(w0, False, False, 0)

        w1, c1 = self._make_group("Ryzen 15W TDP Limit")
        self._tdp_switch = self._make_switch(st["running"], self._on_toggle_tdp)
        self._add_row(
            c1,
            "Enforce 15W TDP Limit (limit15)",
            self._tdp_switch,
            "Applies limit15 (STAPM 15W · Fast 20W · Slow 15W) once on enable/boot/resume (no 5s polling)",
        )
        self._tdp_status_lbl = Gtk.Label(label="Inactive", xalign=1)
        self._tdp_status_lbl.get_style_context().add_class("rs-row-desc")
        self._add_row(
            c1,
            "Status",
            self._tdp_status_lbl,
            "Authenticates once via polkit when enabled; toggling off stops without a prompt",
            last=True,
        )
        vbox.pack_start(w1, False, False, 0)

        w2, c2 = self._make_group("Target Profile")
        cmd_lbl = Gtk.Label(label="/usr/local/bin/limit15", xalign=1)
        cmd_lbl.get_style_context().add_class("rs-row-desc")
        self._add_row(c2, "Command", cmd_lbl, "Runs directly with root privileges without shell interpolation")

        lim_lbl = Gtk.Label(label="STAPM 15W · Fast 20W · Slow 15W", xalign=1)
        lim_lbl.get_style_context().add_class("rs-val-readout")
        self._add_row(c2, "Power Limits", lim_lbl, "15000 mW STAPM / 20000 mW Fast / 15000 mW Slow")

        self._tdp_temp_lbl = Gtk.Label(label=self._read_cpu_temp(), xalign=1)
        self._tdp_temp_lbl.get_style_context().add_class("rs-val-readout")
        self._add_row(
            c2,
            "CPU Temperature",
            self._tdp_temp_lbl,
            "Live hwmon package sensor reading",
            last=True,
        )
        vbox.pack_start(w2, False, False, 0)
        return sw

    @staticmethod
    def _read_cpu_temp():
        temps = {}
        for base in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
            try:
                with open(os.path.join(base, "name"), "r", encoding="utf-8") as fh:
                    name = fh.read().strip()
                with open(os.path.join(base, "temp1_input"), "r", encoding="utf-8") as fh:
                    temps[name] = int(fh.read().strip()) / 1000.0
            except (OSError, ValueError):
                pass
        val = temps.get("k10temp")
        if val is None:
            val = temps.get("coretemp")
        if val is None:
            val = temps.get("acpitz")
        return f"{val:.0f}°C" if val is not None else "--°C"

    def _set_auth_passthrough(self, active):
        if active:
            if GtkLayerShell.is_supported():
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.NONE)
            if self._backdrop is not None:
                self._backdrop.hide()
            self.hide()
        else:
            if not self._alive:
                return
            if self._backdrop is not None:
                self._backdrop.show()
            self.show()
            if GtkLayerShell.is_supported():
                GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

    def _revert_tdp_switch(self, msg):
        self._updating = True
        self._tdp_switch.set_active(False)
        self._updating = False
        self.cfg.setdefault("tdp", {})["enabled"] = False
        self._save()
        self._refresh_power_status()
        self._flash_status(msg)

    def _on_install_power_service(self, *_args):
        if self._pwr_auth_id is not None:
            GLib.source_remove(self._pwr_auth_id)
            self._pwr_auth_id = None
        proc = shell_config.install_power_service()
        if proc is None:
            self._flash_status("pkexec or installer script unavailable")
            return
        self._set_auth_passthrough(True)
        self._pwr_srv_lbl.set_text("Waiting for auth...")
        ticks = {"n": 0}

        def _watch():
            if not self._alive:
                self._pwr_auth_id = None
                return False
            ticks["n"] += 1
            rc = proc.poll()
            pwr_st = shell_config.get_power_status()
            if rc is not None:
                self._pwr_auth_id = None
                self._set_auth_passthrough(False)
                self._refresh_power_status()
                self._flash_status(
                    "ronan-power.service active"
                    if (rc == 0 or pwr_st["service_running"])
                    else "Service install cancelled or failed"
                )
                return False
            if pwr_st["service_running"] or ticks["n"] >= 240:
                self._pwr_auth_id = None
                self._set_auth_passthrough(False)
                self._refresh_power_status()
                self._flash_status(
                    "ronan-power.service active"
                    if pwr_st["service_running"]
                    else "Authentication timed out"
                )
                return False
            return True

        self._pwr_auth_id = GLib.timeout_add(250, _watch)

    def _on_toggle_tdp(self, enabled):
        if self._tdp_auth_id is not None:
            GLib.source_remove(self._tdp_auth_id)
            self._tdp_auth_id = None
        if self._pwr_auth_id is not None:
            GLib.source_remove(self._pwr_auth_id)
            self._pwr_auth_id = None

        if enabled:
            proc, already = shell_config.start_tdp_daemon(self.cfg)
            self.cfg = shell_config.load_settings()
            if already:
                self._refresh_power_status()
                self._flash_status("15W TDP limit active")
                return
            if proc is None:
                self._revert_tdp_switch("pkexec not available")
                return

            self._set_auth_passthrough(True)
            self._tdp_status_lbl.set_text("Waiting for authentication...")
            ticks = {"n": 0}

            def _watch_auth():
                if not self._alive:
                    self._tdp_auth_id = None
                    return False
                ticks["n"] += 1
                st = shell_config.get_tdp_status()
                if st["running"]:
                    self._tdp_auth_id = None
                    self._set_auth_passthrough(False)
                    self._refresh_power_status()
                    self._flash_status("15W TDP limit active")
                    return False
                if proc.poll() is not None:
                    self._tdp_auth_id = None
                    self._set_auth_passthrough(False)
                    self._revert_tdp_switch("Authentication cancelled")
                    return False
                if ticks["n"] >= 240:
                    self._tdp_auth_id = None
                    self._set_auth_passthrough(False)
                    self._revert_tdp_switch("Authentication timed out")
                    return False
                return True

            self._tdp_auth_id = GLib.timeout_add(250, _watch_auth)
        else:
            self._set_auth_passthrough(False)
            shell_config.stop_tdp_daemon(self.cfg)
            self.cfg = shell_config.load_settings()
            self._tdp_status_lbl.set_text("Stopping...")
            GLib.timeout_add(700, lambda: (self._refresh_power_status() if self._alive else None) and False)
            self._flash_status("15W TDP limit disabled")

    def _on_tdp_interval(self, val):
        self.cfg.setdefault("tdp", {})["interval"] = max(2, min(30, int(round(val))))
        self._save()
        self._refresh_power_status()
        self._flash_status("TDP repeat interval updated")

    def _poll_power_status(self):
        if not self._alive or self._active_tab != "power":
            self._tdp_poll_id = None
            return False
        self._refresh_power_status()
        return True

    def _refresh_power_status(self):
        if not self._alive:
            return
        pwr_st = shell_config.get_power_status()
        if self._pwr_auth_id is None:
            if pwr_st["service_running"]:
                self._pwr_srv_lbl.set_text(f"Active ({pwr_st['apply_count']}x)")
                self._pwr_install_btn.set_label("Reinstall Service")
            else:
                self._pwr_srv_lbl.set_text("Not Installed")
                self._pwr_install_btn.set_label("Install / Start Service")
        mode_txt = "System Default (Balanced)"
        if pwr_st["tdp_label"]:
            mode_txt = pwr_st["tdp_label"]
        self._pwr_mode_lbl.set_text(mode_txt)
        gpu_txt = f"{pwr_st['gpu_sclk'] or '--'} ({pwr_st['gpu_level'] or '--'})"
        self._pwr_gpu_lbl.set_text(gpu_txt)
        self._pwr_cpu_lbl.set_text(
            f"min {pwr_st['cpu_min_mhz']} · cur {pwr_st['cpu_cur_mhz']} · max {pwr_st['cpu_max_mhz']} MHz ({pwr_st['governor'] or '--'})"
        )

        self._tdp_temp_lbl.set_text(self._read_cpu_temp())
        st = shell_config.get_tdp_status()
        if self._tdp_auth_id is None and self._tdp_switch.get_active() != st["running"]:
            self._updating = True
            self._tdp_switch.set_active(st["running"])
            self._updating = False

        if self._tdp_auth_id is not None:
            self._tdp_status_lbl.set_text("Waiting for authentication...")
        elif st["running"]:
            if st["last_ok"]:
                age_s = ""
                if st["last_applied_ts"] > 0:
                    diff = max(0, int(time.time() - st["last_applied_ts"]))
                    age_s = " · just now" if diff <= 1 else f" · {diff}s ago"
                mode_part = "PPT guard" if st["interval"] == 0 else f"every {st['interval']}s"
                self._tdp_status_lbl.set_text(
                    f"Active · {st['apply_count']}x · {mode_part}{age_s}"
                )
            else:
                self._tdp_status_lbl.set_text(f"Active · error: {st['last_error'] or 'failed'}")
        else:
            self._tdp_status_lbl.set_text("Inactive")

    # ---------- Page 7: Community Plugins ----------
    def _build_plugins_page(self):
        sw, vbox = self._wrap_page()
        self.plugins_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        vbox.pack_start(self.plugins_box, False, False, 0)
        return sw

    def _refresh_plugins_list(self):
        for c in self.plugins_box.get_children():
            self.plugins_box.remove(c)
        plugins = plugin_manager.list_plugins()
        if not plugins:
            empty = Gtk.Label(label="No plugins installed. Click '+ Install Plugin' or '+ New Plugin'.", xalign=0.5)
            empty.get_style_context().add_class("rs-page-sub")
            empty.set_margin_top(40)
            self.plugins_box.pack_start(empty, False, False, 0)
            self.plugins_box.show_all()
            return

        for p in plugins:
            card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
            card.get_style_context().add_class("rs-plugin-card")

            ico = Gtk.Label(label=p["icon"])
            ico.set_size_request(32, 32)
            ico.get_style_context().add_class("rs-page-title")
            card.pack_start(ico, False, False, 0)

            meta = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            nl = Gtk.Label(label=p["name"], xalign=0)
            nl.get_style_context().add_class("rs-row-title")
            top.pack_start(nl, False, False, 0)

            type_tag = Gtk.Label(label=p["type"])
            type_tag.get_style_context().add_class("rs-tag")
            top.pack_start(type_tag, False, False, 0)

            ver_lbl = Gtk.Label(label=f"v{p['version']} · {p['author']}")
            ver_lbl.get_style_context().add_class("rs-row-desc")
            top.pack_start(ver_lbl, False, False, 0)
            meta.pack_start(top, False, False, 0)

            desc_lbl = Gtk.Label(label=p["description"] or p["dir"], xalign=0)
            desc_lbl.get_style_context().add_class("rs-row-desc")
            desc_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            meta.pack_start(desc_lbl, False, False, 0)
            card.pack_start(meta, True, True, 0)

            ctrls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
            ctrls.set_valign(Gtk.Align.CENTER)
            if p["type"] == "launcher":
                run_b = Gtk.Button(label="Run")
                run_b.get_style_context().add_class("rs-btn")
                run_b.connect("clicked", lambda *_, pid=p["id"]: self._run_plugin(pid))
                ctrls.pack_start(run_b, False, False, 0)
            else:
                sw = self._make_switch(p["enabled"], lambda v, pid=p["id"]: self._toggle_plugin(pid, v))
                sw.set_valign(Gtk.Align.CENTER)
                ctrls.pack_start(sw, False, False, 0)

            ed_b = Gtk.Button(label="󰉋")
            ed_b.set_tooltip_text("Open plugin folder")
            ed_b.get_style_context().add_class("rs-btn")
            ed_b.connect("clicked", lambda *_, d=p["dir"]: ronan_common.launch_detached(["xdg-open", d]))
            ctrls.pack_start(ed_b, False, False, 0)

            rm_b = Gtk.Button(label="✕")
            rm_b.set_tooltip_text("Uninstall plugin")
            rm_b.get_style_context().add_class("rs-btn")
            rm_b.get_style_context().add_class("danger")
            rm_b.connect("clicked", lambda *_, pid=p["id"]: self._remove_plugin(pid))
            ctrls.pack_start(rm_b, False, False, 0)

            card.pack_end(ctrls, False, False, 0)
            self.plugins_box.pack_start(card, False, False, 0)
        self.plugins_box.show_all()

    def _toggle_plugin(self, pid, enabled):
        plugin_manager.set_plugin_enabled(pid, enabled)
        self._flash_status(f"{pid} {'enabled' if enabled else 'disabled'}")

    def _run_plugin(self, pid):
        plugin_manager.run_plugin(pid)

    def _remove_plugin(self, pid):
        plugin_manager.remove_plugin(pid)
        self._refresh_plugins_list()
        self._flash_status(f"Removed {pid}")

    def _show_modal(self, card):
        for c in self.modal_holder.get_children():
            self.modal_holder.remove(c)
        self.modal_holder.pack_start(card, False, False, 0)
        self.modal_holder.show_all()
        self.modal_dimmer.show()

    def _open_install_modal(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.set_size_request(480, -1)
        card.get_style_context().add_class("rs-modal")

        ttl = Gtk.Label(label="Install Community Plugin", xalign=0)
        ttl.get_style_context().add_class("rs-page-title")
        card.pack_start(ttl, False, False, 0)

        hint = Gtk.Label(
            label="Paste a Git repository URL, local folder, .zip/.tar.gz archive, or standalone script.",
            xalign=0,
        )
        hint.set_line_wrap(True)
        hint.get_style_context().add_class("rs-page-sub")
        card.pack_start(hint, False, False, 0)

        src_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        entry = Gtk.Entry()
        entry.get_style_context().add_class("rs-entry")
        entry.set_placeholder_text("https://github.com/user/ronan-plugin.git or /path/to/plugin")
        browse = Gtk.Button(label="Browse")
        browse.get_style_context().add_class("rs-btn")
        src_row.pack_start(entry, True, True, 0)
        src_row.pack_end(browse, False, False, 0)
        card.pack_start(src_row, False, False, 0)

        err_lbl = Gtk.Label(label="", xalign=0)
        err_lbl.get_style_context().add_class("rs-row-desc")
        card.pack_start(err_lbl, False, False, 0)

        def on_browse(_btn):
            dlg = Gtk.FileChooserDialog(
                title="Select Plugin Folder or Archive",
                parent=self,
                action=Gtk.FileChooserAction.OPEN,
            )
            dlg.add_buttons("_Cancel", Gtk.ResponseType.CANCEL, "_Select", Gtk.ResponseType.OK)
            if dlg.run() == Gtk.ResponseType.OK and dlg.get_filename():
                entry.set_text(dlg.get_filename())
            dlg.destroy()

        browse.connect("clicked", on_browse)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = Gtk.Button(label="Cancel")
        cancel.get_style_context().add_class("rs-btn")
        cancel.connect("clicked", lambda *_: self.modal_dimmer.hide())
        inst = Gtk.Button(label="Install")
        inst.get_style_context().add_class("rs-btn")
        inst.get_style_context().add_class("primary")

        def do_install(*_):
            src = entry.get_text().strip()
            if not src:
                return
            inst.set_sensitive(False)
            inst.set_label("Installing...")

            def worker():
                try:
                    pid, pname = plugin_manager.install_plugin(src)
                    GLib.idle_add(done_ok, pname)
                except Exception as ex:
                    GLib.idle_add(done_err, str(ex))

            def done_ok(pname):
                self.modal_dimmer.hide()
                self._refresh_plugins_list()
                self._flash_status(f"Installed {pname}")
                return False

            def done_err(msg):
                inst.set_sensitive(True)
                inst.set_label("Install")
                err_col = ronan_theme.get_theme()["red"]
                err_lbl.set_markup(f"<span foreground='{err_col}'>{GLib.markup_escape_text(msg)}</span>")
                return False

            threading.Thread(target=worker, daemon=True).start()

        inst.connect("clicked", do_install)
        entry.connect("activate", do_install)
        btns.pack_end(inst, False, False, 0)
        btns.pack_end(cancel, False, False, 0)
        card.pack_start(btns, False, False, 0)

        self._show_modal(card)
        GLib.idle_add(entry.grab_focus)

    def _open_scaffold_modal(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        card.set_size_request(440, -1)
        card.get_style_context().add_class("rs-modal")

        ttl = Gtk.Label(label="Create Plugin Template", xalign=0)
        ttl.get_style_context().add_class("rs-page-title")
        card.pack_start(ttl, False, False, 0)

        name_e = Gtk.Entry()
        name_e.get_style_context().add_class("rs-entry")
        name_e.set_placeholder_text("Plugin name (e.g. Crypto Ticker)")
        card.pack_start(name_e, False, False, 0)

        desc_e = Gtk.Entry()
        desc_e.get_style_context().add_class("rs-entry")
        desc_e.set_placeholder_text("Short description")
        card.pack_start(desc_e, False, False, 0)

        chosen = {"type": "bar-module"}
        seg = self._make_segmented(
            (
                ("bar-module", "Bar Module"),
                ("background-service", "Service"),
                ("widget", "Widget"),
                ("launcher", "Launcher"),
            ),
            "bar-module",
            lambda v: chosen.__setitem__("type", v),
        )
        card.pack_start(seg, False, False, 0)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        cancel = Gtk.Button(label="Cancel")
        cancel.get_style_context().add_class("rs-btn")
        cancel.connect("clicked", lambda *_: self.modal_dimmer.hide())
        create_b = Gtk.Button(label="Create")
        create_b.get_style_context().add_class("rs-btn")
        create_b.get_style_context().add_class("primary")

        def on_create(*_):
            nm = name_e.get_text().strip()
            if not nm:
                return
            try:
                pid, dest = plugin_manager.scaffold_plugin(nm, chosen["type"], desc_e.get_text())
                self.modal_dimmer.hide()
                self._refresh_plugins_list()
                self._flash_status(f"Created plugins/{pid}")
            except Exception as ex:
                self._flash_status(str(ex))

        create_b.connect("clicked", on_create)
        btns.pack_end(create_b, False, False, 0)
        btns.pack_end(cancel, False, False, 0)
        card.pack_start(btns, False, False, 0)

        self._show_modal(card)
        GLib.idle_add(name_e.grab_focus)

    def _on_reload_shell(self, _btn):
        shell_config.apply_all(self.cfg)
        if not ronan_common.send_daemon_cmd("reload-theme"):
            for pidf in ("notify.pid", "osd.pid", "edge-drawer.pid"):
                ronan_theme._signal_pid_file(pidf, signal.SIGUSR2)
        ronan_theme._signal_pid_file("fly-pie.pid", signal.SIGUSR2)
        self._reload_theme_css()
        self._flash_status("Shell components reloaded")


def main():
    import argparse

    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--tab", default="wallpaper")
    args, _unknown = parser.parse_known_args()

    lock = ronan_common.acquire_popup_lock("ronan-settings")
    if lock is None:
        return 0

    provider = ronan_common.load_themed_css(CSS)

    closed = {"done": False}
    windows = {}

    def destroy_all():
        for win in windows.values():
            try:
                win.destroy()
            except Exception:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    def close_all():
        if closed["done"]:
            return
        closed["done"] = True
        if "win" in windows:
            ronan_common.animate_popup_close(
                windows["win"], windows["win"].anim_widget, destroy_all, 110
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    win = RonanSettingsApp(close_all, initial_tab=args.tab, css_provider=provider, backdrop=backdrop)
    windows["backdrop"] = backdrop
    windows["win"] = win
    win.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(win, win.anim_widget, 130)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
