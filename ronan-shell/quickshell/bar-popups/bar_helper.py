#!/usr/bin/env python3
"""Audio (up to 200%), Wi-Fi (scan, connect, forget, QR), LAN monitor & tc bandwidth limiter helper."""

import concurrent.futures
import hashlib
import ipaddress
import json
import os
import re
import socket
import subprocess
import sys
import time

RUNTIME_DIR = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "ronan-shell")
os.makedirs(RUNTIME_DIR, exist_ok=True)

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
TC_HELPER = os.path.join(SCRIPT_DIR, "tc_limiter.sh")
ARP_GUARD_HELPER = os.path.join(SCRIPT_DIR, "arp_guard.sh")
ARP_DAEMON = os.path.join(SCRIPT_DIR, "arp_limiter_daemon.py")
ARP_SOCK = "/run/ronan-shell-limiter/daemon.sock"
ARP_STATE_FILE = "/run/ronan-shell-limiter/state.json"
SEEN_EVENTS_FILE = os.path.join(RUNTIME_DIR, "seen-limiter-events.json")
ARP_GUARD_STATE_FILE = os.path.join(RUNTIME_DIR, "arp-guard-state.json")
ARP_GUARD_ALERT_FILE = os.path.join(RUNTIME_DIR, "arp-guard-alert.json")
LIMITER_STATE_FILE = os.path.join(RUNTIME_DIR, "limiter-state.json")
NET_SPEED_FILE = os.path.join(RUNTIME_DIR, "net-speed.json")
OUI_PATH = "/usr/share/hwdata/oui.txt"


def _out(cmd, timeout=5):
    return subprocess.check_output(cmd, text=True, stderr=subprocess.DEVNULL, timeout=timeout).strip()


def _read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, dict) else default
    except (OSError, ValueError):
        return default


