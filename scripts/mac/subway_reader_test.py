"""M-33 offline test of the reader on the saved death frames (runs/subway/deaths/<run>_death_NN.png).

For the 10 frames before each crash prints how often the reader says the right thing:
  a0e435de79 -> "high" on N of 10
  8793427d9e -> "blocked" on N of 10
  1b3c7a8974 -> "no obstacle" on N of 10 and the runner on a coin on M of 10
"""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "mac"))

import subway_reader as R  # noqa: E402


def main() -> int:
    from PIL import Image
    deaths = ROOT / "runs" / "subway" / "deaths"
    specs = [("a0e435de79", "high"), ("8793427d9e", "blocked"), ("1b3c7a8974", "none"),
             ("f7b269e6bf", "none")]
    sys.path.insert(0, str(ROOT / "src"))
    from mirx.agents import mac_ocr as OCR
    def sheet_tiles(rid):
        """Split figures/death_<rid>.jpg (5 per row, 300 px wide track tiles) into frames."""
        import io
        from PIL import Image
        sheet = Image.open(ROOT / "docs" / "fleet" / "status" / "mac" / "figures" / f"death_{rid}.jpg").convert("RGB")
        cw = 300
        per = 5
        rows = sheet.height // max(1, int(round(420 * cw / 425.0)))
        cell_h = sheet.height // max(1, rows)
        tiles = []
        for i in range(per * rows):
            x = (i % per) * cw
            y = (i // per) * cell_h
            tile = sheet.crop((x, y, x + cw, y + cell_h))
            if tile.getbbox() is None:
                continue
            lit = sum(1 for p in tile.getdata() if max(p) > 25)
            if lit < 0.02 * tile.width * tile.height:
                continue                                # empty sheet cell
            tile = tile.resize((425, int(round(cell_h * 425 / cw))))
            canvas = Image.new("RGB", (425, 936), (0, 0, 0))
            canvas.paste(tile.crop((0, 0, 425, min(tile.height, 420))), (0, 280))
            tiles.append((f"{rid}_tile_{i:02d}", canvas))
        return tiles

    for rid, want in specs:
        allf = sorted(deaths.glob(f"{rid}_death_*.png"))
        if not allf:
            tiles = sheet_tiles(rid)
            hits = sum(1 for _n, im in tiles if all(R.read_lanes(im)[ln] == [] for ln in (0, 1, 2)))
            print(f"{rid}: none on {hits}/{len(tiles)} (tiles from sheet)")
            for n, im in tiles:
                print("   ", n, [R.read_lanes(im)[ln][0]["kind"] if R.read_lanes(im)[ln] else "none" for ln in (0, 1, 2)])
            continue
        # the 10 frames before the first Continue? screen
        cut = len(allf)
        for i, f in enumerate(allf):
            im = Image.open(f).convert("RGB")
            px = im.load()
            w = sum(1 for y in range(340, 620, 8) for x in range(70, 360, 8)
                    if min(px[x, y]) > 180)
            tot = len(range(340, 620, 8)) * len(range(70, 360, 8))
            if w / tot > 0.35:                      # the white Continue? panel
                cut = i
                break
        files = allf[max(0, cut - 10):cut] or allf[-10:]
        hits = 0
        coin = 0
        details = []
        for f in files:
            im = Image.open(f).convert("RGB")
            lanes = R.read_lanes(im, runner=R.runner_pos(im))
            kinds = [lanes[ln][0]["kind"] if lanes[ln] else "none" for ln in (0, 1, 2)]
            if want == "none":
                ok = all(k == "none" for k in kinds)
            else:
                ok = want in kinds
            hits += 1 if ok else 0
            pos = R.runner_pos(im)
            # "runner on a coin": the old gold tracker would pick a coin; report when no runner blob found
            if pos is None:
                coin += 1
            details.append((f.name[-6:-4], kinds, pos is not None))
        print(f"{rid}: {want} on {hits}/{len(files)}; runner blob found on {len(files) - coin}/{len(files)} (no blob on {coin})")
        for d in details:
            print("   ", d)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
