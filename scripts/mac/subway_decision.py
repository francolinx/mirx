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

    M-52: look as far as the picture shows (free run per lane to the horizon, median of the last
    3 frames); move early when his lane shows a blocker in view and an adjacent lane (free beside
    him on his rows) has a free run >= 1.5x his AND >= 250 px longer; stay when his lane is the
    best (longest or within 15%); no ping-pong (back into the lane just left only if it is now
    >= 2x his); M-49 locks stay; last-moment fallback (blocked at 1.1 s, no good side): a low
    blocker (height <= 1.3x his) is jumped/rolled by its chevrons; a tall one (train) -> the
    longer side lane even if short."""
    lane = int(state.get("lane", 1))
    runner = state.get("runner")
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
    if not obs and SR.ground_fraction(im, lane, 380, 520, W) < 0.35:
        obs = [{"kind": "blocked", "top": 440, "bottom": 520, "y": 440, "lane": lane, "why": "train (near band)"}]
    if not obs:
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
    ry = float(runner[1]) if runner is not None else 760.0
    b0 = max(0.0, min(936.0, ry - 60.0))
    b1 = max(b0 + 40.0, min(936.0, ry + 140.0))
    # M-52 rule 1: free run per lane from his rows up to the first blocker, out to the horizon
    start_y = max(SR.SCAN_Y0 + 4.0, ry - 70.0)
    max_run = start_y - SR.SCAN_Y0
    rh = state.setdefault("run_hist", {})
    runs = {}
    for ln in (0, 1, 2):
        r_now = float(SR.free_run(im, ln, start_y, W))
        rh.setdefault(ln, []).append(r_now)
        rh[ln] = rh[ln][-3:]
        runs[ln] = sorted(rh[ln])[len(rh[ln]) // 2]          # median of the last 3 frames
    mine = runs[lane]
    # blocker height vs his own height at that distance (M-51 rule 2)
    h = SR.blocker_height(im, lane, bottom, W)
    runner_h = max(30.0, 0.336 * max(1.0, bottom - 300.0))
    is_train = (o["kind"] == "blocked") or (h > 1.3 * runner_h)
    if not is_train:
        if bar["acted"] is not None and bar["last_bottom"] is not None and bottom < bar["last_bottom"] - 25:
            bar = state["bar"] = {"readings": [], "acted": None, "last_bottom": None, "last_t": None}
        bar["last_bottom"] = max(bottom, bar["last_bottom"] or 0)
        bar["last_t"] = t
        if bottom >= READ_FROM and bar["acted"] is None:
            bar["readings"].append(o["kind"])
    # M-52 rules 2-4: early lane choice while his lane shows a blocker in view
    blocker_in_view = mine < (max_run - 8.0)
    side_info = {}
    cands = []
    if blocker_in_view:
        for side, sl in (("left", lane - 1), ("right", lane + 1)):
            if not (0 <= sl <= 2):
                side_info[side] = "edge"
                continue
            if SR.ground_fraction(im, sl, b0, b1, W) < 0.30:
                side_info[side] = "closed"
                continue
            r_sl = runs[sl]
            side_info[side] = r_sl
            # M-52 rule 4: no ping-pong - the lane he just left only if >= 2x his
            just_left = None
            if state.get("last_side_dir") == "left":
                just_left = lane + 1
            elif state.get("last_side_dir") == "right":
                just_left = lane - 1
            if sl == just_left and r_sl < 2.0 * mine:
                side_info[side] = f"{r_sl}(no ping-pong)"
                continue
            if r_sl >= 1.5 * mine and r_sl >= mine + 250.0:
                cands.append((r_sl, side, sl))
    if cands:
        cands.sort(key=lambda c: -c[0])
        best = cands[0]
        if len(cands) > 1 and cands[1][0] >= 0.85 * best[0]:
            # within 15%: prefer the centre lane if one of them is the centre
            centre = [c for c in cands[:2] if c[2] == 1]
            if centre:
                best = centre[0]
        r_sl, side, sl = best
        if t < float(state.get("stumble_until", -1e9)):
            return "none", f"stumble calm: no side ({side} blocked 2 s) h {h} vs {runner_h:.0f} {'train' if is_train else 'barrier'}"
        if t - float(state.get("last_side_t", -1e9)) < 0.7:
            return "none", f"side lock 0.7 s ({side} blocked) h {h} vs {runner_h:.0f} {'train' if is_train else 'barrier'}"
        state["last_side_t"] = t
        state["last_side_dir"] = side
        lead = None if ttc is None else round(ttc, 2)
        return side, (f"early lane: mine {mine:.0f} px, {side} {r_sl:.0f} px (>=1.5x and +250); blocker bottom {bottom} "
                      f"ttc {lead} h {h} vs {runner_h:.0f} {'train' if is_train else 'barrier'}")
    # M-52 rule 3: his lane is the best (longest or within 15%) -> stay, no side move
    # (only matters while his lane is free of a blocker; with a blocker in view the fallback runs)
    # M-51 rule 5: last-moment fallback when blocked within ~1.1 s
    blocked_now = (ttc is not None and ttc <= 1.1) or (ttc is None and (bottom >= 440 or mine < 300 or o["kind"] == "blocked"))
    if not blocked_now:
        return "none", f"wait bottom {bottom} ttc {None if ttc is None else round(ttc, 2)} mine {mine:.0f} h {h} vs {runner_h:.0f}"
    best_any = None
    for side, sl in (("left", lane - 1), ("right", lane + 1)):
        if not (0 <= sl <= 2):
            continue
        if SR.ground_fraction(im, sl, b0, b1, W) < 0.30:
            continue
        r_sl = runs[sl]
        if r_sl < MIN_FREE_RUN:
            continue
        key = (r_sl, 0 if sl == 1 else -1)
        if best_any is None or key > best_any[0]:
            best_any = (key, side, sl, r_sl)
    if is_train:
        if best_any is None:
            return "none", f"boxed in train: bottom {bottom} h {h} vs {runner_h:.0f} {side_info} mine {mine:.0f}"
        _, side, sl, r_sl = best_any
        if t < float(state.get("stumble_until", -1e9)):
            return "none", f"stumble calm: no side ({side} blocked 2 s) h {h} vs {runner_h:.0f} train"
        if t - float(state.get("last_side_t", -1e9)) < 0.7:
            return "none", f"side lock 0.7 s ({side} blocked) h {h} vs {runner_h:.0f} train"
        state["last_side_t"] = t
        state["last_side_dir"] = side
        return side, (f"train short side: bottom {bottom} ttc {None if ttc is None else round(ttc, 2)} h {h} vs {runner_h:.0f} "
                      f"mine {mine:.0f}, {side} {r_sl:.0f} px")
    # a low barrier: jump or roll when due, kind by chevron majority (M-37)
    if bar["acted"] is not None:
        return "none", f"barrier already answered ({bar['acted']})"
    due = bottom >= ACT_BOTTOM or (bottom >= ACT_TTC_FROM and ttc is not None and ttc <= TTC_ACT)
    if not due:
        return "none", f"track bottom {bottom} ttc {None if ttc is None else round(ttc, 2)} h {h} vs {runner_h:.0f} barrier"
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
                    f"ttc {None if ttc is None else round(ttc, 2)} h {h} vs {runner_h:.0f} barrier, {side_info} mine {mine:.0f}")
