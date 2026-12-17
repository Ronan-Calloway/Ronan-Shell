#!/usr/bin/python3
import os, sys, gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gtk, GtkLayerShell

NOTES_PATH = os.path.expanduser("~/.local/share/ronan-shell/scratchpad.md")
os.makedirs(os.path.dirname(NOTES_PATH), exist_ok=True)

css = Gtk.CssProvider()
css.load_from_data(b'''
window { background-color: rgba(21, 22, 30, 0.96); color: #cdd6f4; border: 1px solid rgba(203,166,247,0.32); border-radius: 14px; }
textview, textview text { background-color: #111218; color: #e6edf3; font-family: "JetBrainsMono Nerd Font"; font-size: 12px; }
button { background: #1c1e29; color: #cdd6f4; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 4px 10px; }
button:hover { border-color: #cba6f7; }
''')

win = Gtk.Window()
win.set_title("Quick Notes")
win.set_default_size(460, 340)
GtkLayerShell.init_for_window(win)
GtkLayerShell.set_layer(win, GtkLayerShell.Layer.OVERLAY)
GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.EXCLUSIVE)
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
box.set_margin_top(12); box.set_margin_bottom(12); box.set_margin_start(12); box.set_margin_end(12)
hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
hdr.pack_start(Gtk.Label(label="Quick Notes", xalign=0), True, True, 0)
cls = Gtk.Button(label="Close")
hdr.pack_end(cls, False, False, 0)
box.pack_start(hdr, False, False, 0)

tv = Gtk.TextView()
tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
tv.set_left_margin(10); tv.set_right_margin(10); tv.set_top_margin(8); tv.set_bottom_margin(8)
buf = tv.get_buffer()
if os.path.isfile(NOTES_PATH):
    buf.set_text(open(NOTES_PATH, "r", encoding="utf-8", errors="ignore").read())
sc = Gtk.ScrolledWindow()
sc.add(tv)
box.pack_start(sc, True, True, 0)

def save_and_quit(*_):
    s, e = buf.get_bounds()
    with open(NOTES_PATH, "w", encoding="utf-8") as fh:
        fh.write(buf.get_text(s, e, True))
    Gtk.main_quit()

cls.connect("clicked", save_and_quit)
win.connect("key-press-event", lambda _w, ev: save_and_quit() if ev.keyval == Gdk.KEY_Escape else False)
win.connect("destroy", save_and_quit)
win.add(box)
win.show_all()
Gtk.main()
