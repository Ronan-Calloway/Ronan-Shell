#!/usr/bin/python3
"""Unified Ronan Shell app-menu integrator & cache synchronizer (Host, Kali, Distrobox, BSD, NixOS)."""
import argparse
import fcntl
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time

SCRIPTS_DIR = os.path.dirname(os.path.realpath(__file__))
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

RONAN_CTL = os.path.join(SCRIPTS_DIR, "ronan-ctl")
KALI_SYNC = os.path.join(SCRIPTS_DIR, "sync-kali-menu.py")
QS_DIR = os.path.normpath(os.path.join(SCRIPTS_DIR, "..", "quickshell"))
RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
QS_RELOAD_STAMP = os.path.join(RUNTIME_DIR, "qs-apps-reload.stamp")
SYNC_LOCK_FILE = os.path.join(RUNTIME_DIR, "qs-apps-sync.lock")


def _load_mod(name, filename):
    path = os.path.join(SCRIPTS_DIR, filename)
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _inside_container():
    if os.path.exists("/run/.containerenv"):
        try:
            with open("/run/.containerenv", "r", encoding="utf-8", errors="ignore") as fh:
                txt = fh.read()
            for line in txt.splitlines():
                if line.startswith("name="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
        except OSError:
            pass
        return "container"
    return None


def _reload_popups(quiet=False):
    if os.path.isfile(RONAN_CTL) and os.access(RONAN_CTL, os.X_OK):
        res = subprocess.run([RONAN_CTL, "popups", "reload-menus"], capture_output=True, text=True, timeout=5)
        if not quiet and res.returncode != 0:
            print(f"[ronan-menu-sync] reload-menus: {res.stderr.strip()}", file=sys.stderr)
        return res.returncode == 0
    import ronan_common
    return ronan_common.send_popup_cmd("reload-menus", timeout=1.5)


def _sync_quickshell_apps(quiet=False):
    os.makedirs(RUNTIME_DIR, exist_ok=True)
    lock_fh = open(SYNC_LOCK_FILE, "w", encoding="utf-8")
    try:
        fcntl.flock(lock_fh, fcntl.LOCK_EX)
        menu_py = os.path.join(QS_DIR, "menus", "menu_data.py")
        grid_py = os.path.join(QS_DIR, "app-grid", "grid_data.py")
        for script, args in ((menu_py, ["launcher"]), (grid_py, ["--dump"])):
            if os.path.isfile(script):
                res = subprocess.run(
                    ["/usr/bin/python3", script, *args],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE if not quiet else subprocess.DEVNULL,
                    text=True,
                    timeout=30,
                )
                if not quiet and res.returncode != 0:
                    print(f"[ronan-menu-sync] {os.path.basename(script)} exit {res.returncode}", file=sys.stderr)

        tmp = QS_RELOAD_STAMP + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(f"{time.time():.6f}\n")
        os.replace(tmp, QS_RELOAD_STAMP)
        return True
    except (OSError, subprocess.SubprocessError) as exc:
        if not quiet:
            print(f"[ronan-menu-sync] quickshell sync error: {exc}", file=sys.stderr)
        return False
    finally:
        try:
            fcntl.flock(lock_fh, fcntl.LOCK_UN)
        except OSError:
            pass
        lock_fh.close()


def sync_host(quiet=False):
    qs_ok = _sync_quickshell_apps(quiet=quiet)
    ok = _reload_popups(quiet=quiet)
    if not quiet:
        print(f"[ronan-menu-sync] host: qs={'ok' if qs_ok else 'err'} popups={'ok' if ok else 'offline'}")
    return qs_ok or ok


def sync_kali(quiet=False):
    if os.path.isfile(KALI_SYNC):
        res = subprocess.run(["/usr/bin/python3", KALI_SYNC], capture_output=quiet, text=True, timeout=60)
        if not quiet and res.returncode != 0:
            print(f"[ronan-menu-sync] kali sync warning: exit {res.returncode}", file=sys.stderr)
    sync_host(quiet=quiet)
    if not quiet:
        print("[ronan-menu-sync] kali: synced")
    return True


def sync_db(container=None, quiet=False):
    import ronan_common
    dmod = _load_mod("ronan_db_sync", "db-launcher.py")
    dbs = ronan_common.list_distroboxes()
    dmod.save_cached_distroboxes(dbs)
    for db in dbs:
        cname = db["name"]
        if container and cname != container:
            continue
        if db.get("up"):
            apps = dmod.scan_container_apps(cname, force=True)
            if not quiet:
                print(f"[ronan-menu-sync] db '{cname}': {len(apps)} apps")
    sync_host(quiet=quiet)
    return True


def sync_bsd(quiet=False):
    bsd_common = _load_mod("ronan_bsd_sync", "bsd_common.py")
    vms = bsd_common.list_bsd_instances()
    for vm in vms:
        vname = vm["name"]
        if vm.get("running"):
            apps = bsd_common.scan_bsd_apps_live(vname)
            if not quiet and apps is not None:
                print(f"[ronan-menu-sync] bsd '{vname}': {len(apps)} apps")
    sync_host(quiet=quiet)
    return True


def sync_nix(quiet=False):
    nmod = _load_mod("ronan_nix_sync", "nix-launcher.py")
    running, _addrs = nmod.get_machine_info()
    if not running:
        if not quiet:
            print("[ronan-menu-sync] nixos: stopped (skipped)")
        return False
    res = subprocess.run(
        ["machinectl", "shell", f"root@{nmod.MACHINE_NAME}", "/bin/sh", "-c", nmod.SCAN_NIX_SH],
        text=True,
        capture_output=True,
        timeout=20,
    )
    if res.returncode != 0:
        if not quiet:
            print(f"[ronan-menu-sync] nixos scan exit {res.returncode}", file=sys.stderr)
        return False
    apps = []
    seen = set()
    for line in res.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 5:
            continue
        name, raw_exec, icon, cats, term = [p.strip() for p in parts[:5]]
        if not name or not raw_exec or name.lower() in seen:
            continue
        seen.add(name.lower())
        cat = cats.split(";")[0] if cats else "NixOS"
        apps.append({
            "name": name,
            "exec": raw_exec,
            "icon": icon,
            "category": cat or "NixOS",
            "terminal": term == "true",
        })
    apps.sort(key=lambda a: a["name"].lower())
    nmod.save_cached_apps(apps)
    if not quiet:
        print(f"[ronan-menu-sync] nixos: {len(apps)} apps")
    sync_host(quiet=quiet)
    return True


def main():
    parser = argparse.ArgumentParser(description="Sync Ronan Shell app menus after package installs")
    parser.add_argument(
        "--target",
        choices=("auto", "host", "kali", "db", "bsd", "nix", "all"),
        default="auto",
    )
    parser.add_argument("--container", default="", help="Distrobox container name for --target db")
    parser.add_argument("--background", action="store_true", help="Detach and run in background")
    parser.add_argument("--quiet", action="store_true", help="Suppress non-error output")
    args = parser.parse_args()

    cname = _inside_container()
    if cname is not None and shutil.which("distrobox-host-exec"):
        target = args.target
        extra = []
        if target == "auto":
            if "kali" in cname.lower():
                target = "kali"
            else:
                target = "db"
                extra = ["--container", cname]
        elif args.container:
            extra = ["--container", args.container]
        cmd = ["distrobox-host-exec", os.path.realpath(__file__), "--target", target, *extra]
        if args.quiet:
            cmd.append("--quiet")
        if args.background:
            subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            subprocess.run(cmd, check=False)
        return 0

    if args.background:
        cmd = ["/usr/bin/python3", os.path.realpath(__file__), "--target", args.target]
        if args.container:
            cmd.extend(["--container", args.container])
        if args.quiet:
            cmd.append("--quiet")
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0

    target = args.target
    if target == "auto":
        if os.path.exists("/etc/NIXOS"):
            target = "nix"
        elif os.uname().sysname == "FreeBSD":
            target = "bsd"
        else:
            target = "host"

    if target == "host":
        sync_host(quiet=args.quiet)
    elif target == "kali":
        sync_kali(quiet=args.quiet)
    elif target == "db":
        sync_db(container=args.container or None, quiet=args.quiet)
    elif target == "bsd":
        sync_bsd(quiet=args.quiet)
    elif target == "nix":
        sync_nix(quiet=args.quiet)
    elif target == "all":
        sync_kali(quiet=args.quiet)
        sync_db(quiet=args.quiet)
        sync_bsd(quiet=args.quiet)
        sync_nix(quiet=args.quiet)
        sync_host(quiet=args.quiet)
    return 0


if __name__ == "__main__":
    sys.exit(main())
