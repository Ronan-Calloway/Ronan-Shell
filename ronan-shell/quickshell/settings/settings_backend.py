#!/usr/bin/env python3
"""JSON CLI backend for Ronan Shell Quickshell Settings.

Wraps shell_config, ronan_theme, ronan_common, avatar_manager, plugin_manager,
Niri config editing (with validate+rollback guard), XCursor preview caching,
display outputs, keybind parsing, diagnostics, and maintenance actions.
"""

from __future__ import annotations

import copy
import datetime
import glob
import json
import os
import platform
import random
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HOME = Path.home()
SCRIPTS_DIR = HOME / ".config" / "ronan-shell" / "scripts"
CACHE_DIR = HOME / ".cache" / "ronan-shell"
CONFIG_DIR = HOME / ".config" / "ronan-shell"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}") / "ronan-shell"
PALETTE_PATH = CACHE_DIR / "wallswitch-palette.json"
SETTINGS_PATH = CONFIG_DIR / "shell-settings.json"
NIRI_CONFIG = HOME / ".config" / "niri" / "config.kdl"
PLM_PRESET_PATH = Path("/usr/local/lib/plasmalogin-redesign/ronan-preset")
PLM_ASSETS_DIR = HOME / "Ronan-Shell-Workspace" / "plasmalogin" / "qml" / "assets" / "rpg"
WORKSPACE_ROOT = HOME / "Ronan-Shell-Workspace"
CURSOR_PREVIEW_DIR = CACHE_DIR / "cursor-previews"
DND_STATE_FILE = RUNTIME_DIR / "dnd.state"

XCURSOR_IMAGE_TYPE = 0xFFFD0002
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}
ICON_SEARCH_DIRS = (
    HOME / ".local" / "share" / "icons",
    HOME / ".icons",
    Path("/usr/share/icons"),
)

LAYER_SPECS = (
    ("^ronan-qs-settings$", "Settings Panel (Quickshell)"),
    ("^ronan-dashboard$", "Dashboard / Control Center"),
    ("^ronan-rpg-quick-settings$", "Quick Settings Panel"),
    ("^ronan-qs-app-grid$", "App Grid Drawer"),
    ("^ronan-qs-wifi-popup$", "Bar Wi-Fi & Net Popout"),
    ("^ronan-qs-volume-popup$", "Bar Volume Popout"),
    ("^ronan-notifications$", "Notification Popups"),
    ("^ronan-cyber-launcher$", "Cyber / Mini Launcher"),
    ("^waybar$", "Top System Bar (Waybar)"),
    ("^ronan-dock$", "Floating App Dock"),
    ("^ronan-widget-", "Desktop Widgets"),
)

BACKUP_ROOTS = (
    ("Cursor", WORKSPACE_ROOT / "cursor-backups"),
    ("Theme / Shell", WORKSPACE_ROOT / "theme-backups"),
)

LAUNCHER_SCRIPTS = {
    "app-grid": ["sh", str(SCRIPTS_DIR / "quickshell-app-grid-toggle.sh"), "home"],
    "menus": ["sh", str(SCRIPTS_DIR / "quickshell-menu-toggle.sh"), "launcher"],
    "mini-launcher": ["sh", str(SCRIPTS_DIR / "quickshell-mini-launcher-toggle.sh")],
    "dashboard": ["sh", str(SCRIPTS_DIR / "quickshell-dashboard-toggle.sh")],
    "quick-settings": ["sh", str(SCRIPTS_DIR / "quickshell-quick-settings-toggle.sh")],
    "bsd-launcher": ["/usr/bin/python3", str(SCRIPTS_DIR / "bsd-launcher.py")],
    "fly-pie-settings": ["/usr/bin/python3", str(SCRIPTS_DIR / "fly-pie-settings.py")],
    "wallswitch": [str(HOME / ".local" / "bin" / "wallswitch"), "carousel"],
    "lockscreen": [str(SCRIPTS_DIR / "lockscreen.sh")],
}


def _add_scripts_path() -> None:
    s = str(SCRIPTS_DIR)
    if s not in sys.path:
        sys.path.insert(0, s)


