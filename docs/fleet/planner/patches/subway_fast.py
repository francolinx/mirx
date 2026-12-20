"""Fast frame helpers for the Subway Surfers loop (planner patch for M-24, Steps 2 and 3).

Why: the loop at MLOOP60 PNG-encodes every capture, decodes each frame four or five times and walks
about 148,000 pixels in pure Python to find the runner. That is about 7 frames a second. These
helpers work on ONE raw BGRA numpy frame per tick; every read below costs well under a millisecond.

Written by the planner, which cannot run Quartz or see the phone. The numpy parts are tested on
synthetic frames (run this file: `python subway_fast.py`). The capture part is standard Quartz but
untested here: check the channel order once with `check_channel_order` before trusting colours.
Copy what is useful into scripts/mac/ or src/mirx/agents/ and adapt names; do not import from docs/.
"""

from __future__ import annotations

import io
import threading
import time

import numpy as np

# ---------- capture (macOS only) ----------

def capture_bgra(Q, window_id: int):
    """One raw frame of one window: (H, W, 4) uint8 array, channels B, G, R, A. None on failure.
    Nominal resolution, so 1 pixel = 1 window point and the old coordinates still apply."""
    opts = Q.kCGWindowImageBoundsIgnoreFraming | getattr(Q, "kCGWindowImageNominalResolution", 1 << 4)
    img = Q.CGWindowListCreateImage(Q.CGRectNull, Q.kCGWindowListOptionIncludingWindow, int(window_id), opts)
    if img is None:
        return None
    w, h, bpr = int(Q.CGImageGetWidth(img)), int(Q.CGImageGetHeight(img)), int(Q.CGImageGetBytesPerRow(img))
    data = Q.CGDataProviderCopyData(Q.CGImageGetDataProvider(img))
    if data is None or w <= 0 or h <= 0:
        return None
    try:
        buf = np.frombuffer(data, dtype=np.uint8)
    except TypeError:
        buf = np.frombuffer(bytes(data), dtype=np.uint8)
    if buf.size < h * bpr:
        return None
    return buf[: h * bpr].reshape(h, bpr)[:, : w * 4].reshape(h, w, 4)


def frame_to_png(frame) -> bytes:
    """PNG bytes of a BGRA frame. Only for the OCR worker and debug frames, never in the reflex path."""
    from PIL import Image
    h, w = frame.shape[:2]
    im = Image.frombuffer("RGBA", (w, h), np.ascontiguousarray(frame).tobytes(), "raw", "BGRA", 0, 1)
    out = io.BytesIO()
    im.convert("RGB").save(out, format="PNG", compress_level=1)
    return out.getvalue()


def check_channel_order(frame, png_bytes) -> bool:
    """True when the raw frame and a PNG of the same instant agree on colour (run once at start)."""
    from PIL import Image
    ref = np.asarray(Image.open(io.BytesIO(png_bytes)).convert("RGB"))
    if ref.shape[:2] != frame.shape[:2]:
        return False
    rgb = frame[..., [2, 1, 0]].astype(np.int16)
    return float(np.abs(rgb - ref.astype(np.int16)).mean()) < 12.0


# ---------- colour masks (same thresholds as phone_subway_play.py) ----------

def _bgr(a):
    return a[..., 0], a[..., 1], a[..., 2]


def red_mask(a):
    b, g, r = _bgr(a)
    return (r > 165) & (g < 95) & (b < 95)


def dark_mask(a):
    b, g, r = _bgr(a)
    return (r < 75) & (g < 95) & (b < 105)


def yellow_mask(a):
    b, g, r = _bgr(a)
    return (r > 200) & (g > 200) & (b < 140)


def track_mask(a):
    b, g, r = _bgr(a)
    return (b > 150) & (r > 90) & (g > 80)


def grid32(frame):
    """32 x 32 grey thumbnail for the frozen check. Keep the previous one; never recompute it."""
    h, w = frame.shape[:2]
    ys = np.linspace(0, h - 1, 32).astype(int)
    xs = np.linspace(0, w - 1, 32).astype(int)
    small = frame[np.ix_(ys, xs)][..., :3].astype(np.float32)
    return small.mean(axis=2) / 255.0


