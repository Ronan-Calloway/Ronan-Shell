#!/usr/bin/python3
"""Ronan Shell Hardware Telemetry & One-Shot 15W TDP Daemon (no polling ryzenadj, no overclock)."""
import argparse
import fcntl
import glob
import json
import os
import shutil
import signal
import subprocess
import sys
import time

RYZENADJ_BIN = "/usr/bin/ryzenadj"
LIMIT15_BIN = "/usr/local/bin/limit15"
LIMIT15_CMD = [
    RYZENADJ_BIN,
    "--stapm-limit=15000",
    "--fast-limit=20000",
    "--slow-limit=15000",
]


def _read_text(path):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read().strip()
    except OSError:
        return ""


def _write_sysfs(path, value):
    if not os.path.exists(path) or os.path.islink(path):
        return False
    try:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(f"{value}\n")
        return True
    except OSError:
        return False


def _read_config(config_path):
    """Read optional 15W limit flag from shell-settings.json."""
    limit15 = False
    try:
        if os.path.islink(config_path):
            return False
        with open(config_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, dict):
            tdp = data.get("tdp", {})
            if isinstance(tdp, dict):
                limit15 = bool(tdp.get("enabled", False))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return limit15


def _write_state(state_path, payload):
    """Atomically write daemon telemetry JSON readable by user session."""
    if os.path.islink(state_path):
        return
    tmp_path = f"{state_path}.tmp"
    if os.path.islink(tmp_path):
        return
    try:
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.chmod(tmp_path, 0o644)
        os.replace(tmp_path, state_path)
    except OSError:
        try:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except OSError:
            pass


def _find_amd_gpu_dev():
    """Locate AMD GPU sysfs device directory (vendor 0x1002)."""
    for dev in sorted(glob.glob("/sys/class/drm/card*/device")):
        vendor = _read_text(os.path.join(dev, "vendor")).lower()
        dpm = os.path.join(dev, "power_dpm_force_performance_level")
        if vendor == "0x1002" and os.path.exists(dpm):
            return dev
    return None


def _active_sclk(gpu_dev):
    if not gpu_dev:
        return ""
    raw = _read_text(os.path.join(gpu_dev, "pp_dpm_sclk"))
    for line in raw.splitlines():
        if "*" in line:
            parts = line.replace("*", "").split(":", 1)
            return parts[1].strip() if len(parts) > 1 else line.strip()
    return ""


def _restore_system_defaults(gpu_dev, dry_run=False):
    """Ensure GPU DPM and CPU bounds are at clean system defaults (balanced, auto, no overclock)."""
    if not dry_run:
        if gpu_dev:
            _write_sysfs(os.path.join(gpu_dev, "power_dpm_force_performance_level"), "auto")

        ppd = shutil.which("powerprofilesctl")
        if ppd:
            try:
                subprocess.run(
                    [ppd, "set", "balanced"],
                    shell=False,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                )
            except (OSError, subprocess.SubprocessError):
                pass

        for cpudir in sorted(glob.glob("/sys/devices/system/cpu/cpufreq/policy*")):
            if os.path.islink(cpudir):
                continue
            try:
                cmin = int(_read_text(os.path.join(cpudir, "cpuinfo_min_freq")) or 400000)
                cmax = int(_read_text(os.path.join(cpudir, "cpuinfo_max_freq")) or 4800000)
            except ValueError:
                continue
            _write_sysfs(os.path.join(cpudir, "scaling_max_freq"), str(cmax))
            _write_sysfs(os.path.join(cpudir, "scaling_min_freq"), str(cmin))


def _read_gpu_power_mw(gpu_dev):
    if not gpu_dev:
        return 0, 0
    try:
        busy = int(_read_text(os.path.join(gpu_dev, "gpu_busy_percent")) or 0)
    except ValueError:
        busy = 0
    ppt_mw = 0
    for hw in sorted(glob.glob(os.path.join(gpu_dev, "hwmon", "hwmon*", "power1_input"))):
        try:
            ppt_mw = int(_read_text(hw) or 0) // 1000
            break
        except ValueError:
            pass
    return busy, ppt_mw


def _read_hw_telemetry(gpu_dev):
    gpu_level = _read_text(os.path.join(gpu_dev, "power_dpm_force_performance_level")) if gpu_dev else ""
    gpu_sclk = _active_sclk(gpu_dev)
    try:
        cpu_min_mhz = int(_read_text("/sys/devices/system/cpu/cpu0/cpufreq/scaling_min_freq") or 0) // 1000
    except ValueError:
        cpu_min_mhz = 0
    try:
        cpu_max_mhz = int(_read_text("/sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq") or 0) // 1000
    except ValueError:
        cpu_max_mhz = 0
    return gpu_level, gpu_sclk, cpu_min_mhz, cpu_max_mhz


