#!/usr/bin/python3
"""Ronan Shell Community Plugin Runtime, Installer & Scaffolder."""
import argparse
import json
import os
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


PLUGINS_DIR = os.path.join(ronan_common.CONFIG_DIR, "plugins")
PLUGINS_STATE_FILE = os.path.join(ronan_common.CONFIG_DIR, "plugins-state.json")
PLUGIN_RUN_DIR = os.path.join(ronan_common.RUNTIME_DIR, "plugins")
VALID_TYPES = ("bar-module", "background-service", "widget", "launcher")


def _slug(val):
    s = re.sub(r"[^a-z0-9-]+", "-", (val or "plugin").lower()).strip("-")
    return s or "plugin"


def _seed_starter_plugins():
    """Install two clean starter plugins on first run so users can explore/fork right away."""
    os.makedirs(PLUGINS_DIR, exist_ok=True)
    seed_marker = os.path.join(PLUGINS_DIR, ".seeded")
    if os.path.isfile(seed_marker):
        return

    # 1. Focus Pomodoro (Waybar bar-module plugin)
    pomo_dir = os.path.join(PLUGINS_DIR, "focus-pomodoro")
    if not os.path.isdir(pomo_dir):
        os.makedirs(pomo_dir, exist_ok=True)
        with open(os.path.join(pomo_dir, "plugin.json"), "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "id": "focus-pomodoro",
                    "name": "Focus Pomodoro",
                    "version": "1.0.0",
                    "author": "Ronan Community",
                    "description": "25-minute focus timer pill for the bar. Left-click to toggle, right-click to reset.",
                    "type": "bar-module",
                    "entrypoint": "main.py",
                    "interval": 1,
                    "on_click": "main.py --toggle",
                    "on_click_right": "main.py --reset",
                    "icon": "󰔟",
                },
                fh,
                indent=2,
            )
        pomo_code = """#!/usr/bin/python3
import json, os, sys, time
STATE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "ronan-shell", "pomo.json")
WORK_SEC = 25 * 60

def load():
    try:
        with open(STATE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"running": False, "remain": WORK_SEC, "ts": time.time()}

def save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(st, fh)

st = load()
now = time.time()
if st.get("running"):
    elapsed = max(0, now - float(st.get("ts", now)))
    st["remain"] = max(0, int(st.get("remain", WORK_SEC) - elapsed))
    st["ts"] = now
    if st["remain"] <= 0:
        st["running"] = False

if "--toggle" in sys.argv:
    if st["remain"] <= 0:
        st["remain"] = WORK_SEC
    st["running"] = not st.get("running", False)
    st["ts"] = now
    save(st)
    sys.exit(0)
if "--reset" in sys.argv:
    save({"running": False, "remain": WORK_SEC, "ts": now})
    sys.exit(0)

save(st)
m, s = divmod(int(st["remain"]), 60)
prefix = "󰔟" if st.get("running") else "󰏤"
tip = "Pomodoro running (click pause, right-click reset)" if st.get("running") else "Pomodoro paused (click start)"
print(json.dumps({"text": f"{prefix} {m:02d}:{s:02d}", "tooltip": tip}))
"""
        ep = os.path.join(pomo_dir, "main.py")
        with open(ep, "w", encoding="utf-8") as fh:
            fh.write(pomo_code)
        os.chmod(ep, 0o755)

    # 2. Quick Notes Scratchpad (launcher plugin)
    notes_dir = os.path.join(PLUGINS_DIR, "quick-notes")
    if not os.path.isdir(notes_dir):
        os.makedirs(notes_dir, exist_ok=True)
        with open(os.path.join(notes_dir, "plugin.json"), "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "id": "quick-notes",
                    "name": "Quick Notes",
                    "version": "1.0.0",
                    "author": "Ronan Community",
                    "description": "Lightweight Wayland scratchpad saved to ~/.local/share/ronan-shell/scratchpad.md.",
                    "type": "launcher",
                    "entrypoint": "main.py",
                    "icon": "󰠮",
                },
                fh,
                indent=2,
            )
        notes_code = """#!/usr/bin/python3
import os, sys, gi
gi.require_version("Gtk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gtk, GtkLayerShell

NOTES_PATH = os.path.expanduser("~/.local/share/ronan-shell/scratchpad.md")
os.makedirs(os.path.dirname(NOTES_PATH), exist_ok=True)

css = Gtk.CssProvider()
css.load_from_data(b'''
window { background-color: rgba(21, 22, 30, 0.96); color: #ebdbb2; border: 1px solid rgba(203,166,247,0.32); border-radius: 14px; }
textview, textview text { background-color: #111218; color: #e6edf3; font-family: "JetBrainsMono Nerd Font"; font-size: 12px; }
button { background: #1c1e29; color: #ebdbb2; border: 1px solid rgba(255,255,255,0.1); border-radius: 6px; padding: 4px 10px; }
button:hover { border-color: #fe8019; }
''')

win = Gtk.Window()
win.set_title("Quick Notes")
win.set_default_size(460, 340)
GtkLayerShell.init_for_window(win)
GtkLayerShell.set_layer(win, GtkLayerShell.Layer.OVERLAY)
GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.EXCLUSIVE)
Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
box.set_margin_top(12); box.set_margin_bottom(12); box.set_margin_start(12); box.set_margin_end(12)
hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
hdr.pack_start(Gtk.Label(label="Quick Notes", xalign=0), True, True, 0)
cls = Gtk.Button(label="Close")
hdr.pack_end(cls, False, False, 0)
box.pack_start(hdr, False, False, 0)

tv = Gtk.TextView()
tv.set_wrap_mode(Gtk.WrapMode.WORD_CHAR)
tv.set_left_margin(10); tv.set_right_margin(10); tv.set_top_margin(8); tv.set_bottom_margin(8)
buf = tv.get_buffer()
if os.path.isfile(NOTES_PATH):
    buf.set_text(open(NOTES_PATH, "r", encoding="utf-8", errors="ignore").read())
sc = Gtk.ScrolledWindow()
sc.add(tv)
box.pack_start(sc, True, True, 0)

def save_and_quit(*_):
    s, e = buf.get_bounds()
    with open(NOTES_PATH, "w", encoding="utf-8") as fh:
        fh.write(buf.get_text(s, e, True))
    Gtk.main_quit()

cls.connect("clicked", save_and_quit)
win.connect("key-press-event", lambda _w, ev: save_and_quit() if ev.keyval == Gdk.KEY_Escape else False)
win.connect("destroy", save_and_quit)
win.add(box)
win.show_all()
Gtk.main()
"""
        nep = os.path.join(notes_dir, "main.py")
        with open(nep, "w", encoding="utf-8") as fh:
            fh.write(notes_code)
        os.chmod(nep, 0o755)

    with open(seed_marker, "w", encoding="utf-8") as fh:
        fh.write("1\n")


