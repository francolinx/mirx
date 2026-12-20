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


SCAN_Y0, SCAN_Y1 = 325, 620          # M-35: sky/horizon (300-320) and his cap (>620) never count


def _lane_of_x(x, W=425.0):
    return 0 if x < W * 0.42 else (2 if x > W * 0.58 else 1)


def lane_obstacle(im, lane, W=425.0, runner=None):
    """Nearest obstacle in the lane as a dict(kind, top, bottom, y) or None.

    M-35 rules: scan 300..620 only (the runner's cap / inspector at the bottom never count; the
    runner blob's own rows are skipped too); a box that is mostly gold (a coin) is dropped;
    kind is 'blocked' (dark >= 45%), 'high' (crimson+white, height > 0.6*(bottom-300) -> DOWN)
    or 'low' (else -> UP)."""
    px = im.load()
    skip = None
    if runner is not None:
        rx, ry, rh = runner
        if _lane_of_x(rx, W) == lane:
            skip = (ry - rh - 55, ry + rh + 40)   # his cap sits above the yellow shirt blob
    crimson_rows = []
    n = dark = 0
    row_stats = {}
    for y in range(SCAN_Y0, SCAN_Y1, 2):
        if skip is not None and skip[0] <= y <= skip[1]:
            continue
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            continue
        rc = tot = wh = gd = 0
        for x in range(x0, x1, 2):
            r, g, b = px[x, y]
            tot += 1
            n += 1
            if is_crimson(r, g, b):
                rc += 1
            if is_white(r, g, b):
                wh += 1
            if is_dark(r, g, b):
                dark += 1
            if is_gold(r, g, b):
                gd += 1
        row_stats[y] = (tot, wh, gd)
        if tot and rc / tot >= 0.10:
            crimson_rows.append(y)
    if n == 0:
        return None
    if dark / n >= 0.45:
        return {"kind": "blocked", "top": SCAN_Y0, "bottom": SCAN_Y1, "y": SCAN_Y0, "lane": lane}
    if crimson_rows:
        top, bottom = crimson_rows[0], crimson_rows[-1]
        bt = bw = bg = 0
        for y in crimson_rows:
            t, w, g = row_stats.get(y, (0, 0, 0))
            bt += t
            bw += w
            bg += g
        # M-33 rule 2 / M-35: the barrier's own box must be >= 12% white; mostly gold = a coin
        if bt and bw / bt >= 0.12 and bg / bt < 0.5:
            height = bottom - top
            kind = "high" if height > 0.6 * (bottom - 300) else "low"
            return {"kind": kind, "top": top, "bottom": bottom, "y": bottom, "lane": lane}
    return None


def read_lanes(im, W=425.0, runner=None):
    out = {}
    for lane in (0, 1, 2):
        ob = lane_obstacle(im, lane, W, runner=runner)
        out[lane] = [] if ob is None else [ob]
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
