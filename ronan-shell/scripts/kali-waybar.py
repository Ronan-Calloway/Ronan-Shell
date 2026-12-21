#!/usr/bin/python3
"""Lightweight Waybar JSON provider for the dedicated Kali Linux Tools launcher pill."""
import glob
import json
import os
import sys


APPS_DIR = os.path.expanduser("~/.local/share/applications")


def main():
    vertical = "--vertical" in sys.argv
    lbl = "\uf327\nKali" if vertical else "\uf327  Kali"

    apps = glob.glob(os.path.join(APPS_DIR, "kali-db-app-*.desktop"))
    clis = glob.glob(os.path.join(APPS_DIR, "kali-db-cli-*.desktop"))
    total = len(apps) + len(clis)

    if total > 0:
        cls = "running"
        tip = (
            f"Kali Linux Tools ({total} tools synced: {len(apps)} menu + {len(clis)} CLI)\n"
            "Click to open hierarchical Kali menu"
        )
    else:
        cls = "stopped"
        tip = "Kali Linux Tools (Placeholder)\nRun kali-menu-sync inside Kali to populate tools"

    print(json.dumps({"text": lbl, "class": cls, "tooltip": tip}))


if __name__ == "__main__":
    main()

