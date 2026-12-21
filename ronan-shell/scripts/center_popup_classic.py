#!/usr/bin/python3
"""Ronan Shell Center Popup: < > carousel for Calendar, Weather, Media+Lyrics, Wallpapers."""
import argparse
import calendar
import datetime
import hashlib
import json
import os
import re
import shutil
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

if __name__ == "__main__" and "--standalone" not in sys.argv:
    import socket as _sock

    _page = ""
    for _i, _a in enumerate(sys.argv[1:]):
        if _a == "--page" and _i + 2 < len(sys.argv):
            _page = sys.argv[_i + 2].strip()
        elif _a.startswith("--page="):
            _page = _a.split("=", 1)[1].strip()
    _rt = os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")
    _sp = os.path.join(_rt, "ronan-shell", "popups.sock")
    if os.path.exists(_sp):
        _s = _sock.socket(_sock.AF_UNIX, _sock.SOCK_STREAM)
        try:
            _s.settimeout(0.8)
            _s.connect(_sp)
            _cmd = f"toggle center:{_page}\n" if _page else "toggle center\n"
            _s.sendall(_cmd.encode("utf-8"))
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
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell, Pango

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common


CSS = b"""
window#ronan-center {
  background-color: transparent;
}
.center-popup {
  background-color: rgba(32, 35, 36, 0.80);
  color: #ebdbb2;
  border: 1px solid rgba(254, 128, 25, 0.30);
  box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.12);
  border-radius: 18px;
  padding: 16px 18px;
}
.nav-arrow {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.72);
  border: 1px solid rgba(235, 219, 178, 0.14);
  border-radius: 10px;
  padding: 4px 11px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 15px;
  font-weight: bold;
  transition: background-color 150ms ease, border-color 150ms ease;
}
.nav-arrow:hover {
  background-color: rgba(254, 128, 25, 0.24);
  border-color: rgba(254, 128, 25, 0.45);
  color: #fabd2f;
}
.nav-pill {
  color: #bdae93;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 9px;
  padding: 4px 9px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: 600;
  transition: background-color 150ms ease, color 150ms ease;
}
.nav-pill:hover {
  background-color: rgba(235, 219, 178, 0.10);
  color: #ebdbb2;
}
.nav-pill.active {
  background-color: rgba(254, 128, 25, 0.22);
  border-color: rgba(254, 128, 25, 0.42);
  color: #fe8019;
}
.center-title {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 16px;
  font-weight: bold;
}
.center-time {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 14px;
  font-weight: bold;
}
.center-card {
  background-color: rgba(60, 56, 54, 0.60);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 14px;
  padding: 12px;
}
.center-subtitle {
  color: #bdae93;
  font-size: 12px;
}
.weather-icon {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 38px;
}
.weather-temp {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 30px;
  font-weight: bold;
}
.stat-label {
  color: #bdae93;
  font-size: 10.5px;
}
.stat-value {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  font-weight: bold;
}
calendar {
  background-color: rgba(60, 56, 54, 0.60);
  color: #ebdbb2;
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 14px;
  padding: 6px 8px;
}
.cal-card {
  background-color: rgba(60, 56, 54, 0.56);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 14px;
  padding: 10px 12px;
}
.cal-month-lbl {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  font-weight: bold;
}
.cal-nav-btn {
  color: #ebdbb2;
  background-color: rgba(40, 40, 40, 0.65);
  border: 1px solid rgba(235, 219, 178, 0.12);
  border-radius: 8px;
  min-width: 26px;
  min-height: 24px;
  padding: 0 6px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
  font-weight: bold;
}
.cal-nav-btn:hover {
  background-color: rgba(254, 128, 25, 0.24);
  border-color: rgba(254, 128, 25, 0.45);
  color: #fabd2f;
}
.cal-dow {
  color: #bdae93;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
  padding: 2px 0;
}
.cal-dow.sunday {
  color: #fb4934;
}
.cal-day {
  color: #ebdbb2;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 9px;
  padding: 2px 0;
  min-width: 40px;
  min-height: 29px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 12px;
  font-weight: 600;
  transition: background-color 120ms ease, border-color 120ms ease;
}
.cal-day:hover {
  background-color: rgba(235, 219, 178, 0.10);
}
.cal-day.muted {
  opacity: 0.30;
}
.cal-day.sunday {
  color: #fb4934;
}
.cal-day.holiday {
  color: #fb4934;
  background-color: rgba(251, 73, 52, 0.15);
  border-color: rgba(251, 73, 52, 0.34);
  font-weight: bold;
}
.cal-day.holiday:hover {
  background-color: rgba(251, 73, 52, 0.24);
}
.cal-day.cuti {
  color: #fabd2f;
  background-color: rgba(250, 189, 47, 0.14);
  border-color: rgba(250, 189, 47, 0.32);
  font-weight: bold;
}
.cal-day.cuti:hover {
  background-color: rgba(250, 189, 47, 0.22);
}
.cal-day.selected {
  border: 1.5px solid #fe8019;
  background-color: rgba(254, 128, 25, 0.16);
}
.cal-day.today {
  background-color: #fe8019;
  color: #282828;
  border-color: #fe8019;
  font-weight: bold;
}
.cal-day.today.sunday,
.cal-day.today.holiday {
  border: 1.5px solid #fb4934;
}
.cal-dot-hol {
  color: #fb4934;
  font-size: 6px;
}
.cal-dot-cuti {
  color: #fabd2f;
  font-size: 6px;
}
.cal-day.today .cal-dot-hol,
.cal-day.today .cal-dot-cuti {
  color: #282828;
}
.cal-legend {
  color: #bdae93;
  font-size: 10px;
}
.cal-notice {
  background-color: rgba(60, 56, 54, 0.62);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 12px;
  padding: 7px 11px;
}
.cal-notice.holiday {
  background-color: rgba(251, 73, 52, 0.14);
  border-color: rgba(251, 73, 52, 0.38);
}
.cal-notice.cuti {
  background-color: rgba(250, 189, 47, 0.13);
  border-color: rgba(250, 189, 47, 0.36);
}
.cal-notice-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11.5px;
  font-weight: bold;
}
.cal-notice.holiday .cal-notice-title {
  color: #fb4934;
}
.cal-notice.cuti .cal-notice-title {
  color: #fabd2f;
}
.cal-notice-sub {
  color: #bdae93;
  font-size: 11px;
}
.cal-hol-row {
  background-color: rgba(60, 56, 54, 0.45);
  border: 1px solid rgba(235, 219, 178, 0.08);
  border-radius: 10px;
  padding: 5px 8px;
}
.cal-hol-row:hover {
  background-color: rgba(254, 128, 25, 0.12);
  border-color: rgba(254, 128, 25, 0.28);
}
.cal-hol-date {
  background-color: rgba(251, 73, 52, 0.20);
  color: #fb4934;
  border-radius: 7px;
  padding: 2px 6px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
}
.cal-hol-date.cuti {
  background-color: rgba(250, 189, 47, 0.18);
  color: #fabd2f;
}
.cal-hol-name {
  color: #ebdbb2;
  font-size: 11.5px;
  font-weight: 600;
}
.cal-hol-meta {
  color: #bdae93;
  font-size: 10px;
}
.today-btn {
  color: #fe8019;
  background-color: rgba(254, 128, 25, 0.16);
  border: 1px solid rgba(254, 128, 25, 0.35);
  border-radius: 99px;
  padding: 2px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  font-weight: bold;
}
.today-btn:hover {
  background-color: rgba(254, 128, 25, 0.30);
}
.mon-bar trough {
  background-color: rgba(40, 40, 40, 0.85);
  border-radius: 99px;
  min-height: 5px;
}
.mon-bar progress {
  background: linear-gradient(90deg, #83a598, #fe8019);
  border-radius: 99px;
  min-height: 5px;
}
.mon-bar.warm progress {
  background: linear-gradient(90deg, #fe8019, #fb4934);
}
.proc-hdr {
  color: #fabd2f;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 10.5px;
  font-weight: bold;
}
.proc-row {
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 11px;
  color: #ebdbb2;
  padding: 3px 4px;
  border-radius: 6px;
}
.proc-row:hover {
  background-color: rgba(254, 128, 25, 0.12);
}
.proc-muted {
  color: #bdae93;
}
.sort-pill {
  color: #bdae93;
  background-color: rgba(60, 56, 54, 0.70);
  border: 1px solid transparent;
  border-radius: 99px;
  padding: 2px 9px;
  font-size: 10.5px;
  font-weight: 600;
}
.sort-pill.active {
  background-color: rgba(254, 128, 25, 0.25);
  border-color: #fe8019;
  color: #fe8019;
}
.media-art-box {
  background-color: rgba(40, 40, 40, 0.72);
  border: 1px solid rgba(254, 128, 25, 0.25);
  border-radius: 14px;
  min-width: 112px;
  min-height: 112px;
}
.media-art-fallback {
  color: #fe8019;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 36px;
}
.media-title {
  color: #ebdbb2;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13.5px;
  font-weight: bold;
}
.media-artist {
  color: #fabd2f;
  font-size: 12px;
}
.media-badge {
  color: #282828;
  background-color: #d79921;
  border-radius: 6px;
  padding: 1px 6px;
  font-size: 10px;
  font-weight: bold;
}
.media-progress trough {
  background-color: rgba(40, 40, 40, 0.85);
  border-radius: 99px;
  min-height: 5px;
}
.media-progress progress {
  background-color: #fe8019;
  border-radius: 99px;
  min-height: 5px;
}
.media-btn {
  color: #ebdbb2;
  background-color: rgba(60, 56, 54, 0.80);
  border: 1px solid rgba(254, 128, 25, 0.22);
  border-radius: 10px;
  padding: 7px 10px;
  font-family: "JetBrainsMono Nerd Font", sans-serif;
  font-size: 13px;
}
.media-btn:hover {
  background-color: rgba(254, 128, 25, 0.26);
  border-color: #fe8019;
}
.lyrics-card {
  background-color: rgba(40, 40, 40, 0.58);
  border: 1px solid rgba(235, 219, 178, 0.10);
  border-radius: 12px;
  padding: 10px 12px;
}
.lyric-line {
  color: #bdae93;
  font-size: 12px;
  padding: 2px 0;
}
.lyric-line.active {
  color: #fe8019;
  font-size: 13px;
  font-weight: bold;
}
.wall-thumb {
  background-color: rgba(60, 56, 54, 0.70);
  border: 2px solid transparent;
  border-radius: 12px;
  padding: 3px;
  transition: border-color 150ms ease, background-color 150ms ease;
}
.wall-thumb:hover {
  border-color: rgba(254, 128, 25, 0.55);
}
.wall-thumb.active {
  border-color: #fe8019;
  background-color: rgba(254, 128, 25, 0.22);
}
"""

