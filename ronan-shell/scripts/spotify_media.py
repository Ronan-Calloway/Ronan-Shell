#!/usr/bin/python3
"""Spotify-only media service for Ronan Shell popups.

All MPRIS queries, transport actions, album-art caching and LRCLIB lyrics go
through this module.  The player allowlist is deliberately restricted to
Spotify so Firefox/YouTube sessions can never bleed into the dashboard or
receive media-control commands.
"""
import hashlib
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.parse
import urllib.request

import ronan_common

PLAYER_ALLOWLIST = ("spotify",)
DEFAULT_PLAYER = PLAYER_ALLOWLIST[0]
PLAYERCTL_BIN = "playerctl"

ART_CACHE_DIR = os.path.join(ronan_common.RUNTIME_DIR, "art-cache")
LYRICS_CACHE_DIR = os.path.join(ronan_common.RUNTIME_DIR, "lyrics-cache")

# Positive lyrics are stable; negative results (or old cache files without a
# timestamp) are retried periodically so a transient LRCLIB miss never sticks
# for the lifetime of the runtime directory.
LYRICS_POS_TTL = 7 * 24 * 60 * 60
LYRICS_NEG_TTL = 30 * 60

_META_SEP = "\x1f"
_META_FMT = _META_SEP.join(
    (
        "{{status}}",
        "{{playerName}}",
        "{{artist}}",
        "{{title}}",
        "{{album}}",
        "{{mpris:artUrl}}",
        "{{position}}",
        "{{mpris:length}}",
        "{{shuffle}}",
        "{{loop}}",
        "{{mpris:trackid}}",
    )
)


def playerctl_available():
    return bool(shutil.which(PLAYERCTL_BIN))


def _run_playerctl(*args, timeout=1.5):
    if not playerctl_available():
        return ""
    return ronan_common.run_output(PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, *args, timeout=timeout)


def _norm_shuffle(raw):
    val = (raw or "").strip().lower()
    if val in ("on", "true", "1", "yes"):
        return "On"
    return "Off"


def _norm_loop(raw):
    val = (raw or "").strip().lower()
    if val == "track":
        return "Track"
    if val == "playlist":
        return "Playlist"
    return "None"


def _safe_float(raw, scale=1.0):
    try:
        return max(0.0, float(str(raw).strip()) / scale)
    except (TypeError, ValueError):
        return 0.0


def query_spotify():
    """Return normalized Spotify state, or None when Spotify MPRIS is absent."""
    if not playerctl_available():
        return None
    out = _run_playerctl("metadata", "--format", _META_FMT)
    if not out:
        return None
    out = out.rstrip("\r\n")
    parts = out.split(_META_SEP)
    while len(parts) < 11:
        parts.append("")
    (
        status,
        player_name,
        artist,
        title,
        album,
        art_url,
        pos_us,
        length_us,
        shuffle,
        loop,
        trackid,
    ) = [p.strip() for p in parts[:11]]
    if not (status or title or artist or player_name):
        return None
    return {
        "player": DEFAULT_PLAYER,
        "status": status or "Stopped",
        "player_name": player_name or "Spotify",
        "artist": artist,
        "title": title,
        "album": album,
        "art_url": art_url,
        "pos": _safe_float(pos_us, 1_000_000.0),
        "length": _safe_float(length_us, 1_000_000.0),
        "shuffle": _norm_shuffle(shuffle),
        "loop": _norm_loop(loop),
        "trackid": trackid,
    }


def track_identity(state):
    if not state:
        return None
    return (
        state.get("trackid") or "",
        state.get("artist") or "",
        state.get("title") or "",
        state.get("album") or "",
        state.get("art_url") or "",
        int(round(float(state.get("length") or 0.0))),
    )


def action(name):
    """Send a transport action to Spotify only."""
    mapping = {
        "play-pause": ["play-pause"],
        "toggle": ["play-pause"],
        "play": ["play"],
        "pause": ["pause"],
        "next": ["next"],
        "previous": ["previous"],
        "prev": ["previous"],
        "stop": ["stop"],
    }
    args = mapping.get(str(name or "").strip())
    if not args or not playerctl_available():
        return False
    return ronan_common.launch_detached([PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, *args])


