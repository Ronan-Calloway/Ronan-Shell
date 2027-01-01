#!/usr/bin/env python3
"""Universal Waybar media-bar helper (progress bar + mm:ss + play/prev/next/repeat) for any music player.

Supports event-driven D-Bus `--watch <play|repeat|bar>` mode (0% idle CPU, zero subprocess polling)
as well as legacy one-shot `play|repeat|bar` and `--cmd <action>` invocations.
"""

import json
import shutil
import signal
import subprocess
import sys

BROWSER_PLAYERS = (
    "firefox", "chromium", "chrome", "brave", "vivaldi",
    "zen", "firedragon", "librewolf", "edge", "opera",
)

MPRIS_PREFIX = "org.mpris.MediaPlayer2."
MPRIS_PATH = "/org/mpris/MediaPlayer2"
MPRIS_PLAYER_IFACE = "org.mpris.MediaPlayer2.Player"
DBUS_PROPS_IFACE = "org.freedesktop.DBus.Properties"


def _out(cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()


def _is_music_player(name):
    low = name.lower()
    return not any(b in low for b in BROWSER_PLAYERS)


def _pick_music_player():
    if not shutil.which("playerctl"):
        return ""
    try:
        players = _out(["playerctl", "-l"]).splitlines()
    except (OSError, subprocess.SubprocessError):
        return ""
    music_players = [p for p in players if _is_music_player(p)]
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


def _print_state(mode="bar"):
    p = _pick_music_player()
    if not p:
        print(json.dumps({"text": "", "class": "idle"}))
        return
    try:
        raw = _out([
            "playerctl", "-p", p, "metadata", "--format",
            "{{status}}\t{{title}}\t{{artist}}\t{{position}}\t{{mpris:length}}\t{{loop}}",
        ])
        parts = raw.split("\t")
        while len(parts) < 6:
            parts.append("")
        status, title, artist, pos_us, len_us, loop_mode = parts[:6]
        pos = (float(pos_us) / 1_000_000.0) if pos_us else 0.0
        length = (float(len_us) / 1_000_000.0) if len_us else 0.0
    except (OSError, subprocess.SubprocessError, ValueError):
        print(json.dumps({"text": "", "class": "idle"}))
        return
    print(json.dumps(_format_payload(mode, p, status, title, artist, pos, length, loop_mode)))


def _dbus_list_music_players(bus):
    try:
        res = bus.call_sync(
            "org.freedesktop.DBus",
            "/org/freedesktop/DBus",
            "org.freedesktop.DBus",
            "ListNames",
            None,
            None,
            0,
            500,
            None,
        )
        names = res.unpack()[0]
    except Exception:
        return []
    out = []
    for name in names:
        if not name.startswith(MPRIS_PREFIX):
            continue
        short = name[len(MPRIS_PREFIX):]
        if _is_music_player(short):
            out.append((name, short))
    out.sort(key=lambda x: x[1])
    return out


def _dbus_get_player_props(bus, bus_name, GLib):
    try:
        res = bus.call_sync(
            bus_name,
            MPRIS_PATH,
            DBUS_PROPS_IFACE,
            "GetAll",
            GLib.Variant("(s)", (MPRIS_PLAYER_IFACE,)),
            None,
            0,
            400,
            None,
        )
        props = res.unpack()[0]
    except Exception:
        return None
    status = str(props.get("PlaybackStatus") or "Stopped")
    meta = props.get("Metadata") or {}
    title = str(meta.get("xesam:title") or "")
    raw_artist = meta.get("xesam:artist")
    if isinstance(raw_artist, (list, tuple)):
        artist = ", ".join(str(a) for a in raw_artist if a)
    else:
        artist = str(raw_artist or "")
    try:
        pos = max(0.0, float(props.get("Position") or 0) / 1_000_000.0)
    except (TypeError, ValueError):
        pos = 0.0
    try:
        length = max(0.0, float(meta.get("mpris:length") or 0) / 1_000_000.0)
    except (TypeError, ValueError):
        length = 0.0
    loop_mode = str(props.get("LoopStatus") or "None")
    return {
        "status": status,
        "title": title,
        "artist": artist,
        "pos": pos,
        "length": length,
        "loop": loop_mode,
    }


def _dbus_get_position(bus, bus_name, GLib):
    try:
        res = bus.call_sync(
            bus_name,
            MPRIS_PATH,
            DBUS_PROPS_IFACE,
            "Get",
            GLib.Variant("(ss)", (MPRIS_PLAYER_IFACE, "Position")),
            None,
            0,
            300,
            None,
        )
        val = res.unpack()[0]
        return max(0.0, float(val) / 1_000_000.0)
    except Exception:
        return None


def _watch_mode(mode="bar"):
    from gi.repository import Gio, GLib

    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    loop = GLib.MainLoop()
    state = {
        "last_line": None,
        "active_bus": "",
        "active_short": "",
        "props": None,
        "tick_id": 0,
        "refresh_pending": False,
    }

    def _emit(payload):
        line = json.dumps(payload, ensure_ascii=False)
        if line != state["last_line"]:
            state["last_line"] = line
            try:
                sys.stdout.write(line + "\n")
                sys.stdout.flush()
            except BrokenPipeError:
                loop.quit()

    def _stop_tick():
        if state["tick_id"]:
            GLib.source_remove(state["tick_id"])
            state["tick_id"] = 0

    def _on_tick():
        if not state["active_bus"] or not state["props"] or state["props"]["status"] != "Playing":
            state["tick_id"] = 0
            return False
        pos = _dbus_get_position(bus, state["active_bus"], GLib)
        if pos is None:
            _schedule_refresh()
            return True
        p = state["props"]
        p["pos"] = pos
        _emit(_format_payload(mode, state["active_short"], p["status"], p["title"], p["artist"], p["pos"], p["length"], p["loop"]))
        return True

    def _refresh_now():
        state["refresh_pending"] = False
        players = _dbus_list_music_players(bus)
        chosen_bus = ""
        chosen_short = ""
        chosen_props = None
        for bname, short in players:
            props = _dbus_get_player_props(bus, bname, GLib)
            if props is None:
                continue
            if chosen_props is None:
                chosen_bus, chosen_short, chosen_props = bname, short, props
            if props["status"] == "Playing":
                chosen_bus, chosen_short, chosen_props = bname, short, props
                break

        state["active_bus"] = chosen_bus
        state["active_short"] = chosen_short
        state["props"] = chosen_props

        if chosen_props is None:
            _stop_tick()
            _emit({"text": "", "class": "idle"})
            return False

        _emit(
            _format_payload(
                mode,
                chosen_short,
                chosen_props["status"],
                chosen_props["title"],
                chosen_props["artist"],
                chosen_props["pos"],
                chosen_props["length"],
                chosen_props["loop"],
            )
        )
        if mode == "bar" and chosen_props["status"] == "Playing":
            if not state["tick_id"]:
                state["tick_id"] = GLib.timeout_add(1000, _on_tick)
        else:
            _stop_tick()
        return False

    def _schedule_refresh(*_args):
        if not state["refresh_pending"]:
            state["refresh_pending"] = True
            GLib.timeout_add(60, _refresh_now)

    def _on_name_owner_changed(_conn, _sender, _path, _iface, _signal, params):
        try:
            name = params.unpack()[0]
        except Exception:
            return
        if isinstance(name, str) and name.startswith(MPRIS_PREFIX):
            _schedule_refresh()

    bus.signal_subscribe(
        None,
        DBUS_PROPS_IFACE,
        "PropertiesChanged",
        MPRIS_PATH,
        MPRIS_PLAYER_IFACE,
        0,
        _schedule_refresh,
    )
    bus.signal_subscribe(
        None,
        MPRIS_PLAYER_IFACE,
        "Seeked",
        MPRIS_PATH,
        None,
        0,
        _schedule_refresh,
    )
    bus.signal_subscribe(
        "org.freedesktop.DBus",
        "org.freedesktop.DBus",
        "NameOwnerChanged",
        "/org/freedesktop/DBus",
        None,
        0,
        _on_name_owner_changed,
    )

    signal.signal(signal.SIGTERM, lambda *_: loop.quit())
    signal.signal(signal.SIGINT, lambda *_: loop.quit())
    _refresh_now()
    try:
        loop.run()
    except (KeyboardInterrupt, BrokenPipeError):
        pass
    finally:
        _stop_tick()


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
    if args and args[0] == "--watch":
        mode = args[1] if len(args) >= 2 else "bar"
        _watch_mode(mode)
        return
    mode = args[0] if args else "bar"
    _print_state(mode)


if __name__ == "__main__":
    main()
