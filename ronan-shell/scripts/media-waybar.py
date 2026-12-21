#!/usr/bin/python3
"""Waybar JSON provider for Spotify now-playing with inline progress (Golden Glass HUD)."""
import html
import json
import os
import re
import shutil
import subprocess
import sys

SETTINGS_FILE = os.path.expanduser("~/.config/ronan-shell/shell-settings.json")
SPOTIFY_PLAYER = "spotify"

DEFAULT_ACCENT = "#f5bf56"
DEFAULT_TERTIARY = "#ffe084"
DEFAULT_MUTED = "#7f86a3"
DEFAULT_SUBTEXT = "#c2c7d6"
DEFAULT_ELAPSED = "#a3b5ee"
MONO = "JetBrainsMono Nerd Font"
BAR_CELLS = 10
TITLE_MAX = 32
ARTIST_MAX = 16
SEP = "\x1f"


def _run(cmd, timeout=1.5):
    try:
        res = subprocess.run(
            cmd,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
        return res.stdout if res.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _query_player(player=SPOTIFY_PLAYER):
    if not shutil.which("playerctl"):
        return None
    fmt = SEP.join(
        [
            "{{status}}",
            "{{playerName}}",
            "{{artist}}",
            "{{title}}",
            "{{album}}",
            "{{position}}",
            "{{mpris:length}}",
        ]
    )
    out = _run(["playerctl", "-p", player, "metadata", "--format", fmt])
    if not out:
        return None
    out = out.rstrip("\r\n")
    parts = out.split(SEP)
    while len(parts) < 7:
        parts.append("")
    status, name, artist, title, album, pos_raw, len_raw = parts[:7]
    if not title and not artist and not name:
        return None
    try:
        pos = int(float(pos_raw))
    except (TypeError, ValueError):
        pos = 0
    try:
        length = int(float(len_raw))
    except (TypeError, ValueError):
        length = 0
    return {
        "player": player,
        "status": status.strip(),
        "name": name.strip() or player,
        "artist": artist.strip(),
        "title": title.strip(),
        "album": album.strip(),
        "pos": pos,
        "length": length,
    }


def _pick_player():
    """Spotify only — never let browser/YouTube MPRIS sessions bleed into the bar."""
    info = _query_player(SPOTIFY_PLAYER)
    if not info:
        return None
    if info["status"] not in ("Playing", "Paused"):
        return None
    return info


def _load_accent():
    try:
        with open(SETTINGS_FILE, "r", encoding="utf-8") as fh:
            accent = json.load(fh).get("appearance", {}).get("accent", "")
        if isinstance(accent, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", accent):
            return accent
    except (OSError, ValueError, TypeError):
        pass
    return DEFAULT_ACCENT


def _esc(text):
    return html.escape(" ".join(str(text).split()), quote=False)


def _truncate(text, limit):
    text = " ".join(str(text).split())
    if len(text) <= limit:
        return text
    return text[: max(1, limit - 1)].rstrip() + "…"


def _fmt_time(us):
    seconds = max(0, int(round(us / 1_000_000)))
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def _progress_bar(info, accent):
    total = info["length"]
    if total > 0:
        pct = max(0.0, min(100.0, 100.0 * info["pos"] / total))
        filled = min(BAR_CELLS - 1, int(round(pct / 100.0 * (BAR_CELLS - 1))))
    else:
        filled = 0
    empty = max(0, BAR_CELLS - 1 - filled)
    return (
        f'<span foreground="{accent}" font_family="{MONO}">{"━" * filled}</span>'
        f'<span foreground="{DEFAULT_TERTIARY}" font_family="{MONO}">●</span>'
        f'<span foreground="{DEFAULT_MUTED}" font_family="{MONO}">{"─" * empty}</span>'
    )


def _marquee(text, width=18, playing=True):
    import time as _time
    clean = " ".join(str(text).split())
    if len(clean) <= width:
        return clean
    if not playing:
        return clean[: max(1, width - 1)].rstrip() + "…"
    loop = clean + "   ·   "
    n = len(loop)
    # Advance ~2 chars/sec for readable, smooth running text inside Waybar
    offset = int(_time.time() * 2) % n
    doubled = loop + loop
    return doubled[offset : offset + width]


def _render(info):
    accent = _load_accent()
    playing = info["status"] == "Playing"
    state_icon = "󰏤" if playing else "󰐊"
    raw_title = info["title"] or info["name"]
    title = _marquee(raw_title, width=18, playing=playing)

    artist = _truncate(info["artist"], ARTIST_MAX)
    pos_txt = _fmt_time(info["pos"])
    len_txt = _fmt_time(info["length"]) if info["length"] > 0 else "LIVE"
    parts = [
        f'<span foreground="{accent}" font_family="{MONO}">{state_icon}</span>',
        f'<span foreground="{DEFAULT_ELAPSED}" font_family="{MONO}" font_size="small">{pos_txt}</span>',
        _progress_bar(info, accent),
        f'<span foreground="{DEFAULT_SUBTEXT}" font_family="{MONO}" font_size="small">{len_txt}</span>',
    ]
    line = "\u2002".join(parts)

    tip_lines = [raw_title]
    if artist:
        tip_lines.append(artist)
    if info["album"]:
        tip_lines.append(info["album"])
    tip_lines.append(f"{info['name']} · {info['status']}")
    tip_lines.append(f"{pos_txt} / {len_txt}")
    tip_lines.append(
        "Left click: play/pause · Middle: previous · Right: next · Scroll: seek ±5s"
    )

    return {
        "text": line,
        "tooltip": "\n".join(tip_lines),
        "class": ["playing" if playing else "paused"],
    }


def _hidden():
    return {"text": "", "tooltip": "", "class": ["stopped", "empty"]}


def _handle_action(action):
    commands = {
        "play-pause": ["play-pause"],
        "play": ["play"],
        "pause": ["pause"],
        "next": ["next"],
        "previous": ["previous"],
        "seek+5": ["position", "5+"],
        "seek-5": ["position", "5-"],
        "seek+10": ["position", "10+"],
        "seek-10": ["position", "10-"],
    }
    args = commands.get(action)
    if not args:
        return 0
    _run(["playerctl", "-p", SPOTIFY_PLAYER] + args, timeout=2.0)
    return 0


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--action":
        return _handle_action(sys.argv[2])

    info = _pick_player()
    payload = _render(info) if info else _hidden()
    print(json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
