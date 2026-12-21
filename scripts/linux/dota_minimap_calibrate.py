"""Fit world position -> minimap pixel for the hands (rung 0c minimap path, S-12).

LOCAL BOT LOBBIES ONLY. Needs MIRX_DOTA_LOCAL_LOBBY=1, the coach running (hero position from the
creep feed) and a running (not paused) match. Right-clicks two or three minimap points, waits for
the hero to stop, and fits px = ax*wx + bx, py = ay*wy + by. Writes runs/dota/hands_calibration.json
under "1600x900"/"minimap".

    MIRX_DOTA_LOCAL_LOBBY=1 .venv/bin/python scripts/linux/dota_minimap_calibrate.py 60,760 140,840
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota.live import make_dota_sender  # noqa: E402
from mirx.dota.screen_map import fit_minimap, world_to_minimap  # noqa: E402

OUT = ROOT / "runs" / "dota" / "hands_calibration.json"


COACH_URL = os.environ.get("MIRX_COACH_URL", "http://127.0.0.1:8780").rstrip("/")


def hero_xy():
    try:
        d = json.load(urllib.request.urlopen(COACH_URL + "/status", timeout=3))
        h = (d.get("creeps") or {}).get("hero") or {}
        if h.get("x") is None:
            return None
        return float(h["x"]), float(h["y"])
    except Exception:  # noqa: BLE001
        return None


def wait_still(timeout=35.0):
    last, still, t0 = None, 0, time.time()
    while time.time() - t0 < timeout:
        p = hero_xy()
        if p is not None and last is not None and abs(p[0] - last[0]) < 4 and abs(p[1] - last[1]) < 4:
            still += 1
            if still >= 8:
                return p
        else:
            still = 0
        last = p
        time.sleep(0.2)
    return None                               # never stood still: do not fit moving points


def main() -> int:
    pts = []
    for a in sys.argv[1:]:
        try:
            x, y = a.split(",")
            pts.append((int(x), int(y)))
        except ValueError:
            print(f"usage: dota_minimap_calibrate.py [x,y ...]  (bad point {a!r}; example: 60,760 140,840)")
            return 2
    if len(pts) < 2:
        pts = [(60, 760), (140, 840)]
    send = make_dota_sender(gap_ms=0)
    pairs = []
    for (px, py) in pts:
        send([{"move": [px, py]}, {"wait_ms": 300}, {"click": [px, py], "button": 3}])
        time.sleep(0.5)
        pos = wait_still()
        if pos is None:
            print("no hero position from the creep feed")
            return 1
        print(f"minimap ({px},{py}) -> world ({pos[0]:.0f},{pos[1]:.0f})", flush=True)
        pairs.append(((pos[0], pos[1]), (px, py)))
    m = fit_minimap(pairs)
    errs = []
    for w, p in pairs:
        q = world_to_minimap(m, *w)
        errs.append(((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5)
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    slot = data.setdefault("1600x900", {})
    slot["minimap"] = m
    slot["minimap_points"] = len(pairs)
    slot["minimap_max_error_px"] = round(max(errs), 1)
    slot["minimap_at"] = time.strftime("%Y-%m-%d %H:%M")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1))
    print(json.dumps(m), "max err px", round(max(errs), 1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