def _out(data: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(data, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _fail(msg: str) -> None:
    _out({"ok": False, "error": str(msg)})


def _run_text(cmd: list[str], timeout: float = 4.0) -> tuple[int, str, str]:
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout)
        return res.returncode, res.stdout.strip(), res.stderr.strip()
    except Exception as exc:
        return 1, "", str(exc)


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def _sub_file(path: Path, patterns: list[tuple[str, str]]) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8")
    orig = text
    for pat, rep in patterns:
        text = re.sub(pat, rep, text, flags=re.MULTILINE)
    if text != orig:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    return True


def _read_cpu_temp() -> str:
    temps: dict[str, float] = {}
    for base in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        try:
            name = (Path(base) / "name").read_text(encoding="utf-8").strip()
            val = int((Path(base) / "temp1_input").read_text(encoding="utf-8").strip()) / 1000.0
            temps[name] = val
        except Exception:
            continue
    for key in ("k10temp", "coretemp", "acpitz"):
        if key in temps:
            return f"{temps[key]:.0f}°C"
    return "--°C"


def _read_dnd() -> bool:
    try:
        return DND_STATE_FILE.read_text(encoding="utf-8").strip() in ("1", "true", "on")
    except Exception:
        return False


def _write_dnd(on: bool) -> None:
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    DND_STATE_FILE.write_text("1\n" if on else "0\n", encoding="utf-8")
    qs_host = str(CONFIG_DIR / "quickshell")
    if os.path.exists("/usr/bin/qs"):
        _run_text(["/usr/bin/qs", "-p", qs_host, "ipc", "call", "notifications", "setDnd", "true" if on else "false"], timeout=1.5)
    if not _send_daemon_cmd("notify-dnd"):
        pid_file = RUNTIME_DIR / "notify.pid"
        if pid_file.is_file():
            try:
                os.kill(int(pid_file.read_text(encoding="utf-8").strip()), signal.SIGUSR1)
            except Exception:
                pass


def _send_daemon_cmd(cmd: str, timeout: float = 0.8) -> str | None:
    sock_path = RUNTIME_DIR / "daemon.sock"
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(timeout)
        s.connect(str(sock_path))
        s.sendall((cmd.strip() + "\n").encode("utf-8"))
        raw = s.recv(8192).decode("utf-8", errors="replace").strip()
        s.close()
        return raw if raw else None
    except Exception:
        return None


def _proc_stats(pattern: str) -> tuple[bool, str]:
    rc, out, _ = _run_text(["pgrep", "-u", str(os.getuid()), "-f", pattern], timeout=2.0)
    if rc != 0 or not out:
        return False, "Stopped"
    pid = out.splitlines()[0].strip()
    rc2, stat, _ = _run_text(["ps", "-o", "%cpu=,rss=", "-p", pid], timeout=2.0)
    if rc2 != 0 or not stat:
        return True, f"PID {pid}"
    parts = stat.split()
    try:
        cpu = float(parts[0])
        rss_mb = int(parts[1]) / 1024.0
        return True, f"{cpu:.1f}% CPU · {rss_mb:.1f} MiB"
    except Exception:
        return True, f"PID {pid}"


def _systemd_active(unit: str, system: bool = False) -> bool:
    cmd = ["systemctl"]
    if not system:
        cmd.append("--user")
    cmd.extend(["is-active", "--quiet", unit])
    return subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def _read_gsetting(schema: str, key: str, fallback: str = "") -> str:
    if not shutil.which("gsettings"):
        return fallback
    rc, out, _ = _run_text(["gsettings", "get", schema, key], timeout=2.0)
    if rc == 0 and out:
        return out.strip().strip("'\"")
    return fallback


# ---------------- Niri Config Parsing & Atomic Editing ----------------


def _find_block_bounds(text: str, header_regex: str, match_substring: str | None = None) -> tuple[int, int, str] | None:
    for m in re.finditer(header_regex, text):
        start = m.start()
        brace_pos = text.find("{", m.start())
        if brace_pos == -1:
            continue
        depth = 0
        idx = brace_pos
        while idx < len(text):
            ch = text[idx]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    block = text[start : idx + 1]
                    if match_substring is None or match_substring in block:
                        return start, idx + 1, block
                    break
            idx += 1
    return None


def _parse_niri_config() -> dict[str, Any]:
    res: dict[str, Any] = {
        "exists": NIRI_CONFIG.is_file(),
        "gaps": 10,
        "corner_radius": 14,
        "focus_ring_width": 2,
        "shadow_on": True,
        "animations_on": True,
        "anim_slowdown": 0.9,
        "center_focused_column": "never",
        "window_opacity": 0.92,
        "layer_blurs": [],
        "valid": True,
        "validate_msg": "ok",
    }
    if not NIRI_CONFIG.is_file():
        return res
    text = NIRI_CONFIG.read_text(encoding="utf-8", errors="replace")

    layout_blk = _find_block_bounds(text, r"(?m)^layout\s*\{")
    if layout_blk:
        b = layout_blk[2]
        m = re.search(r"(?m)^\s*gaps\s+(\d+)", b)
        if m:
            res["gaps"] = int(m.group(1))
        m = re.search(r'(?m)^\s*center-focused-column\s+"([^"]+)"', b)
        if m:
            res["center_focused_column"] = m.group(1)
        fr = _find_block_bounds(b, r"(?m)^\s*focus-ring\s*\{")
        if fr:
            mw = re.search(r"(?m)^\s*width\s+(\d+)", fr[2])
            if mw:
                res["focus_ring_width"] = int(mw.group(1))
        sh = _find_block_bounds(b, r"(?m)^\s*shadow\s*\{")
        if sh:
            res["shadow_on"] = bool(re.search(r"(?m)^\s*on\b", sh[2])) and not bool(re.search(r"(?m)^\s*off\b", sh[2]))

    anim_blk = _find_block_bounds(text, r"(?m)^animations\s*\{")
    if anim_blk:
        ab = anim_blk[2]
        res["animations_on"] = not bool(re.search(r"(?m)^\s*off\b", ab))
        ms = re.search(r"(?m)^\s*slowdown\s+([\d.]+)", ab)
        if ms:
            res["anim_slowdown"] = float(ms.group(1))

    # Global window-rule (first one containing geometry-corner-radius without match)
    for m in re.finditer(r"(?m)^window-rule\s*\{", text):
        blk = _find_block_bounds(text[m.start() :], r"^window-rule\s*\{")
        if not blk:
            continue
        wb = blk[2]
        if "match " not in wb and "geometry-corner-radius" in wb:
            mc = re.search(r"(?m)^\s*geometry-corner-radius\s+(\d+)", wb)
            if mc:
                res["corner_radius"] = int(mc.group(1))
            mo = re.search(r"(?m)^\s*opacity\s+([\d.]+)", wb)
            if mo:
                res["window_opacity"] = float(mo.group(1))
            break

    blurs = []
    for ns, label in LAYER_SPECS:
        found = _find_block_bounds(text, r"(?m)^layer-rule\s*\{", f'namespace="{ns}"')
        if not found:
            continue
        mb = re.search(r"\bblur\s+(true|false)\b", found[2])
        enabled = (mb.group(1) == "true") if mb else False
        blurs.append({"namespace": ns, "label": label, "enabled": enabled})
    res["layer_blurs"] = blurs
    return res


def _safe_write_niri(new_text: str) -> tuple[bool, str]:
    orig = NIRI_CONFIG.read_text(encoding="utf-8")
    tmp = NIRI_CONFIG.with_suffix(".kdl.tmp")
    tmp.write_text(new_text, encoding="utf-8")
    os.replace(tmp, NIRI_CONFIG)
    rc, out, err = _run_text(["niri", "validate", "-c", str(NIRI_CONFIG)], timeout=5.0)
    if rc != 0:
        NIRI_CONFIG.write_text(orig, encoding="utf-8")
        return False, (err or out or "niri validate failed")
    _run_text(["niri", "msg", "action", "load-config-file"], timeout=4.0)
    return True, "ok"


def _set_niri_param(param: str, val: str) -> tuple[bool, str]:
    if not NIRI_CONFIG.is_file():
        return False, "Niri config not found"
    text = NIRI_CONFIG.read_text(encoding="utf-8")

    if param.startswith("layer_blur:"):
        ns = param.split(":", 1)[1]
        found = _find_block_bounds(text, r"(?m)^layer-rule\s*\{", f'namespace="{ns}"')
        if not found:
            return False, f"layer-rule {ns} not found"
        start, end, block = found
        bval = "true" if val in ("1", "true", "True", "on") else "false"
        if re.search(r"\bblur\s+(true|false)\b", block):
            new_block = re.sub(r"(\bblur\s+)(true|false)\b", rf"\g<1>{bval}", block, count=1)
        elif "background-effect" in block:
            new_block = re.sub(r"(background-effect\s*\{\s*)", rf"\g<1>\n        blur {bval}", block, count=1)
        else:
            new_block = re.sub(r"\}\s*$", f"    background-effect {{\n        blur {bval}\n    }}\n}}", block)
        return _safe_write_niri(text[:start] + new_block + text[end:])

    if param == "gaps":
        n = max(0, min(48, int(round(float(val)))))
        blk = _find_block_bounds(text, r"(?m)^layout\s*\{")
        if not blk:
            return False, "layout block not found"
        s, e, b = blk
        if re.search(r"(?m)^\s*gaps\s+\d+", b):
            nb = re.sub(r"(?m)^(\s*gaps\s+)\d+", rf"\g<1>{n}", b, count=1)
        else:
            nb = re.sub(r"(layout\s*\{)", rf"\g<1>\n    gaps {n}", b, count=1)
        return _safe_write_niri(text[:s] + nb + text[e:])

    if param == "center_focused_column":
        if val not in ("never", "on-overflow", "always"):
            return False, f"Invalid center mode: {val}"
        blk = _find_block_bounds(text, r"(?m)^layout\s*\{")
        if not blk:
            return False, "layout block not found"
        s, e, b = blk
        if re.search(r'(?m)^\s*center-focused-column\s+"[^"]+"', b):
            nb = re.sub(r'(?m)^(\s*center-focused-column\s+)"[^"]+"', rf'\g<1>"{val}"', b, count=1)
        else:
            nb = re.sub(r"(layout\s*\{)", rf'\g<1>\n    center-focused-column "{val}"', b, count=1)
        return _safe_write_niri(text[:s] + nb + text[e:])

    if param == "focus_ring_width":
        n = max(0, min(8, int(round(float(val)))))
        blk = _find_block_bounds(text, r"(?m)^layout\s*\{")
        if not blk:
            return False, "layout block not found"
        s, e, b = blk
        fr = _find_block_bounds(b, r"(?m)^\s*focus-ring\s*\{")
        if not fr:
            return False, "focus-ring block not found"
        fs, fe, fb = fr
        if re.search(r"(?m)^\s*width\s+\d+", fb):
            nfb = re.sub(r"(?m)^(\s*width\s+)\d+", rf"\g<1>{n}", fb, count=1)
        else:
            nfb = re.sub(r"(focus-ring\s*\{)", rf"\g<1>\n        width {n}", fb, count=1)
        nb = b[:fs] + nfb + b[fe:]
        return _safe_write_niri(text[:s] + nb + text[e:])

    if param == "shadow_on":
        on = val in ("1", "true", "True", "on")
        blk = _find_block_bounds(text, r"(?m)^layout\s*\{")
        if not blk:
            return False, "layout block not found"
        s, e, b = blk
        sh = _find_block_bounds(b, r"(?m)^\s*shadow\s*\{")
        if not sh:
            return False, "shadow block not found"
        ss, se, sb = sh
        word = "on" if on else "off"
        if re.search(r"(?m)^\s*(on|off)\s*$", sb):
            nsb = re.sub(r"(?m)^(\s*)(on|off)(\s*)$", rf"\g<1>{word}\g<3>", sb, count=1)
        else:
            nsb = re.sub(r"(shadow\s*\{)", rf"\g<1>\n        {word}", sb, count=1)
        nb = b[:ss] + nsb + b[se:]
        return _safe_write_niri(text[:s] + nb + text[e:])

    if param == "animations_on":
        on = val in ("1", "true", "True", "on")
        blk = _find_block_bounds(text, r"(?m)^animations\s*\{")
        if not blk:
            return False, "animations block not found"
        s, e, b = blk
        if on:
            nb = re.sub(r"(?m)^\s*off\s*\n", "", b)
        else:
            if not re.search(r"(?m)^\s*off\b", b):
                nb = re.sub(r"(animations\s*\{)", r"\g<1>\n    off", b, count=1)
            else:
                nb = b
        return _safe_write_niri(text[:s] + nb + text[e:])

    if param == "anim_slowdown":
        f = max(0.3, min(3.0, round(float(val), 2)))
        blk = _find_block_bounds(text, r"(?m)^animations\s*\{")
        if not blk:
            return False, "animations block not found"
        s, e, b = blk
        if re.search(r"(?m)^\s*slowdown\s+[\d.]+", b):
            nb = re.sub(r"(?m)^(\s*slowdown\s+)[\d.]+", rf"\g<1>{f}", b, count=1)
        else:
            nb = re.sub(r"(animations\s*\{)", rf"\g<1>\n    slowdown {f}", b, count=1)
        return _safe_write_niri(text[:s] + nb + text[e:])

    if param in ("corner_radius", "window_opacity"):
        for m in re.finditer(r"(?m)^window-rule\s*\{", text):
            blk = _find_block_bounds(text[m.start() :], r"^window-rule\s*\{")
            if not blk:
                continue
            wb = blk[2]
            if "match " not in wb and "geometry-corner-radius" in wb:
                s = m.start() + blk[0]
                e = m.start() + blk[1]
                if param == "corner_radius":
                    n = max(0, min(32, int(round(float(val)))))
                    nwb = re.sub(r"(?m)^(\s*geometry-corner-radius\s+)\d+", rf"\g<1>{n}", wb, count=1)
                else:
                    f = max(0.5, min(1.0, round(float(val), 2)))
                    if re.search(r"(?m)^\s*opacity\s+[\d.]+", wb):
                        nwb = re.sub(r"(?m)^(\s*opacity\s+)[\d.]+", rf"\g<1>{f}", wb, count=1)
                    else:
                        nwb = re.sub(r"(window-rule\s*\{)", rf"\g<1>\n    opacity {f}", wb, count=1)
                return _safe_write_niri(text[:s] + nwb + text[e:])
        return False, "Global window-rule not found"

    return False, f"Unknown niri param: {param}"


def _parse_keybinds() -> list[dict[str, str]]:
    if not NIRI_CONFIG.is_file():
        return []
    text = NIRI_CONFIG.read_text(encoding="utf-8", errors="replace")
    blk = _find_block_bounds(text, r"(?m)^binds\s*\{")
    if not blk:
        return []
    section = "General"
    items: list[dict[str, str]] = []
    for raw in blk[2].splitlines()[1:-1]:
        line = raw.strip()
        if not line:
            continue
        if line.startswith("//"):
            sec = line.lstrip("/").strip()
            if sec and not sec.lower().startswith("note"):
                section = sec
            continue
        m = re.match(r"^([A-Za-z0-9_+\-]+)\s+(.*?)\{\s*(.+?)\s*;?\s*\}\s*$", line)
        if not m:
            continue
        combo, opts, action = m.group(1), m.group(2), m.group(3).strip().rstrip(";")
        tm = re.search(r'hotkey-overlay-title="([^"]+)"', opts)
        if tm:
            desc = tm.group(1)
        else:
            desc = action
            if desc.startswith("spawn "):
                parts = re.findall(r'"([^"]+)"', desc)
                if parts:
                    desc = " ".join(os.path.basename(p) if "/" in p else p for p in parts)
        items.append({"section": section, "combo": combo, "title": desc, "action": action})
    return items


def _list_displays() -> list[dict[str, Any]]:
    rc, out, _ = _run_text(["niri", "msg", "-j", "outputs"], timeout=3.0)
    if rc != 0 or not out:
        return []
    try:
        data = json.loads(out)
    except Exception:
        return []
    displays = []
    for name, info in data.items():
        if not isinstance(info, dict):
            continue
        modes = info.get("modes") or []
        cur_idx = info.get("current_mode")
        cur_mode = modes[cur_idx] if isinstance(cur_idx, int) and 0 <= cur_idx < len(modes) else {}
        w = cur_mode.get("width", 0)
        h = cur_mode.get("height", 0)
        hz = round(cur_mode.get("refresh_rate", 0) / 1000.0, 2) if cur_mode.get("refresh_rate") else 0
        logical = info.get("logical") or {}
        displays.append(
            {
                "name": name,
                "make": info.get("make") or "",
                "model": info.get("model") or "",
                "width": w,
                "height": h,
                "refresh_hz": hz,
                "scale": float(logical.get("scale", 1.0) or 1.0),
                "vrr": bool(info.get("vrr_enabled", False)),
                "vrr_supported": bool(info.get("vrr_supported", False)),
            }
        )
    return displays


# ---------------- Cursor & Icon Helpers (Zero GTK) ----------------


def _render_xcursor_png(cursor_path: Path, out_path: Path, target_size: int = 48) -> bool:
    if out_path.is_file() and out_path.stat().st_mtime >= cursor_path.stat().st_mtime:
        return True
    try:
        from PIL import Image
    except Exception:
        return False
    try:
        with cursor_path.open("rb") as fh:
            hdr = fh.read(16)
            if len(hdr) < 16:
                return False
            magic, _hsize, _ver, ntoc = struct.unpack("<4sIII", hdr)
            if magic != b"Xcur" or ntoc == 0 or ntoc > 4096:
                return False
            candidates = []
            for _ in range(ntoc):
                entry = fh.read(12)
                if len(entry) < 12:
                    break
                ctype, subtype, pos = struct.unpack("<III", entry)
                if ctype == XCURSOR_IMAGE_TYPE:
                    candidates.append((subtype, pos))
            if not candidates:
                return False
            best_sub = min(candidates, key=lambda item: abs(item[0] - 56))[0]
            pos = next(p for s, p in candidates if s == best_sub)
            fh.seek(pos)
            ch_hdr = fh.read(36)
            if len(ch_hdr) < 36:
                return False
            _csz, _ct, _sub, _cver, w, h, _xh, _yh, _delay = struct.unpack("<IIIIIIIII", ch_hdr)
            if w <= 0 or h <= 0 or w > 512 or h > 512:
                return False
            raw = fh.read(w * h * 4)
            if len(raw) < w * h * 4:
                return False
        out = bytearray(w * h * 4)
        for i in range(0, len(raw), 4):
            b, g, r, a = raw[i], raw[i + 1], raw[i + 2], raw[i + 3]
            if a == 255:
                out[i], out[i + 1], out[i + 2], out[i + 3] = r, g, b, 255
            elif a > 0:
                out[i] = min(255, (r * 255 + a // 2) // a)
                out[i + 1] = min(255, (g * 255 + a // 2) // a)
                out[i + 2] = min(255, (b * 255 + a // 2) // a)
                out[i + 3] = a
        im = Image.frombytes("RGBA", (w, h), bytes(out))
        im = im.resize((target_size, target_size), Image.Resampling.NEAREST if w <= 64 else Image.Resampling.LANCZOS)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        im.save(out_path, format="PNG")
        return True
    except Exception:
        return False


def _get_cursor_settings() -> tuple[str, int]:
    theme = "Ronan-Fursona-Pixel"
    size = 64
    gtk3 = HOME / ".config" / "gtk-3.0" / "settings.ini"
    if gtk3.is_file():
        txt = gtk3.read_text(encoding="utf-8", errors="replace")
        m_t = re.search(r"^gtk-cursor-theme-name=(.+)$", txt, re.MULTILINE)
        m_s = re.search(r"^gtk-cursor-theme-size=(\d+)$", txt, re.MULTILINE)
        if m_t:
            theme = m_t.group(1).strip()
        if m_s:
            try:
                size = int(m_s.group(1))
            except ValueError:
                pass
    gt = _read_gsetting("org.gnome.desktop.interface", "cursor-theme")
    if gt:
        theme = gt
    return theme, size


def _get_icon_theme() -> str:
    gtk3 = HOME / ".config" / "gtk-3.0" / "settings.ini"
    if gtk3.is_file():
        txt = gtk3.read_text(encoding="utf-8", errors="replace")
        m = re.search(r"^gtk-icon-theme-name=(.+)$", txt, re.MULTILINE)
        if m:
            return m.group(1).strip()
    return _read_gsetting("org.gnome.desktop.interface", "icon-theme", "Colorful-Dark-Icons")


def _apply_cursor_global(theme_name: str, size: int) -> tuple[bool, str]:
    sz = str(max(16, min(96, int(size))))
    _sub_file(NIRI_CONFIG, [
        (r'(xcursor-theme\s+)"[^"]+"', rf'\g<1>"{theme_name}"'),
        (r'(xcursor-size\s+)\d+', rf'\g<1>{sz}'),
        (r'(XCURSOR_THEME\s+)"[^"]+"', rf'\g<1>"{theme_name}"'),
        (r'(XCURSOR_SIZE\s+)"[^"]+"', rf'\g<1>{sz}'),
    ])
    for ini in (HOME / ".config/gtk-3.0/settings.ini", HOME / ".config/gtk-4.0/settings.ini"):
        _sub_file(ini, [
            (r"^(gtk-cursor-theme-name=).*$", rf"\g<1>{theme_name}"),
            (r"^(gtk-cursor-theme-size=).*$", rf"\g<1>{sz}"),
        ])
    _sub_file(HOME / ".gtkrc-2.0", [
        (r"^(gtk-cursor-theme-name=).*$", rf'\g<1>"{theme_name}"'),
        (r"^(gtk-cursor-theme-size=).*$", rf"\g<1>{sz}"),
    ])
    _sub_file(HOME / ".config/kcminputrc", [
        (r"^(cursorTheme=).*$", rf"\g<1>{theme_name}"),
        (r"^(cursorSize=).*$", rf"\g<1>{sz}"),
    ])
    _sub_file(HOME / ".config/environment.d/90-cursor.conf", [
        (r"^(XCURSOR_THEME=).*$", rf"\g<1>{theme_name}"),
        (r"^(XCURSOR_SIZE=).*$", rf"\g<1>{sz}"),
    ])
    _sub_file(HOME / ".Xresources", [
        (r"^(Xcursor\.theme:\s*).*$", rf"\g<1>{theme_name}"),
        (r"^(Xcursor\.size:\s*).*$", rf"\g<1>{sz}"),
    ])
    for idx in (HOME / ".local/share/icons/default/index.theme", HOME / ".icons/default/index.theme"):
        _sub_file(idx, [(r"^(Inherits=).*$", rf"\g<1>{theme_name}")])
    if shutil.which("gsettings"):
        _run_text(["gsettings", "set", "org.gnome.desktop.interface", "cursor-theme", theme_name])
        _run_text(["gsettings", "set", "org.gnome.desktop.interface", "cursor-size", sz])
    if shutil.which("flatpak"):
        _run_text(["flatpak", "override", "--user", f"--env=XCURSOR_THEME={theme_name}", f"--env=XCURSOR_SIZE={sz}"])
    if shutil.which("xrdb") and (HOME / ".Xresources").is_file():
        _run_text(["xrdb", "-merge", str(HOME / ".Xresources")])
    rc, out, err = _run_text(["niri", "validate", "-c", str(NIRI_CONFIG)], timeout=4.0)
    if rc == 0:
        _run_text(["niri", "msg", "action", "load-config-file"], timeout=4.0)
        return True, "ok"
    return False, err or out or "niri validate failed"


def _apply_icon_theme(icon_theme: str) -> None:
    _add_scripts_path()
    try:
        import papirus_icon_manager

        papirus_icon_manager.apply_icon_theme_global(icon_theme)
        papirus_icon_manager.clear_quickshell_icon_caches()
        return
    except Exception:
        pass
    for ini in (HOME / ".config/gtk-3.0/settings.ini", HOME / ".config/gtk-4.0/settings.ini"):
        _sub_file(ini, [(r"^(gtk-icon-theme-name=).*$", rf"\g<1>{icon_theme}")])
    _sub_file(HOME / ".gtkrc-2.0", [(r"^(gtk-icon-theme-name=).*$", rf'\g<1>"{icon_theme}"')])
    if shutil.which("gsettings"):
        _run_text(["gsettings", "set", "org.gnome.desktop.interface", "icon-theme", icon_theme])


def _papirus_info() -> tuple[str, list[dict[str, str]]]:
    _add_scripts_path()
    try:
        import papirus_icon_manager

        return papirus_icon_manager.get_current_papirus_color(), list(papirus_icon_manager.PAPIRUS_COLORS)
    except Exception:
        return "deeporange", []


def _discover_cursors() -> list[dict[str, str]]:
    seen: dict[str, dict[str, str]] = {}
    for root in ICON_SEARCH_DIRS:
        if not root.is_dir():
            continue
        try:
            entries = sorted(os.listdir(root))
        except OSError:
            continue
        for name in entries:
            if name in ("default", "hicolor") or name.startswith(".") or name in seen:
                continue
            cdir = root / name / "cursors"
            if not cdir.is_dir():
                continue
            sample = None
            for cand in ("default", "left_ptr", "arrow"):
                cp = cdir / cand
                if cp.is_file():
                    sample = cp
                    break
            if sample is None:
                continue
            preview = CURSOR_PREVIEW_DIR / f"{name}.png"
            has_preview = _render_xcursor_png(sample, preview, 48)
            seen[name] = {
                "name": name,
                "path": str(os.path.realpath(root / name)),
                "preview": str(preview) if has_preview else "",
            }
    return sorted(
        seen.values(),
        key=lambda x: (0 if any(k in x["name"] for k in ("Fursona", "Rory", "Dragon", "Bat")) else 1, x["name"].lower()),
    )


def _discover_icon_themes() -> list[str]:
    seen: set[str] = set()
    for root in ICON_SEARCH_DIRS:
        if not root.is_dir():
            continue
        try:
            for name in os.listdir(root):
                if name in ("default", "hicolor") or name.startswith("."):
                    continue
                idx = root / name / "index.theme"
                if not idx.is_file():
                    continue
                try:
                    txt = idx.read_text(encoding="utf-8", errors="replace")[:2048]
                    if "Directories=" in txt:
                        seen.add(name)
                except OSError:
                    pass
        except OSError:
            pass
    return sorted(seen, key=lambda s: s.lower())


def _discover_fonts() -> list[str]:
    if not shutil.which("fc-list"):
        return ["Adwaita Sans", "Departure Mono", "JetBrainsMono Nerd Font", "Noto Sans"]
    rc, out, _ = _run_text(["fc-list", ":", "family"], timeout=4.0)
    if rc != 0 or not out:
        return ["Adwaita Sans", "Departure Mono", "JetBrainsMono Nerd Font", "Noto Sans"]
    fams: set[str] = set()
    for line in out.splitlines():
        for part in line.split(","):
            name = part.strip()
            if name and len(name) < 48:
                fams.add(name)
    return sorted(fams, key=lambda s: s.lower())


# ---------------- Live BG, PlasmaLogin, Diagnostics, About ----------------


def _live_bg_status() -> dict[str, Any]:
    raw = _send_daemon_cmd("status", timeout=0.8)
    live_info = None
    if raw and raw.startswith("ok "):
        try:
            live_info = json.loads(raw[3:]).get("live_wallpaper")
        except Exception:
            live_info = None
    _, live_stat = _proc_stats(r"/ronan-live-bg$")
    _, sway_stat = _proc_stats(r"^swaybg ")
    return {
        "daemon_online": raw is not None,
        "enabled": bool(live_info.get("enabled")) if isinstance(live_info, dict) else False,
        "paused": bool(live_info.get("paused")) if isinstance(live_info, dict) else False,
        "reason": str(live_info.get("reason", "—")) if isinstance(live_info, dict) else "Daemon Offline",
        "workspace_id": live_info.get("workspace_id", "—") if isinstance(live_info, dict) else "—",
        "live_stat": live_stat,
        "sway_stat": sway_stat,
    }


def _plasmalogin_status(cfg: dict[str, Any]) -> dict[str, Any]:
    active = str(cfg.get("appearance", {}).get("plasmalogin_ronan_profile", "minimal")).strip().lower()
    if PLM_PRESET_PATH.is_file():
        try:
            val = PLM_PRESET_PATH.read_text(encoding="utf-8").strip().lower()
            if val in ("minimal", "beast", "ranger"):
                active = val
        except OSError:
            pass
    if active not in ("minimal", "beast", "ranger"):
        active = "minimal"
    return {
        "active": active,
        "path": str(PLM_PRESET_PATH),
        "writable": os.access(PLM_PRESET_PATH, os.W_OK),
        "presets": [
            {
                "key": "minimal",
                "title": "Minimal Dragon (Baru)",
                "desc": "Kartu gelap modern non-RPG, jam besar + logo Arch polos, Now Playing (Lockscreen) & carousel sesi berlogo (PlasmaLogin)",
                "badge": "Crimson / Slate",
                "thumb": str(PLM_ASSETS_DIR / "character-rayin-minimal.png"),
            },
            {
                "key": "beast",
                "title": "Beast — Rayin (RPG Emas)",
                "desc": "Desain RPG lama: naga kuning bust-only, role Beast, medali roaring beast, kursor cakar emas-indigo",
                "badge": "RPG · Gold",
                "thumb": str(PLM_ASSETS_DIR / "character-rayin-beast.png"),
            },
            {
                "key": "ranger",
                "title": "Ranger — Ronan (RPG Hijau)",
                "desc": "Desain RPG lama: pemanah hijau-lime, role Ranger, medali busur, kursor kristal zamrud",
                "badge": "RPG · Emerald",
                "thumb": str(PLM_ASSETS_DIR / "character-ronan.png"),
            },
        ],
    }


def _discover_rollbacks() -> list[dict[str, str]]:
    items = []
    for kind, root in BACKUP_ROOTS:
        if not root.is_dir():
            continue
        for pat in ("rollback*.sh", "*/rollback*.sh"):
            for path_str in sorted(glob.glob(str(root / pat))):
                p = Path(path_str)
                if not p.is_file():
                    continue
                st = p.stat()
                dt = datetime.datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M")
                items.append({
                    "kind": kind,
                    "label": f"{p.parent.name}/{p.name}",
                    "mtime": dt,
                    "path": str(p),
                })
    return items


def _diagnostics() -> dict[str, Any]:
    qs_ok = _systemd_active("ronan-quickshell.service") or _proc_stats(r"/usr/bin/qs .* -p ")[0]
    services = [
        {"label": "User Shell Session", "target": "ronan-shell.service", "ok": _systemd_active("ronan-shell.service")},
        {"label": "Supervised Quickshell Host", "target": "ronan-quickshell.service", "ok": qs_ok},
        {"label": "Native Top Bar / Notif / OSD", "target": "quickshell (unified)", "ok": qs_ok},
        {"label": "Swaybg Static 8K Backdrop", "target": "swaybg", "ok": _proc_stats(r"^swaybg ")[0]},
        {"label": "Swayidle Lock / DPMS", "target": "swayidle", "ok": _proc_stats(r"^swayidle ")[0]},
        {"label": "Super Tap Listener", "target": "super-tap-grid.py", "ok": _proc_stats(r"/super-tap-grid\.py")[0]},
        {"label": "Hardware Power Service", "target": "ronan-power.service", "ok": _systemd_active("ronan-power.service", system=True)},
    ]
    return {"ok": True, "services": services, "rollbacks": _discover_rollbacks()}


def _system_about() -> dict[str, Any]:
    os_name = "Arch Linux"
    if Path("/etc/os-release").is_file():
        for line in Path("/etc/os-release").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("PRETTY_NAME="):
                os_name = line.split("=", 1)[1].strip().strip('"')
                break
    cpu_model = "Unknown"
    if Path("/proc/cpuinfo").is_file():
        for line in Path("/proc/cpuinfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("model name"):
                cpu_model = line.split(":", 1)[1].strip()
                break
    mem_total_gb = 0.0
    mem_avail_gb = 0.0
    if Path("/proc/meminfo").is_file():
        for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("MemTotal:"):
                mem_total_gb = int(line.split()[1]) / 1048576.0
            elif line.startswith("MemAvailable:"):
                mem_avail_gb = int(line.split()[1]) / 1048576.0
    secs = 0
    if Path("/proc/uptime").is_file():
        try:
            secs = int(float(Path("/proc/uptime").read_text().split()[0]))
        except Exception:
            pass
    d, rem = divmod(secs, 86400)
    h, rem = divmod(rem, 3600)
    m = rem // 60
    uptime = f"{d}d {h}h {m}m" if d else f"{h}h {m}m"
    _, niri_ver, _ = _run_text(["niri", "--version"], timeout=2.0)
    _, qs_ver, _ = _run_text(["qs", "--version"], timeout=2.0)
    gpu = "—"
    if shutil.which("lspci"):
        rc, out, _ = _run_text(["lspci"], timeout=2.5)
        if rc == 0:
            for line in out.splitlines():
                if "VGA compatible controller" in line or "Display controller" in line:
                    gpu = line.split(":", 2)[-1].strip()
                    break
    return {
        "os": os_name,
        "kernel": platform.release(),
        "hostname": platform.node(),
        "uptime": uptime,
        "cpu": cpu_model,
        "gpu": gpu,
        "ram": f"{mem_total_gb - mem_avail_gb:.1f} / {mem_total_gb:.1f} GiB",
        "niri_version": niri_ver.splitlines()[0] if niri_ver else "Niri",
        "qs_version": qs_ver.splitlines()[0] if qs_ver else "Quickshell",
        "cpu_temp": _read_cpu_temp(),
    }


def _list_wallpapers() -> tuple[list[str], list[dict[str, Any]]]:
    _add_scripts_path()
    import ronan_common

    dirs = [str(d) for d in ronan_common.load_wallpaper_dirs() if os.path.isdir(d)]
    cur_wp = os.path.realpath(ronan_common.get_current_wallpaper() or "")
    seen: set[str] = set()
    items: list[dict[str, Any]] = []
    for d in dirs:
        try:
            entries = sorted(os.listdir(d))
        except OSError:
            continue
        for fname in entries:
            p = os.path.join(d, fname)
            ext = os.path.splitext(fname)[1].lower()
            if ext not in IMAGE_EXTS or not os.path.isfile(p):
                continue
            rp = os.path.realpath(p)
            if rp in seen:
                continue
            seen.add(rp)
            items.append({
                "path": p,
                "name": fname,
                "dir": d,
                "dir_label": os.path.basename(d) or d,
                "active": rp == cur_wp,
            })
    return dirs, items


def _read_power_profile() -> str:
    if shutil.which("busctl"):
        rc, out, _ = _run_text(
            [
                "busctl",
                "--system",
                "get-property",
                "net.hadess.PowerProfiles",
                "/net/hadess/PowerProfiles",
                "net.hadess.PowerProfiles",
                "ActiveProfile",
            ],
            timeout=1.5,
        )
        if rc == 0 and out:
            m = re.search(r'"([^"]+)"', out)
            if m:
                return m.group(1).strip()
    if shutil.which("powerprofilesctl"):
        rc, out, _ = _run_text(["powerprofilesctl", "get"], timeout=2.0)
        if rc == 0:
            return out.strip()
    return ""


def _power_bundle() -> dict[str, Any]:
    _add_scripts_path()
    import shell_config

    pwr = shell_config.get_power_status()
    tdp = shell_config.get_tdp_status()
    return {
        "power_status": pwr,
        "tdp_status": tdp,
        "cpu_temp": _read_cpu_temp(),
        "power_profile": _read_power_profile(),
    }


# ---------------- Commands ----------------


def cmd_bootstrap() -> None:
    _add_scripts_path()
    import ronan_common
    import ronan_theme
    import shell_config

    cfg = shell_config.load_settings()
    active_theme = cfg.get("appearance", {}).get("theme") or ronan_theme.get_active_theme_id()
    themes = []
    for t in ronan_theme.list_themes():
        wp = t.get("wallpaper", "") or ""
        themes.append({
            "id": t["id"],
            "name": t["name"],
            "description": t.get("description", ""),
            "wallpaper": wp if (wp and os.path.isfile(wp)) else "",
            "wallpaper_name": os.path.basename(wp) if (wp and os.path.isfile(wp)) else "Keeps current wallpaper",
            "preview_colors": list(t.get("preview_colors", [])),
            "bg_deep": t.get("bg_deep", "#141210"),
            "accent": t.get("accent", "#f5bf56"),
        })
    accents = [{"name": n, "hex": h} for n, h in ronan_theme.get_accent_presets(active_theme)]
    cur_theme, cur_size = _get_cursor_settings()
    pap_color, pap_colors = _papirus_info()
    av = cfg.setdefault("avatar", {"source_path": str(HOME / ".face"), "format": "portrait", "anchor": "top"})
    face_path = str(HOME / ".face")
    av_preview = av.get("source_path") if (av.get("source_path") and os.path.isfile(av["source_path"])) else (face_path if os.path.isfile(face_path) else "")
    _out({
        "ok": True,
        "settings": cfg,
        "active_theme": active_theme,
        "themes": themes,
        "accent_presets": accents,
        "palette": _read_json(PALETTE_PATH, {}),
        "current_wallpaper": ronan_common.get_current_wallpaper() or "",
        "wallpaper_dirs": list(ronan_common.load_wallpaper_dirs()),
        "cursor_theme": cur_theme,
        "cursor_size": cur_size,
        "icon_theme": _get_icon_theme(),
        "papirus_color": pap_color,
        "papirus_colors": pap_colors,
        "avatar": {
            "source_path": av.get("source_path", ""),
            "format": av.get("format", "portrait"),
            "anchor": av.get("anchor", "top"),
            "preview": av_preview,
        },
        "plasmalogin": _plasmalogin_status(cfg),
        "niri": _parse_niri_config(),
        "dnd": _read_dnd(),
        "font_name": _read_gsetting("org.gnome.desktop.interface", "font-name", "Adwaita Sans 11"),
        "mono_font_name": _read_gsetting("org.gnome.desktop.interface", "monospace-font-name", "Departure Mono 10"),
        "color_scheme": _read_gsetting("org.gnome.desktop.interface", "color-scheme", "prefer-dark"),
        "power": _power_bundle(),
        "live_bg": _live_bg_status(),
        "displays": _list_displays(),
        "about": _system_about(),
    })


def cmd_pins() -> None:
    _add_scripts_path()
    import ronan_common

    pins = ronan_common.load_pins()
    cat = ronan_common.AppCatalog()
    pin_items = []
    for did in pins:
        app = cat.resolve_desktop_id(did)
        name = (app.get_display_name() or app.get_name()) if app else did
        pin_items.append({"id": did, "name": name})
    pin_set = set(pins)
    avail = []
    try:
        from gi.repository import Gio
        for ai in Gio.AppInfo.get_all():
            try:
                if not ai.should_show():
                    continue
                did = ai.get_id()
                if not did or did in pin_set:
                    continue
                name = ai.get_display_name() or ai.get_name() or did
                avail.append({"id": did, "name": name})
            except Exception:
                continue
        avail.sort(key=lambda x: x["name"].lower())
    except Exception:
        pass
    _out({"ok": True, "pins": pin_items, "available": avail})


def main(argv: list[str]) -> None:
    if len(argv) < 2:
        _fail("Missing command")
        return
    cmd = argv[1]
    args = argv[2:]

    try:
        if cmd == "bootstrap":
            cmd_bootstrap()
            return
        if cmd == "wallpapers":
            dirs, items = _list_wallpapers()
            _out({"ok": True, "dirs": dirs, "items": items})
            return
        if cmd == "cursors":
            cur_t, cur_s = _get_cursor_settings()
            pap_color, pap_colors = _papirus_info()
            _out({
                "ok": True,
                "active_theme": cur_t,
                "active_size": cur_s,
                "active_icon": _get_icon_theme(),
                "papirus_color": pap_color,
                "papirus_colors": pap_colors,
                "cursors": _discover_cursors(),
                "icons": _discover_icon_themes(),
                "fonts": _discover_fonts(),
            })
            return
        if cmd == "pins":
            cmd_pins()
            return
        if cmd == "plugins":
            _add_scripts_path()
            import plugin_manager
            _out({"ok": True, "plugins": plugin_manager.list_plugins()})
            return
        if cmd == "diagnostics":
            _out(_diagnostics())
            return
        if cmd == "keybinds":
            _out({"ok": True, "binds": _parse_keybinds()})
            return
        if cmd == "power-status":
            _out({"ok": True, **_power_bundle()})
            return
        if cmd == "live-bg-status":
            _out({"ok": True, "live_bg": _live_bg_status()})
            return
        if cmd == "displays":
            _out({"ok": True, "displays": _list_displays()})
            return

        # ---- Mutations ----
        if cmd == "apply-wallpaper":
            if not args:
                return _fail("Missing wallpaper path")
            _add_scripts_path()
            import ronan_common
            ronan_common.apply_wallpaper(args[0])
            _out({"ok": True, "path": args[0], "palette": _read_json(PALETTE_PATH, {})})
            return

        if cmd == "random-wallpaper":
            _, items = _list_wallpapers()
            if not items:
                return _fail("No wallpapers found")
            choice = random.choice(items)["path"]
            _add_scripts_path()
            import ronan_common
            ronan_common.apply_wallpaper(choice)
            _out({"ok": True, "path": choice, "name": os.path.basename(choice), "palette": _read_json(PALETTE_PATH, {})})
            return

        if cmd == "add-wp-folder":
            if not shutil.which("zenity"):
                return _fail("zenity not installed")
            rc, folder, _ = _run_text(["zenity", "--file-selection", "--directory", "--title=Choose Wallpaper Folder"], timeout=120.0)
            if rc != 0 or not folder:
                return _out({"ok": False, "cancelled": True})
            _add_scripts_path()
            import ronan_common
            ronan_common.add_wallpaper_dir(folder)
            dirs, items = _list_wallpapers()
            _out({"ok": True, "added": folder, "dirs": dirs, "items": items})
            return

        if cmd == "apply-theme":
            if not args:
                return _fail("Missing theme id")
            _add_scripts_path()
            import ronan_theme
            import shell_config
            applied = ronan_theme.apply_theme(args[0], notify=False)
            cfg = shell_config.load_settings()
            _out({
                "ok": True,
                "active_theme": cfg.get("appearance", {}).get("theme", args[0]),
                "theme_name": applied.get("name", args[0]) if isinstance(applied, dict) else args[0],
                "settings": cfg,
                "accent_presets": [{"name": n, "hex": h} for n, h in ronan_theme.get_accent_presets(args[0])],
                "palette": _read_json(PALETTE_PATH, {}),
            })
            return

        if cmd == "next-theme":
            _add_scripts_path()
            import ronan_theme
            import shell_config
            themes = ronan_theme.list_themes()
            ids = [t["id"] for t in themes]
            cfg = shell_config.load_settings()
            cur = cfg.get("appearance", {}).get("theme") or ronan_theme.get_active_theme_id()
            nxt = ids[(ids.index(cur) + 1) % len(ids)] if cur in ids else (ids[0] if ids else cur)
            applied = ronan_theme.apply_theme(nxt, notify=False)
            cfg = shell_config.load_settings()
            _out({
                "ok": True,
                "active_theme": nxt,
                "theme_name": applied.get("name", nxt) if isinstance(applied, dict) else nxt,
                "settings": cfg,
                "accent_presets": [{"name": n, "hex": h} for n, h in ronan_theme.get_accent_presets(nxt)],
                "palette": _read_json(PALETTE_PATH, {}),
            })
            return

        if cmd == "set-accent":
            if len(args) < 2:
                return _fail("Usage: set-accent <name> <hex>")
            _add_scripts_path()
            import ronan_theme
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault("appearance", {})["accent_name"] = args[0]
            cfg["appearance"]["accent"] = args[1]
            shell_config.save_settings(cfg)
            ronan_theme.reload_shell_daemons(cfg)
            _out({"ok": True, "settings": cfg})
            return

        if cmd == "reset-defaults":
            _add_scripts_path()
            import ronan_theme
            import shell_config
            cfg = copy.deepcopy(shell_config.DEFAULT_SETTINGS)
            shell_config.save_settings(cfg)
            ronan_theme.apply_theme(cfg["appearance"]["theme"], notify=False)
            cfg = shell_config.load_settings()
            shell_config.apply_all(cfg)
            _out({"ok": True, "settings": cfg, "palette": _read_json(PALETTE_PATH, {})})
            return

        if cmd == "set-setting":
            if len(args) < 3:
                return _fail("Usage: set-setting <section> <key> <json_val>")
            section, key, raw_val = args[0], args[1], args[2]
            val = json.loads(raw_val)
            _add_scripts_path()
            import ronan_common
            import ronan_theme
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault(section, {})[key] = val
            shell_config.save_settings(cfg)
            if section == "bar":
                shell_config.apply_bar_settings(cfg)
                shell_config.apply_dock_settings(cfg)
                shell_config.apply_widgets_settings(cfg)
            elif section == "dock":
                shell_config.apply_dock_settings(cfg)
                shell_config.apply_widgets_settings(cfg)
            elif section == "widgets":
                if key == "style":
                    if not ronan_common.send_daemon_cmd("reload-theme"):
                        shell_config.apply_widgets_settings(cfg)
                else:
                    shell_config.apply_widgets_settings(cfg)
            elif section == "idle":
                shell_config.apply_idle_settings(cfg)
            elif section == "appearance":
                if key == "bar_opacity":
                    shell_config.apply_bar_settings(cfg)
                elif key == "dock_opacity":
                    shell_config.apply_dock_settings(cfg)
                elif key == "widget_opacity":
                    if not ronan_common.send_daemon_cmd("reload-theme"):
                        shell_config.apply_widgets_settings(cfg)
                elif key == "live_wallpaper":
                    ronan_common.send_daemon_cmd("reload-theme")
                elif key == "live2d_alpine":
                    if not val:
                        theme_id = str(cfg.get("appearance", {}).get("theme") or "alpine-mechanic")
                        fallback_wp = ""
                        theme_json = CONFIG_DIR / "themes" / f"{theme_id}.json"
                        if theme_json.is_file():
                            try:
                                tdata = json.loads(theme_json.read_text(encoding="utf-8"))
                                wp_cand = str(tdata.get("wallpaper") or "")
                                if wp_cand and os.path.isfile(wp_cand):
                                    fallback_wp = wp_cand
                            except (OSError, ValueError):
                                pass
                        if not fallback_wp:
                            cand = HOME / "Pictures" / "Wallpapers" / "12-alpine-mechanic-8K.png"
                            if cand.is_file():
                                fallback_wp = str(cand)
                        if fallback_wp:
                            rc_sw, sw_out, _ = _run_text(
                                ["pgrep", "-u", str(os.getuid()), "-af", r"^swaybg "],
                                timeout=2.0,
                            )
                            if rc_sw != 0 or fallback_wp not in sw_out:
                                ronan_common.apply_wallpaper(fallback_wp, animate=False)
                    qs_dir = str(CONFIG_DIR / "quickshell")
                    _run_text(
                        ["/usr/bin/qs", "-p", qs_dir, "ipc", "call", "live2d-alpine", "reload"],
                        timeout=2.0,
                    )
                elif key == "eye_tracker":
                    qs_dir = str(CONFIG_DIR / "quickshell")
                    _run_text(
                        ["/usr/bin/qs", "-p", qs_dir, "ipc", "call", "eye-tracker", "setEnabled", "true" if val else "false"],
                        timeout=2.0,
                    )
                elif key == "snow_fx":
                    qs_dir = str(CONFIG_DIR / "quickshell")
                    _run_text(
                        ["/usr/bin/qs", "-p", qs_dir, "ipc", "call", "snow-fx", "setEnabled", "true" if val else "false"],
                        timeout=2.0,
                    )
                elif key in ("snow_intensity", "snow_avoid_center"):
                    qs_dir = str(CONFIG_DIR / "quickshell")
                    _run_text(
                        ["/usr/bin/qs", "-p", qs_dir, "ipc", "call", "snow-fx", "reload"],
                        timeout=2.0,
                    )
            _out({"ok": True, "settings": cfg})
            return

        if cmd == "set-papirus-color":
            if not args:
                return _fail("Missing papirus color")
            _add_scripts_path()
            import papirus_icon_manager
            import shell_config

            res = papirus_icon_manager.set_papirus_color(args[0], apply_global=True, clear_caches=True)
            cfg = shell_config.load_settings()
            cfg.setdefault("appearance", {})["papirus_folder_color"] = res["color"]
            shell_config.save_settings(cfg)
            _out({"ok": True, "icon_theme": res["icon_theme"], "color": res["color"], "settings": cfg})
            return

        if cmd == "apply-cursor":
            if len(args) < 2:
                return _fail("Usage: apply-cursor <name> <size>")
            ok, msg = _apply_cursor_global(args[0], int(round(float(args[1]))))
            _out({"ok": ok, "message": msg, "cursor_theme": args[0], "cursor_size": int(round(float(args[1])))})
            return

        if cmd == "apply-icon-theme":
            if not args:
                return _fail("Missing icon theme")
            _apply_icon_theme(args[0])
            _out({"ok": True, "icon_theme": args[0]})
            return

        if cmd == "avatar-pick":
            if not shutil.which("zenity"):
                return _fail("zenity not installed")
            rc, path, _ = _run_text(
                ["zenity", "--file-selection", "--title=Select Avatar Image", "--file-filter=Images | *.png *.jpg *.jpeg *.webp"],
                timeout=120.0,
            )
            if rc != 0 or not path:
                return _out({"ok": False, "cancelled": True})
            _add_scripts_path()
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault("avatar", {})["source_path"] = path
            shell_config.save_settings(cfg)
            _out({"ok": True, "source_path": path, "preview": path})
            return

        if cmd == "avatar-set":
            if len(args) < 2:
                return _fail("Usage: avatar-set <format> <anchor>")
            _add_scripts_path()
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault("avatar", {})["format"] = args[0]
            cfg["avatar"]["anchor"] = args[1]
            shell_config.save_settings(cfg)
            _out({"ok": True, "avatar": cfg["avatar"]})
            return

        if cmd == "avatar-apply":
            _add_scripts_path()
            import avatar_manager
            import shell_config
            cfg = shell_config.load_settings()
            av = cfg.get("avatar", {})
            src = av.get("source_path") or str(HOME / ".face")
            fmt = av.get("format", "portrait")
            anchor = av.get("anchor", "top")
            res = avatar_manager.apply_avatar(src, fmt=fmt, anchor=anchor, sync_system=True, use_pkexec=True)
            _out({"ok": True, **res})
            return

        if cmd == "plasmalogin-set":
            if not args or args[0] not in ("minimal", "beast", "ranger"):
                return _fail("Invalid preset")
            preset = args[0]
            try:
                PLM_PRESET_PATH.write_text(preset + "\n", encoding="utf-8")
            except OSError:
                parent = PLM_PRESET_PATH.parent
                if os.access(parent, os.W_OK):
                    fd, tmp = tempfile.mkstemp(prefix=".ronan-preset-", dir=str(parent))
                    with os.fdopen(fd, "w", encoding="utf-8") as fh:
                        fh.write(preset + "\n")
                    os.chmod(tmp, 0o644)
                    os.replace(tmp, PLM_PRESET_PATH)
                else:
                    return _fail(f"Cannot write {PLM_PRESET_PATH}")
            _add_scripts_path()
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault("appearance", {})["plasmalogin_ronan_profile"] = preset
            shell_config.save_settings(cfg)
            # Regenerate Lockscreen assets immediately so Lockscreen + PlasmaLogin stay synced
            lock_script = SCRIPTS_DIR / "render-lock-hud.py"
            if lock_script.is_file():
                try:
                    subprocess.run(
                        ["/usr/bin/python3", str(lock_script), "--prepare", "--force"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        timeout=12.0,
                    )
                except Exception:
                    pass
            _out({"ok": True, "plasmalogin": _plasmalogin_status(cfg)})
            return

        if cmd == "live-bg-toggle":
            on = bool(args and args[0] in ("1", "true", "on"))
            _add_scripts_path()
            import ronan_common
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault("appearance", {})["live_wallpaper"] = on
            shell_config.save_settings(cfg)
            ronan_common.send_daemon_cmd("reload-theme")
            _out({"ok": True, "enabled": on, "live_bg": _live_bg_status()})
            return

        if cmd == "live-bg-restart":
            subprocess.run(["pkill", "-x", "ronan-live-bg"], stderr=subprocess.DEVNULL)
            _send_daemon_cmd("reload-theme")
            _out({"ok": True, "live_bg": _live_bg_status()})
            return

        if cmd == "pin-move":
            if len(args) < 2:
                return _fail("Usage: pin-move <idx> <delta>")
            idx, delta = int(args[0]), int(args[1])
            _add_scripts_path()
            import ronan_common
            pins = ronan_common.load_pins()
            nxt = idx + delta
            if 0 <= idx < len(pins) and 0 <= nxt < len(pins):
                pins[idx], pins[nxt] = pins[nxt], pins[idx]
                ronan_common.save_pins(pins, notify_dock=True)
            cmd_pins()
            return

        if cmd == "pin-remove":
            if not args:
                return _fail("Missing desktop_id")
            _add_scripts_path()
            import ronan_common
            pins = [p for p in ronan_common.load_pins() if p != args[0]]
            ronan_common.save_pins(pins, notify_dock=True)
            cmd_pins()
            return

        if cmd == "pin-add":
            if not args:
                return _fail("Missing desktop_id")
            _add_scripts_path()
            import ronan_common
            pins = ronan_common.load_pins()
            if args[0] not in pins:
                pins.append(args[0])
                ronan_common.save_pins(pins, notify_dock=True)
            cmd_pins()
            return

        if cmd == "niri-set":
            if len(args) < 2:
                return _fail("Usage: niri-set <param> <val>")
            ok, msg = _set_niri_param(args[0], args[1])
            _out({"ok": ok, "message": msg, "niri": _parse_niri_config()})
            return

        if cmd == "display-scale":
            if len(args) < 2:
                return _fail("Usage: display-scale <output> <scale>")
            rc, out, err = _run_text(["niri", "msg", "output", args[0], "scale", str(args[1])], timeout=4.0)
            _out({"ok": rc == 0, "message": err or out or "ok", "displays": _list_displays()})
            return

        if cmd == "dnd-set":
            on = bool(args and args[0] in ("1", "true", "on"))
            _write_dnd(on)
            _out({"ok": True, "dnd": on})
            return

        if cmd == "lock-now":
            subprocess.Popen([str(SCRIPTS_DIR / "lockscreen.sh")], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            _out({"ok": True})
            return

        if cmd == "dpms-off":
            subprocess.Popen(["niri", "msg", "action", "power-off-monitors"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            _out({"ok": True})
            return

        if cmd == "tdp-toggle":
            on = bool(args and args[0] in ("1", "true", "on"))
            _add_scripts_path()
            import shell_config
            cfg = shell_config.load_settings()
            cfg.setdefault("tdp", {})["enabled"] = on
            shell_config.save_settings(cfg)
            if on:
                shell_config.start_tdp_daemon(cfg)
            else:
                shell_config.stop_tdp_daemon(cfg)
            _out({"ok": True, **_power_bundle()})
            return

        if cmd == "install-power-service":
            _add_scripts_path()
            import shell_config
            ok = shell_config.install_power_service()
            _out({"ok": bool(ok), **_power_bundle()})
            return

        if cmd == "power-profile":
            if not args or args[0] not in ("power-saver", "balanced", "performance"):
                return _fail("Invalid power profile")
            if not shutil.which("powerprofilesctl"):
                return _fail("powerprofilesctl not installed")
            rc, out, err = _run_text(["powerprofilesctl", "set", args[0]], timeout=4.0)
            _out({"ok": rc == 0, "message": err or out or "ok", **_power_bundle()})
            return

        if cmd == "system-font":
            if not args:
                return _fail("Missing font")
            _run_text(["gsettings", "set", "org.gnome.desktop.interface", "font-name", args[0]])
            _out({"ok": True, "font_name": args[0]})
            return

        if cmd == "system-mono-font":
            if not args:
                return _fail("Missing mono font")
            _run_text(["gsettings", "set", "org.gnome.desktop.interface", "monospace-font-name", args[0]])
            _out({"ok": True, "mono_font_name": args[0]})
            return

        if cmd == "color-scheme":
            if not args or args[0] not in ("prefer-dark", "default"):
                return _fail("Invalid color scheme")
            _run_text(["gsettings", "set", "org.gnome.desktop.interface", "color-scheme", args[0]])
            _out({"ok": True, "color_scheme": args[0]})
            return

        if cmd == "plugin-toggle":
            if len(args) < 2:
                return _fail("Usage: plugin-toggle <id> <0|1>")
            _add_scripts_path()
            import plugin_manager
            plugin_manager.set_plugin_enabled(args[0], args[1] in ("1", "true", "on"))
            _out({"ok": True, "plugins": plugin_manager.list_plugins()})
            return

        if cmd == "plugin-run":
            if not args:
                return _fail("Missing plugin id")
            _add_scripts_path()
            import plugin_manager
            plugin_manager.run_plugin(args[0])
            _out({"ok": True})
            return

        if cmd == "plugin-remove":
            if not args:
                return _fail("Missing plugin id")
            _add_scripts_path()
            import plugin_manager
            plugin_manager.remove_plugin(args[0])
            _out({"ok": True, "plugins": plugin_manager.list_plugins()})
            return

        if cmd == "plugin-install":
            if not args:
                return _fail("Missing source")
            _add_scripts_path()
            import plugin_manager
            installed = plugin_manager.install_plugin(args[0])
            name = installed.get("name", args[0]) if isinstance(installed, dict) else str(installed)
            _out({"ok": True, "installed": name, "plugins": plugin_manager.list_plugins()})
            return

        if cmd == "plugin-scaffold":
            if len(args) < 1:
                return _fail("Usage: plugin-scaffold <name> [type] [desc]")
            _add_scripts_path()
            import plugin_manager
            name = args[0]
            ptype = args[1] if len(args) > 1 else "bar-module"
            desc = args[2] if len(args) > 2 else ""
            plugin_manager.scaffold_plugin(name, ptype=ptype, description=desc)
            _out({"ok": True, "plugins": plugin_manager.list_plugins()})
            return

        if cmd == "plugin-browse":
            if not shutil.which("zenity"):
                return _fail("zenity not installed")
            rc, path, _ = _run_text(["zenity", "--file-selection", "--title=Select Plugin Archive or Folder"], timeout=120.0)
            if rc != 0 or not path:
                return _out({"ok": False, "cancelled": True})
            _out({"ok": True, "path": path})
            return

        if cmd == "create-snapshot":
            ts = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
            dest = WORKSPACE_ROOT / "theme-backups" / f"manual-{ts}"
            dest.mkdir(parents=True, exist_ok=True)
            for src in (SETTINGS_PATH, NIRI_CONFIG, HOME / ".config/gtk-3.0/settings.ini", HOME / ".config/gtk-4.0/settings.ini"):
                if src.is_file():
                    shutil.copy2(src, dest / src.name)
            _out({"ok": True, "snapshot": str(dest)})
            return

        if cmd == "run-rollback":
            if not args or not os.path.isfile(args[0]):
                return _fail("Rollback script not found")
            rc, out, err = _run_text(["/bin/sh", args[0]], timeout=30.0)
            _out({"ok": rc == 0, "message": (err or out or "Rollback complete")[:240]})
            return

        if cmd == "validate-niri":
            rc, out, err = _run_text(["niri", "validate", "-c", str(NIRI_CONFIG)], timeout=5.0)
            _out({"ok": rc == 0, "message": err or out or "Configuration valid"})
            return

        if cmd == "reload-niri":
            rc, out, err = _run_text(["niri", "msg", "action", "load-config-file"], timeout=5.0)
            _out({"ok": rc == 0, "message": err or out or "Niri reloaded"})
            return

        if cmd == "restart-quickshell":
            unit = "ronan-quickshell.service"
            _, state, _ = _run_text(["systemctl", "--user", "show", unit, "-p", "LoadState", "--value"], timeout=2.0)
            if state.strip() == "loaded":
                rc, _, err = _run_text(["systemctl", "--user", "restart", "--no-block", unit], timeout=3.0)
                _out({"ok": rc == 0, "message": err.strip()})
                return
            qs_dir = str(CONFIG_DIR / "quickshell")
            rc, out, _ = _run_text(["pgrep", "-u", str(os.getuid()), "-f", f"^/usr/bin/qs -p {qs_dir}$"], timeout=2.0)
            if rc == 0 and out:
                for pid in out.splitlines():
                    try:
                        os.kill(int(pid.strip()), signal.SIGTERM)
                    except Exception:
                        pass
            subprocess.Popen(
                ["sh", "-c", f"sleep 0.6 && systemd-run --user --unit=ronan-qs-host-live /usr/bin/qs -p '{qs_dir}'"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            _out({"ok": True})
            return

        if cmd == "restart-shell":
            subprocess.Popen(["systemctl", "--user", "restart", "ronan-shell.service"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            _out({"ok": True})
            return

        if cmd == "clear-caches":
            removed = 0
            for sub in ("cursor-previews",):
                d = CACHE_DIR / sub
                if d.is_dir():
                    for f in d.iterdir():
                        try:
                            f.unlink()
                            removed += 1
                        except OSError:
                            pass
            _out({"ok": True, "removed": removed})
            return

        if cmd == "open-path":
            if not args:
                return _fail("Missing path")
            subprocess.Popen(["xdg-open", args[0]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            _out({"ok": True})
            return

        if cmd == "launch":
            if not args or args[0] not in LAUNCHER_SCRIPTS:
                return _fail(f"Unknown launcher: {args[0] if args else ''}")
            subprocess.Popen(LAUNCHER_SCRIPTS[args[0]], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
            _out({"ok": True})
            return

        _fail(f"Unknown command: {cmd}")
    except Exception as exc:
        _fail(str(exc))


if __name__ == "__main__":
    main(sys.argv)