def frozen(prev_grid, grid, threshold: float = 0.002) -> bool:
    return prev_grid is not None and float(np.abs(prev_grid - grid).mean()) < threshold


# ---------- the runner ----------

def runner_state(frame):
    """(x, y, height) of the lowest bright-yellow blob (same rule as runner_pos), or None."""
    h, w = frame.shape[:2]
    y_top, y_bot = int(h * 0.35), int(h * 0.97)
    x_l, x_r = int(w * 0.20), int(w * 0.80)
    m = yellow_mask(frame[y_top:y_bot, x_l:x_r])
    rows = np.flatnonzero(m.sum(axis=1) >= 6)
    if rows.size == 0:
        return None
    breaks = np.flatnonzero(np.diff(rows) > 4)
    y0 = int(rows[breaks[-1] + 1]) if breaks.size else int(rows[0])
    y1 = int(rows[-1])
    xs = np.nonzero(m[y0:y1 + 1])[1]
    if xs.size == 0:
        return None
    return float(xs.mean()) + x_l, (y0 + y1) / 2.0 + y_top, float(y1 - y0 + 1)


def lane_of(x: float, w: float) -> int:
    return 0 if x < w * 0.42 else 2 if x > w * 0.58 else 1


# ---------- the three lanes ----------

VY, VB = 300.0, 820.0                          # vanishing point y, bottom reference y (calibrate)
LANE_BOTTOM = {0: 0.353, 1: 0.5, 2: 0.647}     # lane centres at y = VB, fractions of the width
HALF_BOTTOM = 0.075                            # half lane width at y = VB, fraction of the width


def lane_bounds(lane: int, y: float, w: float, vy: float = VY) -> tuple[int, int]:
    k = max(0.05, (y - vy) / (VB - vy))
    cx = 0.5 * w + (LANE_BOTTOM[lane] * w - 0.5 * w) * k
    hw = max(6.0, HALF_BOTTOM * w * k)
    return int(max(0, cx - hw)), int(min(w, cx + hw))


def lane_profile(frame, lane: int, y_top: int = 340, y_bot: int = 640, step: int = 4):
    """Per row from y_top to y_bot: (y, red fraction, dark fraction in the lane centre, track fraction)."""
    w = frame.shape[1]
    out = []
    for y in range(y_top, y_bot, step):
        x0, x1 = lane_bounds(lane, y, w)
        if x1 - x0 < 6:
            continue
        strip = frame[y, x0:x1]
        q = (x1 - x0) // 4
        centre = frame[y, x0 + q:x1 - q]
        out.append((y, float(red_mask(strip).mean()), float(dark_mask(centre).mean()),
                    float(track_mask(strip).mean())))
    return out


def lane_obstacles(frame, lane: int, y_top: int = 340, y_bot: int = 640, step: int = 4) -> list[dict]:
    """Obstacles in one lane, NEAREST FIRST (largest y first). kind: low (jump), high (roll),
    blocked (train or full barrier: change lane). Reference rules; check on saved frames."""
    prof = lane_profile(frame, lane, y_top, y_bot, step)
    groups, cur = [], None
    for y, red, dark, track in prof:
        label = "red" if red >= 0.30 else "dark" if dark >= 0.60 else None
        if label is None:
            if cur is not None:
                groups.append(cur)
                cur = None
            continue
        if cur is not None and cur["label"] == label and y - cur["y1"] <= 2 * step:
            cur["y1"] = y
            cur["rows"] += 1
        else:
            if cur is not None:
                groups.append(cur)
            cur = {"label": label, "y0": y, "y1": y, "rows": 1}
    if cur is not None:
        groups.append(cur)
    obs = []
    for g in groups:
        height = g["y1"] - g["y0"] + step
        if g["label"] == "dark":
            if height >= 24:                      # ignore thin dark lines (rails, shadows)
                obs.append({"kind": "blocked", "y_top": g["y0"], "y": g["y1"], "lane": lane})
            continue
        # red: tall = full barrier, short = low barrier, medium with track visible right under it = high
        below = [t for (y, _r, _d, t) in prof if g["y1"] < y <= g["y1"] + 24]
        track_under = bool(below) and float(np.mean(below)) > 0.35
        if height >= 72:
            kind = "blocked"
        elif height <= 36:
            kind = "low"
        else:
            kind = "high" if track_under else "low"
        obs.append({"kind": kind, "y_top": g["y0"], "y": g["y1"], "lane": lane})
    obs.sort(key=lambda o: -o["y"])               # nearest (lowest on screen) first
    return obs


