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


TRACK_Y0 = 246.0       # M-36 follow-up: measured track width ~ 0.767 * (y - 246) (110 px at y 390,
TRACK_SLOPE = 0.767     # 202 px at y 510 on c4b4c9f74c); centre ~0.48 W


TRACK_SHIFT = 0.0       # lateral camera shift of the track centre, px per row below TRACK_Y0
                        # (set from the runner's x and his counted lane; 0 = track centred)


def lane_bounds(lane, y, W=425.0):
    """Lane column at row y from the measured track geometry: the track is split in thirds; the
    track centre line runs from the vanishing point (0.48 W, 246) through the shifted centre."""
    tw = max(6.0, TRACK_SLOPE * (y - TRACK_Y0))
    cx = 0.48 * W + TRACK_SHIFT * (y - TRACK_Y0) + (lane - 1) * tw / 3.0
    hw = tw / 6.0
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
    """Nearest obstacle in the lane as a dict(kind, top, bottom, y, why) or None.

    M-35/M-36 rules: scan 325..620 only (sky/horizon and the runner's cap never count; the runner
    blob's own rows are skipped); a box that is mostly gold (a coin) is dropped; a barrier needs
    crimson rows, >= 12% white in its own box and is a crimson-and-white barrier; anything else
    whose lane box is under 25% ground is a train ('blocked', including red gift-box trains);
    chevron direction (middle third crimson lower than the sides = chevrons down = 'high',
    higher = 'low'); a single bar / too few crimson pixels falls back to the height rule."""
    px = im.load()
    skip = None
    if runner is not None:
        rx, ry, rh = runner
        if _lane_of_x(rx, W) == lane:
            skip = (ry - rh - 55, ry + rh + 40)   # his cap sits above the yellow shirt blob
    crimson_rows = []
    n = dark = ground = 0
    bn = bg_ = 0                       # M-38 follow-up: band 380..520 for earlier train detection
    row_stats = {}
    for y in range(SCAN_Y0, SCAN_Y1, 2):
        if skip is not None and skip[0] <= y <= skip[1]:
            continue
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            continue
        rc = tot = wh = gd = gr = 0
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
            if is_ground(r, g, b):
                gr += 1
        row_stats[y] = (tot, wh, gd)
        ground += gr
        if 380 <= y <= 520:
            bn += tot
            bg_ += gr
        if tot and rc / tot >= 0.10:
            crimson_rows.append(y)
    if n == 0:
        return None
    if crimson_rows:
        top, bottom = crimson_rows[0], crimson_rows[-1]
        bt = bw = bg = 0
        for y in crimson_rows:
            t, w, g = row_stats.get(y, (0, 0, 0))
            bt += t
            bw += w
            bg += g
        if bt and bw / bt >= 0.12 and bg / bt < 0.5:
            kind, how = _barrier_kind(px, lane, top, bottom, W)
            return {"kind": kind, "top": top, "bottom": bottom, "y": bottom, "lane": lane, "why": how}
    # M-36 rule 4: blocked = a lane box under 25% ground that is not a crimson-and-white barrier;
    # M-38 follow-up: a train whose body already covers the band y 380..520 (< 35% ground)
    if ground / n < 0.25 or (bn and bg_ / bn < 0.35):
        return {"kind": "blocked", "top": SCAN_Y0, "bottom": SCAN_Y1, "y": SCAN_Y0, "lane": lane,
                "why": f"train (ground {ground / n:.0%})"}
    return None


