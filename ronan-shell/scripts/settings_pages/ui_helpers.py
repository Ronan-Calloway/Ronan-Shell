#!/usr/bin/python3
"""Shared GTK3 non-slop UI builders matching Ronan Shell Settings styles."""
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango


def wrap_page():
    sw = Gtk.ScrolledWindow()
    sw.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
    vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    vbox.set_margin_end(6)
    sw.add(vbox)
    return sw, vbox


def make_group(title_text=None):
    wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
    if title_text:
        lbl = Gtk.Label(label=title_text, xalign=0)
        lbl.get_style_context().add_class("rs-group-title")
        wrap.pack_start(lbl, False, False, 0)
    card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
    card.get_style_context().add_class("rs-group-card")
    wrap.pack_start(card, False, False, 0)
    return wrap, card


def add_row(card, title, control_widget, desc=None, last=False):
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
    if control_widget is not None:
        control_widget.set_valign(Gtk.Align.CENTER)
        row.pack_end(control_widget, False, False, 0)
    card.pack_start(row, False, False, 0)
    return row


def make_switch(app, active, on_change):
    sw = Gtk.Switch()
    sw.get_style_context().add_class("rs-switch")
    sw.set_active(bool(active))
    sw.connect(
        "notify::active",
        lambda w, _ps: on_change(w.get_active()) if not getattr(app, "_updating", False) else None,
    )
    return sw


def make_segmented(options, current, on_select):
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


def make_slider(app, lo, hi, step, val, unit, on_change):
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
        if getattr(app, "_updating", False):
            return
        if timer["id"] is not None:
            GLib.source_remove(timer["id"])
        timer["id"] = GLib.timeout_add(140, _commit, v)

    sc.connect("value-changed", _changed)
    wrap.pack_start(sc, False, False, 0)
    wrap.pack_start(readout, False, False, 0)
    return wrap


def make_badge(text, variant="neutral"):
    lbl = Gtk.Label(label=text)
    ctx = lbl.get_style_context()
    ctx.add_class("rs-tag")
    if variant == "ok":
        ctx.add_class("rs-badge-ok")
    elif variant == "warn":
        ctx.add_class("rs-badge-warn")
    return lbl


def make_action_btn(label, on_click, primary=False, danger=False):
    btn = Gtk.Button(label=label)
    ctx = btn.get_style_context()
    ctx.add_class("rs-btn")
    if primary:
        ctx.add_class("primary")
    if danger:
        ctx.add_class("danger")
    btn.connect("clicked", lambda *_: on_click())
    return btn

