#!/usr/bin/python3
"""Ronan Shell Wi-Fi Manager Popup: networks, signal/IP details, and QR + password share."""
import concurrent.futures
import io
import os
import re
import shutil
import subprocess
import sys
import threading

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _s.sendall(b"toggle wifi-popup\n")
            if _s.recv(128).startswith(b"ok"):
                sys.exit(0)
        except OSError:
            pass
        finally:
            try:
                _s.close()
            except OSError:
                pass

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


CSS = b"""
window#ronan-wifi-popup {
  background-color: transparent;
}
window#ronan-wifi-popup .wifi-popup {
  background-color: rgba(22, 18, 14, 0.96);
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.07) 0%, transparent 18%, rgba(0, 0, 0, 0.18) 100%);
  color: #f3efe2;
  border: 1.5px solid rgba(182, 128, 100, 0.46);
  border-top: 2px solid rgba(245, 191, 86, 0.68);
  border-left: 3px solid rgba(182, 128, 100, 0.42);
  box-shadow: 0 16px 36px rgba(0, 0, 0, 0.56), inset 0 1px 0 rgba(243, 239, 226, 0.08);
  border-radius: 10px;
  padding: 14px 16px 16px 16px;
}
.wifi-title {
  color: #f5bf56;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.4px;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.72);
}
.wifi-subtitle {
  color: #c7b58a;
  font-size: 10.5px;
}
.wifi-section {
  color: #d7b56d;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 9.5px;
  font-weight: 700;
  letter-spacing: 0.7px;
}
.wifi-count-badge {
  background-color: rgba(245, 191, 86, 0.12);
  color: #f5bf56;
  border: 1px solid rgba(245, 191, 86, 0.28);
  border-radius: 5px;
  padding: 1px 7px;
  font-size: 9.5px;
  font-weight: bold;
}
.circle-btn {
  color: #d7c8a5;
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.92), rgba(43, 35, 27, 0.92));
  border: 1px solid rgba(182, 128, 100, 0.42);
  border-radius: 7px;
  min-width: 30px;
  min-height: 30px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  transition: background-color 120ms ease, color 120ms ease, border-color 120ms ease;
}
.circle-btn:hover {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.20), rgba(78, 61, 43, 0.92));
  border-color: rgba(245, 191, 86, 0.72);
  color: #f5bf56;
}
.circle-btn:disabled {
  opacity: 0.45;
}
switch.wifi-switch {
  background-image: linear-gradient(180deg, rgba(49, 40, 31, 0.96), rgba(32, 27, 22, 0.96));
  border: 1px solid rgba(182, 128, 100, 0.42);
  border-radius: 6px;
  min-width: 44px;
  min-height: 24px;
}
switch.wifi-switch:checked {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.76), rgba(182, 128, 100, 0.82));
  border-color: #f5bf56;
}
switch.wifi-switch slider {
  background-image: linear-gradient(180deg, #d7c8a5, #9d8660);
  border: 1px solid rgba(243, 239, 226, 0.38);
  border-radius: 5px;
  min-width: 18px;
  min-height: 18px;
  margin: 2px;
}
switch.wifi-switch:checked slider {
  background-image: linear-gradient(180deg, #fff1c2, #d7b56d);
}
.status-banner {
  background-color: rgba(49, 40, 31, 0.88);
  border: 1px solid rgba(182, 128, 100, 0.38);
  border-left: 2px solid rgba(215, 181, 109, 0.64);
  border-radius: 7px;
  padding: 6px 9px;
  color: #c7b58a;
  font-size: 10.5px;
  font-weight: 600;
}
.status-banner.status-ok {
  border-color: rgba(184, 187, 38, 0.40);
  color: #b8bb26;
}
.status-banner.status-err {
  border-color: rgba(251, 73, 52, 0.45);
  color: #fb4934;
}
.hero-card {
  background-image: linear-gradient(135deg, rgba(245, 191, 86, 0.08), rgba(43, 35, 27, 0.82) 52%, rgba(22, 18, 14, 0.88));
  border: 1px solid rgba(182, 128, 100, 0.48);
  border-top: 2px solid rgba(245, 191, 86, 0.52);
  border-radius: 8px;
  padding: 11px 12px;
}
.hero-card.warn {
  border-top-color: rgba(250, 189, 47, 0.72);
  border-color: rgba(250, 189, 47, 0.48);
}
.hero-ssid {
  color: #f3efe2;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 12.5px;
  font-weight: 700;
}
.hero-icon {
  color: #f5bf56;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 18px;
}
.hero-icon.warn {
  color: #fabd2f;
}
.connected-pill {
  background-color: rgba(184, 187, 38, 0.12);
  color: #d3d66a;
  border: 1px solid rgba(184, 187, 38, 0.36);
  border-radius: 5px;
  padding: 2px 7px;
  font-size: 9px;
  font-weight: bold;
}
.connected-pill.warn {
  background-color: rgba(250, 189, 47, 0.20);
  color: #fabd2f;
  border: 1px solid rgba(250, 189, 47, 0.42);
}
.warn-banner {
  color: #fabd2f;
  background-color: rgba(250, 189, 47, 0.12);
  border: 1px solid rgba(250, 189, 47, 0.28);
  border-radius: 10px;
  padding: 6px 10px;
  font-size: 11px;
  font-weight: 600;
}
.saved-pill {
  background-color: rgba(131, 165, 152, 0.16);
  color: #83a598;
  border: 1px solid rgba(131, 165, 152, 0.28);
  border-radius: 99px;
  padding: 1px 6px;
  font-size: 9.5px;
  font-weight: bold;
}
.action-pill {
  color: #d7c8a5;
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.88), rgba(43, 35, 27, 0.88));
  border: 1px solid rgba(182, 128, 100, 0.38);
  border-radius: 7px;
  padding: 4px 9px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: 600;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.action-pill:hover {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.18), rgba(78, 61, 43, 0.88));
  border-color: rgba(245, 191, 86, 0.58);
  color: #f5bf56;
}
.action-pill:checked {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.34), rgba(182, 128, 100, 0.18));
  color: #fff1c2;
  border-color: #f5bf56;
}
.action-pill.danger:hover {
  background-color: rgba(251, 73, 52, 0.22);
  border-color: rgba(251, 73, 52, 0.48);
  color: #fb4934;
}
.info-grid {
  background-color: rgba(32, 27, 22, 0.72);
  border: 1px solid rgba(182, 128, 100, 0.22);
  border-radius: 7px;
  padding: 7px 9px;
}
.info-key {
  color: #a99570;
  font-size: 9.5px;
  font-weight: 600;
}
.info-val {
  color: #f3efe2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
}
.qr-drawer {
  background-color: rgba(40, 40, 40, 0.70);
  border: 1px solid rgba(254, 128, 25, 0.24);
  border-radius: 14px;
  padding: 10px 12px;
}
.qr-frame {
  background-color: #ffffff;
  border-radius: 12px;
  padding: 8px;
}
.pass-box {
  background-color: rgba(32, 35, 36, 0.85);
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 10px;
  padding: 6px 9px;
}
.pass-val {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 600;
}
.net-row {
  background-image: linear-gradient(180deg, rgba(49, 40, 31, 0.88), rgba(32, 27, 22, 0.88));
  border: 1px solid rgba(182, 128, 100, 0.24);
  border-left: 2px solid rgba(182, 128, 100, 0.30);
  border-radius: 7px;
  padding: 7px 9px;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.net-row:hover {
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.92), rgba(43, 35, 27, 0.92));
  border-color: rgba(245, 191, 86, 0.48);
  border-left-color: #f5bf56;
}
.net-ssid {
  color: #f3efe2;
  font-family: "Cinzel", "JetBrainsMono Nerd Font", serif;
  font-size: 11.5px;
  font-weight: 700;
}
.net-meta {
  color: #c7b58a;
  font-size: 9.5px;
}
.net-sig-icon {
  color: #d7b56d;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
}
.net-connect-btn {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.18), rgba(182, 128, 100, 0.10));
  color: #f5bf56;
  border: 1px solid rgba(245, 191, 86, 0.42);
  border-radius: 6px;
  padding: 3px 9px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10px;
  font-weight: bold;
}
.net-connect-btn:hover {
  background-image: linear-gradient(180deg, #f5bf56, #b68064);
  color: #17100a;
  border-color: #f5bf56;
}
.mini-icon-btn {
  color: #c7b58a;
  background-image: linear-gradient(180deg, rgba(78, 61, 43, 0.88), rgba(43, 35, 27, 0.88));
  border: 1px solid rgba(182, 128, 100, 0.34);
  border-radius: 6px;
  min-width: 26px;
  min-height: 26px;
  padding: 0;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
}
.mini-icon-btn:hover,
.mini-icon-btn:checked {
  background-image: linear-gradient(180deg, rgba(245, 191, 86, 0.22), rgba(78, 61, 43, 0.88));
  border-color: rgba(245, 191, 86, 0.58);
  color: #f5bf56;
}
entry.wifi-entry {
  background-color: rgba(32, 35, 36, 0.90);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.30);
  border-radius: 10px;
  padding: 5px 9px;
  font-size: 11.5px;
}
entry.wifi-entry:focus {
  border-color: #fe8019;
}
scrollbar slider {
  background-color: rgba(182, 128, 100, 0.48);
  border: 1px solid rgba(245, 191, 86, 0.18);
  border-radius: 3px;
  min-width: 5px;
}

/* Final RPG specificity layer: these rules deliberately beat generic theme button styles. */
window#ronan-wifi-popup .net-row {
  background-color: rgba(49, 40, 31, 0.94);
  border: 1px solid rgba(182, 128, 100, 0.34);
  border-left: 2px solid rgba(215, 181, 109, 0.48);
  border-radius: 7px;
}
window#ronan-wifi-popup .net-row:hover {
  background-color: rgba(78, 61, 43, 0.96);
  border-color: rgba(245, 191, 86, 0.58);
}
window#ronan-wifi-popup .net-connect-btn {
  background-color: rgba(245, 191, 86, 0.14);
  background-image: none;
  color: #f5bf56;
  border: 1px solid rgba(245, 191, 86, 0.58);
  border-radius: 6px;
}
window#ronan-wifi-popup .net-connect-btn:hover {
  background-color: #f5bf56;
  background-image: none;
  color: #17100a;
  border-color: #f5bf56;
}
window#ronan-wifi-popup .action-pill,
window#ronan-wifi-popup .circle-btn,
window#ronan-wifi-popup .mini-icon-btn {
  background-color: rgba(49, 40, 31, 0.96);
  background-image: none;
  color: #d7c8a5;
  border: 1px solid rgba(182, 128, 100, 0.46);
  border-radius: 6px;
}
window#ronan-wifi-popup .action-pill:hover,
window#ronan-wifi-popup .circle-btn:hover,
window#ronan-wifi-popup .mini-icon-btn:hover,
window#ronan-wifi-popup .mini-icon-btn:checked {
  background-color: rgba(245, 191, 86, 0.18);
  background-image: none;
  color: #f5bf56;
  border-color: rgba(245, 191, 86, 0.68);
}
window#ronan-wifi-popup .action-pill:checked {
  background-color: rgba(245, 191, 86, 0.28);
  color: #fff1c2;
  border-color: #f5bf56;
}
"""