def load_state():
    ronan_common.ensure_dirs()
    if os.path.isfile(PLUGINS_STATE_FILE):
        try:
            with open(PLUGINS_STATE_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, dict) and isinstance(data.get("enabled"), list):
                return {"enabled": [str(x) for x in data["enabled"]]}
        except (OSError, json.JSONDecodeError):
            pass
    return {"enabled": []}


def save_state(state):
    ronan_common.ensure_dirs()
    tmp = PLUGINS_STATE_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2)
    os.replace(tmp, PLUGINS_STATE_FILE)
    return state


def list_plugins():
    _seed_starter_plugins()
    state = load_state()
    enabled_set = set(state["enabled"])
    os.makedirs(PLUGINS_DIR, exist_ok=True)
    plugins = []
    for name in sorted(os.listdir(PLUGINS_DIR)):
        pdir = os.path.join(PLUGINS_DIR, name)
        mpath = os.path.join(pdir, "plugin.json")
        if not os.path.isdir(pdir) or not os.path.isfile(mpath):
            continue
        try:
            with open(mpath, "r", encoding="utf-8") as fh:
                meta = json.load(fh)
            if not isinstance(meta, dict):
                continue
        except (OSError, json.JSONDecodeError):
            continue
        pid = _slug(meta.get("id") or name)
        ptype = meta.get("type", "launcher")
        if ptype not in VALID_TYPES:
            ptype = "launcher"
        plugins.append(
            {
                "id": pid,
                "name": str(meta.get("name") or pid),
                "version": str(meta.get("version") or "1.0.0"),
                "author": str(meta.get("author") or "Community"),
                "description": str(meta.get("description") or ""),
                "type": ptype,
                "entrypoint": str(meta.get("entrypoint") or "main.py"),
                "interval": int(meta.get("interval") or 5),
                "on_click": str(meta.get("on_click") or ""),
                "on_click_right": str(meta.get("on_click_right") or ""),
                "icon": str(meta.get("icon") or "󰐱"),
                "dir": pdir,
                "enabled": pid in enabled_set,
                "running": _is_plugin_running(pid),
            }
        )
    return plugins


