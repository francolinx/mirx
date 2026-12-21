"""M-55 step 2: figures/sidecols_debug.jpg - six truth frames with his column (green), the old side
columns (magenta), the new side columns (cyan left, yellow right) and each block_row as a bar."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "mac"))

import subway_replay_test as T  # noqa: E402
import subway_reader as SR  # noqa: E402
import subway_side as SS  # noqa: E402


def main() -> int:
    from PIL import Image, ImageDraw
    picks = SS.TRUTH[:6]
    tiles = []
    for rid, want_ms, lane, left, right in picks:
        frames = T.load_frames(rid)
        t_ms, im = min(frames, key=lambda f: abs(f[0] - want_ms))
        im = im.copy()
        d = ImageDraw.Draw(im)
        pos = SR.runner_pos(im)
        ry = pos[1] if pos is not None and pos[1] > 600 else 730.0
        if pos is not None and pos[1] > 600:
            SR.TRACK_SHIFT = (pos[0] - (0.48 * 425.0 + (lane - 1) * SS.gauge(ry))) / max(1.0, ry - SR.TRACK_Y0)
        # his column (green) and the old side columns (magenta) at the rows of the old reader bands
        for y in range(SR.SCAN_Y0, int(ry) + 1, 4):
            x0, x1 = SR.lane_bounds(lane, y)
            d.line([(x0, y), (x1, y)], fill=(0, 220, 0))
            if y % 16 == 0:
                for s in (-1, 1):
                    ox0, ox1 = SR.lane_bounds(lane + s, y)
                    d.line([(ox0, y), (ox1, y)], fill=(255, 0, 255))
        for side, col in ((-1, (0, 255, 255)), (1, (255, 255, 0))):
            st = SS.side_state(im, lane, side, ry)
            for y in range(SR.SCAN_Y0, int(ry) + 1, 4):
                b = SS.side_bounds(lane, side, y)
                if b is not None:
                    d.line([(b[0], y), (b[1], y)], fill=col)
            if st["block_row"] is not None:
                b = SS.side_bounds(lane, side, st["block_row"]) or (10, 40)
                d.line([(b[0], st["block_row"]), (b[1], st["block_row"])], fill=(255, 60, 60), width=4)
        d.rectangle([0, 282, 425, 302], fill=(0, 0, 0))
        d.text((4, 285), f"{rid} {t_ms:+.0f} ms lane {lane}  green=his magenta=old cyan=L yellow=R", fill=(255, 255, 0))
        crop = im.crop((0, 280, 425, 936))
        tw = 300
        crop = crop.resize((tw, int(round(crop.height * tw / 425))))
        tiles.append(crop)
    h = max(t.height for t in tiles)
    sheet = Image.new("RGB", (300 * len(tiles), h), (20, 20, 20))
    for i, t in enumerate(tiles):
        sheet.paste(t, (i * 300, 0))
    out = ROOT / "docs" / "fleet" / "status" / "mac" / "figures" / "sidecols_debug.jpg"
    for q in (70, 60, 50, 40, 30):
        sheet.save(out, "JPEG", quality=q)
        if out.stat().st_size <= 350_000:
            break
    print("sheet:", out, sheet.size, out.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
