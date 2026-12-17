#!/usr/bin/python3
"""Lightweight Waybar JSON provider for Hermes Agent status."""
import json
import os
import re
import sys

HERMES_DIR = os.path.expanduser("~/.hermes")
GATEWAY_STATE = os.path.join(HERMES_DIR, "gateway_state.json")
CONFIG_YAML = os.path.join(HERMES_DIR, "config.yaml")


def read_gateway_status():
    if not os.path.isfile(GATEWAY_STATE):
        return False, "stopped"
    try:
        with open(GATEWAY_STATE, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        state = str(data.get("gateway_state", "stopped"))
        pid = data.get("pid")
        alive = bool(pid and os.path.isdir(f"/proc/{pid}"))
        return (alive and state == "running"), state
    except (OSError, ValueError):
        return False, "unknown"


def read_model_info():
    model = "unknown"
    provider = ""
    if not os.path.isfile(CONFIG_YAML):
        return model, provider
    in_model = False
    try:
        with open(CONFIG_YAML, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if re.match(r"^model:\s*$", line):
                    in_model = True
                    continue
                if in_model:
                    if line and not line[0].isspace() and not line.startswith("#"):
                        break
                    m_def = re.match(r'^\s+default:\s*["\']?([^"\'#\n]+)', line)
                    if m_def:
                        model = m_def.group(1).strip()
                    m_prov = re.match(r'^\s+provider:\s*["\']?([^"\'#\n]+)', line)
                    if m_prov:
                        provider = m_prov.group(1).strip()
    except OSError:
        pass
    return model, provider


def main():
    running, state = read_gateway_status()
    model, provider = read_model_info()
    dot = "●" if running else "○"
    text = f"󰚩\n{dot}" if "--vertical" in sys.argv else f"󰚩  Hermes {dot}"
    tip = (
        f"Hermes Companion\n"
        f"Gateway: {state}\n"
        f"Model: {model}" + (f" ({provider})" if provider else "") + "\n"
        f"Click: Toggle 2D Companion &amp; Chat"
    )
    print(json.dumps({"text": text, "tooltip": tip, "class": "running" if running else "stopped"}))


if __name__ == "__main__":
    main()

