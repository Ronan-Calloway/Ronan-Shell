#!/usr/bin/env python3
"""Lightweight JSON telemetry snapshot for Quickshell Desktop Widgets."""

import datetime
import glob
import json
import os
import shutil
import socket
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(HOME, ".cache", "ronan-shell")
RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
os.makedirs(RUNTIME_DIR, exist_ok=True)


def _read_text(path, default=""):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return default


def _read_cpu():
    prev_path = os.path.join(RUNTIME_DIR, "qs-widgets-cpu.prev")
    line = _read_text("/proc/stat").splitlines()[0]
    parts = [int(x) for x in line.split()[1:9]]
    total = sum(parts)
    idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
    pct = 0.0
    prev = _read_text(prev_path)
    if prev:
        try:
            pt, pi = [int(x) for x in prev.split()]
            dt = total - pt
            di = idle - pi
            if dt > 0:
                pct = max(0.0, min(100.0, 100.0 * (dt - di) / dt))
        except ValueError:
            pass
    try:
        with open(prev_path, "w", encoding="utf-8") as fh:
            fh.write(f"{total} {idle}\n")
    except OSError:
        pass
    return round(pct, 1)


def _read_gpu():
    for p in sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
        val = _read_text(p)
        if val.isdigit():
            return float(val)
    return 0.0


def _read_temp():
    for lbl in sorted(glob.glob("/sys/class/hwmon/hwmon*/temp*_label")):
        if _read_text(lbl).lower() in ("tctl", "package id 0", "tdie"):
            raw = _read_text(lbl[:-6] + "_input")
            if raw.isdigit() and int(raw) > 0:
                return round(int(raw) / 1000.0)
    for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        if _read_text(os.path.join(hw, "name")) in ("k10temp", "zenpower", "coretemp"):
            raw = _read_text(os.path.join(hw, "temp1_input"))
            if raw.isdigit() and int(raw) > 0:
                return round(int(raw) / 1000.0)
    for tz in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        tname = _read_text(os.path.join(tz, "type"))
        if tname in ("x86_pkg_temp", "k10temp", "coretemp", "Tctl", "acpitz"):
            raw = _read_text(os.path.join(tz, "temp"))
            if raw.isdigit() and int(raw) > 0:
                return round(int(raw) / 1000.0)
    return 0


def _read_mem():
    info = {}
    for line in _read_text("/proc/meminfo").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            parts = v.strip().split()
            if parts and parts[0].isdigit():
                info[k] = int(parts[0])
    total_kb = info.get("MemTotal", 1)
    avail_kb = info.get("MemAvailable", total_kb)
    used_kb = max(0, total_kb - avail_kb)
    pct = round(100.0 * used_kb / total_kb, 1) if total_kb else 0.0
    return pct, round(used_kb / 1048576.0, 1), round(total_kb / 1048576.0, 1)


def _read_bat():
    for d in sorted(glob.glob("/sys/class/power_supply/BAT*")):
        cap = _read_text(os.path.join(d, "capacity"))
        status = _read_text(os.path.join(d, "status"))
        if cap.isdigit():
            return int(cap), status
    return 100, "Full"


def _read_uptime():
    raw = _read_text("/proc/uptime").split()
    secs = int(float(raw[0])) if raw else 0
    h = secs // 3600
    m = (secs % 3600) // 60
    if h >= 24:
        d = h // 24
        h = h % 24
        return f"up {d}d {h}h"
    return f"up {h}h {m}m" if h else f"up {m}m"


def _read_disk():
    st = os.statvfs("/")
    total = st.f_blocks * st.f_frsize
    free = st.f_bavail * st.f_frsize
    used = max(0, total - free)
    pct = round(100.0 * used / total, 1) if total else 0.0
    return round(used / (1024 ** 3)), round(total / (1024 ** 3)), pct


