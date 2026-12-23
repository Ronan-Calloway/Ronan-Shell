#!/usr/bin/env python3
"""Audio (up to 200%) and Wi-Fi (scan, connect, forget, QR) helper for Quickshell bar popups."""

import hashlib
import json
import os
import subprocess
import sys

RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
os.makedirs(RUNTIME_DIR, exist_ok=True)


def _out(cmd):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL).strip()


def volume_state():
    vol = 0
    muted = False
    try:
        raw = _out(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        # Format: "Volume: 0.77" or "Volume: 1.45 [MUTED]"
        parts = raw.split()
        if len(parts) >= 2:
            vol = round(float(parts[1]) * 100)
        muted = "[MUTED]" in raw
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return {"vol": max(0, min(200, vol)), "muted": muted}


def wifi_state(rescan=False):
    enabled = False
    try:
        enabled = _out(["nmcli", "radio", "wifi"]).lower() == "enabled"
    except (OSError, subprocess.SubprocessError):
        pass

    if rescan and enabled:
        try:
            subprocess.run(["nmcli", "device", "wifi", "rescan"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass

    saved = set()
    try:
        for line in _out(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"]).splitlines():
            parts = line.split(":")
            if len(parts) >= 2 and "wireless" in parts[1]:
                saved.add(parts[0])
    except (OSError, subprocess.SubprocessError):
        pass

    nets = {}
    active_ssid = ""
    if enabled:
        try:
            cmd = ["nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY", "device", "wifi", "list"]
            if not rescan:
                cmd.extend(["--rescan", "no"])
            raw = _out(cmd)
            for line in raw.splitlines():
                parts = line.split(":")
                if len(parts) < 4:
                    continue
                in_use = parts[0].strip() == "*"
                ssid = parts[1].strip()
                if not ssid:
                    continue
                sig = int(parts[2]) if parts[2].isdigit() else 0
                sec = parts[3].strip()
                if in_use:
                    active_ssid = ssid
                prev = nets.get(ssid)
                if prev is None or in_use or sig > prev["signal"]:
                    nets[ssid] = {
                        "ssid": ssid,
                        "signal": sig,
                        "security": sec,
                        "in_use": in_use,
                        "saved": ssid in saved,
                    }
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    ordered = sorted(nets.values(), key=lambda x: (0 if x["in_use"] else 1, -x["signal"], x["ssid"].lower()))
    result = {"enabled": enabled, "active_ssid": active_ssid, "networks": ordered[:18]}
    cache_path = os.path.join(RUNTIME_DIR, "wifi-cache.json")
    try:
        with open(cache_path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(result, fh, separators=(",", ":"))
        os.replace(cache_path + ".tmp", cache_path)
    except OSError:
        pass
    return result


def wifi_cached():
    cache_path = os.path.join(RUNTIME_DIR, "wifi-cache.json")
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            pass
    return wifi_state(rescan=False)


def wifi_qr(ssid):
    if not ssid:
        return {"ok": False, "error": "No SSID"}
    pw = ""
    sec_type = "nopass"
    try:
        pw = _out(["nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show", ssid])
        if pw:
            sec_type = "WPA"
    except (OSError, subprocess.SubprocessError):
        pass
    if not pw:
        try:
            raw = _out(["nmcli", "device", "wifi", "show-password"])
            for line in raw.splitlines():
                if line.lower().startswith("password:"):
                    pw = line.split(":", 1)[1].strip()
                    sec_type = "WPA"
                    break
        except (OSError, subprocess.SubprocessError):
            pass

    esc_ssid = ssid.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
    esc_pw = pw.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace(":", "\\:")
    payload = f"WIFI:T:{sec_type};S:{esc_ssid};P:{esc_pw};;" if sec_type != "nopass" else f"WIFI:T:nopass;S:{esc_ssid};;"

    h = hashlib.sha1(payload.encode("utf-8")).hexdigest()[:12]
    svg_path = os.path.join(RUNTIME_DIR, f"wifi-qr-{h}.svg")
    try:
        subprocess.run(["qrencode", "-t", "SVG", "-m", "2", "-o", svg_path, payload], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"ok": True, "svg": "file://" + svg_path, "ssid": ssid, "password": pw}
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": str(exc)}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "volume-state"
    if cmd == "volume-state":
        print(json.dumps(volume_state(), separators=(",", ":")))
    elif cmd == "volume-set" and len(sys.argv) > 2:
        pct = max(0, min(200, int(float(sys.argv[2]))))
        subprocess.run(["wpctl", "set-volume", "-l", "2.0", "@DEFAULT_AUDIO_SINK@", f"{pct}%"], check=False)
        print(json.dumps(volume_state(), separators=(",", ":")))
    elif cmd == "volume-mute":
        subprocess.run(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], check=False)
        print(json.dumps(volume_state(), separators=(",", ":")))
    elif cmd == "wifi-cached":
        print(json.dumps(wifi_cached(), separators=(",", ":")))
    elif cmd == "wifi-state":
        print(json.dumps(wifi_state(rescan=False), separators=(",", ":")))
    elif cmd == "wifi-disconnect" and len(sys.argv) > 2:
        ssid = sys.argv[2]
        subprocess.run(["nmcli", "connection", "down", ssid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(json.dumps(wifi_state(rescan=False), separators=(",", ":")))
    elif cmd == "wifi-scan":
        print(json.dumps(wifi_state(rescan=True), separators=(",", ":")))
    elif cmd == "wifi-toggle":
        cur = wifi_state(rescan=False)["enabled"]
        subprocess.run(["nmcli", "radio", "wifi", "off" if cur else "on"], check=False)
        print(json.dumps(wifi_state(rescan=False), separators=(",", ":")))
    elif cmd == "wifi-connect" and len(sys.argv) > 2:
        ssid = sys.argv[2]
        pw = sys.argv[3] if len(sys.argv) > 3 else ""
        if pw:
            r = subprocess.run(["nmcli", "device", "wifi", "connect", ssid, "password", pw], capture_output=True, text=True)
        else:
            r = subprocess.run(["nmcli", "connection", "up", ssid], capture_output=True, text=True)
            if r.returncode != 0:
                r = subprocess.run(["nmcli", "device", "wifi", "connect", ssid], capture_output=True, text=True)
        st = wifi_state(rescan=False)
        st["error"] = r.stderr.strip() if r.returncode != 0 else ""
        print(json.dumps(st, separators=(",", ":")))
    elif cmd == "wifi-forget" and len(sys.argv) > 2:
        ssid = sys.argv[2]
        subprocess.run(["nmcli", "connection", "delete", ssid], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print(json.dumps(wifi_state(rescan=False), separators=(",", ":")))
    elif cmd == "wifi-qr" and len(sys.argv) > 2:
        print(json.dumps(wifi_qr(sys.argv[2]), separators=(",", ":")))


if __name__ == "__main__":
    main()

