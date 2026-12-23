#!/usr/bin/env python3
"""Fetch and parse synced/plain lyrics via spotify_media for Quickshell dashboard."""
import json
import os
import sys


def _import_spotify_media():
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [
        os.path.abspath(os.path.join(here, "..", "..", "scripts")),
        os.path.expanduser("~/.config/ronan-shell/scripts"),
    ]
    for path in candidates:
        if os.path.isdir(path) and path not in sys.path:
            sys.path.insert(0, path)
    import spotify_media  # type: ignore
    return spotify_media


def main():
    args = sys.argv[1:]
    force = False
    if "--force" in args:
        force = True
        args = [a for a in args if a != "--force"]

    artist = args[0] if len(args) > 0 else ""
    title = args[1] if len(args) > 1 else ""

    if not title.strip():
        print(json.dumps({
            "artist": artist,
            "title": title,
            "mode": "idle",
            "cached": False,
            "lines": [],
        }))
        return

    try:
        sm = _import_spotify_media()
        low_title = title.lower()
        low_artist = artist.lower()
        is_special_monster = (
            ("monster (kaibutsu)" in low_title)
            or ("yoasobi - monster" in low_title)
            or ("monster" in low_title and "yoasobi" in low_artist)
            or ("怪物" in low_title and "yoasobi" in low_artist)
        )
        if is_special_monster:
            here = os.path.dirname(os.path.abspath(__file__))
            for lrc_path in (
                os.path.expanduser("~/Music/YOASOBI - Monster (Kaibutsu).lrc"),
                os.path.join(here, "special-yoasobi-monster.lrc"),
            ):
                if os.path.isfile(lrc_path):
                    with open(lrc_path, "r", encoding="utf-8") as fh:
                        special_lrc = fh.read()
                    if special_lrc.strip():
                        lines = [{"ts": round(float(ts), 3), "text": text} for ts, text in sm.parse_lrc(special_lrc)]
                        print(json.dumps({
                            "ok": True,
                            "artist": artist,
                            "title": title,
                            "mode": "synced",
                            "cached": True,
                            "lines": lines,
                        }))
                        return
        data = sm.fetch_lyrics(artist, title, force=force)
    except Exception:
        print(json.dumps({
            "ok": False,
            "artist": artist,
            "title": title,
            "mode": "error",
            "cached": False,
            "lines": [],
        }))
        return

    synced_raw = (data or {}).get("synced") or ""
    plain_raw = (data or {}).get("plain") or ""
    cached = bool((data or {}).get("cached"))
    is_error = bool((data or {}).get("error"))

    lines = []
    mode = "empty"
    if synced_raw:
        mode = "synced"
        for ts, text in sm.parse_lrc(synced_raw):
            lines.append({"ts": round(float(ts), 3), "text": text})
    elif plain_raw:
        mode = "plain"
        for raw_line in plain_raw.splitlines():
            txt = raw_line.strip()
            lines.append({"ts": -1.0, "text": txt if txt else " "})
    elif is_error:
        mode = "error"

    print(json.dumps({
        "ok": True,
        "artist": artist,
        "title": title,
        "mode": mode,
        "cached": cached,
        "lines": lines,
    }))


if __name__ == "__main__":
    main()

