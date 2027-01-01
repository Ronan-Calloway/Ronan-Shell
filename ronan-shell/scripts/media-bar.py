#!/usr/bin/env python3
"""Present Quickshell's global MPRIS state in the existing Waybar modules."""

import json
from pathlib import Path
import signal
import subprocess
import sys
import time

QS = ["/usr/bin/qs", "-p", str(Path.home() / ".config/ronan-shell/quickshell"), "ipc"]


def _fmt_mmss(secs):
    s = max(0, int(secs))
    return f"{s // 60}:{s % 60:02d}"


def _bar(pos, length, width=8):
    if length <= 0:
        return "─" * width
    filled = max(0, min(width, round(width * (pos / length))))
    return ("━" * filled) + ("─" * (width - filled))


def _format_payload(mode, player, status, title, artist, pos, length, loop_mode):
    if not player:
        return {"text": "", "class": "idle"}
    if mode == "play":
        icon = "󰏤" if status == "Playing" else "󰐊"
        return {"text": icon, "tooltip": f"{status} ({player})", "class": status.lower()}
    if mode == "repeat":
        lm = loop_mode or "None"
        icon = "󰑘" if lm == "Track" else ("󰑖" if lm == "Playlist" else "󰑗")
        cls = "active" if lm != "None" else "off"
        return {"text": icon, "tooltip": f"Repeat: {lm}", "class": cls}
    bar_str = _bar(pos, length, 8)
    time_str = f"{_fmt_mmss(pos)}/{_fmt_mmss(length)}" if length > 0 else _fmt_mmss(pos)
    tip = f"{artist} — {title}" if artist else title
    return {"text": f"{bar_str}  {time_str}", "tooltip": tip, "class": status.lower()}


def _payload(mode, snapshot):
    return _format_payload(
        mode, snapshot.get("id"), snapshot.get("status", ""), snapshot.get("title", ""),
        snapshot.get("artist", ""), snapshot.get("position", 0), snapshot.get("length", 0),
        snapshot.get("loop"),
    )


def _snapshot():
    try:
        response = subprocess.run(
            QS + ["call", "media", "barSnapshot"], check=True, timeout=2,
            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        return json.loads(response.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return {}


def _watch(mode):
    last_output = None

    def emit(snapshot):
        nonlocal last_output
        output = _payload(mode, snapshot)
        if output != last_output:
            print(json.dumps(output), flush=True)
            last_output = output

    def finish(*_):
        raise SystemExit(0)

    signal.signal(signal.SIGTERM, finish)
    signal.signal(signal.SIGINT, finish)
    while True:
        listener = subprocess.Popen(
            QS + ["listen", "media", "updated"],
            text=True, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        try:
            emit(_snapshot())
            for line in listener.stdout:
                try:
                    snapshot = json.loads(line)
                except ValueError:
                    continue
                if isinstance(snapshot, dict):
                    emit(snapshot)
        finally:
            if listener.poll() is None:
                listener.terminate()
            try:
                listener.wait(timeout=1)
            except subprocess.TimeoutExpired:
                listener.kill()
                listener.wait()
        emit({})
        time.sleep(0.5)


def main():
    args = sys.argv[1:]
    try:
        if len(args) >= 2 and args[0] == "--cmd":
            subprocess.run(QS + ["call", "media", "command", args[1]], timeout=3, stdout=subprocess.DEVNULL)
        elif args and args[0] == "--watch":
            _watch(args[1] if len(args) >= 2 else "bar")
        else:
            print(json.dumps(_payload(args[0] if args else "bar", _snapshot())))
    except (OSError, subprocess.SubprocessError):
        return


if __name__ == "__main__":
    main()