def _read_swaps():
    z_used = z_tot = s_used = s_tot = 0
    for line in _read_text("/proc/swaps").splitlines()[1:]:
        parts = line.split()
        if len(parts) < 4:
            continue
        try:
            tot = int(parts[2])
            used = int(parts[3])
        except ValueError:
            continue
        if "zram" in parts[0]:
            z_tot += tot
            z_used += used
        else:
            s_tot += tot
            s_used += used
    z_pct = round(100.0 * z_used / z_tot, 1) if z_tot > 0 else 0.0
    s_pct = round(100.0 * s_used / s_tot, 1) if s_tot > 0 else 0.0
    return z_pct, s_pct, (z_tot > 0), (s_tot > 0)


def _fmt_rate(bps):
    if bps < 1024:
        return f"{int(bps)} B/s"
    if bps < 1024 ** 2:
        return f"{bps / 1024:.0f} KB/s"
    return f"{bps / (1024 ** 2):.1f} MB/s"


def _read_net():
    ip_addr = "Offline"
    iface = ""
    try:
        out = subprocess.check_output(["ip", "route", "show", "default"], text=True, stderr=subprocess.DEVNULL)
        tokens = out.split()
        if "dev" in tokens:
            iface = tokens[tokens.index("dev") + 1]
            ip_out = subprocess.check_output(["ip", "-4", "addr", "show", "dev", iface], text=True, stderr=subprocess.DEVNULL)
            for line in ip_out.splitlines():
                line = line.strip()
                if line.startswith("inet "):
                    ip_addr = line.split()[1].split("/")[0]
                    break
    except (OSError, subprocess.SubprocessError):
        pass

    rx_bytes = 0
    tx_bytes = 0
    for line in _read_text("/proc/net/dev").splitlines()[2:]:
        if ":" not in line:
            continue
        name, data = line.split(":", 1)
        name = name.strip()
        if name == "lo" or (iface and name != iface):
            continue
        cols = data.split()
        if len(cols) >= 10:
            rx_bytes += int(cols[0])
            tx_bytes += int(cols[8])

    now = time.monotonic()
    prev_path = os.path.join(RUNTIME_DIR, "qs-widgets-net.prev")
    rx_rate = 0.0
    tx_rate = 0.0
    prev = _read_text(prev_path)
    if prev:
        try:
            pt, prx, ptx = [float(x) for x in prev.split()]
            dt = now - pt
            if dt > 0.05:
                rx_rate = max(0.0, (rx_bytes - prx) / dt)
                tx_rate = max(0.0, (tx_bytes - ptx) / dt)
        except ValueError:
            pass
    try:
        with open(prev_path, "w", encoding="utf-8") as fh:
            fh.write(f"{now} {rx_bytes} {tx_bytes}\n")
    except OSError:
        pass
    return ip_addr, _fmt_rate(rx_rate), _fmt_rate(tx_rate)


def _read_procs():
    procs = []
    my_pid = os.getpid()
    try:
        out = subprocess.check_output(
            ["ps", "-eo", "pid=,pcpu=,pmem=,comm=", "--sort=-pcpu"],
            text=True,
            stderr=subprocess.DEVNULL,
        )
        for line in out.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 3)
            if len(parts) < 4:
                continue
            pid_s, cpu_s, mem_s, comm = parts
            if pid_s.isdigit() and int(pid_s) == my_pid:
                continue
            if comm in ("ps", "telemetry.py"):
                continue
            procs.append({
                "name": comm[:18],
                "cpu": float(cpu_s),
                "mem": float(mem_s),
            })
            if len(procs) >= 4:
                break
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return procs


