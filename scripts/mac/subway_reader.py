"""M-33 reader rules for Subway Surfers on the winter track (offline testable).

Rules (from the planner's measurements on the death sheets):
1. Barrier pixel: R > 150 and G < 60 and B - G >= 18 (crimson). Scarlet (B - G < 10) is the
   inspector or a hat: never an obstacle.
2. A barrier counts only when its box is also at least 12% white (all channels > 185).
3. A train is a lane box that is at least 45% dark (max channel < 105). A train is never jumped.
4. Jump or roll by height: count the rows of his lane's column that hold crimson. More than 90
   rows (the panel) -> DOWN (high). Fewer (a single bar) -> UP (low).
5. Nothing is sent in the first 2.0 s of a run (the inspector and the dog are in the picture).
6. The runner is never gold (R > 200, G > 140, B < 80): a blob that is mostly gold is a coin.
"""

from __future__ import annotations

VY, VB = 300.0, 820.0
LANE_BOTTOM = {0: 0.353, 1: 0.5, 2: 0.647}
HALF_BOTTOM = 0.075


def is_crimson(r, g, b):
    return r > 150 and g < 60 and (b - g) >= 18


def is_white(r, g, b):
    return r > 185 and g > 185 and b > 185


def is_dark(r, g, b):
    return max(r, g, b) < 105


def is_gold(r, g, b):
    return r > 200 and g > 140 and b < 80


def lane_bounds(lane, y, W=425.0):
    VX = 0.5 * W
    k = max(0.05, (y - VY) / (VB - VY))
    cx = VX + (LANE_BOTTOM.get(lane, 0.5) * W - VX) * k
    hw = max(6.0, HALF_BOTTOM * W * k)
    return int(max(0, cx - hw)), int(min(W, cx + hw))


def lane_stats(px, lane, y0, y1, W=425.0):
    """Crimson rows (list of y), white fraction, dark fraction in the lane column y0..y1."""
    crimson_rows = []
    n = white = dark = 0
    for y in range(int(y0), int(y1), 2):
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            continue
        rc = tot = 0
        for x in range(x0, x1, 2):
            r, g, b = px[x, y]
            tot += 1
            n += 1
            if is_crimson(r, g, b):
                rc += 1
            if is_white(r, g, b):
                white += 1
            if is_dark(r, g, b):
                dark += 1
        if tot and rc / tot >= 0.10:
            crimson_rows.append(y)
    return crimson_rows, white / max(1, n), dark / max(1, n)


def classify_lane(im, lane, W=425.0, y0=300, y1=640):
    """'high' (roll), 'low' (jump), 'blocked' (train: side move) or 'clear', plus the top y."""
    px = im.load()
    crimson_rows, white, dark = lane_stats(px, lane, y0, y1, W)
    if dark >= 0.45:
        return "blocked", y0
    if crimson_rows and white >= 0.12:
        if len(crimson_rows) > 45:        # > 90 rows at step 2
            return "high", crimson_rows[0]
        return "low", crimson_rows[0]
    return "clear", None


def read_lanes(im, W=425.0):
    out = {}
    for lane in (0, 1, 2):
        kind, y = classify_lane(im, lane, W)
        out[lane] = [] if kind == "clear" else [{"kind": kind, "y": y, "lane": lane}]
    return out


def runner_pos(im, W=425.0, H=936.0, last_x=None):
    """(x, y, height) of the runner blob (bright yellow-green shirt), or None. Blobs that are mostly
    gold (R > 200, G > 140, B < 80) are coins and are thrown away."""
    px = im.load()
    x0, x1 = int(W * 0.20), int(W * 0.80)
    rows = {}
    for y in range(int(H * 0.50), int(H * 0.97), 2):
        n = 0
        for x in range(x0, x1, 2):
            r, g, b = px[x, y]
            if r > 200 and g > 200 and b < 140:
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
        gold = tot = 0
        for y in range(y0, y1 + 1, 2):
            for x in range(x0, x1, 2):
                r, g, b = px[x, y]
                if r > 200 and g > 200 and b < 140:
                    xs.append(x)
                    tot += 1
                    if is_gold(r, g, b):
                        gold += 1
        if not xs:
            continue
        if tot and gold / tot >= 0.5:
            continue                       # a coin
        if (max(xs) - min(xs)) <= 65 and (y1 - y0 + 1) <= 30:
            cands.append((sum(xs) / len(xs), (y0 + y1) / 2.0, y1 - y0 + 1))
    if not cands:
        return None
    if last_x is not None:
        cands.sort(key=lambda c: abs(c[0] - last_x))
    else:
        cands.sort(key=lambda c: -c[1])
    return cands[0]


def is_ground(r, g, b):
    """M-34 C: ground is lavender (hue 215-275 deg, sat 0.18-0.55, value >= 0.60) or plank brown
    (hue 10-40 deg, sat 0.35-0.85, value 0.30-0.75)."""
    import colorsys
    h, sat, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    hd = h * 360.0
    if 215.0 <= hd <= 275.0 and 0.18 <= sat <= 0.55 and v >= 0.60:
        return True
    if 10.0 <= hd <= 40.0 and 0.35 <= sat <= 0.85 and 0.30 <= v <= 0.75:
        return True
    return False


def ground_fraction(im, lane, y0, y1, W=425.0):
    """Fraction of ground-coloured pixels in the lane box y0..y1 (M-34 C: open track 51-91%,
    a train or side structure 4-15%)."""
    px = im.load()
    n = g = 0
    for y in range(int(y0), int(y1), 4):
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            continue
        for x in range(x0, x1, 3):
            r, g2, b = px[x, y]
            n += 1
            if is_ground(r, g2, b):
                g += 1
    return g / max(1, n)


def lane_free_beside(im, lane, feet_y, W=425.0):
    """M-34 C: the target lane box beside him (his feet to ~150 px up that lane) >= 45% ground."""
    return ground_fraction(im, lane, max(0.0, feet_y - 150.0), min(936.0, feet_y + 10.0), W) >= 0.45


def lane_free_ahead(im, lane, W=425.0, y0=420, y1=625):
    return ground_fraction(im, lane, y0, y1, W) >= 0.45
