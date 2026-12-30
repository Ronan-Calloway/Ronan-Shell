#!/usr/bin/env bash
# Shared helper library for Ronan-Shell GNOME Files (Nautilus) Power Suite scripts.

FREEBSD_HOST="127.0.0.1"
FREEBSD_PORT="2222"
FREEBSD_USER="ronancalloway"
FREEBSD_INSTANCE="default"
FREEBSD_SFTP_URI="sftp://${FREEBSD_USER}@${FREEBSD_HOST}:${FREEBSD_PORT}/"
FREEBSD_ROOT_DIR="${HOME}/FreeBSD/Root"
FREEBSD_HOME_DIR="${HOME}/FreeBSD/Home"
FREEBSD_HELPER="${HOME}/.config/ronan-shell/scripts/freebsd-nautilus-mount.py"
BSDCTL_BIN="${HOME}/.local/bin/bsdctl"

notify_info() {
    local title="$1"
    local body="${2:-}"
    notify-send -a "GNOME Files" -i system-file-manager "$title" "$body" >/dev/null 2>&1 || true
}

notify_err() {
    local title="$1"
    local body="${2:-}"
    notify-send -a "GNOME Files" -u critical -i dialog-error "$title" "$body" >/dev/null 2>&1 || true
}

clip_copy() {
    local text="$1"
    printf '%s' "$text" | wl-copy
}

uri_to_local_path() {
    local uri="$1"
    python3 - "$uri" <<'PY'
import sys
import urllib.parse

u = sys.argv[1].strip()
if not u:
    sys.exit(0)

if u.startswith("file://"):
    parsed = urllib.parse.urlparse(u)
    print(urllib.parse.unquote(parsed.path))
    sys.exit(0)

if "://" not in u:
    print(u)
    sys.exit(0)

try:
    import gi
    from gi.repository import Gio
    gfile = Gio.File.new_for_uri(u)
    path = gfile.get_path()
    if path:
        print(path)
        sys.exit(0)
except Exception:
    pass

sys.exit(1)
PY
}

# Echoes remote FreeBSD path if input is a FreeBSD SFTP URI, GVfs path, or ~/FreeBSD/{Root,Home}.
# Returns 0 if FreeBSD path detected, 1 otherwise.
extract_freebsd_remote_path() {
    local inp="$1"
    python3 - "$inp" "$HOME" "$FREEBSD_HOST" "$FREEBSD_PORT" "$FREEBSD_USER" <<'PY'
import os
import re
import sys
import urllib.parse

raw, home, host, port, user = sys.argv[1:6]
raw = raw.strip()
if not raw:
    sys.exit(1)

if raw.startswith("sftp://"):
    parsed = urllib.parse.urlparse(raw)
    if parsed.hostname == host and str(parsed.port or 22) == str(port):
        p = urllib.parse.unquote(parsed.path or "/")
        print(p if p.startswith("/") else "/" + p)
        sys.exit(0)

root_dir = os.path.join(home, "FreeBSD", "Root")
home_dir = os.path.join(home, "FreeBSD", "Home")
if raw == root_dir or raw.startswith(root_dir + "/"):
    rel = raw[len(root_dir):]
    print(rel if rel else "/")
    sys.exit(0)
if raw == home_dir or raw.startswith(home_dir + "/"):
    rel = raw[len(home_dir):]
    print(f"/home/{user}" + (rel if rel else ""))
    sys.exit(0)

uid = os.getuid()
gvfs_prefix = f"/run/user/{uid}/gvfs/"
if raw.startswith(gvfs_prefix):
    tail = raw[len(gvfs_prefix):]
    first, _, rest = tail.partition("/")
    if first.startswith("sftp:") and f"host={host}" in first and f"port={port}" in first:
        print("/" + rest if rest else "/")
        sys.exit(0)

sys.exit(1)
PY
}

