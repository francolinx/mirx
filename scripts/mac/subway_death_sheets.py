"""M-31 A: contact sheets of the frames before each death.

For each run id: take runs/subway/deaths/<run>_death_NN.png in order, crop to the track
(rows 280..700 of the window: horizon to just under his feet), scale to 300 px wide, 5 per row,
burn one label line per frame (ms before the death, air/ground if known, action or "-"), and save
JPEG quality 70 under docs/fleet/status/mac/figures/death_<run>.jpg (< 350 KB).

Run: .venv/bin/python scripts/mac/subway_death_sheets.py <run_id> [<run_id> ...]
"""

from __future__ import annotations

import argparse
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEATHS = ROOT / "runs" / "subway" / "deaths"
FIGURES = ROOT / "docs" / "fleet" / "status" / "mac" / "figures"
CROP = (0, 280, 425, 700)          # track only: horizon to just under his feet
CELL_W = 300
PER_ROW = 5


def build_sheet(run_id: str, labels: dict[int, str] | None = None) -> pathlib.Path | None:
    from PIL import Image, ImageDraw
    files = sorted(DEATHS.glob(f"{run_id}_death_*.png"))
    if not files:
        return None
    ims = []
    for f in files:
        im = Image.open(f).convert("RGB").crop(CROP)
        h = int(round(im.height * CELL_W / im.width))
        im = im.resize((CELL_W, h))
        ims.append((f, im))
    n = len(ims)
    cell_h = ims[0][1].height + 16
    rows = (n + PER_ROW - 1) // PER_ROW
    sheet = Image.new("RGB", (CELL_W * PER_ROW, cell_h * rows), (20, 20, 20))
    dr = ImageDraw.Draw(sheet)
    for i, (f, im) in enumerate(ims):
        x = (i % PER_ROW) * CELL_W
        y = (i // PER_ROW) * cell_h
        sheet.paste(im, (x, y + 16))
        ms_before = -(n - 1 - i) * 100
        lab = f"{(labels or {}).get(i, '-')} {ms_before} ms"
        dr.text((x + 4, y + 2), lab, fill=(255, 255, 0))
    FIGURES.mkdir(parents=True, exist_ok=True)
    out = FIGURES / f"death_{run_id}.jpg"
    for q in (70, 60, 50, 40):
        sheet.save(out, "JPEG", quality=q)
        if out.stat().st_size <= 350_000:
            break
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+")
    args = ap.parse_args()
    for rid in args.runs:
        out = build_sheet(rid)
        print(rid, "->", out, out.stat().st_size if out else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