def _write_json(path, data):
    try:
        with open(path + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(data, fh, separators=(",", ":"))
        os.replace(path + ".tmp", path)
    except OSError:
        pass


# ==================== VOLUME ====================

def volume_state():
    vol = 0
    muted = False
    try:
        raw = _out(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
        parts = raw.split()
        if len(parts) >= 2:
            vol = round(float(parts[1]) * 100)
        muted = "[MUTED]" in raw
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return {"vol": max(0, min(200, vol)), "muted": muted}


# ==================== INTERFACE & ACTIVE META ====================

def _active_wifi_meta():
    iface = ""
    conn_name = ""
    fallback_iface = ""
    try:
        for line in _out(["nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "device"]).splitlines():
            parts = line.split(":", 3)
            if len(parts) < 4:
                continue
            dev, dtype, state, conn = parts[0].strip(), parts[1].strip(), parts[2].strip(), parts[3].strip()
            if dtype == "wifi":
                if not fallback_iface:
                    fallback_iface = dev
                if state.startswith("connected"):
                    iface = dev
                    conn_name = conn
                    break
    except (OSError, subprocess.SubprocessError):
        pass

    if not iface:
        iface = fallback_iface

    ip_addr = ""
    cidr = ""
    self_mac = ""
    gateway = ""
    is_hotspot = False

    if iface:
        try:
            with open(f"/sys/class/net/{iface}/address", "r", encoding="utf-8") as fh:
                self_mac = fh.read().strip().lower()
        except OSError:
            pass

        try:
            addr_data = json.loads(_out(["ip", "-j", "-4", "addr", "show", "dev", iface]))
            for entry in addr_data:
                for info in entry.get("addr_info", []):
                    if info.get("family") == "inet" and info.get("local"):
                        ip_addr = info["local"]
                        prefix = info.get("prefixlen", 24)
                        cidr = f"{ip_addr}/{prefix}"
                        break
                if ip_addr:
                    break
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

        try:
            routes = json.loads(_out(["ip", "-j", "route", "show", "default", "dev", iface]))
            for r in routes:
                if r.get("gateway"):
                    gateway = r["gateway"]
                    break
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    if conn_name and conn_name != "--":
        try:
            mode = _out(["nmcli", "-g", "802-11-wireless.mode", "connection", "show", conn_name]).lower()
            ipv4_method = _out(["nmcli", "-g", "ipv4.method", "connection", "show", conn_name]).lower()
            if mode == "ap" or ipv4_method == "shared":
                is_hotspot = True
        except (OSError, subprocess.SubprocessError):
            pass

    return {
        "iface": iface,
        "conn_name": conn_name if conn_name != "--" else "",
        "ip": ip_addr,
        "cidr": cidr,
        "self_mac": self_mac,
        "gateway": gateway,
        "is_hotspot": is_hotspot,
    }


# ==================== WI-FI ====================

def _split_nmcli_line(line):
    parts = re.split(r"(?<!\\):", line)
    return [p.replace("\\:", ":").replace("\\\\", "\\").strip() for p in parts]


def _freq_to_band(freq_str):
    m = re.search(r"(\d+)", freq_str or "")
    if not m:
        return ""
    mhz = int(m.group(1))
    if 2400 <= mhz <= 2500:
        return "2.4 GHz"
    if 4900 <= mhz <= 5900:
        return "5 GHz"
    if 5925 <= mhz <= 7125:
        return "6 GHz"
    return ""


def _active_dns(iface):
    if not iface:
        return ""
    try:
        raw = _out(["nmcli", "-t", "-g", "IP4.DNS", "device", "show", iface], timeout=2)
        vals = [v.strip() for v in raw.replace("|", "\n").splitlines() if v.strip()]
        return ", ".join(vals[:3])
    except (OSError, subprocess.SubprocessError):
        return ""


def _active_signal_dbm(iface):
    if not iface or not os.path.isfile("/proc/net/wireless"):
        return 0
    try:
        with open("/proc/net/wireless", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.strip().startswith(iface + ":"):
                    cols = line.split()
                    if len(cols) >= 4:
                        return int(round(float(cols[3].rstrip("."))))
    except (OSError, ValueError):
        pass
    return 0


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
            parts = _split_nmcli_line(line)
            if len(parts) >= 2 and "wireless" in parts[1]:
                saved.add(parts[0])
    except (OSError, subprocess.SubprocessError):
        pass

    nets = {}
    active_ssid = ""
    if enabled:
        try:
            cmd = [
                "nmcli", "-t",
                "-f", "IN-USE,SSID,BSSID,MODE,CHAN,FREQ,RATE,SIGNAL,SECURITY,WPA-FLAGS,RSN-FLAGS",
                "device", "wifi", "list",
            ]
            if not rescan:
                cmd.extend(["--rescan", "no"])
            raw = _out(cmd)
            for line in raw.splitlines():
                parts = _split_nmcli_line(line)
                if len(parts) < 11:
                    continue
                in_use = parts[0] == "*"
                ssid = parts[1]
                if not ssid:
                    continue
                bssid = parts[2]
                mode = parts[3]
                chan = parts[4]
                freq = parts[5]
                rate = parts[6]
                sig = int(parts[7]) if parts[7].isdigit() else 0
                sec = parts[8]
                wpa_flags = parts[9]
                rsn_flags = parts[10]
                if in_use:
                    active_ssid = ssid
                prev = nets.get(ssid)
                if prev is None or in_use or sig > prev["signal"]:
                    nets[ssid] = {
                        "ssid": ssid,
                        "bssid": bssid,
                        "mode": mode,
                        "channel": chan,
                        "freq": freq,
                        "band": _freq_to_band(freq),
                        "rate": rate,
                        "signal": sig,
                        "security": sec,
                        "wpa_flags": "" if wpa_flags in ("(none)", "--") else wpa_flags,
                        "rsn_flags": "" if rsn_flags in ("(none)", "--") else rsn_flags,
                        "in_use": in_use,
                        "saved": ssid in saved,
                    }
        except (OSError, subprocess.SubprocessError, ValueError):
            pass

    meta = _active_wifi_meta()
    if not active_ssid and meta["is_hotspot"] and meta["conn_name"]:
        active_ssid = meta["conn_name"]

    dns = _active_dns(meta["iface"]) if (enabled and active_ssid) else ""
    sig_dbm = _active_signal_dbm(meta["iface"]) if (enabled and active_ssid) else 0

    ordered = sorted(nets.values(), key=lambda x: (0 if x["in_use"] else 1, -x["signal"], x["ssid"].lower()))
    result = {
        "enabled": enabled,
        "active_ssid": active_ssid,
        "iface": meta["iface"],
        "ip": meta["ip"],
        "gateway": meta["gateway"],
        "dns": dns,
        "signal_dbm": sig_dbm,
        "is_hotspot": meta["is_hotspot"],
        "networks": ordered[:18],
    }
    _write_json(os.path.join(RUNTIME_DIR, "wifi-cache.json"), result)
    return result


def wifi_cached():
    cache_path = os.path.join(RUNTIME_DIR, "wifi-cache.json")
    if os.path.isfile(cache_path):
        data = _read_json(cache_path, None)
        if data is not None:
            return data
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


# ==================== OUI LOOKUP, LAN SCAN & NET SPEED ====================

def _lookup_oui_vendors(macs):
    prefixes = {}
    for mac in macs:
        clean = mac.replace(":", "").replace("-", "").upper()
        if len(clean) >= 6:
            prefixes[clean[:6]] = ""
    if not prefixes or not os.path.isfile(OUI_PATH):
        return {}

    remaining = set(prefixes.keys())
    try:
        with open(OUI_PATH, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if "(base 16)" not in line:
                    continue
                head = line[:6].upper()
                if head in remaining:
                    parts = line.split("(base 16)", 1)
                    if len(parts) == 2:
                        vendor = parts[1].strip()
                        prefixes[head] = vendor
                        remaining.discard(head)
                        if not remaining:
                            break
    except OSError:
        pass
    return prefixes


def _probe_udp_host(ip):
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(0.05)
            sock.sendto(b"\x00", (ip, 9))
    except OSError:
        pass


HOSTNAME_CACHE_FILE = os.path.join(RUNTIME_DIR, "hostname-cache.json")


def _clean_hostname(name):
    name = (name or "").strip().rstrip(".")
    if name.lower().endswith(".local"):
        name = name[:-6]
    return name.strip()


def _is_randomized_mac(mac):
    if not mac or ":" not in mac:
        return False
    first = mac.split(":", 1)[0].strip()
    try:
        return bool(int(first, 16) & 0x02)
    except ValueError:
        return False


def _resolve_mdns(ip):
    try:
        res = subprocess.run(
            ["avahi-resolve-address", "-4", ip],
            capture_output=True,
            text=True,
            timeout=1.2,
        )
        if res.returncode == 0:
            line = res.stdout.strip().splitlines()
            if line:
                parts = line[0].split(None, 1)
                if len(parts) == 2:
                    return _clean_hostname(parts[1])
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def _resolve_netbios(ip):
    try:
        res = subprocess.run(
            ["nmblookup", "-A", ip],
            capture_output=True,
            text=True,
            timeout=1.2,
        )
        if res.returncode == 0:
            for line in res.stdout.splitlines():
                if "<00>" in line and "<GROUP>" not in line:
                    candidate = line.strip().split()[0].strip()
                    if candidate and not candidate.startswith("__"):
                        return candidate
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def _resolve_hostname(ip):
    # 1. mDNS / Avahi (.local — Android, iOS, macOS, Linux, smart TVs)
    host = _resolve_mdns(ip)
    if host and host != ip:
        return host

    # 2. NetBIOS (Windows PC, NAS, Samba)
    host = _resolve_netbios(ip)
    if host and host != ip:
        return host

    # 3. Standard reverse DNS (router DHCP DNS)
    try:
        host, _, _ = socket.gethostbyaddr(ip)
        host = _clean_hostname(host)
        if host and host != ip:
            return host
    except (OSError, socket.herror, socket.gaierror):
        pass

    return ""


def _has_htb_qdisc(iface):
    if not iface:
        return False
    for dev in (iface, "ifb0"):
        if not os.path.exists(f"/sys/class/net/{dev}"):
            continue
        try:
            out = _out(["tc", "qdisc", "show", "dev", dev], timeout=2)
            if "qdisc htb " in out:
                return True
        except (OSError, subprocess.SubprocessError):
            pass
    return False


def _arp_socket_cmd(payload, timeout=10.0):
    if not os.path.exists(ARP_SOCK):
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(timeout)
            sock.connect(ARP_SOCK)
            sock.sendall((json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8"))
            raw = b""
            while len(raw) < 131072:
                chunk = sock.recv(4096)
                if not chunk:
                    break
                raw += chunk
                if b"\n" in raw:
                    break
        line = raw.split(b"\n", 1)[0].decode("utf-8", errors="replace").strip()
        if not line:
            return None
        return json.loads(line)
    except (OSError, ValueError):
        return None


def _has_global_ipv6(iface):
    if not iface:
        return False
    try:
        raw = json.loads(_out(["ip", "-j", "-6", "addr", "show", "dev", iface], timeout=2))
        for entry in raw:
            for info in entry.get("addr_info", []):
                if info.get("family") == "inet6" and info.get("scope") == "global":
                    return True
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return False


def _arp_state(meta):
    iface = meta.get("iface", "")
    if not os.path.exists(ARP_SOCK):
        return {
            "active": False,
            "count": 0,
            "lock_network": False,
            "ipv6_global": _has_global_ipv6(iface),
            "client_limits": {},
        }
    data = _read_json(ARP_STATE_FILE, {})
    if not data or not data.get("active"):
        return {
            "active": False,
            "count": 0,
            "lock_network": False,
            "ipv6_global": _has_global_ipv6(iface),
            "client_limits": {},
        }
    if iface and data.get("iface") and data.get("iface") != iface:
        return {
            "active": False,
            "count": 0,
            "lock_network": False,
            "ipv6_global": _has_global_ipv6(iface),
            "client_limits": {},
        }
    clients = data.get("client_limits") or {}
    return {
        "active": True,
        "count": len(clients),
        "lock_network": bool(data.get("lock_network", False)),
        "ipv6_global": bool(data.get("ipv6_global", False)) or _has_global_ipv6(iface),
        "client_limits": clients,
    }


def _ensure_arp_daemon(meta):
    iface = meta.get("iface", "")
    if not iface:
        return False, "Tidak ada interface Wi-Fi aktif."
    existing = _arp_socket_cmd({"cmd": "status"}, timeout=1.5)
    if existing and existing.get("ok"):
        if existing.get("iface") == iface:
            return True, ""
        # Interface changed; stop old daemon cleanly before starting on new iface
        _arp_socket_cmd({"cmd": "stop"}, timeout=5.0)
        time.sleep(0.4)

    if not os.path.isfile(ARP_DAEMON):
        return False, f"Daemon script tidak ditemukan: {ARP_DAEMON}"
    cmd = [
        "pkexec",
        sys.executable,
        ARP_DAEMON,
        "start",
        "--iface", iface,
        "--gateway", meta.get("gateway", ""),
        "--self-ip", meta.get("ip", ""),
        "--uid", str(os.getuid()),
        "--gid", str(os.getgid()),
    ]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "Timeout menunggu otentikasi polkit."
    except OSError as exc:
        return False, str(exc)

    if proc.returncode == 0:
        # Daemon takes over root HTB qdisc; clear stale local-limit state file
        _write_json(LIMITER_STATE_FILE, {
            "iface": iface,
            "local_limit": {"down_mbps": 0, "up_mbps": 0, "active": False},
            "client_limits": {},
        })
        return True, ""
    if proc.returncode in (126, 127):
        return False, "Otentikasi dibatalkan oleh pengguna."
    msg = (proc.stderr or proc.stdout or f"ARP daemon gagal (exit {proc.returncode})").strip()
    return False, msg


# ==================== ARP GUARD LITE (STATIC GATEWAY ARP + WATCHER) ====================

def _active_bssid(iface):
    if not iface:
        return ""
    try:
        raw = _out(["nmcli", "-t", "-f", "ACTIVE,BSSID", "device", "wifi", "list", "--rescan", "no"], timeout=2)
        for line in raw.splitlines():
            parts = _split_nmcli_line(line)
            if len(parts) >= 2 and parts[0].lower() == "yes":
                return parts[1].lower()
    except (OSError, subprocess.SubprocessError):
        pass
    return ""


def _gateway_neigh_info(iface, gateway_ip):
    if not iface or not gateway_ip:
        return {"mac": "", "permanent": False, "states": []}
    try:
        raw = json.loads(_out(["ip", "-j", "neigh", "show", gateway_ip, "dev", iface], timeout=2))
        for item in raw:
            mac = (item.get("lladdr") or "").strip().lower()
            states = item.get("state") or []
            if isinstance(states, str):
                states = [states]
            return {
                "mac": mac,
                "permanent": "PERMANENT" in states,
                "states": states,
            }
    except (OSError, subprocess.SubprocessError, ValueError):
        pass
    return {"mac": "", "permanent": False, "states": []}


def _run_pkexec_guard(args):
    if not os.path.isfile(ARP_GUARD_HELPER):
        return False, f"Helper script tidak ditemukan: {ARP_GUARD_HELPER}"
    try:
        proc = subprocess.run(["pkexec", ARP_GUARD_HELPER] + args, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "Timeout menunggu otentikasi polkit."
    except OSError as exc:
        return False, str(exc)

    if proc.returncode == 0:
        return True, ""
    if proc.returncode in (126, 127):
        return False, "Otentikasi dibatalkan oleh pengguna."
    msg = (proc.stderr or proc.stdout or f"arp_guard gagal (exit {proc.returncode})").strip()
    return False, msg


def _notify_guard(title, body, key, urgency="normal"):
    seen = _read_json(ARP_GUARD_ALERT_FILE, {})
    if seen.get("last_key") == key:
        return
    _write_json(ARP_GUARD_ALERT_FILE, {"last_key": key, "ts": time.time()})
    try:
        subprocess.Popen(
            ["notify-send", "-u", urgency, "-a", "Ronan Shell ARP Guard", title, body],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        pass


def _arp_guard_status(meta=None):
    if meta is None:
        meta = _active_wifi_meta()
    iface = meta.get("iface", "")
    ssid = meta.get("conn_name", "")
    gateway = meta.get("gateway", "")
    bssid = _active_bssid(iface) if (iface and ssid) else ""
    neigh = _gateway_neigh_info(iface, gateway)
    cur_mac = neigh["mac"]
    is_perm = neigh["permanent"]

    stored = _read_json(ARP_GUARD_STATE_FILE, {})
    baselines = dict(stored.get("baselines") or {})
    net_key = f"{ssid}|{bssid}|{gateway}" if (ssid and gateway) else ""
    baseline_mac = baselines.get(net_key, "") if net_key else ""

    # Auto-record baseline MAC the first time we see a valid gateway on this AP
    if net_key and cur_mac and not baseline_mac and not is_perm:
        baseline_mac = cur_mac
        baselines[net_key] = cur_mac
        stored["baselines"] = baselines
        _write_json(ARP_GUARD_STATE_FILE, stored)

    locked_key = stored.get("locked_key", "")
    locked_ssid = stored.get("locked_ssid", "")
    locked_mac = stored.get("locked_mac", "")
    mismatch = False
    alert = False

    if is_perm and locked_key and net_key and locked_key != net_key:
        mismatch = True
        _notify_guard(
            "Static ARP aktif di Wi-Fi lama",
            f"Gateway masih terkunci ke '{locked_ssid}'. Buka pop-up Wi-Fi & klik Unlock.",
            f"mismatch:{net_key}:{locked_key}",
            urgency="normal",
        )
    elif net_key and baseline_mac and cur_mac and cur_mac != baseline_mac:
        alert = True
        _notify_guard(
            "Indikasi ARP Spoofing!",
            f"MAC router {gateway} berubah: {baseline_mac} → {cur_mac}",
            f"spoof:{net_key}:{cur_mac}",
            urgency="critical",
        )
    elif is_perm and locked_key == net_key and locked_mac:
        baseline_mac = locked_mac

    # Clear stale alert dedupe when back to normal
    if not alert and not mismatch:
        seen = _read_json(ARP_GUARD_ALERT_FILE, {})
        if seen.get("last_key"):
            _write_json(ARP_GUARD_ALERT_FILE, {"last_key": "", "ts": time.time()})

    return {
        "iface": iface,
        "ssid": ssid,
        "bssid": bssid,
        "gateway": gateway,
        "current_mac": cur_mac,
        "baseline_mac": baseline_mac,
        "locked": is_perm,
        "locked_ssid": locked_ssid if is_perm else "",
        "mismatch": mismatch,
        "alert": alert,
    }


def arp_guard_lock():
    meta = _active_wifi_meta()
    iface = meta.get("iface", "")
    gateway = meta.get("gateway", "")
    ssid = meta.get("conn_name", "")
    if not iface or not gateway:
        return {"ok": False, "error": "Tidak ada koneksi Wi-Fi / gateway aktif.", "arp_guard": _arp_guard_status(meta)}

    bssid = _active_bssid(iface)
    neigh = _gateway_neigh_info(iface, gateway)
    gw_mac = neigh["mac"]
    if not gw_mac:
        return {"ok": False, "error": f"MAC router ({gateway}) belum ditemukan di tabel ARP.", "arp_guard": _arp_guard_status(meta)}

    ok, err = _run_pkexec_guard(["lock", iface, gateway, gw_mac])
    if ok:
        stored = _read_json(ARP_GUARD_STATE_FILE, {})
        baselines = dict(stored.get("baselines") or {})
        net_key = f"{ssid}|{bssid}|{gateway}"
        baselines[net_key] = gw_mac
        stored["baselines"] = baselines
        stored["locked_key"] = net_key
        stored["locked_ssid"] = ssid
        stored["locked_mac"] = gw_mac
        stored["locked_iface"] = iface
        stored["locked_gateway"] = gateway
        _write_json(ARP_GUARD_STATE_FILE, stored)
        _write_json(ARP_GUARD_ALERT_FILE, {"last_key": "", "ts": time.time()})

    res = _verified_limiter_state(meta)
    res["ok"] = ok
    res["error"] = err
    return res


def arp_guard_unlock():
    meta = _active_wifi_meta()
    iface = meta.get("iface", "")
    gateway = meta.get("gateway", "")
    stored = _read_json(ARP_GUARD_STATE_FILE, {})
    target_iface = iface or stored.get("locked_iface", "")
    target_gw = gateway or stored.get("locked_gateway", "")

    if not target_iface or not target_gw:
        return {"ok": True, "error": "", "arp_guard": _arp_guard_status(meta)}

    ok, err = _run_pkexec_guard(["unlock", target_iface, target_gw])
    if ok:
        stored["locked_key"] = ""
        stored["locked_ssid"] = ""
        stored["locked_mac"] = ""
        stored["locked_iface"] = ""
        stored["locked_gateway"] = ""
        _write_json(ARP_GUARD_STATE_FILE, stored)
        _write_json(ARP_GUARD_ALERT_FILE, {"last_key": "", "ts": time.time()})

    res = _verified_limiter_state(meta)
    res["ok"] = ok
    res["error"] = err
    return res


def arp_guard_reset_baseline():
    meta = _active_wifi_meta()
    iface = meta.get("iface", "")
    ssid = meta.get("conn_name", "")
    gateway = meta.get("gateway", "")
    bssid = _active_bssid(iface) if (iface and ssid) else ""
    cur_mac = _gateway_neigh_info(iface, gateway)["mac"]
    if ssid and gateway and cur_mac:
        stored = _read_json(ARP_GUARD_STATE_FILE, {})
        baselines = dict(stored.get("baselines") or {})
        baselines[f"{ssid}|{bssid}|{gateway}"] = cur_mac
        stored["baselines"] = baselines
        _write_json(ARP_GUARD_STATE_FILE, stored)
        _write_json(ARP_GUARD_ALERT_FILE, {"last_key": "", "ts": time.time()})
    res = _verified_limiter_state(meta)
    res["ok"] = True
    res["error"] = ""
    return res


def _verified_limiter_state(meta):
    iface = meta.get("iface", "")
    stored = _read_json(LIMITER_STATE_FILE, {})
    htb_live = _has_htb_qdisc(iface)
    arp_st = _arp_state(meta)

    local_limit = stored.get("local_limit") or {"down_mbps": 0, "up_mbps": 0, "active": False}
    client_limits = stored.get("client_limits") or {}

    if arp_st["active"] and not meta.get("is_hotspot", False):
        local_limit = {"down_mbps": 0, "up_mbps": 0, "active": False}
        client_limits = arp_st["client_limits"]
    elif not htb_live or (iface and stored.get("iface") and stored.get("iface") != iface):
        local_limit = {"down_mbps": 0, "up_mbps": 0, "active": False}
        client_limits = {}
    else:
        d = float(local_limit.get("down_mbps", 0) or 0)
        u = float(local_limit.get("up_mbps", 0) or 0)
        local_limit = {"down_mbps": d, "up_mbps": u, "active": (d > 0 or u > 0)}

    return {
        "iface": iface,
        "ssid": meta.get("conn_name", ""),
        "ip": meta.get("ip", ""),
        "gateway": meta.get("gateway", ""),
        "is_hotspot": bool(meta.get("is_hotspot", False)),
        "htb_live": htb_live,
        "arp_active": arp_st["active"],
        "arp_count": arp_st["count"],
        "lock_network": arp_st["lock_network"],
        "ipv6_global": arp_st["ipv6_global"],
        "arp_guard": _arp_guard_status(meta),
        "local_limit": local_limit,
        "client_limits": client_limits,
    }


def lan_scan():
    meta = _active_wifi_meta()
    iface = meta["iface"]
    self_ip = meta["ip"]
    self_mac = meta["self_mac"]
    gateway = meta["gateway"]
    lim = _verified_limiter_state(meta)

    if not iface or not self_ip:
        return {
            "ok": False,
            "error": "Tidak ada koneksi Wi-Fi aktif",
            "iface": iface,
            "ssid": meta["conn_name"],
            "is_hotspot": meta["is_hotspot"],
            "self_ip": self_ip,
            "self_mac": self_mac,
            "gateway": gateway,
            "subnet": "",
            "arp_active": lim["arp_active"],
            "arp_count": lim["arp_count"],
            "lock_network": lim["lock_network"],
            "ipv6_global": lim["ipv6_global"],
            "arp_guard": lim["arp_guard"],
            "local_limit": lim["local_limit"],
            "client_limits": lim["client_limits"],
            "devices": [],
        }

    net = ipaddress.IPv4Network(f"{self_ip}/24", strict=False)
    targets = [str(ip) for ip in net.hosts() if str(ip) != self_ip]

    # Non-root parallel UDP probe to populate kernel ARP neighbor table within /24
    with concurrent.futures.ThreadPoolExecutor(max_workers=64) as pool:
        list(pool.map(_probe_udp_host, targets))
    time.sleep(0.12)

    neigh_map = {}
    try:
        raw_neigh = json.loads(_out(["ip", "-j", "neigh", "show", "dev", iface], timeout=3))
        for item in raw_neigh:
            dst = item.get("dst", "")
            mac = (item.get("lladdr") or "").lower()
            states = item.get("state") or []
            if isinstance(states, str):
                states = [states]
            if not dst or ":" in dst:
                continue  # skip IPv6 entries
            if not mac or all(s in ("FAILED", "INCOMPLETE") for s in states):
                continue
            state_str = states[0] if states else "REACHABLE"
            neigh_map[dst] = {"ip": dst, "mac": mac, "state": state_str}
    except (OSError, subprocess.SubprocessError, ValueError):
        pass

    devices_by_ip = {}
    devices_by_ip[self_ip] = {
        "ip": self_ip,
        "mac": self_mac,
        "state": "SELF",
        "is_self": True,
        "is_gateway": False,
    }

    for ip, info in neigh_map.items():
        if ip == self_ip:
            continue
        devices_by_ip[ip] = {
            "ip": ip,
            "mac": info["mac"],
            "state": info["state"],
            "is_self": False,
            "is_gateway": (ip == gateway),
        }

    if gateway and gateway not in devices_by_ip:
        devices_by_ip[gateway] = {
            "ip": gateway,
            "mac": "",
            "state": "GATEWAY",
            "is_self": False,
            "is_gateway": True,
        }

    macs = [d["mac"] for d in devices_by_ip.values() if d["mac"]]
    oui_map = _lookup_oui_vendors(macs)

    # Multi-layer fast hostname resolution: mDNS (avahi) -> NetBIOS (nmblookup) -> rDNS
    # Cached by MAC/IP so sleeping devices retain their resolved names.
    os.environ.setdefault("RES_OPTIONS", "timeout:1 attempts:1")
    host_cache = _read_json(HOSTNAME_CACHE_FILE, {})
    hostnames = {}
    ips_to_resolve = [ip for ip, d in devices_by_ip.items() if not d["is_self"]]
    with concurrent.futures.ThreadPoolExecutor(max_workers=24) as pool:
        fut_map = {pool.submit(_resolve_hostname, ip): ip for ip in ips_to_resolve}
        done, _ = concurrent.futures.wait(fut_map.keys(), timeout=1.8)
        for fut in done:
            ip = fut_map[fut]
            try:
                hostnames[ip] = fut.result() or ""
            except Exception:
                hostnames[ip] = ""

    cache_dirty = False
    for ip, d in devices_by_ip.items():
        if d["is_self"]:
            continue
        cache_key = d["mac"] or ip
        resolved = hostnames.get(ip, "")
        if resolved:
            if host_cache.get(cache_key) != resolved:
                host_cache[cache_key] = resolved
                cache_dirty = True
        elif cache_key in host_cache:
            hostnames[ip] = host_cache[cache_key]
    if cache_dirty:
        _write_json(HOSTNAME_CACHE_FILE, host_cache)

    local_host = socket.gethostname()
    client_limits = lim["client_limits"]
    now_ts = time.time()
    devices = []
    for ip, d in devices_by_ip.items():
        clean_mac = d["mac"].replace(":", "").replace("-", "").upper()
        vendor = oui_map.get(clean_mac[:6], "") if len(clean_mac) >= 6 else ""
        if not vendor and _is_randomized_mac(d["mac"]):
            vendor = "Private MAC"
        host = local_host if d["is_self"] else hostnames.get(ip, "")
        c_lim = client_limits.get(ip, {})
        exp = c_lim.get("expires_at")
        rem_sec = max(0, int(round(float(exp) - now_ts))) if isinstance(exp, (int, float)) else 0
        devices.append({
            "ip": ip,
            "mac": d["mac"],
            "hostname": host,
            "vendor": vendor,
            "state": d["state"],
            "is_self": d["is_self"],
            "is_gateway": d["is_gateway"],
            "limit_down_mbps": float(c_lim.get("down_mbps", 0) or 0),
            "limit_up_mbps": float(c_lim.get("up_mbps", 0) or 0),
            "blocked": bool(c_lim.get("blocked", False)),
            "remaining_sec": rem_sec,
            "rx_kbps": float(c_lim.get("rx_kbps", 0.0) or 0.0),
            "tx_kbps": float(c_lim.get("tx_kbps", 0.0) or 0.0),
        })

    devices.sort(key=lambda x: (
        0 if x["is_self"] else (1 if x["is_gateway"] else 2),
        tuple(int(p) for p in x["ip"].split(".")) if x["ip"].count(".") == 3 else (0,),
    ))

    return {
        "ok": True,
        "iface": iface,
        "ssid": meta["conn_name"],
        "is_hotspot": meta["is_hotspot"],
        "self_ip": self_ip,
        "self_mac": self_mac,
        "gateway": gateway,
        "subnet": str(net),
        "arp_active": lim["arp_active"],
        "arp_count": lim["arp_count"],
        "lock_network": lim["lock_network"],
        "ipv6_global": lim["ipv6_global"],
        "arp_guard": lim["arp_guard"],
        "local_limit": lim["local_limit"],
        "client_limits": client_limits,
        "devices": devices,
    }


def net_speed():
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface or not os.path.isdir(f"/sys/class/net/{iface}/statistics"):
        return {"iface": iface, "rx_kbps": 0.0, "tx_kbps": 0.0}

    try:
        with open(f"/sys/class/net/{iface}/statistics/rx_bytes", "r", encoding="utf-8") as fh:
            rx = int(fh.read().strip())
        with open(f"/sys/class/net/{iface}/statistics/tx_bytes", "r", encoding="utf-8") as fh:
            tx = int(fh.read().strip())
    except (OSError, ValueError):
        return {"iface": iface, "rx_kbps": 0.0, "tx_kbps": 0.0}

    now = time.monotonic()
    prev = _read_json(NET_SPEED_FILE, {})
    rx_kbps = 0.0
    tx_kbps = 0.0
    if prev.get("iface") == iface and isinstance(prev.get("t"), (int, float)):
        dt = now - float(prev["t"])
        if 0.1 <= dt <= 30.0:
            drx = max(0, rx - int(prev.get("rx", rx)))
            dtx = max(0, tx - int(prev.get("tx", tx)))
            rx_kbps = round((drx * 8.0) / (dt * 1000.0), 1)
            tx_kbps = round((dtx * 8.0) / (dt * 1000.0), 1)

    _write_json(NET_SPEED_FILE, {"iface": iface, "t": now, "rx": rx, "tx": tx})
    return {"iface": iface, "rx_kbps": rx_kbps, "tx_kbps": tx_kbps}


# ==================== TC BANDWIDTH LIMITER ====================

def _run_pkexec_tc(args):
    if not os.path.isfile(TC_HELPER):
        return False, f"Helper script tidak ditemukan: {TC_HELPER}"
    try:
        proc = subprocess.run(["pkexec", TC_HELPER] + args, capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        return False, "Timeout menunggu otentikasi polkit."
    except OSError as exc:
        return False, str(exc)

    if proc.returncode == 0:
        return True, ""
    if proc.returncode in (126, 127):
        return False, "Otentikasi dibatalkan oleh pengguna."
    msg = (proc.stderr or proc.stdout or f"tc gagal (exit {proc.returncode})").strip()
    return False, msg


def _mbps_to_kbps(val):
    try:
        v = max(0.0, float(val))
    except (TypeError, ValueError):
        v = 0.0
    return round(v, 2), max(0, int(round(v * 1000)))


def limiter_set_local(down_val, up_val):
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Tidak ada interface Wi-Fi aktif."
        return res

    if _arp_state(meta)["active"]:
        _arp_socket_cmd({"cmd": "stop"}, timeout=5.0)
        time.sleep(0.35)

    down_mbps, down_kbps = _mbps_to_kbps(down_val)
    up_mbps, up_kbps = _mbps_to_kbps(up_val)

    ok, err = _run_pkexec_tc(["set-local", iface, str(down_kbps), str(up_kbps)])
    if ok:
        _write_json(LIMITER_STATE_FILE, {
            "iface": iface,
            "local_limit": {
                "down_mbps": down_mbps,
                "up_mbps": up_mbps,
                "active": (down_kbps > 0 or up_kbps > 0),
            },
            "client_limits": {},
        })
    res = _verified_limiter_state(meta)
    res["ok"] = ok
    res["error"] = err
    return res


def limiter_set_client(ip, down_val, up_val, mac="", duration_min=0):
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Tidak ada interface Wi-Fi aktif."
        return res

    try:
        ipaddress.IPv4Address(ip)
    except ValueError:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = f"IP tidak valid: {ip}"
        return res

    down_mbps, _ = _mbps_to_kbps(down_val)
    up_mbps, _ = _mbps_to_kbps(up_val)
    try:
        dur_min = max(0.0, float(duration_min or 0))
    except (TypeError, ValueError):
        dur_min = 0.0

    # Client mode on home Wi-Fi -> ARP spoof + nft + tc daemon (evillimiter-ng style)
    if not meta["is_hotspot"]:
        if down_mbps <= 0 and up_mbps <= 0:
            return limiter_free_client(ip)
        ok, err = _ensure_arp_daemon(meta)
        if not ok:
            res = _verified_limiter_state(meta)
            res["ok"] = False
            res["error"] = err
            return res
        resp = _arp_socket_cmd({
            "cmd": "limit",
            "ip": ip,
            "mac": mac,
            "down_mbps": down_mbps,
            "up_mbps": up_mbps,
            "duration_min": dur_min,
        }, timeout=12.0)
        res = _verified_limiter_state(meta)
        if resp and resp.get("ok"):
            res["ok"] = True
            res["error"] = ""
        else:
            res["ok"] = False
            res["error"] = (resp or {}).get("error", "Gagal menerapkan limit via ARP daemon.")
        return res

    # Hotspot AP mode -> direct tc HTB + ifb0 shaping
    stored = _read_json(LIMITER_STATE_FILE, {})
    client_limits = dict(stored.get("client_limits") or {})
    if down_mbps <= 0 and up_mbps <= 0:
        client_limits.pop(ip, None)
    else:
        client_limits[ip] = {"down_mbps": down_mbps, "up_mbps": up_mbps}

    specs = []
    for cip, vals in client_limits.items():
        dk = max(0, int(round(float(vals.get("down_mbps", 0) or 0) * 1000)))
        uk = max(0, int(round(float(vals.get("up_mbps", 0) or 0) * 1000)))
        if dk > 0 or uk > 0:
            specs.append(f"{cip}:{dk}:{uk}")

    ok, err = _run_pkexec_tc(["set-hotspot", iface] + specs)
    if ok:
        _write_json(LIMITER_STATE_FILE, {
            "iface": iface,
            "local_limit": {"down_mbps": 0, "up_mbps": 0, "active": False},
            "client_limits": client_limits,
        })
    res = _verified_limiter_state(meta)
    res["ok"] = ok
    res["error"] = err
    return res


def limiter_block_client(ip, mac="", duration_min=0):
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Tidak ada interface Wi-Fi aktif."
        return res
    if meta["is_hotspot"]:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Gunakan Limit 0.01M atau nonaktifkan Hotspot untuk memutus client AP."
        return res

    try:
        dur_min = max(0.0, float(duration_min or 0))
    except (TypeError, ValueError):
        dur_min = 0.0

    ok, err = _ensure_arp_daemon(meta)
    if not ok:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = err
        return res

    resp = _arp_socket_cmd({"cmd": "block", "ip": ip, "mac": mac, "duration_min": dur_min}, timeout=12.0)
    res = _verified_limiter_state(meta)
    if resp and resp.get("ok"):
        res["ok"] = True
        res["error"] = ""
    else:
        res["ok"] = False
        res["error"] = (resp or {}).get("error", "Gagal memblokir perangkat.")
    return res


def limiter_block_all(duration_min=0):
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Tidak ada interface Wi-Fi aktif."
        return res
    if meta["is_hotspot"]:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Block All hanya tersedia di mode Client (Wi-Fi rumah)."
        return res

    scan = lan_scan()
    targets = [
        {"ip": d["ip"], "mac": d.get("mac", "")}
        for d in (scan.get("devices") or [])
        if not d.get("is_self") and not d.get("is_gateway") and d.get("ip")
    ]
    if not targets:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Tidak ada device lain yang terdeteksi untuk diblokir."
        return res

    ok, err = _ensure_arp_daemon(meta)
    if not ok:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = err
        return res

    try:
        dur_min = max(0.0, float(duration_min or 0))
    except (TypeError, ValueError):
        dur_min = 0.0

    resp = _arp_socket_cmd(
        {"cmd": "block-all", "targets": targets, "duration_min": dur_min},
        timeout=20.0,
    )
    res = _verified_limiter_state(meta)
    if resp and resp.get("ok"):
        res["ok"] = True
        res["error"] = ""
    else:
        res["ok"] = False
        res["error"] = (resp or {}).get("error", "Gagal menjalankan Block All.")
    return res


def limiter_free_all():
    meta = _active_wifi_meta()
    resp = _arp_socket_cmd({"cmd": "free-all"}, timeout=12.0)
    res = _verified_limiter_state(meta)
    if resp is None or resp.get("ok"):
        res["ok"] = True
        res["error"] = ""
    else:
        res["ok"] = False
        res["error"] = resp.get("error", "Gagal membuka blokir semua device.")
    return res


def limiter_free_client(ip):
    meta = _active_wifi_meta()
    if meta["is_hotspot"]:
        return limiter_set_client(ip, 0, 0)
    resp = _arp_socket_cmd({"cmd": "free", "ip": ip}, timeout=10.0)
    res = _verified_limiter_state(meta)
    if resp is None or resp.get("ok"):
        res["ok"] = True
        res["error"] = ""
    else:
        res["ok"] = False
        res["error"] = resp.get("error", "Gagal membebaskan perangkat.")
    return res


def limiter_arp_start():
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "Tidak ada interface Wi-Fi aktif."
        return res
    if meta["is_hotspot"]:
        res = _verified_limiter_state(meta)
        res["ok"] = False
        res["error"] = "ARP Limiter hanya untuk mode Client (mode Hotspot AP langsung pakai tc)."
        return res
    ok, err = _ensure_arp_daemon(meta)
    res = _verified_limiter_state(meta)
    res["ok"] = ok
    res["error"] = err
    return res


def limiter_arp_stop():
    meta = _active_wifi_meta()
    resp = _arp_socket_cmd({"cmd": "stop"}, timeout=8.0)
    time.sleep(0.35)
    res = _verified_limiter_state(meta)
    if resp is None or resp.get("ok"):
        res["ok"] = True
        res["error"] = ""
    else:
        res["ok"] = False
        res["error"] = resp.get("error", "Gagal menghentikan ARP limiter daemon.")
    return res


def _dispatch_limiter_events(events):
    if not isinstance(events, list) or not events:
        return
    seen_data = _read_json(SEEN_EVENTS_FILE, {})
    last_ts = float(seen_data.get("last_ts", 0.0) or 0.0)
    max_ts = last_ts
    host_cache = _read_json(HOSTNAME_CACHE_FILE, {})

    for ev in events:
        if not isinstance(ev, dict):
            continue
        ts = float(ev.get("ts", 0.0) or 0.0)
        if ts <= last_ts:
            continue
        if ts > max_ts:
            max_ts = ts
        reason = ev.get("reason", "")
        ip = str(ev.get("ip", ""))
        mac = str(ev.get("mac", "")).lower()
        label = host_cache.get(mac) or host_cache.get(ip) or ip
        title = ""
        body = ""
        if reason == "expired":
            mode = "Blokir" if ev.get("mode") == "block" else "Limit"
            title = f"{mode} selesai"
            body = f"{label} ({ip}) sudah kembali bebas."
        elif reason == "auto_blocked":
            title = "Device baru diblokir"
            body = f"{label} ({ip}) otomatis diblokir (Lock Network ON)."
        elif reason == "migrated":
            title = "Rule dipindahkan"
            body = f"{label} pindah IP ke {ip}; rule tetap aktif."
        if title:
            try:
                subprocess.Popen(
                    ["notify-send", "-a", "Ronan Shell Wi-Fi", title, body],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            except OSError:
                pass

    if max_ts > last_ts:
        _write_json(SEEN_EVENTS_FILE, {"last_ts": max_ts})


def limiter_live():
    meta = _active_wifi_meta()
    guard = _arp_guard_status(meta)
    if not os.path.exists(ARP_SOCK):
        return {
            "ok": True,
            "arp_active": False,
            "arp_count": 0,
            "lock_network": False,
            "ipv6_global": _has_global_ipv6(meta.get("iface", "")),
            "arp_guard": guard,
            "clients": {},
        }
    data = _read_json(ARP_STATE_FILE, {})
    if not data or not data.get("active"):
        return {
            "ok": True,
            "arp_active": False,
            "arp_count": 0,
            "lock_network": False,
            "ipv6_global": _has_global_ipv6(meta.get("iface", "")),
            "arp_guard": guard,
            "clients": {},
        }

    _dispatch_limiter_events(data.get("events") or [])
    now_ts = time.time()
    clients = {}
    for ip, info in (data.get("client_limits") or {}).items():
        exp = info.get("expires_at")
        rem_sec = max(0, int(round(float(exp) - now_ts))) if isinstance(exp, (int, float)) else 0
        clients[ip] = {
            "down_mbps": float(info.get("down_mbps", 0) or 0),
            "up_mbps": float(info.get("up_mbps", 0) or 0),
            "blocked": bool(info.get("blocked", False)),
            "remaining_sec": rem_sec,
            "rx_kbps": float(info.get("rx_kbps", 0.0) or 0.0),
            "tx_kbps": float(info.get("tx_kbps", 0.0) or 0.0),
        }
    return {
        "ok": True,
        "arp_active": True,
        "arp_count": len(clients),
        "lock_network": bool(data.get("lock_network", False)),
        "ipv6_global": bool(data.get("ipv6_global", False)),
        "arp_guard": guard,
        "clients": clients,
    }


def limiter_clear():
    meta = _active_wifi_meta()
    iface = meta["iface"]
    if not iface:
        res = _verified_limiter_state(meta)
        res["ok"] = True
        res["error"] = ""
        return res

    if _arp_state(meta)["active"]:
        _arp_socket_cmd({"cmd": "stop"}, timeout=8.0)
        time.sleep(0.35)
        _write_json(LIMITER_STATE_FILE, {
            "iface": iface,
            "local_limit": {"down_mbps": 0, "up_mbps": 0, "active": False},
            "client_limits": {},
        })
        res = _verified_limiter_state(meta)
        res["ok"] = True
        res["error"] = ""
        return res

    ok, err = _run_pkexec_tc(["clear", iface])
    if ok:
        _write_json(LIMITER_STATE_FILE, {
            "iface": iface,
            "local_limit": {"down_mbps": 0, "up_mbps": 0, "active": False},
            "client_limits": {},
        })
    res = _verified_limiter_state(meta)
    res["ok"] = ok
    res["error"] = err
    return res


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
    elif cmd == "lan-scan":
        print(json.dumps(lan_scan(), separators=(",", ":")))
    elif cmd == "net-speed":
        print(json.dumps(net_speed(), separators=(",", ":")))
    elif cmd == "limiter-state":
        print(json.dumps(_verified_limiter_state(_active_wifi_meta()), separators=(",", ":")))
    elif cmd == "limiter-set-local" and len(sys.argv) > 3:
        print(json.dumps(limiter_set_local(sys.argv[2], sys.argv[3]), separators=(",", ":")))
    elif cmd == "limiter-set-client" and len(sys.argv) > 4:
        mac = sys.argv[5] if len(sys.argv) > 5 else ""
        dur = sys.argv[6] if len(sys.argv) > 6 else "0"
        print(json.dumps(limiter_set_client(sys.argv[2], sys.argv[3], sys.argv[4], mac, dur), separators=(",", ":")))
    elif cmd == "limiter-block-client" and len(sys.argv) > 2:
        mac = sys.argv[3] if len(sys.argv) > 3 else ""
        dur = sys.argv[4] if len(sys.argv) > 4 else "0"
        print(json.dumps(limiter_block_client(sys.argv[2], mac, dur), separators=(",", ":")))
    elif cmd == "limiter-block-all":
        dur = sys.argv[2] if len(sys.argv) > 2 else "0"
        print(json.dumps(limiter_block_all(dur), separators=(",", ":")))
    elif cmd == "limiter-free-all":
        print(json.dumps(limiter_free_all(), separators=(",", ":")))
    elif cmd == "limiter-free-client" and len(sys.argv) > 2:
        print(json.dumps(limiter_free_client(sys.argv[2]), separators=(",", ":")))
    elif cmd == "limiter-arp-start":
        print(json.dumps(limiter_arp_start(), separators=(",", ":")))
    elif cmd == "limiter-arp-stop":
        print(json.dumps(limiter_arp_stop(), separators=(",", ":")))
    elif cmd == "limiter-live":
        print(json.dumps(limiter_live(), separators=(",", ":")))
    elif cmd == "arp-guard-status":
        print(json.dumps(_arp_guard_status(), separators=(",", ":")))
    elif cmd == "arp-guard-lock":
        print(json.dumps(arp_guard_lock(), separators=(",", ":")))
    elif cmd == "arp-guard-unlock":
        print(json.dumps(arp_guard_unlock(), separators=(",", ":")))
    elif cmd == "arp-guard-reset-baseline":
        print(json.dumps(arp_guard_reset_baseline(), separators=(",", ":")))
    elif cmd == "limiter-clear":
        print(json.dumps(limiter_clear(), separators=(",", ":")))


if __name__ == "__main__":
    main()