def seek(seconds):
    """Seek Spotify to an absolute position in seconds."""
    if not playerctl_available():
        return False
    try:
        pos = max(0.0, float(seconds))
    except (TypeError, ValueError):
        return False
    return ronan_common.launch_detached(
        [PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, "position", f"{pos:.3f}"]
    )


def seek_relative(delta):
    if not playerctl_available():
        return False
    try:
        step = int(round(float(delta)))
    except (TypeError, ValueError):
        return False
    if step == 0:
        return False
    sign = "+" if step > 0 else "-"
    return ronan_common.launch_detached(
        [PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, "position", f"{abs(step)}{sign}"]
    )


def toggle_shuffle():
    if not playerctl_available():
        return False
    return ronan_common.launch_detached(
        [PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, "shuffle", "Toggle"]
    )


def set_shuffle(enabled):
    if not playerctl_available():
        return False
    mode = "On" if enabled else "Off"
    return ronan_common.launch_detached(
        [PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, "shuffle", mode]
    )


def next_loop_mode(current):
    cur = _norm_loop(current)
    if cur == "None":
        return "Playlist"
    if cur == "Playlist":
        return "Track"
    return "None"


def set_loop(mode):
    if not playerctl_available():
        return False
    mode = _norm_loop(mode)
    return ronan_common.launch_detached(
        [PLAYERCTL_BIN, "-p", DEFAULT_PLAYER, "loop", mode]
    )


def toggle_loop(current):
    return set_loop(next_loop_mode(current))


def open_spotify():
    """Launch the desktop Spotify client (not a browser URL)."""
    if not playerctl_available():
        # Still allow launching if the desktop binary itself exists.
        pass
    if shutil.which("spotify"):
        return ronan_common.launch_detached(["spotify"])
    if shutil.which("gtk-launch"):
        return ronan_common.launch_detached(["gtk-launch", "spotify"])
    return ronan_common.launch_detached(["xdg-open", "spotify:"])


def art_cache_path(art_url):
    if not art_url:
        return ""
    if art_url.startswith("file://"):
        return urllib.parse.unquote(urllib.parse.urlparse(art_url).path)
    if art_url.startswith(("http://", "https://")):
        os.makedirs(ART_CACHE_DIR, exist_ok=True)
        ext = os.path.splitext(urllib.parse.urlparse(art_url).path)[1] or ".img"
        digest = hashlib.sha1(art_url.encode("utf-8")).hexdigest()
        return os.path.join(ART_CACHE_DIR, digest + ext)
    return ""


