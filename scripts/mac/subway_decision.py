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
TTC_ACT = 0.50   # M-48: slightly earlier jump/roll (late jumps on low barriers)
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


MIN_FREE_RUN = 80
PLAN_FREE_RUN = 300   # M-46: plan a lane change early when his lane's free run is under this   # MLOOP134: a side lane with a free run under this is a bump, not a move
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
    if not obs and SR.ground_fraction(im, lane, 380, 520, W) < 0.35:
        obs = [{"kind": "blocked", "top": 440, "bottom": 520, "y": 440, "lane": lane, "why": "train (near band)"}]
    if not obs:
        # a one-frame flicker to 'clear' must not lose a barrier that is already due
        lo = bar.get("last_obs")
        if lo is not None and bar["last_t"] is not None and (t - bar["last_t"]) <= 0.35 and bar.get("acted") is None:
            obs = [lo]
        else:
            if bar["last_t"] is not None and t - bar["last_t"] > 0.4:
                state["bar"] = {"readings": [], "acted": None, "last_bottom": None, "last_t": None}
            return "none", "clear"
    o = obs[0]
    bar["last_obs"] = o
    bottom = o["bottom"]
    ttc = time_to_contact(hist.get(lane, []), t, bottom)
    if elapsed < 2.0:
        return "none", "first 2.0 s"
    ry = float(runner[1]) if runner is not None else 700.0
    b0 = max(0.0, min(936.0, ry - 60.0))
    b1 = max(b0 + 40.0, min(936.0, ry + 140.0))
    mine = SR.free_run(im, lane, max(SR.SCAN_Y0 + 4.0, ry - 70.0), W)
    # M-51 rule 2: blocker height against his own height at that distance (a barrier is about his
    # height; a train is much taller)
    h = SR.blocker_height(im, lane, bottom, W)
    runner_h = max(30.0, 0.336 * max(1.0, bottom - 300.0))
    is_train = (o["kind"] == "blocked") or (h > 1.3 * runner_h)
    if not is_train:
        # barrier readings for the chevron vote (M-37)
        if bar["acted"] is not None and bar["last_bottom"] is not None and bottom < bar["last_bottom"] - 25:
            bar = state["bar"] = {"readings": [], "acted": None, "last_bottom": None, "last_t": None}
        bar["last_bottom"] = max(bottom, bar["last_bottom"] or 0)
        bar["last_t"] = t
        if bottom >= READ_FROM and bar["acted"] is None:
            bar["readings"].append(o["kind"])
    # M-51 rule 1: his lane is blocked within about 1.1 s -> side first, whatever the thing is
    blocked_now = (ttc is not None and ttc <= 1.1) or (ttc is None and (bottom >= 440 or mine < 300 or o["kind"] == "blocked"))
    if not blocked_now:
        return "none", f"wait bottom {bottom} ttc {None if ttc is None else round(ttc, 2)} mine {mine}"
    best_good = None
    best_any = None
    runs = {}
    for side, sl in (("left", lane - 1), ("right", lane + 1)):
        if not (0 <= sl <= 2):
            runs[side] = "edge"
            continue
        g_beside = SR.ground_fraction(im, sl, b0, b1, W)
        if g_beside < 0.30:
            runs[side] = f"closed({g_beside:.0%})"
            continue
        run = SR.free_run(im, sl, min(936.0, ry + 120.0), W)
        runs[side] = run
        centre_tie = 0 if sl == 1 else 1
        key = (run, -centre_tie)
        if run >= MIN_FREE_RUN and (best_any is None or key > best_any[0]):
            best_any = (key, side, sl, run)
        if run >= max(1.5 * mine, 250.0) and (best_good is None or key > best_good[0]):
            best_good = (key, side, sl, run)
    pick = best_good if best_good is not None else (best_any if is_train else None)
    tag = "side good" if best_good is not None else "train short side"
    if pick is not None:
        _, side, sl, run = pick
        # M-49 locks: 2 s calm after a stumble; 0.7 s side lock after any side key
        if t < float(state.get("stumble_until", -1e9)):
            return "none", f"stumble calm: no side ({side} blocked 2 s) h {h} vs {runner_h:.0f} {'train' if is_train else 'barrier'}"
        if t - float(state.get("last_side_t", -1e9)) < 0.7:
            return "none", f"side lock 0.7 s ({side} blocked) h {h} vs {runner_h:.0f} {'train' if is_train else 'barrier'}"
        state["last_side_t"] = t
        state["last_side_dir"] = side
        return side, (f"{tag}: bottom {bottom} ttc {None if ttc is None else round(ttc, 2)} h {h} vs {runner_h:.0f} "
                      f"({'train' if is_train else 'barrier'}), mine {mine}, {side} free {run}")
    if is_train:
        return "none", (f"boxed in train: bottom {bottom} h {h} vs {runner_h:.0f} {runs} mine {mine}")
    # barrier: jump or roll only when no side lane is good, when due
    if bar["acted"] is not None:
        return "none", f"barrier already answered ({bar['acted']})"
    due = bottom >= ACT_BOTTOM or (bottom >= ACT_TTC_FROM and ttc is not None and ttc <= TTC_ACT)
    if not due:
        return "none", f"track bottom {bottom} ttc {None if ttc is None else round(ttc, 2)} h {h} vs {runner_h:.0f}"
    r = bar["readings"]
    highs = sum(1 for k in r if k == "high")
    lows = sum(1 for k in r if k == "low")
    if len(r) >= 3 and highs != lows:
        kind = "high" if highs > lows else "low"
        how = f"{highs}H/{lows}L readings"
    else:
        hh = o["bottom"] - o["top"]
        kind = "high" if hh > 0.6 * (o["bottom"] - 300) else "low"
        how = "height rule"
    action = "down" if kind == "high" else "up"
    bar["acted"] = action
    return action, (f"{'chevrons down' if kind == 'high' else 'chevrons up/bar'} ({how}), bottom {bottom} "
                    f"ttc {None if ttc is None else round(ttc, 2)} h {h} vs {runner_h:.0f} barrier, {runs} mine {mine}")