PAGES = [
    ("calendar", "Calendar"),
    ("weather", "Weather"),
    ("media", "Media"),
    ("monitor", "Monitor"),
    ("wallpapers", "Wallpapers"),
]

WEATHER_CACHE = os.path.join(ronan_common.RUNTIME_DIR, "weather.json")
ART_CACHE_DIR = os.path.join(ronan_common.RUNTIME_DIR, "art-cache")
LYRICS_CACHE_DIR = os.path.join(ronan_common.RUNTIME_DIR, "lyrics-cache")
HOLIDAY_CACHE_DIR = os.path.join(ronan_common.CACHE_DIR, "id-holidays")
WEATHER_TTL = 20 * 60

ID_WEEKDAYS_FULL = ("Senin", "Selasa", "Rabu", "Kamis", "Jumat", "Sabtu", "Minggu")
ID_WEEKDAYS_SHORT = ("Min", "Sen", "Sel", "Rab", "Kam", "Jum", "Sab")
ID_MONTHS = (
    "",
    "Januari",
    "Februari",
    "Maret",
    "April",
    "Mei",
    "Juni",
    "Juli",
    "Agustus",
    "September",
    "Oktober",
    "November",
    "Desember",
)
ID_MONTHS_SHORT = (
    "",
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "Mei",
    "Jun",
    "Jul",
    "Agu",
    "Sep",
    "Okt",
    "Nov",
    "Des",
)

ID_FIXED_HOLIDAYS = {
    (1, 1): "Tahun Baru Masehi",
    (5, 1): "Hari Buruh Internasional",
    (6, 1): "Hari Lahir Pancasila",
    (8, 17): "Proklamasi Kemerdekaan RI",
    (12, 25): "Kelahiran Yesus Kristus (Natal)",
}

# Resmi SKB 3 Menteri (Libur Nasional & Cuti Bersama)
ID_HOLIDAYS_BY_YEAR = {
    2026: {
        (1, 1): ("Tahun Baru 2026 Masehi", "libur"),
        (1, 16): ("Isra Mikraj Nabi Muhammad SAW", "libur"),
        (2, 16): ("Cuti Bersama Tahun Baru Imlek", "cuti"),
        (2, 17): ("Tahun Baru Imlek 2577 Kongzili", "libur"),
        (3, 18): ("Cuti Bersama Hari Suci Nyepi", "cuti"),
        (3, 19): ("Hari Suci Nyepi (Tahun Baru Saka 1948)", "libur"),
        (3, 20): ("Cuti Bersama Idulfitri 1447 H", "cuti"),
        (3, 21): ("Hari Raya Idulfitri 1447 H", "libur"),
        (3, 22): ("Hari Raya Idulfitri 1447 H", "libur"),
        (3, 23): ("Cuti Bersama Idulfitri 1447 H", "cuti"),
        (3, 24): ("Cuti Bersama Idulfitri 1447 H", "cuti"),
        (3, 25): ("Cuti Bersama Idulfitri 1447 H", "cuti"),
        (4, 3): ("Wafat Yesus Kristus", "libur"),
        (4, 5): ("Kebangkitan Yesus Kristus (Paskah)", "libur"),
        (5, 1): ("Hari Buruh Internasional", "libur"),
        (5, 14): ("Kenaikan Yesus Kristus", "libur"),
        (5, 27): ("Hari Raya Iduladha 1447 H", "libur"),
        (5, 28): ("Cuti Bersama Iduladha 1447 H", "cuti"),
        (5, 31): ("Hari Raya Waisak 2570 BE", "libur"),
        (6, 1): ("Hari Lahir Pancasila", "libur"),
        (6, 16): ("1 Muharam Tahun Baru Islam 1448 H", "libur"),
        (8, 17): ("Proklamasi Kemerdekaan RI", "libur"),
        (8, 25): ("Maulid Nabi Muhammad SAW", "libur"),
        (12, 24): ("Cuti Bersama Hari Raya Natal", "cuti"),
        (12, 25): ("Kelahiran Yesus Kristus (Natal)", "libur"),
    },
    2027: {
        (1, 1): ("Tahun Baru 2027 Masehi", "libur"),
        (1, 5): ("Isra Mikraj Nabi Muhammad SAW 1448 H", "libur"),
        (2, 5): ("Cuti Bersama Tahun Baru Imlek", "cuti"),
        (2, 6): ("Tahun Baru Imlek 2578 Kongzili", "libur"),
        (3, 8): ("Hari Suci Nyepi (Tahun Baru Saka 1949)", "libur"),
        (3, 9): ("Cuti Bersama Idulfitri 1448 H", "cuti"),
        (3, 10): ("Hari Raya Idulfitri 1448 H", "libur"),
        (3, 11): ("Hari Raya Idulfitri 1448 H", "libur"),
        (3, 12): ("Cuti Bersama Idulfitri 1448 H", "cuti"),
        (3, 15): ("Cuti Bersama Idulfitri 1448 H", "cuti"),
        (3, 25): ("Cuti Bersama Wafat Yesus Kristus", "cuti"),
        (3, 26): ("Wafat Yesus Kristus", "libur"),
        (3, 28): ("Kebangkitan Yesus Kristus (Paskah)", "libur"),
        (5, 1): ("Hari Buruh Internasional", "libur"),
        (5, 6): ("Kenaikan Yesus Kristus", "libur"),
        (5, 17): ("Hari Raya Iduladha 1448 H", "libur"),
        (5, 18): ("Cuti Bersama Iduladha 1448 H", "cuti"),
        (5, 19): ("Cuti Bersama Hari Raya Waisak", "cuti"),
        (5, 20): ("Hari Raya Waisak 2571 BE", "libur"),
        (6, 1): ("Hari Lahir Pancasila", "libur"),
        (6, 6): ("1 Muharam Tahun Baru Islam 1449 H", "libur"),
        (8, 15): ("Maulid Nabi Muhammad SAW 1449 H", "libur"),
        (8, 17): ("Proklamasi Kemerdekaan RI", "libur"),
        (12, 24): ("Cuti Bersama Hari Raya Natal", "cuti"),
        (12, 25): ("Kelahiran Yesus Kristus (Natal)", "libur"),
        (12, 26): ("Isra Mikraj Nabi Muhammad SAW 1449 H", "libur"),
    },
}

_HOLIDAY_FETCHED_YEARS = set()