def fetch_art(art_url, timeout=5.0):
    """Return a local path for album art, downloading http(s) URLs once."""
    path = art_cache_path(art_url)
    if not path:
        return ""
    if art_url.startswith("file://"):
        return path if os.path.isfile(path) else ""
    if os.path.isfile(path) and os.path.getsize(path) > 0:
        return path
    if not art_url.startswith(("http://", "https://")):
        return ""
    tmp = path + f".tmp.{os.getpid()}"
    try:
        req = urllib.request.Request(art_url, headers={"User-Agent": "ronan-shell/2.0"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read()
        if not data:
            return ""
        with open(tmp, "wb") as fh:
            fh.write(data)
        os.replace(tmp, path)
        return path
    except (OSError, urllib.error.URLError, ValueError):
        try:
            if os.path.exists(tmp):
                os.unlink(tmp)
        except OSError:
            pass
        return ""


def clean_track_query(title, artist):
    cleaned = re.sub(
        r"\s*[\(\[](?:official\s*(?:music\s*)?video|official\s*audio|lyrics?|mv|hd|4k|tiktok\s*version|live|remix|audio)[\)\]]",
        "",
        title or "",
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—")
    return cleaned, (artist or "").strip()


def parse_lrc(synced_text):
    pattern = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
    entries = []
    for raw_line in (synced_text or "").splitlines():
        matches = list(pattern.finditer(raw_line))
        if not matches:
            continue
        text = pattern.sub("", raw_line).strip() or "♪"
        for m in matches:
            ts = int(m.group(1)) * 60.0 + float(m.group(2))
            entries.append((ts, text))
    entries.sort(key=lambda item: item[0])
    return entries


def _lyrics_cache_path(artist, title):
    os.makedirs(LYRICS_CACHE_DIR, exist_ok=True)
    key = hashlib.sha1(f"{artist}\0{title}".encode("utf-8")).hexdigest()
    return os.path.join(LYRICS_CACHE_DIR, f"{key}.json")


def _load_lyrics_cache(cache_path):
    try:
        with open(cache_path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
    except (OSError, json.JSONDecodeError, ValueError):
        return None
    if not isinstance(raw, dict):
        return None
    fetched_at = raw.get("fetched_at")
    if not isinstance(fetched_at, (int, float)):
        # Legacy cache entries have no timestamp: treat as stale so misses retry.
        return {"synced": raw.get("synced") or "", "plain": raw.get("plain") or "", "fetched_at": 0.0}
    return {
        "synced": raw.get("synced") or "",
        "plain": raw.get("plain") or "",
        "fetched_at": float(fetched_at),
    }


def _lyrics_cache_fresh(entry, now=None):
    if entry is None:
        return False
    now = time.time() if now is None else now
    positive = bool(entry.get("synced") or entry.get("plain"))
    ttl = LYRICS_POS_TTL if positive else LYRICS_NEG_TTL
    fetched_at = float(entry.get("fetched_at") or 0.0)
    return fetched_at > 0 and (now - fetched_at) < ttl


def _save_lyrics_cache(cache_path, result):
    payload = {
        "synced": result.get("synced") or "",
        "plain": result.get("plain") or "",
        "fetched_at": time.time(),
    }
    try:
        tmp = cache_path + f".tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh)
        os.replace(tmp, cache_path)
    except OSError:
        pass


def fetch_lyrics(artist, title, force=False):
    """Fetch synced/plain lyrics from LRCLIB with positive/negative TTL cache.

    Returns {"synced": str, "plain": str, "cached": bool, "error": bool}.
    Network failures are not written as negatives so the next request can retry.
    """
    cache_path = _lyrics_cache_path(artist or "", title or "")
    cached = _load_lyrics_cache(cache_path)
    if not force and _lyrics_cache_fresh(cached):
        return {
            "synced": cached["synced"],
            "plain": cached["plain"],
            "cached": True,
            "error": False,
        }

    headers = {"User-Agent": "ronan-shell/2.0 (https://github.com/ronan-shell)"}
    result = {"synced": "", "plain": ""}
    had_network_error = False

    def _get_json(url, timeout=5.0):
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))

    clean_title, clean_artist = clean_track_query(title, artist)
    if clean_artist and clean_title:
        try:
            q = urllib.parse.urlencode({"artist_name": clean_artist, "track_name": clean_title})
            data = _get_json(f"https://lrclib.net/api/get?{q}")
            if isinstance(data, dict) and (data.get("syncedLyrics") or data.get("plainLyrics")):
                result = {
                    "synced": data.get("syncedLyrics") or "",
                    "plain": data.get("plainLyrics") or "",
                }
        except urllib.error.HTTPError as exc:
            # 404 is a definitive miss, not a connectivity problem.
            if exc.code != 404:
                had_network_error = True
        except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError):
            had_network_error = True

    if not result["synced"] and not result["plain"]:
        query_str = f"{clean_artist} {clean_title}".strip() or clean_title
        if query_str:
            try:
                q = urllib.parse.urlencode({"q": query_str})
                items = _get_json(f"https://lrclib.net/api/search?{q}")
                if isinstance(items, list):
                    best = next(
                        (it for it in items if it.get("syncedLyrics")),
                        next((it for it in items if it.get("plainLyrics")), None),
                    )
                    if best is not None:
                        result = {
                            "synced": best.get("syncedLyrics") or "",
                            "plain": best.get("plainLyrics") or "",
                        }
            except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError):
                had_network_error = True

    if had_network_error and not result["synced"] and not result["plain"]:
        if cached is not None:
            return {
                "synced": cached["synced"],
                "plain": cached["plain"],
                "cached": True,
                "error": True,
            }
        return {"synced": "", "plain": "", "cached": False, "error": True}

    _save_lyrics_cache(cache_path, result)
    return {
        "synced": result["synced"],
        "plain": result["plain"],
        "cached": False,
        "error": False,
    }
