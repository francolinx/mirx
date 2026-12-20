"""M-40: prove a way to roll. One run per trial, nothing else sent.

Start a run, wait 0.8 s after the first frame, send the roll method, save 30 full-size frames
from the send (runs/subway/roll/<run>_<method>_NN.png) and a per-method contact sheet
docs/fleet/status/mac/figures/roll_<method>.jpg. Rolled = the runner blob height drops under 60%
of his running height for at least 5 frames.

Run: .venv/bin/python scripts/mac/phone_subway_roll_probe.py --allow-iphone-mirror --runs 3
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
sys.path.insert(0, str(ROOT / "scripts" / "mac"))
FIGURES = ROOT / "docs" / "fleet" / "status" / "mac" / "figures"
ROLLDIR = ROOT / "runs" / "subway" / "roll"

METHODS = [
    ("a_down_key_30", "key", 125, 30),
    ("b_down_key_80", "key", 125, 80),
    ("c_drag_220_150", "drag", (212.0, 700.0, 212.0, 920.0), 150),
    ("d_drag_300_90", "drag", (212.0, 380.0, 212.0, 680.0), 90),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--methods", default="a,b,c,d")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror")
        return 2
    from PIL import Image, ImageDraw
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.blackbox import Blackbox
    import subway_reader as SR

    bb = Blackbox("roll probe", source="script", target="phone")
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

    def rel():
        try:
            backend.release_mouse(pid, w["x"] + W * 0.5, w["y"] + H * 0.5,
                                  frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
        except Exception:  # noqa: BLE001
            pass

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

    def recover():
        """Ad or App Store page: kill the game from the App Switcher and reopen it (OCR taps only)."""
        from mirx.commands import Command
        rel()
        session.act(Command("press", "switcher", None, "press switcher"))
        time.sleep(1.1)
        session.swipe(W * 0.85, H * 0.53, W * 0.85, H * 0.15)
        time.sleep(1.0)
        rel()
        time.sleep(0.2)
        for _ in range(4):
            items = OCR.ocr_items(cap())
            op = next((it for it in items if it["text"].strip() == "Open"), None)
            if op is not None:
                for _a in range(3):
                    rel()
                    time.sleep(0.15)
                    op = next((it for it in OCR.ocr_items(cap()) if it["text"].strip() == "Open"), None)
                    if op is None:
                        break
                    session.click(op["x"] + op["w"] / 2, op["y"] + op["h"] / 2)
                    time.sleep(3.5)
                break
            session.click(W * 0.5, H * 0.43)
            time.sleep(0.9)
            rel()
        time.sleep(2.0)

    AD_WORDS = ("install", "open store", "play now", "swipe to open", "drag to move", "shop now", "share to", "claim", "temu")

    def start_run():
        rel()
        for _ in range(16):
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            sc = hud(items)
            stale = any(k in texts for k in ("continue?", "points to enter", "tap to continue", "high score"))
            if sc is not None and not stale:
                return True
            hit = None
            for it in items:
                if re.search(r"(not right now|(t|r)ap to play|^PLAY$|^RESUME$|tap to continue)", it["text"], re.I):
                    hit = it
                    break
            if hit is not None:
                session.click(hit["x"] + hit["w"] / 2, hit["y"] + hit["h"] / 2)
                time.sleep(1.0)
            elif "continue?" in texts or "points to enter" in texts:
                session.click(30.0, 250.0)
                time.sleep(1.0)
            elif any(k in texts for k in AD_WORDS):
                recover()
            else:
                time.sleep(0.4)
        return False

    want = set(args.methods.split(","))
    ROLLDIR.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)
    results = []
    for mname, kind, arg, ms in METHODS:
        if mname[0] not in want:
            continue
        landed_n = 0
        cells = []
        for trial in range(args.runs):
            if not start_run():
                print(f"FAIL: no run for {mname} trial {trial}")
                continue
            # confirm the game is really running (HUD score rising, runner blob standing on the track)
            ok_live = False
            t_live = time.time()
            sc_prev = None
            while time.time() - t_live < 2.5:
                items = OCR.ocr_items(cap())
                texts = " | ".join(it["text"] for it in items).lower()
                sc = hud(items)
                stale = any(k in texts for k in ("continue?", "points to enter", "tap to continue", "high score"))
                im = Image.open(io.BytesIO(cap())).convert("RGB")
                pos = SR.runner_pos(im)
                if sc is not None and not stale and pos is not None and pos[1] > 650 and sc_prev is not None and sc > sc_prev:
                    ok_live = True
                    break
                sc_prev = sc if (sc is not None and not stale) else None
                time.sleep(0.2)
            if not ok_live:
                print(f"SKIP {mname} trial {trial}: run not live (caught/Continue?)", flush=True)
                time.sleep(0.5)
                continue
            time.sleep(0.8)
            base_h = []
            for _ in range(4):
                png = cap()
                im = Image.open(io.BytesIO(png)).convert("RGB")
                pos = SR.runner_pos(im)
                if pos is not None:
                    base_h.append(pos[2])
                time.sleep(0.02)
            runh = sorted(base_h)[len(base_h) // 2] if base_h else None
            t0 = time.perf_counter()
            if kind == "key":
                try:
                    backend.hardware_key(pid, arg, 0, owned=True, hold_ms=ms)
                except AX.HumanTakeover:
                    print("  You have the mouse. Waiting.", flush=True)
                    backend.wait_for_human()
                    print("  Resuming.", flush=True)
                    continue
            else:
                x0, y0, x1, y1 = arg
                steps = max(4, int(ms / 8))
                backend.hardware_drag(pid, w["x"] + x0, w["y"] + y0, w["x"] + x1, w["y"] + y1,
                                      frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                                      hold_ms=0, steps=steps, step_ms=8)
            hs = []
            for i in range(30):
                png = cap()
                im = Image.open(io.BytesIO(png)).convert("RGB")
                im.save(ROLLDIR / f"{bb.run_id}_{mname}_{trial}_{i:02d}.png")
                pos = SR.runner_pos(im)
                hs.append(None if pos is None else pos[2])
                cells.append((mname, trial, i, im))
                time.sleep(0.015)
            short = [h for h in hs if runh and h is not None and h < 0.6 * runh]
            landed = len(short) >= 5
            landed_n += 1 if landed else 0
            results.append((mname, trial, runh, landed, len(short)))
            print(f"{mname} trial {trial}: run height {runh}, short frames {len(short)}, landed {landed}, run id {bb.run_id}", flush=True)
            bb.write("act", what="roll probe", where=[mname], why=f"M-40 {mname}", sent=1, landed=landed)
            time.sleep(0.3)
        print(f"== {mname}: landed {landed_n} of {args.runs}", flush=True)
        # per-method sheet: 5 per row, track crop 280..700, 200 px wide
        if cells:
            cw = 150
            tiles = []
            for mname2, trial, i, im in cells:
                t = im.crop((0, 280, 425, 700))
                t = t.resize((cw, int(round(t.height * cw / 425))))
                d = ImageDraw.Draw(t)
                d.text((3, 2), f"{mname2[:1]} t{trial} f{i}", fill=(255, 255, 0))
                tiles.append(t)
            per = 10
            rows = (len(tiles) + per - 1) // per
            ch = tiles[0].height
            sheet = Image.new("RGB", (cw * per, ch * rows), (20, 20, 20))
            for k, t in enumerate(tiles):
                sheet.paste(t, ((k % per) * cw, (k // per) * ch))
            out = FIGURES / f"roll_{mname}.jpg"
            for q in (70, 60, 50, 40):
                sheet.save(out, "JPEG", quality=q)
                if out.stat().st_size <= 350_000:
                    break
            print("sheet:", out, out.stat().st_size)
    bb.finish(True, f"roll probe: {results}")
    print("SUMMARY:", " ".join(f"{m}:{sum(1 for r in results if r[0] == m and r[3])}/{args.runs}" for m in dict.fromkeys(r[0] for r in results)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
