"""M-26: record 6 right swipes from the left lane with frames saved and the runner_pos blob drawn.

Saves every frame from 100 ms before to 500 ms after each swipe into runs/subway/right_probe/
(with a red cross at the runner_pos point and a green line at its band rows), prints the x/y
trajectory and whether the runner visibly moved right.
"""

from __future__ import annotations

import argparse
import io
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))


def swipe_line(done: int, base_x: float, xs: list) -> str:
    """One summary line for a recorded right swipe; never raises when no blob was seen."""
    if not xs:
        return f"right swipe #{done + 1} from x={base_x:.0f}: no runner blob in the frames"
    return (f"right swipe #{done + 1} from x={base_x:.0f}: x range {min(xs):.0f}..{max(xs):.0f} "
            f"(moved {max(xs) - min(xs):.0f} px)")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--count", type=int, default=6)
    ap.add_argument("--points", type=int, default=130)
    ap.add_argument("--steps", type=int, default=10)
    ap.add_argument("--step-ms", type=int, default=8)
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from PIL import Image, ImageDraw
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.blackbox import Blackbox

    bb = Blackbox("right swipe probe", source="script", target="phone")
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
    out = ROOT / "runs" / "subway" / "right_probe"
    out.mkdir(parents=True, exist_ok=True)
    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True)
    session.discover()
    session.last_window = wid

    def cap():
        return backend.capture_window(wid)

    def release():
        try:
            backend.release_mouse(pid, w["x"] + W * 0.5, w["y"] + H * 0.5,
                                  frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
        except Exception:  # noqa: BLE001
            pass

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
        return (sum(xs) / len(xs), (y0 + y1) / 2.0, y0, y1)

    def draw(png, pos, path):
        im = Image.open(io.BytesIO(png)).convert("RGB")
        d = ImageDraw.Draw(im)
        if pos:
            x, y, y0, y1 = pos
            d.line([(x - 12, y), (x + 12, y)], fill=(255, 0, 0), width=3)
            d.line([(x, y - 12), (x, y + 12)], fill=(255, 0, 0), width=3)
            d.line([(0, y0), (im.size[0], y0)], fill=(0, 255, 0), width=1)
            d.line([(0, y1), (im.size[0], y1)], fill=(0, 255, 0), width=1)
        im.save(path)

    def hud_score(items):
        for it in items:
            if it["y"] < 0.2 * H:
                t = re.sub(r"^[x×]\s*\d+", "", it["text"].replace(" ", ""))
                g = re.findall(r"\d+", t)
                if g:
                    m = max(g, key=len)
                    if len(m) >= 5:
                        return int(m[-6:])
        return None

    def kill_and_relaunch():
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
            op = None
            for it in items:
                if it["text"].strip() == "Open":
                    op = it
                    break
            if op is not None:
                for _attempt in range(3):
                    release()
                    time.sleep(0.15)
                    session.click(op["x"] + op["w"] / 2, op["y"] + op["h"] / 2)
                    time.sleep(3.5)
                    still = any(it["text"].strip() == "Open" for it in OCR.ocr_items(cap()))
                    if not still:
                        break
                    op = next((it for it in OCR.ocr_items(cap()) if it["text"].strip() == "Open"), None)
                    if op is None:
                        break
                break
            session.click(W * 0.5, H * 0.43)
            time.sleep(0.9)
            release()

    def start_run():
        release()
        for _ in range(20):
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            if hud_score(items) is not None:
                return True
            if any(k in texts for k in ("open store", "install", "play now", "magic sort", "kingshot", "temu",
                                        "monopoly", "ad watched", "drag to move")):
                kill_and_relaunch()
                continue
            res = next((it for it in items if it["text"].strip().upper() == "RESUME"), None)
            if res is not None:
                session.click(res["x"] + res["w"] / 2, res["y"] + res["h"] / 2)
                time.sleep(1.0)
                continue
            for pat in (r"not right now", r"(t|r)ap to play", r"^PLAY$", r"tap to continue"):
                hit = None
                for it in items:
                    if re.search(pat, it["text"], re.I):
                        hit = it
                        break
                if hit is not None:
                    session.click(hit["x"] + hit["w"] / 2, hit["y"] + hit["h"] / 2)
                    time.sleep(1.0)
                    break
            else:
                time.sleep(0.5)
        return False

    def swipe_right(start_x):
        x0 = min(start_x, W - args.points - 8)
        y0 = H * 0.80
        backend.hardware_drag(pid, w["x"] + x0, w["y"] + y0, w["x"] + x0 + args.points, w["y"] + y0,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                              hold_ms=0, steps=args.steps, step_ms=args.step_ms)

    def swipe_left(start_x):
        x0 = max(start_x, args.points + 8)
        y0 = H * 0.80
        backend.hardware_drag(pid, w["x"] + x0, w["y"] + y0, w["x"] + x0 - args.points, w["y"] + y0,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                              hold_ms=0, steps=args.steps, step_ms=args.step_ms)

    done = 0
    for k in range(args.count * 2):
        if done >= args.count:
            break
        if not start_run():
            print("FAIL: no run")
            break
        release()
        time.sleep(0.2)
        base = runner_pos(cap())
        if base is None:
            continue
        # get to the left lane first (swipe left until x < 0.42 W)
        for _ in range(4):
            if base[0] < W * 0.42:
                break
            swipe_left(base[0])
            time.sleep(0.35)
            base = runner_pos(cap()) or base
        if base[0] >= W * 0.42:
            continue
        # record 100 ms before .. 500 ms after the right swipe
        frames = []
        t_pre = time.perf_counter()
        while (time.perf_counter() - t_pre) * 1000 < 100:
            png = cap()
            frames.append((time.perf_counter(), png, runner_pos(png)))
            time.sleep(0.02)
        t_send = time.perf_counter()
        swipe_right(base[0])
        while (time.perf_counter() - t_send) * 1000 < 500:
            png = cap()
            frames.append((time.perf_counter(), png, runner_pos(png)))
            time.sleep(0.01)
        xs = [f[2][0] for f in frames if f[2] is not None]
        moved = (max(xs) - min(xs)) if xs else 0
        print(swipe_line(done, base[0], xs) + f", frames {len(frames)}", flush=True)
        for i, (ts, png, pos) in enumerate(frames):
            name = out / f"{time.strftime('%H%M%S')}_r{done+1}_{i:02d}_{int((ts - t_send) * 1000):+04d}ms.png"
            draw(png, pos, name)
        bb.write("act", what="swipe", where=["right", round(base[0]), int(H * 0.8)], why="M-26 probe",
                 sent=1, landed=moved >= 25, moved_px=round(moved, 1))
        done += 1
        time.sleep(0.4)
    bb.finish(True, f"{done} right swipes recorded")
    print("Run id:", bb.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