def _resolve_cmd(pdir, raw_cmd):
    parts = shlex.split(raw_cmd)
    if not parts:
        return []
    first = parts[0]
    candidate = os.path.join(pdir, first)
    if os.path.isfile(candidate):
        if candidate.endswith(".py"):
            return ["/usr/bin/python3", candidate, *parts[1:]]
        if candidate.endswith(".sh"):
            return ["/bin/sh", candidate, *parts[1:]]
        return [candidate, *parts[1:]]
    return parts


def _plugin_pid_file(pid):
    return os.path.join(PLUGIN_RUN_DIR, f"{pid}.pid")


def _is_plugin_running(pid):
    pf = _plugin_pid_file(pid)
    if not os.path.isfile(pf):
        return False
    try:
        proc_pid = int(open(pf, "r", encoding="utf-8").read().strip())
        os.kill(proc_pid, 0)
        return True
    except (OSError, ValueError):
        return False


def start_plugin_process(plugin):
    os.makedirs(PLUGIN_RUN_DIR, exist_ok=True)
    pid = plugin["id"]
    if _is_plugin_running(pid):
        return True
    cmd = _resolve_cmd(plugin["dir"], plugin["entrypoint"])
    if not cmd:
        return False
    log_path = os.path.join(PLUGIN_RUN_DIR, f"{pid}.log")
    try:
        log_fh = open(log_path, "a", encoding="utf-8")
        proc = subprocess.Popen(
            cmd,
            cwd=plugin["dir"],
            start_new_session=True,
            stdout=log_fh,
            stderr=log_fh,
        )
        with open(_plugin_pid_file(pid), "w", encoding="utf-8") as fh:
            fh.write(str(proc.pid))
        return True
    except OSError:
        return False


def stop_plugin_process(pid):
    pf = _plugin_pid_file(pid)
    if not os.path.isfile(pf):
        return
    try:
        proc_pid = int(open(pf, "r", encoding="utf-8").read().strip())
        os.kill(proc_pid, signal.SIGTERM)
    except (OSError, ValueError):
        pass
    try:
        os.remove(pf)
    except OSError:
        pass


def get_enabled_bar_modules():
    out = []
    for p in list_plugins():
        if p["enabled"] and p["type"] == "bar-module":
            exec_cmd = shlex.join(_resolve_cmd(p["dir"], p["entrypoint"]))
            on_click = shlex.join(_resolve_cmd(p["dir"], p["on_click"])) if p["on_click"] else ""
            on_right = (
                shlex.join(_resolve_cmd(p["dir"], p["on_click_right"]))
                if p["on_click_right"]
                else ""
            )
            out.append(
                {
                    "id": p["id"],
                    "exec": exec_cmd,
                    "interval": p["interval"],
                    "on_click": on_click,
                    "on_click_right": on_right,
                }
            )
    return out