# Outputs newline-separated raw URIs (prefers selected URIs, falls back to current URI).
get_selected_uris() {
    if [[ -n "${NAUTILUS_SCRIPT_SELECTED_URIS:-}" ]]; then
        printf '%s\n' "$NAUTILUS_SCRIPT_SELECTED_URIS" | sed '/^[[:space:]]*$/d'
        return 0
    fi
    if [[ -n "${NAUTILUS_SCRIPT_SELECTED_FILE_PATHS:-}" ]]; then
        while IFS= read -r p; do
            [[ -n "$p" ]] || continue
            python3 - "$p" <<'PY'
import pathlib, sys
print(pathlib.Path(sys.argv[1]).resolve().as_uri() if sys.argv[1].startswith("/") else sys.argv[1])
PY
        done <<< "$NAUTILUS_SCRIPT_SELECTED_FILE_PATHS"
        return 0
    fi
    if [[ -n "${NAUTILUS_SCRIPT_CURRENT_URI:-}" ]]; then
        printf '%s\n' "$NAUTILUS_SCRIPT_CURRENT_URI"
        return 0
    fi
    return 1
}

# Outputs newline-separated local filesystem paths (falls back to resolving URIs, then PWD).
get_selected_paths() {
    local found=0
    if [[ -n "${NAUTILUS_SCRIPT_SELECTED_FILE_PATHS:-}" ]]; then
        while IFS= read -r p; do
            [[ -n "$p" ]] || continue
            printf '%s\n' "$p"
            found=1
        done <<< "$NAUTILUS_SCRIPT_SELECTED_FILE_PATHS"
    fi
    if [[ $found -eq 0 && -n "${NAUTILUS_SCRIPT_SELECTED_URIS:-}" ]]; then
        while IFS= read -r u; do
            [[ -n "$u" ]] || continue
            local lp
            if lp="$(uri_to_local_path "$u" 2>/dev/null)" && [[ -n "$lp" ]]; then
                printf '%s\n' "$lp"
                found=1
            fi
        done <<< "$NAUTILUS_SCRIPT_SELECTED_URIS"
    fi
    if [[ $found -eq 0 && -n "${NAUTILUS_SCRIPT_CURRENT_URI:-}" ]]; then
        local lp
        if lp="$(uri_to_local_path "$NAUTILUS_SCRIPT_CURRENT_URI" 2>/dev/null)" && [[ -n "$lp" ]]; then
            printf '%s\n' "$lp"
            found=1
        fi
    fi
    if [[ $found -eq 0 ]]; then
        pwd
    fi
}

# Outputs current folder path (local).
get_current_dir() {
    if [[ -n "${NAUTILUS_SCRIPT_CURRENT_URI:-}" ]]; then
        local lp
        if lp="$(uri_to_local_path "$NAUTILUS_SCRIPT_CURRENT_URI" 2>/dev/null)" && [[ -n "$lp" ]]; then
            printf '%s\n' "$lp"
            return 0
        fi
    fi
    pwd
}

# Outputs target directory: if a single directory is selected, returns it; else parent/current dir.
get_target_dir() {
    local -a paths=()
    mapfile -t paths < <(get_selected_paths)
    if [[ ${#paths[@]} -eq 1 && -d "${paths[0]}" ]]; then
        printf '%s\n' "${paths[0]}"
        return 0
    fi
    if [[ ${#paths[@]} -ge 1 && -e "${paths[0]}" ]]; then
        dirname "${paths[0]}"
        return 0
    fi
    get_current_dir
}

open_kitty_in_dir() {
    local dir="$1"
    local title="$2"
    shift 2
    if [[ $# -gt 0 ]]; then
        nohup kitty --title "$title" --directory "$dir" "$@" >/dev/null 2>&1 &
    else
        nohup kitty --title "$title" --directory "$dir" >/dev/null 2>&1 &
    fi
    disown 2>/dev/null || true
}

pause_footer() {
    printf '\n\033[2mTekan Enter untuk menutup…\033[0m'
    read -r _
}

