"""M-55: where the side lanes really are, an open-track colour that leaves out snow, and a chevron
vote that ignores the striped band.

Measured by the planner on frames rebuilt from figures/freerun_debug.jpg and the death sheets
(TO_MAC.md M-55). Pure functions on a PIL image; nothing here sends a key.

Geometry: subway_reader.lane_bounds() puts lanes one rail gauge apart (tw / 3 is the gauge: the
column of his own lane is the strip between his two rails). Neighbouring tracks are about PITCH
gauges apart, so the reader's side columns lie on the shoulders of his own lane. Here a side lane
is one gauge wide and centred PITCH gauges from the centre line of HIS lane (the line through the
runner and the vanishing point, which is what lane_bounds(lane, y) follows for the counted lane).
"""
from __future__ import annotations

import colorsys

import subway_reader as SR

PITCH = 2.2        # neighbouring track centres, in rail gauges: measured 2.11..2.27 on the rails of two
                   # tracks, rows 450..630, e744129583 at -2354, -1827, -1722 and -3130 ms
EDGE = 12          # the phone bezel: these columns of the picture are never track
NEAR_UP = 200      # "beside him" = rows ry - NEAR_UP .. ry - NEAR_LO (the next ~0.3 s of that lane)
NEAR_LO = 40
OPEN_MIN = 0.20    # a side lane is open beside him at or above this track fraction
BLOCK_BELOW = 0.20 # a row is blocked under this track fraction
BLOCK_ROWS = 6     # this many sampled rows in a row (step 4 px) start a blocker


def gauge(y):
    return max(2.0, SR.TRACK_SLOPE * (y - SR.TRACK_Y0) / 3.0)


def own_centre(lane, y, W=425.0):
    """Centre x of the column of the lane he is counted in (same formula as lane_bounds, unclipped)."""
    return 0.48 * W + SR.TRACK_SHIFT * (y - SR.TRACK_Y0) + (lane - 1) * gauge(y)


def side_bounds(lane, side, y, W=425.0):
    """Column (x0, x1) of the lane on his left (side -1) or right (side +1) at row y, or None when
    less than 40% of it is on the picture (near his feet the side lanes are off the picture)."""
    g = gauge(y)
    cx = own_centre(lane, y, W) + side * PITCH * g
    x0, x1 = max(float(EDGE), cx - g / 2.0), min(W - EDGE, cx + g / 2.0)
    if x1 - x0 < 0.4 * g:
        return None
    return int(x0), int(x1)


def is_track(r, g, b):
    """Open track only: the lavender bed, a pink sleeper or a coin. Snow (hue about 210-226), rails
    and trains are not track (is_ground counts snow, so a snow-topped car reads as open)."""
    if r > 200 and g > 140 and b < 80:
        return True                                   # coin
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    hd = h * 360.0
    if 238.0 <= hd <= 272.0 and 0.26 <= s <= 0.58 and v >= 0.72:
        return True                                   # bed
    if 318.0 <= hd <= 358.0 and 0.14 <= s <= 0.46 and v >= 0.48:
        return True                                   # sleeper (dusty pink, darker in shade)
    if 8.0 <= hd <= 34.0 and 0.38 <= s <= 0.80 and 0.38 <= v <= 0.72:
        return True                                   # M-61: the brown floor of the wooden-plank section
    if _icy(r, g, b):
        return True                                   # M-63: the bright teal floor (ice) of 1d312a7697
    return False


def _icy(r, g, b):
    """The bright teal floor: hue 194..202, sat 0.75..0.90, value 0.66..0.76 on 1d312a7697. A teal
    train body has the same hue and saturation but value 0.27..0.47 (b8d2b230ad, e03d6324e1), so the
    value floor of 0.58 is what keeps trains out."""
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return 190.0 <= h * 360.0 <= 206.0 and 0.60 <= s <= 0.95 and 0.58 <= v <= 0.82


def _row_fraction(px, b, y):
    n = k = 0
    for x in range(b[0], b[1], 2):
        n += 1
        if is_track(*px[x, y]):
            k += 1
    return (k / n) if n else None


