#!/usr/bin/env python3
"""S-85: runs/dota/review/FINAL_franco_deaths_captioned.mp4, the nine deaths with the reasoning
under each clip while it plays, plus 720p copies. ffmpeg and Pillow only; no screen.

For each card in docs/fleet/planner/death_cards.json (word for word):
  - a 3 s title card (title only, large);
  - the clip scaled to 1600x900 at (160, 0) on a black 1920x1080 frame, with the 180 px band
    under it: the card's title small at the top left for the whole clip, and the three texts
    one after the other across the clip (first, second, last third), white, ~34 px, at most
    3 lines, centred (30 px if a text does not fit 3 lines at 34 px).
After the ninth clip: the patterns and closing cards as in the first cut.

    .venv/bin/python scripts/linux/captioned_build.py
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "docs/fleet/planner/death_cards.json"
TIMES = ROOT / "docs/fleet/status/spark/death_times.json"
REVIEW = ROOT / "runs/dota/review"
OUT = REVIEW / "FINAL_franco_deaths_captioned.mp4"
OUT720 = REVIEW / "FINAL_franco_deaths_captioned_720p.mp4"
WORK = REVIEW / "build_captioned"
W, H = 1920, 1080
BAND = 180
MAXW = 1840
THIRDS = (("what_happened", "What happened: "), ("moment_lost", "The moment it was lost: "),
          ("kept_alive", "What would have kept you alive: "))


def font(sz: int):
    return ImageFont.load_default(size=sz)


def wrap(d: ImageDraw.ImageDraw, text: str, f, width: int) -> list[str]:
    lines, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if d.textlength(t, font=f) <= width:
            line = t
        else:
            lines.append(line)
            line = w
    if line:
        lines.append(line)
    return lines


def fit(d, text, sizes=(34, 30, 28, 26, 24, 22)):
    for sz in sizes:
        lines = wrap(d, text, font(sz), MAXW)
        if len(lines) <= 3:
            return sz, lines
    return sizes[-1], wrap(d, text, font(sizes[-1]), MAXW)


def band_image(title: str, text: str, out: Path) -> None:
    im = Image.new("RGB", (W, BAND), (0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((16, 4), title, font=font(20), fill=(170, 170, 170))
    sz, lines = fit(d, text)
    f = font(sz)
    lh = int(sz * 1.22)
    top = 34 + max(0, (BAND - 40 - lh * len(lines)) // 2)
    for i, ln in enumerate(lines):
        wpx = d.textlength(ln, font=f)
        d.text(((W - wpx) / 2, top + i * lh), ln, font=f, fill=(255, 255, 255))
    im.save(out)


def title_card(title: str, out: Path) -> None:
    im = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(im)
    for sz in (96, 84, 72, 64, 56, 48):
        f = font(sz)
        lines = wrap(d, title, f, W - 160)
        if len(lines) <= 3:
            break
    lh = int(sz * 1.25)
    top = (H - lh * len(lines)) // 2
    for i, ln in enumerate(lines):
        wpx = d.textlength(ln, font=f)
        d.text(((W - wpx) / 2, top + i * lh), ln, font=f, fill=(255, 255, 255))
    im.save(out)


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg failed: " + r.stderr[-1200:])


def duration(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                 "csv=p=0", str(p)], capture_output=True, text=True).stdout.strip())


def clip_segment(clip: Path, card: dict, idx: int, out: Path) -> None:
    d_s = duration(clip)
    t1, t2 = d_s / 3.0, 2.0 * d_s / 3.0
    bands = []
    for j, (key, label) in enumerate(THIRDS):
        p = WORK / f"band_{idx}_{j}.png"
        band_image(card["title"], label + card[key], p)
        bands.append(p)
    fc = (f"[0:v]scale=1600:900,pad=1920:1080:160:0:color=black[b];"
          f"[b][1:v]overlay=0:900:enable='between(t,0,{t1:.3f})'[v1];"
          f"[v1][2:v]overlay=0:900:enable='between(t,{t1:.3f},{t2:.3f})'[v2];"
          f"[v2][3:v]overlay=0:900:enable='gte(t,{t2:.3f})',format=yuv420p[v]")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-i", str(bands[0]), "-i", str(bands[1]),
         "-i", str(bands[2]), "-filter_complex", fc, "-map", "[v]", "-an", "-r", "30",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)])


def main() -> int:
    data = json.loads(CARDS.read_text())
    times = {int(t["card"]): t for t in json.loads(TIMES.read_text()) if t.get("clip")}
    WORK.mkdir(parents=True, exist_ok=True)
    segs = []
    for i, c in enumerate(data["cards"], 1):
        png = WORK / f"title_{i:02d}.png"
        title_card(c["title"], png)
        seg = WORK / f"seg_{i:02d}a.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(png), "-t", "3",
             "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30", str(seg)])
        segs.append(seg)
        clip = ROOT / times[i]["clip"]
        seg = WORK / f"seg_{i:02d}b.mp4"
        clip_segment(clip, c, i, seg)
        segs.append(seg)
    for name in ("patterns", "closing"):
        png = REVIEW / "build" / f"{name}.png"
        seg = WORK / f"seg_{name}.mp4"
        run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-i", str(png), "-t", "16",
             "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", "30", str(seg)])
        segs.append(seg)
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
         "-movflags", "+faststart", str(OUT)])
    run(["ffmpeg", "-v", "error", "-y", "-i", str(OUT), "-vf", "scale=1280:720,format=yuv420p",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "27", "-c:a", "aac", "-b:a", "96k",
         "-movflags", "+faststart", str(OUT720)])
    print(f"built {OUT}: {duration(OUT):.0f} s; 720p copy {OUT720.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
