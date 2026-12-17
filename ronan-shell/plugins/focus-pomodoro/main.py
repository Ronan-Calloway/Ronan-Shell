#!/usr/bin/python3
import json, os, sys, time
STATE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}"), "ronan-shell", "pomo.json")
WORK_SEC = 25 * 60

def load():
    try:
        with open(STATE, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return {"running": False, "remain": WORK_SEC, "ts": time.time()}

def save(st):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(st, fh)

st = load()
now = time.time()
if st.get("running"):
    elapsed = max(0, now - float(st.get("ts", now)))
    st["remain"] = max(0, int(st.get("remain", WORK_SEC) - elapsed))
    st["ts"] = now
    if st["remain"] <= 0:
        st["running"] = False

if "--toggle" in sys.argv:
    if st["remain"] <= 0:
        st["remain"] = WORK_SEC
    st["running"] = not st.get("running", False)
    st["ts"] = now
    save(st)
    sys.exit(0)
if "--reset" in sys.argv:
    save({"running": False, "remain": WORK_SEC, "ts": now})
    sys.exit(0)

save(st)
m, s = divmod(int(st["remain"]), 60)
prefix = "󰔟" if st.get("running") else "󰏤"
tip = "Pomodoro running (click pause, right-click reset)" if st.get("running") else "Pomodoro paused (click start)"
print(json.dumps({"text": f"{prefix} {m:02d}:{s:02d}", "tooltip": tip}))
