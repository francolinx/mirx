"""M-35 decision function: decide(im, t, state) -> (action, why).

The live loop and the replay test both call this. Rules (M-35, with M-36..M-49 changes):
- Nothing is sent in the first 2.0 s of a run.
- A barrier (low/high): act when its bottom edge in his lane reaches y 440, or sooner (once the
  bottom is at y 372 or below) if the time to contact is <= 0.50 s. 'low' -> up, 'high' -> down.
- A train ('blocked'): go sideways only when it is within 1.2 s, into a side lane that is free
  beside him (>= 30% ground at his own rows) and has the longer free run (>= 80 px). On a tie
  prefer the centre lane.
- After a side key: no other side key for 0.7 s, and no side key for 2 s after a stumble.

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
    if o["kind"] == "blocked":
        if elapsed < 2.0:
            return "none", "first 2.0 s"
        # M-39: see the train at 1.2 s (not 0.8 s); a train read from the covered band (ttc None) acts
        if ttc is not None and ttc > 1.2:
            return "none", f"train ahead {round(ttc, 2)} s (wait)"
        # M-39: a side is closed only when a train is right beside him: under 30% ground at his
        # own rows (y 600..700). Among open sides take the longer free run, however short.
        best = None
        runs = {}
        # M-45: the beside check follows the runner's own rows (he may be in the air)
        ry = float(runner[1]) if runner is not None else 700.0
        b0 = max(0.0, min(936.0, ry - 60.0))
        b1 = max(b0 + 40.0, min(936.0, ry + 140.0))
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
            if run < MIN_FREE_RUN:
                continue
            centre_tie = 0 if sl == 1 else 1
            key = (run, -centre_tie)
            if best is None or key > best[0]:
                best = (key, side, sl, run)
        if best is None:
            return "none", f"boxed in, train ahead {None if ttc is None else round(ttc, 2)} s {runs}"
        _, side, sl, run = best
        # M-49: calm-down and locks. No side key for 2 s after a stumble; no other side key for
        # 0.7 s after any side key; the opposite key is locked 1.2 s unless a train is in his lane
        if t < float(state.get("stumble_until", -1e9)):
            return "none", f"stumble calm: no side ({side} blocked 2 s)"
        last_t = float(state.get("last_side_t", -1e9))
        last_dir = state.get("last_side_dir")
        if t - last_t < 0.7:
            return "none", f"side lock 0.7 s ({side} blocked)"
        if last_dir is not None and side != last_dir and (t - last_t) < 1.2:
            # a train is in his lane again (we are in the blocked branch), so the reverse is allowed
            pass
        state["last_side_t"] = t
        state["last_side_dir"] = side
        return side, f"train ahead {None if ttc is None else round(ttc, 2)} s, free run {run}"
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