def _split_nmcli_line(line):
    """Split a terse `nmcli -t` line on unescaped colons and unescape `\\:`."""
    parts = re.split(r"(?<!\\):", line)
    return [p.replace(r"\:", ":").replace(r"\\", "\\") for p in parts]


def _signal_icon(signal_pct):
    if signal_pct >= 80:
        return "󰤨"
    if signal_pct >= 55:
        return "󰤥"
    if signal_pct >= 30:
        return "󰤢"
    if signal_pct > 0:
        return "󰤟"
    return "󰤯"


def _signal_alert_icon(signal_pct):
    """Wi-Fi signal icon with exclamation badge for no-internet / portal state."""
    if signal_pct >= 80:
        return "󰤩"
    if signal_pct >= 55:
        return "󰤦"
    if signal_pct >= 30:
        return "󰤣"
    if signal_pct > 0:
        return "󰤠"
    return "󰤫"


def _probe_connectivity():
    """Return normalized NetworkManager connectivity state ('full', 'limited', 'portal', 'none', 'unknown')."""
    raw = ronan_common.run_output("nmcli", "networking", "connectivity", "check", timeout=2.5)
    if not raw:
        raw = ronan_common.run_output("nmcli", "networking", "connectivity", timeout=2.0)
    val = (raw or "unknown").strip().lower()
    return val if val in ("full", "limited", "portal", "none", "unknown") else "unknown"


