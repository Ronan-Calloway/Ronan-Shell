#!/usr/bin/python3
"""Notification actions for the native Quickshell quick settings panel.

Usage:
  notif-action.py list                 print visible notifications as JSON
  notif-action.py dismiss <id>         hide one notification (local dismissed list)
  notif-action.py clear                hide all current notifications
  notif-action.py reply <id> <text>    send inline reply through the daemon
  notif-action.py action <id> <key>    invoke a notification action through the daemon
"""
import base64
import json
import os
import shutil
import signal
import socket
import subprocess
import sys


def _runtime_dir():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "ronan-shell")


def _load(path, default):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        return data if isinstance(data, type(default)) else default
    except (OSError, json.JSONDecodeError):
        return default


def _save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    os.replace(tmp, path)


def _extract_mako_field(entry, key, default=""):
    val = entry.get(key, default)
    if isinstance(val, dict) and "data" in val:
        return val["data"]
    return val if val is not None else default


def _parse_mako_json(raw_json):
    if not raw_json:
        return []
    try:
        parsed = json.loads(raw_json)
    except json.JSONDecodeError:
        return []
    if isinstance(parsed, dict) and "data" in parsed:
        parsed = parsed["data"]
    if isinstance(parsed, list) and parsed and isinstance(parsed[0], list):
        parsed = parsed[0]
    if not isinstance(parsed, list):
        return []
    return [item for item in parsed if isinstance(item, dict)]


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=2.0).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _daemon_cmd(rt, command):
    sock_path = os.path.join(rt, "daemon.sock")
    if not os.path.isfile(sock_path):
        return ""
    try:
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(0.8)
        sock.connect(sock_path)
        sock.sendall((command + "\n").encode("utf-8"))
        resp = sock.recv(128).decode("utf-8", errors="ignore")
        sock.close()
        return resp
    except OSError:
        return ""


def _visible_notifications(rt):
    dismissed = set(_load(os.path.join(rt, "dismissed-notifs.json"), []))
    history_path = os.path.join(rt, "notifications.json")
    if os.path.isfile(history_path):
        try:
            with open(history_path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            if isinstance(data, list):
                items = []
                for entry in data:
                    if not isinstance(entry, dict):
                        continue
                    nid = entry.get("id")
                    if nid is not None and nid in dismissed:
                        continue
                    actions = entry.get("actions")
                    if not isinstance(actions, list):
                        actions = []
                    clean_actions = []
                    for act in actions:
                        if isinstance(act, dict) and act.get("key"):
                            clean_actions.append(
                                {
                                    "key": str(act.get("key") or ""),
                                    "label": str(act.get("label") or act.get("key") or ""),
                                }
                            )
                    items.append(
                        {
                            "id": nid,
                            "app": str(entry.get("app") or "Notification"),
                            "summary": str(entry.get("summary") or ""),
                            "body": str(entry.get("body") or ""),
                            "icon": str(entry.get("icon") or ""),
                            "image": str(entry.get("image") or ""),
                            "actions": clean_actions,
                            "hasReply": bool(entry.get("hasReply", False)),
                            "replyKey": str(entry.get("replyKey") or "inline-reply"),
                        }
                    )
                return items[:12]
        except (OSError, json.JSONDecodeError):
            pass

    if not shutil.which("makoctl"):
        return []
    active = _parse_mako_json(_run(["makoctl", "list", "-j"]))
    history = _parse_mako_json(_run(["makoctl", "history", "-j"]))
    items = []
    seen_ids = set()
    for batch in (active, history):
        for entry in batch:
            nid = _extract_mako_field(entry, "id", None)
            if nid is not None and (nid in seen_ids or nid in dismissed):
                continue
            if nid is not None:
                seen_ids.add(nid)
            items.append(
                {
                    "id": nid,
                    "app": str(_extract_mako_field(entry, "app-name", "Notification")),
                    "summary": str(_extract_mako_field(entry, "summary", "")),
                    "body": str(_extract_mako_field(entry, "body", "")),
                }
            )
    return items[:12]


def main():
    rt = _runtime_dir()
    dismissed_path = os.path.join(rt, "dismissed-notifs.json")
    history_path = os.path.join(rt, "notifications.json")
    dismissed = set(_load(dismissed_path, []))
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""

    if cmd == "list":
        print(json.dumps(_visible_notifications(rt), ensure_ascii=False))
        return 0

    if cmd == "dnd" and len(sys.argv) > 2:
        on = sys.argv[2].strip().lower() in ("1", "on", "true", "yes")
        os.makedirs(rt, exist_ok=True)
        with open(os.path.join(rt, "dnd.state"), "w", encoding="utf-8") as fh:
            fh.write("1" if on else "0")
        handled = False
        sock_path = os.path.join(rt, "daemon.sock")
        if os.path.isfile(sock_path):
            try:
                sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                sock.settimeout(0.6)
                sock.connect(sock_path)
                sock.sendall(b"notify-dnd\n")
                handled = sock.recv(64).startswith(b"ok")
                sock.close()
            except OSError:
                handled = False
        if not handled:
            pid_file = os.path.join(rt, "notify.pid")
            if os.path.isfile(pid_file):
                try:
                    with open(pid_file, "r", encoding="utf-8") as fh:
                        os.kill(int(fh.read().strip()), signal.SIGUSR1)
                except (OSError, ValueError):
                    pass
        if shutil.which("makoctl"):
            subprocess.run(
                ["makoctl", "mode", "-s" if on else "-r", "do-not-disturb"],
                capture_output=True,
            )
        return 0

    if cmd == "reply" and len(sys.argv) >= 4:
        try:
            nid = int(sys.argv[2])
        except ValueError:
            return 1
        text = " ".join(sys.argv[3:]).strip()
        if not text:
            return 1
        b64 = base64.b64encode(text.encode("utf-8")).decode("ascii")
        _daemon_cmd(rt, f"notify-reply {nid} {b64}")
        return 0

    if cmd == "action" and len(sys.argv) >= 4:
        try:
            nid = int(sys.argv[2])
        except ValueError:
            return 1
        key = sys.argv[3]
        b64 = base64.b64encode(key.encode("utf-8")).decode("ascii")
        _daemon_cmd(rt, f"notify-action {nid} {b64}")
        return 0

    if cmd == "dismiss" and len(sys.argv) > 2:
        try:
            dismissed.add(int(sys.argv[2]))
        except ValueError:
            pass
        if shutil.which("makoctl"):
            subprocess.run(["makoctl", "dismiss", "-h", "-n", sys.argv[2]], capture_output=True)
    elif cmd == "clear":
        if os.path.isfile(history_path):
            for entry in _load(history_path, []):
                if isinstance(entry, dict) and entry.get("id") is not None:
                    dismissed.add(entry["id"])
        elif shutil.which("makoctl"):
            for batch in (
                _parse_mako_json(_run(["makoctl", "list", "-j"])),
                _parse_mako_json(_run(["makoctl", "history", "-j"])),
            ):
                for entry in batch:
                    nid = _extract_mako_field(entry, "id", None)
                    if nid is not None:
                        dismissed.add(nid)
        if shutil.which("makoctl"):
            subprocess.run(["makoctl", "dismiss", "-a"], capture_output=True)
    else:
        return 1

    _save(dismissed_path, sorted(dismissed)[-200:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
