#!/usr/bin/env bash
# Safely remove BlackArch tools and unused dependencies while preserving [blackarch] repo, menus, yay, and wine.
set -euo pipefail

DRY_RUN=0
if [ "${1:-}" = "--dry-run" ]; then
    DRY_RUN=1
elif [ "$#" -gt 0 ]; then
    echo "Usage: $0 [--dry-run]" >&2
    exit 2
fi

mapfile -t TARGET_PKGS < <(python3 -c '
import subprocess

qi = subprocess.check_output(["pacman", "-Qi"], text=True)
req_by = {}
groups_of = {}
cur = None
for line in qi.splitlines():
    if line.startswith("Name            :"):
        cur = line.split(":", 1)[1].strip()
        req_by[cur] = []
        groups_of[cur] = []
    elif cur and line.startswith("Groups          :"):
        g = line.split(":", 1)[1].strip()
        groups_of[cur] = [] if g == "None" else g.split()
    elif cur and line.startswith("Required By     :"):
        r = line.split(":", 1)[1].strip()
        req_by[cur] = [] if r == "None" else r.split()

sl_ba = subprocess.check_output(["pacman", "-Sl", "blackarch"], text=True)
ba_repo_inst = {
    line.split()[1]
    for line in sl_ba.splitlines()
    if len(line.split()) >= 4 and line.split()[3] == "[installed]"
}

official_all = set()
for repo in ("core", "extra", "multilib"):
    out = subprocess.check_output(["pacman", "-Sl", repo], text=True)
    for line in out.splitlines():
        parts = line.split()
        if len(parts) >= 2:
            official_all.add(parts[1])

keep = {
    "blackarch-keyring",
    "blackarch-menus",
    "blackarch-mirrorlist",
    "yay",
    "wine",
    "wine-gecko",
    "wine-mono",
    "java21-openjfx-bin",
}
ba_grouped = {p for p, gs in groups_of.items() if any(g.startswith("blackarch") for g in gs)}
candidates = (ba_grouped | (ba_repo_inst - official_all)) - keep

changed = True
while changed:
    changed = False
    for p in list(candidates):
        ext = [r for r in req_by.get(p, []) if r not in candidates]
        if ext:
            candidates.remove(p)
            changed = True

for p in sorted(candidates):
    print(p)
')

if [ "${#TARGET_PKGS[@]}" -eq 0 ]; then
    echo "Tidak ada paket tool BlackArch yang terpasang untuk dihapus."
    exit 0
fi

if [ "$DRY_RUN" -eq 1 ]; then
    PLAN_PKGS="$(pacman -Rs --print --print-format '%n|%s' "${TARGET_PKGS[@]}")"
    python3 -c '
import sys
lines = [l for l in sys.stdin.read().splitlines() if "|" in l]
names = [l.split("|", 1)[0] for l in lines]
total_bytes = sum(int(l.split("|", 1)[1]) for l in lines)
protected = {"blackarch-keyring", "blackarch-menus", "yay", "niri", "waybar", "kitty", "firefox", "pipewire", "podman", "distrobox", "purescript-bin"}
hits = sorted(protected & set(names))
print(f"DRY_RUN_COUNT={len(names)}")
print(f"DRY_RUN_GIB={total_bytes / (1024**3):.2f}")
print(f"PROTECTED_HITS={hits}")
for p in ("wine", "wine-gecko", "wine-mono", "zsh"):
    if p in names:
        print(f"ASDEPS_NOTE={p}")
' <<<"$PLAN_PKGS"
    exit 0
fi

echo "==> Melindungi Wine agar tetap terpasang..."
for wp in wine wine-gecko wine-mono; do
    if pacman -Qq "$wp" >/dev/null 2>&1; then
        sudo pacman -D --asexplicit "$wp" >/dev/null
    fi
done

echo "==> Menghapus ${#TARGET_PKGS[@]} paket tool BlackArch + dependensi yang tidak lagi terpakai..."
sudo pacman -Rns "${TARGET_PKGS[@]}"

if command -v update-desktop-database >/dev/null 2>&1; then
    sudo update-desktop-database /usr/share/applications || true
    update-desktop-database "$HOME/.local/share/applications" || true
fi

echo "==> Selesai! Repo [blackarch] (/etc/pacman.conf), blackarch-keyring, blackarch-menus, yay, dan wine tetap dipertahankan."

