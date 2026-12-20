"""M-31 B: arrow-key test on the real phone (Subway Surfers, first second of a run).

Sends Left (123), Right (124), Up (126), Down (125) 300 ms apart with hardware_key to the
mirroring window and checks with the runner blob whether he moved after each key. Saves 8 frames
per key as a sheet docs/fleet/status/mac/figures/keys_<run>.jpg (track crop).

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


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from PIL import Image, ImageDraw
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.blackbox import Blackbox

    bb = Blackbox("arrow key test", source="script", target="phone")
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
        for y in range(int(Hp * 0.55), int(Hp * 0.97), 2):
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
        for band in bands:
            y0, y1 = band[0], band[-1]
            xs = []
            for y in range(y0, y1 + 1, 2):
                for x in range(x0, x1, 2):
                    r, g, bl = px[x, y]
                    if r > 200 and g > 200 and bl < 140:
                        xs.append(x)
            if xs and (max(xs) - min(xs)) <= 65 and (y1 - y0 + 1) <= 30:
                return (sum(xs) / len(xs), (y0 + y1) / 2.0)
        return None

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
        for _ in range(14):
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

    keys = [("Left", 123), ("Right", 124), ("Up", 126), ("Down", 125)]
    frames_all = []
    report = {}
    for _attempt in range(2):
        if not start_run():
            print("FAIL: no run")
            break
        t0 = time.time()
        while time.time() - t0 < 0.5:
            time.sleep(0.05)
        for name, code in keys:
            base = runner_pos(cap())
            backend.hardware_key(pid, code, 0, owned=True)
            t_send = time.perf_counter()
            moved = False
            first = None
            for i in range(8):
                png = cap()
                frames_all.append((name, png))
                cur = runner_pos(png)
                if cur is not None and base is not None:
                    dx = cur[0] - base[0]
                    dy = cur[1] - base[1]
                    if abs(dx) > 25 or abs(dy) > 35:
                        moved = True
                        if first is None:
                            first = (time.perf_counter() - t_send) * 1000.0
                time.sleep(0.03)
            report[name] = (moved, None if first is None else round(first, 1))
            bb.write("act", what="key", keys=[code, 0], why=f"arrow test {name}", sent=1, landed=moved)
            time.sleep(0.3)
        break
    for name, (moved, first) in report.items():
        print(f"{name} (key {dict(keys)[name]}): {'MOVED' if moved else 'no move'}" + (f" {first} ms" if first else ""))
    try:
        FIGURES.mkdir(parents=True, exist_ok=True)
        cell_w = 200
        crop = (0, 280, 425, 700)
        cells = []
        for name, png in frames_all:
            if png is None:
                continue
            im = Image.open(io.BytesIO(png)).convert("RGB").crop(crop)
            h = int(round(im.height * cell_w / im.width))
            im = im.resize((cell_w, h))
            d = ImageDraw.Draw(im)
            d.text((4, 2), name, fill=(255, 255, 0))
            cells.append(im)
        if cells:
            per = 8
            rows = (len(cells) + per - 1) // per
            ch = cells[0].height
            sheet = Image.new("RGB", (cell_w * per, ch * rows), (20, 20, 20))
            for i, im in enumerate(cells):
                sheet.paste(im, ((i % per) * cell_w, (i // per) * ch))
            out = FIGURES / f"keys_{bb.run_id}.jpg"
            for q in (70, 60, 50, 40):
                sheet.save(out, "JPEG", quality=q)
                if out.stat().st_size <= 350_000:
                    break
            print("sheet:", out, out.stat().st_size)
    except Exception as exc:  # noqa: BLE001
        print("sheet error:", exc)
    bb.finish(True, f"arrow keys: {report}")
    print("Run id:", bb.run_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
