#!/usr/bin/python3
"""Lightweight Waybar network streamer with real-time internet connectivity state."""
import argparse
import json
import os
import signal
import sys
import threading
import time

from gi.repository import Gio, GLib

NM_BUS = "org.freedesktop.NetworkManager"
NM_PATH = "/org/freedesktop/NetworkManager"
NM_IFACE = "org.freedesktop.NetworkManager"
NM_AC_IFACE = "org.freedesktop.NetworkManager.Connection.Active"
NM_DEV_IFACE = "org.freedesktop.NetworkManager.Device"
NM_WIFI_IFACE = "org.freedesktop.NetworkManager.Device.Wireless"
NM_AP_IFACE = "org.freedesktop.NetworkManager.AccessPoint"
NM_IP4_IFACE = "org.freedesktop.NetworkManager.IP4Config"
DBUS_PROPS_IFACE = "org.freedesktop.DBus.Properties"

NORMAL_ICONS = ("󰤯", "󰤟", "󰤢", "󰤥", "󰤨")
ALERT_ICONS = ("󰤫", "󰤠", "󰤣", "󰤦", "󰤩")

# NetworkManager NMT_Connectivity values:
# 0 = unknown, 1 = none, 2 = portal, 3 = limited, 4 = full
CONN_UNKNOWN = 0
CONN_NONE = 1
CONN_PORTAL = 2
CONN_LIMITED = 3
CONN_FULL = 4


def _prop(bus, path, iface, name):
    """Fetch a single D-Bus property over an existing Gio.DBusConnection."""
    if not path or path == "/":
        return None
    try:
        res = bus.call_sync(
            NM_BUS,
            path,
            DBUS_PROPS_IFACE,
            "Get",
            GLib.Variant("(ss)", (iface, name)),
            GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE,
            1000,
            None,
        )
        return res.unpack()[0]
    except GLib.Error:
        return None


def _props_all(bus, path, iface):
    """Fetch all properties for a D-Bus interface cleanly."""
    if not path or path == "/":
        return {}
    try:
        res = bus.call_sync(
            NM_BUS,
            path,
            DBUS_PROPS_IFACE,
            "GetAll",
            GLib.Variant("(s)", (iface,)),
            GLib.VariantType("(a{sv})"),
            Gio.DBusCallFlags.NONE,
            1000,
            None,
        )
        return res.unpack()[0]
    except GLib.Error:
        return {}


def _signal_bucket(signal_pct):
    if signal_pct >= 80:
        return 4
    if signal_pct >= 55:
        return 3
    if signal_pct >= 30:
        return 2
    if signal_pct > 0:
        return 1
    return 0


def format_rate(bps):
    """Format bytes/sec concisely for Waybar pill and tooltip."""
    bps = max(0.0, float(bps))
    if bps < 1024:
        return f"{int(round(bps))} B/s"
    if bps < 1024 * 1024:
        kb = bps / 1024.0
        return f"{kb:.1f} KB/s" if kb < 100 else f"{int(round(kb))} KB/s"
    mb = bps / (1024.0 * 1024.0)
    return f"{mb:.1f} MB/s" if mb < 100 else f"{int(round(mb))} MB/s"


def _read_wireless_proc_signal(iface):
    if not iface or not os.path.isfile("/proc/net/wireless"):
        return None
    try:
        with open("/proc/net/wireless", "r", encoding="utf-8", errors="replace") as fh:
            for line in fh.readlines()[2:]:
                if ":" not in line:
                    continue
                name, rest = line.split(":", 1)
                if name.strip() == iface:
                    link = float(rest.split()[1].rstrip("."))
                    return max(0, min(100, int(round(link * 100.0 / 70.0))))
    except (OSError, ValueError, IndexError):
        pass
    return None


def _read_net_bytes(iface):
    if not iface:
        return None
    base = f"/sys/class/net/{iface}/statistics"
    try:
        with open(f"{base}/rx_bytes", "r", encoding="utf-8") as fr:
            rx = int(fr.read().strip())
        with open(f"{base}/tx_bytes", "r", encoding="utf-8") as ft:
            tx = int(ft.read().strip())
        return rx, tx
    except (OSError, ValueError):
        return None


