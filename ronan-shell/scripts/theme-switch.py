#!/usr/bin/python3
"""CLI helper & Niri shortcut target for switching Ronan Shell themes."""
import argparse
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ronan_common
import ronan_theme


def main():
    parser = argparse.ArgumentParser(description="Switch or inspect Ronan Shell themes.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--next", action="store_true", help="Cycle to the next theme")
    group.add_argument("--prev", action="store_true", help="Cycle to the previous theme")
    group.add_argument("--set", dest="theme_id", metavar="ID", help="Apply a specific theme ID")
    group.add_argument("--by-wallpaper", dest="wallpaper_path", metavar="PATH", help="Apply the theme paired with a wallpaper")
    group.add_argument("--list", action="store_true", help="List available themes")
    group.add_argument("--current", action="store_true", help="Print active theme ID")
    parser.add_argument("--no-wallpaper", action="store_true", help="Do not switch wallpaper")
    parser.add_argument("--no-notify", action="store_true", help="Suppress desktop notification")

    args = parser.parse_args()
    sync_wp = False if args.no_wallpaper else None
    notify = not args.no_notify

    if args.list:
        cur = ronan_theme.get_active_theme_id()
        for t in ronan_theme.list_themes():
            mark = "*" if t["id"] == cur else " "
            print(f"{mark} {t['id']:18s} {t['name']:18s} — {t.get('description', '')}")
        return 0

    if args.current:
        print(ronan_theme.get_active_theme_id())
        return 0

    try:
        if args.wallpaper_path:
            wp_path = os.path.expanduser(args.wallpaper_path)
            tid = ronan_theme.find_theme_by_wallpaper(wp_path)
            if tid:
                t = ronan_theme.apply_theme(tid, sync_wallpaper=True, notify=notify)
            else:
                if os.path.isfile(wp_path):
                    ronan_common.apply_wallpaper(wp_path)
                    ronan_theme.sync_palette_from_wallpaper(wp_path)
                    if notify and shutil.which("notify-send"):
                        subprocess.Popen(
                            ["notify-send", "-a", "Ronan Shell", "-u", "low", "-t", "2000", "Wallpaper Changed", os.path.basename(wp_path)],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
                t = None
        elif args.prev:
            t = ronan_theme.cycle_theme(direction=-1, sync_wallpaper=sync_wp, notify=notify)
        elif args.theme_id:
            t = ronan_theme.apply_theme(args.theme_id, sync_wallpaper=sync_wp, notify=notify)
        else:
            t = ronan_theme.cycle_theme(direction=1, sync_wallpaper=sync_wp, notify=notify)
    except ValueError as err:
        print(f"Error: {err}", file=sys.stderr)
        return 1

    if t:
        print(f"Applied theme: {t['id']} ({t['name']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
