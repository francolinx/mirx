#!/usr/bin/env python3
"""S-82 item 4: runs/dota/review/franco_deaths_extra.mp4: his deaths that are not cards, each a plain
title card ("Match <id>, minute m:ss") then its clip. Uses review_build's renderer; no new recordings."""
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent))
import review_build as rb  # noqa: E402

EXTRA = [("9156174496", "10:22", "runs/dota/review/clips/clip_4496_2.mp4"),
         ("9147121412", "2:17", "runs/dota/review/clips/clip_1412_2.mp4"),
         ("9146476397", "11:29", "runs/dota/review/clips/clip_6397_4.mp4")]
OUT = rb.ROOT / "runs/dota/review/franco_deaths_extra.mp4"


def main() -> int:
    work = rb.WORK / "extra"
    work.mkdir(parents=True, exist_ok=True)
    segs = []
    for i, (mid, clock, clip) in enumerate(EXTRA, 1):
        im = Image.new("RGB", (rb.W, rb.H), (18, 20, 28))
        d = ImageDraw.Draw(im)
        d.text((rb.W // 2, rb.H // 2), f"Match {mid}, minute {clock}", font=rb.font(72), fill=(255, 255, 255), anchor="mm")
        png = work / f"title_{i}.png"
        im.save(png)
        seg = work / f"seg_{i}a.mp4"
        rb.still_segment(png, 5, seg)
        segs.append(seg)
        seg = work / f"seg_{i}b.mp4"
        rb.clip_segment(rb.ROOT / clip, seg)
        segs.append(seg)
    lst = work / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    rb.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
            "-movflags", "+faststart", str(OUT)])
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(OUT)],
                         capture_output=True, text=True).stdout.strip()
    print(f"built {OUT}: {len(EXTRA)} deaths, {float(dur):.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
