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
import subway_side as SS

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
    # M-58: anchor HIS track on its two rails every frame he is on the ground, BEFORE read_lanes
    # (prev starts at 0.48 W = the centre lane); the runner blob is only the second choice
    _cx = SS.set_shift_gated(im, lane) if (runner is None or runner[1] > 600) else None
    if _cx is not None:
        state["rail_cx"] = _cx
    elif runner is not None and runner[1] > 600:
        rx, ry = runner[0], runner[1]
        tw = SR.TRACK_SLOPE * (ry - SR.TRACK_Y0)
        shift_now = (rx - (0.48 * W + (lane - 1) * tw / 3.0)) / max(1.0, ry - SR.TRACK_Y0)
        prev = state.get("shift")
        state["shift"] = shift_now if prev is None else 0.6 * prev + 0.4 * shift_now
        SR.TRACK_SHIFT = float(state["shift"])
    elif state.get("shift") is not None:
        SR.TRACK_SHIFT = float(state["shift"])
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
    # M-55 step 5 (C): his own lane's first blocker by walking up his column from ry-90; when it is
    # not a barrier and its base is past row 400, move to an open side whose block_row is at least
    # 60 px farther (or None); if no side is open, stay and look again next frame
    early_consulted = False
    if elapsed >= 2.0 and o["kind"] != "low" and o["kind"] != "high" and runner is not None:
        _ry = float(runner[1]) if runner[1] > 600 else 730.0
        _own = SS.own_block(im, lane, _ry - 90.0, W)
        if _own is not None and _own >= SS.ROW_EARLY:
            early_consulted = True
            _side, _why = SS.early_side(im, lane, _ry, _own, W)
            if _side is not None:
                if t < float(state.get("stumble_until", -1e9)):
                    return "none", f"stumble calm: no side ({_side} blocked 2 s)"
                if t - float(state.get("last_side_t", -1e9)) < 0.7:
                    return "none", f"side lock 0.7 s ({_side} blocked)"
                state["last_side_t"] = t
                state["last_side_dir"] = _side
                return _side, f"early side (own blocker row {_own}): {_why}"
    if o["kind"] == "blocked":
        if elapsed < 2.0:
            return "none", "first 2.0 s"
        if early_consulted:
            # M-57: early_side already looked at his lane's solid blocker and said stay
            return "none", "stay (early_side said stay)"
        # M-39: see the train at 1.2 s (not 0.8 s); a train read from the covered band (ttc None) acts
        if ttc is not None and ttc > 1.2:
            return "none", f"train ahead {round(ttc, 2)} s (wait)"
        # M-39: a side is closed only when a train is right beside him: under 30% ground at his
        # own rows (y 600..700). Among open sides take the longer free run, however short.
        # M-58 step 3: one rule everywhere - early_side() chooses the side (own_row from
        # own_block, or 520 when own_block is None but the band check says blocked); nothing else
        _ry = float(runner[1]) if runner is not None and runner[1] > 600 else 730.0
        _own = SS.own_block(im, lane, _ry - 90.0, W)
        if _own is None:
            _own = 520.0
        _side, _why = SS.early_side(im, lane, _ry, _own, W)
        if _side is None:
            return "none", f"stay: {_why}"
        side = _side
        sl = lane - 1 if side == "left" else lane + 1
        if t < float(state.get("stumble_until", -1e9)):
            return "none", f"stumble calm: no side ({side} blocked 2 s)"
        if t - float(state.get("last_side_t", -1e9)) < 0.7:
            return "none", f"side lock 0.7 s ({side} blocked)"
        state["last_side_t"] = t
        state["last_side_dir"] = side
        return side, f"blocked fallback: {_why}"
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
        # M-55: each barrier reading comes from barrier_kind(); None adds no reading
        _k, _ratio, _sn = SS.barrier_kind(im, lane, o["top"], bottom, W)
        if _k in ("low", "high"):
            bar["readings"].append(_k)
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
        # M-61 fix 5: red height over the rail gauge at the bottom row, above 1.0 = high
        kind = SS.kind_by_height(o["top"], o["bottom"])
        how = "kind_by_height"
    action = "down" if kind == "high" else "up"
    # M-61 fix 6: no opposite vertical key within 0.7 s of a vertical key
    if state.get("last_vert_dir") in ("up", "down") and state["last_vert_dir"] != action \
            and (t - float(state.get("last_vert_t", -1e9))) < 0.7:
        return "none", f"opposite vertical lock 0.7 s ({action} blocked after {state['last_vert_dir']})"
    state["last_vert_t"] = t
    state["last_vert_dir"] = action
    bar["acted"] = action
    return action, f"{'chevrons down' if kind == 'high' else 'chevrons up/bar'} ({how}), bottom {bottom} ttc {None if ttc is None else round(ttc, 2)}"
