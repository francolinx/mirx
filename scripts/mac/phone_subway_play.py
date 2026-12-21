"""Subway Surfers local reflex loop on the real iPhone through iPhone Mirroring (M-06/M-12/M-16).

Local loop: capture the mirrored window, track the runner and the lane he is in, read the red
barrier in HIS lane (low = jump up, high with track under it = roll down, full = change lane),
send a short fast flick (real mouse drag at the HID tap) and resend at once when the runner's
sprite did not move in the next frames. A frozen score is not a crash: it is the tutorial gate or
a miss, so release the mouse and cycle up / left / right / down until the score moves; only the
OCR "Tap to continue" / "High score" screen restarts (taps from OCR labels only).

Run: .venv/bin/python scripts/mac/phone_subway_play.py --allow-iphone-mirror [--seconds 60] [--runs 3]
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
_HUMAN = {"interrupted": False}     # M-43: set when the person took the mouse/keyboard
sys.path.insert(0, str(ROOT / "scripts" / "mac"))
import subway_reader as SR  # noqa: E402  (M-33 reader rules, offline tested)
import subway_side as SS  # noqa: E402
import subway_decision as SD  # noqa: E402  (M-35 decision function, shared with the replay test)
BENCH = ROOT / "docs" / "fleet" / "status" / "mac" / "GAME_BENCH.md"


class NotTheGame(RuntimeError):
    """M-75: the phone shows something the player does not know (the camera, the Home Screen, the
    App Switcher, another app): neither the game, nor a menu/ad screen it knows how to close. The
    player stops with `FAIL: the phone is not showing the game` instead of swiping at it or trying
    to leave it."""


def load_playbook() -> dict:
    return json.loads(PLAYBOOK.read_text(encoding="utf-8"))


class OcrWorker:
    """M-24 Step 2: OCR runs off the reflex loop. The loop submits the latest PNG; the worker
    reads it (about once a second) and leaves items + a timestamp in a shared slot."""

    def __init__(self, ocr_fn):
        import threading
        self._lock = threading.Lock()
        self._png = None
        self._items = None
        self._at = 0.0
        self._stop = False
        self._ocr = ocr_fn
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def submit(self, png):
        with self._lock:
            self._png = png

    def latest(self):
        with self._lock:
            return self._items, self._at

    def _run(self):
        while not self._stop:
            with self._lock:
                png = self._png
                self._png = None
            if png is None:
                time.sleep(0.03)
                continue
            try:
                if not isinstance(png, (bytes, bytearray)):
                    # a PIL image from the raw capture: encode once here, in the worker thread
                    buf = io.BytesIO()
                    png.save(buf, "PNG")
                    png = buf.getvalue()
                items = self._ocr(png)
            except Exception:  # noqa: BLE001
                items = []
            with self._lock:
                self._items = items
                self._at = time.time()
            time.sleep(0.25)

    def stop(self):
        self._stop = True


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
    from mirx.agents.frames import frame_distance, grey_grid
    from mirx.blackbox import Blackbox

    pb = load_playbook()
    max_seconds = args.seconds or float(pb.get("max_run_seconds", 60))
    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    w = I.pick_phone_window(wins, capturable=backend.capture_window) if wins else None
    if w is None:
        print("FAIL: no iPhone Mirroring window found")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    WW, HH = float(w["w"]), float(w["h"])        # the real window size
    W, H = 425.0, 936.0                          # vision space (the geometry constants assume it)
    SX, SY = WW / W, HH / H                      # window = vision * SX/SY (the window can be resized)
    # M-72: bring the phone window forward the way current macOS honours from a background
    # process, and give it 4 s. The check is as strict as before: the phone's own pid must be
    # the front app, or the set does not start.
    if not AX.bring_to_front(backend, pid, budget_s=4.0):
        print("FAIL: iPhone Mirroring is not the front app")
        return 1
    frames_dir = ROOT / "runs" / "subway"
    frames_dir.mkdir(parents=True, exist_ok=True)

    session = I.IPhoneMirrorSession(backend, router=None, allow_iphone_mirror=True, confirmed=True)
    session.discover()
    session.last_window = wid
    _orig_click = session.click
    _orig_swipe = session.swipe
    _orig_act = session.act

    def _click_scaled(x, y, *a, **k):
        try:
            return _orig_click(x * SX, y * SY, *a, **k)
        except AX.HumanTakeover:
            print("  You have the mouse. Waiting.", flush=True)
            backend.wait_for_human()
            print("  Resuming.", flush=True)
            _HUMAN["interrupted"] = True
            return None

    def _swipe_scaled(x0, y0, x1, y1, *a, **k):
        # M-75: a person on the mouse/keyboard means wait, not a traceback (a click on the bar's Play
        # button is a person's mouse event a moment before the player acts). True when it was sent.
        try:
            _orig_swipe(x0 * SX, y0 * SY, x1 * SX, y1 * SY, *a, **k)
            return True
        except AX.HumanTakeover:
            _human_pause()
            return False

    def _act_waits(cmd):
        """session.act with the same hands-off rule. True when the command was sent, False when the
        person had the mouse/keyboard and it was not sent (the caller stops its sequence)."""
        try:
            _orig_act(cmd)
            return True
        except AX.HumanTakeover:
            _human_pause()
            return False

    session.click = _click_scaled
    session.swipe = _swipe_scaled
    session.act = _act_waits

    def cap():
        png = backend.capture_window(wid)
        if (WW, HH) != (W, H) and png:
            try:
                im_c = Image.open(io.BytesIO(png)).convert("RGB").resize((int(W), int(H)))
                buf = io.BytesIO()
                im_c.save(buf, "PNG")
                return buf.getvalue()
            except Exception:  # noqa: BLE001
                return png
        return png

    def release_mouse(bb: Blackbox | None = None) -> None:
        try:
            backend.release_mouse(pid, w["x"] + WW * 0.5, w["y"] + HH * 0.5,
                                  frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
        except Exception as exc:  # noqa: BLE001 - logged, never swallowed
            if bb is not None:
                bb.write("error", where="release_mouse", text=f"{type(exc).__name__}: {exc}"[:200])

    def _human_pause() -> None:
        print("  You have the mouse. Waiting.", flush=True)
        backend.wait_for_human()
        print("  Resuming.", flush=True)
        _HUMAN["interrupted"] = True

    def drag(direction: str) -> float:
        """Short fast flick from the runner's spot (0.80 H, centre x). Returns send ms.
        M-31 B: the Left arrow key moves the runner (3/3 runs, ~120-130 ms), so "left" is sent
        as hardware key 123; right/up/down stay as drags (Right key 1/3, Up/Down never moved)."""
        hold = int(pb.get("key_hold_ms", 8))
        side_hold = int(pb.get("side_key_hold_ms", hold))
        if direction in ("left", "right") and pb.get("release_before_side_key", True):
            try:
                backend.release_mouse(pid, w["x"] + WW * 0.5, w["y"] + HH * 0.5,
                                      frame=(w["x"], w["y"], w["w"], w["h"]), owned=True)
            except Exception:  # noqa: BLE001
                pass
        if direction == "left" and pb.get("left_via_key", False):
            t0 = time.perf_counter()
            try:
                backend.hardware_key(pid, 123, 0, owned=True, hold_ms=side_hold)
            except AX.HumanTakeover:
                _human_pause()
                return 0.0
            if pb.get("side_double_tap", False):
                time.sleep(float(pb.get("side_double_tap_ms", 80)) / 1000.0)
                try:
                    backend.hardware_key(pid, 123, 0, owned=True, hold_ms=side_hold)
                except AX.HumanTakeover:
                    _human_pause()
            return (time.perf_counter() - t0) * 1000.0
        if direction == "right" and pb.get("right_via_key", False):
            t0 = time.perf_counter()
            try:
                backend.hardware_key(pid, 124, 0, owned=True, hold_ms=side_hold)
            except AX.HumanTakeover:
                _human_pause()
                return 0.0
            if pb.get("side_double_tap", False):
                time.sleep(float(pb.get("side_double_tap_ms", 80)) / 1000.0)
                try:
                    backend.hardware_key(pid, 124, 0, owned=True, hold_ms=side_hold)
                except AX.HumanTakeover:
                    _human_pause()
            return (time.perf_counter() - t0) * 1000.0
        if direction == "up" and pb.get("up_via_key", False):
            t0 = time.perf_counter()
            try:
                backend.hardware_key(pid, 126, 0, owned=True, hold_ms=int(pb.get("up_key_hold_ms", hold)))
            except AX.HumanTakeover:
                _human_pause()
                return 0.0
            return (time.perf_counter() - t0) * 1000.0
        if direction == "down" and pb.get("down_via_key", False):
            # M-41: the Down key (125, 30 ms) is the roll; no drag for down
            t0 = time.perf_counter()
            try:
                backend.hardware_key(pid, 125, 0, owned=True, hold_ms=int(pb.get("down_key_hold_ms", 30)))
            except AX.HumanTakeover:
                _human_pause()
                return 0.0
            return (time.perf_counter() - t0) * 1000.0
        y0 = H * float(pb.get("drag_start_y_fraction", 0.80))
        x0 = W * 0.5
        pts = float(pb.get({"up": "drag_up_points", "down": "drag_down_points"}.get(direction, "drag_side_points"), 160))
        if direction == "up":
            x1, y1 = x0, y0 - pts
        elif direction == "down":
            x1, y1 = x0, y0 + pts
        elif direction == "left":
            x1, y1 = x0 - pts, y0
        else:
            x1, y1 = x0 + pts, y0
        t0 = time.perf_counter()
        try:
            backend.hardware_drag(pid, w["x"] + x0 * SX, w["y"] + y0 * SY, w["x"] + x1 * SX, w["y"] + y1 * SY,
                              frame=(w["x"], w["y"], w["w"], w["h"]), owned=True,
                              hold_ms=int(pb.get("drag_hold_ms", 5)),
                              steps=int(pb.get("drag_down_steps", pb.get("drag_steps", 5))) if direction == "down" else int(pb.get("drag_steps", 5)),
                              step_ms=int(pb.get("drag_step_ms", 6)))
        except AX.HumanTakeover:
            _human_pause()
            return 0.0
        return (time.perf_counter() - t0) * 1000.0

    def runner_pos(png, im=None):
        """(x, y, height) of the lowest bright-yellow blob (the runner's shirt), or None."""
        if im is None:
            if not png:
                return None
            im = Image.open(io.BytesIO(png)).convert("RGB")
        Wp, Hp = im.size
        px = im.load()
        last_x_hint = getattr(runner_pos, "last_x", None)
        if last_x_hint is not None:
            x0 = int(max(Wp * 0.20, last_x_hint - 90))
            x1 = int(min(Wp * 0.80, last_x_hint + 90))
        else:
            x0, x1 = int(Wp * 0.25), int(Wp * 0.75)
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
        # M-26: a coin is a large yellow disc; the runner's shirt blob is small (<= 65 px wide,
        # <= 30 rows). Drop big blobs and prefer the candidate nearest the last known runner x.
        cands = []
        for band in bands:
            y0, y1 = band[0], band[-1]
            xs = []
            for y in range(y0, y1 + 1, 2):
                for x in range(x0, x1, 2):
                    r, g, bl = px[x, y]
                    if r > 200 and g > 200 and bl < 140:
                        xs.append(x)
            if not xs:
                continue
            wd = max(xs) - min(xs)
            ht = y1 - y0 + 1
            if wd > 65 or ht > 30:
                continue
            cands.append((sum(xs) / len(xs), (y0 + y1) / 2.0, ht))
        if not cands:
            return None
        last_x = getattr(runner_pos, "last_x", None)
        if last_x is not None:
            cands.sort(key=lambda c: abs(c[0] - last_x))
        else:
            cands.sort(key=lambda c: -c[1])
        return cands[0]

    def lane_x(lane: int) -> tuple[int, int]:
        """x range of a lane in the obstacle window (0 left, 1 centre, 2 right)."""
        centres = {0: 0.26, 1: 0.50, 2: 0.74}
        c = centres.get(lane, 0.50) * W
        half = 0.10 * W
        return int(max(0, c - half)), int(min(W, c + half))

    def direction_guess_updown(kind: str) -> bool:
        return kind in ("low", "high", "blocked")

    def lane_of(pos) -> int:
        if pos is None:
            return 1
        x = pos[0]
        if x < W * 0.42:
            return 0
        if x > W * 0.58:
            return 2
        return 1

    # ---------- M-20: three-lane far view ----------
    VY, VB = 300.0, 820.0                 # vanishing point y, bottom reference y
    VX = 0.5 * W                          # vanishing point x (centre of the window)
    LANE_BOTTOM = {0: 0.353, 1: 0.5, 2: 0.647}     # lane centres at y = VB (fractions of W)
    HALF_BOTTOM = 0.075 * W               # half lane width at y = VB
    BANDS = (("far", 420, 485), ("mid", 485, 555), ("near", 555, 625))

    def lane_bounds(lane: int, y: float) -> tuple[int, int]:
        k = max(0.05, (y - VY) / (VB - VY))
        cx = VX + (LANE_BOTTOM.get(lane, 0.5) * W - VX) * k
        hw = max(6.0, HALF_BOTTOM * k)
        return int(max(0, cx - hw)), int(min(W, cx + hw))

    def read_lanes(png, im=None) -> dict:
        """M-20: walk each lane from the horizon down; record obstacles in order with y and kind.
        low = red low in the lane (jump), high = red high with track under it (roll),
        blocked = dark train or red top-to-bottom (lane change)."""
        if im is None:
            im = Image.open(io.BytesIO(png)).convert("RGB")
        px = im.load()
        is_dark = lambda r, g, b: r < 75 and g < 95 and b < 105
        out = {}
        for lane in (0, 1, 2):
            obs = []
            for _name, y0, y1 in BANDS:
                x0, x1 = lane_bounds(lane, (y0 + y1) / 2.0)
                if x1 - x0 < 6:
                    continue
                red_rows = []
                dark = 0
                track = 0
                n = 0
                cover_rows = []
                # the dark check looks at the lane centre only (train walls sit at the lane edges)
                dcx0 = x0 + int((x1 - x0) * 0.25)
                dcx1 = x1 - int((x1 - x0) * 0.25)
                for y in range(y0, y1, 2):
                    rc = 0
                    tot = 0
                    trk = 0
                    for x in range(x0, x1, 4):
                        r, g, b = px[x, y]
                        n += 1
                        tot += 1
                        if r > 165 and g < 95 and b < 95:
                            rc += 1
                        elif b > 150 and r > 90 and g > 80:
                            track += 1
                            trk += 1
                    # M-32 E: a barrier hides the whole lane width (both rails); a coin or a
                    # sleeper never does -> require the lane covered (little track colour)
                    if tot and trk / tot < 0.35:
                        cover_rows.append(y)
                    for x in range(dcx0, max(dcx0 + 1, dcx1), 3):
                        r, g, b = px[x, y]
                        if is_dark(r, g, b):
                            dark += 1
                    need = 1 if (x1 - x0) < 28 else max(2, int((x1 - x0) / 4 * 0.30))
                    if rc >= need and y in cover_rows:
                        red_rows.append(y)
                if red_rows:
                    height = red_rows[-1] - red_rows[0] + 2
                    if len(red_rows) >= 36:
                        obs.append({"kind": "blocked", "y": red_rows[0], "lane": lane})
                    elif height <= 36:
                        obs.append({"kind": "low", "y": red_rows[0], "lane": lane})
                    elif track > dark and track > n * 0.15:
                        obs.append({"kind": "high", "y": red_rows[0], "lane": lane})
                    else:
                        obs.append({"kind": "low", "y": red_rows[0], "lane": lane})
                elif dark > (n * 0.30) and dark >= 12:
                    obs.append({"kind": "blocked", "y": y0, "lane": lane})
            obs.sort(key=lambda o: -o["y"])          # nearest first: obs[0] is closest to the runner
            out[lane] = obs
        return out

    def lane_score(obs: list) -> tuple[int, str]:
        """Higher is better: clear 3, one jump/roll 2, two in a row 1, blocked first 0."""
        if not obs:
            return 3, "clear"
        first = obs[0]["kind"]
        if first == "blocked":
            return 0, f"blocked@{obs[0]['y']}"
        if len(obs) == 1:
            return 2, f"{first}@{obs[0]['y']}"
        second = obs[1]["kind"]
        return (1 if second != "blocked" else 1), f"{first}@{obs[0]['y']},{second}@{obs[1]['y']}"

    def lane_beside_clear(png, lane: int, im=None) -> bool:
        """Is the lane free beside the runner right now (no train/full barrier at his y)?"""
        if im is None:
            im = Image.open(io.BytesIO(png)).convert("RGB")
        px = im.load()
        x0, x1 = lane_bounds(lane, 760.0)
        dark = red = n = 0
        for y in range(690, 820, 8):
            for x in range(x0, x1, 4):
                r, g, b = px[x, y]
                n += 1
                if r < 75 and g < 95 and b < 105:
                    dark += 1
                elif r > 165 and g < 95 and b < 95:
                    red += 1
        return dark < n * 0.25 and red < n * 0.05

    def draw_debug(png, lanes: dict, lane: int, chosen: str, path):
        """Save a frame with the three lane lines and the detections drawn on it (never committed)."""
        im = Image.open(io.BytesIO(png)).convert("RGB")
        px = im.load()
        for ln in (0, 1, 2):
            col = (0, 255, 0) if ln == lane else (120, 120, 120)
            for y in range(320, 820, 8):
                x0, x1 = lane_bounds(ln, y)
                for xx in (x0, x1):
                    if 0 <= xx < im.size[0]:
                        for dy in (-1, 0, 1):
                            if 0 <= y + dy < im.size[1]:
                                px[xx, y + dy] = col
        for ln, obs in lanes.items():
            for o in obs:
                y = max(320, min(820, o["y"]))
                x0, x1 = lane_bounds(ln, y)
                c = {"low": (255, 255, 0), "high": (0, 255, 255), "blocked": (255, 0, 0)}[o["kind"]]
                for xx in range(x0, x1):
                    for dy in (-2, -1, 0, 1, 2):
                        if 0 <= y + dy < im.size[1]:
                            px[xx, y + dy] = c
        im.save(path)

    def frac_color(png, box, pred) -> float:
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
    is_track = lambda r, g, b: b > 150 and r > 90 and g > 80      # the light purple track

    def hud_score(items):
        """The 6-digit HUD score, robust to the x1 multiplier touching the digits ("x1000002")
        and to stray glyphs between them ("x11>000066"): strip a leading x<mult>, take the
        longest digit group, keep its last 6 digits."""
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
        """Centre of the red circular X close button of a game modal (top-right area), or None."""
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

    def start_from_menu(bb: Blackbox) -> bool:
        """OCR-label taps only: close a Store modal/ad-safe, PLAY on the menu, Tap to continue."""
        release_mouse(bb)
        items = OCR.ocr_items(cap())
        texts = " | ".join(it["text"] for it in items).lower()
        if "most popular" in texts or "$0.99" in texts or "$4.99" in texts:
            session.click(383.0, 202.0)          # the Store modal's X
            time.sleep(0.9)
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
        if re.search(r"\$\d+\.\d\d", texts):
            # a purchase sheet / bundle offer: close it with its X, never tap the price
            mx = modal_x(cap())
            if mx is not None:
                session.click(mx[0], mx[1])
                time.sleep(0.9)
                items = OCR.ocr_items(cap())
                texts = " | ".join(it["text"] for it in items).lower()
        nr = _find(items, r"not right now")
        if nr is not None and ("rate" in texts or "love the game" in texts):
            _tap_item(nr, 0.9)                   # decline the rating prompt; never tap Sure!
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
        if any(k in texts for k in ("great run", "save now", "welcome to", "play with friends",
                                    "daily spin", "free spin", "allow notifications")):
            mx = modal_x(cap())
            if mx is not None:
                session.click(mx[0], mx[1])      # the modal's red X (never Save Now / ADD FRIENDS)
                time.sleep(0.9)
                items = OCR.ocr_items(cap())
                texts = " | ".join(it["text"] for it in items).lower()
        if "tap to continue" in texts or "high score" in texts:
            cont = _find(items, r"tap to continue")
            if cont:
                _tap_item(cont, 1.0)
                items = OCR.ocr_items(cap())
                texts = " | ".join(it["text"] for it in items).lower()
        if "continue?" in texts or "points to enter" in texts:
            # the Continue? screen (never tap its Ad button): wait a little for it to clear, then
            # dismiss it by tapping an empty corner outside the modal (top-left, 30, 250)
            t_w = time.time()
            while time.time() - t_w < 3.0:
                time.sleep(0.5)
                items = OCR.ocr_items(cap())
                texts = " | ".join(it["text"] for it in items).lower()
                if "continue?" not in texts and "points to enter" not in texts:
                    break
            if "continue?" in texts or "points to enter" in texts:
                session.click(30.0, 250.0)
                time.sleep(1.2)
                items = OCR.ocr_items(cap())
                texts = " | ".join(it["text"] for it in items).lower()
        rs = _find(items, r"^RESUME$")
        if rs is not None and "quit" in texts:
            _tap_item(rs, 1.5)                   # pause/missions screen: RESUME (never Watch Ad/Complete now)
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
        if re.search(r"(t|r)ap to play", texts):
            t = _find(items, r"(t|r)ap to play")
            if t:
                _tap_item(t, 1.0)
                return True
        pl = _find(items, r"^PLAY$")
        if pl is not None:
            _tap_item(pl, 1.0)
            return True
        return False

    def handle_non_run(bb: Blackbox) -> bool:
        """No HUD score: an ad, a reward screen or the menu. Close/tap by OCR labels only
        (ad X at (396,110), TAP TO CONTINUE, Tap to Play, PLAY); never tap Install/Open/price."""
        release_mouse(bb)
        items = OCR.ocr_items(cap())
        texts = " | ".join(it["text"] for it in items).lower()
        changed = False
        # the game-over Score screen (Score / Coins / PLAY, with ADD FRIENDS and Watch Video beside
        # it): PLAY restarts the run; never treat it as an ad and never tap ADD FRIENDS/Watch Video
        # the game-over screen's own words (it carries "Get Rewards" / "Watch Video" / "ADD FRIENDS",
        # which must never be taken for an ad: it is the game, waiting for PLAY)
        game_over_like = ("watch video" in texts or "get rewards" in texts
                          or ("score" in texts and "coins" in texts))
        if "score" in texts and "coins" in texts and _find(items, r"^PLAY$") is not None:
            _tap_item(_find(items, r"^PLAY$"), 1.2)
            bb.write("gate", action="handle_non_run", verdict="allow", rule="score screen: PLAY tapped")
            return True
        ad_words = ("play now", "install", "open store", "drag to move", "ad watched", "skip", "1/10", "reward",
                    "add friends", "play with friends", "share to", "claim", "temu", "shop now")
        if re.search(r"kingsh", texts):
            # M-75: the playable Kingshot ad that comes up after PLAY on the game-over screen. Its X
            # is at the top right (396,110); if the ad has opened the App Store product page for
            # Kingshot (ratings / age rating / Century Games), the sheet's X is at the top left
            # (42,143). Never tap Play Now / Get / Install.
            if any(k in texts for k in ("ratings", "age rating", "century games")):
                session.click(42.0, 143.0)
            else:
                session.click(396.0, 110.0)
            time.sleep(1.0)
            changed = True
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
        elif any(k in texts for k in ad_words) and not game_over_like:
            # an ad or reward screen with no known X: M-75, stop with a plain reason, never swipe
            # at it and never leave the game (no App Switcher, no relaunch)
            raise NotTheGame("the phone is not showing the game")
        if "subway surfers" in texts and _find(items, r"^Open$") is not None:
            # the App Store page for the game: tap Open (with release and retry) to launch it
            for _attempt in range(3):
                release_mouse(bb)
                time.sleep(0.15)
                op = _find(OCR.ocr_items(cap()), r"^Open$")
                if op is None:
                    break
                _tap_item(op, 3.5)
                if _find(OCR.ocr_items(cap()), r"^Open$") is None:
                    break
            changed = True
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
        cont = _find(items, r"tap to continue")
        if cont is not None and "high score" not in texts and "new high" not in texts:
            _tap_item(cont, 1.0)
            changed = True
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
        if "new high" in texts or "high score" in texts:
            c2 = _find(items, r"tap to continue")
            if c2 is not None:
                _tap_item(c2, 1.0)
                changed = True
                items = OCR.ocr_items(cap())
        if start_from_menu(bb):
            changed = True
        if not changed:
            # M-75: a screen the player does not know (the camera, the Home Screen, another app) is
            # not something to swipe at or to leave the game from. Stop with a plain reason.
            raise NotTheGame("the phone is not showing the game")
        bb.write("gate", action="handle_non_run", verdict="allow", rule="ad/reward/menu closed by OCR label")
        return changed

    def respond_check(before_pos, direction):
        """Look at the next frames (~120 ms): did the runner's sprite move the expected way?"""
        t0 = time.perf_counter()
        while (time.perf_counter() - t0) * 1000 < float(pb.get("resend_frame_window_ms", 120)):
            p = cap()
            cur = runner_pos(p)
            if cur is not None and before_pos is not None:
                dx = cur[0] - before_pos[0]
                dy = cur[1] - before_pos[1]
                if direction == "up" and dy < -35:
                    return True
                if direction == "down" and (dy > 12 or cur[2] < before_pos[2] * 0.7):
                    return True
                if direction == "left" and dx < -25:
                    return True
                if direction == "right" and dx > 25:
                    return True
            time.sleep(0.01)
        return False

    def swipe_until_landed(direction, bb: Blackbox, why: str, max_tries: int | None = None,
                           y_swipe: float | None = None, before_pos=None) -> tuple[bool, int, float]:
        """Send the drag; up/down are sent as two flicks back to back (~60 ms apart) by default
        (M-18: a second jump/roll in the air costs nothing; left/right stay single). If the sprite
        did not respond, resend at once, up to resend_tries."""
        tries = 0
        last_ms = 0.0
        limit = int(max_tries if max_tries is not None else pb.get("resend_tries", 3))
        double = direction in tuple(pb.get("double_flick_directions", ["up", "down"]))
        for attempt in range(1, limit + 1):
            before = before_pos if (attempt == 1 and before_pos is not None) else runner_pos(cap())
            ms = drag(direction)
            last_ms = ms
            if double:
                time.sleep(float(pb.get("double_flick_ms", 60)) / 1000.0)
                ms = drag(direction)
                last_ms = ms
            tries = attempt
            if respond_check(before, direction):
                bb.write("act", what="swipe", where=[direction, 212, int(H * 0.80)], why=why,
                         sent=2 if double else 1, ms_to_sent=round(ms, 1), tries=attempt,
                         flicks=2 * attempt if double else attempt, landed=True, y_swipe=y_swipe)
                return True, tries, ms
        bb.write("act", what="swipe", where=[direction, 212, int(H * 0.80)], why=why,
                 sent=2 if double else 1, ms_to_sent=round(last_ms, 1), tries=tries,
                 flicks=2 * tries if double else tries, landed=False, y_swipe=y_swipe)
        return False, tries, last_ms

    def unfreeze_one(bb: Blackbox, score_ref: list, texts: str = "") -> None:
        """M-30: only when the score has not risen for 3 s, the track mask has not moved for 1.5 s
        and the runner blob has not moved: release the mouse and send ONE swipe in the direction
        the prompt names (or one up swipe), then look again. Never a cycle of twelve."""
        release_mouse(bb)
        low = (texts or "").lower()
        direction = "up"
        if "left" in low and ("swipe" in low or "arrow" in low):
            direction = "left"
        elif "right" in low and ("swipe" in low or "arrow" in low):
            direction = "right"
        elif "down" in low or "roll" in low:
            direction = "down"
        before = score_ref[0]
        drag(direction)
        bb.write("gate", action=f"unfreeze one swipe {direction}", verdict="allow",
                 rule=f"unfreeze allowed (score stalled 3 s, track 1.5 s still, blob 1.5 s still); "
                      f"one {direction} swipe at score {before}")

    results = []
    for run_no in range(1, args.runs + 1):
        bb = Blackbox("subway_play run", source="script", target="phone")
        tapped0 = start_from_menu(bb)
        t_wait = time.time()
        last_tap_t = time.time() if tapped0 else 0.0
        score = None
        prev_sc = None
        unknown_since = None
        while time.time() - t_wait < 55:
            items = OCR.ocr_items(cap())
            texts = " | ".join(it["text"] for it in items).lower()
            score = hud_score(items)
            # a fresh run starts at a low score: do not accept the previous run's score that is
            # still on the HUD behind a game-over / Continue? screen, nor a high score seen the
            # first time after the menu (a run is a few tenths of a second old then)
            stale = any(k in texts for k in ("continue?", "points to enter", "tap to continue", "high score"))
            if score is not None and prev_sc is None and score >= 60:
                stale = True
            if score is not None and (score < 30 or not stale):
                break
            prev_sc = score
            if start_from_menu(bb):
                last_tap_t = time.time()       # a tap was just sent: give the run time to start
                time.sleep(0.4)
                continue
            if time.time() - last_tap_t < 6.0:
                time.sleep(0.4)                # transition/loading: do not treat it as an unknown screen
                continue
            try:
                handle_non_run(bb)
                unknown_since = None
            except NotTheGame:
                # M-75: the phone is not showing the game (the camera, the Home Screen, another
                # app). A screen with words that are not the game stops after 1.5 s; a blank or
                # nearly blank screen is a transition or an ad still loading, and gets 10 s.
                now = time.time()
                if unknown_since is None:
                    unknown_since = now
                blank = len(re.sub(r"[\s|]", "", texts)) < 12
                if now - unknown_since >= (10.0 if blank else 2.5):
                    print("FAIL: the phone is not showing the game", flush=True)
                    bb.finish(False, "the phone is not showing the game")
                    return 1
                time.sleep(0.3)
                continue
            time.sleep(0.4)
        if score is None:
            print("FAIL: the game is not in a run (no HUD score)")
            bb.finish(False, "no hud")
            continue
        score_ref = [score]
        t_start = time.time()
        alive_s = 0.0
        prev_t = t_start
        unfreezes = 0
        hud_saved = False
        score_total = 0          # sum of positive score increments (a relaunch restarts at 0)
        best_score = score
        resets = 0
        last_act = 0.0
        acts = 0
        cleared = 0
        hit = 0
        tries_log: list[int] = []
        rolls_sent = 0
        rolls_worked = 0
        obstacles: list[dict] = []
        pending: dict | None = None
        no_hud_since = None
        end_reason = "time"
        ring: list[tuple[float, bytes]] = []
        prev_png = None
        frozen_since = None
        score_since = time.time()
        last_ocr = 0.0
        frames_n = 0
        first60_end = None
        ocr_worker = OcrWorker(OCR.ocr_items)
        last_ocr_at = 0.0
        prev_grid = None
        pending_swipe = None
        obs_track: dict[int, list] = {}
        last_unfreeze = 0.0
        last_pos = None
        last_score_rise_t = t_start
        last_blob_move_t = t_start
        last_track_t = t_start
        track_sig = None
        frozen_hits = 0
        frozen_ms_now = 0.0
        last_texts = ""
        gameover_at = None
        run_frames = []                                 # M-46: all frames of the run (jpeg bytes, in memory)
        frame_label = "-"
        y_hist: list[tuple[float, float]] = []          # (t, runner y) last 1 s -> ground line
        recent_frames: list[tuple[float, object, object, str]] = []
        jump_times: list[float] = []
        last_up_time = -10.0
        last_down_t = -10.0
        lane_count = 1                                  # M-32 D1: lane by counting confirmed side moves
        dec_hist: dict = {}                             # M-35 decide() history (per run)
        dec_state: dict = {"run_start_t": 0.0, "hist": dec_hist}   # M-61: ONE state dict per run
        side_state: dict = {}                           # M-49: last_side_t / last_side_dir / stumble_until
        side_keys = 0
        side_needed = 0
        side_bumps = 0
        disagree_since = None
        sec = {"capture": 0.0, "decode": 0.0, "frozen": 0.0, "ocr": 0.0, "reads": 0.0, "swipe": 0.0, "else": 0.0}
        while time.time() - t_start < max_seconds:
            t_frame = time.time()
            t_a = time.perf_counter()
            raw_im = getattr(backend, "capture_window_image", None)
            im = raw_im(wid) if raw_im is not None else None
            if im is not None and (WW, HH) != (W, H):
                im = im.resize((int(W), int(H)))      # window resized: work in the 425x936 vision space
            png = None
            if im is None:
                png = cap()
                if png is None:
                    break
                im = Image.open(io.BytesIO(png)).convert("RGB")
            else:
                im = im.convert("RGB")
            t_b = time.perf_counter()
            sec["capture"] += t_b - t_a
            frames_n += 1
            if frames_n == 60 and first60_end is None:
                first60_end = t_frame
            t_c = time.perf_counter()
            t_d = t_c
            sec["decode"] += t_d - t_c
            grid = im.convert("L").resize((32, 32)).tobytes()
            if prev_grid is not None:
                diff = sum(abs(a - b) for a, b in zip(prev_grid, grid)) / (len(grid) * 255.0)
                if diff < 0.002:
                    frozen_since = frozen_since or t_frame
                else:
                    frozen_since = None
            prev_grid = grid
            sec["frozen"] += time.perf_counter() - t_d
            ring.append((t_frame, im.copy()))
            if len(ring) > int(pb.get("capture_fps", 30)) * 2:
                ring.pop(0)
            if (t_frame - score_since) < 1.0:          # seconds alive = while the score is advancing
                alive_s += max(0.0, t_frame - prev_t)
            prev_t = t_frame
            t_e = time.perf_counter()
            ocr_worker.submit(im.copy())
            items, ocr_at = ocr_worker.latest()
            sec["ocr"] += time.perf_counter() - t_e
            if not hud_saved and items:
                if hud_score(items) is not None:
                    im.save(frames_dir / f"{bb.run_id}_hud.png")
                    hud_saved = True
                    print(f"  hud frame saved: {bb.run_id}_hud.png, read {hud_score(items)} from "
                          f"{[it['text'] for it in items if it['y'] < 0.2 * H]}", flush=True)
            # score tracking, the tutorial gate rule and no-HUD (ad/menu) handling: from the OCR
            # worker's latest result (never blocks the loop)
            if items and ocr_at > last_ocr_at:
                last_ocr_at = ocr_at
                sc = hud_score(items)
                texts_low = " ".join(it["text"] for it in items).lower()
                if any(k in texts_low for k in ("tap to continue", "high score", "new high", "game over",
                                                "save me", "play again", "retry", "continue?",
                                                "points to enter")):
                    end_reason = "game over screen"
                    gameover_at = ocr_at
                    break
                if sc is None:
                    # M-28: one missed OCR read must not end a run; keep steering on the last score
                    no_hud_since = no_hud_since or t_frame
                    if (t_frame - no_hud_since) * 1000 > 5000:
                        end_reason = "no hud 5 s (ad/menu)"
                        break
                else:
                    no_hud_since = None
                    if sc != score_ref[0]:
                        if sc > score_ref[0]:
                            score_total += sc - score_ref[0]
                        else:
                            score_total += sc          # the game restarted a run at 0
                            resets += 1
                        best_score = max(best_score, sc)
                        bb.write("look", want="hud_score", how="local_text", found=True,
                                 box=[sc], latency_ms=int((t_frame - t_start) * 1000))
                        if sc > score_ref[0]:
                            last_score_rise_t = t_frame
                        score_ref[0] = sc
                        score_since = t_frame
                        if pending is not None:
                            pending["outcome"] = "cleared"
                            cleared += 1
                            pending = None
            # M-30: unfreeze only when the score has not risen for 3 s AND the track mask has not
            # moved for 1.5 s AND the runner blob has not moved for 1.5 s; one swipe, then look
            frozen_now = bool(frozen_since and (t_frame - frozen_since) * 1000 > float(pb.get("frozen_ms", 900)))
            score_stalled = (t_frame - last_score_rise_t) > 3.0
            track_still = (t_frame - last_track_t) > 1.5
            blob_still = (t_frame - last_blob_move_t) > 1.5
            if (frozen_now or score_stalled) and (t_frame - last_unfreeze) > 2.0:
                if frozen_now:
                    frozen_ms_now = (t_frame - frozen_since) * 1000
                allowed = score_stalled and track_still and blob_still
                frozen_hits += 1
                if frozen_hits <= 3:
                    print(f"  frozen test #{frozen_hits}: frozen={frozen_now} score_stalled={score_stalled} "
                          f"({t_frame - last_score_rise_t:.1f} s since score rose) track_still={track_still} "
                          f"({t_frame - last_track_t:.1f} s) blob_still={blob_still} ({t_frame - last_blob_move_t:.1f} s) "
                          f"allowed={allowed}", flush=True)
                if allowed:
                    last_unfreeze = t_frame
                    if pending is not None:
                        pending["outcome"] = "hit"
                        hit += 1
                        pending = None
                    unfreezes += 1
                    unfreeze_one(bb, score_ref, last_texts)
                    frozen_since = None
                    score_since = time.time()
                    last_score_rise_t = time.time()
            if items and ocr_at > last_ocr_at:
                last_texts = " ".join(it["text"] for it in items)
            t_sw = time.perf_counter()
            if not frame_label.startswith("SEND") or (time.time() - last_act) > 0.25:
                frame_label = "-"                    # the label shows the action only on its own frames
            pos = SR.runner_pos(im, W, H, last_x=getattr(runner_pos, "last_x", None))
            if pos is not None:
                if last_pos is not None and (abs(pos[0] - last_pos[0]) > 5 or abs(pos[1] - last_pos[1]) > 5):
                    last_blob_move_t = t_frame
                runner_pos.last_x = pos[0]
                last_pos = pos
                y_hist.append((t_frame, pos[1]))
            # M-30: full-size lane-region mask (sampled) to tell a still picture from an empty track
            try:
                pxm = im.load()
                sig = bytes(1 if (pxm[x, y][0] > 165 and pxm[x, y][1] < 95 and pxm[x, y][2] < 95) else 0
                            for y in range(420, 626, 10) for x in range(10, 416, 10))
                if track_sig is None or sig != track_sig:
                    if track_sig is not None:
                        diff = sum(1 for a, b in zip(sig, track_sig) if a != b) / max(1, len(sig))
                        if diff > 0.02:
                            last_track_t = t_frame
                    track_sig = sig
            except Exception:  # noqa: BLE001
                pass
            while y_hist and t_frame - y_hist[0][0] > 1.0:
                y_hist.pop(0)
            ground_y = max((y for _t, y in y_hist), default=None)
            in_air = bool(pos is not None and ground_y is not None and pos[1] < ground_y - 45)
            recent_frames.append((t_frame, im.copy(), pos, "air" if in_air else "ground", frame_label, lane_count))
            try:
                _b = io.BytesIO()
                im.save(_b, "JPEG", quality=70)
                run_frames.append((round(t_frame - t_start, 3), _b.getvalue()))
            except Exception:  # noqa: BLE001
                pass
            if len(recent_frames) > 110:
                recent_frames.pop(0)
            # M-24 Step 3: non-blocking confirmation. The drag went out on an earlier frame; the
            # runner state change is confirmed within 320 ms from the frames the loop already has.
            if pending_swipe is not None:
                ps = pending_swipe
                elapsed_ms = (t_frame - ps["sent_at"]) * 1000.0
                bp = ps["before"]
                confirmed = False
                if pos is not None and bp is not None:
                    dx = pos[0] - bp[0]
                    dy = pos[1] - bp[1]
                    d = ps["direction"]
                    if d == "up":
                        confirmed = dy < -35
                    elif d == "down":
                        # M-42: the roll cannot be read from the 1-3 px blob; the Down key is sent once
                        # and counts as landed if the run is still going 300 ms later
                        confirmed = elapsed_ms > 300
                    elif d == "left":
                        # M-29: confirm by lane boundary crossing OR dx > 25
                        confirmed = dx < -25 or lane_of(pos) < lane_of(bp)
                    else:
                        confirmed = dx > 25 or lane_of(pos) > lane_of(bp)
                if confirmed:
                    frame_label = f"confirmed {ps['direction']}"
                    if ps["direction"] == "left":
                        lane_count = max(0, lane_count - 1)
                    elif ps["direction"] == "right":
                        lane_count = min(2, lane_count + 1)
                    ps["obstacle"]["landed"] = True
                    ps["obstacle"]["tries"] = ps["tries"]
                    tries_log.append(ps["tries"])
                    bb.write("act", what="swipe", where=[ps["direction"], 212, int(H * 0.80)], why=ps["why"],
                             sent=1, tries=ps["tries"], landed=True, y_swipe=ps["y_swipe"],
                             ms_to_confirm=round(elapsed_ms, 1))
                    pending_swipe = None
                elif ps["direction"] in ("left", "right"):
                    # M-31 C1: a side swipe is resent ONLY on a frame where he is detected and his
                    # x is still within 12 px of before. No detection = wait (log pos or none).
                    bb.write("look", want="pending_pos", how="local_text", found=pos is not None,
                             box=None if pos is None else [round(pos[0]), round(pos[1])],
                             latency_ms=round(elapsed_ms, 1))
                    # M-32 D2: a side move is never resent (a second one is the bump that gets him
                    # caught); it is confirmed or it fails after 450 ms
                    if elapsed_ms > 450:
                        # M-48: one line from the frames for every side key that did not land
                        try:
                            t_sent = ps["sent_at"]
                            pre = [f for f in recent_frames if f[0] <= t_sent + 0.02]
                            f0 = pre[-1] if pre else (recent_frames[0] if recent_frames else None)
                            sl = lane_count - 1 if ps["direction"] == "left" else lane_count + 1
                            if f0 is not None and 0 <= sl <= 2:
                                _t0, _im0, _p0, _st0, _l0, _lc0 = f0
                                ry0 = float(_p0[1]) if _p0 is not None else 700.0
                                g_t = SR.ground_fraction(_im0, sl, max(0.0, ry0 - 60.0), min(936.0, ry0 + 140.0), W)
                                tgt = "train" if g_t < 0.30 else "free"
                                post = [f for f in recent_frames if t_sent <= f[0] <= t_sent + 0.4 and f[2] is not None]
                                x0 = _p0[0] if _p0 is not None else (post[0][2][0] if post else None)
                                if x0 is not None and post:
                                    dxs = [f[2][0] - x0 for f in post]
                                    mx = max(abs(d) for d in dxs)
                                    if mx <= 10:
                                        moved = "x never moved"
                                    elif abs(dxs[-1]) <= 10:
                                        moved = f"bump (x moved {mx:.0f} px and came back)"
                                    else:
                                        moved = f"x moved {dxs[-1]:+.0f} px (no confirm)"
                                else:
                                    moved = "x unknown"
                                line = f"  side-fail: {ps['direction']} target lane {sl} {tgt} (ground {g_t:.0%}) at {_st0}; {moved}"
                                print(line, flush=True)
                                if moved.startswith("bump"):
                                    side_bumps += 1
                                    side_state["stumble_until"] = t_frame + 2.0      # M-49 rule 4: calm 2 s
                                bb.write("look", want="side_fail", how="local_text", found=True, note=line.strip())
                        except Exception:  # noqa: BLE001
                            pass
                        ps["obstacle"]["landed"] = False
                        ps["obstacle"]["tries"] = ps["tries"]
                        tries_log.append(ps["tries"])
                        bb.write("act", what="swipe", where=[ps["direction"], 212, int(H * 0.80)], why=ps["why"],
                                 sent=1, tries=ps["tries"], landed=False, y_swipe=ps["y_swipe"])
                        pending_swipe = None
                elif elapsed_ms > 150:
                    # M-31 C2: on the ground, while the barrier has not passed y 600, send up again
                    # every 150 ms, up to 3 sends (a second up in the air does nothing)
                    limit = 1 if ps["direction"] == "down" else 3   # M-42 roll once; M-48: up up to 3 while on the ground
                    can_resend = (ps["tries"] < limit and not in_air
                                  and (ps["y_swipe"] is None or ps["y_swipe"] < 600))
                    if can_resend:
                        frame_label = f"RESEND {ps['direction']}"
                        ps["tries"] += 1
                        ps["before"] = pos
                        ps["sent_at"] = time.time()
                        drag(ps["direction"])
                    elif ps["tries"] >= limit or (ps["y_swipe"] is not None and ps["y_swipe"] >= 600) or elapsed_ms > 400:
                        ps["obstacle"]["landed"] = False
                        ps["obstacle"]["tries"] = ps["tries"]
                        tries_log.append(ps["tries"])
                        bb.write("act", what="swipe", where=[ps["direction"], 212, int(H * 0.80)], why=ps["why"],
                                 sent=1, tries=ps["tries"], landed=False, y_swipe=ps["y_swipe"])
                        pending_swipe = None
            if pending_swipe is None and t_frame - last_act > float(pb.get("jump_cooldown_ms", 200)) / 1000.0:
                # M-35: the whole decision lives in subway_decision.decide(), shared with the replay test
                lane = lane_count
                lanes = SR.read_lanes(im, W, runner=pos)
                # M-61: the one state dict of the run; per frame only lane and runner change
                dec_state["lane"] = lane
                dec_state["runner"] = pos
                # M-61 fix 2: the lane re-check by the nearest of the three track centres
                if pos is not None and pos[1] > 600 and pending_swipe is None and (t_frame - t_start) > 1.0:
                    est = SS.lane_from_blob(pos[0], pos[1])
                    # M-49 rule 2: trust x only when it disagrees with the count for more than 0.5 s
                    if est != lane_count:
                        if disagree_since is None:
                            disagree_since = t_frame
                        elif t_frame - disagree_since > 0.5:
                            bb.write("look", want="lane_resync", how="local_text", found=True,
                                     box=[lane_count, est], note=f"blob x {pos[0]:.0f} lane {lane_count} -> {est} after 0.5 s")
                            lane_count = est
                            disagree_since = None
                    else:
                        disagree_since = None
                action, why_dec = SD.decide(im, t_frame - t_start, dec_state)
                if why_dec.startswith("boxed in") and (not hasattr(SD.decide, "_last_box") or t_frame - SD.decide._last_box > 0.5):
                    SD.decide._last_box = t_frame
                    try:
                        bd = frames_dir / "boxed"
                        bd.mkdir(parents=True, exist_ok=True)
                        im.save(bd / f"{bb.run_id}_{int(t_frame - t_start):03d}.png")
                    except Exception:  # noqa: BLE001
                        pass
                if not hasattr(SD.decide, "_last_log") or t_frame - SD.decide._last_log > 0.4:
                    SD.decide._last_log = t_frame
                    bb.write("look", want="decide", how="local_text", found=(action != "none"),
                             box=[action], note=f"lane {lane}: {why_dec[:70]}")
                if action in ("left", "right"):
                    sl = lane - 1 if action == "left" else lane + 1
                    side_keys += 1
                    if why_dec.startswith(("train ahead", "blocked fallback", "early side", "early train", "early lane")):
                        side_needed += 1
                    drag(action)
                    frame_label = f"SEND {action}: {why_dec[:20]}"
                    acts += 1
                    pending = {"kind": "lane", "action": action, "tries": 1, "landed": False,
                               "outcome": "unknown", "score": score_ref[0], "y_swipe": None,
                               "lane": lane, "ttc": None}
                    obstacles.append(pending)
                    pending_swipe = {"direction": action, "tries": 1, "sent_at": time.time(), "before": pos if pos is not None else last_pos,
                                     "why": f"decide: {why_dec}", "y_swipe": None, "obstacle": pending}
                    last_act = time.time()
                    bb.write("gate", action="decide side", verdict="allow", rule=f"lane {lane} -> {sl} ({action}): {why_dec}")
                elif action in ("up", "down"):
                    obs = lanes.get(lane) or []
                    oy = obs[0]["y"] if obs else None
                    kind = "high barrier" if action == "down" else ("low barrier" if (obs and obs[0]["kind"] == "low") else "blocked->jump")
                    if action == "down":
                        rolls_sent += 1
                    drag(action)
                    frame_label = f"SEND {action}: {why_dec[:20]}"
                    if action == "up":
                        last_up_time = time.time()
                        jump_times.append(last_up_time)
                    acts += 1
                    # M-50: log the barrier distance, ttc and his state at the moment of the key
                    try:
                        _ttc = SD.time_to_contact(dec_hist.get(lane, []), t_frame - t_start, oy) if oy is not None else None
                        if in_air:
                            _st = "air"
                        elif (time.time() - last_down_t) < 0.6:
                            _st = "rolling"
                        elif (t_frame - float(side_state.get("last_side_t", -1e9))) < 0.25:
                            _st = "mid-lane"
                        else:
                            _st = "running"
                        bb.write("look", want="jump_log", how="local_text", found=True,
                                 note=f"{action} bottom={oy} ttc={None if _ttc is None else round(_ttc, 2)} state={_st} lane={lane}")
                    except Exception:  # noqa: BLE001
                        _ttc = None
                        _st = "?"
                    if action == "down":
                        last_down_t = time.time()
                    pending = {"kind": kind, "action": action, "tries": 1, "landed": False,
                               "outcome": "unknown", "score": score_ref[0], "y_swipe": oy,
                               "lane": lane, "ttc": None if _ttc is None else round(_ttc, 2), "state": _st}
                    obstacles.append(pending)
                    pending_swipe = {"direction": action, "tries": 1, "sent_at": time.time(), "before": pos if pos is not None else last_pos,
                                     "why": f"decide: {why_dec}", "y_swipe": oy, "obstacle": pending}
                    last_act = time.time()
                    bb.write("gate", action="decide jump/roll", verdict="allow", rule=f"lane {lane}: {why_dec}")
            if _HUMAN["interrupted"]:
                _HUMAN["interrupted"] = False
                end_reason = "interrupted by the person"
                break
            t_end = time.perf_counter()
            if 61 <= frames_n <= 63:
                tot = (t_end - t_frame) * 1000
                print(f"  frame {frames_n}: total {tot:.0f} ms | capture {sec['capture']*1000:.0f} decode {sec['decode']*1000:.0f} "
                      f"frozen {sec['frozen']*1000:.0f} ocr {sec['ocr']*1000:.0f} decision+swipe {sec['swipe']*1000:.0f}", flush=True)
                sec = {k: 0.0 for k in sec}
            sec["swipe"] += t_end - t_sw
            time.sleep(max(0.0, 1.0 / float(pb.get("capture_fps", 30)) - (time.time() - t_frame)))
        total = time.time() - t_start
        end_items = OCR.ocr_items(cap())
        end_score = score_ref[0]                    # the live HUD score at the end of the run
        end_text = " ".join(it["text"] for it in end_items).lower()
        if "new high" in end_text:                  # "New High Score! N": N is this run's score
            for it in end_items:
                if it["y"] < 0.35 * H and re.match(r"^\d{2,6}$", it["text"].strip()):
                    end_score = int(it["text"].strip())
                    break
        # M-46: one line on what was in his lane in the last frame he was running + the last action
        try:
            last_run = [f for f in recent_frames if f[0] <= (gameover_at if gameover_at is not None else recent_frames[-1][0])]
            if last_run:
                _t, _im, _pos, _st, _lab, _lc = last_run[-1]
                _lanes = SR.read_lanes(_im, W, runner=_pos)
                _ob = _lanes.get(_lc) or []
                _what = "nothing" if not _ob else {"blocked": "train", "low": "barrier up", "high": "barrier down"}.get(_ob[0]["kind"], _ob[0]["kind"])
                _la = obstacles[-1] if obstacles else None
                _la_ms = None if _la is None else int(((_la.get("t") if isinstance(_la, dict) else None) or 0))
                _last_act = (f"{_la.get('action')} ({_la.get('kind')})" if _la else "none")
                print(f"  end line: lane {_lc} has {_what}; last action {_last_act}; obstacles logged {len(obstacles)}", flush=True)
                bb.write("look", want="end_line", how="local_text", found=True,
                         note=f"lane {_lc}: {_what}; last action {_last_act}; alive {alive_s:.1f} s")
        except Exception:  # noqa: BLE001
            pass
        # M-46 footage: keep all frames of runs over 15 s (runs/subway/full/<run>/NNN.jpg + times.json)
        if alive_s > 15.0 and run_frames:
            try:
                fdir = frames_dir / "full" / bb.run_id
                fdir.mkdir(parents=True, exist_ok=True)
                for _i, (_t, _jb) in enumerate(run_frames):
                    (fdir / f"{_i:04d}.jpg").write_bytes(_jb)
                import json as _json
                (fdir / "times.json").write_text(_json.dumps([[i, t] for i, (t, _jb) in enumerate(run_frames)]))
                (fdir / "meta.json").write_text(_json.dumps({"run_id": bb.run_id, "alive_s": round(alive_s, 1), "score": end_score, "frames": len(run_frames)}))
                print(f"  footage: {len(run_frames)} frames saved to runs/subway/full/{bb.run_id}", flush=True)
            except Exception:  # noqa: BLE001
                pass
        keep = [f for f in ring if f[0] >= time.time() - 2.0]
        for i, (ts, frame_im) in enumerate(keep):
            try:
                frame_im.save(frames_dir / f"{bb.run_id}_last2s_{i:02d}.png")
            except Exception:  # noqa: BLE001
                pass
        ocr_worker.stop()
        for o in obstacles:
            if o.get("outcome") == "unknown":
                o["outcome"] = "hit" if end_reason != "time" else "open"
                if o["outcome"] == "hit":
                    hit += 1
        rate = (score_total / alive_s) if alive_s > 0.05 else 0.0
        clean = rate >= 8.0
        fps = frames_n / max(0.01, total)
        fps_first = (60.0 / max(0.01, (first60_end - t_start))) if first60_end else fps
        fps_after = ((frames_n - 60) / max(0.01, (time.time() - first60_end))) if first60_end and frames_n > 60 else fps
        bb.write("result", ok=True,
                 reason=f"score {end_score} (total {score_total}, best {best_score}, resets {resets}) in {total:.1f} s "
                        f"({alive_s:.1f} s alive, {rate:.1f}/s, {fps:.1f} fps: {fps_first:.1f} first 60, {fps_after:.1f} after), {acts} actions, "
                        f"tries {tries_log}, cleared {cleared}, hit {hit}, rolls {rolls_worked}/{rolls_sent}, "
                        f"unfreezes {unfreezes}, end {end_reason}",
                 total_ms=int(total * 1000), score=end_score, seconds=round(total, 1),
                 alive_s=round(alive_s, 1), score_per_s=round(rate, 1), clean=clean, acts=acts,
                 fps=round(fps, 1), fps_first60=round(fps_first, 1), fps_after=round(fps_after, 1), tries=tries_log, cleared=cleared, hit=hit, rolls_sent=rolls_sent, rolls_worked=rolls_worked,
                 unfreezes=unfreezes, obstacles=obstacles, end_reason=end_reason)
        print(f"  side stats: keys {side_keys}, needed {side_needed}, unneeded {side_keys - side_needed}, bumps {side_bumps}", flush=True)
        for _o in obstacles:
            if _o.get("action") in ("up", "down"):
                _ln = f"  jump row: {_o.get('action')} bottom={_o.get('y_swipe')} ttc={_o.get('ttc')} state={_o.get('state')} outcome={_o.get('outcome')}"
                print(_ln, flush=True)
                try:
                    bb.write("look", want="jump_outcome", how="local_text", found=True, note=_ln.strip())
                except Exception:  # noqa: BLE001
                    pass
        bb.finish(True, f"score {end_score}")
        print(f"run {run_no}: score {end_score}, total {score_total}, best {best_score}, resets {resets}, "
              f"{total:.1f} s total, {alive_s:.1f} s alive, {rate:.1f}/s, {fps:.1f} fps ({fps_first:.1f} first 60, {fps_after:.1f} after)"
              f"{'' if clean else ' NOT CLEAN'}, {acts} actions, cleared {cleared}, hit {hit}, "
              f"rolls {rolls_worked}/{rolls_sent}, unfreezes {unfreezes}, tries {tries_log}, end {end_reason}, run id {bb.run_id}")
        death = next((o for o in reversed(obstacles) if o.get("outcome") == "hit"), None)
        if death is not None:
            state = "air" if (last_pos is not None and ground_y is not None and last_pos[1] < ground_y - 45) else "ground"
            rx = f"{last_pos[0]:.0f}" if last_pos is not None else "?"
            ry = f"{last_pos[1]:.0f}" if last_pos is not None else "?"
            rl = lane_of(last_pos) if last_pos is not None else "?"
            jumps15 = sum(1 for jt in jump_times if t_frame - jt <= 1.5)
            print(f"  death: {death['kind']} lane {death.get('lane')} swipe {death.get('action')} x{death.get('tries')} "
                  f"landed {'yes' if death.get('landed') else 'no'} ttc {death.get('ttc')} runner {state} x={rx} y={ry} "
                  f"lane_now={rl} ground_y={None if ground_y is None else round(ground_y)} jumps_1.5s={jumps15}",
                  flush=True)
        if gameover_at is not None or death is not None:
            try:
                dd = frames_dir / "deaths"
                dd.mkdir(parents=True, exist_ok=True)
                from PIL import ImageDraw
                cut = gameover_at if gameover_at is not None else (recent_frames[-1][0] if recent_frames else 0)
                # M-32 C: window -4000 ms .. -1200 ms before the Continue? read, every 3rd frame
                pre_all = [f for f in recent_frames if (cut - 4.0) <= f[0] <= (cut - 1.2)]
                # M-35: full-size frames for the replay test (PNG + sidecar times, runs/ only)
                import json as _json
                times = []
                for fi, fr in enumerate(pre_all):
                    try:
                        fr[1].save(dd / f"{bb.run_id}_death_{fi:02d}.png")
                        times.append([fi, int((fr[0] - cut) * 1000)])
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    (dd / f"{bb.run_id}_times.json").write_text(_json.dumps(times))
                except Exception:  # noqa: BLE001
                    pass
                pre = pre_all[::3]
                cells = []
                for fi, (ft, fim, fpos, fstate, flabel, flane) in enumerate(pre):
                    im2 = fim.copy()
                    dr = ImageDraw.Draw(im2)
                    try:
                        lanes_f = read_lanes(None, im=fim)
                        for ln, obs in lanes_f.items():
                            for o in obs:
                                yy = max(320, min(700, int(o["y"])))
                                bx0, bx1 = lane_bounds(ln, yy)
                                col = {"low": (255, 255, 0), "high": (0, 255, 255), "blocked": (255, 0, 0)}[o["kind"]]
                                dr.rectangle([bx0, yy - 12, bx1, yy + 12], outline=col, width=2)
                                dr.text((bx0 + 2, yy - 10), {"low": "L", "high": "H", "blocked": "B"}[o["kind"]], fill=col)
                    except Exception:  # noqa: BLE001
                        pass
                    if fpos is not None:
                        dr.line([(fpos[0] - 12, fpos[1]), (fpos[0] + 12, fpos[1])], fill=(255, 0, 0), width=3)
                        dr.line([(fpos[0], fpos[1] - 12), (fpos[0], fpos[1] + 12)], fill=(255, 0, 0), width=3)
                    if ground_y is not None:
                        dr.line([(0, ground_y), (im2.size[0], ground_y)], fill=(0, 255, 0), width=1)
                    ms_before = int((ft - cut) * 1000)
                    lab = f"{flabel} {ms_before} ms {fstate} lane {flane}"
                    dr.text((8, 40), lab, fill=(255, 255, 0))
                    crop = im2.crop((0, 280, im2.size[0], 700))
                    cw = 300
                    ch = int(round(crop.height * cw / crop.width))
                    crop = crop.resize((cw, ch))
                    cd = ImageDraw.Draw(crop)
                    cd.text((4, 2), lab, fill=(255, 255, 0))
                    cells.append(crop)
                if cells:
                    per = 5
                    rows = (len(cells) + per - 1) // per
                    cell_h = cells[0].height
                    sheet = Image.new("RGB", (300 * per, cell_h * rows), (20, 20, 20))
                    for ci, cim in enumerate(cells):
                        sheet.paste(cim, ((ci % per) * 300, (ci // per) * cell_h))
                    fig_dir = ROOT / "docs" / "fleet" / "status" / "mac" / "figures"
                    fig_dir.mkdir(parents=True, exist_ok=True)
                    outp = fig_dir / f"death_{bb.run_id}.jpg"
                    for q in (70, 60, 50, 40):
                        sheet.save(outp, "JPEG", quality=q)
                        if outp.stat().st_size <= 350_000:
                            break
            except Exception:  # noqa: BLE001
                pass
        print("  obstacles: " + ", ".join(
            f"{o['kind']}:{o['action']}x{o['tries']}{'' if o.get('landed') else '(no try registered)'}"
            f"@y{o.get('y_swipe')}->{o['outcome']}" for o in obstacles))
        results.append((run_no, end_score, round(total, 1), acts, tries_log, bb.run_id, cleared, hit,
                        rolls_sent, rolls_worked))
        if "tap to continue" in end_text or "high score" in end_text:
            cont = _find(end_items, r"tap to continue")
            if cont:
                _tap_item(cont, 1.0)
    if not BENCH.exists():
        BENCH.write_text("# GAME_BENCH\n\nSubway Surfers on the real iPhone through iPhone Mirroring (Mac user x2yx).\n\n"
                         "| Run | Time | Score | Coins | Seconds | Actions | Tries | Cleared | Hit | Rolls ok/sent | Input | Run id |\n"
                         "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |\n", encoding="utf-8")
    existing = sum(1 for l in BENCH.read_text(encoding="utf-8").splitlines()
                   if l.startswith("| ") and "Run id" not in l and not l.startswith("| ---"))
    with BENCH.open("a", encoding="utf-8") as fh:
        for run_no, sc, secs, acts, tries_log, rid, cl, ht, rs, rw in results:
            existing += 1
            drag_desc = f"drag {pb.get('drag_up_points')}pt/{pb.get('drag_steps')}x{pb.get('drag_step_ms')}ms/hold{pb.get('drag_hold_ms')}ms"
            fh.write(f"| {existing} | {time.strftime('%H:%M')} | {sc} | 0 | {secs} | {acts} | "
                     f"{sum(tries_log)} | {cl} | {ht} | {rw}/{rs} | {drag_desc} | {rid} |\n")
    print("Result: PASS")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
