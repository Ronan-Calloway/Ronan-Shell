#!/usr/bin/env python3
"""Zero-idle-CPU Super/Mod key tap listener to toggle Quickshell App Grid.

Triggers only on a clean Super/Windows key press+release without any other
key or mouse button pressed in between, preserving all Niri Mod+* shortcuts.
"""
import os
import selectors
import subprocess
import time

import evdev
from evdev import ecodes

HOME = os.path.expanduser("~")
TOGGLE_SH = os.path.join(HOME, ".config", "ronan-shell", "scripts", "quickshell-app-grid-toggle.sh")
META_CODES = {ecodes.KEY_LEFTMETA, ecodes.KEY_RIGHTMETA}


def open_devices():
    devs = {}
    for path in evdev.list_devices():
        try:
            dev = evdev.InputDevice(path)
            caps = dev.capabilities().get(ecodes.EV_KEY, [])
            if any(c in caps for c in META_CODES) or ecodes.BTN_LEFT in caps:
                devs[dev.fd] = dev
            else:
                dev.close()
        except OSError:
            pass
    return devs


def main():
    sel = selectors.DefaultSelector()
    devs = open_devices()
    for fd, dev in devs.items():
        sel.register(fd, selectors.EVENT_READ, dev)

    meta_down_at = 0.0
    meta_active = False
    combo_used = False
    last_rescan = time.monotonic()

    while True:
        events = sel.select(timeout=5.0)
        now = time.monotonic()
        if not events:
            if now - last_rescan > 15.0:
                last_rescan = now
                # Check if new input devices appeared
                current_paths = {d.path for d in devs.values()}
                for path in evdev.list_devices():
                    if path in current_paths:
                        continue
                    try:
                        dev = evdev.InputDevice(path)
                        caps = dev.capabilities().get(ecodes.EV_KEY, [])
                        if any(c in caps for c in META_CODES) or ecodes.BTN_LEFT in caps:
                            devs[dev.fd] = dev
                            sel.register(dev.fd, selectors.EVENT_READ, dev)
                        else:
                            dev.close()
                    except OSError:
                        pass
            continue

        for key, _ in events:
            dev = key.data
            try:
                for ev in dev.read():
                    if ev.type != ecodes.EV_KEY:
                        continue
                    if ev.code in META_CODES:
                        if ev.value == 1:
                            meta_active = True
                            meta_down_at = time.monotonic()
                            combo_used = False
                        elif ev.value == 0:
                            if meta_active and not combo_used and (time.monotonic() - meta_down_at) < 0.45:
                                subprocess.Popen(
                                    ["/bin/sh", TOGGLE_SH, "home"],
                                    stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL,
                                    start_new_session=True,
                                )
                            meta_active = False
                            combo_used = False
                    elif ev.value == 1 and meta_active:
                        combo_used = True
            except OSError:
                try:
                    sel.unregister(key.fd)
                except Exception:
                    pass
                old = devs.pop(key.fd, None)
                if old is not None:
                    try:
                        old.close()
                    except Exception:
                        pass


if __name__ == "__main__":
    main()