def beside_clear(frame, lane: int, y0: int = 690, y1: int = 820) -> bool:
    """No train or full barrier in `lane` at the runner's own depth (check before a side swipe)."""
    w = frame.shape[1]
    x0, x1 = lane_bounds(lane, (y0 + y1) / 2.0, w)
    box = frame[y0:y1:4, x0:x1:2]
    return float(dark_mask(box).mean()) < 0.25 and float(red_mask(box).mean()) < 0.05


# ---------- time to contact ----------

def ttc_from_track(samples, vy: float = VY, y_contact: float = 760.0):
    """Seconds until an obstacle reaches the runner, from (t_seconds, y_pixels) of its lower edge,
    oldest first (use the last 4 to 6 samples, about 0.2 s). In this perspective 1 / (y - vy) falls
    in a straight line with time. None when there are too few samples or it is not approaching."""
    pts = [(t, 1.0 / (y - vy)) for t, y in samples if y - vy > 5.0]
    if len(pts) < 3:
        return None
    t = np.array([p[0] for p in pts], dtype=float)
    u = np.array([p[1] for p in pts], dtype=float)
    t = t - t[-1]
    if float(t[0]) > -0.03:                         # less than 30 ms of history
        return None
    slope, u_now = np.polyfit(t, u, 1)
    if slope >= -1e-7:
        return None
    return float((u_now - 1.0 / (y_contact - vy)) / (-slope))


def fit_vanishing_y(tracks, lo: int = 200, hi: int = 420) -> float:
    """Calibrate vy from recorded tracks (each a list of (t, y) for one approaching barrier):
    the right vy makes 1 / (y - vy) a straight line in t. Returns the best vy."""
    best, best_err = float(VY), None
    for vy in range(lo, hi, 2):
        err = 0.0
        n = 0
        for tr in tracks:
            pts = [(t, 1.0 / (y - vy)) for t, y in tr if y - vy > 5.0]
            if len(pts) < 4:
                continue
            t = np.array([p[0] for p in pts]); u = np.array([p[1] for p in pts])
            coef = np.polyfit(t, u, 1)
            err += float(np.abs(np.polyval(coef, t) - u).mean() / max(1e-9, np.abs(u).mean()))
            n += 1
        if n and (best_err is None or err / n < best_err):
            best, best_err = float(vy), err / n
    return best


class ObstacleTrack:
    """Remembers (t, y) of the nearest obstacle per lane so ttc can be read every frame."""

    def __init__(self, keep_s: float = 0.35):
        self.keep_s = keep_s
        self.hist: dict[int, list[tuple[float, float]]] = {0: [], 1: [], 2: []}

    def update(self, lane: int, t: float, y: float | None) -> None:
        h = self.hist[lane]
        if y is None or (h and y < h[-1][1] - 30):      # gone, or a new obstacle further away
            h.clear()
        if y is not None:
            h.append((t, float(y)))
        while h and t - h[0][0] > self.keep_s:
            h.pop(0)

    def ttc(self, lane: int, vy: float = VY, y_contact: float = 760.0):
        return ttc_from_track(self.hist[lane], vy, y_contact)


# ---------- OCR off the reflex loop ----------

