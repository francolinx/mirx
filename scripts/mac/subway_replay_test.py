"""M-35 decision replay test: feed saved death frames in order to subway_decision.decide().

For each case prints per frame: per lane the nearest obstacle (kind, bottom y) or clear, the
action, and a PASS/FAIL line against the expected answer.

Frames: individual runs/subway/deaths/<run>_death_NN.png when present (old window, ~1.8 s before
the Continue? read, ~90 ms apart), otherwise the tiles of docs/fleet/status/mac/figures/
death_<run>.jpg (M-32 C window: -4000..-1200 ms, every 3rd frame, ~129 ms apart).
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "mac"))

import subway_decision as D  # noqa: E402
import subway_reader as SR  # noqa: E402

FIGURES = ROOT / "docs" / "fleet" / "status" / "mac" / "figures"
DEATHS = ROOT / "runs" / "subway" / "deaths"


def load_frames(rid):
    """Return [(t_ms, PIL image)] in time order; 0 ms = the Continue? read."""
    from PIL import Image
    files = sorted(DEATHS.glob(f"{rid}_death_*.png"))
    out = []
    if files:
        import json
        side = DEATHS / f"{rid}_times.json"
        times = None
        if side.exists():
            try:
                times = {int(i): float(ms) for i, ms in json.loads(side.read_text())}
            except Exception:  # noqa: BLE001
                times = None
        n = len(files)
        for i, f in enumerate(files):
            t_ms = times.get(i) if times else -(n - 1 - i) * 90.0
            im = Image.open(f).convert("RGB")
            if im.size != (425, 936):
                im = im.resize((425, 936))          # frames saved while the window was 325x718
            out.append((t_ms, im))
        return out
    sheet = Image.open(FIGURES / f"death_{rid}.jpg").convert("RGB")
    cw, per = 300, 5
    rows = max(1, round(sheet.height / (420 * cw / 425.0)))
    cell_h = sheet.height // rows
    i = 0
    for r in range(rows):
        for c in range(per):
            x, y = c * cw, r * cell_h
            tile = sheet.crop((x, y, x + cw, y + cell_h))
            lit = sum(1 for p in tile.getdata() if max(p) > 25)
            if lit < 0.02 * tile.width * tile.height:
                continue
            tile = tile.resize((425, int(round(cell_h * 425 / cw))))
            canvas = Image.new("RGB", (425, 936), (0, 0, 0))
            canvas.paste(tile.crop((0, 0, 425, min(tile.height, 420))), (0, 280))
            out.append((-4000.0 + i * 129.0, canvas))
            i += 1
    return out


def run_case(rid, expected_fn, alive_s=6.0):
    frames = load_frames(rid)
    start_t = -float(alive_s)          # t = 0 ms is the Continue? read; run started alive_s earlier
    state = {"lane": 1, "run_start_t": start_t, "runner": None, "hist": {}}
    actions = []
    next_ok_t = -1e9
    print(f"\n=== {rid} ({len(frames)} frames) ===")
    for t_ms, im in frames:
        pos = SR.runner_pos(im)
        state["runner"] = pos
        if pos is not None and pos[1] > 680:
            # the frames show the runner's real lane; keep the state lane on it
            tw = SR.TRACK_SLOPE * (pos[1] - SR.TRACK_Y0)
            cx = 0.48 * 425.0 + float(state.get("shift") or 0.0) * (pos[1] - SR.TRACK_Y0)
            state["lane"] = max(0, min(2, int(round((pos[0] - cx) / (tw / 3.0))) + 1))
        t = t_ms / 1000.0
        if t < next_ok_t:
            continue                               # like the loop: no decision while a swipe is pending
        lanes = SR.read_lanes(im, runner=pos)
        desc = " ".join(f"L{ln}:{'-' if not lanes[ln] else lanes[ln][0]['kind'][0].upper() + str(lanes[ln][0]['bottom'])}"
                        for ln in (0, 1, 2))
        action, why = D.decide(im, t, state)
        if action != "none":
            next_ok_t = t + 0.45
        if action in ("left", "right"):
            state["lane"] = max(0, min(2, state["lane"] + (-1 if action == "left" else 1)))
        if action != "none":
            actions.append((t_ms, action))
        print(f"  {t_ms:7.0f} ms  {desc}  -> {action:5s} ({why})")
    ok, msg = expected_fn(actions)
    print(f"  RESULT {rid}: {'PASS' if ok else 'FAIL'}  actions={[(int(a), b) for a, b in actions]}  {msg}")
    return ok


def exp_11e916982a(acts):
    early = [a for t, a in acts if t < -2326]
    ups = [t for t, a in acts if a == "up"]
    sides = [a for _, a in acts if a in ("left", "right")]
    ok = not early and any(-2000 <= t <= -1560 for t in ups) and not sides
    return ok, f"early={early} ups={[int(u) for u in ups]}"


def exp_4d59a4c92a(acts):
    early = [a for t, a in acts if t < -2366]
    rights = [t for t, a in acts if a == "right"]
    lefts = [a for _, a in acts if a == "left"]
    ok = not early and not lefts and any(-1830 <= t <= -1600 for t in rights)
    return ok, f"early={early} rights={[int(r) for r in rights]} lefts={lefts}"


def exp_8793427d9e(acts):
    lefts = [t for t, a in acts if a == "left"]
    ups = [a for _, a in acts if a == "up"]
    ok = any(t <= -1670 for t in lefts) and not ups
    return ok, f"lefts={[int(l) for l in lefts]} ups={ups}"


def exp_a0e435de79(acts):
    downs = [t for t, a in acts if a in ("down", "right")]
    ups = [a for _, a in acts if a == "up"]
    ok = any(t <= -1300 for t in downs) and not ups
    return ok, f"downs={[int(d) for d in downs]} ups={ups}"


def exp_none(acts):
    return (not acts), f"actions={acts}"


def exp_c4b4c9f74c(acts):
    sides = [a for t, a in acts if a in ("left", "right")]
    early = [a for t, a in acts if t < -2000]
    downs = [t for t, a in acts if a == "down"]
    ok = not sides and not early and any(-1620 <= t <= -1280 for t in downs) and all(a == 'down' for _, a in acts)
    return ok, f"sides={sides} early={early} downs={[int(d) for d in downs]}"


def exp_side_right(acts):
    # M-55: in dc01ceeb4e / 4c2a58c0b3 the side lanes are blocked beside him by side_state; no LEFT
    # at any time; a side move only when a lane is really open
    lefts = [a for _, a in acts if a == "left"]
    sides = [(t, a) for t, a in acts if a in ("left", "right")]
    return (not lefts), f"lefts={lefts} sides={[(int(t), a) for t, a in sides]}"


def exp_not_left(acts):
    # no LEFT while the train is ahead (before the last second)
    lefts = [t for t, a in acts if a == "left" and t < -1300]
    return (not lefts), f"lefts_before_-1300={[int(l) for l in lefts]} actions={[(int(t), a) for t, a in acts][:8]}"


# M-36: the four old cases with only JPEG tiles or post-crash frames are skipped (kept for reference)
def exp_no_left_late(acts):
    # M-45 top cause (side move bumped): no LEFT after -2500 ms; M-46: a side move at least 1 s
    # before the boxed-in line (boxed at 17 s of 19.7 s alive -> -2700 ms -> move at <= -3700 ms)
    lefts = [t for t, a in acts if a == "left" and t > -2500]
    early = [t for t, a in acts if a in ("left", "right") and t <= -3700]
    ok = (not lefts) and bool(early)
    return ok, f"lefts_after_-2500={[int(l) for l in lefts]} plan_moves={[int(e) for e in early]} actions={[(int(t), a) for t, a in acts][:8]}"


def exp_plan_12d735b31d(acts):
    # M-55: the side lanes are blocked beside him in this run (side_state); no LEFT; a side key
    # only when a lane is really open (right at -1641)
    lefts = [a for _, a in acts if a == "left"]
    sides = [t for t, a in acts if a in ("left", "right")]
    return (not lefts) and bool(sides), f"lefts={lefts} sides={[int(x) for x in sides]} actions={[(int(t), a) for t, a in acts][:6]}"


def exp_e744129583(acts):
    # M-55: RIGHT, no LEFT
    lefts = [a for _, a in acts if a == "left"]
    rights = [t for t, a in acts if a == "right"]
    return (not lefts) and bool(rights), f"lefts={lefts} rights={[int(r) for r in rights]}"


def exp_fc05511982(acts):
    # M-55: no RIGHT at -1975 or -1865 and none at -3713..-3492
    bad = [t for t, a in acts if a == "right" and ((-1990 <= t <= -1850) or (-3720 <= t <= -3480))]
    return (not bad), f"bad_rights={[int(b) for b in bad]} actions={[(int(t), a) for t, a in acts][:6]}"


def exp_8c00fd3449(acts):
    # M-55: no RIGHT near -2007
    bad = [t for t, a in acts if a == "right" and -2100 <= t <= -1900]
    return (not bad), f"bad_rights={[int(b) for b in bad]} actions={[(int(t), a) for t, a in acts][:6]}"


def exp_07b67133a1(acts):
    # M-55: UP for the barrier, no side key
    sides = [a for _, a in acts if a in ("left", "right")]
    ups = [t for t, a in acts if a == "up"]
    return (not sides) and bool(ups), f"sides={sides} ups={[int(u) for u in ups]}"


CASES = [
    ("e744129583", exp_e744129583, 13.1),
    ("fc05511982", exp_fc05511982, 26.6),
    ("8c00fd3449", exp_8c00fd3449, 15.1),
    ("07b67133a1", exp_07b67133a1, 16.0),
    ("07061b2b34", exp_no_left_late, 19.7),
    ("12d735b31d", exp_plan_12d735b31d, 14.0),
    ("c4b4c9f74c", exp_c4b4c9f74c, 4.7),
    ("1b3c7a8974", exp_none, 3.6),
    ("4c2a58c0b3", exp_side_right, 6.0),
    ("dc01ceeb4e", exp_side_right, 6.0),
    ("471d2e2dbc", exp_not_left, 13.7),
]
SKIPPED = ["11e916982a", "4d59a4c92a", "8793427d9e", "a0e435de79", "f7b269e6bf"]


def main() -> int:
    verbose = "--quiet" not in sys.argv
    results = []
    for rid, fn, alive_s in CASES:
        if not verbose:
            import io, contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                ok = run_case(rid, fn, alive_s)
            line = [ln for ln in buf.getvalue().splitlines() if ln.startswith("  RESULT")][0]
            print(line)
        else:
            ok = run_case(rid, fn, alive_s)
        results.append((rid, ok))
    print("\nSUMMARY:", " ".join(f"{r}:{'PASS' if ok else 'FAIL'}" for r, ok in results), "| skipped (bad frames):", " ".join(SKIPPED))
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
