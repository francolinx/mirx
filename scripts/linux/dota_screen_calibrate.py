"""Fit the near-hero screen map for the hands (S-19): world offset -> screen pixel.

LOCAL BOT LOBBIES ONLY. Needs MIRX_DOTA_LOCAL_LOBBY=1, the coach running (hero and creep positions
from the creep feed) and the camera locked on the hero. Grabs a frame, finds the enemy creep health
bars (local pixel read, bars.py), pairs them with the creeps the feed says are near the hero, and
fits an affine map u = a*dx + b*dy + c, v = d*dx + e*dy + f around the hero's screen centre. Saves
it in runs/dota/hands_calibration.json under "1600x900"/"screen".

    MIRX_DOTA_LOCAL_LOBBY=1 .venv/bin/python scripts/linux/dota_screen_calibrate.py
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

from mirx.dota.bars import find_bars  # noqa: E402

OUT = ROOT / "runs" / "dota" / "hands_calibration.json"
HERO_CENTER = (800.0, 380.0)          # camera locked on the hero, 1600x900 window
SCALES = [0.20 + 0.01 * i for i in range(46)]


COACH_URL = os.environ.get("MIRX_COACH_URL", "http://127.0.0.1:8780").rstrip("/")


def feed():
    try:
        d = json.load(urllib.request.urlopen(COACH_URL + "/status", timeout=3))
    except OSError as exc:
        raise SystemExit(f"cannot reach the coach feed at {COACH_URL}/status ({exc}); start the coach page "
                         f"(scripts/linux/coach_page.py) or set MIRX_COACH_URL")
    c = d.get("creeps") or {}
    h = c.get("hero") or {}
    if h.get("x") is None:
        return None
    return c


def fit_affine(pairs):
    """Least squares for u and v over (dx, dy) -> (u, v). Returns [a,b,c,d,e,f]."""
    import math
    n = len(pairs)
    # normal equations for [dx, dy, 1]
    sxx = sum(p[0][0] ** 2 for p in pairs)
    sxy = sum(p[0][0] * p[0][1] for p in pairs)
    sx = sum(p[0][0] for p in pairs)
    syy = sum(p[0][1] ** 2 for p in pairs)
    sy = sum(p[0][1] for p in pairs)
    A = [[sxx, sxy, sx], [sxy, syy, sy], [sx, sy, float(n)]]

    def solve(b):
        m = [row[:] + [b[i]] for i, row in enumerate(A)]
        for col in range(3):
            piv = max(range(col, 3), key=lambda r: abs(m[r][col]))
            if abs(m[piv][col]) < 1e-9:
                raise ValueError("degenerate")
            m[col], m[piv] = m[piv], m[col]
            for r in range(3):
                if r != col:
                    f = m[r][col] / m[col][col]
                    for c in range(col, 4):
                        m[r][c] -= f * m[col][c]
        return [m[i][3] / m[i][i] for i in range(3)]

    bu = [sum(p[0][0] * p[1][0] for p in pairs), sum(p[0][1] * p[1][0] for p in pairs),
          sum(p[1][0] for p in pairs)]
    bv = [sum(p[0][0] * p[1][1] for p in pairs), sum(p[0][1] * p[1][1] for p in pairs),
          sum(p[1][1] for p in pairs)]
    a = solve(bu)
    d = solve(bv)
    return a + d


def main() -> int:
    from mirx.agents import linux_dota as ld
    w = ld.find_dota_window()
    if w is None:
        print("no Dota window")
        return 1
    try:
        import PIL  # noqa: F401
    except ImportError:
        print('Pillow is not installed: pip install -e ".[frames]"')
        return 1
    cx, cy = w["w"] / 2.0, w["h"] * 380.0 / 900.0
    t = ld.DotaTarget(xid=w["xid"], pid=w["pid"], x=w["x"], y=w["y"], w=w["w"], h=w["h"])
    best = None
    for attempt in range(6):
        c = feed()
        if c is None or not c.get("creeps"):
            time.sleep(1.0)
            continue
        hx, hy = c["hero"]["x"], c["hero"]["y"]
        enemies = [(cr["x"] - hx, cr["y"] - hy) for cr in c["creeps"] if cr["side"] == "enemy"]
        if not enemies:
            time.sleep(1.0)
            continue
        png = t.capture_png()
        bars = find_bars(png, "enemy")
        if not bars:
            time.sleep(0.6)
            continue
        # pair with a scale search: predicted body point = hero centre + s * (dx, -dy)
        for s in SCALES:
            pairs, used = [], set()
            for (dx, dy) in enemies:
                pu, pv = cx + s * dx, cy - s * dy
                cands = [(i, b) for i, b in enumerate(bars) if i not in used]
                if not cands:
                    break
                i, b = min(cands, key=lambda ib: (ib[1]["body_x"] - pu) ** 2 + (ib[1]["body_y"] - pv) ** 2)
                err = ((b["body_x"] - pu) ** 2 + (b["body_y"] - pv) ** 2) ** 0.5
                if err <= 90:
                    used.add(i)                     # one bar pairs with at most one creep
                    pairs.append(((dx, dy), (b["body_x"], b["body_y"])))
            if len(pairs) >= 2:
                errs = []
                for (dx, dy), (u, v) in pairs:
                    pu, pv = cx + s * dx, cy - s * dy
                    errs.append(((pu - u) ** 2 + (pv - v) ** 2) ** 0.5)
                score = (len(pairs), -sum(errs) / len(errs))
                if best is None or score > best[0]:
                    best = (score, s, pairs, bars)
        if best and best[0][0] >= 3:
            break
        time.sleep(0.6)
    if not best or best[0][0] < 2:
        print("FAIL: fewer than 2 bars paired with feed creeps", best[0] if best else None)
        return 1
    _, s, pairs, bars = best
    if len(pairs) >= 3:
        try:
            aff = fit_affine(pairs)
        except ValueError:
            aff = [s, 0.0, cx, 0.0, -s, cy]
    else:
        aff = [s, 0.0, cx, 0.0, -s, cy]
    errs = [(((aff[0] * dx + aff[1] * dy + aff[2]) - u) ** 2 +
             ((aff[3] * dx + aff[4] * dy + aff[5]) - v) ** 2) ** 0.5 for (dx, dy), (u, v) in pairs]
    data = json.loads(OUT.read_text()) if OUT.exists() else {}
    slot = data.setdefault(f"{w['w']}x{w['h']}", {})
    slot["screen"] = {"affine": aff, "hero_center": [cx, cy], "pairs": len(pairs),
                      "max_err_px": round(max(errs), 1), "at": time.strftime("%Y-%m-%d %H:%M")}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1))
    print(f"OK pairs={len(pairs)} scale={s:.2f} affine={[round(x, 4) for x in aff]} "
          f"max_err={max(errs):.1f}px bars={len(bars)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