class OcrWorker(threading.Thread):
    """Runs OCR about once a second on the latest frame, in its own thread. The loop calls
    offer(frame, t) every tick (cheap) and reads .result (never waits)."""

    def __init__(self, ocr_items, period_s: float = 1.0):
        super().__init__(daemon=True)
        self.ocr_items, self.period_s = ocr_items, period_s
        self._latest = None
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self.result = {"t": 0.0, "items": [], "ms": 0.0}

    def offer(self, frame, t: float) -> None:
        with self._lock:
            self._latest = (frame, t)

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        try:
            import objc
            pool = objc.autorelease_pool
        except Exception:  # noqa: BLE001 - not on macOS (tests)
            import contextlib
            pool = contextlib.nullcontext
        while not self._stop.is_set():
            with self._lock:
                item, self._latest = self._latest, None
            if item is None:
                time.sleep(0.02)
                continue
            frame, t = item
            t0 = time.perf_counter()
            try:
                with pool():
                    items = self.ocr_items(frame_to_png(frame.copy()))
                self.result = {"t": t, "items": items, "ms": (time.perf_counter() - t0) * 1000.0}
            except Exception as exc:  # noqa: BLE001 - keep the loop alive; the error is visible
                self.result = {"t": t, "items": [], "ms": 0.0, "error": f"{type(exc).__name__}: {exc}"[:160]}
            self._stop.wait(self.period_s)


# ---------- self test on synthetic frames (no phone needed) ----------

def _synthetic(w: int = 425, h: int = 936, barrier_y: int | None = 500, lane: int = 1, runner_lane: int = 1):
    f = np.zeros((h, w, 4), dtype=np.uint8)
    f[..., 0], f[..., 1], f[..., 2], f[..., 3] = 200, 150, 160, 255      # track colour (B, G, R)
    if barrier_y is not None:
        x0, x1 = lane_bounds(lane, barrier_y, w)
        f[barrier_y - 20:barrier_y, x0:x1, 0:3] = (40, 40, 220)           # a low red barrier
    rx = int(LANE_BOTTOM[runner_lane] * w)
    f[720:770, rx - 12:rx + 12, 0:3] = (60, 230, 240)                     # the runner's yellow shirt
    return f


def _selftest() -> None:
    f = _synthetic()
    r = runner_state(f)
    assert r is not None and abs(r[0] - 212) < 6 and 720 <= r[1] <= 770, r
    assert lane_of(r[0], 425) == 1
    obs = lane_obstacles(f, 1)
    assert obs and obs[0]["kind"] == "low" and 480 <= obs[0]["y"] <= 504, obs
    assert lane_obstacles(f, 0) == [] and lane_obstacles(f, 2) == []
    assert beside_clear(f, 0) and beside_clear(f, 2)
    # two obstacles in one lane: the nearer one must come first
    f2 = _synthetic(barrier_y=420)
    x0, x1 = lane_bounds(1, 600, 425)
    f2[584:600, x0:x1, 0:3] = (40, 40, 220)
    o2 = lane_obstacles(f2, 1)
    assert len(o2) == 2 and o2[0]["y"] > o2[1]["y"], o2
    # time to contact: an obstacle 1.0 s away, sampled at 30 fps for 0.2 s
    vy, yc = VY, 760.0
    u_c = 1.0 / (yc - vy)
    k = 2.0 * u_c                                    # u falls by k per second: starts at 3 u_c, contact at 1.0 s
    samples = [(t, vy + 1.0 / (3.0 * u_c - k * t)) for t in np.arange(0.0, 0.21, 1 / 30)]
    ttc = ttc_from_track(samples, vy, yc)
    assert ttc is not None and abs(ttc - (1.0 - samples[-1][0])) < 0.03, ttc
    assert abs(fit_vanishing_y([samples]) - vy) <= 4
    tr = ObstacleTrack()
    for t, y in samples:
        tr.update(1, t, y)
    assert abs(tr.ttc(1, vy, yc) - ttc) < 1e-6
    # speed: all reads for one frame
    t0 = time.perf_counter()
    for _ in range(200):
        runner_state(f); [lane_obstacles(f, ln) for ln in (0, 1, 2)]; grid32(f)
    ms = (time.perf_counter() - t0) * 1000.0 / 200
    png = frame_to_png(f)
    assert check_channel_order(f, png)
    print(f"selftest ok: {ms:.2f} ms per frame for runner + three lanes + frozen grid (was about 100 ms)")


if __name__ == "__main__":
    _selftest()
