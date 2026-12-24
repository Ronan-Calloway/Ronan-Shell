#!/usr/bin/python3
"""Lightweight Waybar JSON provider for BSD Apps (bsdctl FreeBSD VM)."""
import json
import os
import shutil
import signal
import subprocess
import sys
import time

HOME = os.path.expanduser("~")
CACHE_DIR = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.join(HOME, ".cache")), "ronan-shell")
BSD_CACHE_DIR = os.path.join(CACHE_DIR, "bsd-cache")
BSD_INSTANCES_CACHE = os.path.join(BSD_CACHE_DIR, "instances.json")
BSDCTL_BIN = shutil.which("bsdctl") or os.path.join(HOME, ".local", "bin", "bsdctl")


def _load_cached_instances():
    try:
        with open(BSD_INSTANCES_CACHE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if isinstance(data, list):
            return data
    except (OSError, json.JSONDecodeError):
        pass
    return []


def _save_cached_instances(instances):
    try:
        os.makedirs(BSD_CACHE_DIR, exist_ok=True)
        tmp = BSD_INSTANCES_CACHE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(instances, fh, indent=2)
        os.replace(tmp, BSD_INSTANCES_CACHE)
    except OSError:
        pass


def _list_bsd_instances():
    if not BSDCTL_BIN or not os.path.exists(BSDCTL_BIN):
        return []
    try:
        res = subprocess.run(
            [BSDCTL_BIN, "list"],
            text=True,
            capture_output=True,
            timeout=3,
        )
        if res.returncode != 0:
            return _load_cached_instances()
    except (OSError, subprocess.SubprocessError):
        return _load_cached_instances()

    instances = []
    for line in res.stdout.splitlines():
        s = line.strip()
        if not s or s.startswith("NAME ") or s.startswith("No "):
            continue
        parts = s.split()
        if len(parts) < 7:
            continue
        raw_name = parts[0]
        is_default = raw_name.endswith("*")
        name = raw_name.rstrip("*")
        idx = 1
        state_tok = parts[idx]
        idx += 1
        if idx < len(parts) and parts[idx].startswith("("):
            state_tok = f"{state_tok} {parts[idx]}"
            idx += 1
        ssh_addr = parts[idx] if idx < len(parts) else ""
        gui_mode = parts[idx + 1] if idx + 1 < len(parts) else "none"
        cpus = parts[idx + 2] if idx + 2 < len(parts) else ""
        mem_mib = parts[idx + 3] if idx + 3 < len(parts) else ""
        running = state_tok.lower().startswith("running")
        instances.append(
            {
                "name": name,
                "default": is_default,
                "state": state_tok,
                "running": running,
                "ssh": ssh_addr,
                "gui": gui_mode,
                "cpus": cpus,
                "mem_mib": mem_mib,
            }
        )
    if instances:
        _save_cached_instances(instances)
    return instances


def _build_payload(lbl, instances):
    if not BSDCTL_BIN or not os.path.exists(BSDCTL_BIN):
        return {"text": lbl, "class": "stopped", "tooltip": "bsdctl not found"}
    if not instances:
        return {
            "text": lbl,
            "class": "stopped",
            "tooltip": "FreeBSD (bsdctl)\nNo instances configured",
        }
    running = [vm for vm in instances if vm.get("running")]
    lines = ["FreeBSD Apps (bsdctl · X11 seamless)"]
    for vm in instances:
        dot = "●" if vm.get("running") else "○"
        star = "*" if vm.get("default") else ""
        lines.append(
            f"{dot} {vm.get('name', 'default')}{star} · {vm.get('state', '')} · "
            f"{vm.get('ssh', '')} · {vm.get('cpus', '')} vCPU / {vm.get('mem_mib', '')} MiB"
        )
    lines.append("Click to open hierarchical BSD Apps menu")
    return {
        "text": lbl,
        "class": "running" if running else "stopped",
        "tooltip": "\n".join(lines),
    }


def _emit(payload):
    print(json.dumps(payload), flush=True)


def main():
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    vertical = "--vertical" in sys.argv
    watch = "--watch" in sys.argv
    lbl = "\nBSD" if vertical else "  BSD"

    if not watch:
        _emit(_build_payload(lbl, _list_bsd_instances()))
        return

    # Emit cached state immediately so Waybar never hides or stalls the module on startup.
    cached = _load_cached_instances()
    last_line = json.dumps(_build_payload(lbl, cached))
    print(last_line, flush=True)

    while True:
        try:
            payload = _build_payload(lbl, _list_bsd_instances())
            line = json.dumps(payload)
            if line != last_line:
                print(line, flush=True)
                last_line = line
        except Exception:
            pass
        time.sleep(15)


if __name__ == "__main__":
    main()
