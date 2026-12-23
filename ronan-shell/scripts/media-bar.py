#!/usr/bin/env python3
"""Universal Waybar media-bar helper (progress bar + mm:ss + play/prev/next/repeat) for any music player."""

import json
import shutil
import subprocess
import sys

BROWSER_PLAYERS = (
    "firefox", "chromium", "chrome", "brave", "vivaldi",
    "zen", "firedragon", "librewolf", "edge", "opera",
)


def _out(cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()


def _pick_music_player():
    if not shutil.which("playerctl"):
        return ""
    try:
        players = _out(["playerctl", "-l"]).splitlines()
    except (OSError, subprocess.SubprocessError):
        return ""
    music_players = [p for p in players if not any(b in p.lower() for b in BROWSER_PLAYERS)]
    if not music_players:
        return ""
    for p in music_players:
        try:
            if _out(["playerctl", "-p", p, "status"]) == "Playing":
                return p
        except (OSError, subprocess.SubprocessError):
            pass
    return music_players[0]


def _fmt_mmss(secs):
    s = max(0, int(secs))
    return f"{s // 60}:{s % 60:02d}"


def _bar(pos, length, width=8):
    if length <= 0:
        return "─" * width
    filled = max(0, min(width, round(width * (pos / length))))
    return ("━" * filled) + ("─" * (width - filled))


def _print_state(mode="bar"):
    p = _pick_music_player()
    if not p:
        print(json.dumps({"text": "", "class": "idle"}))
        return
    try:
        status = _out(["playerctl", "-p", p, "status"])
        title = _out(["playerctl", "-p", p, "metadata", "--format", "{{title}}"])
        artist = _out(["playerctl", "-p", p, "metadata", "--format", "{{artist}}"])
        pos_s = _out(["playerctl", "-p", p, "position"])
        len_s = _out(["playerctl", "-p", p, "metadata", "--format", "{{mpris:length}}"])
        pos = float(pos_s) if pos_s else 0.0
        length = (float(len_s) / 1_000_000.0) if len_s else 0.0
    except (OSError, subprocess.SubprocessError, ValueError):
        print(json.dumps({"text": "", "class": "idle"}))
        return

    if mode == "play":
        icon = "󰏤" if status == "Playing" else "󰐊"
        print(json.dumps({"text": icon, "tooltip": f"{status} ({p})", "class": status.lower()}))
        return

    if mode == "repeat":
        loop_mode = "None"
        try:
            loop_mode = _out(["playerctl", "-p", p, "loop"])
        except (OSError, subprocess.SubprocessError):
            pass
        icon = "󰑘" if loop_mode == "Track" else ("󰑖" if loop_mode == "Playlist" else "󰑗")
        cls = "active" if loop_mode != "None" else "off"
        print(json.dumps({"text": icon, "tooltip": f"Repeat: {loop_mode}", "class": cls}))
        return

    bar_str = _bar(pos, length, 8)
    time_str = f"{_fmt_mmss(pos)}/{_fmt_mmss(length)}" if length > 0 else _fmt_mmss(pos)
    tip = f"{artist} — {title}" if artist else title
    print(json.dumps({"text": f"{bar_str}  {time_str}", "tooltip": tip, "class": status.lower()}))


def _run_cmd(cmd):
    p = _pick_music_player()
    if not p:
        return
    if cmd == "loop":
        try:
            cur = _out(["playerctl", "-p", p, "loop"])
        except (OSError, subprocess.SubprocessError):
            cur = "None"
        nxt = "Track" if cur == "None" else ("Playlist" if cur == "Track" else "None")
        subprocess.run(["playerctl", "-p", p, "loop", nxt], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif cmd in ("play-pause", "next", "previous", "stop"):
        subprocess.run(["playerctl", "-p", p, cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "--cmd":
        _run_cmd(args[1])
        return
    mode = args[0] if args else "bar"
    _print_state(mode)


if __name__ == "__main__":
    main()

