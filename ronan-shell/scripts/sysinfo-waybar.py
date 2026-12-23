#!/usr/bin/env python3
"""Lightweight real-time CPU, RAM, and Temperature JSON output for Waybar."""

import glob
import json
import os
import sys
import time

RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
os.makedirs(RUNTIME_DIR, exist_ok=True)


def _read_text(path, default=""):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return default


def _cpu_pct():
    prev_path = os.path.join(RUNTIME_DIR, "wb-cpu.prev")
    parts = [int(x) for x in _read_text("/proc/stat").splitlines()[0].split()[1:9]]
    total = sum(parts)
    idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
    pct = 0
    prev = _read_text(prev_path)
    if prev:
        try:
            pt, pi = [int(x) for x in prev.split()]
            dt = total - pt
            di = idle - pi
            if dt > 0:
                pct = round(100 * (dt - di) / dt)
        except ValueError:
            pass
    try:
        with open(prev_path, "w", encoding="utf-8") as fh:
            fh.write(f"{total} {idle}\n")
    except OSError:
        pass
    return max(0, min(100, pct))


def _ram_info():
    info = {}
    for line in _read_text("/proc/meminfo").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            vals = v.strip().split()
            if vals and vals[0].isdigit():
                info[k] = int(vals[0])
    total = info.get("MemTotal", 1)
    avail = info.get("MemAvailable", total)
    used = max(0, total - avail)
    pct = round(100 * used / total) if total else 0
    return pct, round(used / 1048576.0, 1), round(total / 1048576.0, 1)


def _temp_c():
    # 1. Prefer AMD k10temp Tctl / CPU hwmon label directly
    for lbl_path in sorted(glob.glob("/sys/class/hwmon/hwmon*/temp*_label")):
        if _read_text(lbl_path).lower() in ("tctl", "package id 0", "tdie"):
            inp_path = lbl_path[:-6] + "_input"
            raw = _read_text(inp_path)
            if raw.isdigit() and int(raw) > 0:
                return round(int(raw) / 1000.0)
    # 2. Prefer k10temp / zenpower / coretemp hwmon driver
    for hw in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        if _read_text(os.path.join(hw, "name")) in ("k10temp", "zenpower", "coretemp"):
            raw = _read_text(os.path.join(hw, "temp1_input"))
            if raw.isdigit() and int(raw) > 0:
                return round(int(raw) / 1000.0)
    # 3. Fallback to thermal_zone
    for tz in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
        tname = _read_text(os.path.join(tz, "type"))
        if tname in ("x86_pkg_temp", "k10temp", "coretemp", "Tctl", "acpitz"):
            raw = _read_text(os.path.join(tz, "temp"))
            if raw.isdigit() and int(raw) > 0:
                return round(int(raw) / 1000.0)
    return 0


def _emit():
    cpu = _cpu_pct()
    ram_pct, ram_used, ram_total = _ram_info()
    temp = _temp_c()
    cls = "hot" if temp >= 80 else ("warm" if temp >= 65 else "normal")
    print(json.dumps({
        "text": f"󰍛 {cpu}%  󰘚 {ram_pct}%  󰔏 {temp}°C",
        "tooltip": f"CPU: {cpu}%  |  RAM: {ram_used}/{ram_total} GB ({ram_pct}%)  |  Temp: {temp}°C",
        "class": cls,
    }, separators=(",", ":")), flush=True)


def main():
    if "--watch" not in sys.argv:
        _emit()
        return
    try:
        while True:
            _emit()
            time.sleep(2.0)
    except (KeyboardInterrupt, BrokenPipeError):
        pass


if __name__ == "__main__":
    main()

