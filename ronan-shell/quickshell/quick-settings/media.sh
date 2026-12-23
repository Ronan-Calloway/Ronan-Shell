#!/bin/sh
# Media probe for the Quickshell quick settings panel.
# Prints: status<TAB>artist<TAB>title<TAB>localArtPath
command -v playerctl >/dev/null 2>&1 || exit 0
raw="$(playerctl -p spotify metadata --format '{{artist}}	{{title}}	{{mpris:artUrl}}' 2>/dev/null)"
[ -n "$raw" ] || exit 0
st="$(playerctl -p spotify status 2>/dev/null)"
printf '%s\t%s\n' "$raw" "$st" | /usr/bin/python3 -c '
import hashlib, json, os, sys, urllib.parse, urllib.request

line = sys.stdin.readline().rstrip("\n")
parts = line.split("\t")
artist = parts[0] if len(parts) > 0 else ""
title = parts[1] if len(parts) > 1 else ""
art = parts[2] if len(parts) > 2 else ""
status = parts[3] if len(parts) > 3 else ""

resolved = ""
if art.startswith("file://"):
    path = urllib.parse.unquote(urllib.parse.urlparse(art).path)
    if os.path.isfile(path):
        resolved = path
elif art.startswith(("http://", "https://")):
    cache_dir = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "ronan-shell", "quick-settings-art")
    ext = os.path.splitext(urllib.parse.urlparse(art).path)[1] or ".img"
    cache_file = os.path.join(cache_dir, hashlib.sha1(art.encode("utf-8")).hexdigest() + ext)
    if not os.path.isfile(cache_file):
        try:
            os.makedirs(cache_dir, exist_ok=True)
            req = urllib.request.Request(art, headers={"User-Agent": "ronan-shell/2.0"})
            with urllib.request.urlopen(req, timeout=2.5) as resp:
                data = resp.read(4 * 1024 * 1024)
            tmp = cache_file + ".tmp"
            with open(tmp, "wb") as fh:
                fh.write(data)
            os.replace(tmp, cache_file)
        except Exception:
            pass
    if os.path.isfile(cache_file):
        resolved = cache_file

print("\t".join((status, artist, title, resolved)))
'
