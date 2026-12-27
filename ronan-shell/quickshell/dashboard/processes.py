#!/usr/bin/env python3
"""Real-time process & per-process CPU/RAM/GPU collector for Ronan Shell Dashboard.

Reads ALL running processes directly from /proc (no truncation / no summary)
and per-process DRM GPU engine/memory stats from /proc/<pid>/fdinfo (supports
amdgpu, i915, xe, and any driver exposing standard fdinfo keys).

Usage:
  processes.py --watch [--interval 1.5]   Stream one compact JSON line per tick.
  processes.py --once  [--sample 0.35]    Sample twice and print one JSON line.
  processes.py --kill <pid> [TERM|KILL]   Send signal and print JSON result.
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import pwd
import signal
import sys
import time
from typing import Dict, List, Optional, Tuple

PAGE_SIZE = os.sysconf("SC_PAGE_SIZE")
CLK_TCK = os.sysconf("SC_CLK_TCK")
NCPU = max(1, os.cpu_count() or 1)

_UID_CACHE: Dict[int, str] = {}
_DRM_PATH_CACHE: Optional[str] = None


def _resolve_user(uid: int) -> str:
    name = _UID_CACHE.get(uid)
    if name is not None:
        return name
    try:
        name = pwd.getpwuid(uid).pw_name
    except KeyError:
        name = str(uid)
    _UID_CACHE[uid] = name
    return name


def _read_total_mem_bytes() -> int:
    try:
        with open("/proc/meminfo", "r", encoding="ascii", errors="ignore") as f:
            for line in f:
                if line.startswith("MemTotal:"):
                    parts = line.split()
                    if len(parts) >= 2:
                        return int(parts[1]) * 1024
    except OSError:
        pass
    return 1


def _read_cpu_stat() -> Tuple[int, int]:
    """Return (total_ticks, idle_ticks) from /proc/stat."""
    try:
        with open("/proc/stat", "r", encoding="ascii", errors="ignore") as f:
            first = f.readline()
        parts = first.split()
        if len(parts) >= 5 and parts[0] == "cpu":
            vals = [int(x) for x in parts[1:9]]
            total = sum(vals)
            idle = vals[3] + (vals[4] if len(vals) > 4 else 0)
            return total, idle
    except (OSError, ValueError):
        pass
    return 0, 0


def _find_drm_device_dir() -> str:
    global _DRM_PATH_CACHE
    if _DRM_PATH_CACHE is not None:
        return _DRM_PATH_CACHE
    for path in sorted(glob.glob("/sys/class/drm/card[0-9]*/device")):
        if os.path.isfile(os.path.join(path, "gpu_busy_percent")) or os.path.isfile(
            os.path.join(path, "mem_info_vram_total")
        ):
            _DRM_PATH_CACHE = path
            return path
    _DRM_PATH_CACHE = ""
    return ""


def _read_int_file(path: str) -> Optional[int]:
    try:
        with open(path, "r", encoding="ascii", errors="ignore") as f:
            return int(f.read().strip())
    except (OSError, ValueError):
        return None


def _read_gpu_summary() -> Dict[str, Optional[float]]:
    d = _find_drm_device_dir()
    if not d:
        return {"gpu_busy_pct": None, "vram_used_mb": None, "vram_total_mb": None}
    busy = _read_int_file(os.path.join(d, "gpu_busy_percent"))
    vram_used = _read_int_file(os.path.join(d, "mem_info_vram_used"))
    vram_total = _read_int_file(os.path.join(d, "mem_info_vram_total"))
    return {
        "gpu_busy_pct": float(busy) if busy is not None else None,
        "vram_used_mb": round(vram_used / 1048576.0, 1) if vram_used is not None else None,
        "vram_total_mb": round(vram_total / 1048576.0, 1) if vram_total is not None else None,
    }


def _parse_kib(value: str) -> int:
    parts = value.strip().split()
    if not parts:
        return 0
    num = int(parts[0])
    unit = parts[1].lower() if len(parts) > 1 else "b"
    if unit == "kib" or unit == "kb":
        return num * 1024
    if unit == "mib" or unit == "mb":
        return num * 1048576
    if unit == "gib" or unit == "gb":
        return num * 1073741824
    return num


def _parse_ns(value: str) -> int:
    parts = value.strip().split()
    if not parts:
        return 0
    return int(parts[0])


def _read_proc_gpu(pid: int) -> Tuple[bool, Dict[str, Tuple[int, int, int]]]:
    """Read DRM client stats for one PID.

    Returns (readable, clients) where clients maps drm-client-id ->
    (engine_ns_sum, vram_bytes, gtt_bytes).
    Only inspects fds whose symlink points to /dev/dri/* for speed.
    """
    fd_dir = f"/proc/{pid}/fd"
    try:
        entries = os.listdir(fd_dir)
    except PermissionError:
        return False, {}
    except OSError:
        return True, {}

    clients: Dict[str, Tuple[int, int, int]] = {}
    for fd in entries:
        try:
            tgt = os.readlink(f"{fd_dir}/{fd}")
        except OSError:
            continue
        if not tgt.startswith("/dev/dri/"):
            continue
        try:
            with open(f"/proc/{pid}/fdinfo/{fd}", "r", encoding="ascii", errors="ignore") as f:
                raw = f.read()
        except OSError:
            continue
        if "drm-driver:" not in raw:
            continue

        client_id = ""
        engine_ns = 0
        mem_vram = 0
        res_vram = 0
        mem_gtt = 0
        res_gtt = 0
        for line in raw.splitlines():
            if ":" not in line:
                continue
            k, v = line.split(":", 1)
            k = k.strip()
            if k == "drm-client-id":
                client_id = v.strip()
            elif k.startswith("drm-engine-"):
                try:
                    engine_ns += _parse_ns(v)
                except ValueError:
                    pass
            elif k == "drm-memory-vram":
                try:
                    mem_vram = _parse_kib(v)
                except ValueError:
                    pass
            elif k == "drm-resident-vram":
                try:
                    res_vram = _parse_kib(v)
                except ValueError:
                    pass
            elif k == "drm-memory-gtt":
                try:
                    mem_gtt = _parse_kib(v)
                except ValueError:
                    pass
            elif k == "drm-resident-gtt":
                try:
                    res_gtt = _parse_kib(v)
                except ValueError:
                    pass

        if not client_id:
            client_id = f"fd:{fd}"
        if client_id not in clients:
            vram_b = res_vram if res_vram > 0 else mem_vram
            gtt_b = res_gtt if res_gtt > 0 else mem_gtt
            clients[client_id] = (engine_ns, vram_b, gtt_b)

    return True, clients


class ProcessSampler:
    def __init__(self) -> None:
        self.mem_total_bytes = _read_total_mem_bytes()
        self.prev_cpu_total = 0
        self.prev_cpu_idle = 0
        self.prev_proc_ticks: Dict[int, int] = {}
        self.prev_gpu_ns: Dict[Tuple[int, str], int] = {}
        self.prev_ts = 0.0

    def _read_mem_used_bytes(self) -> int:
        mem_total = self.mem_total_bytes
        mem_avail = 0
        try:
            with open("/proc/meminfo", "r", encoding="ascii", errors="ignore") as f:
                for line in f:
                    if line.startswith("MemTotal:"):
                        mem_total = int(line.split()[1]) * 1024
                    elif line.startswith("MemAvailable:"):
                        mem_avail = int(line.split()[1]) * 1024
                        break
        except (OSError, ValueError):
            pass
        self.mem_total_bytes = max(1, mem_total)
        return max(0, self.mem_total_bytes - mem_avail)

    def sample(self) -> Dict[str, object]:
        now_ts = time.monotonic()
        cpu_total, cpu_idle = _read_cpu_stat()
        mem_used_bytes = self._read_mem_used_bytes()
        gpu_summary = _read_gpu_summary()

        has_prev = self.prev_ts > 0.0
        dt_sec = (now_ts - self.prev_ts) if has_prev else 0.0
        dt_ns = dt_sec * 1_000_000_000.0
        dt_cpu_total = (cpu_total - self.prev_cpu_total) if has_prev else 0
        dt_cpu_idle = (cpu_idle - self.prev_cpu_idle) if has_prev else 0

        if has_prev and dt_cpu_total > 0:
            cpu_total_pct = max(0.0, min(100.0, (dt_cpu_total - dt_cpu_idle) / dt_cpu_total * 100.0))
        else:
            cpu_total_pct = 0.0

        new_proc_ticks: Dict[int, int] = {}
        new_gpu_ns: Dict[Tuple[int, str], int] = {}
        procs: List[Dict[str, object]] = []
        running_count = 0

        try:
            entries = os.listdir("/proc")
        except OSError:
            entries = []

        for entry in entries:
            if not entry.isdigit():
                continue
            pid = int(entry)
            base = f"/proc/{entry}"

            # Owner UID from directory stat (very fast).
            try:
                st = os.stat(base)
                user = _resolve_user(st.st_uid)
            except OSError:
                continue

            # Parse /proc/<pid>/stat safely using rfind(')').
            try:
                with open(f"{base}/stat", "r", encoding="utf-8", errors="replace") as f:
                    stat_raw = f.read()
            except OSError:
                continue
            lparen = stat_raw.find("(")
            rparen = stat_raw.rfind(")")
            if lparen < 0 or rparen < 0:
                continue
            comm = stat_raw[lparen + 1 : rparen]
            rest = stat_raw[rparen + 2 :].split()
            if len(rest) < 22:
                continue
            state = rest[0]
            if state == "R":
                running_count += 1
            try:
                utime = int(rest[11])
                stime = int(rest[12])
                rss_pages = int(rest[21])
            except ValueError:
                continue

            proc_ticks = utime + stime
            new_proc_ticks[pid] = proc_ticks

            # CPU % normalized to total system CPU capacity (0 - 100%).
            cpu_pct = 0.0
            if has_prev and pid in self.prev_proc_ticks:
                d_ticks = proc_ticks - self.prev_proc_ticks[pid]
                if d_ticks > 0:
                    if dt_cpu_total > 0:
                        cpu_pct = (d_ticks / dt_cpu_total) * 100.0
                    elif dt_sec > 0:
                        cpu_pct = (d_ticks / CLK_TCK) / (dt_sec * NCPU) * 100.0
                    if cpu_pct > 100.0:
                        cpu_pct = 100.0

            # RAM RSS bytes (statm is identical but stat already has rss_pages).
            mem_bytes = max(0, rss_pages * PAGE_SIZE)
            mem_mb = mem_bytes / 1048576.0
            mem_pct = (mem_bytes / self.mem_total_bytes) * 100.0

            # Per-process GPU stats via /proc/<pid>/fdinfo (deduped by client_id).
            gpu_readable, gpu_clients = _read_proc_gpu(pid)
            gpu_delta_ns = 0
            vram_bytes = 0
            gtt_bytes = 0
            for cid, (eng_ns, vram_b, gtt_b) in gpu_clients.items():
                key = (pid, cid)
                new_gpu_ns[key] = eng_ns
                vram_bytes += vram_b
                gtt_bytes += gtt_b
                if has_prev and key in self.prev_gpu_ns:
                    d_ns = eng_ns - self.prev_gpu_ns[key]
                    if d_ns > 0:
                        gpu_delta_ns += d_ns

            gpu_pct = 0.0
            if has_prev and dt_ns > 0 and gpu_delta_ns > 0:
                gpu_pct = min(100.0, (gpu_delta_ns / dt_ns) * 100.0)

            # Command line (fallback to [comm] for kernel threads).
            cmd = ""
            try:
                with open(f"{base}/cmdline", "rb") as f:
                    raw_cmd = f.read(256)
                if raw_cmd:
                    cmd = raw_cmd.replace(b"\x00", b" ").decode("utf-8", errors="replace").strip()
            except OSError:
                pass
            if not cmd:
                cmd = f"[{comm}]"
            if len(cmd) > 160:
                cmd = cmd[:157] + "..."

            procs.append(
                {
                    "pid": pid,
                    "name": comm,
                    "user": user,
                    "state": state,
                    "cpu": round(cpu_pct, 1),
                    "mem_mb": round(mem_mb, 1),
                    "mem_pct": round(mem_pct, 1),
                    "gpu": round(gpu_pct, 1),
                    "gpu_vram_mb": round(vram_bytes / 1048576.0, 1),
                    "gpu_gtt_mb": round(gtt_bytes / 1048576.0, 1),
                    "gpu_ok": gpu_readable,
                    "cmd": cmd,
                }
            )

        self.prev_ts = now_ts
        self.prev_cpu_total = cpu_total
        self.prev_cpu_idle = cpu_idle
        self.prev_proc_ticks = new_proc_ticks
        self.prev_gpu_ns = new_gpu_ns

        return {
            "ts": round(time.time(), 2),
            "count": len(procs),
            "running": running_count,
            "cpu_total": round(cpu_total_pct, 1),
            "mem_used_gb": round(mem_used_bytes / 1073741824.0, 2),
            "mem_total_gb": round(self.mem_total_bytes / 1073741824.0, 2),
            "mem_pct": round(mem_used_bytes / self.mem_total_bytes * 100.0, 1),
            "gpu_busy_pct": gpu_summary["gpu_busy_pct"],
            "vram_used_mb": gpu_summary["vram_used_mb"],
            "vram_total_mb": gpu_summary["vram_total_mb"],
            "ncpu": NCPU,
            "sample_ready": has_prev,
            "procs": procs,
        }


def do_kill(pid_str: str, sig_name: str) -> int:
    try:
        pid = int(pid_str)
        if pid <= 0:
            raise ValueError("invalid PID")
    except ValueError:
        print(json.dumps({"ok": False, "pid": pid_str, "error": "PID tidak valid"}), flush=True)
        return 1

    sig_upper = sig_name.upper().strip()
    if sig_upper in ("KILL", "SIGKILL", "9"):
        sig = signal.SIGKILL
        label = "SIGKILL"
    else:
        sig = signal.SIGTERM
        label = "SIGTERM"

    try:
        os.kill(pid, sig)
    except ProcessLookupError:
        print(
            json.dumps({"ok": False, "pid": pid, "signal": label, "error": f"PID {pid} sudah berakhir"}),
            flush=True,
        )
        return 1
    except PermissionError:
        print(
            json.dumps(
                {"ok": False, "pid": pid, "signal": label, "error": f"Izin ditolak untuk PID {pid}"}
            ),
            flush=True,
        )
        return 1
    except OSError as exc:
        print(
            json.dumps({"ok": False, "pid": pid, "signal": label, "error": str(exc)}),
            flush=True,
        )
        return 1

    print(
        json.dumps({"ok": True, "pid": pid, "signal": label, "msg": f"{label} terkirim ke PID {pid}"}),
        flush=True,
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Ronan Shell real-time process collector")
    parser.add_argument("--watch", action="store_true", help="Continuously stream JSON lines")
    parser.add_argument("--once", action="store_true", help="Take two samples and output one JSON line")
    parser.add_argument("--interval", type=float, default=1.5, help="Watch poll interval in seconds")
    parser.add_argument("--sample", type=float, default=0.35, help="Warm-up sample delay in seconds")
    parser.add_argument("--kill", nargs="+", metavar=("PID", "SIG"), help="Kill a process by PID")
    args = parser.parse_args()

    if args.kill:
        pid_str = args.kill[0]
        sig_name = args.kill[1] if len(args.kill) > 1 else "TERM"
        return do_kill(pid_str, sig_name)

    interval = max(0.5, min(10.0, args.interval))
    sample_delay = max(0.15, min(2.0, args.sample))
    sampler = ProcessSampler()

    if args.once:
        sampler.sample()
        time.sleep(sample_delay)
        print(json.dumps(sampler.sample(), separators=(",", ":")), flush=True)
        return 0

    if args.watch:
        try:
            # Emit initial list immediately so the UI is never blank on open.
            first = sampler.sample()
            print(json.dumps(first, separators=(",", ":")), flush=True)
            # Fast second sample so real CPU% and GPU% populate immediately.
            time.sleep(sample_delay)
            while True:
                t0 = time.monotonic()
                snap = sampler.sample()
                print(json.dumps(snap, separators=(",", ":")), flush=True)
                elapsed = time.monotonic() - t0
                sleep_for = max(0.1, interval - elapsed)
                time.sleep(sleep_for)
        except (BrokenPipeError, KeyboardInterrupt):
            return 0

    # Default behaves like --once
    sampler.sample()
    time.sleep(sample_delay)
    print(json.dumps(sampler.sample(), separators=(",", ":")), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