def _freq_band(freq_str):
    m = re.search(r"(\d+)", freq_str or "")
    if not m:
        return ""
    mhz = int(m.group(1))
    if mhz >= 5925:
        return "6 GHz"
    if mhz >= 4900:
        return "5 GHz"
    if mhz >= 2400:
        return "2.4 GHz"
    return f"{mhz} MHz"


def _escape_wifi_qr(val):
    for ch in ("\\", ";", ",", ":", '"'):
        val = val.replace(ch, "\\" + ch)
    return val


def _qr_auth_type(security_str):
    s = (security_str or "").upper()
    if not s or s == "--":
        return "nopass"
    if "WEP" in s:
        return "WEP"
    return "WPA"


def build_wifi_qr_pixbuf(ssid, security, password, target_size=152):
    """Generate a crisp QR GdkPixbuf in-memory using qrencode or Python qrcode."""
    auth_type = _qr_auth_type(security)
    s_esc = _escape_wifi_qr(ssid or "")
    p_esc = _escape_wifi_qr(password or "")
    if auth_type == "nopass" or not password:
        payload = f"WIFI:T:nopass;S:{s_esc};;"
    else:
        payload = f"WIFI:T:{auth_type};S:{s_esc};P:{p_esc};;"

    png_bytes = None
    if shutil.which("qrencode"):
        try:
            res = subprocess.run(
                ["qrencode", "-t", "PNG", "-s", "6", "-m", "1", "-o", "-", payload],
                capture_output=True,
                timeout=3.0,
            )
            if res.returncode == 0 and res.stdout:
                png_bytes = res.stdout
        except (OSError, subprocess.SubprocessError):
            png_bytes = None

    if png_bytes is None:
        try:
            import qrcode

            qr = qrcode.QRCode(border=1, box_size=6)
            qr.add_data(payload)
            qr.make(fit=True)
            img = qr.make_image(fill_color="black", back_color="white")
            buf = io.BytesIO()
            img.save(buf, format="PNG")
            png_bytes = buf.getvalue()
        except Exception:
            png_bytes = None

    if not png_bytes:
        return None

    try:
        loader = GdkPixbuf.PixbufLoader.new_with_type("png")
        loader.write(png_bytes)
        loader.close()
        pix = loader.get_pixbuf()
        if pix is not None and (pix.get_width() != target_size or pix.get_height() != target_size):
            pix = pix.scale_simple(target_size, target_size, GdkPixbuf.InterpType.NEAREST)
        return pix
    except GLib.Error:
        return None


def probe_wifi_state(rescan=False):
    """Gather Wi-Fi radio, interface IP details, active password, and nearby networks."""
    wifi_radio = ronan_common.run_output("nmcli", "radio", "wifi", timeout=2.0).strip().lower()
    wifi_on = wifi_radio == "enabled"

    dev_out = ronan_common.run_output(
        "nmcli", "-t", "-f", "DEVICE,TYPE,STATE,CONNECTION", "dev", "status", timeout=2.0
    )
    wifi_iface = ""
    active_conn = ""
    dev_state = ""
    for line in dev_out.splitlines():
        parts = _split_nmcli_line(line)
        if len(parts) >= 4 and parts[1] == "wifi":
            wifi_iface, _, dev_state, active_conn = parts[0], parts[1], parts[2], parts[3]
            break

    saved_ssids = set()
    con_out = ronan_common.run_output(
        "nmcli", "-t", "-f", "NAME,TYPE", "connection", "show", timeout=2.0
    )
    for line in con_out.splitlines():
        parts = _split_nmcli_line(line)
        if len(parts) >= 2 and parts[1] == "802-11-wireless" and parts[0]:
            saved_ssids.add(parts[0])

    networks = []
    if wifi_on:
        rescan_flag = "yes" if rescan else "no"
        scan_out = ronan_common.run_output(
            "nmcli",
            "-t",
            "-f",
            "IN-USE,SSID,SIGNAL,SECURITY,FREQ,RATE,BSSID",
            "dev",
            "wifi",
            "list",
            "--rescan",
            rescan_flag,
            timeout=12.0 if rescan else 3.0,
        )
        by_ssid = {}
        for line in scan_out.splitlines():
            parts = _split_nmcli_line(line)
            if len(parts) < 7:
                continue
            in_use = parts[0].strip() == "*"
            ssid = parts[1].strip()
            if not ssid:
                continue
            try:
                signal_pct = int(parts[2].strip() or 0)
            except ValueError:
                signal_pct = 0
            security = parts[3].strip() or "--"
            freq = parts[4].strip()
            rate = parts[5].strip()
            bssid = parts[6].strip()
            entry = {
                "in_use": in_use,
                "ssid": ssid,
                "signal": signal_pct,
                "security": security,
                "freq": freq,
                "band": _freq_band(freq),
                "rate": rate,
                "bssid": bssid,
                "saved": ssid in saved_ssids,
            }
            existing = by_ssid.get(ssid)
            if existing is None or (entry["in_use"] and not existing["in_use"]) or (
                not existing["in_use"] and entry["signal"] > existing["signal"]
            ):
                by_ssid[ssid] = entry

        networks = sorted(
            by_ssid.values(),
            key=lambda n: (not n["in_use"], -n["signal"], n["ssid"].lower()),
        )

    details = {}
    connectivity = "unknown"
    if wifi_on and wifi_iface and dev_state.startswith("connected"):
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_dev = pool.submit(
                ronan_common.run_output,
                "nmcli",
                "-t",
                "-f",
                "IP4.ADDRESS,IP4.GATEWAY,IP4.DNS,GENERAL.DEVICE,GENERAL.HWADDR,GENERAL.CONNECTION",
                "dev",
                "show",
                wifi_iface,
                timeout=2.0,
            )
            f_pwd = pool.submit(
                ronan_common.run_output,
                "nmcli",
                "dev",
                "wifi",
                "show-password",
                timeout=2.0,
            )
            f_conn = pool.submit(_probe_connectivity)
            dev_info_raw = f_dev.result()
            pwd_raw = f_pwd.result()
            connectivity = f_conn.result()

        dns_list = []
        for line in dev_info_raw.splitlines():
            parts = _split_nmcli_line(line)
            if len(parts) < 2:
                continue
            k, v = parts[0].strip(), ":".join(parts[1:]).strip()
            if k.startswith("IP4.ADDRESS") and v and "ipv4" not in details:
                details["ipv4"] = v
            elif k.startswith("IP4.GATEWAY") and v:
                details["gateway"] = v
            elif k.startswith("IP4.DNS") and v:
                dns_list.append(v)
            elif k == "GENERAL.DEVICE" and v:
                details["device"] = v
            elif k == "GENERAL.HWADDR" and v:
                details["mac"] = v
            elif k == "GENERAL.CONNECTION" and v:
                details["connection"] = v
        if dns_list:
            details["dns"] = ", ".join(dns_list)

        for line in pwd_raw.splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                kl = k.strip().lower()
                if kl == "password":
                    details["password"] = v.strip()
                elif kl == "security" and not details.get("pwd_security"):
                    details["pwd_security"] = v.strip()
                elif kl == "ssid" and not details.get("pwd_ssid"):
                    details["pwd_ssid"] = v.strip()

    return {
        "wifi_on": wifi_on,
        "iface": wifi_iface,
        "dev_state": dev_state,
        "active_conn": active_conn,
        "networks": networks,
        "details": details,
        "connectivity": connectivity,
    }


