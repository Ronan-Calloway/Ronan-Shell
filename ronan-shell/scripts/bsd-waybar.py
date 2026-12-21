#!/usr/bin/python3
"""Lightweight Waybar JSON provider for BSD Apps (bsdctl FreeBSD WSL2-style VM)."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bsd_common


def main():
    vertical = "--vertical" in sys.argv
    lbl = "\nBSD" if vertical else "  BSD"
    if not bsd_common.BSDCTL_BIN or not os.path.exists(bsd_common.BSDCTL_BIN):
        print(json.dumps({"text": lbl, "class": "stopped", "tooltip": "bsdctl not found"}))
        return

    instances = bsd_common.list_bsd_instances()
    if not instances:
        print(json.dumps({
            "text": lbl,
            "class": "stopped",
            "tooltip": "FreeBSD (bsdctl)\nNo instances configured",
        }))
        return

    running = [vm for vm in instances if vm.get("running")]
    lines = ["FreeBSD Apps (bsdctl · X11 seamless)"]
    for vm in instances:
        dot = "●" if vm["running"] else "○"
        star = "*" if vm.get("default") else ""
        lines.append(
            f"{dot} {vm['name']}{star} · {vm['state']} · {vm['ssh']} · {vm['cpus']} vCPU / {vm['mem_mib']} MiB"
        )
    lines.append("Click to open hierarchical BSD Apps menu")

    print(json.dumps({
        "text": lbl,
        "class": "running" if running else "stopped",
        "tooltip": "\n".join(lines),
    }))


if __name__ == "__main__":
    main()

