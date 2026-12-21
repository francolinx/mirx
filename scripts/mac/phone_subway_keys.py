"""M-32 B: clean arrow-key test on the real phone (Subway Surfers): ONE key per run, nothing else.

Five runs: Left, Right, Up, Down with hold_ms 30, then Left with hold_ms 8. Start a run, wait
1.0 s after the HUD appears, send one hardware_key tap, then no swipe and no other key; save 30
frames (~1.4 s) after the tap as a sheet docs/fleet/status/mac/figures/keys_<run>.jpg (track
crop, 6 per row). Report per run: lanes moved (from the runner blob x), jumped, rolled, run still
going at the last frame.

Run: .venv/bin/python scripts/mac/phone_subway_keys.py --allow-iphone-mirror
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
FIGURES = ROOT / "docs" / "fleet" / "status" / "mac" / "figures"


def clean_stretch(fr, lanes_w) -> bool:
    """True when the centre lane is open ahead (free run >= 400 px) and no lane has an obstacle.
    `lanes_w` may be None when the frame could not be read."""
    return bool(fr >= 400 and lanes_w is not None
                and not lanes_w[1] and not lanes_w[0] and not lanes_w[2])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--specs", default="Left:123:30,Right:124:30,Up:126:30,Down:125:30,Left:123:8")
    ap.add_argument("--wait-free", action="store_true", help="M-34 B6: wait for a clean stretch (lane 1 open ahead ~400 px, no train) before the tap")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from PIL import Image, ImageDraw
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.blackbox import Blackbox

    bb = Blackbox("clean key test", source="script", target="phone")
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
        for y in range(int(Hp * 0.50), int(Hp * 0.97), 2):
            n = 0
            for x in range(x0, x1, 2):
                r, g, bl = px[x, y]
                if r > 200 and g > 200 and bl < 140:
                    n += 1
            if n >= 3:
                rows[y] = n
        if not rows:
            return None
        ys = sorted(rows)
        bands = []
        cur = [ys[0]]
        for y in ys[1:]:
            if y - cur[-1] <= 5:
                cur.append(y)
            else:
                bands.append(cur)
                cur = [y]
        bands.append(cur)
        cands = []
        for band in bands:
            y0, y1 = band[0], band[-1]
            xs = []
            for y in range(y0, y1 + 1, 2):
                for x in range(x0, x1, 2):
                    r, g, bl = px[x, y]
                    if r > 200 and g > 200 and bl < 140:
                        xs.append(x)
            if xs and (max(xs) - min(xs)) <= 65 and (y1 - y0 + 1) <= 30:
                cands.append((sum(xs) / len(xs), (y0 + y1) / 2.0, y1 - y0 + 1))
        if not cands:
            return None
        cands.sort(key=lambda c: -c[1])          # lowest blob = runner
        return cands[0]

    def lane_idx(x):
        return 0 if x < W * 0.42 else (2 if x > W * 0.58 else 1)

    def hud(items):
        for it in items:
            if it["y"] < 0.2 * H:
                t = re.sub(r"^[x×]\s*\d+", "", it["text"].replace(" ", ""))
                g = re.findall(r"\d+", t)
                if g:
                    m = max(g, key=len)
                    if len(m) >= 5:
                        return int(m[-6:])
        return None

    def start_run():
        release()
        for _ in range(16):
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            if hud(items) is not None:
                return True
            hit = None
            for it in items:
                if re.search(r"(not right now|(t|r)ap to play|^PLAY$|tap to continue)", it["text"], re.I):
                    hit = it
                    break
            if hit is not None:
                session.click(hit["x"] + hit["w"] / 2, hit["y"] + hit["h"] / 2)
                time.sleep(1.0)
            else:
                time.sleep(0.4)
        return False

    specs = []
    for part in args.specs.split(","):
        nm, cd, hd = part.split(":")
        specs.append((nm, int(cd), int(hd)))
    results = []
    for name, code, hold in specs:
        if not start_run():
            print("FAIL: no run for", name, hold)
            continue
        time.sleep(1.0)                            # let the run settle
        if args.wait_free:
            sys.path.insert(0, str(ROOT / "scripts" / "mac"))
            import subway_reader as SR
            from PIL import Image as _Im
            t_w = time.time()
            while time.time() - t_w < 12.0:
                png_w = cap()
                lanes_w = None
                try:
                    im_w = _Im.open(io.BytesIO(png_w)).convert("RGB")
                    fr = SR.free_run(im_w, 1, 700.0)
                    lanes_w = SR.read_lanes(im_w)
                except Exception:  # noqa: BLE001
                    fr = 0
                    lanes_w = None
                if clean_stretch(fr, lanes_w):
                    break
                time.sleep(0.05)
            print(f"  clean stretch after {time.time() - t_w:.1f} s (free run {fr} px)", flush=True)
        base_png = cap()
        base = runner_pos(base_png)
        t0 = time.perf_counter()
        try:
            backend.hardware_key(pid, code, 0, owned=True, hold_ms=hold)
        except AX.HumanTakeover:
            print("  You have the mouse. Waiting.", flush=True)
            backend.wait_for_human()
            print("  Resuming.", flush=True)
            continue
        frames = [(0.0, base_png, base)]
        for _ in range(30):
            png = cap()
            frames.append(((time.perf_counter() - t0) * 1000.0, png, runner_pos(png)))
            time.sleep(0.02)
        xs = [f[2][0] for f in frames if f[2] is not None]
        ys = [f[2][1] for f in frames if f[2] is not None]
        hs = [f[2][2] for f in frames if f[2] is not None]
        base_lane = lane_idx(base[0]) if base else None
        end_lane = lane_idx(xs[-1]) if xs else None
        lanes_moved = (end_lane - base_lane) if (base_lane is not None and end_lane is not None) else 0
        jumped = bool(base is not None and ys and min(ys) < base[1] - 60)
        rolled = bool(base is not None and ys and (max(ys) > base[1] + 15 or min(hs) < base[2] * 0.7))
        last_items = OCR.ocr_items(frames[-1][1])
        last_texts = " ".join(it["text"] for it in last_items).lower()
        still_going = hud(last_items) is not None and "continue?" not in last_texts
        results.append((name, hold, lanes_moved, jumped, rolled, still_going, bb.run_id))
        print(f"{name} hold {hold} ms: lanes moved {lanes_moved} (x {base[0] if base else '?'} -> {xs[-1] if xs else '?'}), "
              f"jumped {jumped}, rolled {rolled}, still going {still_going}, run id {bb.run_id}", flush=True)
        bb.write("act", what="key", keys=[code, hold], why=f"clean key test {name} hold {hold}", sent=1,
                 landed=bool(lanes_moved or jumped or rolled), lanes_moved=lanes_moved, jumped=jumped, rolled=rolled)
        try:
            FIGURES.mkdir(parents=True, exist_ok=True)
            cw = 200
            cells = []
            for ms, png, fpos in frames:
                if png is None:
                    continue
                im = Image.open(io.BytesIO(png)).convert("RGB").crop((0, 280, 425, 700))
                im = im.resize((cw, int(round(im.height * cw / im.width))))
                d = ImageDraw.Draw(im)
                d.text((4, 2), f"{name} {int(ms)} ms", fill=(255, 255, 0))
                cells.append(im)
            per = 6
            rows = (len(cells) + per - 1) // per
            ch = cells[0].height
            sheet = Image.new("RGB", (cw * per, ch * rows), (20, 20, 20))
            for i, cim in enumerate(cells):
                sheet.paste(cim, ((i % per) * cw, (i // per) * ch))
            out = FIGURES / f"keys_{bb.run_id}_{name}_{hold}.jpg"
            for q in (70, 60, 50, 40):
                sheet.save(out, "JPEG", quality=q)
                if out.stat().st_size <= 350_000:
                    break
        except Exception as exc:  # noqa: BLE001
            print("sheet error:", exc)
        time.sleep(0.5)
    bb.finish(True, f"clean key test: {results}")
    print("Run id:", bb.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