def read_nm_state(bus):
    """Read current Wi-Fi/Ethernet, IP, signal strength, and connectivity via D-Bus."""
    nm = _props_all(bus, NM_PATH, NM_IFACE)
    if not nm:
        return {
            "kind": "disconnected",
            "wifi_enabled": False,
            "connectivity": CONN_NONE,
            "ssid": "",
            "iface": "",
            "ip": "",
            "signal": 0,
            "ac_path": "",
        }

    wifi_enabled = bool(nm.get("WirelessEnabled", False))
    connectivity = int(nm.get("Connectivity", CONN_UNKNOWN))
    pconn = nm.get("PrimaryConnection") or "/"
    ac_paths = []
    if pconn and pconn != "/":
        ac_paths.append(pconn)
    for p in nm.get("ActiveConnections") or []:
        if p and p != "/" and p not in ac_paths:
            ac_paths.append(p)

    chosen = None
    for ac_path in ac_paths:
        ac = _props_all(bus, ac_path, NM_AC_IFACE)
        if not ac:
            continue
        ctype = ac.get("Type", "")
        if ctype in ("802-11-wireless", "802-3-ethernet"):
            chosen = (ac_path, ac)
            break

    if chosen is None:
        return {
            "kind": "disconnected" if wifi_enabled else "disabled",
            "wifi_enabled": wifi_enabled,
            "connectivity": connectivity,
            "ssid": "",
            "iface": "",
            "ip": "",
            "signal": 0,
            "ac_path": "",
        }

    ac_path, ac = chosen
    ctype = ac.get("Type", "")
    ssid = ac.get("Id", "") or "Connected"
    devs = ac.get("Devices") or []
    dev_path = devs[0] if devs else ""
    iface = ""
    ip_str = ""
    sig = 0

    if dev_path:
        dev = _props_all(bus, dev_path, NM_DEV_IFACE)
        iface = dev.get("Interface", "") or ""
        ip4_path = dev.get("Ip4Config") or "/"
        if ip4_path and ip4_path != "/":
            addrs = _prop(bus, ip4_path, NM_IP4_IFACE, "AddressData") or []
            if addrs and isinstance(addrs[0], dict):
                ip_str = addrs[0].get("address", "") or ""
        if ctype == "802-11-wireless":
            ap_path = _prop(bus, dev_path, NM_WIFI_IFACE, "ActiveAccessPoint") or "/"
            if ap_path and ap_path != "/":
                sig_val = _prop(bus, ap_path, NM_AP_IFACE, "Strength")
                if sig_val is not None:
                    sig = int(sig_val)
            if sig == 0 and iface:
                proc_sig = _read_wireless_proc_signal(iface)
                if proc_sig is not None:
                    sig = proc_sig

    return {
        "kind": "wifi" if ctype == "802-11-wireless" else "ethernet",
        "wifi_enabled": wifi_enabled,
        "connectivity": connectivity,
        "ssid": ssid,
        "iface": iface,
        "ip": ip_str or "No IPv4",
        "signal": max(0, min(100, sig)),
        "ac_path": ac_path,
    }


