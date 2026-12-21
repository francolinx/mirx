"""M-10: measure Subway Surfers swipe response on the real iPhone (up/down/left/right).

For each direction: 30 swipes from the same clear spot in the lower middle of the phone window
(212, 700), during a real run. A swipe responds when the runner's position in the frames moves in
that direction within 250 ms of the send. Records send ms and ms to the first responding frame.

Run: .venv/bin/python scripts/mac/phone_subway_swipes.py --allow-iphone-mirror --direction up --count 30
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
RESULTS = ROOT / "runs" / "subway_swipes.json"


def release_mouse_center(backend, pid: int, w: dict) -> None:
    """Release the mouse at the window centre. Window size is read from `w` here, never from a
    variable that is assigned later in the caller."""
    W, H = float(w["w"]), float(w["h"])
    try:
        backend.release_mouse(pid, w["x"] + W * 0.5, w["y"] + H * 0.5,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
    except Exception:  # noqa: BLE001 - a backend without release_mouse is fine
        pass


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--direction", default="up", choices=["up", "down", "left", "right"])
    ap.add_argument("--count", type=int, default=30)
    ap.add_argument("--points", type=int, default=180)
    ap.add_argument("--steps", type=int, default=7)
    ap.add_argument("--step-ms", type=int, default=10)
    ap.add_argument("--hold-ms", type=int, default=15)
    ap.add_argument("--pause", type=float, default=0.7)
    ap.add_argument("--start-y", type=int, default=620)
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

    bb = Blackbox(f"subway swipes {args.direction} x{args.count}", source="script", target="phone")
    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    w = I.pick_phone_window(wins, capturable=backend.capture_window) if wins else None
    if w is None:
        print("FAIL: no iPhone Mirroring window found")
        bb.finish(False, "no window")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    release_mouse_center(backend, pid, w)
    if backend.front_pid() != pid:
        print("FAIL: iPhone Mirroring is not the front app")
        bb.finish(False, "not front")
        return 1
    W, H = float(w["w"]), float(w["h"])
    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True)
    session.discover()
    session.last_window = wid

    def cap():
        return backend.capture_window(wid)

    def pos(png):
        """Runner position: the lowest bright-yellow blob (his shirt) in the lower middle of the
        picture: (x, y, height)."""
        if not png:
            return None
        im = Image.open(io.BytesIO(png)).convert("RGB")
        Wp, Hp = im.size
        px = im.load()
        x0, x1 = int(Wp * 0.25), int(Wp * 0.75)
        rows = {}
        for y in range(int(Hp * 0.40), int(Hp * 0.96)):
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
        band = bands[-1]                      # the lowest blob is the runner
        y0, y1 = band[0], band[-1]
        xs = []
        for y in range(y0, y1 + 1):
            for x in range(x0, x1):
                r, g, bl = px[x, y]
                if r > 200 and g > 200 and bl < 140:
                    xs.append(x)
        return (sum(xs) / len(xs), (y0 + y1) / 2.0, y1 - y0 + 1)

    def find(items, pattern, **where):
        rx = re.compile(pattern, re.I)
        for it in items:
            if rx.search(it["text"]):
                cy = it["y"] + it["h"] / 2.0
                if "ymin" in where and cy < where["ymin"]:
                    continue
                return it
        return None

    def tap_item(it, wait=0.7):
        session.click(it["x"] + it["w"] / 2.0, it["y"] + it["h"] / 2.0)
        time.sleep(wait)

    def ensure_running(force_restart=False):
        items = OCR.ocr_items(cap())
        texts = " | ".join(it["text"] for it in items).lower()
        a = cap(); time.sleep(0.35); b = cap()
        frozen = bool(a and b and frame_distance(grey_grid(a, 32), grey_grid(b, 32)) < 0.002) or force_restart
        paused = "resume" in texts or "mission set" in texts
        if "tap to continue" in texts or "high score" in texts:
            cont = find(items, r"tap to continue")
            if cont:
                tap_item(cont, 0.9)
            return True
        if "play" in [t.strip().lower() for t in texts]:
            pl = find(items, r"^PLAY$")
            if pl:
                tap_item(pl, 1.0)
                return True
        # in-game Store modal: close it with its X (never tap inside it)
        if "most popular" in texts or "$0.99" in texts or "$4.99" in texts:
            session.click(383.0, 202.0)
            time.sleep(0.9)
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            paused = "resume" in texts or "mission set" in texts
        if paused or frozen:
            if not paused:
                session.click(44.0, 135.0)
                time.sleep(0.9)
                items = OCR.ocr_items(cap())
                if "most popular" in " ".join(it["text"].lower() for it in items):
                    session.click(383.0, 202.0)          # the pause icon spot opened the Store modal
                    time.sleep(0.9)
                    items = OCR.ocr_items(cap())
            q = find(items, r"^QUIT$", ymin=0.8 * H)
            if q:
                tap_item(q, 0.9)
                items = OCR.ocr_items(cap())
            lv = find(items, r"^Leave$")
            if lv:
                tap_item(lv, 1.1)
                items = OCR.ocr_items(cap())
            cont = find(items, r"tap to continue")
            if cont:
                tap_item(cont, 1.0)
                items = OCR.ocr_items(cap())
            pl = find(items, r"^PLAY$")
            if pl:
                tap_item(pl, 1.0)
            return True
        return False

    def swipe():
        x0, y0 = 212.0, float(args.start_y)
        dx, dy = {"up": (0, -args.points), "down": (0, args.points),
                  "left": (-args.points, 0), "right": (args.points, 0)}[args.direction]
        t0 = time.perf_counter()
        backend.hardware_drag(pid, w["x"] + x0, w["y"] + y0, w["x"] + x0 + dx, w["y"] + y0 + dy,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                              hold_ms=args.hold_ms, steps=args.steps, step_ms=args.step_ms)
        return (time.perf_counter() - t0) * 1000.0

    def responded(base, cur):
        if base is None or cur is None:
            return False
        bx, by, bc = base
        cx, cy, cc = cur
        if args.direction == "up":
            return cy < by - 55
        if args.direction == "down":
            return cy > by + 15 or cc < bc * 0.55
        if args.direction == "left":
            return cx < bx - 35
        return cx > bx + 35

    results = []
    restarts = 0
    for i in range(args.count):
        # make sure a live run is on screen: HUD score present AND advancing (a score frozen for
        # 1.5 s means the runner is stuck at a barrier: restart the run)
        t_wait = time.time()
        while time.time() - t_wait < 12:
            ensure_running()
            items = OCR.ocr_items(cap())
            sc1 = None
            for it in items:
                if it["y"] < 0.2 * H:
                    m = re.findall(r"\d{6}", it["text"].replace(" ", ""))
                    if m:
                        sc1 = m[-1]
            if sc1 is not None:
                time.sleep(1.2)
                items2 = OCR.ocr_items(cap())
                sc2 = None
                for it in items2:
                    if it["y"] < 0.2 * H:
                        m = re.findall(r"\d{6}", it["text"].replace(" ", ""))
                        if m:
                            sc2 = m[-1]
                if sc2 is not None and sc2 != sc1:
                    break
                print(f"  [{i}] score frozen at {sc1}: restarting the run", flush=True)
                ensure_running(force_restart=True)   # stuck: pause -> QUIT -> Leave -> continue -> PLAY
                time.sleep(0.5)
            time.sleep(0.3)
        # wait until the runner is on the ground (a swipe while airborne does nothing)
        t_ground = time.time()
        base = None
        while time.time() - t_ground < 2.0:
            p_cur = cap()
            base = pos(p_cur)
            if base is not None and base[1] > 0.70 * 936:
                break
            time.sleep(0.05)
        if base is None:
            results.append({"ok": False, "send_ms": None, "seen_ms": None, "note": "no runner"})
            restarts += 1
            continue
        time.sleep(0.12)
        base = pos(cap()) or base
        send_ms = swipe()
        t_send = time.perf_counter()
        ok = False
        seen_ms = None
        while time.perf_counter() - t_send < 0.25:
            p = cap()
            if p is None:
                continue
            if responded(base, pos(p)):
                ok = True
                seen_ms = (time.perf_counter() - t_send) * 1000.0
                break
        results.append({"ok": ok, "send_ms": round(send_ms, 1),
                        "seen_ms": round(seen_ms, 1) if seen_ms is not None else None})
        print(f"  [{i}] {'ok' if ok else 'miss'} send {send_ms:.0f} ms"
              + (f" seen {seen_ms:.0f} ms" if seen_ms is not None else ""), flush=True)
        bb.write("act", what="swipe", where=[args.direction, 212, 700], why="swipe measurement",
                 sent=1, ms_to_sent=round(send_ms, 1), responded=ok,
                 ms_to_seen=round(seen_ms, 1) if seen_ms is not None else None)
        time.sleep(args.pause)
    ok_n = sum(1 for r in results if r["ok"])
    seen = sorted(r["seen_ms"] for r in results if r["seen_ms"] is not None)
    send = sorted(r["send_ms"] for r in results if r["send_ms"] is not None)
    med = lambda xs: xs[len(xs) // 2] if xs else None
    summary = {"direction": args.direction, "count": args.count, "ok": ok_n,
               "rate": round(ok_n / max(1, len(results)), 3), "median_seen_ms": med(seen),
               "median_send_ms": med(send), "points": args.points, "steps": args.steps,
               "step_ms": args.step_ms, "hold_ms": args.hold_ms,
               "restarts": restarts, "at": time.strftime("%Y-%m-%d %H:%M")}
    data = []
    if RESULTS.exists():
        try:
            data = json.loads(RESULTS.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            data = []
    data.append(summary)
    RESULTS.write_text(json.dumps(data, indent=2), encoding="utf-8")
    bb.finish(True, f"{args.direction}: {ok_n}/{len(results)} responded, median seen {med(seen)} ms")
    print(f"{args.direction}: {ok_n}/{len(results)} responded; median send {med(send)} ms, "
          f"median seen {med(seen)} ms; restarts {restarts}; run id {bb.run_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
