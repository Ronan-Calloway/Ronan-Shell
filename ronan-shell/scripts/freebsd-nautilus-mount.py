#!/usr/bin/env python3
"""FreeBSD VM mount & auto-mount helper for GNOME Files (Nautilus)."""

from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HOME = Path.home()
BSDCTL_BIN = HOME / ".local" / "bin" / "bsdctl"
BSDCTL_CONFIG = HOME / ".config" / "bsdctl" / "config.json"
SSH_KEY = HOME / ".ssh" / "id_ed25519"

BASE_DIR = HOME / "FreeBSD"
ROOT_DIR = BASE_DIR / "Root"
HOME_DIR = BASE_DIR / "Home"
README_FILE = BASE_DIR / "README-FREEBSD.txt"


def load_config() -> dict:
    cfg = {
        "instance": "default",
        "user": "ronancalloway",
        "host": "127.0.0.1",
        "port": 2222,
        "data_dir": str(HOME / "Documents" / "Proyek-HyperV"),
    }
    try:
        if BSDCTL_CONFIG.is_file():
            raw = json.loads(BSDCTL_CONFIG.read_text(encoding="utf-8"))
            cfg["instance"] = raw.get("defaultInstance") or cfg["instance"]
            cfg["user"] = raw.get("defaultUser") or cfg["user"]
            cfg["data_dir"] = raw.get("dataDir") or cfg["data_dir"]
    except Exception:
        pass

    inst_json = Path(cfg["data_dir"]) / "instances" / cfg["instance"] / "instance.json"
    try:
        if inst_json.is_file():
            raw = json.loads(inst_json.read_text(encoding="utf-8"))
            cfg["user"] = raw.get("user") or cfg["user"]
            if raw.get("sshPort"):
                cfg["port"] = int(raw["sshPort"])
    except Exception:
        pass

    cfg["sftp_uri"] = f"sftp://{cfg['user']}@{cfg['host']}:{cfg['port']}/"
    cfg["sftp_home_uri"] = (
        f"sftp://{cfg['user']}@{cfg['host']}:{cfg['port']}/home/{cfg['user']}"
    )
    return cfg


def notify(title: str, body: str, urgency: str = "normal") -> None:
    if not shutil.which("notify-send"):
        return
    try:
        subprocess.run(
            [
                "notify-send",
                "-a",
                "GNOME Files · FreeBSD",
                "-i",
                "drive-harddisk-system",
                "-u",
                urgency,
                title,
                body,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=5,
            check=False,
        )
    except Exception:
        pass


def ensure_dirs_and_readme(cfg: dict) -> None:
    ROOT_DIR.mkdir(parents=True, exist_ok=True)
    HOME_DIR.mkdir(parents=True, exist_ok=True)
    content = (
        "FreeBSD Shared Mounts (GNOME Files / Nautilus)\n"
        "==============================================\n\n"
        f"VM Instance : {cfg['instance']} (bsdctl)\n"
        f"SSH Target  : {cfg['user']}@{cfg['host']}:{cfg['port']}\n"
        f"Root Mount  : {ROOT_DIR} -> /\n"
        f"Home Mount  : {HOME_DIR} -> /home/{cfg['user']}\n"
        f"SFTP URI    : {cfg['sftp_uri']}\n\n"
        "Folder Root/ dan Home/ akan otomatis di-mount oleh layanan\n"
        "`ronan-freebsd-automount.service` setiap kali VM FreeBSD menyala,\n"
        "dan otomatis dilepas ketika VM dimatikan agar GNOME Files tidak macet.\n\n"
        "Untuk menyalakan & membuka langsung dari Nautilus:\n"
        "  Klik kanan -> Scripts -> 07 · FreeBSD & Containers -> Start FreeBSD VM & Open in Files\n"
        "  (atau tekan shortcut Ctrl+Alt+F)\n"
    )
    if not README_FILE.exists() or README_FILE.read_text(encoding="utf-8") != content:
        README_FILE.write_text(content, encoding="utf-8")


def is_ssh_reachable(host: str, port: int, timeout: float = 1.5) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout) as sock:
            # Verify SSH banner isn't just an idle socket
            sock.settimeout(timeout)
            try:
                banner = sock.recv(64)
                return banner.startswith(b"SSH-") or len(banner) > 0
            except socket.timeout:
                return True
    except OSError:
        return False