def _resolve_db_icon(name):
    low = name.lower()
    candidates = []
    if "ubuntu" in low:
        candidates = [
            os.path.join(HOME, ".local/share/icons/Colorful-Dark-Icons/apps/48/distributor-logo-ubuntu.svg"),
            "/usr/share/icons/Papirus/64x64/apps/distributor-logo-ubuntu.svg",
        ]
    elif "fedora" in low or "blue" in low:
        candidates = [
            os.path.join(HOME, ".local/share/icons/Colorful-Dark-Icons/apps/48/distributor-logo-fedora.svg"),
            "/usr/share/icons/Papirus/64x64/apps/distributor-logo-fedora.svg",
        ]
    elif "suse" in low:
        candidates = [
            os.path.join(HOME, ".local/share/icons/Colorful-Dark-Icons/apps/48/distributor-logo-opensuse.svg"),
            "/usr/share/icons/Papirus/64x64/apps/distributor-logo-opensuse.svg",
        ]
    elif "alma" in low:
        candidates = [
            os.path.join(HOME, ".local/share/icons/Colorful-Dark-Icons/apps/48/distributor-logo-rhel.svg"),
            "/usr/share/icons/Papirus/64x64/apps/distributor-logo-rhel.svg",
        ]
    for c in candidates:
        if os.path.isfile(c):
            return "file://" + c
    return ""


