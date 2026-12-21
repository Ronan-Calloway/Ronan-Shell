#!/usr/bin/python3
"""Ronan Shell Center Popup dispatcher.

Golden Glass themes use the redesigned dashboard (`center_popup_golden.py`);
every other theme keeps the classic dashboard (`center_popup_classic.py`)
untouched so its look and CSS output remain byte-for-byte identical.
"""
import os
import sys

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _page = ""
    for _i, _a in enumerate(sys.argv[1:]):
        if _a == "--page" and _i + 2 < len(sys.argv):
            _page = sys.argv[_i + 2].strip()
        elif _a.startswith("--page="):
            _page = _a.split("=", 1)[1].strip()
    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _cmd = f"toggle center:{_page}\n" if _page else "toggle center\n"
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

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import ronan_theme  # noqa: E402
import center_popup_classic  # noqa: E402
import center_popup_golden  # noqa: E402


def _is_golden_glass():
    try:
        t = ronan_theme.get_theme()
        return t.get("bar_style") == "golden-glass" and t.get("ui_style") == "rpg"
    except Exception:
        return False


# Keep the classic CSS in the merged popup stylesheet; Golden Glass rules are
# appended by ronan_theme.apply_css_theme() only while the Golden Glass theme
# is active, so non-Golden themes receive exactly the same CSS as before.
CSS = center_popup_classic.CSS


def CenterPopup(*args, **kwargs):
    if _is_golden_glass():
        return center_popup_golden.CenterPopup(*args, **kwargs)
    return center_popup_classic.CenterPopup(*args, **kwargs)


def main():
    if _is_golden_glass():
        return center_popup_golden.main()
    return center_popup_classic.main()


if __name__ == "__main__":
    sys.exit(main())