def _unescape_mount_path(raw: str) -> str:
    return (
        raw.replace(r"\040", " ")
        .replace(r"\011", "\t")
        .replace(r"\012", "\n")
        .replace(r"\134", "\\")
    )


def is_mounted(path: Path) -> bool:
    targets = {os.path.abspath(str(path)), os.path.realpath(str(path))}
    try:
        with open("/proc/mounts", "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.split()
                if len(parts) >= 2:
                    mnt = _unescape_mount_path(parts[1])
                    if mnt in targets:
                        return True
    except OSError:
        return False
    return False


def is_gvfs_sftp_mounted(cfg: dict) -> bool:
    uid = os.getuid()
    gvfs_dir = Path(f"/run/user/{uid}/gvfs")
    if gvfs_dir.is_dir():
        marker = f"host={cfg['host']},port={cfg['port']}"
        try:
            for entry in gvfs_dir.iterdir():
                if entry.name.startswith("sftp:") and marker in entry.name:
                    return True
        except OSError:
            pass
    try:
        res = subprocess.run(
            ["gio", "mount", "-l"],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        needle_uri = f"{cfg['host']}:{cfg['port']}"
        needle_attr = f"host={cfg['host']},port={cfg['port']}"
        return needle_uri in res.stdout or needle_attr in res.stdout
    except Exception:
        return False


def _mount_sshfs(cfg: dict, remote_path: str, local_dir: Path, volname: str) -> tuple[bool, str]:
    if is_mounted(local_dir):
        return True, f"{local_dir} already mounted"
    if not shutil.which("sshfs"):
        return False, "sshfs not installed"
    opts = [
        f"IdentityFile={SSH_KEY}",
        "BatchMode=yes",
        "StrictHostKeyChecking=accept-new",
        "reconnect",
        "ServerAliveInterval=15",
        "ServerAliveCountMax=3",
        "follow_symlinks",
        "cache_timeout=5",
        f"volname={volname}",
    ]
    cmd = [
        "sshfs",
        "-p",
        str(cfg["port"]),
        f"{cfg['user']}@{cfg['host']}:{remote_path}",
        str(local_dir),
        "-o",
        ",".join(opts),
    ]
    env = os.environ.copy()
    env["SSH_ASKPASS_REQUIRE"] = "never"
    try:
        res = subprocess.run(
            cmd,
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        if res.returncode == 0 or is_mounted(local_dir):
            return True, f"mounted {local_dir}"
        return False, (res.stderr or res.stdout).strip() or f"sshfs exit {res.returncode}"
    except subprocess.TimeoutExpired:
        return False, f"timeout mounting {local_dir}"
    except Exception as exc:
        return False, str(exc)


def _mount_gvfs_sftp(cfg: dict) -> tuple[bool, str]:
    if is_gvfs_sftp_mounted(cfg):
        return True, "gvfs sftp already mounted"
    env = os.environ.copy()
    env["SSH_ASKPASS_REQUIRE"] = "never"
    try:
        res = subprocess.run(
            ["gio", "mount", cfg["sftp_uri"]],
            env=env,
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if res.returncode == 0 or is_gvfs_sftp_mounted(cfg):
            return True, "gvfs sftp mounted"
        return False, (res.stderr or res.stdout).strip() or f"gio exit {res.returncode}"
    except subprocess.TimeoutExpired:
        return False, "timeout mounting gvfs sftp"
    except Exception as exc:
        return False, str(exc)


def mount_all(cfg: dict, do_notify: bool = False) -> tuple[bool, list[str]]:
    ensure_dirs_and_readme(cfg)
    if not is_ssh_reachable(cfg["host"], cfg["port"]):
        msg = f"FreeBSD VM SSH is offline ({cfg['host']}:{cfg['port']})."
        if do_notify:
            notify("FreeBSD Offline", msg, urgency="low")
        return False, [msg]

    messages: list[str] = []
    ok_root, msg_root = _mount_sshfs(cfg, "/", ROOT_DIR, "FreeBSD-Root")
    messages.append(msg_root)
    ok_home, msg_home = _mount_sshfs(
        cfg, f"/home/{cfg['user']}", HOME_DIR, "FreeBSD-Home"
    )
    messages.append(msg_home)
    ok_gvfs, msg_gvfs = _mount_gvfs_sftp(cfg)
    messages.append(msg_gvfs)

    overall = ok_root or ok_home or ok_gvfs
    if do_notify:
        if overall:
            notify(
                "FreeBSD Ter-mount",
                f"Root: {ROOT_DIR}\nHome: {HOME_DIR}\nSFTP aktif di sidebar Files.",
            )
        else:
            notify("Gagal Mount FreeBSD", "; ".join(messages), urgency="critical")
    return overall, messages


def _unmount_fuse(path: Path) -> bool:
    if not is_mounted(path):
        return True
    for args in (["fusermount3", "-u", str(path)], ["fusermount3", "-uz", str(path)]):
        try:
            res = subprocess.run(
                args,
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=8,
                check=False,
            )
            if res.returncode == 0 or not is_mounted(path):
                return True
        except Exception:
            continue
    return not is_mounted(path)


def unmount_all(cfg: dict, do_notify: bool = False) -> tuple[bool, list[str]]:
    messages: list[str] = []
    did_any = is_mounted(ROOT_DIR) or is_mounted(HOME_DIR) or is_gvfs_sftp_mounted(cfg)

    ok_root = _unmount_fuse(ROOT_DIR)
    messages.append("unmounted Root" if ok_root else "failed unmount Root")
    ok_home = _unmount_fuse(HOME_DIR)
    messages.append("unmounted Home" if ok_home else "failed unmount Home")

    if is_gvfs_sftp_mounted(cfg):
        try:
            subprocess.run(
                ["gio", "mount", "-u", cfg["sftp_uri"]],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            messages.append("unmounted gvfs sftp")
        except Exception as exc:
            messages.append(f"gvfs unmount err: {exc}")

    if do_notify and did_any:
        notify("FreeBSD Dilepas", "Mount Root/Home & SFTP dibersihkan agar Files tetap responsif.")
    return ok_root and ok_home, messages


def get_status(cfg: dict) -> dict:
    return {
        "instance": cfg["instance"],
        "user": cfg["user"],
        "host": cfg["host"],
        "port": cfg["port"],
        "ssh_reachable": is_ssh_reachable(cfg["host"], cfg["port"]),
        "root_mounted": is_mounted(ROOT_DIR),
        "home_mounted": is_mounted(HOME_DIR),
        "gvfs_sftp_mounted": is_gvfs_sftp_mounted(cfg),
        "base_dir": str(BASE_DIR),
        "root_dir": str(ROOT_DIR),
        "home_dir": str(HOME_DIR),
        "sftp_uri": cfg["sftp_uri"],
        "sftp_home_uri": cfg["sftp_home_uri"],
    }


def open_nautilus(target: str) -> None:
    subprocess.Popen(
        ["nautilus", "--new-window", target],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


def start_and_open(cfg: dict, target_mode: str = "auto") -> int:
    ensure_dirs_and_readme(cfg)
    if not is_ssh_reachable(cfg["host"], cfg["port"]):
        if not BSDCTL_BIN.is_file():
            notify("bsdctl Tidak Ditemukan", str(BSDCTL_BIN), urgency="critical")
            print(f"bsdctl not found at {BSDCTL_BIN}", file=sys.stderr)
            return 1
        notify("Menyalakan FreeBSD VM…", f"Instance '{cfg['instance']}' sedang booting.")
        res = subprocess.run(
            [str(BSDCTL_BIN), "start", "--gui", "none", "--wait", cfg["instance"]],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        if res.returncode != 0:
            err = (res.stderr or res.stdout).strip() or f"exit {res.returncode}"
            notify("Gagal Menyalakan FreeBSD", err, urgency="critical")
            print(err, file=sys.stderr)
            return res.returncode

        for _ in range(15):
            if is_ssh_reachable(cfg["host"], cfg["port"]):
                break
            time.sleep(1)

    mount_all(cfg, do_notify=True)
    if target_mode == "sftp":
        open_nautilus(cfg["sftp_uri"])
    elif target_mode == "home":
        open_nautilus(str(HOME_DIR) if is_mounted(HOME_DIR) else cfg["sftp_home_uri"])
    else:
        open_nautilus(str(ROOT_DIR) if is_mounted(ROOT_DIR) else cfg["sftp_uri"])
    return 0


def stop_vm(cfg: dict) -> int:
    unmount_all(cfg, do_notify=False)
    if not BSDCTL_BIN.is_file():
        print(f"bsdctl not found at {BSDCTL_BIN}", file=sys.stderr)
        return 1
    res = subprocess.run(
        [str(BSDCTL_BIN), "stop", cfg["instance"]],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=90,
        check=False,
    )
    if res.returncode == 0:
        notify("FreeBSD Dimatikan", f"Instance '{cfg['instance']}' berhenti & mount dilepas.")
    else:
        err = (res.stderr or res.stdout).strip() or f"exit {res.returncode}"
        notify("Gagal Mematikan FreeBSD", err, urgency="critical")
        print(err, file=sys.stderr)
    return res.returncode


def watch(cfg: dict) -> int:
    stop_event = threading.Event()

    def _handle_signal(_signum: int, _frame: object) -> None:
        stop_event.set()

    signal.signal(signal.SIGTERM, _handle_signal)
    signal.signal(signal.SIGINT, _handle_signal)

    ensure_dirs_and_readme(cfg)
    was_online = is_ssh_reachable(cfg["host"], cfg["port"])
    if was_online:
        mount_all(cfg, do_notify=False)
    else:
        unmount_all(cfg, do_notify=False)

    while not stop_event.wait(5.0):
        now_online = is_ssh_reachable(cfg["host"], cfg["port"])
        if now_online and not was_online:
            mount_all(cfg, do_notify=True)
        elif not now_online and was_online:
            unmount_all(cfg, do_notify=True)
        was_online = now_online
    return 0


def main() -> int:
    cfg = load_config()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"

    if cmd == "status":
        ensure_dirs_and_readme(cfg)
        print(json.dumps(get_status(cfg), indent=2))
        return 0
    if cmd == "mount":
        ok, msgs = mount_all(cfg, do_notify=True)
        print("\n".join(msgs))
        return 0 if ok else 1
    if cmd == "unmount":
        ok, msgs = unmount_all(cfg, do_notify=True)
        print("\n".join(msgs))
        return 0 if ok else 1
    if cmd == "open":
        mode = sys.argv[2] if len(sys.argv) > 2 else "auto"
        if mode == "sftp":
            _mount_gvfs_sftp(cfg)
            open_nautilus(cfg["sftp_uri"])
        elif mode == "home":
            open_nautilus(str(HOME_DIR) if is_mounted(HOME_DIR) else cfg["sftp_home_uri"])
        else:
            open_nautilus(str(ROOT_DIR) if is_mounted(ROOT_DIR) else cfg["sftp_uri"])
        return 0
    if cmd == "start-and-open":
        mode = sys.argv[2] if len(sys.argv) > 2 else "auto"
        return start_and_open(cfg, target_mode=mode)
    if cmd == "stop-vm":
        return stop_vm(cfg)
    if cmd == "watch":
        return watch(cfg)

    print(
        f"Usage: {sys.argv[0]} [status|mount|unmount|open [auto|sftp|home]|start-and-open [auto|sftp|home]|stop-vm|watch]",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

