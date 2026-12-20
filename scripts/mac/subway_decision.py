"""M-35 decision function: decide(im, t, state) -> (action, why).

The live loop and the replay test both call this. Rules (M-35 section 3):
- Nothing is sent in the first 2.0 s of a run.
- Act when the obstacle's bottom edge in his lane reaches y 470, or sooner if the time to
  contact is <= 0.45 s.
- Sideways first: for ANY obstacle ahead, if a side lane is free beside him (>= 45% ground)
  and free ahead for the longer stretch, go there (left/right). On a tie prefer the centre lane.
- Jump or roll only when neither side lane is free: 'low' -> up, 'high' -> down.
- Never sideways into a lane that is not free beside him.

state keys: lane (counted lane), run_start_t, runner=(x, y, h) or None, hist={lane: [(t, bottom)]}.
"""

from __future__ import annotations

import subway_reader as SR

W = 425.0
H = 936.0
ACT_BOTTOM_Y = 470.0
TTC_ACT = 0.45
Y_CONTACT = 640.0
VY = 300.0


def time_to_contact(hist_lane, t, bottom):
    """Perspective time to contact from a least-squares fit of u = 1/(y - VY) over the last
    samples (>= 4 samples spanning >= 0.12 s), or None."""
    pts = [(tt, yy) for tt, yy in (hist_lane or []) if yy > VY + 5]
    if len(pts) < 4 or pts[-1][0] - pts[0][0] < 0.12:
        return None
    us = [(tt, 1.0 / (yy - VY)) for tt, yy in pts]
    n = len(us)
    mt = sum(tt for tt, _ in us) / n
    mu = sum(u for _, u in us) / n
    var = sum((tt - mt) ** 2 for tt, _ in us)
    if var <= 0:
        return None
    slope = sum((tt - mt) * (u - mu) for tt, u in us) / var
    if slope >= -1e-6:
        return None
    u_now = mu + slope * (us[-1][0] - mt)
    u_c = 1.0 / (Y_CONTACT - VY)
    return max(0.0, (u_now - u_c) / (-slope))


READ_FROM = 340      # M-37: kind readings start once the barrier is near enough to read
ACT_TTC_FROM = 372   # no ttc-based action while the crimson bottom is above this row
ACT_BOTTOM = 440     # act at the latest when the bottom reaches y 440


