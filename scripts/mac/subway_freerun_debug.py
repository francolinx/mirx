"""M-53: one debug sheet showing what the free-run measure sees.

Six frames from two labelled train-death runs at about 2.0, 1.5 and 1.0 s before the end.
On each: for each of the three lanes a vertical bar from his rows up to where the lane stops
being free, the px number and what the blocker was called (train / barrier / none), and the lane
the M-52 rule would choose. Output: docs/fleet/status/mac/figures/freerun_debug.jpg.
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "mac"))

import subway_decision as D  # noqa: E402
import subway_reader as SR  # noqa: E402


def blocker_name(im, lane, stop_y, W=425.0):
    """What sits at the stop row of the free run in that lane."""
    px = im.load()
    y = max(SR.SCAN_Y0, min(int(stop_y) - 6, im.size[1] - 1))
    x0, x1 = SR.lane_bounds(lane, y, W)
    n = dark = crim = 0
    for x in range(x0, x1, 2):
        r, g, b = px[x, y]
        n += 1
        if SR.is_dark(r, g, b):
            dark += 1
        if SR.is_crimson(r, g, b):
            crim += 1
    if n == 0:
        return "none"
    if dark / n >= 0.45:
        return "train"
    if crim / n >= 0.10:
        return "barrier"
    return "none"


def main() -> int:
    from PIL import Image, ImageDraw
    runs = ["07b67133a1", "8c00fd3449"]
    want = [-2000, -1500, -1050]
    tiles = []
    for rid in runs:
        import subway_replay_test as T
        frames = T.load_frames(rid)
        for w_ms in want:
            t_ms, im = min(frames, key=lambda f: abs(f[0] - w_ms))
            im = im.copy()
            dr = ImageDraw.Draw(im)
            pos = SR.runner_pos(im)
            ry = float(pos[1]) if pos is not None else 760.0
            start_y = max(SR.SCAN_Y0 + 4.0, ry - 70.0)
            state = {"lane": 1, "run_start_t": (t_ms / 1000.0) - 15.0, "runner": pos, "hist": {}, "run_hist": {}}
            # settle the run history: repeat this frame 3 times so the median is this frame's value
            for _ in range(3):
                action, why = D.decide(im, t_ms / 1000.0, state)
            for ln in (0, 1, 2):
                x0, x1 = SR.lane_bounds(ln, int(start_y))
                xm = (x0 + x1) // 2
                run = SR.free_run(im, ln, start_y, 425.0)
                stop_y = start_y - run
                name = blocker_name(im, ln, stop_y)
                col = (0, 255, 0) if ln == state.get("lane", 1) else (0, 200, 255)
                dr.line([(xm, start_y), (xm, stop_y)], fill=col, width=4)
                dr.line([(x0, stop_y), (x1, stop_y)], fill=col, width=2)
                dr.text((x0, max(SR.SCAN_Y0, stop_y - 12)), f"{ln}:{int(run)} {name}", fill=col)
            chosen = state.get("last_side_dir") or "-"
            dr.text((6, 40), f"{rid} {t_ms:+.0f} ms  M-52 action: {action} ({why[:46]})", fill=(255, 255, 0))
            tiles.append(im)
    # layout: 3 columns x 2 rows, each tile 600 px wide
    cw = 600
    th = int(round(tiles[0].height * cw / tiles[0].width))
    sheet = Image.new("RGB", (cw * 3, th * 2), (20, 20, 20))
    for i, t in enumerate(tiles):
        sheet.paste(t.resize((cw, th)), ((i % 3) * cw, (i // 3) * th))
    out = ROOT / "docs" / "fleet" / "status" / "mac" / "figures" / "freerun_debug.jpg"
    for q in (70, 60, 50, 40, 30):
        sheet.save(out, "JPEG", quality=q)
        if out.stat().st_size <= 350_000:
            break
    print("sheet:", out, sheet.size, out.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
