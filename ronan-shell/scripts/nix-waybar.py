#!/usr/bin/python3
"""Lightweight Waybar JSON provider for NixApps (NixOS systemd-nspawn container)."""
import json
import shutil
import subprocess
import sys


def get_nixos_status(machine="nixos"):
    if not shutil.which("machinectl"):
        return False, "", "machinectl not found"
    try:
        res = subprocess.run(
            ["machinectl", "show", machine, "--property=State,OSRelease,Addresses"],
            text=True,
            capture_output=True,
            timeout=3,
        )
        if res.returncode == 0 and res.stdout.strip():
            props = {}
            for line in res.stdout.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    props[k.strip()] = v.strip()
            running = props.get("State", "").lower() == "running"
            addrs = props.get("Addresses", "").strip()
            return running, addrs, ""
    except (OSError, subprocess.SubprocessError):
        pass
    return False, "", ""


def main():
    vertical = "--vertical" in sys.argv
    lbl = "\nNix" if vertical else "  Nix"
    running, addrs, err = get_nixos_status("nixos")
    if err:
        print(json.dumps({"text": lbl, "class": "stopped", "tooltip": err}))
        return

    if running:
        ip_line = f"  ·  {addrs.split()[0]}" if addrs else ""
        tooltip = f"NixOS Container (systemd-nspawn)\n● Running{ip_line}\nClick to open NixApps"
        print(json.dumps({"text": lbl, "class": "running", "tooltip": tooltip}))
    else:
        tooltip = "NixOS Container (systemd-nspawn)\n○ Stopped\nClick to start or open NixApps"
        print(json.dumps({"text": lbl, "class": "stopped", "tooltip": tooltip}))


if __name__ == "__main__":
    main()

