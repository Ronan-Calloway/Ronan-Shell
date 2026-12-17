#!/usr/bin/env bash
# Runner launching GUI or CLI apps inside rootful Distrobox `kali`.
set -euo pipefail

mode="${1:-}"
if [ -z "$mode" ]; then
    echo "Usage: kali-run.sh [--shell | --gui <cmd...> | --cli <title> <cmd...>]" >&2
    exit 2
fi
shift || true

CONTAINER="kali"

_prepare_gui_env() {
    # Prevent host Arch Java/OpenJFX variables from breaking Kali Debian JVM apps (Burp, Maltego, Ghidra, etc.)
    unset OPENJFX_JAVA_OPTIONS OPENJFX_MODULES_PATH OPENJFX_LIBRARY_PATH JAVA_HOME _JAVA_OPTIONS
    if [ -n "${XAUTHORITY:-}" ] && [ ! -e "${XAUTHORITY}" ]; then
        unset XAUTHORITY
    fi
    export _JAVA_AWT_WM_NONREPARENTING=1
    export DISPLAY="${DISPLAY:-:0}"
    export GDK_BACKEND="${GDK_BACKEND:-wayland,x11}"
    export QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-wayland;xcb}"
}

KALI_GUI_INNER='
unset OPENJFX_JAVA_OPTIONS OPENJFX_MODULES_PATH OPENJFX_LIBRARY_PATH JAVA_HOME _JAVA_OPTIONS
export _JAVA_AWT_WM_NONREPARENTING=1
log_dir="${XDG_CACHE_HOME:-$HOME/.cache}/ronan-shell"
shim_dir="$log_dir/kali-shims"
mkdir -p "$log_dir" "$shim_dir"
log="$log_dir/kali-gui.log"

cat >"$shim_dir/askpass" <<'\''ASK'\''
#!/usr/bin/python3
import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
dlg = Gtk.MessageDialog(
    message_type=Gtk.MessageType.QUESTION,
    buttons=Gtk.ButtonsType.OK_CANCEL,
    text="Kali Privilege Authentication",
)
dlg.format_secondary_text(sys.argv[1] if len(sys.argv) > 1 else "Enter Kali sudo password:")
entry = Gtk.Entry(visibility=False, activates_default=True)
dlg.get_content_area().pack_start(entry, False, False, 6)
dlg.set_default_response(Gtk.ResponseType.OK)
dlg.show_all()
resp = dlg.run()
pw = entry.get_text()
dlg.destroy()
if resp != Gtk.ResponseType.OK:
    sys.exit(1)
print(pw)
ASK
chmod 700 "$shim_dir/askpass"

cat >"$shim_dir/pkexec" <<'\''SHIM'\''
#!/bin/sh
shim_dir="$(dirname "$0")"
clean_path="${PATH#"$shim_dir:"}"
env_args="PATH=$clean_path DISPLAY=${DISPLAY:-:0} WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-} XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-} QT_QPA_PLATFORM=${QT_QPA_PLATFORM:-wayland;xcb} GDK_BACKEND=${GDK_BACKEND:-wayland,x11} _JAVA_AWT_WM_NONREPARENTING=${_JAVA_AWT_WM_NONREPARENTING:-1}"
if sudo -n true 2>/dev/null; then
    # shellcheck disable=SC2086
    exec sudo -n -E env $env_args "$@"
fi
export SUDO_ASKPASS="$shim_dir/askpass"
# shellcheck disable=SC2086
exec sudo -A -E env $env_args "$@"
SHIM
chmod +x "$shim_dir/pkexec"

export PATH="$shim_dir:$PATH"
printf "\n[%s] launching: %s\n" "$(date "+%F %T")" "$*" >>"$log"

if [ "${1:-}" = "ettercap-pkexec" ]; then
    shift
    exec "$shim_dir/pkexec" ettercap "$@" >>"$log" 2>&1 </dev/null
