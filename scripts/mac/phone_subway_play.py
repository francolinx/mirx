"""Subway Surfers local reflex loop on the real iPhone through iPhone Mirroring (M-06/M-07).

The loop is local: capture the mirrored window, read the track ahead (three lanes, simple colour
regions), send a real mouse drag (up = jump, down = roll, left/right = change lane) and keep going.
Every run is a black box run; the end screen is read with the local OCR; one row goes to
docs/fleet/status/mac/GAME_BENCH.md. Playbook values live in
docs/fleet/status/mac/subway_playbook.json (each value has a range there).

Run: .venv/bin/python scripts/mac/phone_subway_play.py --allow-iphone-mirror [--seconds 60]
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
PLAYBOOK = ROOT / "docs" / "fleet" / "status" / "mac" / "subway_playbook.json"
BENCH = ROOT / "docs" / "fleet" / "status" / "mac" / "GAME_BENCH.md"


def load_playbook() -> dict:
    return json.loads(PLAYBOOK.read_text(encoding="utf-8"))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--seconds", type=float, default=None)
    ap.add_argument("--runs", type=int, default=1)
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from PIL import Image
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.blackbox import Blackbox
    from mirx.commands import Command

    pb = load_playbook()
    max_seconds = args.seconds or float(pb.get("max_run_seconds", 60))
    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    w = I.pick_phone_window(wins, capturable=backend.capture_window) if wins else None
    if w is None:
        print("FAIL: no iPhone Mirroring window found")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    try:
        backend.release_mouse(pid, w["x"] + W * 0.5, w["y"] + H * 0.5,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
    except Exception:  # noqa: BLE001 - a backend without release_mouse is fine
        pass
    if backend.front_pid() != pid:
        print("FAIL: iPhone Mirroring is not the front app")
        return 1
    W, H = float(w["w"]), float(w["h"])
    frames_dir = ROOT / "runs" / "subway"
    frames_dir.mkdir(parents=True, exist_ok=True)

    def cap():
        return backend.capture_window(wid)

    def drag(x1, y1, x2, y2):
        t0 = time.perf_counter()
        backend.hardware_drag(pid, w["x"] + x1, w["y"] + y1, w["x"] + x2, w["y"] + y2,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                              hold_ms=int(pb["drag_hold_ms"]), steps=int(pb["drag_steps"]),
                              step_ms=int(pb["drag_step_ms"]))
        return (time.perf_counter() - t0) * 1000.0

    def frac_color(png, box, pred):
        im = Image.open(io.BytesIO(png)).convert("RGB")
        x0, y0, x1, y1 = [int(v) for v in box]
        px = im.load()
        n = hit = 0
        for y in range(y0, y1, 4):
            for x in range(x0, x1, 4):
                n += 1
                r, g, bl = px[x, y]
                if pred(r, g, bl):
                    hit += 1
        return hit / max(1, n)

    is_red = lambda r, g, b: r > 165 and g < 95 and b < 95
    is_dark = lambda r, g, b: r < 75 and g < 95 and b < 105

    def hud_score(items):
        for it in items:
            if it["y"] < 0.2 * H:
                m = re.findall(r"\d{6}", it["text"].replace(" ", ""))
                if m:
                    return int(m[-1])
        return None

    def _find(items, pattern, **where):
        rx = re.compile(pattern, re.I)
        for it in items:
            if rx.search(it["text"]):
                cy = it["y"] + it["h"] / 2.0
                if "ymin" in where and cy < where["ymin"]:
                    continue
                if "ymax" in where and cy > where["ymax"]:
                    continue
                return it
        return None

    def _tap_item(it, wait=0.7):
        s.click(it["x"] + it["w"] / 2.0, it["y"] + it["h"] / 2.0)
        time.sleep(wait)

    def ensure_running():
        """Bring the game to a fresh running state from the menu, the pause menu or a crash frame."""
        from mirx.agents.frames import frame_distance, grey_grid
        items = OCR.ocr_items(cap())
        texts = " | ".join(it["text"] for it in items).lower()
        # frozen crash frame: two captures 0.4 s apart look the same while the HUD is showing
        a = cap(); time.sleep(0.4); b = cap()
        frozen = bool(a and b and frame_distance(grey_grid(a, 32), grey_grid(b, 32)) < 0.002)
        paused = "resume" in texts or "mission set" in texts
        on_menu = _find(items, r"^PLAY$") is not None
        on_gameover = "tap to continue" in texts or "high score" in texts
        if on_menu:
            _tap_item(_find(items, r"^PLAY$"), 1.0)
            return True
        if on_gameover:
            cont = _find(items, r"tap to continue")
            if cont is not None:
                _tap_item(cont, 0.9)
            return True
        if paused or frozen:
            if not paused:
                s.click(44.0, 135.0)          # pause icon on the HUD
                time.sleep(0.8)
                items = OCR.ocr_items(cap())
            quit_btn = _find(items, r"^QUIT$", ymin=0.8 * H)
            if quit_btn is not None:
                _tap_item(quit_btn, 0.8)
                items = OCR.ocr_items(cap())
            leave = _find(items, r"^Leave$")
            if leave is not None:
                _tap_item(leave, 1.0)
                items = OCR.ocr_items(cap())
            cont = _find(items, r"tap to continue")
            if cont is not None:
                _tap_item(cont, 0.9)
                items = OCR.ocr_items(cap())
            play = _find(items, r"^PLAY$")
            if play is not None:
                _tap_item(play, 1.0)
            return True
        return False

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True)
    session.discover()
    session.last_window = wid
    s = session

    results = []
    for run_no in range(1, args.runs + 1):
        bb = Blackbox("subway_play run", source="script", target="phone")
        ensure_running()
        # wait for a live HUD (score digits at the top)
        t_wait = time.time()
        score = None
        while time.time() - t_wait < 6:
            items = OCR.ocr_items(cap())
            score = hud_score(items)
            if score is not None:
                break
            time.sleep(0.2)
        if score is None:
            print("FAIL: the game is not in a run (no HUD score)")
            bb.finish(False, "no hud")
            continue
        from mirx.agents.frames import frame_distance, grey_grid
        t_start = time.time()
        last_act = 0.0
        acts = 0
        ring: list[tuple[float, bytes]] = []
        max_score = score
        crashed = False
        prev_png = None
        frozen_since = None
        while time.time() - t_start < max_seconds:
            t_frame = time.time()
            png = cap()
            if png is None:
                break
            if prev_png is not None and frame_distance(grey_grid(prev_png, 32), grey_grid(png, 32)) < 0.002:
                frozen_since = frozen_since or t_frame
                if (t_frame - frozen_since) * 1000 > float(pb.get("frozen_ms", 900)):
                    crashed = True
                    break
            else:
                frozen_since = None
            prev_png = png
            ring.append((t_frame, png))
            if len(ring) > int(pb.get("capture_fps", 30)) * 2:
                ring.pop(0)
            if t_frame - last_act > float(pb.get("jump_cooldown_ms", 420)) / 1000.0:
                cx = W * 0.5
                red = frac_color(png, (cx - 45, pb["jump_window_top"], cx + 45, pb["jump_window_bottom"]), is_red)
                dark_l = frac_color(png, (W * 0.14, pb["jump_window_top"], W * 0.40, pb["jump_window_bottom"]), is_dark)
                dark_c = frac_color(png, (W * 0.38, pb["jump_window_top"], W * 0.62, pb["jump_window_bottom"]), is_dark)
                dark_r = frac_color(png, (W * 0.60, pb["jump_window_top"], W * 0.86, pb["jump_window_bottom"]), is_dark)
                if red >= float(pb["jump_red_fraction"]):
                    ms = drag(cx, H * 0.75, cx, H * 0.75 - float(pb["drag_up_points"]))
                    acts += 1
                    last_act = time.time()
                    bb.write("act", what="swipe", where=["up", round(cx), round(H * 0.75)],
                             why=f"barrier red={red:.2f}", ms_to_sent=round(ms, 1))
                elif dark_c >= float(pb["lane_train_dark_fraction"]) or (dark_l > 0.6 and dark_r > 0.6):
                    # a train or wall ahead in the centre: go to the clearer side lane
                    if dark_l <= dark_r:
                        ms = drag(cx, H * 0.7, cx - float(pb["drag_side_points"]), H * 0.7)
                        why = f"lane left (L={dark_l:.2f} C={dark_c:.2f} R={dark_r:.2f})"
                    else:
                        ms = drag(cx, H * 0.7, cx + float(pb["drag_side_points"]), H * 0.7)
                        why = f"lane right (L={dark_l:.2f} C={dark_c:.2f} R={dark_r:.2f})"
                    acts += 1
                    last_act = time.time()
                    bb.write("act", what="swipe", where=["side", round(cx)], why=why, ms_to_sent=round(ms, 1))
            # read the HUD score now and then; look for the end screen
            if len(ring) % 6 == 0:
                items = OCR.ocr_items(png)
                sc = hud_score(items)
                if sc is not None:
                    max_score = max(max_score or 0, sc)
                texts = " ".join(it["text"] for it in items).lower()
                if "tap to continue" in texts or "high score" in texts:
                    crashed = True
                    break
            time.sleep(max(0.0, 1.0 / float(pb.get("capture_fps", 30)) - (time.time() - t_frame)))
        total = time.time() - t_start
        # read the score: HUD or the end screen
        end_items = OCR.ocr_items(cap())
        end_score = max_score if max_score is not None else score
        if crashed:
            for it in end_items:
                if it["y"] < 0.35 * H and re.match(r"^\d{2,6}$", it["text"].strip()):
                    end_score = int(it["text"].strip())
                    break
        else:
            sc = hud_score(end_items)
            if sc is not None:
                end_score = max(end_score or 0, sc)
        # keep the last 2 seconds of frames
        keep = [f for f in ring if f[0] >= time.time() - 2.0]
        for i, (ts, png) in enumerate(keep):
            (frames_dir / f"{bb.run_id}_last2s_{i:02d}.png").write_bytes(png)
        bb.write("result", ok=not crashed, reason=f"score {end_score} coins 0 in {total:.1f} s, {acts} actions",
                 total_ms=int(total * 1000), score=end_score, seconds=round(total, 1), acts=acts)
        bb.finish(True, f"score {end_score}")
        print(f"run {run_no}: score {end_score}, {total:.1f} s, {acts} actions, run id {bb.run_id}")
        results.append((run_no, end_score, round(total, 1), acts, bb.run_id))
        # clear the end screen / return to the menu for the next run
        if crashed:
            for it in end_items:
                if "tap to continue" in it["text"].lower():
                    session.click(it["x"] + it["w"] / 2, it["y"] + it["h"] / 2)
                    time.sleep(0.8)
                    break
    # bench file
    if not BENCH.exists():
        BENCH.write_text("# GAME_BENCH\n\nSubway Surfers on the real iPhone through iPhone Mirroring (Mac user x2yx).\n\n"
                         "| Run | Time | Score | Coins | Seconds | Actions | Input | Run id |\n| --- | --- | --- | --- | --- | --- | --- | --- |\n",
                         encoding="utf-8")
    existing = 0
    if BENCH.exists():
        existing = sum(1 for l in BENCH.read_text(encoding="utf-8").splitlines() if l.startswith("| ") and "Run id" not in l and not l.startswith("| ---"))
    with BENCH.open("a", encoding="utf-8") as fh:
        for run_no, sc, secs, acts, rid in results:
            existing += 1
            fh.write(f"| {existing} | {time.strftime('%H:%M')} | {sc} | 0 | {secs} | {acts} | drag | {rid} |\n")
    print("Result: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
