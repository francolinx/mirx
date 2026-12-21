"""M-21: clean swipe experiment on the real phone (Subway Surfers, open track).

For each setting: 20 alternating left/right swipes, 700 ms apart, mouse released before each;
landed = the runner's sprite moved >= 25 px in x within 400 ms; records ms from send to first move.
Settings: duration 30/60/100/150/220 ms (steps every 8 ms), distance 120/220 pt, press/hold 0/20 ms.

Run: .venv/bin/python scripts/mac/phone_subway_swipe_exp.py --allow-iphone-mirror \
        --settings "30,120,0;60,120,0" [--direction left] [--count 20]
"""

from __future__ import annotations

import argparse
import io
import json
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
OUT = ROOT / "runs" / "subway_swipe_exp.json"


def median_or_none(values):
    """Median of a list of numbers (upper middle for an even count), or None when empty."""
    s = sorted(values)
    return s[len(s) // 2] if s else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--settings", default="30,120,0")
    ap.add_argument("--direction", default="left", choices=["left", "right", "up", "down"])
    ap.add_argument("--count", type=int, default=20)
    ap.add_argument("--gap-ms", type=int, default=700)
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from PIL import Image
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.agents.frames import frame_distance, grey_grid
    from mirx.blackbox import Blackbox

    bb = Blackbox(f"swipe experiment {args.settings}", source="script", target="phone")
    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    w = I.pick_phone_window(wins, capturable=backend.capture_window) if wins else None
    if w is None:
        print("FAIL: no iPhone Mirroring window found")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    W, H = float(w["w"]), float(w["h"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    if backend.front_pid() != pid:
        print("FAIL: iPhone Mirroring is not the front app")
        return 1
    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True)
    session.discover()
    session.last_window = wid

    def cap():
        return backend.capture_window(wid)

    def release():
        try:
            backend.release_mouse(pid, w["x"] + W * 0.5, w["y"] + H * 0.5,
                                  frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
        except Exception as exc:  # noqa: BLE001
            bb.write("error", where="release_mouse", text=f"{type(exc).__name__}: {exc}"[:160])

    def runner_pos(png):
        if not png:
            return None
        im = Image.open(io.BytesIO(png)).convert("RGB")
        Wp, Hp = im.size
        px = im.load()
        x0, x1 = int(Wp * 0.20), int(Wp * 0.80)
        rows = {}
        for y in range(int(Hp * 0.35), int(Hp * 0.97)):
            n = 0
            for x in range(x0, x1):
                r, g, bl = px[x, y]
                if r > 200 and g > 200 and bl < 140:
                    n += 1
            if n >= 6:
                rows[y] = n
        if not rows:
            return None
        ys = sorted(rows)
        bands = []
        cur = [ys[0]]
        for y in ys[1:]:
            if y - cur[-1] <= 4:
                cur.append(y)
            else:
                bands.append(cur)
                cur = [y]
        bands.append(cur)
        band = bands[-1]
        y0, y1 = band[0], band[-1]
        xs = []
        for y in range(y0, y1 + 1):
            for x in range(x0, x1):
                r, g, bl = px[x, y]
                if r > 200 and g > 200 and bl < 140:
                    xs.append(x)
        return (sum(xs) / len(xs), (y0 + y1) / 2.0)

    def hud_score(items):
        for it in items:
            if it["y"] < 0.2 * H:
                t = re.sub(r"^[x×]\s*\d+", "", it["text"].replace(" ", ""))
                groups = re.findall(r"\d+", t)
                if groups:
                    g = max(groups, key=len)
                    if len(g) >= 5:
                        return int(g[-6:])
        return None

    def _find(items, pattern, **where):
        rx = re.compile(pattern, re.I)
        for it in items:
            if rx.search(it["text"]):
                cy = it["y"] + it["h"] / 2.0
                if "ymin" in where and cy < where["ymin"]:
                    continue
                return it
        return None

    def _tap_item(it, wait=0.8):
        session.click(it["x"] + it["w"] / 2.0, it["y"] + it["h"] / 2.0)
        time.sleep(wait)

    def modal_x(png):
        im = Image.open(io.BytesIO(png)).convert("RGB")
        Wp, Hp = im.size
        px = im.load()
        xs = []
        ys = []
        for y in range(int(Hp * 0.12), int(Hp * 0.50)):
            for x in range(int(Wp * 0.82), Wp):
                r, g, bl = px[x, y]
                if r > 170 and g < 90 and bl < 90:
                    xs.append(x)
                    ys.append(y)
        if len(xs) < 25:
            return None
        return (sum(xs) / len(xs), sum(ys) / len(ys))

    def kill_and_relaunch():
        """Kill the game from the App Switcher and reopen it from the App Store page (OCR taps)."""
        from mirx.commands import Command
        release()
        session.act(Command("press", "switcher", None, "press switcher"))
        time.sleep(1.1)
        session.swipe(W * 0.85, H * 0.53, W * 0.85, H * 0.15)
        time.sleep(1.0)
        release()
        time.sleep(0.2)
        for _ in range(4):
            items = OCR.ocr_items(cap())
            op = _find(items, r"^Open$")
            if op is not None:
                for _attempt in range(3):
                    release()
                    time.sleep(0.15)
                    op = _find(OCR.ocr_items(cap()), r"^Open$")
                    if op is None:
                        break
                    _tap_item(op, 3.5)
                    if _find(OCR.ocr_items(cap()), r"^Open$") is None:
                        break
                break
            session.click(W * 0.5, H * 0.43)
            time.sleep(0.9)
            release()

    def start_run():
        release()
        for _ in range(24):
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            if hud_score(items) is not None:
                return True
            nr = _find(items, r"not right now")
            if nr is not None and ("rate" in texts or "love the game" in texts):
                _tap_item(nr, 0.9)
                continue
            if re.search(r"\$\d+\.\d\d", texts):
                mx = modal_x(cap())
                if mx:
                    session.click(mx[0], mx[1])
                    time.sleep(0.9)
                continue
            if any(k in texts for k in ("great run", "save now", "welcome to", "play with friends",
                                        "daily spin", "free spin", "allow notifications")):
                mx = modal_x(cap())
                if mx:
                    session.click(mx[0], mx[1])
                    time.sleep(0.9)
                continue
            res = _find(items, r"^RESUME$")
            if res is not None:
                _tap_item(res, 1.0)
                continue
            if any(k in texts for k in ("open store", "install", "play now", "monopoly", "temu", "kingshot",
                                        "magic sort", "60/60", "drag to move", "ad watched")):
                kill_and_relaunch()
                continue
            if "tap to continue" in texts or "high score" in texts:
                cont = _find(items, r"tap to continue")
                if cont:
                    _tap_item(cont, 1.0)
                continue
            op = _find(items, r"^Open$")
            if op is not None and "subway surfers" in texts:
                for _attempt in range(3):
                    release()
                    time.sleep(0.15)
                    op = _find(OCR.ocr_items(cap()), r"^Open$")
                    if op is None:
                        break
                    _tap_item(op, 3.5)
                    if _find(OCR.ocr_items(cap()), r"^Open$") is None:
                        break
                continue
            t = _find(items, r"(t|r)ap to play")
            if t is not None:
                _tap_item(t, 1.0)
                continue
            pl = _find(items, r"^PLAY$")
            if pl is not None:
                _tap_item(pl, 1.0)
                continue
            time.sleep(0.5)
        return False

    def swipe(distance, duration_ms, hold_ms, direction, start_x=None):
        steps = max(1, int(round(duration_ms / 8.0)))
        y0 = min(H * 0.80, H - distance - 8)
        x0 = W * 0.5 if start_x is None else float(start_x)
        if direction == "left":
            x0 = max(x0, distance + 8)
        elif direction == "right":
            x0 = min(x0, W - distance - 8)
        dx, dy = {"left": (-distance, 0), "right": (distance, 0), "up": (0, -distance), "down": (0, distance)}[direction]
        t0 = time.perf_counter()
        backend.hardware_drag(pid, w["x"] + x0, w["y"] + y0, w["x"] + x0 + dx, w["y"] + y0 + dy,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                              hold_ms=hold_ms, steps=steps, step_ms=8)
        return (time.perf_counter() - t0) * 1000.0

    results = []
    data = json.loads(OUT.read_text(encoding="utf-8")) if OUT.exists() else []
    for spec in args.settings.split(";"):
        spec = spec.strip()
        if not spec:
            continue
        dur, dist, hold = [int(float(v)) for v in spec.split(",")]
        landed = 0
        seen = []
        sends = []
        for i in range(args.count):
            # make sure a live run is on screen
            items = OCR.ocr_items(cap())
            if hud_score(items) is None:
                if not start_run():
                    print("FAIL: no run for setting", spec)
                    break
                time.sleep(0.6)
            release()
            time.sleep(0.05)
            base = runner_pos(cap())
            if base is None:
                time.sleep(0.2)
                base = runner_pos(cap())
            if args.direction in ("up", "down"):
                direction = args.direction
            else:
                # M-23: choose the direction from the runner's CURRENT lane; never swipe into the wall
                bx = base[0] if base is not None else W * 0.5
                if bx < W * 0.42:
                    direction = "right"
                elif bx > W * 0.58:
                    direction = "left"
                else:
                    direction = "left" if i % 2 == 0 else "right"
            send_ms = swipe(dist, dur, hold, direction, start_x=(base[0] if base is not None and direction in ("left", "right") else None))
            sends.append(round(send_ms, 1))
            t_send = time.perf_counter()
            ok = False
            first_ms = None
            while (time.perf_counter() - t_send) * 1000 < 400:
                p = cap()
                cur = runner_pos(p)
                if cur is not None and base is not None:
                    dx = cur[0] - base[0]
                    dy = cur[1] - base[1]
                    moved = (dx < -25 if direction == "left" else dx > 25 if direction == "right"
                             else dy < -35 if direction == "up" else dy > 15)
                    if moved:
                        ok = True
                        first_ms = (time.perf_counter() - t_send) * 1000.0
                        break
                time.sleep(0.01)
            if ok:
                landed += 1
                seen.append(round(first_ms, 1))
            print(f"  {spec} #{i+1}: {'ok' if ok else 'miss'} {direction}" + (f" {first_ms:.0f} ms" if ok else ""), flush=True)
            bb.write("act", what="swipe", where=[direction, 212, 748], why=f"experiment {dur}ms {dist}pt hold {hold}",
                     sent=1, ms_to_sent=round(send_ms, 1), landed=ok,
                     ms_to_seen=round(first_ms, 1) if first_ms is not None else None)
            time.sleep(max(0.05, args.gap_ms / 1000.0 - 0.4))
        med = median_or_none(seen)
        row = {"setting": f"dur {dur} ms, {dist} pt, hold {hold} ms", "duration_ms": dur, "distance": dist,
               "hold_ms": hold, "direction": args.direction, "landed": landed, "count": args.count,
               "median_seen_ms": med, "median_send_ms": median_or_none(sends)}
        results.append(row)
        data.append(row)
        OUT.write_text(json.dumps(data, indent=2), encoding="utf-8")
        print(f"{row['setting']:32s} landed {landed}/{args.count}  median seen {med} ms", flush=True)
    bb.finish(True, f"experiment done: {len(results)} settings")
    print("Run id:", bb.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
