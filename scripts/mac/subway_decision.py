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
    """Perspective time to contact from the last two (t, bottom) samples, or None."""
    if not hist_lane or len(hist_lane) < 2 or bottom <= VY + 5:
        return None
    (tp, yp) = hist_lane[-2]
    (tq, yq) = hist_lane[-1]
    dt = tq - tp
    if dt <= 0 or yq <= yp or yp <= VY + 2 or yq <= VY + 2:
        return None
    u_prev = 1.0 / (yp - VY)
    u_now = 1.0 / (yq - VY)
    if u_now >= u_prev:
        return None
    u_c = 1.0 / (Y_CONTACT - VY)
    return max(0.0, (u_now - u_c) * dt / (u_prev - u_now))


def decide(im, t, state):
    """Return (action, why). action in ('none', 'up', 'down', 'left', 'right').

    M-36: a barrier ahead -> stay in his lane and jump or roll; sideways ONLY for a train
    (blocked), into a lane free beside and free ahead, when the train is within 0.8 s; nothing in
    the first 2.0 s."""
    lane = int(state.get("lane", 1))
    runner = state.get("runner")
    lanes = SR.read_lanes(im, W, runner=runner)
    hist = state.setdefault("hist", {})
    for ln in (0, 1, 2):
        if lanes[ln]:
            hist.setdefault(ln, []).append((t, lanes[ln][0]["bottom"]))
            hist[ln] = hist[ln][-6:]
        else:
            hist[ln] = []
    elapsed = t - float(state.get("run_start_t", t))
    obs = lanes.get(lane) or []
    if not obs:
        return "none", "clear"
    o = obs[0]
    bottom = o["bottom"]
    ttc = time_to_contact(hist.get(lane, []), t, bottom)
    if elapsed < 2.0:
        return "none", f"first 2.0 s"
    if o["kind"] == "blocked":
        # train ahead: sideways only, when it is within 0.8 s, into a lane free beside + ahead
        if ttc is None or ttc > 0.8:
            return "none", f"train ahead {None if ttc is None else round(ttc, 2)} s (wait)"
        feet_y = ((runner[1] + runner[2]) if runner is not None else 760.0) + 60.0
        best = None
        for side, sl in (("left", lane - 1), ("right", lane + 1)):
            if not (0 <= sl <= 2):
                continue
            if not SR.lane_free_beside(im, sl, feet_y, W):
                continue
            if not SR.lane_free_ahead(im, sl, W):
                continue
            stretch = lanes[sl][0]["bottom"] if lanes[sl] else 999
            if stretch <= bottom:
                continue
            centre_tie = 0 if sl == 1 else 1
            key = (stretch, -centre_tie)
            if best is None or key > best[0]:
                best = (key, side, sl)
        if best is None:
            return "none", f"train ahead {round(ttc, 2)} s, no free side lane"
        _, side, sl = best
        return side, f"train ahead {round(ttc, 2)} s"
    # barrier: stay in his lane, act when bottom reaches y 470 or ttc <= 0.45 s
    due = bottom >= ACT_BOTTOM_Y or (ttc is not None and ttc <= TTC_ACT)
    if not due:
        return "none", f"wait {o['why']} bottom {bottom}"
    if o["kind"] == "low":
        return "up", f"{o['why']}, bottom {bottom}"
    return "down", f"{o['why']}, bottom {bottom}"
