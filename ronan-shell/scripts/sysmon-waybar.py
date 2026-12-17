#!/usr/bin/python3
"""Lightweight Waybar JSON provider for Temp, CPU%, GPU%, and RAM%."""
import glob
import json
import os
import sys
import time


RUNTIME_DIR = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell"
)
CPU_STATE_PATH = os.path.join(RUNTIME_DIR, "waybar-cpu.state")


def read_cpu_pct():
    def _sample():
        with open("/proc/stat", "r", encoding="utf-8") as fh:
            parts = [int(x) for x in fh.readline().split()[1:8]]
        return parts[3] + parts[4], sum(parts)

    try:
        idle, total = _sample()
        prev_idle = prev_total = None
        if os.path.isfile(CPU_STATE_PATH):
            try:
                with open(CPU_STATE_PATH, "r", encoding="utf-8") as fh:
                    p = fh.read().strip().split()
                if len(p) == 2:
                    prev_idle, prev_total = int(p[0]), int(p[1])
            except (OSError, ValueError):
                pass
        if prev_total is None or total <= prev_total:
            prev_idle, prev_total = idle, total
            time.sleep(0.25)
            idle, total = _sample()

        os.makedirs(RUNTIME_DIR, exist_ok=True)
        with open(CPU_STATE_PATH, "w", encoding="utf-8") as fh:
            fh.write(f"{idle} {total}\n")

        d_total = max(1, total - prev_total)
        d_idle = max(0, idle - prev_idle)
        return max(0.0, min(100.0, 100.0 * (d_total - d_idle) / d_total))
    except (OSError, ValueError, IndexError):
        return 0.0


def read_gpu_pct():
    for path in sorted(glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                return max(0.0, min(100.0, float(fh.read().strip())))
        except (OSError, ValueError):
            pass
    return 0.0


def read_ram_info():
    total_kb = avail_kb = 0
    try:
        with open("/proc/meminfo", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("MemTotal:"):
                    total_kb = int(line.split()[1])
                elif line.startswith("MemAvailable:"):
                    avail_kb = int(line.split()[1])
    except (OSError, ValueError):
        pass
    used_gb = max(0, total_kb - avail_kb) / (1024 * 1024)
    tot_gb = max(1, total_kb) / (1024 * 1024)
    pct = max(0.0, min(100.0, 100.0 * used_gb / tot_gb))
    return pct, used_gb, tot_gb


def read_hwmon_temps():
    temps = {}
    hwmon_dir = "/sys/class/hwmon"
    if not os.path.isdir(hwmon_dir):
        return temps
    for entry in sorted(os.listdir(hwmon_dir)):
        base = os.path.join(hwmon_dir, entry)
        try:
            with open(os.path.join(base, "name"), "r", encoding="utf-8") as fh:
                name = fh.read().strip()
            with open(os.path.join(base, "temp1_input"), "r", encoding="utf-8") as fh:
                val_c = int(fh.read().strip()) / 1000.0
            temps[name] = val_c
        except (OSError, ValueError):
            pass
    return temps


def main():
    cpu_pct = read_cpu_pct()
    gpu_pct = read_gpu_pct()
    ram_pct, ram_used_gb, ram_tot_gb = read_ram_info()
    temps = read_hwmon_temps()

    cpu_temp = temps.get("k10temp") or temps.get("coretemp") or temps.get("acpitz")
    gpu_temp = temps.get("amdgpu")
    ssd_temp = temps.get("nvme")

    primary_temp = cpu_temp if cpu_temp is not None else gpu_temp
    temp_str = f"{primary_temp:.0f}°C" if primary_temp is not None else "--°C"

    if "--vertical" in sys.argv:
        t_short = f"{primary_temp:.0f}°" if primary_temp is not None else "--°"
        text = f" {t_short}\n {cpu_pct:.0f}%\n󰍛 {ram_pct:.0f}%"
    else:
        text = f" {temp_str}  {cpu_pct:.0f}% 󰢮 {gpu_pct:.0f}% 󰍛 {ram_pct:.0f}%"

    tip_lines = [
        f"CPU: {cpu_pct:.0f}%" + (f" ({cpu_temp:.1f}°C)" if cpu_temp is not None else ""),
        f"GPU: {gpu_pct:.0f}%" + (f" ({gpu_temp:.1f}°C)" if gpu_temp is not None else ""),
        f"RAM: {ram_pct:.0f}% ({ram_used_gb:.1f} / {ram_tot_gb:.1f} GiB)",
    ]
    if ssd_temp is not None:
        tip_lines.append(f"SSD: {ssd_temp:.1f}°C")

    css_class = "normal"
    if primary_temp is not None and primary_temp >= 85:
        css_class = "critical"
    elif primary_temp is not None and primary_temp >= 72:
        css_class = "warm"

    print(json.dumps({"text": text, "tooltip": "\n".join(tip_lines), "class": css_class}))


if __name__ == "__main__":
    main()

