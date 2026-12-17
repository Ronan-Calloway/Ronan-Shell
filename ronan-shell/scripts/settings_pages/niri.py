#!/usr/bin/python3
"""Modular Settings Page: Niri Compositor layout, rounded corners & per-layer blur rules."""
import os
import re
import subprocess

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk

from . import ui_helpers

NIRI_CONFIG = os.path.expanduser("~/.config/niri/config.kdl")

LAYER_SPECS = (
    ("^waybar$", "Top System Bar (Waybar)"),
    ("^ronan-widget-", "Desktop Widgets"),
    ("^ronan-dock$", "Floating App Dock"),
    ("^ronan-notifications$", "Notification Popups"),
    ("^ronan-launcher$", "Standard App Launcher"),
    ("^ronan-cyber-launcher$", "Cyber Launcher"),
    ("^ronan-quick-settings$", "Quick Settings Panel"),
)


def _read_niri():
    with open(NIRI_CONFIG, "r", encoding="utf-8") as fh:
        return fh.read()


def _safe_write_niri(new_text):
    """Write Niri config atomically with validate rollback guard."""
    orig = _read_niri()
    with open(NIRI_CONFIG, "w", encoding="utf-8") as fh:
        fh.write(new_text)
    val = subprocess.run(["niri", "validate"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if val.returncode != 0:
        with open(NIRI_CONFIG, "w", encoding="utf-8") as fh:
            fh.write(orig)
        return False, (val.stderr or val.stdout or "Validation failed").strip()
    subprocess.run(["niri", "msg", "action", "load-config-file"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True, "ok"


def _find_layer_block_bounds(text, namespace):
    """Return (start_idx, end_idx, block_str) for matching layer-rule block."""
    pat = re.compile(r'layer-rule\s*\{')
    for m in pat.finditer(text):
        start = m.start()
        depth = 0
        idx = m.end() - 1
        while idx < len(text):
            ch = text[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    block = text[start : idx + 1]
                    if f'namespace="{namespace}"' in block:
                        return start, idx + 1, block
                    break
            idx += 1
    return None


def _get_layer_blur(text, namespace):
    found = _find_layer_block_bounds(text, namespace)
    if not found:
        return None
    m = re.search(r"\bblur\s+(true|false)\b", found[2])
    return (m.group(1) == "true") if m else None


def _set_layer_blur(namespace, enabled):
    text = _read_niri()
    found = _find_layer_block_bounds(text, namespace)
    if not found:
        return False, f"layer-rule {namespace} not found"
    start, end, block = found
    val = "true" if enabled else "false"
    if re.search(r"\bblur\s+(true|false)\b", block):
        new_block = re.sub(r"(\bblur\s+)(true|false)\b", rf"\g<1>{val}", block, count=1)
    elif "background-effect" in block:
        new_block = re.sub(r"(background-effect\s*\{\s*)", rf"\g<1>\n        blur {val}", block, count=1)
    else:
        return False, "No background-effect block"
    return _safe_write_niri(text[:start] + new_block + text[end:])


def _get_gaps(text):
    m = re.search(r"layout\s*\{[^}]*?\bgaps\s+(\d+)", text, re.DOTALL)
    return int(m.group(1)) if m else 10


def _set_gaps(gaps_px):
    text = _read_niri()
    new_text = re.sub(r"(layout\s*\{[^}]*?\bgaps\s+)\d+", rf"\g<1>{int(gaps_px)}", text, count=1, flags=re.DOTALL)
    return _safe_write_niri(new_text)


def _get_corner_radius(text):
    m = re.search(r"window-rule\s*\{\s*geometry-corner-radius\s+(\d+)", text)
    return int(m.group(1)) if m else 6


def _set_corner_radius(rad_px):
    text = _read_niri()
    new_text = re.sub(
        r"(window-rule\s*\{\s*geometry-corner-radius\s+)\d+",
        rf"\g<1>{int(rad_px)}",
        text,
        count=1,
    )
    return _safe_write_niri(new_text)


class NiriPage:
    def __init__(self, app):
        self.app = app
        self._switches = {}
        self.status_badge = None
        self.widget = self._build()

    def _build(self):
        sw, vbox = ui_helpers.wrap_page()
        txt = _read_niri() if os.path.isfile(NIRI_CONFIG) else ""

        g1, c1 = ui_helpers.make_group("Layout & Window Geometry")
        self.status_badge = ui_helpers.make_badge("Validated", "ok")
        ui_helpers.add_row(c1, "Config Integrity", self.status_badge, "Auto-validated with rollback before every write")
        ui_helpers.add_row(
            c1,
            "Window Gaps",
            ui_helpers.make_slider(self.app, 0, 24, 2, _get_gaps(txt), "px", self._on_gaps),
            "Spacing between tiled windows in Niri",
        )
        ui_helpers.add_row(
            c1,
            "Window Corner Radius",
            ui_helpers.make_slider(self.app, 0, 24, 2, _get_corner_radius(txt), "px", self._on_radius),
            "Global rounded corners on tiled/floating windows",
            last=True,
        )
        vbox.pack_start(g1, False, False, 0)

        g2, c2 = ui_helpers.make_group("Layer Backdrop Blur Rules")
        for idx, (ns, label) in enumerate(LAYER_SPECS):
            cur = _get_layer_blur(txt, ns)
            if cur is None:
                continue
            ctrl = ui_helpers.make_switch(self.app, cur, lambda active, namespace=ns: self._on_blur(namespace, active))
            self._switches[ns] = ctrl
            ui_helpers.add_row(
                c2,
                label,
                ctrl,
                f"namespace {ns}",
                last=(idx == len(LAYER_SPECS) - 1),
            )
        vbox.pack_start(g2, False, False, 0)
        return sw

    def _on_gaps(self, val):
        ok, msg = _set_gaps(val)
        self._update_badge(ok, f"Gaps: {int(round(val))}px" if ok else f"Niri error: {msg[:42]}")

    def _on_radius(self, val):
        ok, msg = _set_corner_radius(val)
        self._update_badge(ok, f"Corner radius: {int(round(val))}px" if ok else f"Niri error: {msg[:42]}")

    def _on_blur(self, ns, enabled):
        ok, msg = _set_layer_blur(ns, enabled)
        self._update_badge(ok, f"Blur {ns}: {'ON' if enabled else 'OFF'}" if ok else f"Error: {msg[:42]}")

    def _update_badge(self, ok, toast):
        ctx = self.status_badge.get_style_context()
        ctx.remove_class("rs-badge-ok")
        ctx.remove_class("rs-badge-warn")
        self.status_badge.set_text("Valid & Loaded" if ok else "Reverted (Error)")
        ctx.add_class("rs-badge-ok" if ok else "rs-badge-warn")
        self.app._flash_status(toast)

    def _validate_now(self):
        val = subprocess.run(["niri", "validate"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        if val.returncode == 0:
            subprocess.run(["niri", "msg", "action", "load-config-file"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self._update_badge(True, "Niri config validated & reloaded")
        else:
            self._update_badge(False, "Invalid config!")

    def on_enter(self):
        if not os.path.isfile(NIRI_CONFIG):
            return
        txt = _read_niri()
        self.app._updating = True
        try:
            for ns, sw in self._switches.items():
                cur = _get_layer_blur(txt, ns)
                if cur is not None:
                    sw.set_active(cur)
        finally:
            self.app._updating = False

    def on_leave(self):
        pass

    def header_actions(self, box):
        box.pack_start(ui_helpers.make_action_btn("󰑐  Validate & Reload", self._validate_now, primary=True), False, False, 0)


def create_page(app):
    return {
        "key": "niri",
        "title": "Compositor & Blur",
        "nav_label": "Compositor & Blur",
        "icon": "󱂬",
        "category": "Compositor & System",
        "subtitle": "Configure Niri window gaps, corner radius, and per-layer frosted blur",
        "keywords": ["niri", "blur", "compositor", "window", "gaps", "corner", "radius", "layer", "opacity"],
        "controller": NiriPage(app),
    }