_LAST_WIFI_STATE = None


class WifiPopup(Gtk.Window):
    def __init__(self, on_close, auto_refresh=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._alive = True
        self._updating = False
        self._busy = False
        self._auto_rescanned = False
        self._show_password = False
        self._qr_open = False
        self._details_open = True
        self._expanded_info_ssids = set()
        self._prompt_ssid = None
        self._status_timer = None
        self._state = (
            dict(_LAST_WIFI_STATE)
            if isinstance(_LAST_WIFI_STATE, dict)
            else {
                "wifi_on": True,
                "iface": "",
                "dev_state": "",
                "active_conn": "",
                "networks": [],
                "details": {},
            }
        )

        self.set_name("ronan-wifi-popup")
        self.set_title("Ronan Shell Wi-Fi Networks")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-wifi-popup")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.RIGHT, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.RIGHT, 10)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.ON_DEMAND)

        self.connect("key-press-event", self._on_key_press)
        self.connect("destroy", self._on_destroy)

        self._build_ui()
        if _LAST_WIFI_STATE is not None:
            self._render_state()
        if auto_refresh:
            GLib.idle_add(self._refresh_async, False)

    def on_open(self):
        self._auto_rescanned = False
        self._prompt_ssid = None
        self._set_status("")
        GLib.idle_add(self._refresh_async, False)

    def on_close_hide(self):
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None
        self._prompt_ssid = None

    def _on_destroy(self, *_args):
        self._alive = False
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None

    def _on_key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            if self._prompt_ssid is not None:
                self._prompt_ssid = None
                self._render_state()
                return True
            self._on_close()
            return True
        return False

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        root.set_size_request(404, -1)
        root.get_style_context().add_class("wifi-popup")

        # 1. Header bar
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        title_lbl = Gtk.Label(label="󰤨  Wi-Fi Networks", xalign=0)
        title_lbl.get_style_context().add_class("wifi-title")
        self.sub_lbl = Gtk.Label(label="Loading networks...", xalign=0)
        self.sub_lbl.get_style_context().add_class("wifi-subtitle")
        self.sub_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        title_box.pack_start(title_lbl, False, False, 0)
        title_box.pack_start(self.sub_lbl, False, False, 0)
        hdr.pack_start(title_box, True, True, 0)

        self.radio_switch = Gtk.Switch()
        self.radio_switch.get_style_context().add_class("wifi-switch")
        self.radio_switch.set_valign(Gtk.Align.CENTER)
        self.radio_switch.set_tooltip_text("Toggle Wi-Fi Radio")
        self.radio_switch.connect("notify::active", self._on_radio_toggled)
        hdr.pack_start(self.radio_switch, False, False, 2)

        self.rescan_btn = Gtk.Button(label="󰑐")
        self.rescan_btn.get_style_context().add_class("circle-btn")
        self.rescan_btn.set_tooltip_text("Rescan nearby Wi-Fi networks")
        self.rescan_btn.connect("clicked", lambda *_: self._refresh_async(True))
        hdr.pack_start(self.rescan_btn, False, False, 0)

        close_btn = Gtk.Button(label="✕")
        close_btn.get_style_context().add_class("circle-btn")
        close_btn.set_tooltip_text("Close")
        close_btn.connect("clicked", lambda *_: self._on_close())
        hdr.pack_start(close_btn, False, False, 0)
        root.pack_start(hdr, False, False, 0)

        # 2. Feedback / status banner
        self.status_lbl = Gtk.Label(label="", xalign=0)
        self.status_lbl.get_style_context().add_class("status-banner")
        self.status_lbl.set_line_wrap(True)
        self.status_lbl.set_no_show_all(True)
        root.pack_start(self.status_lbl, False, False, 0)

        # 3. Connected Wi-Fi hero card slot
        self.hero_slot = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        root.pack_start(self.hero_slot, False, False, 0)

        # 4. Available Networks section header
        sec_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        sec_lbl = Gtk.Label(label="AVAILABLE NETWORKS", xalign=0)
        sec_lbl.get_style_context().add_class("wifi-section")
        self.net_count_lbl = Gtk.Label(label="0")
        self.net_count_lbl.get_style_context().add_class("wifi-count-badge")
        sec_row.pack_start(sec_lbl, False, False, 0)
        sec_row.pack_start(self.net_count_lbl, False, False, 0)
        root.pack_start(sec_row, False, False, 0)

        # 5. Scrollable networks list
        self.scroll = Gtk.ScrolledWindow()
        self.scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.scroll.set_min_content_height(150)
        self.scroll.set_max_content_height(300)
        self.scroll.set_propagate_natural_height(True)

        self.net_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        self.scroll.add(self.net_list_box)
        root.pack_start(self.scroll, True, True, 0)

        self.anim_widget = ronan_common.setup_popup_anim(root)
        self.add(self.anim_widget)

    def _set_status(self, text, kind="info", auto_clear_ms=0):
        if self._status_timer is not None:
            GLib.source_remove(self._status_timer)
            self._status_timer = None
        ctx = self.status_lbl.get_style_context()
        ctx.remove_class("status-ok")
        ctx.remove_class("status-err")
        if kind == "ok":
            ctx.add_class("status-ok")
        elif kind == "err":
            ctx.add_class("status-err")
        if text:
            self.status_lbl.set_text(text)
            self.status_lbl.show()
            if auto_clear_ms > 0:
                self._status_timer = GLib.timeout_add(auto_clear_ms, self._clear_status)
        else:
            self.status_lbl.hide()

    def _clear_status(self):
        self._status_timer = None
        if self._alive:
            self.status_lbl.hide()
        return False

    def _refresh_async(self, rescan=False):
        if not self._alive or self._busy:
            return False
        self._busy = True
        self.rescan_btn.set_sensitive(False)
        if rescan:
            self._set_status("Scanning nearby Wi-Fi networks...")

        def worker():
            st = probe_wifi_state(rescan=rescan)
            GLib.idle_add(self._on_state_loaded, st, rescan)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _on_state_loaded(self, st, was_rescan):
        global _LAST_WIFI_STATE
        _LAST_WIFI_STATE = st
        if not self._alive:
            return False
        self._busy = False
        self.rescan_btn.set_sensitive(True)
        self._state = st
        if was_rescan:
            self._set_status("Network list updated", kind="ok", auto_clear_ms=2200)
        self._render_state()
        if (
            not was_rescan
            and not self._auto_rescanned
            and st.get("wifi_on")
            and not any(not n.get("in_use") for n in st.get("networks", []))
        ):
            self._auto_rescanned = True
            GLib.idle_add(self._refresh_async, True)
        return False

    def _render_state(self):
        st = self._state
        wifi_on = st.get("wifi_on", False)
        iface = st.get("iface", "")
        nets = st.get("networks", [])
        details = st.get("details", {})

        self._updating = True
        try:
            self.radio_switch.set_active(wifi_on)
        finally:
            self._updating = False

        active_net = next((n for n in nets if n.get("in_use")), None)
        connectivity = st.get("connectivity", "unknown")
        if not wifi_on:
            self.sub_lbl.set_text("Wi-Fi radio is off")
        elif active_net:
            band = active_net.get("band") or ""
            sig = active_net.get("signal", 0)
            parts = [p for p in (iface, f"{sig}%", band) if p]
            if connectivity in ("limited", "none"):
                self.sub_lbl.set_text("Terhubung, tidak ada koneksi internet · " + " · ".join(parts))
            elif connectivity == "portal":
                self.sub_lbl.set_text("Terhubung, perlu login jaringan · " + " · ".join(parts))
            else:
                self.sub_lbl.set_text("Connected · " + " · ".join(parts))
        elif iface:
            self.sub_lbl.set_text(f"{iface} · Disconnected")
        else:
            self.sub_lbl.set_text("No Wi-Fi adapter detected")

        # Rebuild Hero Card
        for c in self.hero_slot.get_children():
            self.hero_slot.remove(c)

        if wifi_on and active_net is not None:
            self.hero_slot.pack_start(
                self._build_hero_card(active_net, details, iface, connectivity),
                False,
                False,
                0,
            )
            self.hero_slot.show_all()
        else:
            self.hero_slot.hide()

        # Rebuild Available Networks
        for c in self.net_list_box.get_children():
            self.net_list_box.remove(c)

        other_nets = [n for n in nets if not n.get("in_use")]
        self.net_count_lbl.set_text(str(len(other_nets)))

        if not wifi_on:
            msg = Gtk.Label(label="Turn on Wi-Fi above to scan nearby networks", xalign=0.5)
            msg.get_style_context().add_class("wifi-subtitle")
            msg.set_margin_top(26)
            msg.set_margin_bottom(26)
            self.net_list_box.pack_start(msg, False, False, 0)
        elif not other_nets:
            msg = Gtk.Label(label="No other Wi-Fi networks found\nClick ↻ to rescan", xalign=0.5)
            msg.set_justify(Gtk.Justification.CENTER)
            msg.get_style_context().add_class("wifi-subtitle")
            msg.set_margin_top(22)
            msg.set_margin_bottom(22)
            self.net_list_box.pack_start(msg, False, False, 0)
        else:
            for net in other_nets:
                self.net_list_box.pack_start(self._build_network_row(net), False, False, 0)

        self.net_list_box.show_all()

    def _build_hero_card(self, net, details, iface, connectivity="full"):
        is_no_net = connectivity in ("limited", "none")
        is_portal = connectivity == "portal"
        warn = is_no_net or is_portal

        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
        card.get_style_context().add_class("hero-card")
        if warn:
            card.get_style_context().add_class("warn")

        # Top line: icon + SSID + status pill
        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ico_char = _signal_alert_icon(net["signal"]) if warn else _signal_icon(net["signal"])
        ico = Gtk.Label(label=ico_char)
        ico.get_style_context().add_class("hero-icon")
        if warn:
            ico.get_style_context().add_class("warn")
        top.pack_start(ico, False, False, 0)

        ssid_lbl = Gtk.Label(label=net["ssid"], xalign=0)
        ssid_lbl.get_style_context().add_class("hero-ssid")
        ssid_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        top.pack_start(ssid_lbl, True, True, 0)

        pill_text = "Tanpa Internet" if is_no_net else ("Perlu Login" if is_portal else "Connected")
        conn_pill = Gtk.Label(label=pill_text)
        conn_pill.get_style_context().add_class("connected-pill")
        if warn:
            conn_pill.get_style_context().add_class("warn")
        conn_pill.set_valign(Gtk.Align.CENTER)
        top.pack_start(conn_pill, False, False, 0)
        card.pack_start(top, False, False, 0)

        if warn:
            banner_msg = (
                "󰀪  Terhubung, tetapi tidak ada koneksi internet"
                if is_no_net
                else "󰀪  Terhubung, perlu login jaringan (Captive Portal)"
            )
            banner = Gtk.Label(label=banner_msg, xalign=0)
            banner.get_style_context().add_class("warn-banner")
            banner.set_line_wrap(True)
            card.pack_start(banner, False, False, 0)

        # Action pills row
        actions = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)

        qr_btn = Gtk.ToggleButton(label="󰐲 QR & Password")
        qr_btn.get_style_context().add_class("action-pill")
        qr_btn.set_active(self._qr_open)
        qr_btn.connect("toggled", self._on_toggle_qr)
        actions.pack_start(qr_btn, False, False, 0)

        info_btn = Gtk.ToggleButton(label="󰋼 Info")
        info_btn.get_style_context().add_class("action-pill")
        info_btn.set_active(self._details_open)
        info_btn.connect("toggled", self._on_toggle_hero_details)
        actions.pack_start(info_btn, False, False, 0)

        disc_btn = Gtk.Button(label="󰖪 Disconnect")
        disc_btn.get_style_context().add_class("action-pill")
        disc_btn.get_style_context().add_class("danger")
        disc_btn.connect("clicked", lambda *_: self._disconnect_iface(iface))
        actions.pack_end(disc_btn, False, False, 0)

        forget_btn = Gtk.Button(label="󰆴 Forget")
        forget_btn.set_tooltip_text("Lupakan jaringan ini (hapus profil Wi-Fi)")
        forget_btn.get_style_context().add_class("action-pill")
        forget_btn.get_style_context().add_class("danger")
        forget_btn.connect("clicked", lambda *_, s=net["ssid"]: self._forget_network(s))
        actions.pack_end(forget_btn, False, False, 0)
        card.pack_start(actions, False, False, 0)

        # Expandable Network Info Grid
        if self._details_open:
            grid = Gtk.Grid()
            grid.set_column_spacing(12)
            grid.set_row_spacing(4)
            grid.get_style_context().add_class("info-grid")

            rows = [
                ("IPv4", details.get("ipv4") or "Acquiring..."),
                ("Gateway", details.get("gateway") or "--"),
                ("DNS", details.get("dns") or "--"),
                ("Signal", f"{net['signal']}% ({net['band'] or net['freq']})"),
                ("Link Speed", net.get("rate") or "--"),
                ("Security", net.get("security") or "--"),
                ("Interface", f"{details.get('device') or iface or '--'} ({details.get('mac') or '--'})"),
            ]
            for idx, (k, v) in enumerate(rows):
                kl = Gtk.Label(label=k, xalign=0)
                kl.get_style_context().add_class("info-key")
                vl = Gtk.Label(label=v, xalign=1)
                vl.get_style_context().add_class("info-val")
                vl.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
                vl.set_hexpand(True)
                vl.set_selectable(True)
                grid.attach(kl, 0, idx, 1, 1)
                grid.attach(vl, 1, idx, 1, 1)
            card.pack_start(grid, False, False, 0)

        # Expandable QR Code & Password Drawer
        if self._qr_open:
            drawer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
            drawer.get_style_context().add_class("qr-drawer")

            pwd = details.get("password", "")
            sec = details.get("pwd_security") or net.get("security") or ""
            pix = build_wifi_qr_pixbuf(net["ssid"], sec, pwd, target_size=152)
            if pix is not None:
                qr_wrap = Gtk.Box()
                qr_wrap.set_halign(Gtk.Align.CENTER)
                qr_wrap.get_style_context().add_class("qr-frame")
                qr_wrap.pack_start(Gtk.Image.new_from_pixbuf(pix), False, False, 0)
                drawer.pack_start(qr_wrap, False, False, 0)
                hint = Gtk.Label(label=f"Scan to join {net['ssid']}", xalign=0.5)
                hint.get_style_context().add_class("wifi-subtitle")
                drawer.pack_start(hint, False, False, 0)
            else:
                err = Gtk.Label(label="QR generator unavailable", xalign=0.5)
                err.get_style_context().add_class("wifi-subtitle")
                drawer.pack_start(err, False, False, 0)

            pass_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            pass_row.get_style_context().add_class("pass-box")
            p_key = Gtk.Label(label="Password:", xalign=0)
            p_key.get_style_context().add_class("info-key")
            pass_row.pack_start(p_key, False, False, 0)

            if pwd:
                masked = "•" * max(8, min(14, len(pwd)))
                p_val = Gtk.Label(label=pwd if self._show_password else masked, xalign=0)
                p_val.set_selectable(self._show_password)
            else:
                auth_t = _qr_auth_type(sec)
                p_val = Gtk.Label(
                    label="Open network (no password)" if auth_t == "nopass" else "Unavailable",
                    xalign=0,
                )
            p_val.get_style_context().add_class("pass-val")
            p_val.set_ellipsize(Pango.EllipsizeMode.END)
            pass_row.pack_start(p_val, True, True, 0)

            if pwd:
                eye_btn = Gtk.ToggleButton(label="󰈉" if self._show_password else "󰈈")
                eye_btn.get_style_context().add_class("mini-icon-btn")
                eye_btn.set_active(self._show_password)
                eye_btn.set_tooltip_text("Hide password" if self._show_password else "Show password")
                eye_btn.connect("toggled", self._on_toggle_show_password)
                pass_row.pack_start(eye_btn, False, False, 0)

                copy_btn = Gtk.Button(label="󰆏")
                copy_btn.get_style_context().add_class("mini-icon-btn")
                copy_btn.set_tooltip_text("Copy password")
                copy_btn.connect("clicked", lambda *_: self._copy_password(pwd))
                pass_row.pack_start(copy_btn, False, False, 0)

            drawer.pack_start(pass_row, False, False, 0)
            card.pack_start(drawer, False, False, 0)

        return card

    def _build_network_row(self, net):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.get_style_context().add_class("net-row")

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        sig_ico = Gtk.Label(label=_signal_icon(net["signal"]))
        sig_ico.get_style_context().add_class("net-sig-icon")
        top.pack_start(sig_ico, False, False, 0)

        meta_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=1)
        ssid_line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=5)
        ssid_lbl = Gtk.Label(label=net["ssid"], xalign=0)
        ssid_lbl.get_style_context().add_class("net-ssid")
        ssid_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        ssid_line.pack_start(ssid_lbl, False, True, 0)

        if net["security"] and net["security"] != "--":
            lock_lbl = Gtk.Label(label="󰌾")
            lock_lbl.get_style_context().add_class("wifi-subtitle")
            ssid_line.pack_start(lock_lbl, False, False, 0)
        if net.get("saved"):
            saved_lbl = Gtk.Label(label="Saved")
            saved_lbl.get_style_context().add_class("saved-pill")
            ssid_line.pack_start(saved_lbl, False, False, 0)

        meta_col.pack_start(ssid_line, False, False, 0)

        sub_parts = [f"{net['signal']}%"]
        if net.get("band"):
            sub_parts.append(net["band"])
        if net.get("rate"):
            sub_parts.append(net["rate"])
        meta_lbl = Gtk.Label(label=" · ".join(sub_parts), xalign=0)
        meta_lbl.get_style_context().add_class("net-meta")
        meta_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        meta_col.pack_start(meta_lbl, False, False, 0)
        top.pack_start(meta_col, True, True, 0)

        info_btn = Gtk.ToggleButton(label="󰋼")
        info_btn.get_style_context().add_class("mini-icon-btn")
        info_btn.set_valign(Gtk.Align.CENTER)
        info_btn.set_active(net["ssid"] in self._expanded_info_ssids)
        info_btn.set_tooltip_text("Network details")
        info_btn.connect("toggled", self._on_toggle_net_info, net["ssid"])
        top.pack_start(info_btn, False, False, 0)

        if net.get("saved"):
            fgt_btn = Gtk.Button(label="󰆴")
            fgt_btn.get_style_context().add_class("mini-icon-btn")
            fgt_btn.set_valign(Gtk.Align.CENTER)
            fgt_btn.set_tooltip_text("Lupakan jaringan (Forget)")
            fgt_btn.connect("clicked", lambda *_, s=net["ssid"]: self._forget_network(s))
            top.pack_start(fgt_btn, False, False, 0)

        conn_btn = Gtk.Button(label="Connect")
        conn_btn.get_style_context().add_class("net-connect-btn")
        conn_btn.set_valign(Gtk.Align.CENTER)
        conn_btn.connect("clicked", lambda *_: self._on_connect_clicked(net))
        top.pack_start(conn_btn, False, False, 0)

        outer.pack_start(top, False, False, 0)

        # Inline details strip for this network
        if net["ssid"] in self._expanded_info_ssids:
            grid = Gtk.Grid()
            grid.set_column_spacing(10)
            grid.set_row_spacing(3)
            grid.get_style_context().add_class("info-grid")
            rows = [
                ("Signal", f"{net['signal']}%"),
                ("Frequency", f"{net.get('freq') or '--'} ({net.get('band') or '--'})"),
                ("Max Rate", net.get("rate") or "--"),
                ("Security", net.get("security") or "Open"),
                ("BSSID", net.get("bssid") or "--"),
                ("Profile", "Saved" if net.get("saved") else "Not saved"),
            ]
            for idx, (k, v) in enumerate(rows):
                kl = Gtk.Label(label=k, xalign=0)
                kl.get_style_context().add_class("info-key")
                vl = Gtk.Label(label=v, xalign=1)
                vl.get_style_context().add_class("info-val")
                vl.set_hexpand(True)
                grid.attach(kl, 0, idx, 1, 1)
                grid.attach(vl, 1, idx, 1, 1)
            outer.pack_start(grid, False, False, 0)

        # Inline password prompt if selected
        if self._prompt_ssid == net["ssid"]:
            pw_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            entry = Gtk.Entry()
            entry.get_style_context().add_class("wifi-entry")
            entry.set_placeholder_text(f"Password for {net['ssid']}")
            entry.set_visibility(False)
            entry.set_activates_default(True)

            vis_btn = Gtk.ToggleButton(label="󰈈")
            vis_btn.get_style_context().add_class("mini-icon-btn")
            vis_btn.set_tooltip_text("Show/Hide")
            vis_btn.connect(
                "toggled",
                lambda b: (
                    entry.set_visibility(b.get_active()),
                    b.set_label("󰈉" if b.get_active() else "󰈈"),
                ),
            )

            go_btn = Gtk.Button(label="Join")
            go_btn.get_style_context().add_class("net-connect-btn")
            go_btn.connect("clicked", lambda *_: self._submit_password(net["ssid"], entry.get_text()))
            entry.connect("activate", lambda *_: self._submit_password(net["ssid"], entry.get_text()))

            pw_box.pack_start(entry, True, True, 0)
            pw_box.pack_start(vis_btn, False, False, 0)
            pw_box.pack_start(go_btn, False, False, 0)
            outer.pack_start(pw_box, False, False, 0)
            GLib.idle_add(entry.grab_focus)

        return outer

    def _on_toggle_qr(self, btn):
        self._qr_open = btn.get_active()
        if not self._qr_open:
            self._show_password = False
        self._render_state()

    def _on_toggle_hero_details(self, btn):
        self._details_open = btn.get_active()
        self._render_state()

    def _on_toggle_show_password(self, btn):
        self._show_password = btn.get_active()
        self._render_state()

    def _on_toggle_net_info(self, btn, ssid):
        if btn.get_active():
            self._expanded_info_ssids.add(ssid)
        else:
            self._expanded_info_ssids.discard(ssid)
        self._render_state()

    def _copy_password(self, pwd):
        if not pwd:
            return
        if shutil.which("wl-copy"):
            try:
                subprocess.run(["wl-copy"], input=pwd.encode("utf-8"), check=True, timeout=2.0)
                self._set_status("Password copied to clipboard", kind="ok", auto_clear_ms=2200)
                return
            except (OSError, subprocess.SubprocessError):
                pass
        cb = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
        cb.set_text(pwd, -1)
        cb.store()
        self._set_status("Password copied to clipboard", kind="ok", auto_clear_ms=2200)

    def _on_radio_toggled(self, switch, _pspec):
        if self._updating:
            return
        on = switch.get_active()
        self._set_status("Turning Wi-Fi " + ("on..." if on else "off..."))

        def worker():
            subprocess.run(["nmcli", "radio", "wifi", "on" if on else "off"], capture_output=True, timeout=5.0)
            st = probe_wifi_state(rescan=False)
            GLib.idle_add(self._after_action, st, "Wi-Fi " + ("enabled" if on else "disabled"), True)

        threading.Thread(target=worker, daemon=True).start()

    def _disconnect_iface(self, iface):
        if not iface:
            return
        self._set_status("Disconnecting...")

        def worker():
            res = subprocess.run(["nmcli", "dev", "disconnect", iface], text=True, capture_output=True, timeout=6.0)
            st = probe_wifi_state(rescan=False)
            ok = res.returncode == 0
            msg = "Disconnected" if ok else (res.stderr.strip() or "Failed to disconnect")
            GLib.idle_add(self._after_action, st, msg, ok)

        threading.Thread(target=worker, daemon=True).start()

    def _forget_network(self, ssid):
        if not ssid:
            return
        self._set_status(f"Forgetting {ssid}...")

        def worker():
            res = subprocess.run(["nmcli", "connection", "delete", "id", ssid], text=True, capture_output=True, timeout=8.0)
            ok = res.returncode == 0
            if not ok:
                ls = subprocess.run(
                    ["nmcli", "-t", "-f", "UUID,NAME,TYPE", "connection", "show"],
                    text=True,
                    capture_output=True,
                    timeout=5.0,
                )
                for line in (ls.stdout or "").splitlines():
                    parts = line.split(":")
                    if len(parts) >= 3 and "wireless" in parts[2] and parts[1] == ssid:
                        r2 = subprocess.run(["nmcli", "connection", "delete", "uuid", parts[0]], text=True, capture_output=True, timeout=6.0)
                        if r2.returncode == 0:
                            ok = True
            st = probe_wifi_state(rescan=False)
            msg = f"Lupakan jaringan: {ssid}" if ok else (res.stderr.strip() or f"Gagal melupakan {ssid}")
            GLib.idle_add(self._after_action, st, msg, ok)

        threading.Thread(target=worker, daemon=True).start()

    def _on_connect_clicked(self, net):
        ssid = net["ssid"]
        is_open = not net["security"] or net["security"] == "--"
        if net.get("saved") or is_open:
            self._prompt_ssid = None
            self._connect_to(ssid, password=None, saved=net.get("saved", False))
        else:
            self._prompt_ssid = None if self._prompt_ssid == ssid else ssid
            self._render_state()

    def _submit_password(self, ssid, password):
        if not password:
            self._set_status("Please enter a password", kind="err", auto_clear_ms=2500)
            return
        self._prompt_ssid = None
        self._connect_to(ssid, password=password, saved=False)

    def _connect_to(self, ssid, password=None, saved=False):
        self._set_status(f"Connecting to {ssid}...")

        def worker():
            if saved and password is None:
                cmd = ["nmcli", "connection", "up", ssid]
            elif password is not None:
                cmd = ["nmcli", "dev", "wifi", "connect", ssid, "password", password]
            else:
                cmd = ["nmcli", "dev", "wifi", "connect", ssid]
            res = subprocess.run(cmd, text=True, capture_output=True, timeout=20.0)
            st = probe_wifi_state(rescan=False)
            ok = res.returncode == 0
            msg = f"Connected to {ssid}" if ok else (res.stderr.strip() or f"Failed to connect to {ssid}")
            GLib.idle_add(self._after_action, st, msg, ok)

        threading.Thread(target=worker, daemon=True).start()

    def _after_action(self, st, msg, ok):
        global _LAST_WIFI_STATE
        _LAST_WIFI_STATE = st
        if not self._alive:
            return False
        self._state = st
        self._set_status(msg, kind="ok" if ok else "err", auto_clear_ms=2800 if ok else 4500)
        self._render_state()
        return False


def main():
    lock = ronan_common.acquire_popup_lock("wifi-popup")
    if lock is None:
        return 0

    ronan_common.load_themed_css(CSS)

    closed = {"done": False}
    windows = {}

    def destroy_all():
        for win in windows.values():
            try:
                win.destroy()
            except Exception:
                pass
        if Gtk.main_level() > 0:
            Gtk.main_quit()

    def close_all():
        if closed["done"]:
            return
        closed["done"] = True
        if "popup" in windows:
            ronan_common.animate_popup_close(
                windows["popup"], windows["popup"].anim_widget, destroy_all, 110
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    backdrop = ronan_common.make_dismiss_backdrop(close_all)
    popup = WifiPopup(close_all)
    windows["backdrop"] = backdrop
    windows["popup"] = popup
    popup.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(popup, popup.anim_widget, 130)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