def side_state(im, lane, side, ry, W=425.0):
    """What the lane beside him looks like. Returns a dict:
    near       track fraction over rows ry-200 .. ry-40 (None when none of it is on the picture)
    block_row  first row, going up from ry-40, where BLOCK_ROWS sampled rows in a row are under
               BLOCK_BELOW track (a train, a snow-topped car, a barrier); None when the lane is
               clear up to the top of the scan
    open       near >= OPEN_MIN and no blocker below row ry-200
    """
    px = im.load()
    H = im.size[1]
    y0 = int(max(SR.SCAN_Y0, ry - NEAR_UP))
    y1 = int(min(H - 1, ry - NEAR_LO))
    n = k = 0
    for y in range(y1, y0, -4):
        b = side_bounds(lane, side, y, W)
        if b is None:
            continue
        for x in range(b[0], b[1], 2):
            n += 1
            if is_track(*px[x, y]):
                k += 1
    near = (k / n) if n else None
    block_row = None
    low = 0
    first_low = None
    y = y1
    while y > SR.SCAN_Y0:
        b = side_bounds(lane, side, y, W)
        f = None if b is None else _row_fraction(px, b, y)
        if f is not None and f < BLOCK_BELOW:
            if low == 0:
                first_low = y
            low += 1
            if low >= BLOCK_ROWS:
                block_row = first_low
                break
        elif f is not None:
            low = 0
            first_low = None
        y -= 4
    is_open = near is not None and near >= OPEN_MIN and (block_row is None or block_row < ry - NEAR_UP)
    return {"near": near, "block_row": block_row, "open": is_open}


def stripe_vote(px, x0, x1, y0, y1, xc, crim=SR.is_crimson):
    """Chevron direction from the slope of the red stripes. Returns (ratio, s, n):
    ratio > 0 = chevrons point up (a low barrier: jump), ratio < 0 = chevrons point down (a high
    barrier: roll), s = edge pixels that voted, n = crimson pixels. '/' stripes left of the centre
    xc and '\\' stripes right of it are a ^; the reverse is a V. The vertical stripes of the band
    between the buffers and all flat edges vote 0, so the band cannot tip the vote (the old vote
    read 'wide on top' as a V and called the jump barrier 'chevrons down')."""
    x0 = int(x0)
    x1 = int(x1)
    y0 = int(y0)
    y1 = int(y1)
    w = x1 - x0 + 1
    h = y1 - y0 + 1
    if w < 3 or h < 3:
        return 0.0, 0, 0
    M = [[1 if crim(*px[x0 + i, y0 + j]) else 0 for i in range(w)] for j in range(h)]
    u = s = 0
    n = sum(map(sum, M))
    for j in range(1, h - 1):
        row, up, dn = M[j], M[j - 1], M[j + 1]
        for i in range(1, w - 1):
            dx = row[i + 1] - row[i - 1]
            if dx == 0:
                continue
            dy = dn[i] - up[i]
            if dy == 0:
                continue
            s += 1
            u += dx * dy if (x0 + i) < xc else -dx * dy
    return (u / s if s else 0.0), s, n


def barrier_kind(im, lane, top, bottom, W=425.0):
    """'low' (jump), 'high' (roll) or None (no clear reading) for the barrier whose crimson rows
    run top..bottom in the lane he is counted in. Looks 0.95 gauge to each side of his lane's centre
    (the barrier is about 1.8 gauges wide; the next lane's barrier starts beyond that)."""
    ym = (top + bottom) // 2
    g = gauge(ym)
    xc = own_centre(lane, ym, W)
    x0 = max(float(EDGE), xc - 0.95 * g)
    x1 = min(W - EDGE, xc + 0.95 * g)
    ratio, s, _n = stripe_vote(im.load(), x0, x1, max(0, top - 2), min(im.size[1] - 1, bottom + 2), xc)
    if s < 20 or abs(ratio) < 0.10:
        return None, ratio, s
    return ("low" if ratio > 0 else "high"), ratio, s