def _read_dbs():
    path = os.path.join(CACHE_DIR, "db-list-cache.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, list):
            return []
        res = []
        for db in data[:4]:
            cname = db.get("name", "")
            if not cname:
                continue
            res.append({
                "name": cname,
                "up": bool(db.get("up", False)),
                "root": bool(db.get("root", False)),
                "status": db.get("status", "Stopped"),
                "icon": _resolve_db_icon(cname),
            })
        return res
    except (OSError, ValueError):
        return []


def _read_weather():
    path = os.path.join(CACHE_DIR, "weather-golden.json")
    try:
        with open(path, "r", encoding="utf-8") as fh:
            w = json.load(fh)
        return {
            "temp_c": w.get("temp_c", ""),
            "desc": w.get("desc", ""),
            "location": w.get("location", ""),
        }
    except (OSError, ValueError):
        return {"temp_c": "", "desc": "", "location": ""}


def _read_holiday():
    today = datetime.date.today()
    for yr in (today.year, today.year + 1):
        cf = os.path.join(CACHE_DIR, "id-holidays", f"{yr}.json")
        if os.path.isfile(cf):
            try:
                with open(cf, "r", encoding="utf-8") as fh:
                    rows = json.load(fh)
                best = None
                for row in rows:
                    ds = row.get("holiday_date") or row.get("date") or ""
                    name = row.get("holiday_name") or row.get("name") or ""
                    if not ds or not name:
                        continue
                    try:
                        dt = datetime.date.fromisoformat(ds[:10])
                    except ValueError:
                        continue
                    diff = (dt - today).days
                    if diff >= 0 and (best is None or diff < best[0]):
                        best = (diff, name)
                if best:
                    d, name = best
                    return {"name": name, "days": "TODAY" if d == 0 else f"IN {d}D"}
            except (OSError, ValueError):
                pass
    fallback = [
        (12, 25, "Hari Raya Natal"),
        (1, 1, "Tahun Baru Masehi"),
    ]
    best = None
    for m, d, name in fallback:
        for yr in (today.year, today.year + 1):
            dt = datetime.date(yr, m, d)
            diff = (dt - today).days
            if diff >= 0 and (best is None or diff < best[0]):
                best = (diff, name)
    if best:
        d, name = best
        return {"name": name, "days": "TODAY" if d == 0 else f"IN {d}D"}
    return {"name": "", "days": ""}


BROWSER_PLAYERS = (
    "firefox", "chromium", "chrome", "brave", "vivaldi",
    "zen", "firedragon", "librewolf", "edge", "opera",
)


def _friendly_player_label(raw):
    low = raw.lower()
    if "spotify" in low:
        return "Spotify"
    if "mpv" in low:
        return "MPV"
    if "vlc" in low:
        return "VLC"
    if any(b in low for b in BROWSER_PLAYERS):
        try:
            url = subprocess.check_output(
                ["playerctl", "-p", raw, "metadata", "--format", "{{xesam:url}}"],
                text=True, stderr=subprocess.DEVNULL
            ).strip().lower()
            if "youtube" in url or "youtu.be" in url:
                return "YouTube"
            if "soundcloud" in url:
                return "SoundCloud"
            if "spotify" in url:
                return "Spotify Web"
        except (OSError, subprocess.SubprocessError):
            pass
        base = raw.split(".", 1)[0]
        return base.capitalize()
    base = raw.split(".", 1)[0]
    return base.replace("_", " ").replace("-", " ").title()


def _list_players():
    if not shutil.which("playerctl"):
        return []
    try:
        raw_list = [p.strip() for p in subprocess.check_output(["playerctl", "-l"], text=True, stderr=subprocess.DEVNULL).splitlines() if p.strip()]
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    seen_labels = {}
    for raw in raw_list:
        lbl = _friendly_player_label(raw)
        if lbl in seen_labels:
            seen_labels[lbl] += 1
            lbl_disp = f"{lbl} {seen_labels[lbl]}"
        else:
            seen_labels[lbl] = 1
            lbl_disp = lbl
        out.append({"id": raw, "label": lbl_disp})
    return out


def _pick_player(source, players_info):
    if not players_info:
        return "", ""
    players = [x["id"] for x in players_info]
    labels = {x["id"]: x["label"] for x in players_info}
    # Exact player match (1-click from dynamic switcher)
    if source in labels:
        return source, labels[source]
    if source == "spotify":
        for p in players:
            if "spotify" in p.lower():
                return p, labels[p]
        return "", ""
    if source == "youtube":
        for p in players:
            pl = p.lower()
            if "firefox" in pl or "chromium" in pl or "chrome" in pl or "youtube" in pl:
                return p, labels[p]
        return "", ""
    # source == "auto": prefer playing music players, then any playing player, then first music player
    music_players = [p for p in players if not any(b in p.lower() for b in BROWSER_PLAYERS)]
    candidates = music_players if music_players else players
    for p in candidates:
        try:
            st = subprocess.check_output(["playerctl", "-p", p, "status"], text=True, stderr=subprocess.DEVNULL).strip()
            if st == "Playing":
                return p, labels[p]
        except (OSError, subprocess.SubprocessError):
            pass
    # Also fall back to any currently playing player if no non-browser music player is playing
    for p in players:
        try:
            st = subprocess.check_output(["playerctl", "-p", p, "status"], text=True, stderr=subprocess.DEVNULL).strip()
            if st == "Playing":
                return p, labels[p]
        except (OSError, subprocess.SubprocessError):
            pass
    p0 = candidates[0]
    return p0, labels[p0]


def _read_media(source, players_info):
    player, player_label = _pick_player(source, players_info)
    if not player:
        return {"status": "Stopped", "title": "", "artist": "", "art": "", "pos": 0.0, "len": 0.0, "player": "", "player_label": ""}
    try:
        def _q(*args):
            return subprocess.check_output(["playerctl", "-p", player, *args], text=True, stderr=subprocess.DEVNULL).strip()

        status = _q("status")
        title = _q("metadata", "--format", "{{title}}")
        artist = _q("metadata", "--format", "{{artist}}")
        art = _q("metadata", "--format", "{{mpris:artUrl}}")
        if not art and ("monster (kaibutsu)" in title.lower() or "yoasobi - monster" in title.lower()):
            fallback_cov = os.path.join(HOME, ".config", "ronan-shell", "assets", "monster-cover.jpg")
            if os.path.isfile(fallback_cov):
                art = "file://" + fallback_cov
        pos_s = _q("position")
        len_s = _q("metadata", "--format", "{{mpris:length}}")
        pos = float(pos_s) if pos_s else 0.0
        length = (float(len_s) / 1_000_000.0) if len_s else 0.0
        return {
            "status": status,
            "title": title,
            "artist": artist,
            "art": art,
            "pos": pos,
            "len": length,
            "player": player,
            "player_label": player_label,
        }
    except (OSError, subprocess.SubprocessError, ValueError):
        return {"status": "Stopped", "title": "", "artist": "", "art": "", "pos": 0.0, "len": 0.0, "player": player, "player_label": player_label}


def _read_os_info():
    name = "Linux"
    for line in _read_text("/etc/os-release").splitlines():
        if line.startswith("PRETTY_NAME="):
            name = line.split("=", 1)[1].strip().strip('"').strip("'")
            break
        if line.startswith("NAME=") and name == "Linux":
            name = line.split("=", 1)[1].strip().strip('"').strip("'")
    wm = "Niri" if os.environ.get("NIRI_SOCKET") or os.environ.get("XDG_CURRENT_DESKTOP", "").lower() == "niri" else (os.environ.get("XDG_CURRENT_DESKTOP") or "Wayland")
    return name, os.uname().nodename, wm


def _niri_req(name):
    sock_path = os.environ.get("NIRI_SOCKET", "")
    if not sock_path:
        return None
    try:
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(0.35)
        s.connect(sock_path)
        s.sendall((json.dumps(name) + "\n").encode("utf-8"))
        s.shutdown(socket.SHUT_WR)
        chunks = []
        while True:
            b = s.recv(65536)
            if not b:
                break
            chunks.append(b)
        s.close()
        return json.loads(b"".join(chunks).decode("utf-8", errors="ignore"))
    except Exception:
        return None


def _is_desktop_occluded():
    ws_resp = _niri_req("Workspaces")
    win_resp = _niri_req("Windows")
    if not isinstance(ws_resp, dict) or not isinstance(win_resp, dict):
        return False
    workspaces = (ws_resp.get("Ok") or {}).get("Workspaces") or []
    windows = (win_resp.get("Ok") or {}).get("Windows") or []
    active_ids = {w.get("id") for w in workspaces if w.get("is_active") or w.get("is_focused")}
    if not active_ids:
        return False
    return any(win.get("workspace_id") in active_ids for win in windows)


def _collect(source, *, read_occlusion=True, read_media=True):
    ram_pct, ram_used, ram_total = _read_mem()
    bat, bat_status = _read_bat()
    disk_used, disk_total, disk_pct = _read_disk()
    zram_pct, swap_pct, has_zram, has_swap = _read_swaps()
    ip_addr, rx, tx = _read_net()
    kernel = os.uname().release.split("-")[0]
    os_name, hostname, wm = _read_os_info()

    players_info = _list_players() if read_media else []

    return {
        "cpu": _read_cpu(),
        "gpu": _read_gpu(),
        "ram": ram_pct,
        "ram_used": ram_used,
        "ram_total": ram_total,
        "zram_pct": zram_pct,
        "swap_pct": swap_pct,
        "has_zram": has_zram,
        "has_swap": has_swap,
        "bat": bat,
        "bat_status": bat_status,
        "temp": _read_temp(),
        "uptime": _read_uptime(),
        "disk_used": disk_used,
        "disk_total": disk_total,
        "disk_pct": disk_pct,
        "ip": ip_addr,
        "rx": rx,
        "tx": tx,
        "kernel": kernel,
        "os_name": os_name,
        "hostname": hostname,
        "wm": wm,
        "procs": _read_procs(),
        "dbs": _read_dbs(),
        "weather": _read_weather(),
        "holiday": _read_holiday(),
        "players": players_info,
        "media": _read_media(source, players_info) if read_media else None,
        "desktop_occluded": read_occlusion and _is_desktop_occluded(),
    }


def main():
    source = "auto"
    watch = "--watch" in sys.argv
    read_occlusion = "--skip-occlusion" not in sys.argv
    read_media = "--skip-media" not in sys.argv
    for a in sys.argv[1:]:
        if not a.startswith("-"):
            source = a
            break

    if not watch:
        print(json.dumps(_collect(source, read_occlusion=read_occlusion, read_media=read_media), separators=(",", ":")))
        return

    try:
        while True:
            print(json.dumps(_collect(source, read_occlusion=read_occlusion, read_media=read_media), separators=(",", ":")), flush=True)
            time.sleep(2.0)
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()

