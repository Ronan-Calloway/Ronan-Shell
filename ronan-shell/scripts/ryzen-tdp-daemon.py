#!/usr/bin/python3
"""Lightweight privileged daemon that periodically re-applies Ryzen 15W TDP limits."""
import argparse
import fcntl
import json
import os
import signal
import subprocess
import sys
import time

LIMIT15_BIN = "/usr/local/bin/limit15"
RYZENADJ_CMD = [
    "/usr/bin/ryzenadj",
    "--stapm-limit=15000",
    "--fast-limit=20000",
    "--slow-limit=15000",
]


def _read_config(config_path):
    """Safely read only boolean enabled flag and clamped integer interval from JSON."""
    enabled = False
    interval = 5
    try:
        if os.path.islink(config_path):
            return False, interval
        with open(config_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        tdp = data.get("tdp", {}) if isinstance(data, dict) else {}
        if isinstance(tdp, dict):
            enabled = bool(tdp.get("enabled", False))
            raw_int = tdp.get("interval", 5)
            interval = max(2, min(60, int(raw_int)))
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return enabled, interval


def _write_state(state_path, payload, uid=None, gid=None):
    """Atomically write daemon status JSON with readable permissions for the user session."""
    if os.path.islink(state_path):
        return
    tmp_path = f"{state_path}.tmp"
    if os.path.islink(tmp_path):
        return
    try:
        with open(tmp_path, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.chmod(tmp_path, 0o644)
        if os.geteuid() == 0 and uid is not None and gid is not None and uid >= 0 and gid >= 0:
            os.chown(tmp_path, uid, gid)
        os.replace(tmp_path, state_path)
    except OSError:
        try:
            if os.path.exists(tmp_path):
                os.unlink(tmp_path)
        except OSError:
            pass


def _apply_limits(dry_run=False):
    """Execute fixed limit15 / ryzenadj command without shell interpolation."""
    if dry_run:
        return True, "dry-run: simulated 15W TDP limit applied", ""

    if os.path.isfile(LIMIT15_BIN) and os.access(LIMIT15_BIN, os.X_OK):
        cmd = [LIMIT15_BIN]
    else:
        cmd = RYZENADJ_CMD

    try:
        res = subprocess.run(
            cmd,
            shell=False,
            capture_output=True,
            text=True,
            timeout=10,
        )
        out = (res.stdout or "").strip()
        err = (res.stderr or "").strip()
        if res.returncode == 0:
            return True, out, err
        return False, out, (err or f"exit code {res.returncode}")
    except (OSError, subprocess.SubprocessError) as exc:
        return False, "", str(exc)


def main():
    parser = argparse.ArgumentParser(description="Ryzen 15W TDP repeat-enforcement daemon")
    parser.add_argument("--config", required=True, help="Path to shell-settings.json")
    parser.add_argument("--state", required=True, help="Path to runtime state JSON")
    parser.add_argument("--uid", type=int, default=-1, help="Owner UID for state JSON")
    parser.add_argument("--gid", type=int, default=-1, help="Owner GID for state JSON")
    parser.add_argument("--dry-run", action="store_true", help="Simulate limit application without root")
    args = parser.parse_args()

    state_dir = os.path.dirname(os.path.abspath(args.state))
    if not state_dir:
        return 1
    os.makedirs(state_dir, mode=0o755, exist_ok=True)
    if not os.path.isdir(state_dir):
        return 1

    lock_path = os.path.join(state_dir, "ryzen-tdp.lock")
    if os.path.islink(lock_path):
        return 1
    lock_fh = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock_fh.close()
        return 0

    if os.geteuid() == 0 and args.uid >= 0 and args.gid >= 0:
        try:
            os.chown(lock_path, args.uid, args.gid)
        except OSError:
            pass

    stop_flag = False

    def _on_signal(_signum, _frame):
        nonlocal stop_flag
        stop_flag = True

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    apply_count = 0
    last_applied_ts = 0.0
    last_ok = False
    last_output = ""
    last_error = ""
    last_run_mono = 0.0

    enabled, interval = _read_config(args.config)
    last_interval = interval

    if enabled and not stop_flag:
        last_ok, last_output, last_error = _apply_limits(dry_run=args.dry_run)
        if last_ok:
            apply_count += 1
        last_applied_ts = time.time()
        last_run_mono = time.monotonic()
        _write_state(
            args.state,
            {
                "active": True,
                "pid": os.getpid(),
                "interval": interval,
                "apply_count": apply_count,
                "last_applied_ts": last_applied_ts,
                "last_ok": last_ok,
                "last_output": last_output,
                "last_error": last_error,
                "dry_run": bool(args.dry_run),
            },
            uid=args.uid,
            gid=args.gid,
        )

    try:
        while not stop_flag:
            time.sleep(0.5)
            if stop_flag or not os.path.isdir(state_dir):
                break
            enabled, interval = _read_config(args.config)
            if not enabled:
                break

            now_mono = time.monotonic()
            applied_now = False
            if now_mono - last_run_mono >= interval:
                last_ok, last_output, last_error = _apply_limits(dry_run=args.dry_run)
                if last_ok:
                    apply_count += 1
                last_applied_ts = time.time()
                last_run_mono = now_mono
                applied_now = True

            if applied_now or interval != last_interval:
                last_interval = interval
                _write_state(
                    args.state,
                    {
                        "active": True,
                        "pid": os.getpid(),
                        "interval": interval,
                        "apply_count": apply_count,
                        "last_applied_ts": last_applied_ts,
                        "last_ok": last_ok,
                        "last_output": last_output,
                        "last_error": last_error,
                        "dry_run": bool(args.dry_run),
                    },
                    uid=args.uid,
                    gid=args.gid,
                )
    finally:
        _write_state(
            args.state,
            {
                "active": False,
                "pid": None,
                "interval": interval,
                "apply_count": apply_count,
                "last_applied_ts": last_applied_ts,
                "last_ok": last_ok,
                "last_output": last_output,
                "last_error": last_error,
                "dry_run": bool(args.dry_run),
            },
            uid=args.uid,
            gid=args.gid,
        )
        try:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)
        except OSError:
            pass
        lock_fh.close()

    return 0


if __name__ == "__main__":
    sys.exit(main())