# ---------------------------------------------------------------------------------------------
# M-57: the early side move (Franco: "move early into a lane that has a long free way ahead").
# Tested by the planner over every frame of three death sheets (e744129583, fc05511982,
# d342e36367): it sends RIGHT 0.36 s earlier than the loop did in e744129583 (lane 0), RIGHT
# instead of the fatal LEFT (lane 1), and no side key at all at the ramps of fc05511982 and
# d342e36367, where the loop's side keys ended both runs.

ROW_EARLY = 360      # M-65 (Franco 8:57 PM: "move as soon as possible, not wait"): act once the base of the
                     # blocker in his lane is past this row (about 1.4 s out; it was 400 = 0.9 s). Below row
                     # 405 a side lane only qualifies when it is clear to the top of the scan.
SIDE_CLEAR_TO = 390  # the side lane must be clear up to this row (about 1 s of track) ...
SIDE_GAIN = 80       # ... and its first blocker at least this many px farther than his own


def _coinish(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return 20.0 <= h * 360.0 <= 58.0 and s >= 0.45 and v >= 0.65


def own_block(im, lane, from_y, W=425.0, tol=6, persist=60):
    """First solid blocker in HIS lane going up from from_y (use ry - 90: above his cap).
    A blocker is `tol` sampled rows (4 px apart) in a row under 30% ground (your is_ground; coins
    count as ground) AND at least 70% of the next `persist` px above also blocked: a train or a
    ramp persists, a coin, a shadow line or a sleeper does not. A red-and-white barrier does not
    count either (its white panel reads as ground): barriers stay with lane_obstacle().
    Returns the base row, or None when his lane is clear."""
    px = im.load()

    def low_row(y):
        x0, x1 = SR.lane_bounds(lane, y, W)
        n = g = 0
        for x in range(x0, x1, 2):
            p = px[x, y]
            n += 1
            if SR.is_ground(*p) or _coinish(*p) or _icy(*p):
                g += 1
        return bool(n) and g / n < 0.30

    y = int(min(from_y, im.size[1] - 1))
    low = 0
    first = None
    while y > SR.SCAN_Y0:
        if low_row(y):
            if low == 0:
                first = y
            low += 1
            if low >= tol:
                ys = list(range(first - 4 * tol, max(SR.SCAN_Y0, first - 4 * tol - persist), -4))
                if not ys or sum(low_row(v) for v in ys) >= 0.7 * len(ys):
                    return first
                low = 0
                first = None
        else:
            low = 0
            first = None
        y -= 4
    return None


RAMP_LATEST = 520    # the base of a ramp in the side lane must still be above this row (about 0.3 s
                     # ahead): later than that he would run into the ramp's side
RAMP_HEAD = 0        # (was 30 with ROW_EARLY 400) a ramp may be taken this many rows before ROW_EARLY
                     # (own blocker past row 400 AND ramp base above row 520 lasted 0.1 to 0.2 s)


def _ramp_blue(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return 208.0 <= h * 360.0 <= 226.0 and s >= 0.55 and 0.36 <= v <= 0.60


def ramp_at(im, lane, side, block_row, W=425.0):
    """True when the first blocker of the side lane is the blue slatted front of a RAMP (he can run
    up it). Measured on f63b26ae1e and 7d8ba5518e (the same start scene: lane 2, train ahead, ramp
    in lane 1, no key, dead): the 40 px above the ramp's base are hue 213..222, sat 0.59..0.82,
    value 0.40..0.55 on 85 to 100% of the column. A teal train is hue 191..200 and darker; a rail is
    hue 217 but sat 0.53 and value 0.64, and thin."""
    px = im.load()
    n = k = 0
    for y in range(int(block_row) - 4, max(SR.SCAN_Y0, int(block_row) - 44), -4):
        b = side_bounds(lane, side, y, W)
        if b is None:
            continue
        for x in range(b[0], b[1], 2):
            n += 1
            if _ramp_blue(*px[x, y]):
                k += 1
    return n >= 12 and k / n >= 0.70


def early_side(im, lane, ry, own_row, W=425.0):
    """('left' | 'right' | None, why). Call it every frame he is on the ground, after the first 2 s,
    when lane_obstacle() does not say the nearest thing in his lane is a barrier. own_row is
    own_block(im, lane, ry - 90). Your M-49 locks (stumble calm, 0.7 s side lock) still apply to
    what it returns. It never returns a side whose lane is not open by side_state()."""
    if own_row is None:
        return None, "own lane clear"
    if own_row < ROW_EARLY - RAMP_HEAD:
        return None, f"blocker still far (row {own_row})"
    ramp_only = own_row < ROW_EARLY      # M-64: in these 30 rows only a ramp is worth a key
    clear_seen = False
    cands = []
    notes = []
    for side, name in ((-1, "left"), (1, "right")):
        if not (0 <= lane + side <= 2):
            notes.append(name + " edge")
            continue
        st = side_state(im, lane, side, ry, W)
        br = st["block_row"]
        if not st["open"]:
            notes.append(name + " blocked")
            continue
        if br is not None and br > min(own_row - SIDE_GAIN, SIDE_CLEAR_TO):
            # M-64: a ramp is not a blocker. With a train in his own lane, a lane whose first
            # "blocker" is a ramp front that is still ahead of him is a way out (ranked after any
            # lane that is really clear).
            if br <= RAMP_LATEST and ramp_at(im, lane, side, br, W):
                cands.append((10000 + br, 0 if lane + side == 1 else 1, name, f"ramp at row {br}"))
                continue
            notes.append(f"{name} open but its blocker at row {br} is too near")
            continue
        if ramp_only:
            clear_seen = True            # a really clear lane beats a ramp: wait for ROW_EARLY
            continue
        cands.append((SR.SCAN_Y0 if br is None else br, 0 if lane + side == 1 else 1, name,
                      "clear to the top" if br is None else f"clear to row {br}"))
    if ramp_only and (clear_seen or not cands):
        return None, f"blocker still far (row {own_row})"
    if not cands:
        return None, "stay: " + ", ".join(notes)
    cands.sort()
    return cands[0][2], f"blocker at row {own_row}; {cands[0][2]} {cands[0][3]}"


# ---------------------------------------------------------------------------------------------
# M-58: where HIS track is, from its two rails. The runner blob is None on many frames (the row you
# flagged, e744129583 at -2354 ms, is one), and then TRACK_SHIFT is stale and every side column sits
# in the wrong place. The rails are in almost every frame he is on the ground.

RAIL_ROWS = (800, 760, 740, 720, 680, 640, 600)


def _railish(r, g, b):
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return 205.0 <= h * 360.0 <= 228.0 and 0.40 <= s <= 0.72 and 0.42 <= v <= 0.78


def rail_centres(im, y, W=425):
    """x of every thin steel-blue run on row y (the rails; a train's base can add one)."""
    px = im.load()
    runs = []
    for x in range(EDGE, int(W) - EDGE):
        if _railish(*px[x, y]):
            if runs and x - runs[-1][-1] <= 3:
                runs[-1].append(x)
            else:
                runs.append([x])
    return [(r[0] + r[-1]) / 2.0 for r in runs if 2 <= len(r) <= 30]


def own_track_centre(im, prev=None, ref_y=700.0, W=425.0):
    """Centre x of HIS track at row ref_y, from a pair of rails one gauge apart (0.86 to 1.14: the
    gap from his rail to the next track's rail is 1.2 gauges and must not pass), seen on at least
    two rows. Among the pairs, the one nearest to `prev` (last frame's value; 0.48 W at the start,
    he starts in the middle). None when no such pair is seen (on a roof, in a lane change)."""
    ref = 0.48 * W if prev is None else float(prev)
    found = []
    for y in RAIL_ROWS:
        if y >= im.size[1]:
            continue
        rc = rail_centres(im, y, W)
        g = gauge(y)
        for i in range(len(rc)):
            for j in range(i + 1, len(rc)):
                if 0.86 * g <= rc[j] - rc[i] <= 1.14 * g:
                    cx = (rc[i] + rc[j]) / 2.0
                    # along the line to the vanishing point, to row ref_y
                    found.append(0.48 * W + (cx - 0.48 * W) * (ref_y - SR.TRACK_Y0) / (y - SR.TRACK_Y0))
    if not found:
        return None
    found.sort(key=lambda c: abs(c - ref))
    best = found[0]
    agree = [c for c in found if abs(c - best) <= 12.0]
    if len(agree) < 2:
        return None
    return sum(agree) / len(agree)


def set_shift_from_rails(im, lane, prev=None, ref_y=700.0, W=425.0):
    """Set subway_reader.TRACK_SHIFT so that lane_bounds(lane, y) follows HIS track. Returns the
    centre found (keep it and pass it back as `prev` on the next frame), or None when no rails
    were seen: TRACK_SHIFT is then left as it was."""
    cx = own_track_centre(im, prev, ref_y, W)
    if cx is not None:
        SR.TRACK_SHIFT = (cx - (0.48 * W + (lane - 1) * gauge(ref_y))) / (ref_y - SR.TRACK_Y0)
    return cx


# ---------------------------------------------------------------------------------------------
# M-61: read on the twelve deaths of the M-58 version.

LANE_CX = (142.0, 207.0, 271.0)   # HIS track's centre at row 700 when he is in lane 0 / 1 / 2 (the camera
                                  # follows him only 63 px per lane): b8d2b230ad 141..143, f753a2a47c 141
                                  # then 206, 4fd86f1cfe 206, 28dd8de402 and b9a5731fd4 271
RAIL_GATE = 30.0                  # a rails centre farther than this from LANE_CX[lane] is not his track


def set_shift_gated(im, lane, ref_y=700.0, W=425.0):
    """set_shift_from_rails() with the counted lane as the prior. A train beside him draws a rail-blue
    line one gauge from his own rail, and that false pair is nearer to the middle of the picture than
    his own track when he is in a side lane (a2e45736d5: 264 for four frames, then 142; on a roof
    84a8f6b72f gave 38..41). Take the pair nearest to where the counted lane's track must be and
    refuse it when it is more than RAIL_GATE px away: then return None and leave TRACK_SHIFT alone
    (use your blob fallback, as on frames with no rails)."""
    exp = LANE_CX[max(0, min(2, int(lane)))] if ref_y == 700.0 else None
    cx = own_track_centre(im, exp, ref_y, W)
    if cx is None or (exp is not None and abs(cx - exp) > RAIL_GATE):
        return None
    SR.TRACK_SHIFT = (cx - (0.48 * W + (lane - 1) * gauge(ref_y))) / (ref_y - SR.TRACK_Y0)
    return cx


def lane_from_blob(x, y=730.0, W=425.0):
    """Lane 0 / 1 / 2 from the runner blob's x at row y: the nearest of the three track centres
    (LANE_CX brought from row 700 to row y along the line to the vanishing point). The old re-check
    measured from 0.48 W in units of the gauge (124 px at his feet) and so put the edge between
    lane 0 and lane 1 exactly where lane 0's runner stands (x 142)."""
    k = (y - SR.TRACK_Y0) / (700.0 - SR.TRACK_Y0)
    cs = [0.48 * W + (c - 0.48 * W) * k for c in LANE_CX]
    return min((0, 1, 2), key=lambda i: abs(x - cs[i]))


def kind_by_height(top, bottom):
    """Fallback when the stripe vote gave no majority: 'high' (roll) when the red of the barrier is
    more than one rail gauge tall, else 'low' (jump). Measured red height / gauge(bottom): bar on
    posts 0.32..0.36 (4fd86f1cfe, a2e45736d5), up-arrow panel 0.84 (07b67133a1), tall down-arrow
    barrier 1.11..1.15 (5c9eaa9702, four frames). The old rule h > 0.6 * (bottom - 300) called every
    one of those tall readings low (62 < 98 ... 88 < 149)."""
    return "high" if (bottom - top) / gauge(bottom) > 1.0 else "low"


def is_pale(r, g, b):
    """M-62: the 'white' of a red-and-white barrier, also in the shade. COPY THIS INTO subway_reader.py
    and use it in lane_obstacle() where the row loop counts white (`if is_white(r, g, b): wh += 1`).
    The up-arrow panel is periwinkle in the shade (d8671de282: R 184 G 173 B 200, hue 231, sat 0.30,
    value 0.86): is_white() is true on 2 to 4% of it, the 12% rule fails, lane_obstacle() returns
    None and no jump is sent until the barrier fills the bottom of the picture. Pale = white, or
    light with almost no colour, or light blue up to hue 245 (the lavender bed is hue 251..261 and
    stays out). Tested on 281 frames of 11 death sheets: d8671de282 reads a barrier from -2264 ms
    (8 frames earlier; stripe vote 'low' on 7 of them), 48 barrier readings and 62 train readings
    unchanged, no train became a barrier."""
    if r > 185 and g > 185 and b > 185:
        return True
    h, s, v = colorsys.rgb_to_hsv(r / 255.0, g / 255.0, b / 255.0)
    return v >= 0.72 and (s <= 0.20 or (205.0 <= h * 360.0 <= 245.0 and s <= 0.38))


TRUTH = [
    # (run id, ms before the end, lane he is in, left lane, right lane); None = not judged
    ("07b67133a1", -1982, 1, "blocked", "blocked"),   # trains fill both side lanes (reader: 73% / 85% ground, open)
    ("8c00fd3449", -2007, 0, None, "blocked"),        # a long train beside him in lane 1 (reader: 72%, open)
    ("e744129583", -1722, 1, "blocked", "open"),      # train ahead; the loop sent LEFT twice and died
    ("e744129583", -1827, 1, "blocked", "blocked"),   # the jump barrier of lane 2 is beside him at this moment
    ("e744129583", -2354, 1, "blocked", "open"),
    ("e744129583", -3130, 0, None, "open"),           # the loop sent RIGHT here: right
    ("fc05511982", -3977, 0, None, "blocked"),        # gift cars beside him; RIGHT was sent 3 times
    ("fc05511982", -2279, 1, "blocked", None),        # a snow-topped car beside him on the left
]


def truth_table(load_frames, runner_pos=None):
    """Print the side-lane reading for every TRUTH row from the saved frames and return the number
    of wrong rows. load_frames(run_id) -> [(t_ms, image)] (subway_replay_test.load_frames)."""
    runner_pos = runner_pos or SR.runner_pos
    wrong = 0
    for rid, want_ms, lane, left, right in TRUTH:
        frames = load_frames(rid)
        t_ms, im = min(frames, key=lambda f: abs(f[0] - want_ms))
        pos = runner_pos(im)
        rx, ry = (pos[0], pos[1]) if pos is not None and pos[1] > 600 else (None, 730.0)
        start = {0: 0.48 * 425.0 - 60.0, 1: 0.48 * 425.0, 2: 0.48 * 425.0 + 60.0}[lane]
        cx = set_shift_gated(im, lane)
        if cx is None and rx is not None:
            SR.TRACK_SHIFT = (rx - (0.48 * 425.0 + (lane - 1) * gauge(ry))) / max(1.0, ry - SR.TRACK_Y0)
        elif cx is None:
            SR.TRACK_SHIFT = 0.0
        line = (f"{rid} {t_ms:+.0f} ms lane {lane} rails {'none' if cx is None else int(cx)} "
                f"runner {'none' if rx is None else int(rx)}:")
        for side, name, want in ((-1, "left", left), (1, "right", right)):
            st = side_state(im, lane, side, ry)
            got = "open" if st["open"] else "blocked"
            ok = "" if want is None else ("  OK" if got == want else "  WRONG")
            if want is not None and got != want:
                wrong += 1
            near = "n/a" if st["near"] is None else f"{st['near']:.0%}"
            line += f"  {name} {got} (near {near}, block row {st['block_row']}){ok}"
        print(line)
    print("wrong rows:", wrong)
    return wrong


if __name__ == "__main__":
    import subway_replay_test as T
    raise SystemExit(1 if truth_table(T.load_frames) else 0)