def _barrier_kind(px, lane, top, bottom, W=425.0):
    """Chevron direction from the crimson pixels of the panel (M-36 rule 3), height fallback.

    The panel's horizontal extent is taken from its own crimson pixels (a barrier may be one lane
    wide or span the track). Signal 1: middle third crimson lower (larger y) than the outer thirds
    = down. Signal 2: top third wider than the bottom third = down (a V), narrower = up (a ^)."""
    pts = []
    for y in range(top, bottom + 1, 2):
        for ln in (0, 1, 2):
            x0, x1 = lane_bounds(ln, y, W)
            for x in range(x0, x1, 2):
                r, g, b = px[x, y]
                if is_crimson(r, g, b):
                    pts.append((x, y))
    n = len(pts)
    if n >= 30 and bottom - top >= 10:
        xs = [x for x, _y in pts]
        xmin, xmax = min(xs), max(xs)
        xm = (xmin + xmax) / 2.0
        third = max(4.0, (xmax - xmin) / 6.0)
        mid = [y for x, y in pts if abs(x - xm) <= third]
        out = [y for x, y in pts if abs(x - xm) >= third]
        vote = 0.0
        if len(mid) >= 10 and len(out) >= 10:
            vote += (sum(mid) / len(mid)) - (sum(out) / len(out))
        h3 = max(2, (bottom - top) // 3)
        topw = [abs(x - xm) for x, y in pts if y <= top + h3]
        botw = [abs(x - xm) for x, y in pts if y >= bottom - h3]
        if len(topw) >= 8 and len(botw) >= 8:
            vote += ((sum(topw) / len(topw)) - (sum(botw) / len(botw))) * 1.5
        if abs(vote) >= 2.5:
            return ("high", "chevrons down") if vote > 0 else ("low", "chevrons up")
    height = bottom - top
    if height > 0.6 * (bottom - 300):
        return "high", "tall (height rule)"
    return "low", "bar (height rule)"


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
    for y in range(int(H * 0.50), int(H * 0.995), 2):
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
        near = [c for c in cands if abs(c[0] - last_x) <= 90]
        cands = near or cands
    # the runner is the lowest bright blob (coins sit higher): prefer the largest y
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
    if is_gold(r, g, b):
        return True                      # coins lie on open track
    if v >= 0.60 and sat <= 0.40:
        return True                      # snow, light rails and pink sleepers on open track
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


def lane_free_ahead(im, lane, W=425.0, y0=380, y1=470):
    return ground_fraction(im, lane, y0, y1, W) >= 0.45


def lane_beside_closed(im, lane, W=425.0, y0=520, y1=700):
    """M-38 rule 1: a side lane is closed beside him when its box at his own rows (y 520..700)
    has over 20% train colours: dark pixels (max channel < 105) or red gift-box colours."""
    px = im.load()
    n = bad = 0
    for y in range(y0, y1, 4):
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            continue
        for x in range(x0, x1, 3):
            r, g, b = px[x, y]
            n += 1
            if max(r, g, b) < 105 or (r > 140 and g < 120 and b < 90):
                bad += 1
    return n > 0 and bad / n > 0.20


def free_run(im, lane, from_y, W=425.0):
    """M-38 rule 2: walk up from his row along the lane and measure how far open track (ground or
    coins on ground) continues before a train or barrier starts. Returns the run in rows (px)."""
    px = im.load()
    y = min(int(from_y), im.size[1] - 1)
    start = y
    while y > SCAN_Y0:
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            break
        n = g = 0
        for x in range(x0, x1, 2):
            r, gg, b = px[x, y]
            n += 1
            if is_ground(r, gg, b):
                g += 1
        if n and g / n < 0.45:
            break
        y -= 4
    return start - y


def first_train(im, lane, start_y, W=425.0):
    """M-54 (b): the first TRAIN (tall blocker) in the lane, walking up from start_y. A low barrier
    is skipped (jumped); a blocker taller than 1.3 x his own height at that distance is a train.
    Returns (distance_px, bottom_y) or None when no train is in view."""
    px = im.load()
    y = min(int(start_y), im.size[1] - 1)
    start = y
    guard = 0
    while y > SCAN_Y0 and guard < 200:
        guard += 1
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            y -= 2
            continue
        n = g = 0
        for x in range(x0, x1, 2):
            r, gg, b = px[x, y]
            n += 1
            if is_ground(r, gg, b):
                g += 1
        if n and g / n < 0.45:
            h = blocker_height(im, lane, y, W)
            runner_h = max(30.0, 0.336 * max(1.0, y - 300.0))
            if h > 1.3 * runner_h:
                return (start - y, y)
            y = max(SCAN_Y0, y - h - 6)          # a low barrier: skip above it
            continue
        y -= 2
    return None


def blocker_height(im, lane, bottom, W=425.0, max_h=260):
    """M-51/M-54: how far up the blocker reaches in his lane, from its bottom edge to where track
    (>= 45% ground) shows again. Returns the height in px."""
    px = im.load()
    y = min(int(bottom), im.size[1] - 1)
    top = y
    for _ in range(0, max_h, 2):
        if y <= SCAN_Y0:
            break
        x0, x1 = lane_bounds(lane, y, W)
        if x1 - x0 < 4:
            break
        n = g = 0
        for x in range(x0, x1, 2):
            r, gg, b = px[x, y]
            n += 1
            if is_ground(r, gg, b):
                g += 1
        if n and g / n >= 0.45:
            break
        top = y
        y -= 2
    return max(0, min(int(bottom), im.size[1] - 1) - top)
