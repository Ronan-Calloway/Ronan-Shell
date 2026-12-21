#!/usr/bin/python3
"""Modular page registry + plugin settings_page auto-discovery for Ronan Shell Settings."""
import importlib.util
import os
import sys

import plugin_manager

from . import avatar, backup, cursor, idle_dnd, launcher, live_bg, niri

CATEGORY_ORDER = (
    "Appearance",
    "Shell Layout",
    "Compositor & System",
    "Recovery & Extensions",
)


class LegacyPageAdapter:
    """Wraps existing inline page builders cleanly in the modular PageSpec interface."""

    def __init__(self, widget, on_enter_cb=None, on_leave_cb=None, header_cb=None):
        self.widget = widget
        self._on_enter = on_enter_cb
        self._on_leave = on_leave_cb
        self._header = header_cb

    def on_enter(self):
        if self._on_enter is not None:
            self._on_enter()

    def on_leave(self):
        if self._on_leave is not None:
            self._on_leave()

    def header_actions(self, box):
        if self._header is not None:
            self._header(box)


def _discover_plugin_pages(app):
    pages = []
    for pl in plugin_manager.list_plugins():
        if not pl.get("enabled"):
            continue
        mod_path = os.path.join(pl["dir"], "settings_page.py")
        if not os.path.isfile(mod_path):
            continue
        try:
            spec = importlib.util.spec_from_file_location(f"ronan_plugin_page_{pl['id']}", mod_path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "register_settings_page"):
                page = mod.register_settings_page(app)
                if isinstance(page, dict) and page.get("key") and page.get("controller"):
                    page.setdefault("category", "Recovery & Extensions")
                    page.setdefault("keywords", [pl["id"], page.get("title", "").lower()])
                    pages.append(page)
        except Exception as exc:
            sys.stderr.write(f"[ronan-settings] plugin page load error ({pl['id']}): {exc}\n")
    return pages


def discover_pages(app, legacy_pages):
    """Return ordered list of PageSpec dicts grouped cleanly across all categories."""
    by_key = {}
    for spec in legacy_pages:
        by_key[spec["key"]] = spec

    for mod in (avatar, cursor, live_bg, niri, idle_dnd, launcher, backup):
        spec = mod.create_page(app)
        by_key[spec["key"]] = spec

    preferred_order = (
        "wallpaper",
        "themes",
        "cursor",
        "avatar",
        "live_bg",
        "appearance",
        "bar",
        "dock",
        "widgets",
        "launcher",
        "niri",
        "idle_dnd",
        "power",
        "backup",
        "plugins",
    )

    ordered = [by_key[k] for k in preferred_order if k in by_key]
    for k, spec in by_key.items():
        if k not in preferred_order:
            ordered.append(spec)
    ordered.extend(_discover_plugin_pages(app))

    # Ensure stable category grouping matching CATEGORY_ORDER
    cat_rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
    ordered.sort(key=lambda s: cat_rank.get(s.get("category", "Recovery & Extensions"), 99))
    return ordered