def decide(im, t, state):
    """Return (action, why). action in ('none', 'up', 'down', 'left', 'right').

    M-36: a barrier ahead -> stay in his lane and jump or roll; sideways ONLY for a train
    (blocked), into a lane free beside and free ahead, when the train is within 0.8 s.
    M-37: barrier kind = majority of the readings taken while it is near (bottom >= 340), fixed
    at the moment of acting; one action per barrier; nothing in the first 2.0 s."""
    lane = int(state.get("lane", 1))
    runner = state.get("runner")
    # the camera follows him sideways: place the track from his x and his counted lane
    if runner is not None and runner[1] > 600:
        rx, ry = runner[0], runner[1]
        tw = SR.TRACK_SLOPE * (ry - SR.TRACK_Y0)
        shift_now = (rx - (0.48 * W + (lane - 1) * tw / 3.0)) / max(1.0, ry - SR.TRACK_Y0)
        prev = state.get("shift")
        state["shift"] = shift_now if prev is None else 0.6 * prev + 0.4 * shift_now
    SR.TRACK_SHIFT = float(state.get("shift") or 0.0)
    lanes = SR.read_lanes(im, W, runner=runner)
    hist = state.setdefault("hist", {})
    for ln in (0, 1, 2):
        if lanes[ln]:
            hist.setdefault(ln, []).append((t, lanes[ln][0]["bottom"]))
            hist[ln] = hist[ln][-8:]
        else:
            hist[ln] = []
    elapsed = t - float(state.get("run_start_t", t))
    bar = state.setdefault("bar", {"readings": [], "acted": None, "last_bottom": None, "last_t": None})
    obs = lanes.get(lane) or []
    # a train whose box is still partly open track: the band y 440..520 of his lane is covered
    if not obs and SR.ground_fraction(im, lane, 440, 520, W) < 0.15:
        obs = [{"kind": "blocked", "top": 440, "bottom": 520, "y": 440, "lane": lane, "why": "train (near band)"}]
    if not obs:
        if bar["last_t"] is not None and t - bar["last_t"] > 0.4:
            state["bar"] = {"readings": [], "acted": None, "last_bottom": None, "last_t": None}
        return "none", "clear"
    o = obs[0]
    bottom = o["bottom"]
    ttc = time_to_contact(hist.get(lane, []), t, bottom)
    if o["kind"] == "blocked":
        if elapsed < 2.0:
            return "none", "first 2.0 s"
        # train ahead: sideways only, when it is within 0.8 s, into a lane free beside + ahead
        # a train's box bottom sits on the scan floor, so its ttc is rarely measurable: the train is
        # "near" (about 0.8 s) once the lane band y 480..620 is under 30% ground
        near_g = SR.ground_fraction(im, lane, 440, 520, W)
        if not (near_g < 0.30 or (ttc is not None and ttc <= 0.8)):
            return "none", f"train ahead, far (band 440-520 ground {near_g:.0%})"
        ttc = ttc if ttc is not None else 0.8
        feet_y = ((runner[1] + runner[2]) if runner is not None else 760.0) + 30.0
        # M-38: beside = no train colours at his own rows (y 520..700); side = the longer free run
        # of open track walking up from his row; the run must be at least 120 px
        best = None
        runs = {}
        for side, sl in (("left", lane - 1), ("right", lane + 1)):
            if not (0 <= sl <= 2):
                continue
            if SR.lane_beside_closed(im, sl, W):
                runs[side] = "closed"
                continue
            run = SR.free_run(im, sl, min(700.0, feet_y), W)
            runs[side] = run
            if run < 120:
                continue
            centre_tie = 0 if sl == 1 else 1
            key = (run, -centre_tie)
            if best is None or key > best[0]:
                best = (key, side, sl, run)
        if best is None:
            return "none", f"train ahead {round(ttc, 2)} s, no free side lane {runs}"
        _, side, sl, run = best
        return side, f"train ahead {round(ttc, 2)} s, free run {run}"
    # a barrier: new one when the previous was acted on and this one is much farther, or after a gap
    if bar["acted"] is not None and bar["last_bottom"] is not None and bottom < bar["last_bottom"] - 25:
        bar = state["bar"] = {"readings": [], "acted": None, "last_bottom": None, "last_t": None}
    bar["last_bottom"] = max(bottom, bar["last_bottom"] or 0)
    bar["last_t"] = t
    if bottom >= READ_FROM and bar["acted"] is None:
        bar["readings"].append(o["kind"])
    if bar["acted"] is not None:
        return "none", f"barrier already answered ({bar['acted']})"
    if elapsed < 2.0:
        return "none", "first 2.0 s"
    due = bottom >= ACT_BOTTOM or (bottom >= ACT_TTC_FROM and ttc is not None and ttc <= TTC_ACT)
    if not due:
        return "none", f"track bottom {bottom} ttc {None if ttc is None else round(ttc, 2)}"
    r = bar["readings"]
    highs = sum(1 for k in r if k == "high")
    lows = sum(1 for k in r if k == "low")
    if len(r) >= 3 and highs != lows:
        kind = "high" if highs > lows else "low"
        how = f"{highs}H/{lows}L readings"
    else:
        h = o["bottom"] - o["top"]
        kind = "high" if h > 0.6 * (o["bottom"] - 300) else "low"
        how = "height rule"
    action = "down" if kind == "high" else "up"
    bar["acted"] = action
    return action, f"{'chevrons down' if kind == 'high' else 'chevrons up/bar'} ({how}), bottom {bottom} ttc {None if ttc is None else round(ttc, 2)}"
