#!/usr/bin/python3
"""Audio mixer probe for the native Quickshell quick settings panel.

Prints a single-line JSON object with the default sink/source volume strings
(wpctl format) and every per-application sink input (pactl format).
"""
import json
import shutil
import subprocess


def _run(cmd, timeout=2.5):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def main():
    out_raw = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"]) if shutil.which("wpctl") else ""
    mic_raw = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SOURCE@"]) if shutil.which("wpctl") else ""

    apps = []
    if shutil.which("pactl"):
        raw = _run(["pactl", "--format=json", "list", "sink-inputs"])
        if raw:
            try:
                parsed = json.loads(raw)
            except json.JSONDecodeError:
                parsed = []
            if isinstance(parsed, list):
                for si in parsed:
                    if not isinstance(si, dict):
                        continue
                    idx = si.get("index")
                    if idx is None:
                        continue
                    props = si.get("properties") or {}
                    app_name = props.get("application.name") or props.get("node.name") or f"Stream #{idx}"
                    media_name = props.get("media.name") or ""
                    muted = bool(si.get("mute", False))
                    vol_dict = si.get("volume") or {}
                    pcts = []
                    if isinstance(vol_dict, dict):
                        for ch in vol_dict.values():
                            if not isinstance(ch, dict):
                                continue
                            vp = str(ch.get("value_percent", "")).rstrip("%").strip()
                            if vp:
                                try:
                                    pcts.append(int(round(float(vp))))
                                except ValueError:
                                    pass
                    pct = max(0, min(200, int(round(sum(pcts) / len(pcts))) if pcts else 100))
                    apps.append(
                        {
                            "index": idx,
                            "app": str(app_name),
                            "media": str(media_name),
                            "pct": pct,
                            "muted": muted,
                        }
                    )

    print(json.dumps({"out": out_raw.strip(), "mic": mic_raw.strip(), "apps": apps[:24]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