def format_payload(state, down_bps=0.0, up_bps=0.0, vertical=False):
    """Build Waybar JSON object from network state and live byte rates."""
    kind = state.get("kind", "disconnected")
    conn = int(state.get("connectivity", CONN_UNKNOWN))
    ssid = state.get("ssid", "")
    iface = state.get("iface", "")
    ip_str = state.get("ip", "")
    sig = int(state.get("signal", 0))

    down_str = format_rate(down_bps)
    up_str = format_rate(up_bps)

    if kind == "disabled":
        return {
            "text": "󰤮",
            "tooltip": "Wi-Fi Mati",
            "class": "disabled",
        }
    if kind == "disconnected":
        return {
            "text": "󰤭",
            "tooltip": "Wi-Fi Tidak Terhubung",
            "class": "disconnected",
        }

    is_no_net = conn in (CONN_LIMITED, CONN_NONE)
    is_portal = conn == CONN_PORTAL

    if kind == "ethernet":
        if is_no_net:
            text = "󰈀 !" if vertical else f"󰈀 !  {down_str}"
            status_line = "Terhubung · Tidak ada koneksi internet"
            css_class = "no-internet"
        elif is_portal:
            text = "󰈀 !" if vertical else f"󰈀 !  {down_str}"
            status_line = "Terhubung · Perlu login jaringan (Captive Portal)"
            css_class = "portal"
        else:
            text = "󰈀" if vertical else f"󰈀  {down_str}"
            status_line = None
            css_class = "ethernet"
        lines = [f"{iface or ssid}: {ip_str}"]
        if status_line:
            lines.insert(1, status_line)
        lines.append(f"↓ {down_str}  ↑ {up_str}")
        return {"text": text, "tooltip": "\n".join(lines), "class": css_class}

    bucket = _signal_bucket(sig)
    if is_no_net or is_portal:
        icon = ALERT_ICONS[bucket]
        css_class = "no-internet" if is_no_net else "portal"
        status_line = (
            "Terhubung · Tidak ada koneksi internet"
            if is_no_net
            else "Terhubung · Perlu login jaringan (Captive Portal)"
        )
    else:
        icon = NORMAL_ICONS[bucket]
        css_class = "wifi"
        status_line = None

    text = icon if vertical else f"{icon}  {down_str}"
    lines = [f"{ssid} ({sig}%)"]
    if status_line:
        lines.append(status_line)
    if ip_str:
        lines.append(ip_str)
    lines.append(f"↓ {down_str}  ↑ {up_str}")
    return {"text": text, "tooltip": "\n".join(lines), "class": css_class}


def _trigger_connectivity_check(bus, inflight):
    if inflight["running"]:
        return
    inflight["running"] = True

    def _worker():
        try:
            bus.call_sync(
                NM_BUS,
                NM_PATH,
                NM_IFACE,
                "CheckConnectivity",
                None,
                GLib.VariantType("(u)"),
                Gio.DBusCallFlags.NONE,
                4000,
                None,
            )
        except GLib.Error:
            pass
        finally:
            inflight["running"] = False

    threading.Thread(target=_worker, daemon=True).start()


def main():
    parser = argparse.ArgumentParser(description="Waybar network module with internet check.")
    parser.add_argument("--vertical", action="store_true", help="Compact icon-only output for vertical bar.")
    parser.add_argument("--once", action="store_true", help="Print a single JSON payload and exit.")
    args = parser.parse_args()

    bus = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)

    if args.once:
        state = read_nm_state(bus)
        print(json.dumps(format_payload(state, 0.0, 0.0, vertical=args.vertical), ensure_ascii=False), flush=True)
        return 0

    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    running = {"active": True}

    def _stop(*_args):
        running["active"] = False

    signal.signal(signal.SIGTERM, _stop)
    signal.signal(signal.SIGINT, _stop)

    prev_iface = ""
    prev_rx = prev_tx = None
    prev_ts = None
    last_ac = None
    last_check_ts = 0.0
    inflight = {"running": False}

    while running["active"]:
        now = time.monotonic()
        state = read_nm_state(bus)
        iface = state.get("iface", "")
        ac_path = state.get("ac_path", "")

        if state.get("kind") in ("wifi", "ethernet"):
            if ac_path != last_ac or (now - last_check_ts) >= 20.0:
                last_check_ts = now
                last_ac = ac_path
                _trigger_connectivity_check(bus, inflight)
        else:
            last_ac = ""

        down_bps = up_bps = 0.0
        counters = _read_net_bytes(iface)
        if counters is not None and iface == prev_iface and prev_ts is not None:
            dt = now - prev_ts
            if dt > 0.05:
                rx, tx = counters
                if rx >= prev_rx and tx >= prev_tx:
                    down_bps = (rx - prev_rx) / dt
                    up_bps = (tx - prev_tx) / dt
        if counters is not None:
            prev_iface = iface
            prev_rx, prev_tx = counters
            prev_ts = now
        else:
            prev_iface = ""
            prev_rx = prev_tx = prev_ts = None

        payload = format_payload(state, down_bps, up_bps, vertical=args.vertical)
        sys.stdout.write(json.dumps(payload, ensure_ascii=False) + "\n")
        sys.stdout.flush()

        for _ in range(20):
            if not running["active"]:
                break
            time.sleep(0.1)
    return 0


if __name__ == "__main__":
    sys.exit(main())