def get_id_holidays(year):
    """Return {datetime.date: (name, 'libur'|'cuti')} for Indonesian holidays in `year`."""
    entries = {}
    if year in ID_HOLIDAYS_BY_YEAR:
        for (m, d), val in ID_HOLIDAYS_BY_YEAR[year].items():
            entries[datetime.date(year, m, d)] = val
        return entries

    for (m, d), name in ID_FIXED_HOLIDAYS.items():
        entries[datetime.date(year, m, d)] = (name, "libur")

    cache_file = os.path.join(HOLIDAY_CACHE_DIR, f"{year}.json")
    try:
        with open(cache_file, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        for item in raw:
            dt = datetime.date.fromisoformat(item.get("date", ""))
            name = item.get("localName") or item.get("name") or "Hari Libur Nasional"
            entries[dt] = (name, "libur")
    except (OSError, json.JSONDecodeError, ValueError, TypeError):
        pass
    return entries


def fetch_id_holidays_async(year, on_done):
    """Fetch public Indonesian holidays for unbundled years and cache locally."""
    if year in ID_HOLIDAYS_BY_YEAR or year in _HOLIDAY_FETCHED_YEARS:
        return
    cache_file = os.path.join(HOLIDAY_CACHE_DIR, f"{year}.json")
    if os.path.isfile(cache_file):
        _HOLIDAY_FETCHED_YEARS.add(year)
        return
    _HOLIDAY_FETCHED_YEARS.add(year)

    def worker():
        try:
            req = urllib.request.Request(
                f"https://date.nager.at/api/v3/PublicHolidays/{year}/ID",
                headers={"User-Agent": "ronan-shell/2.0"},
            )
            with urllib.request.urlopen(req, timeout=5.0) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
            if isinstance(raw, list) and raw:
                os.makedirs(HOLIDAY_CACHE_DIR, exist_ok=True)
                with open(cache_file, "w", encoding="utf-8") as fh:
                    json.dump(raw, fh)
                GLib.idle_add(on_done, year)
        except (OSError, urllib.error.URLError, json.JSONDecodeError):
            pass

    threading.Thread(target=worker, daemon=True).start()


def format_id_date(dt, short_month=False):
    wd = ID_WEEKDAYS_FULL[dt.weekday()]
    mon = (ID_MONTHS_SHORT if short_month else ID_MONTHS)[dt.month]
    return f"{wd}, {dt.day} {mon} {dt.year}"


def weather_icon_for_code(code_str):
    try:
        code = int(code_str)
    except (TypeError, ValueError):
        return "󰖐"
    if code == 113:
        return "󰖙"
    if code in (116, 119):
        return "󰖕"
    if code in (122, 143, 248, 260):
        return "󰖐"
    if code in (200, 386, 389, 392, 395):
        return "󰖓"
    if code in (179, 182, 185, 227, 230, 323, 326, 329, 332, 335, 338, 368, 371):
        return "󰖘"
    return "󰖗"


def parse_wttr(raw):
    cur = (raw.get("current_condition") or [{}])[0]
    area = (raw.get("nearest_area") or [{}])[0]
    city = area["areaName"][0].get("value", "") if area.get("areaName") else ""
    country = area["country"][0].get("value", "") if area.get("country") else ""
    loc = ", ".join(p for p in (city, country) if p) or "Local Weather"
    desc = cur["weatherDesc"][0].get("value", "") if cur.get("weatherDesc") else ""
    forecast = []
    for idx, day in enumerate((raw.get("weather") or [])[:3]):
        hourly = day.get("hourly") or []
        mid_h = hourly[len(hourly) // 2] if hourly else {}
        label = "Today" if idx == 0 else ("Tomorrow" if idx == 1 else day.get("date", "")[-5:])
        forecast.append(
            {
                "label": label,
                "min": day.get("mintempC", "--"),
                "max": day.get("maxtempC", "--"),
                "code": mid_h.get("weatherCode", ""),
            }
        )
    astronomy = (raw.get("weather") or [{}])[0].get("astronomy") or [{}]
    astro = astronomy[0] if astronomy else {}
    sunrise = (astro.get("sunrise") or "").strip()
    sunset = (astro.get("sunset") or "").strip()
    visibility = cur.get("visibility", "--")
    pressure = cur.get("pressure", "--")
    return {
        "v": 2,
        "location": loc,
        "temp_c": cur.get("temp_C", "--"),
        "feels_c": cur.get("FeelsLikeC", "--"),
        "humidity": cur.get("humidity", "--"),
        "wind": cur.get("windspeedKmph", "--"),
        "uv": cur.get("uvIndex", "--"),
        "visibility": visibility,
        "pressure": pressure,
        "sunrise": sunrise,
        "sunset": sunset,
        "code": cur.get("weatherCode", ""),
        "desc": desc or "Clear",
        "forecast": forecast,
    }


def load_cached_weather():
    if not os.path.isfile(WEATHER_CACHE):
        return None, False
    try:
        age = time.time() - os.path.getmtime(WEATHER_CACHE)
        with open(WEATHER_CACHE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        if not isinstance(data, dict) or "feels_c" not in data or "forecast" not in data:
            return None, False
        fresh = age < WEATHER_TTL and data.get("v") == 2
        return data, fresh
    except (OSError, json.JSONDecodeError):
        return None, False


def fetch_weather():
    req = urllib.request.Request(
        "https://wttr.in/?format=j1",
        headers={"User-Agent": "ronan-shell/2.0"},
    )
    with urllib.request.urlopen(req, timeout=4.0) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    parsed = parse_wttr(payload)
    ronan_common.ensure_dirs()
    with open(WEATHER_CACHE, "w", encoding="utf-8") as fh:
        json.dump(parsed, fh)
    return parsed


def discover_wallpapers(limit=36):
    roots = ronan_common.load_wallpaper_dirs()
    exts = (".png", ".jpg", ".jpeg", ".webp")
    found = []
    seen = set()
    current = ronan_common.get_current_wallpaper()
    if current and os.path.isfile(current):
        found.append(current)
        seen.add(os.path.realpath(current))

    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = sorted(d for d in dirnames if d.lower() != "screenshots")
            for fname in sorted(filenames):
                if not fname.lower().endswith(exts):
                    continue
                full = os.path.join(dirpath, fname)
                real = os.path.realpath(full)
                if real in seen:
                    continue
                seen.add(real)
                found.append(full)
                if len(found) >= limit:
                    return found
    return found


def format_seconds(sec):
    if sec is None or sec < 0:
        return "0:00"
    total = int(sec)
    mins, secs = divmod(total, 60)
    hours, mins = divmod(mins, 60)
    if hours > 0:
        return f"{hours}:{mins:02d}:{secs:02d}"
    return f"{mins}:{secs:02d}"


def clean_track_query(title, artist):
    cleaned = re.sub(
        r"\s*[\(\[](?:official\s*(?:music\s*)?video|official\s*audio|lyrics?|mv|hd|4k|tiktok\s*version|live|remix|audio)[\)\]]",
        "",
        title,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -–—")
    return cleaned, artist.strip()


def parse_lrc(synced_text):
    pattern = re.compile(r"\[(\d+):(\d+(?:\.\d+)?)\]")
    entries = []
    for raw_line in synced_text.splitlines():
        matches = list(pattern.finditer(raw_line))
        if not matches:
            continue
        text = pattern.sub("", raw_line).strip()
        if not text:
            text = "♪"
        for m in matches:
            ts = int(m.group(1)) * 60.0 + float(m.group(2))
            entries.append((ts, text))
    entries.sort(key=lambda item: item[0])
    return entries


def fetch_lyrics(artist, title):
    os.makedirs(LYRICS_CACHE_DIR, exist_ok=True)
    key = hashlib.sha1(f"{artist}\0{title}".encode("utf-8")).hexdigest()
    cache_path = os.path.join(LYRICS_CACHE_DIR, f"{key}.json")
    if os.path.isfile(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError):
            pass

    headers = {"User-Agent": "ronan-shell/2.0 (https://github.com/ronan-shell)"}
    result = {"synced": "", "plain": ""}

    def _get_json(url):
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=4.0) as resp:
            return json.loads(resp.read().decode("utf-8"))

    clean_title, clean_artist = clean_track_query(title, artist)
    try:
        if clean_artist and clean_title:
            q = urllib.parse.urlencode({"artist_name": clean_artist, "track_name": clean_title})
            data = _get_json(f"https://lrclib.net/api/get?{q}")
            if isinstance(data, dict) and (data.get("syncedLyrics") or data.get("plainLyrics")):
                result = {
                    "synced": data.get("syncedLyrics") or "",
                    "plain": data.get("plainLyrics") or "",
                }
    except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError):
        pass

    if not result["synced"] and not result["plain"]:
        query_str = f"{clean_artist} {clean_title}".strip() or clean_title
        if query_str:
            try:
                q = urllib.parse.urlencode({"q": query_str})
                items = _get_json(f"https://lrclib.net/api/search?{q}")
                if isinstance(items, list):
                    best = next(
                        (it for it in items if it.get("syncedLyrics")),
                        next((it for it in items if it.get("plainLyrics")), None),
                    )
                    if best is not None:
                        result = {
                            "synced": best.get("syncedLyrics") or "",
                            "plain": best.get("plainLyrics") or "",
                        }
            except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError):
                pass

    try:
        with open(cache_path, "w", encoding="utf-8") as fh:
            json.dump(result, fh)
    except OSError:
        pass
    return result


_LAST_MEDIA_STATE = None
_LAST_MONITOR_STATE = None
_WALL_THUMB_CACHE = {}


class CenterPopup(Gtk.Window):
    def __init__(self, on_close, initial_page="calendar", set_backdrop_visible=None, auto_start=True):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self._on_close = on_close
        self._set_backdrop_visible = set_backdrop_visible
        self._auto_start = bool(auto_start)
        self._alive = True
        self._media_busy = False
        self._mon_busy = False
        self._weather_loaded = False
        self._media_loaded = False
        self._monitor_loaded = False
        self._wallpapers_loaded = False
        self._tick_id = 0
        self._last_mon_snap = None
        self._page_idx = next(
            (i for i, (pid, _) in enumerate(PAGES) if pid == initial_page), 0
        )
        self._nav_pills = {}
        self._wall_buttons = {}
        self._current_track_key = None
        self._current_art_url = None
        self._synced_lines = []
        self._lyric_widgets = []
        self._active_lyric_idx = -1
        self._media_len_sec = 0.0
        self._media_status = ""
        self._last_raw_pos = None
        self._pos_frozen_ticks = 0
        self._fallback_elapsed = 0.0
        self._fallback_mono = time.monotonic()

        self.set_name("ronan-center")
        self.set_title("Ronan Shell Center")
        self.set_resizable(False)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        ronan_common.setup_rgba_window(self)

        if GtkLayerShell.is_supported():
            GtkLayerShell.init_for_window(self)
            GtkLayerShell.set_namespace(self, "ronan-center")
            GtkLayerShell.set_layer(self, GtkLayerShell.Layer.OVERLAY)
            GtkLayerShell.set_anchor(self, GtkLayerShell.Edge.TOP, True)
            GtkLayerShell.set_margin(self, GtkLayerShell.Edge.TOP, 40)
            GtkLayerShell.set_exclusive_zone(self, -1)
            GtkLayerShell.set_keyboard_mode(self, GtkLayerShell.KeyboardMode.EXCLUSIVE)

        self.connect("key-press-event", self._key_press)
        self.connect("destroy", self._on_destroy)
        self._build_ui()

    def _on_destroy(self, *_args):
        self._alive = False
        if self._tick_id:
            GLib.source_remove(self._tick_id)
            self._tick_id = 0

    def _key_press(self, _widget, event):
        if event.keyval == Gdk.KEY_Escape:
            self._on_close()
            return True
        if event.keyval == Gdk.KEY_Left:
            self._step_page(-1)
            return True
        if event.keyval == Gdk.KEY_Right:
            self._step_page(1)
            return True
        return False

    def _build_ui(self):
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        root.set_size_request(460, -1)
        root.get_style_context().add_class("center-popup")
        self.anim_widget = ronan_common.setup_popup_anim(root)
        self.add(self.anim_widget)

        # < > Carousel navigation header
        nav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prev_btn = Gtk.Button(label="‹")
        prev_btn.get_style_context().add_class("nav-arrow")
        prev_btn.connect("clicked", lambda *_: self._step_page(-1))
        nav.pack_start(prev_btn, False, False, 0)

        pills = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        pills.set_halign(Gtk.Align.CENTER)
        for idx, (pid, label) in enumerate(PAGES):
            pill = Gtk.Button(label=label)
            pill.get_style_context().add_class("nav-pill")
            pill.connect("clicked", lambda _b, i=idx: self._set_page(i))
            pills.pack_start(pill, False, False, 0)
            self._nav_pills[pid] = pill
        nav.pack_start(pills, True, True, 0)

        next_btn = Gtk.Button(label="›")
        next_btn.get_style_context().add_class("nav-arrow")
        next_btn.connect("clicked", lambda *_: self._step_page(1))
        nav.pack_end(next_btn, False, False, 0)
        root.pack_start(nav, False, False, 0)

        self.stack = Gtk.Stack()
        self.stack.set_transition_type(Gtk.StackTransitionType.SLIDE_LEFT_RIGHT)
        self.stack.set_transition_duration(220)
        self.stack.set_vhomogeneous(False)
        root.pack_start(self.stack, True, True, 0)

        self.stack.add_named(self._build_calendar_page(), "calendar")
        self.stack.add_named(self._build_weather_page(), "weather")
        self.stack.add_named(self._build_media_page(), "media")
        self.stack.add_named(self._build_monitor_page(), "monitor")
        self.stack.add_named(self._build_wallpapers_page(), "wallpapers")

        if self._auto_start:
            self._set_page(self._page_idx, animate=False)
            self._tick_id = GLib.timeout_add_seconds(1, self._tick_1s)
        else:
            pid = PAGES[self._page_idx][0]
            self.stack.set_visible_child_name(pid)
            for name, pill in self._nav_pills.items():
                ctx = pill.get_style_context()
                if name == pid:
                    ctx.add_class("active")
                else:
                    ctx.remove_class("active")

    def on_open(self, initial_page="calendar"):
        now = datetime.datetime.now()
        today = now.date()
        self.cal_date_lbl.set_text(format_id_date(today))
        self.cal_time_lbl.set_text(now.strftime("%H:%M:%S"))
        if today != self._cal_last_today:
            self._cal_year = today.year
            self._cal_month = today.month
            self._cal_selected = today
            self._render_calendar()
        target_idx = next((i for i, (pid, _) in enumerate(PAGES) if pid == initial_page), 0)
        self._set_page(target_idx, animate=False)
        if not self._tick_id:
            self._tick_id = GLib.timeout_add_seconds(1, self._tick_1s)

    def on_close_hide(self):
        if self._tick_id:
            GLib.source_remove(self._tick_id)
            self._tick_id = 0

    def _step_page(self, delta):
        self._set_page((self._page_idx + delta) % len(PAGES))

    def _ensure_page_loaded(self, pid):
        if pid == "weather":
            if not self._weather_loaded:
                self._weather_loaded = True
                self._init_weather(force=False)
        elif pid == "media":
            self._media_loaded = True
            self._refresh_media_async()
        elif pid == "monitor":
            self._monitor_loaded = True
            self._refresh_monitor_async()
        elif pid == "wallpapers":
            if not self._wallpapers_loaded:
                self._wallpapers_loaded = True
                self._reload_wallpapers()

    def _set_page(self, idx, animate=True):
        self._page_idx = idx
        pid = PAGES[idx][0]
        if not animate:
            self.stack.set_transition_duration(0)
        self.stack.set_visible_child_name(pid)
        if not animate:
            GLib.idle_add(lambda: (self.stack.set_transition_duration(220), False)[1])
        for name, pill in self._nav_pills.items():
            ctx = pill.get_style_context()
            if name == pid:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")
        self._ensure_page_loaded(pid)
        if self.get_mapped():
            self.resize(1, 1)

    # ---- Page 1: Indonesian National Calendar ----
    def _build_calendar_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        now = datetime.datetime.now()
        today = now.date()
        self._cal_year = today.year
        self._cal_month = today.month
        self._cal_selected = today
        self._cal_last_today = today

        head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.cal_date_lbl = Gtk.Label(label=format_id_date(today), xalign=0)
        self.cal_date_lbl.get_style_context().add_class("center-title")
        head.pack_start(self.cal_date_lbl, True, True, 0)

        today_btn = Gtk.Button(label="Hari Ini")
        today_btn.get_style_context().add_class("today-btn")
        today_btn.connect("clicked", self._jump_today)
        head.pack_end(today_btn, False, False, 0)

        self.cal_time_lbl = Gtk.Label(label=now.strftime("%H:%M:%S"), xalign=1)
        self.cal_time_lbl.get_style_context().add_class("center-time")
        head.pack_end(self.cal_time_lbl, False, False, 0)
        box.pack_start(head, False, False, 0)

        # National calendar grid card
        cal_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        cal_card.get_style_context().add_class("cal-card")

        mnav = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        prev_m = Gtk.Button(label="‹")
        prev_m.set_tooltip_text("Bulan sebelumnya")
        prev_m.get_style_context().add_class("cal-nav-btn")
        prev_m.connect("clicked", lambda *_: self._step_cal_month(-1))
        mnav.pack_start(prev_m, False, False, 0)

        self.cal_month_lbl = Gtk.Label(label="", xalign=0.5)
        self.cal_month_lbl.get_style_context().add_class("cal-month-lbl")
        mnav.pack_start(self.cal_month_lbl, True, True, 0)

        next_m = Gtk.Button(label="›")
        next_m.set_tooltip_text("Bulan berikutnya")
        next_m.get_style_context().add_class("cal-nav-btn")
        next_m.connect("clicked", lambda *_: self._step_cal_month(1))
        mnav.pack_end(next_m, False, False, 0)
        cal_card.pack_start(mnav, False, False, 0)

        self.cal_grid = Gtk.Grid()
        self.cal_grid.set_column_homogeneous(True)
        self.cal_grid.set_column_spacing(3)
        self.cal_grid.set_row_spacing(3)
        for col, dow in enumerate(ID_WEEKDAYS_SHORT):
            dlbl = Gtk.Label(label=dow, xalign=0.5)
            dlbl.get_style_context().add_class("cal-dow")
            if col == 0:
                dlbl.get_style_context().add_class("sunday")
            self.cal_grid.attach(dlbl, col, 0, 1, 1)
        cal_card.pack_start(self.cal_grid, False, False, 0)

        legend = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        legend.set_halign(Gtk.Align.CENTER)
        legend.set_margin_top(2)
        for dot_cls, text in (
            ("cal-dot-hol", "Libur Nasional / Minggu"),
            ("cal-dot-cuti", "Cuti Bersama"),
        ):
            item = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            dot = Gtk.Label(label="●")
            dot.get_style_context().add_class(dot_cls)
            lbl = Gtk.Label(label=text)
            lbl.get_style_context().add_class("cal-legend")
            item.pack_start(dot, False, False, 0)
            item.pack_start(lbl, False, False, 0)
            legend.pack_start(item, False, False, 0)
        cal_card.pack_start(legend, False, False, 0)
        box.pack_start(cal_card, False, False, 0)

        # Selected date / today holiday notification banner
        self.cal_notice_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.cal_notice_box.get_style_context().add_class("cal-notice")
        self.cal_notice_title = Gtk.Label(label="", xalign=0)
        self.cal_notice_title.set_ellipsize(Pango.EllipsizeMode.END)
        self.cal_notice_title.set_max_width_chars(52)
        self.cal_notice_title.get_style_context().add_class("cal-notice-title")
        self.cal_notice_sub = Gtk.Label(label="", xalign=0)
        self.cal_notice_sub.set_line_wrap(True)
        self.cal_notice_sub.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        self.cal_notice_sub.set_lines(2)
        self.cal_notice_sub.set_ellipsize(Pango.EllipsizeMode.END)
        self.cal_notice_sub.set_max_width_chars(46)
        self.cal_notice_sub.get_style_context().add_class("cal-notice-sub")
        self.cal_notice_box.pack_start(self.cal_notice_title, False, False, 0)
        self.cal_notice_box.pack_start(self.cal_notice_sub, False, False, 0)
        box.pack_start(self.cal_notice_box, False, False, 0)

        # Month holidays header + scrollable list
        self.cal_hol_hdr = Gtk.Label(label="HARI LIBUR NASIONAL", xalign=0)
        self.cal_hol_hdr.get_style_context().add_class("stat-label")
        box.pack_start(self.cal_hol_hdr, False, False, 0)

        hol_scroll = Gtk.ScrolledWindow()
        hol_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        hol_scroll.set_min_content_height(106)
        hol_scroll.set_max_content_height(134)
        hol_scroll.get_style_context().add_class("lyrics-card")
        self.cal_hol_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        hol_scroll.add(self.cal_hol_list)
        box.pack_start(hol_scroll, False, False, 0)

        self._day_cells = []
        self._render_calendar()
        return box

    def _step_cal_month(self, delta):
        m = self._cal_month + delta
        y = self._cal_year
        while m < 1:
            m += 12
            y -= 1
        while m > 12:
            m -= 12
            y += 1
        self._cal_year = y
        self._cal_month = m
        self._render_calendar()

    def _jump_today(self, _btn):
        today = datetime.date.today()
        self._cal_year = today.year
        self._cal_month = today.month
        self._cal_selected = today
        self._render_calendar()

    def _select_cal_day(self, _btn, dt):
        self._cal_selected = dt
        if dt.year != self._cal_year or dt.month != self._cal_month:
            self._cal_year = dt.year
            self._cal_month = dt.month
        self._render_calendar()

    def _on_holidays_fetched(self, year):
        if not self._alive:
            return False
        if year in (self._cal_year, datetime.date.today().year):
            self._render_calendar()
        return False

    def _find_next_holiday(self, ref_date):
        candidates = []
        for y in (ref_date.year, ref_date.year + 1):
            for dt, (name, kind) in get_id_holidays(y).items():
                if dt >= ref_date:
                    candidates.append((dt, name, kind))
        candidates.sort(key=lambda x: x[0])
        return candidates[0] if candidates else None

    @staticmethod
    def _rel_days_label(dt, today):
        diff = (dt - today).days
        if diff == 0:
            return "Hari ini"
        if diff == 1:
            return "Besok"
        if diff > 1:
            return f"{diff} hari lagi"
        return "Lewat"

    def _render_calendar(self):
        year, month = self._cal_year, self._cal_month
        today = datetime.date.today()
        self._cal_last_today = today
        self.cal_month_lbl.set_text(f"{ID_MONTHS[month]} {year}")

        fetch_id_holidays_async(year, self._on_holidays_fetched)
        holidays_map = {}
        for y in {year - 1, year, year + 1}:
            holidays_map.update(get_id_holidays(y))

        for cell in self._day_cells:
            self.cal_grid.remove(cell)
        self._day_cells.clear()

        weeks = calendar.Calendar(firstweekday=calendar.SUNDAY).monthdatescalendar(year, month)
        while len(weeks) < 6:
            last_day = weeks[-1][-1]
            weeks.append([last_day + datetime.timedelta(days=i + 1) for i in range(7)])

        for row_idx, week in enumerate(weeks[:6], start=1):
            for col_idx, dt in enumerate(week):
                in_month = dt.month == month
                is_sun = col_idx == 0
                is_today = dt == today
                is_selected = dt == self._cal_selected
                hol = holidays_map.get(dt)

                btn = Gtk.Button()
                ctx = btn.get_style_context()
                ctx.add_class("cal-day")
                if not in_month:
                    ctx.add_class("muted")
                if is_sun:
                    ctx.add_class("sunday")
                if hol is not None:
                    ctx.add_class("cuti" if hol[1] == "cuti" else "holiday")
                if is_selected and not is_today:
                    ctx.add_class("selected")
                if is_today:
                    ctx.add_class("today")

                inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
                num = Gtk.Label(label=str(dt.day), xalign=0.5)
                inner.pack_start(num, False, False, 0)
                dot = Gtk.Label(label="●" if hol is not None else " ", xalign=0.5)
                dot.get_style_context().add_class(
                    "cal-dot-cuti" if (hol and hol[1] == "cuti") else "cal-dot-hol"
                )
                inner.pack_start(dot, False, False, 0)
                btn.add(inner)

                if hol is not None:
                    kind_txt = "Cuti Bersama" if hol[1] == "cuti" else "Libur Nasional"
                    btn.set_tooltip_text(f"{format_id_date(dt, short_month=True)} · {kind_txt}: {hol[0]}")
                elif is_sun:
                    btn.set_tooltip_text(f"{format_id_date(dt, short_month=True)} · Minggu (Tanggal Merah)")
                else:
                    btn.set_tooltip_text(format_id_date(dt, short_month=True))

                btn.connect("clicked", self._select_cal_day, dt)
                self.cal_grid.attach(btn, col_idx, row_idx, 1, 1)
                self._day_cells.append(btn)
        self.cal_grid.show_all()

        # Update notice strip for selected date (defaults to today)
        sel = self._cal_selected
        sel_hol = holidays_map.get(sel)
        nctx = self.cal_notice_box.get_style_context()
        nctx.remove_class("holiday")
        nctx.remove_class("cuti")
        prefix = "Hari Ini" if sel == today else format_id_date(sel, short_month=True)

        if sel_hol is not None:
            hname, hkind = sel_hol
            nctx.add_class("cuti" if hkind == "cuti" else "holiday")
            kind_lbl = "Cuti Bersama" if hkind == "cuti" else "Libur Nasional"
            self.cal_notice_title.set_text(f"󰃭  {prefix} · {kind_lbl}")
            self.cal_notice_sub.set_text(hname)
        elif sel.weekday() == 6:
            nctx.add_class("holiday")
            self.cal_notice_title.set_text(f"󰃭  {prefix} · Akhir Pekan (Tanggal Merah)")
            nxt = self._find_next_holiday(today)
            if nxt:
                ndt, nname, _nkind = nxt
                self.cal_notice_sub.set_text(
                    f"Berikutnya: {ndt.day} {ID_MONTHS_SHORT[ndt.month]} · {nname} ({self._rel_days_label(ndt, today)})"
                )
            else:
                self.cal_notice_sub.set_text("Hari Minggu")
        else:
            self.cal_notice_title.set_text(f"󰃭  {prefix} · Hari Kerja")
            nxt = self._find_next_holiday(sel if sel >= today else today)
            if nxt:
                ndt, nname, _nkind = nxt
                self.cal_notice_sub.set_text(
                    f"Libur berikutnya: {ndt.day} {ID_MONTHS_SHORT[ndt.month]} · {nname} ({self._rel_days_label(ndt, today)})"
                )
            else:
                self.cal_notice_sub.set_text("Tidak ada agenda libur tercatat")

        # Populate month holidays notification list
        for ch in self.cal_hol_list.get_children():
            self.cal_hol_list.remove(ch)

        month_hols = sorted(
            ((dt, info[0], info[1]) for dt, info in holidays_map.items() if dt.year == year and dt.month == month),
            key=lambda x: x[0],
        )
        self.cal_hol_hdr.set_text(
            f"LIBUR NASIONAL & CUTI BERSAMA · {ID_MONTHS[month].upper()} {year}"
        )

        if not month_hols:
            empty_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            empty_box.set_margin_top(10)
            lbl = Gtk.Label(
                label=f"Tidak ada tanggal merah nasional di {ID_MONTHS[month]} {year}",
                xalign=0.5,
            )
            lbl.get_style_context().add_class("center-subtitle")
            empty_box.pack_start(lbl, False, False, 0)
            nxt = self._find_next_holiday(datetime.date(year, month, 1))
            if nxt:
                ndt, nname, nkind = nxt
                ktxt = "Cuti Bersama" if nkind == "cuti" else "Libur Nasional"
                sub = Gtk.Label(
                    label=f"Terdekat: {ndt.day} {ID_MONTHS_SHORT[ndt.month]} {ndt.year} · {nname} ({ktxt})",
                    xalign=0.5,
                )
                sub.set_ellipsize(Pango.EllipsizeMode.END)
                sub.set_max_width_chars(44)
                sub.get_style_context().add_class("cal-hol-meta")
                empty_box.pack_start(sub, False, False, 0)
            self.cal_hol_list.pack_start(empty_box, False, False, 0)
        else:
            for dt, hname, hkind in month_hols:
                row_btn = Gtk.Button()
                row_btn.get_style_context().add_class("cal-hol-row")
                row_btn.connect("clicked", self._select_cal_day, dt)

                rbox = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
                dbadge = Gtk.Label(label=f"{dt.day:02d} {ID_MONTHS_SHORT[dt.month]}")
                dbadge.set_size_request(54, -1)
                dbadge.get_style_context().add_class("cal-hol-date")
                if hkind == "cuti":
                    dbadge.get_style_context().add_class("cuti")
                rbox.pack_start(dbadge, False, False, 0)

                mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
                t_lbl = Gtk.Label(label=hname, xalign=0)
                t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                t_lbl.set_max_width_chars(36)
                t_lbl.get_style_context().add_class("cal-hol-name")
                ktxt = "Cuti Bersama" if hkind == "cuti" else "Libur Nasional"
                wd_txt = ID_WEEKDAYS_FULL[dt.weekday()]
                rel = self._rel_days_label(dt, today)
                m_lbl = Gtk.Label(label=f"{wd_txt} · {ktxt} · {rel}", xalign=0)
                m_lbl.set_ellipsize(Pango.EllipsizeMode.END)
                m_lbl.set_max_width_chars(40)
                m_lbl.get_style_context().add_class("cal-hol-meta")
                mid.pack_start(t_lbl, False, False, 0)
                mid.pack_start(m_lbl, False, False, 0)
                rbox.pack_start(mid, True, True, 0)

                row_btn.add(rbox)
                self.cal_hol_list.pack_start(row_btn, False, False, 0)

        self.cal_hol_list.show_all()

    # ---- Page 2: Weather ----
    def _build_weather_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        hero = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        hero.get_style_context().add_class("center-card")

        self.w_icon = Gtk.Label(label="󰖐")
        self.w_icon.get_style_context().add_class("weather-icon")
        hero.pack_start(self.w_icon, False, False, 0)

        mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=3)
        self.w_loc = Gtk.Label(label="Loading weather...", xalign=0)
        self.w_loc.get_style_context().add_class("center-title")
        self.w_loc.set_ellipsize(Pango.EllipsizeMode.END)
        self.w_loc.set_max_width_chars(20)
        self.w_desc = Gtk.Label(label="Fetching wttr.in", xalign=0)
        self.w_desc.get_style_context().add_class("center-subtitle")
        self.w_desc.set_ellipsize(Pango.EllipsizeMode.END)
        self.w_desc.set_max_width_chars(24)
        mid.pack_start(self.w_loc, False, False, 0)
        mid.pack_start(self.w_desc, False, False, 0)
        hero.pack_start(mid, True, True, 0)

        self.w_temp = Gtk.Label(label="--°C", xalign=1)
        self.w_temp.get_style_context().add_class("weather-temp")
        hero.pack_end(self.w_temp, False, False, 0)
        box.pack_start(hero, False, False, 0)

        grid = Gtk.Grid()
        grid.set_column_spacing(10)
        grid.set_row_spacing(10)
        grid.set_column_homogeneous(True)
        self._w_stats = {}
        for idx, (key, title) in enumerate(
            (("feels", "FEELS LIKE"), ("humidity", "HUMIDITY"), ("wind", "WIND"), ("uv", "UV INDEX"))
        ):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            card.get_style_context().add_class("center-card")
            t_lbl = Gtk.Label(label=title, xalign=0)
            t_lbl.get_style_context().add_class("stat-label")
            v_lbl = Gtk.Label(label="--", xalign=0)
            v_lbl.get_style_context().add_class("stat-value")
            card.pack_start(t_lbl, False, False, 0)
            card.pack_start(v_lbl, False, False, 0)
            grid.attach(card, idx % 2, idx // 2, 1, 1)
            self._w_stats[key] = v_lbl
        box.pack_start(grid, False, False, 0)

        self._w_forecast_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._w_forecast_box.set_homogeneous(True)
        box.pack_start(self._w_forecast_box, False, False, 0)

        refresh_btn = Gtk.Button(label="󰑐  Refresh Weather")
        refresh_btn.get_style_context().add_class("media-btn")
        refresh_btn.connect("clicked", lambda *_: self._init_weather(force=True))
        box.pack_start(refresh_btn, False, False, 0)

        cached, _fresh = load_cached_weather()
        if cached:
            self._apply_weather_ui(cached)
        return box

    def _apply_weather_ui(self, data):
        if not self._alive:
            return False
        self.w_icon.set_text(weather_icon_for_code(data.get("code")))
        self.w_loc.set_text(data.get("location", "Weather"))
        self.w_desc.set_text(data.get("desc", ""))
        self.w_temp.set_text(f"{data.get('temp_c', '--')}°C")
        self._w_stats["feels"].set_text(f"{data.get('feels_c', '--')}°C")
        self._w_stats["humidity"].set_text(f"{data.get('humidity', '--')}%")
        self._w_stats["wind"].set_text(f"{data.get('wind', '--')} km/h")
        self._w_stats["uv"].set_text(str(data.get("uv", "--")))

        for c in self._w_forecast_box.get_children():
            self._w_forecast_box.remove(c)
        for day in data.get("forecast") or []:
            fc = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            fc.get_style_context().add_class("center-card")
            d_lbl = Gtk.Label(label=day.get("label", ""), xalign=0.5)
            d_lbl.get_style_context().add_class("stat-label")
            i_lbl = Gtk.Label(label=weather_icon_for_code(day.get("code")), xalign=0.5)
            i_lbl.set_markup(f"<span size='large'>{weather_icon_for_code(day.get('code'))}</span>")
            t_lbl = Gtk.Label(label=f"{day.get('min', '--')}° / {day.get('max', '--')}°", xalign=0.5)
            t_lbl.get_style_context().add_class("stat-value")
            fc.pack_start(d_lbl, False, False, 0)
            fc.pack_start(i_lbl, False, False, 0)
            fc.pack_start(t_lbl, False, False, 0)
            self._w_forecast_box.pack_start(fc, True, True, 0)
        self._w_forecast_box.show_all()
        return False

    def _init_weather(self, force=False):
        cached, fresh = load_cached_weather()
        if cached:
            self._apply_weather_ui(cached)
        if fresh and not force:
            return

        def worker():
            try:
                data = fetch_weather()
                GLib.idle_add(self._apply_weather_ui, data)
            except (OSError, urllib.error.URLError, json.JSONDecodeError, ValueError):
                if not cached:
                    GLib.idle_add(
                        self._apply_weather_ui,
                        {"location": "Weather unavailable", "desc": "Offline"},
                    )

        threading.Thread(target=worker, daemon=True).start()

    # ---- Page 3: Media (Album Art + Controls + Synced Lyrics) ----
    def _build_media_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        top.get_style_context().add_class("center-card")

        self.art_box = Gtk.Box()
        self.art_box.get_style_context().add_class("media-art-box")
        self.art_box.set_size_request(112, 112)
        self.art_box.set_halign(Gtk.Align.CENTER)
        self.art_box.set_valign(Gtk.Align.CENTER)
        top.pack_start(self.art_box, False, False, 0)

        meta_col = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        badge_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.player_badge = Gtk.Label(label="MEDIA")
        self.player_badge.set_ellipsize(Pango.EllipsizeMode.END)
        self.player_badge.set_max_width_chars(18)
        self.player_badge.get_style_context().add_class("media-badge")
        badge_row.pack_start(self.player_badge, False, False, 0)
        meta_col.pack_start(badge_row, False, False, 0)

        self.media_title = ronan_common.MarqueeLabel("No active media player", style_class="media-title")
        meta_col.pack_start(self.media_title, False, False, 0)

        self.media_artist = ronan_common.MarqueeLabel("", style_class="media-artist")
        meta_col.pack_start(self.media_artist, False, False, 0)

        self.media_progress = Gtk.ProgressBar()
        self.media_progress.get_style_context().add_class("media-progress")
        meta_col.pack_end(self.media_progress, False, False, 0)

        time_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        self.media_pos_lbl = Gtk.Label(label="0:00", xalign=0)
        self.media_pos_lbl.get_style_context().add_class("stat-label")
        self.media_dur_lbl = Gtk.Label(label="0:00", xalign=1)
        self.media_dur_lbl.get_style_context().add_class("stat-label")
        time_row.pack_start(self.media_pos_lbl, True, True, 0)
        time_row.pack_end(self.media_dur_lbl, False, False, 0)
        meta_col.pack_end(time_row, False, False, 0)

        top.pack_start(meta_col, True, True, 0)
        box.pack_start(top, False, False, 0)

        # Controls row
        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self._media_buttons = {}
        for key, label, action in (
            ("prev", "󰒮  Prev", "previous"),
            ("play", "󰐎  Play/Pause", "play-pause"),
            ("next", "Next  󰒭", "next"),
        ):
            btn = Gtk.Button(label=label)
            btn.get_style_context().add_class("media-btn")
            btn.connect("clicked", self._media_action, action)
            btns.pack_start(btn, True, True, 0)
            self._media_buttons[key] = btn
        box.pack_start(btns, False, False, 0)

        # Lyrics card
        self.lyrics_scroll = Gtk.ScrolledWindow()
        self.lyrics_scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        self.lyrics_scroll.set_min_content_height(165)
        self.lyrics_scroll.set_max_content_height(185)
        self.lyrics_scroll.get_style_context().add_class("lyrics-card")
        self.lyrics_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        self.lyrics_scroll.add(self.lyrics_box)
        box.pack_start(self.lyrics_scroll, True, True, 0)

        self._set_art_fallback()
        self._set_lyrics_message("Play a track to load lyrics")
        if _LAST_MEDIA_STATE is not None:
            self._apply_media_state(_LAST_MEDIA_STATE)
        return box

    def _set_art_fallback(self):
        for child in self.art_box.get_children():
            self.art_box.remove(child)
        lbl = Gtk.Label(label="󰎇")
        lbl.get_style_context().add_class("media-art-fallback")
        self.art_box.pack_start(lbl, True, True, 0)
        self.art_box.show_all()

    def _set_art_file(self, path):
        if not self._alive:
            return False
        pix = ronan_common.rounded_pixbuf(path, 112, 112, radius=14)
        if pix is None:
            return False
        for child in self.art_box.get_children():
            self.art_box.remove(child)
        img = Gtk.Image.new_from_pixbuf(pix)
        self.art_box.pack_start(img, True, True, 0)
        self.art_box.show_all()
        return False

    def _load_album_art(self, art_url):
        if art_url == self._current_art_url:
            return
        self._current_art_url = art_url
        if not art_url:
            self._set_art_fallback()
            return
        if art_url.startswith("file://"):
            local_path = urllib.parse.unquote(urllib.parse.urlparse(art_url).path)
            if os.path.isfile(local_path):
                self._set_art_file(local_path)
            else:
                self._set_art_fallback()
            return
        if art_url.startswith(("http://", "https://")):
            os.makedirs(ART_CACHE_DIR, exist_ok=True)
            ext = os.path.splitext(urllib.parse.urlparse(art_url).path)[1] or ".img"
            cache_file = os.path.join(
                ART_CACHE_DIR, hashlib.sha1(art_url.encode("utf-8")).hexdigest() + ext
            )
            if os.path.isfile(cache_file):
                self._set_art_file(cache_file)
                return

            def dl():
                try:
                    req = urllib.request.Request(art_url, headers={"User-Agent": "ronan-shell/2.0"})
                    with urllib.request.urlopen(req, timeout=4.0) as resp:
                        data = resp.read()
                    with open(cache_file, "wb") as fh:
                        fh.write(data)
                    GLib.idle_add(self._set_art_file, cache_file)
                except (OSError, urllib.error.URLError):
                    GLib.idle_add(self._set_art_fallback)

            threading.Thread(target=dl, daemon=True).start()
            return
        self._set_art_fallback()

    def _set_lyrics_message(self, msg):
        self._synced_lines = []
        self._lyric_widgets = []
        self._active_lyric_idx = -1
        for child in self.lyrics_box.get_children():
            self.lyrics_box.remove(child)
        lbl = Gtk.Label(label=msg, xalign=0.5)
        lbl.set_line_wrap(True)
        lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        lbl.set_max_width_chars(44)
        lbl.get_style_context().add_class("center-subtitle")
        lbl.set_margin_top(28)
        self.lyrics_box.pack_start(lbl, False, False, 0)
        self.lyrics_box.show_all()

    def _apply_lyrics(self, track_key, data):
        if not self._alive or track_key != self._current_track_key:
            return False
        synced_raw = data.get("synced") or ""
        plain_raw = data.get("plain") or ""
        for child in self.lyrics_box.get_children():
            self.lyrics_box.remove(child)
        self._lyric_widgets = []
        self._synced_lines = []
        self._active_lyric_idx = -1

        if synced_raw:
            self._synced_lines = parse_lrc(synced_raw)
            for _ts, text in self._synced_lines:
                lbl = Gtk.Label(label=text, xalign=0)
                lbl.set_line_wrap(True)
                lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                lbl.set_max_width_chars(44)
                lbl.get_style_context().add_class("lyric-line")
                self.lyrics_box.pack_start(lbl, False, False, 0)
                self._lyric_widgets.append(lbl)
        elif plain_raw:
            for line in plain_raw.splitlines():
                lbl = Gtk.Label(label=line.strip() or " ", xalign=0)
                lbl.set_line_wrap(True)
                lbl.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
                lbl.set_max_width_chars(44)
                lbl.get_style_context().add_class("lyric-line")
                self.lyrics_box.pack_start(lbl, False, False, 0)
        else:
            self._set_lyrics_message("No lyrics available for this track")
            return False

        self.lyrics_box.show_all()
        self._update_position_and_lyrics()
        return False

    def _load_lyrics_async(self, artist, title):
        key = (artist, title)
        if key == self._current_track_key:
            return
        self._current_track_key = key
        self._fallback_elapsed = 0.0
        self._fallback_mono = time.monotonic()
        self._last_raw_pos = None
        self._pos_frozen_ticks = 0
        if not title:
            self._set_lyrics_message("Play a track to load lyrics")
            return
        self._set_lyrics_message("Searching lyrics...")

        def worker():
            data = fetch_lyrics(artist, title)
            GLib.idle_add(self._apply_lyrics, key, data)

        threading.Thread(target=worker, daemon=True).start()

    def _refresh_media_async(self):
        if not self._alive or self._media_busy:
            return False
        if not shutil.which("playerctl"):
            self.media_title.set_text("playerctl not installed")
            for btn in self._media_buttons.values():
                btn.set_sensitive(False)
            return False
        self._media_busy = True

        def worker():
            raw = ronan_common.run_output(
                "playerctl",
                "--all-players",
                "metadata",
                "--format",
                "{{status}}\t{{position}}\t{{playerName}}\t{{artist}}\t{{title}}\t{{mpris:artUrl}}\t{{mpris:length}}",
            )
            state = {"raw": raw}
            if raw:
                parts = (raw.split("\t") + ["", "", "", "", "", "", ""])[:7]
                status, pos_us_s, player_name, artist, title, art_url, length_us = [p.strip() for p in parts]
                raw_pos = None
                try:
                    if pos_us_s:
                        raw_pos = float(pos_us_s) / 1_000_000.0
                except ValueError:
                    raw_pos = None
                try:
                    len_sec = int(length_us) / 1_000_000.0 if length_us else 0.0
                except ValueError:
                    len_sec = 0.0
                state.update(
                    {
                        "status": status,
                        "raw_pos": raw_pos,
                        "player_name": player_name,
                        "artist": artist,
                        "title": title,
                        "art_url": art_url,
                        "len_sec": len_sec,
                    }
                )
            GLib.idle_add(self._on_media_loaded, state)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _on_media_loaded(self, state):
        global _LAST_MEDIA_STATE
        self._media_busy = False
        _LAST_MEDIA_STATE = state
        self._apply_media_state(state)
        return False

    def _apply_media_state(self, state):
        if not self._alive or not state:
            return False
        raw = state.get("raw", "")
        self._media_status = state.get("status", "")
        if not raw:
            self.player_badge.set_text("IDLE")
            self.media_title.set_text("No active media player")
            self.media_artist.set_text("")
            self._media_len_sec = 0.0
            self._fallback_elapsed = 0.0
            self.media_progress.set_fraction(0.0)
            self.media_pos_lbl.set_text("0:00")
            self.media_dur_lbl.set_text("0:00")
            self._load_album_art("")
            self._load_lyrics_async("", "")
            for btn in self._media_buttons.values():
                btn.set_sensitive(False)
            return False

        player_name = state.get("player_name", "")
        artist = state.get("artist", "")
        title = state.get("title", "")
        art_url = state.get("art_url", "")
        status = self._media_status
        self.player_badge.set_text((player_name or "MEDIA").upper())
        self.media_title.set_text(title or "Unknown Title")
        self.media_artist.set_text(artist or "Unknown Artist")
        self._media_buttons["play"].set_label("󰏤  Pause" if status == "Playing" else "󰐊  Play")
        for btn in self._media_buttons.values():
            btn.set_sensitive(True)

        self._media_len_sec = float(state.get("len_sec", 0.0) or 0.0)
        if self._media_len_sec > 0:
            self.media_dur_lbl.set_text(format_seconds(self._media_len_sec))
        else:
            self.media_dur_lbl.set_text("Playing" if status == "Playing" else "Paused")

        self._load_album_art(art_url)
        self._load_lyrics_async(artist, title)
        self._update_position_and_lyrics(raw_pos=state.get("raw_pos"))
        return False

    def _update_position_and_lyrics(self, raw_pos=None):
        now_mono = time.monotonic()
        dt = max(0.0, now_mono - self._fallback_mono)
        self._fallback_mono = now_mono

        if raw_pos is not None and self._last_raw_pos is not None and abs(raw_pos - self._last_raw_pos) > 0.25:
            pos = raw_pos
            self._fallback_elapsed = raw_pos
            self._pos_frozen_ticks = 0
        else:
            if raw_pos is not None and raw_pos >= 1.0 and self._pos_frozen_ticks == 0:
                self._fallback_elapsed = raw_pos
            elif self._media_status == "Playing":
                self._fallback_elapsed += dt
            self._pos_frozen_ticks += 1
            pos = self._fallback_elapsed

        self._last_raw_pos = raw_pos
        self.media_pos_lbl.set_text(format_seconds(pos))
        if self._media_len_sec > 0:
            self.media_progress.set_fraction(max(0.0, min(1.0, pos / self._media_len_sec)))
        elif self._media_status == "Playing":
            self.media_progress.pulse()
        else:
            self.media_progress.set_fraction(0.0)

        if not self._synced_lines or not self._lyric_widgets:
            return
        idx = -1
        for i, (ts, _txt) in enumerate(self._synced_lines):
            if pos >= ts:
                idx = i
            else:
                break
        if idx != self._active_lyric_idx:
            if 0 <= self._active_lyric_idx < len(self._lyric_widgets):
                self._lyric_widgets[self._active_lyric_idx].get_style_context().remove_class("active")
            self._active_lyric_idx = idx
            if 0 <= idx < len(self._lyric_widgets):
                active_lbl = self._lyric_widgets[idx]
                active_lbl.get_style_context().add_class("active")
                alloc = active_lbl.get_allocation()
                vadj = self.lyrics_scroll.get_vadjustment()
                if alloc.height > 0 and vadj is not None:
                    target = max(0.0, alloc.y - vadj.get_page_size() * 0.38)
                    vadj.set_value(min(target, max(0.0, vadj.get_upper() - vadj.get_page_size())))

    def _media_action(self, _btn, action):
        ronan_common.launch_detached(["playerctl", "--all-players", action])
        GLib.timeout_add(260, self._refresh_media_async)

    def _tick_1s(self):
        if not self._alive:
            self._tick_id = 0
            return False
        now = datetime.datetime.now()
        today = now.date()
        self.cal_date_lbl.set_text(format_id_date(today))
        self.cal_time_lbl.set_text(now.strftime("%H:%M:%S"))
        if today != self._cal_last_today:
            self._render_calendar()
        page = PAGES[self._page_idx][0]
        if page == "media":
            self._refresh_media_async()
        elif page == "monitor":
            self._mon_tick += 1
            if self._mon_tick % 2 == 1:
                self._refresh_monitor_async()
        return True

    # ---- Page 4: System Monitor (CPU, GPU, RAM, SSD, Temps & Processes) ----
    def _build_monitor_page(self):
        self._prev_cpu_times = None
        self._prev_gpu_ns = {}
        self._prev_gpu_mono = None
        self._mon_tick = 0
        self._proc_sort = "cpu"
        self._sort_pills = {}

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        grid = Gtk.Grid()
        grid.set_column_spacing(8)
        grid.set_row_spacing(8)
        grid.set_column_homogeneous(True)
        self._mon_cards = {}
        for idx, (key, title) in enumerate(
            (("cpu", "CPU"), ("gpu", "GPU"), ("ram", "RAM"), ("ssd", "SSD"))
        ):
            card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            card.get_style_context().add_class("center-card")
            top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            t_lbl = Gtk.Label(label=title, xalign=0)
            t_lbl.get_style_context().add_class("stat-label")
            v_lbl = Gtk.Label(label="--", xalign=1)
            v_lbl.get_style_context().add_class("stat-value")
            top.pack_start(t_lbl, True, True, 0)
            top.pack_end(v_lbl, False, False, 0)

            sub_lbl = Gtk.Label(label="--", xalign=0)
            sub_lbl.get_style_context().add_class("center-subtitle")
            bar = Gtk.ProgressBar()
            bar.get_style_context().add_class("mon-bar")

            card.pack_start(top, False, False, 0)
            card.pack_start(sub_lbl, False, False, 0)
            card.pack_start(bar, False, False, 0)
            grid.attach(card, idx % 2, idx // 2, 1, 1)
            self._mon_cards[key] = (v_lbl, sub_lbl, bar)
        box.pack_start(grid, False, False, 0)

        # Process sort header
        p_head = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        p_title = Gtk.Label(label="PROCESSES", xalign=0)
        p_title.get_style_context().add_class("center-section")
        p_head.pack_start(p_title, True, True, 0)
        for skey, slabel in (("cpu", "CPU"), ("ram", "RAM"), ("gpu", "GPU")):
            pill = Gtk.Button(label=slabel)
            pill.get_style_context().add_class("sort-pill")
            pill.connect("clicked", self._set_proc_sort, skey)
            p_head.pack_end(pill, False, False, 0)
            self._sort_pills[skey] = pill
        self._update_sort_pills()
        box.pack_start(p_head, False, False, 0)

        proc_card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        proc_card.get_style_context().add_class("center-card")

        col_hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for text, width, xalign in (
            ("NAME", 145, 0.0),
            ("PID", 58, 1.0),
            ("CPU", 56, 1.0),
            ("RAM", 64, 1.0),
            ("GPU", 56, 1.0),
        ):
            lbl = Gtk.Label(label=text, xalign=xalign)
            lbl.set_size_request(width, -1)
            lbl.get_style_context().add_class("proc-hdr")
            col_hdr.pack_start(lbl, text == "NAME", text == "NAME", 0)
        proc_card.pack_start(col_hdr, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(175)
        scroll.set_max_content_height(195)
        self._proc_list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        scroll.add(self._proc_list)
        proc_card.pack_start(scroll, True, True, 0)
        box.pack_start(proc_card, True, True, 0)

        if _LAST_MONITOR_STATE is not None:
            self._apply_monitor_state(_LAST_MONITOR_STATE)
        return box

    def _update_sort_pills(self):
        for k, pill in self._sort_pills.items():
            ctx = pill.get_style_context()
            if k == self._proc_sort:
                ctx.add_class("active")
            else:
                ctx.remove_class("active")

    def _set_proc_sort(self, _btn, key):
        self._proc_sort = key
        self._update_sort_pills()
        if self._last_mon_snap is not None:
            self._apply_monitor_state(self._last_mon_snap)
        self._refresh_monitor_async()

    @staticmethod
    def _read_hwmon_temps():
        temps = {}
        for h in sorted(os.listdir("/sys/class/hwmon")) if os.path.isdir("/sys/class/hwmon") else []:
            base = os.path.join("/sys/class/hwmon", h)
            try:
                with open(os.path.join(base, "name"), "r", encoding="utf-8") as fh:
                    name = fh.read().strip()
                with open(os.path.join(base, "temp1_input"), "r", encoding="utf-8") as fh:
                    val_c = int(fh.read().strip()) / 1000.0
                temps[name] = val_c
            except (OSError, ValueError):
                pass
        return temps

    def _read_cpu_pct(self):
        try:
            with open("/proc/stat", "r", encoding="utf-8") as fh:
                parts = [int(x) for x in fh.readline().split()[1:8]]
            idle = parts[3] + parts[4]
            total = sum(parts)
            if self._prev_cpu_times is None:
                self._prev_cpu_times = (idle, total)
                return 0.0
            prev_idle, prev_total = self._prev_cpu_times
            self._prev_cpu_times = (idle, total)
            d_total = max(1, total - prev_total)
            d_idle = max(0, idle - prev_idle)
            return max(0.0, min(100.0, 100.0 * (d_total - d_idle) / d_total))
        except (OSError, ValueError, IndexError):
            return 0.0

    @staticmethod
    def _read_gpu_pct():
        import glob as _glob
        for p in sorted(_glob.glob("/sys/class/drm/card*/device/gpu_busy_percent")):
            try:
                with open(p, "r", encoding="utf-8") as fh:
                    return float(fh.read().strip())
            except (OSError, ValueError):
                pass
        return 0.0

    def _read_proc_gpu_pct(self, pids):
        now = time.monotonic()
        dt = (now - self._prev_gpu_mono) if self._prev_gpu_mono is not None else 0.0
        self._prev_gpu_mono = now
        cur_ns = {}
        out = {}
        for pid in pids:
            fd_dir = f"/proc/{pid}/fdinfo"
            if not os.path.isdir(fd_dir):
                continue
            clients = {}
            try:
                for fn in os.listdir(fd_dir):
                    try:
                        with open(os.path.join(fd_dir, fn), "r", encoding="utf-8", errors="ignore") as fh:
                            txt = fh.read()
                        if "drm-engine-gfx:" not in txt:
                            continue
                        cid = None
                        gfx_ns = 0
                        for ln in txt.splitlines():
                            if ln.startswith("drm-client-id:"):
                                cid = ln.split(":", 1)[1].strip()
                            elif ln.startswith("drm-engine-gfx:"):
                                gfx_ns = int(ln.split(":", 1)[1].strip().split()[0])
                        clients[cid or fn] = gfx_ns
                    except (OSError, ValueError):
                        pass
            except OSError:
                pass
            if clients:
                total_ns = sum(clients.values())
                cur_ns[pid] = total_ns
                if dt > 0.1 and pid in self._prev_gpu_ns:
                    delta = max(0, total_ns - self._prev_gpu_ns[pid])
                    out[pid] = min(100.0, 100.0 * delta / (dt * 1_000_000_000.0))
                else:
                    out[pid] = 0.0
        self._prev_gpu_ns = cur_ns
        return out

    def _refresh_monitor_async(self):
        if not self._alive or self._mon_busy:
            return False
        self._mon_busy = True

        def worker():
            temps = self._read_hwmon_temps()
            cpu_temp = temps.get("k10temp") or temps.get("coretemp") or temps.get("acpitz")
            gpu_temp = temps.get("amdgpu")
            ssd_temp = temps.get("nvme")

            cpu_pct = self._read_cpu_pct()
            gpu_pct = self._read_gpu_pct()

            mem_total_kb = mem_avail_kb = 0
            try:
                with open("/proc/meminfo", "r", encoding="utf-8") as fh:
                    for line in fh:
                        if line.startswith("MemTotal:"):
                            mem_total_kb = int(line.split()[1])
                        elif line.startswith("MemAvailable:"):
                            mem_avail_kb = int(line.split()[1])
            except (OSError, ValueError):
                pass
            mem_used_gb = max(0, mem_total_kb - mem_avail_kb) / (1024 * 1024)
            mem_tot_gb = max(1, mem_total_kb) / (1024 * 1024)
            mem_pct = 100.0 * mem_used_gb / mem_tot_gb

            du = shutil.disk_usage("/")
            ssd_used_gb = du.used / (1024 ** 3)
            ssd_tot_gb = max(1, du.total) / (1024 ** 3)
            ssd_pct = 100.0 * du.used / max(1, du.total)

            ps_out = ronan_common.run_output("ps", "-eo", "pid=,comm=,%cpu=,rss=")
            rows = []
            for ln in ps_out.splitlines():
                parts = ln.split()
                if len(parts) < 4:
                    continue
                try:
                    pid = int(parts[0])
                    comm = parts[1]
                    cpu_v = float(parts[2])
                    rss_mb = int(parts[3]) / 1024.0
                    rows.append({"pid": pid, "name": comm, "cpu": cpu_v, "ram": rss_mb})
                except ValueError:
                    pass

            top_cpu_pids = {r["pid"] for r in sorted(rows, key=lambda x: x["cpu"], reverse=True)[:22]}
            top_ram_pids = {r["pid"] for r in sorted(rows, key=lambda x: x["ram"], reverse=True)[:22]}
            probe_pids = sorted(top_cpu_pids | top_ram_pids | set(self._prev_gpu_ns.keys()))
            gpu_map = self._read_proc_gpu_pct(probe_pids)
            for r in rows:
                r["gpu"] = gpu_map.get(r["pid"], None)

            snap = {
                "cpu_pct": cpu_pct,
                "cpu_temp": cpu_temp,
                "gpu_pct": gpu_pct,
                "gpu_temp": gpu_temp,
                "mem_used_gb": mem_used_gb,
                "mem_tot_gb": mem_tot_gb,
                "mem_pct": mem_pct,
                "ssd_used_gb": ssd_used_gb,
                "ssd_tot_gb": ssd_tot_gb,
                "ssd_pct": ssd_pct,
                "ssd_temp": ssd_temp,
                "rows": rows,
            }
            GLib.idle_add(self._on_monitor_loaded, snap)

        threading.Thread(target=worker, daemon=True).start()
        return False

    def _on_monitor_loaded(self, snap):
        global _LAST_MONITOR_STATE
        self._mon_busy = False
        _LAST_MONITOR_STATE = snap
        self._apply_monitor_state(snap)
        return False

    def _apply_monitor_state(self, snap):
        if not self._alive or not snap:
            return False
        self._last_mon_snap = snap

        cpu_pct = snap["cpu_pct"]
        cpu_temp = snap["cpu_temp"]
        v_lbl, s_lbl, bar = self._mon_cards["cpu"]
        v_lbl.set_text(f"{cpu_pct:.0f}%")
        s_lbl.set_text(f"Temp: {cpu_temp:.1f}°C" if cpu_temp is not None else "Temp: --")
        bar.set_fraction(max(0.0, min(1.0, cpu_pct / 100.0)))

        gpu_pct = snap["gpu_pct"]
        gpu_temp = snap["gpu_temp"]
        v_lbl, s_lbl, bar = self._mon_cards["gpu"]
        v_lbl.set_text(f"{gpu_pct:.0f}%")
        s_lbl.set_text(f"Temp: {gpu_temp:.1f}°C" if gpu_temp is not None else "Temp: --")
        bar.set_fraction(max(0.0, min(1.0, gpu_pct / 100.0)))

        mem_pct = snap["mem_pct"]
        v_lbl, s_lbl, bar = self._mon_cards["ram"]
        v_lbl.set_text(f"{mem_pct:.0f}%")
        s_lbl.set_text(f"{snap['mem_used_gb']:.1f} / {snap['mem_tot_gb']:.1f} GiB")
        bar.set_fraction(max(0.0, min(1.0, mem_pct / 100.0)))

        ssd_pct = snap["ssd_pct"]
        ssd_temp = snap["ssd_temp"]
        v_lbl, s_lbl, bar = self._mon_cards["ssd"]
        v_lbl.set_text(f"{ssd_pct:.0f}%")
        t_part = f" · {ssd_temp:.0f}°C" if ssd_temp is not None else ""
        s_lbl.set_text(f"{snap['ssd_used_gb']:.0f} / {snap['ssd_tot_gb']:.0f} GiB{t_part}")
        bar.set_fraction(max(0.0, min(1.0, ssd_pct / 100.0)))

        rows = list(snap["rows"])
        if self._proc_sort == "ram":
            rows.sort(key=lambda r: r["ram"], reverse=True)
        elif self._proc_sort == "gpu":
            rows.sort(key=lambda r: (r["gpu"] if r["gpu"] is not None else -1.0), reverse=True)
        else:
            rows.sort(key=lambda r: r["cpu"], reverse=True)

        for c in self._proc_list.get_children():
            self._proc_list.remove(c)

        for r in rows[:18]:
            row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
            row_box.get_style_context().add_class("proc-row")
            ram_str = f"{r['ram']/1024:.1f}G" if r["ram"] >= 1024 else f"{r['ram']:.0f}M"
            gpu_str = f"{r['gpu']:.1f}%" if r["gpu"] is not None else "-"
            for val, width, xalign, muted in (
                (r["name"], 145, 0.0, False),
                (str(r["pid"]), 58, 1.0, True),
                (f"{r['cpu']:.1f}%", 56, 1.0, False),
                (ram_str, 64, 1.0, False),
                (gpu_str, 56, 1.0, r["gpu"] is None),
            ):
                lbl = Gtk.Label(label=val, xalign=xalign)
                lbl.set_size_request(width, -1)
                if width == 145:
                    lbl.set_ellipsize(Pango.EllipsizeMode.END)
                    lbl.set_max_width_chars(18)
                if muted:
                    lbl.get_style_context().add_class("proc-muted")
                row_box.pack_start(lbl, width == 145, width == 145, 0)
            self._proc_list.pack_start(row_box, False, False, 0)
        self._proc_list.show_all()
        return False

    # ---- Page 4: Wallpapers ----
    def _build_wallpapers_page(self):
        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        add_dir_btn = Gtk.Button(label="󰉋  Add Folder...")
        add_dir_btn.get_style_context().add_class("media-btn")
        add_dir_btn.connect("clicked", self._pick_wallpaper_folder)
        bar.pack_start(add_dir_btn, True, True, 0)

        pick_file_btn = Gtk.Button(label="󰸉  Pick Image...")
        pick_file_btn.get_style_context().add_class("media-btn")
        pick_file_btn.connect("clicked", self._pick_wallpaper_file)
        bar.pack_start(pick_file_btn, True, True, 0)
        outer.pack_start(bar, False, False, 0)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(260)
        scroll.set_max_content_height(300)

        self.wp_flow = Gtk.FlowBox()
        self.wp_flow.set_valign(Gtk.Align.START)
        self.wp_flow.set_homogeneous(True)
        self.wp_flow.set_min_children_per_line(3)
        self.wp_flow.set_max_children_per_line(3)
        self.wp_flow.set_column_spacing(8)
        self.wp_flow.set_row_spacing(8)
        self.wp_flow.set_selection_mode(Gtk.SelectionMode.NONE)
        scroll.add(self.wp_flow)
        outer.pack_start(scroll, True, True, 0)
        return outer

    def _reload_wallpapers(self):
        self._wall_buttons.clear()
        for child in self.wp_flow.get_children():
            self.wp_flow.remove(child)

        wallpapers = discover_wallpapers(36)
        current = os.path.realpath(ronan_common.get_current_wallpaper() or "")
        uncached = []
        for path in wallpapers:
            btn = Gtk.Button()
            btn.set_tooltip_text(path)
            btn.get_style_context().add_class("wall-thumb")
            if current and os.path.realpath(path) == current:
                btn.get_style_context().add_class("active")
            try:
                mtime = os.stat(path).st_mtime_ns
            except OSError:
                mtime = 0
            ckey = (path, mtime)
            cached_pix = _WALL_THUMB_CACHE.get(ckey)
            if cached_pix is not None:
                btn.add(Gtk.Image.new_from_pixbuf(cached_pix))
            else:
                placeholder = Gtk.Box()
                placeholder.set_size_request(114, 66)
                btn.add(placeholder)
                uncached.append((path, ckey))
            btn.connect("clicked", self._select_wallpaper, path)
            self.wp_flow.add(btn)
            self._wall_buttons[path] = btn
        self.wp_flow.show_all()

        if uncached:
            def load_thumbs():
                for path, ckey in uncached:
                    if not self._alive:
                        return
                    pix = ronan_common.rounded_pixbuf(path, 114, 66, radius=9)
                    if pix is not None:
                        _WALL_THUMB_CACHE[ckey] = pix
                        GLib.idle_add(self._set_thumb, path, pix)

            threading.Thread(target=load_thumbs, daemon=True).start()

    def _pick_wallpaper_folder(self, _btn):
        if self._set_backdrop_visible is not None:
            self._set_backdrop_visible(False)
        dlg = Gtk.FileChooserDialog(
            title="Choose Wallpaper Folder",
            parent=self,
            action=Gtk.FileChooserAction.SELECT_FOLDER,
        )
        dlg.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        dlg.set_current_folder(os.path.expanduser("~"))
        resp = dlg.run()
        folder = dlg.get_filename() if resp == Gtk.ResponseType.OK else None
        dlg.destroy()
        if self._set_backdrop_visible is not None:
            self._set_backdrop_visible(True)
        if folder:
            ronan_common.add_wallpaper_dir(folder)
            self._reload_wallpapers()

    def _pick_wallpaper_file(self, _btn):
        if self._set_backdrop_visible is not None:
            self._set_backdrop_visible(False)
        dlg = Gtk.FileChooserDialog(
            title="Pick Wallpaper Image",
            parent=self,
            action=Gtk.FileChooserAction.OPEN,
        )
        dlg.add_buttons(
            Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL,
            Gtk.STOCK_OPEN, Gtk.ResponseType.OK,
        )
        flt = Gtk.FileFilter()
        flt.set_name("Images (PNG, JPG, WEBP)")
        for pat in ("*.png", "*.jpg", "*.jpeg", "*.webp", "*.PNG", "*.JPG", "*.JPEG", "*.WEBP"):
            flt.add_pattern(pat)
        dlg.add_filter(flt)
        dlg.set_current_folder(os.path.expanduser("~/Pictures"))
        resp = dlg.run()
        chosen = dlg.get_filename() if resp == Gtk.ResponseType.OK else None
        dlg.destroy()
        if self._set_backdrop_visible is not None:
            self._set_backdrop_visible(True)
        if chosen and os.path.isfile(chosen):
            ronan_common.add_wallpaper_dir(os.path.dirname(chosen))
            threading.Thread(target=ronan_common.apply_wallpaper, args=(chosen,), daemon=True).start()
            GLib.timeout_add(300, lambda: (self._reload_wallpapers(), False)[1])

    def _set_thumb(self, path, pix):
        if not self._alive:
            return False
        btn = self._wall_buttons.get(path)
        if btn is None:
            return False
        child = btn.get_child()
        if child is not None:
            btn.remove(child)
        img = Gtk.Image.new_from_pixbuf(pix)
        btn.add(img)
        img.show()
        return False

    def _select_wallpaper(self, clicked_btn, path):
        for btn in self._wall_buttons.values():
            btn.get_style_context().remove_class("active")
        clicked_btn.get_style_context().add_class("active")
        threading.Thread(target=ronan_common.apply_wallpaper, args=(path,), daemon=True).start()


def main():
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--page", default="calendar")
    args, _ = parser.parse_known_args()

    lock = ronan_common.acquire_popup_lock("center")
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
                windows["popup"], windows["popup"].anim_widget, destroy_all, 130
            )
        else:
            destroy_all()

    ronan_common.install_sigterm_quit(close_all)

    backdrop = ronan_common.make_dismiss_backdrop(close_all)

    def set_backdrop_visible(visible):
        if visible:
            backdrop.show_all()
        else:
            backdrop.hide()

    popup = CenterPopup(close_all, initial_page=args.page, set_backdrop_visible=set_backdrop_visible)
    windows["backdrop"] = backdrop
    windows["popup"] = popup
    popup.connect("destroy", lambda *_: destroy_all())

    backdrop.show_all()
    ronan_common.animate_popup_open(popup, popup.anim_widget, 160)
    Gtk.main()
    lock.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
