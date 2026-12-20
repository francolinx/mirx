"""M-41: zoomed roll sheet + cap-based roll detector for Down key 125, hold 30 ms.

3 valid trials at a live run start (nothing else sent): 12 frames from the send, cropped around
him (180 px wide, from 120 px above his cap to the bottom of the game view), each tile enlarged
3x, labelled with ms since the send -> docs/fleet/status/mac/figures/roll_zoom_down_key_30.jpg.
Roll detector: track the red cap (crimson pixels in his lane box near his blob). Rolled = cap
centre at least 25 px lower than its running row, or no cap found, for 4 frames or more.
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


def cap_pos(im, pos, W=425.0):
    """Red cap centre (x, y) near the runner blob: crimson pixels within +-45 px of his x and
    between 80 px above and 10 px below the blob, or None."""
    if pos is None:
        return None
    px = im.load()
    x0 = int(max(0, pos[0] - 45)); x1 = int(min(W, pos[0] + 45))
    y0 = int(max(0, pos[1] - 80)); y1 = int(min(im.size[1], pos[1] + 12))
    ys = []; xs = []
    for y in range(y0, y1, 2):
        for x in range(x0, x1, 2):
            r, g, b = px[x, y]
            if r > 150 and g < 70 and b < 90:
                ys.append(y); xs.append(x)
    if len(ys) < 3:
        return None
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--trials", type=int, default=3)
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror")
        return 2
    from PIL import Image, ImageDraw
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    import subway_reader as SR

    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    w = I.pick_phone_window(wins, capturable=backend.capture_window) if wins else None
    if w is None:
        print("FAIL: no iPhone Mirroring window found"); return 1
    wid, pid = int(w["id"]), int(w["pid"])
    W, H = float(w["w"]), float(w["h"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid); time.sleep(0.05)
    if backend.front_pid() != pid:
        print("FAIL: iPhone Mirroring is not the front app"); return 1
    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True)
    session.discover(); session.last_window = wid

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

    def start_run():
        rel()
        for _ in range(16):
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            sc = hud(items)
            stale = any(k in texts for k in ("continue?", "points to enter", "tap to continue", "high score"))
            if sc is not None and not stale:
                return True
            hit = next((it for it in items if re.search(r"(not right now|(t|r)ap to play|^PLAY$|^RESUME$|tap to continue)", it["text"], re.I)), None)
            if hit is not None:
                session.click(hit["x"] + hit["w"] / 2, hit["y"] + hit["h"] / 2); time.sleep(1.0)
            elif "continue?" in texts or "points to enter" in texts:
                session.click(30.0, 250.0); time.sleep(1.0)
            else:
                time.sleep(0.4)
        return False

    ROLLDIR.mkdir(parents=True, exist_ok=True); FIGURES.mkdir(parents=True, exist_ok=True)
    tiles = []
    valid = 0
    rolled_n = 0
    t_attempt = 0
    while valid < args.trials and t_attempt < args.trials + 4:
        t_attempt += 1
        if not start_run():
            print("FAIL: no run"); continue
        ok_live = False; t_live = time.time(); sc_prev = None
        while time.time() - t_live < 2.5:
            items = OCR.ocr_items(cap()); texts = " | ".join(it["text"] for it in items).lower()
            sc = hud(items)
            stale = any(k in texts for k in ("continue?", "points to enter", "tap to continue", "high score"))
            im = Image.open(io.BytesIO(cap())).convert("RGB")
            pos = SR.runner_pos(im)
            if sc is not None and not stale and pos is not None and pos[1] > 650 and sc_prev is not None and sc > sc_prev:
                ok_live = True; break
            sc_prev = sc if (sc is not None and not stale) else None
            time.sleep(0.2)
        if not ok_live:
            print(f"SKIP trial {t_attempt}: run not live", flush=True); time.sleep(0.5); continue
        time.sleep(0.8)
        im0 = Image.open(io.BytesIO(cap())).convert("RGB")
        p0 = SR.runner_pos(im0)
        base_cap = cap_pos(im0, p0)
        t0 = time.perf_counter()
        try:
            backend.hardware_key(pid, 125, 0, owned=True, hold_ms=30)
        except AX.HumanTakeover:
            print("  You have the mouse. Waiting.", flush=True)
            backend.wait_for_human()
            print("  Resuming.", flush=True)
            continue
        frames = []
        for i in range(12):
            im = Image.open(io.BytesIO(cap())).convert("RGB")
            ms = (time.perf_counter() - t0) * 1000.0
            pos = SR.runner_pos(im)
            cp = cap_pos(im, pos)
            frames.append((ms, im, pos, cp))
            time.sleep(0.02)
        valid += 1
        if base_cap is not None:
            low = sum(1 for _ms, _im, _p, cp in frames if cp is None or cp[1] > base_cap[1] + 25)
            rolled = low >= 4
        else:
            low = None; rolled = None
        rolled_n += 1 if rolled else 0
        print(f"trial {valid}: base cap {None if base_cap is None else round(base_cap[1])}, cap rows {[None if cp is None else round(cp[1]) for _m, _i, _p, cp in frames]}, low/none frames {low}, rolled {rolled}", flush=True)
        for i, (ms, im, pos, cp) in enumerate(frames):
            cx = pos[0] if pos is not None else 212.0
            top = (base_cap[1] - 120) if base_cap is not None else 560
            box = (int(max(0, cx - 90)), int(max(0, top)), int(min(425, cx + 90)), 936)
            t = im.crop(box)
            t = t.resize((t.width * 3, t.height * 3))
            d = ImageDraw.Draw(t)
            d.text((4, 4), f"t{valid} {ms:.0f} ms", fill=(255, 255, 0))
            tiles.append(t)
        time.sleep(0.4)
    if tiles:
        cols = 12
        # scale each tile to 270 px wide (1.5x of the 180 px crop) so the sheet fits under 350 KB
        tiles = [t.resize((270, int(round(t.height * 270 / t.width)))) for t in tiles]
        tw = max(t.width for t in tiles); th = max(t.height for t in tiles)
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (tw * cols, th * rows), (20, 20, 20))
        for k, t in enumerate(tiles):
            sheet.paste(t, ((k % cols) * tw, (k // cols) * th))
        out = FIGURES / "roll_zoom_down_key_30.jpg"
        for q in (70, 60, 50, 40, 30):
            sheet.save(out, "JPEG", quality=q)
            if out.stat().st_size <= 350_000:
                break
        print("sheet:", out, out.stat().st_size)
    print(f"SUMMARY: valid trials {valid}, rolled {rolled_n} of {valid}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
