"""Fit the screen -> ground homography for the hands (rung 0c), camera locked on the hero.

LOCAL BOT LOBBIES ONLY. Needs MIRX_DOTA_LOCAL_LOBBY=1, the coach running (for the creep feed's
hero position) and `dota_camera_lock 1` set in the console. Sends one right-click move order per
point around the screen centre, waits for the hero to stop, and records (screen u, v) -> (world dx,
dy) relative to the hero's start. Writes runs/dota/hands_calibration.json keyed by window size.

    MIRX_DOTA_LOCAL_LOBBY=1 .venv/bin/python scripts/linux/dota_hands_calibrate.py
"""

from __future__ import annotations

import json
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota.live import make_dota_sender  # noqa: E402
from mirx.dota.screen_map import fit_homography, apply_homography  # noqa: E402

OUT = ROOT / "runs" / "dota" / "hands_calibration.json"


def hero_xy() -> tuple[float, float] | None:
    try:
        d = json.load(urllib.request.urlopen("http://127.0.0.1:8780/status", timeout=3))
        h = (d.get("creeps") or {}).get("hero") or {}
        if h.get("x") is None:
            return None
        return float(h["x"]), float(h["y"])
    except Exception:  # noqa: BLE001
        return None


def wait_still(timeout: float = 4.0) -> tuple[float, float] | None:
    last, still, t0 = None, 0, time.time()
    while time.time() - t0 < timeout:
        p = hero_xy()
        if p is not None and last is not None and abs(p[0] - last[0]) < 3 and abs(p[1] - last[1]) < 3:
            still += 1
            if still >= 3:
                return p
        else:
            still = 0
        last = p
        time.sleep(0.15)
    return last


def main() -> int:
    send = make_dota_sender(gap_ms=0)
    from mirx.agents import linux_dota as ld
    w = ld.find_dota_window()
    if w is None:
        print("no Dota window")
        return 1
    W, H = int(w["w"]), int(w["h"])
    cx, cy = W // 2, int(H * 0.44)
    offsets = [(-260, 0), (260, 0), (0, -170), (0, 170), (-200, -130), (200, -130), (-200, 130),
               (200, 130), (-120, 60), (140, -60)]
    pairs = []
    for du, dv in offsets:
        start = wait_still()
        if start is None:
            print("no hero position from the creep feed")
            return 1
        send([{"click": [cx + du, cy + dv], "button": 3}])
        end = wait_still()
        if end is None:
            continue
        dx, dy = end[0] - start[0], end[1] - start[1]
        print(f"screen ({cx + du},{cy + dv}) -> world d=({dx:.0f},{dy:.0f})", flush=True)
        if abs(dx) + abs(dy) > 40:
            pairs.append(((cx + du, cy + dv), (dx, dy)))
    if len(pairs) < 6:
        print(f"only {len(pairs)} usable points")
        return 1
    Hm = fit_homography([p[0] for p in pairs], [p[1] for p in pairs])
    errs = [((apply_homography(Hm, *s)[0] - d[0]) ** 2 + (apply_homography(Hm, *s)[1] - d[1]) ** 2) ** 0.5
            for s, d in pairs]
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    entry = {"screen_to_world_offset": Hm, "points": len(pairs),
             "median_error_units": sorted(errs)[len(errs) // 2], "max_error_units": max(errs),
             "camera": "dota_camera_lock 1", "at": time.strftime("%Y-%m-%d %H:%M")}
    try:
        # the schema the hands path reads (live.py _screen_map): world offset -> screen affine
        from dota_screen_calibrate import fit_affine
        aff = fit_affine([(d, s) for s, d in pairs])
        entry["screen"] = {"affine": aff, "hero_center": [cx, cy], "pairs": len(pairs),
                           "at": entry["at"]}
    except Exception:  # noqa: BLE001 - homography is still written
        pass
    data[f"{W}x{H}"] = entry
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1))
    print(json.dumps(data[f"{W}x{H}"], indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
