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
    specs = [("a0e435de79", "high"), ("8793427d9e", "blocked"), ("1b3c7a8974", "none")]
    sys.path.insert(0, str(ROOT / "src"))
    from mirx.agents import mac_ocr as OCR
    for rid, want in specs:
        allf = sorted(deaths.glob(f"{rid}_death_*.png"))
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
            lanes = R.read_lanes(im)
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