def set_plugin_enabled(pid, enabled):
    plugins = {p["id"]: p for p in list_plugins()}
    p = plugins.get(pid)
    if p is None:
        return False
    st = load_state()
    cur = [x for x in st["enabled"] if x != pid]
    if enabled:
        cur.append(pid)
    save_state({"enabled": cur})

    if p["type"] == "bar-module":
        import shell_config
        shell_config.apply_bar_settings()
    elif p["type"] in ("background-service", "widget"):
        if enabled:
            start_plugin_process(p)
        else:
            stop_plugin_process(pid)
    elif p["type"] == "launcher" and enabled:
        run_plugin(pid)
    return True


def run_plugin(pid):
    plugins = {p["id"]: p for p in list_plugins()}
    p = plugins.get(pid)
    if p is None:
        return False
    cmd = _resolve_cmd(p["dir"], p["entrypoint"])
    if not cmd:
        return False
    return ronan_common.launch_detached(cmd)


def remove_plugin(pid):
    set_plugin_enabled(pid, False)
    target = os.path.join(PLUGINS_DIR, pid)
    if os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=True)
    return True


def _install_from_tree(src_dir, fallback_name="community-plugin"):
    """Locate plugin.json (root or 1-level child) or scaffold manifest for scripts."""
    manifest_dir = None
    if os.path.isfile(os.path.join(src_dir, "plugin.json")):
        manifest_dir = src_dir
    else:
        for child in sorted(os.listdir(src_dir)):
            sub = os.path.join(src_dir, child)
            if os.path.isdir(sub) and os.path.isfile(os.path.join(sub, "plugin.json")):
                manifest_dir = sub
                break

    if manifest_dir is not None:
        with open(os.path.join(manifest_dir, "plugin.json"), "r", encoding="utf-8") as fh:
            meta = json.load(fh)
        pid = _slug(meta.get("id") or meta.get("name") or fallback_name)
        meta["id"] = pid
        dest = os.path.join(PLUGINS_DIR, pid)
        if os.path.exists(dest):
            shutil.rmtree(dest)
        shutil.copytree(manifest_dir, dest, ignore=shutil.ignore_patterns(".git"))
        with open(os.path.join(dest, "plugin.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)
        ep = os.path.join(dest, str(meta.get("entrypoint") or "main.py"))
        if os.path.isfile(ep):
            os.chmod(ep, 0o755)
        return pid, meta.get("name") or pid

    # Auto-wrap community scripts (no plugin.json) cleanly
    root_dir = src_dir
    entries = [x for x in os.listdir(src_dir) if not x.startswith(".")]
    if len(entries) == 1 and os.path.isdir(os.path.join(src_dir, entries[0])):
        root_dir = os.path.join(src_dir, entries[0])

    scripts = sorted(
        f for f in os.listdir(root_dir)
        if os.path.isfile(os.path.join(root_dir, f)) and f.endswith((".py", ".sh"))
    )
    if not scripts:
        raise RuntimeError("No plugin.json or executable .py/.sh entrypoint found")

    ep_name = "main.py" if "main.py" in scripts else ("main.sh" if "main.sh" in scripts else scripts[0])
    pid = _slug(fallback_name)
    dest = os.path.join(PLUGINS_DIR, pid)
    if os.path.exists(dest):
        shutil.rmtree(dest)
    shutil.copytree(root_dir, dest, ignore=shutil.ignore_patterns(".git"))
    meta = {
        "id": pid,
        "name": fallback_name.replace("-", " ").title(),
        "version": "1.0.0",
        "author": "Community",
        "description": f"Imported module ({ep_name})",
        "type": "bar-module",
        "entrypoint": ep_name,
        "interval": 5,
        "icon": "󰐱",
    }
    with open(os.path.join(dest, "plugin.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)
    os.chmod(os.path.join(dest, ep_name), 0o755)
    return pid, meta["name"]


def install_plugin(source):
    """Install a plugin from local directory, .zip/.tar.gz archive, or Git repository URL."""
    source = (source or "").strip()
    if not source:
        raise RuntimeError("Empty source")
    os.makedirs(PLUGINS_DIR, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="ronan-plugin-") as tmp:
        if source.startswith(("http://", "https://", "git@")):
            if not shutil.which("git"):
                raise RuntimeError("git is not installed")
            clone_dir = os.path.join(tmp, "repo")
            res = subprocess.run(
                ["git", "clone", "--depth", "1", source, clone_dir],
                text=True,
                capture_output=True,
                timeout=30,
            )
            if res.returncode != 0:
                raise RuntimeError(res.stderr.strip() or "git clone failed")
            name_hint = os.path.basename(source.rstrip("/")).removesuffix(".git")
            return _install_from_tree(clone_dir, name_hint)

        expanded = os.path.expanduser(source)
        if os.path.isdir(expanded):
            return _install_from_tree(expanded, os.path.basename(expanded.rstrip("/")))

        if os.path.isfile(expanded):
            ext_dir = os.path.join(tmp, "unpacked")
            os.makedirs(ext_dir, exist_ok=True)
            if expanded.endswith(".zip"):
                with zipfile.ZipFile(expanded, "r") as zf:
                    zf.extractall(ext_dir)
                hint = os.path.basename(expanded)[:-4]
                return _install_from_tree(ext_dir, hint)
            if expanded.endswith((".tar.gz", ".tgz", ".tar.xz", ".tar.bz2", ".tar")):
                with tarfile.open(expanded, "r:*") as tf:
                    tf.extractall(ext_dir)
                hint = os.path.basename(expanded).split(".")[0]
                return _install_from_tree(ext_dir, hint)
            # Single standalone script file
            if expanded.endswith((".py", ".sh")):
                single_dir = os.path.join(tmp, "single")
                os.makedirs(single_dir, exist_ok=True)
                shutil.copy2(expanded, os.path.join(single_dir, os.path.basename(expanded)))
                hint = os.path.splitext(os.path.basename(expanded))[0]
                return _install_from_tree(single_dir, hint)

        raise RuntimeError(f"Unsupported or missing plugin source: {source}")


def scaffold_plugin(name, ptype="bar-module", description=""):
    """Create a ready-to-edit community plugin template under ~/.config/ronan-shell/plugins/."""
    pid = _slug(name)
    if ptype not in VALID_TYPES:
        ptype = "bar-module"
    dest = os.path.join(PLUGINS_DIR, pid)
    if os.path.exists(dest):
        raise RuntimeError(f"Plugin '{pid}' already exists")
    os.makedirs(dest, exist_ok=True)
    manifest = {
        "id": pid,
        "name": name.strip() or pid,
        "version": "1.0.0",
        "author": os.environ.get("USER", "local"),
        "description": description.strip() or f"Custom {ptype} plugin for Ronan Shell",
        "type": ptype,
        "entrypoint": "main.py",
        "interval": 5,
        "icon": "󰐱",
    }
    with open(os.path.join(dest, "plugin.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)

    if ptype == "bar-module":
        code = f"""#!/usr/bin/python3
import json
print(json.dumps({{"text": "󰐱 {name.strip() or pid}", "tooltip": "Custom Ronan Shell bar plugin"}}))
"""
    else:
        code = f"""#!/usr/bin/python3
import time
# Custom {ptype} entrypoint for {name.strip() or pid}
while True:
    time.sleep(60)
"""
    ep = os.path.join(dest, "main.py")
    with open(ep, "w", encoding="utf-8") as fh:
        fh.write(code)
    os.chmod(ep, 0o755)
    return pid, dest


def start_enabled_services():
    for p in list_plugins():
        if p["enabled"] and p["type"] in ("background-service", "widget"):
            start_plugin_process(p)


def stop_all_services():
    for p in list_plugins():
        stop_plugin_process(p["id"])


def main():
    parser = argparse.ArgumentParser(description="Ronan Shell Plugin Runtime")
    parser.add_argument("--start-enabled", action="store_true")
    parser.add_argument("--stop-all", action="store_true")
    args = parser.parse_args()
    if args.start_enabled:
        start_enabled_services()
    elif args.stop_all:
        stop_all_services()
    return 0


if __name__ == "__main__":
    sys.exit(main())