fi

exec "$@" >>"$log" 2>&1 </dev/null
'

if [ "$mode" = "--shell" ]; then
    _prepare_gui_env
    exec kitty --class "kali-terminal" --title "Kali Linux // Shell" \
        distrobox enter --root --clean-path "$CONTAINER"
fi

if [ "$mode" = "--gui" ]; then
    if [ "$#" -lt 1 ]; then
        exit 2
    fi
    _prepare_gui_env
    app_label="$(basename "${1:-Kali App}")"
    if [ "$app_label" = "pkexec" ] && [ "$#" -ge 2 ]; then
        app_label="$(basename "$2")"
    fi

    if sudo -n podman --version >/dev/null 2>&1 || [ -t 0 ]; then
        exec distrobox enter --root --no-tty --clean-path --additional-flags "--detach" \
            "$CONTAINER" -- bash -c "$KALI_GUI_INNER" _ "$@"
    fi

    # Keep Kitty PTY alive until `distrobox enter --detach` finishes using the validated sudo ticket
    exec kitty --class "kali-auth" --title "Kali Auth // $app_label" \
        bash -c '
container="$1"; inner="$2"; shift 2
printf "\033[1;36m═══ Kali Rootful Auth ═══\033[0m Launching: \033[1;33m%s\033[0m\n" "$*"
if ! sudo -v; then
    read -rp "Auth gagal. Tekan Enter untuk tutup..."
    exit 1
fi
if ! distrobox enter --root --no-tty --clean-path --additional-flags "--detach" \
    "$container" -- bash -c "$inner" _ "$@"; then
    echo "Gagal menjalankan: $*"
    echo "Cek log: $HOME/.cache/ronan-shell/kali-gui.log"
    read -rp "Tekan Enter untuk tutup..."
    exit 1
fi
' _ "$CONTAINER" "$KALI_GUI_INNER" "$@"
fi

if [ "$mode" = "--cli" ]; then
    _prepare_gui_env
    title="${1:-Kali Tool}"
    shift || true
    if [ "$#" -lt 1 ]; then
        exec kitty --class "kali-terminal" --title "Kali // $title" \
            distrobox enter --root --clean-path "$CONTAINER"
    fi

    # Pass full command line cleanly to inside-container helper
    exec kitty --class "kali-terminal" --title "Kali // $title" \
        distrobox enter --root --clean-path "$CONTAINER" -- bash -c '
unset OPENJFX_JAVA_OPTIONS OPENJFX_MODULES_PATH OPENJFX_LIBRARY_PATH JAVA_HOME _JAVA_OPTIONS
export _JAVA_AWT_WM_NONREPARENTING=1
title="$1"; shift
bin="$1"
printf "\033[1;36m═══ Kali Linux // %s ═══\033[0m\n" "$title"
printf "\033[0;90mCommand:\033[0m %s\n\n" "$*"

# Interactive TUIs / shells / REPLs run directly; flag-based CLI tools show brief usage then open interactive shell
case "$bin" in
  msfconsole|bettercap|kismet|wifite|setoolkit|airgeddon|mitmproxy|htop|btop|mc|ranger|vifm|nvim|vim|nano|gdb|r2|radare2|rizin|ipython3|python3|irb|psql|sqlite3|bash|zsh)
    "$@" || true
    echo ""
    ;;
  *)
    if [ "$#" -gt 1 ]; then
      "$@" || true
      echo ""
    else
      "$bin" --help 2>&1 | head -n 35 || "$bin" -h 2>&1 | head -n 35 || true
      echo ""
      printf "\033[1;33mTip:\033[0m Ketik perintah langsung di shell Kali ini, misal: \033[1;32m%s --help\033[0m\n\n" "$bin"
    fi
    ;;
esac
exec bash -i
' _ "$title" "$@"
fi

echo "Unknown mode: $mode" >&2
exit 2