def _apply_limit15(dry_run=False):
    """Apply 15W TDP limit once (no periodic polling)."""
    label = "15W Thermal Limit (15W STAPM / 20W Fast)"
    if dry_run:
        return True, label, ""
    cmd = [LIMIT15_BIN] if (os.path.isfile(LIMIT15_BIN) and os.access(LIMIT15_BIN, os.X_OK)) else LIMIT15_CMD
    if not os.path.isfile(cmd[0]):
        return False, label, f"{cmd[0]} not found"
    try:
        res = subprocess.run(cmd, shell=False, capture_output=True, text=True, timeout=10)
        if res.returncode == 0:
            return True, label, ""
        err = (res.stderr or res.stdout or f"exit code {res.returncode}").strip()
        return False, label, err
    except (OSError, subprocess.SubprocessError) as exc:
        return False, label, str(exc)


def main():
    parser = argparse.ArgumentParser(description="Ronan Shell Hardware Telemetry & 15W TDP Daemon")
    parser.add_argument("--config", required=True, help="Path to shell-settings.json")
    parser.add_argument("--state", default="/run/ronan-power/state.json", help="Path to telemetry state JSON")
    parser.add_argument("--dry-run", action="store_true", help="Simulate hardware writes without root")
    args = parser.parse_args()

    state_dir = os.path.dirname(os.path.abspath(args.state))
    if not state_dir:
        return 1
    os.makedirs(state_dir, mode=0o755, exist_ok=True)

    lock_path = os.path.join(state_dir, "daemon.lock")
    if os.path.islink(lock_path):
        return 1
    lock_fh = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock_fh.close()
        return 0

    stop_flag = False

    def _on_signal(_signum, _frame):
        nonlocal stop_flag
        stop_flag = True

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    gpu_dev = _find_amd_gpu_dev()
    _restore_system_defaults(gpu_dev, dry_run=args.dry_run)

    apply_count = 0
    last_applied_ts = 0.0
    last_ok = True
    last_error = ""
    tdp_label = "System Default (Balanced)"

    def _publish(limit15, apply_15w=False):
        nonlocal apply_count, last_applied_ts, last_ok, last_error, tdp_label
        if apply_15w and limit15:
            ok, label, err = _apply_limit15(dry_run=args.dry_run)
            if ok:
                apply_count += 1
            last_ok = ok
            tdp_label = label
            last_error = err
            last_applied_ts = time.time()
        elif not limit15:
            tdp_label = "System Default (Balanced)"
            last_ok = True
            last_error = ""

        gpu_level, gpu_sclk, cpu_min_mhz, cpu_max_mhz = _read_hw_telemetry(gpu_dev)
        _write_state(
            args.state,
            {
                "active": True,
                "pid": os.getpid(),
                "mode": "limit15" if limit15 else "balanced",
                "extreme_battery": False,
                "gpu_level": gpu_level,
                "gpu_sclk": gpu_sclk,
                "cpu_min_mhz": cpu_min_mhz,
                "cpu_max_mhz": cpu_max_mhz,
                "tdp_label": tdp_label,
                "interval": 0,
                "apply_count": apply_count,
                "last_applied_ts": last_applied_ts,
                "last_ok": last_ok,
                "last_error": last_error,
                "dry_run": bool(args.dry_run),
            },
        )

    last_limit15 = _read_config(args.config)
    _publish(last_limit15, apply_15w=last_limit15)
    last_wall = time.time()
    last_tel = time.monotonic()
    last_15w_reapply = time.monotonic()

    try:
        while not stop_flag:
            time.sleep(1.0)
            if stop_flag:
                break
            now_wall = time.time()
            now_mono = time.monotonic()
            resumed = (now_wall - last_wall) > 15.0
            last_wall = now_wall

            limit15 = _read_config(args.config)
            toggled = limit15 != last_limit15
            last_limit15 = limit15

            ec_reset = False
            if limit15 and not toggled and (now_mono - last_15w_reapply) >= 10.0:
                gpu_busy, ppt_mw = _read_gpu_power_mw(gpu_dev)
                # Only re-apply ryzenadj if GPU is active (not entering gfxoff) AND PPT exceeded 17.5W
                if gpu_busy > 0 and ppt_mw > 17500:
                    ec_reset = True

            if toggled or (resumed and limit15) or ec_reset:
                _publish(limit15, apply_15w=limit15)
                if limit15:
                    last_15w_reapply = now_mono
                last_tel = now_mono
            elif now_mono - last_tel >= 5.0:
                _publish(limit15, apply_15w=False)
                last_tel = now_mono
    finally:
        _write_state(
            args.state,
            {
                "active": False,
                "pid": None,
                "mode": "balanced",
                "extreme_battery": False,
                "gpu_level": "",
                "gpu_sclk": "",
                "cpu_min_mhz": 0,
                "cpu_max_mhz": 0,
                "tdp_label": tdp_label,
                "interval": 0,
                "apply_count": apply_count,
                "last_applied_ts": last_applied_ts,
                "last_ok": last_ok,
                "last_error": last_error,
                "dry_run": bool(args.dry_run),
            },
        )
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        lock_fh.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
