#!/usr/bin/env python3
"""Stream 24-bar cava spectrum levels as JSON lines for Quickshell widgets."""

import json
import os
import shutil
import subprocess
import sys
import tempfile


def main():
    if not shutil.which("cava"):
        sys.exit(0)

    cfg = (
        "[general]\n"
        "bars = 24\n"
        "framerate = 24\n"
        "autosens = 1\n"
        "[output]\n"
        "method = raw\n"
        "raw_target = /dev/stdout\n"
        "data_format = ascii\n"
        "ascii_max_range = 100\n"
        "[smoothing]\n"
        "monstercat = 1\n"
    )
    fd, conf_path = tempfile.mkstemp(prefix="qs-cava-", suffix=".conf")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(cfg)
        proc = subprocess.Popen(
            ["cava", "-p", conf_path],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            bufsize=1,
        )
        for line in proc.stdout:
            vals = [int(x) for x in line.strip().rstrip(";").split(";") if x.isdigit()]
            if len(vals) == 24:
                print(json.dumps(vals, separators=(",", ":")), flush=True)
    except (KeyboardInterrupt, BrokenPipeError):
        pass
    finally:
        try:
            os.remove(conf_path)
        except OSError:
            pass


if __name__ == "__main__":
    main()

