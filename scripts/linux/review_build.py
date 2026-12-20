#!/usr/bin/env python3
"""S-79: build runs/dota/review/franco_deaths_review.mp4 from the planner's cards and the proven clips.

For each card in docs/fleet/planner/death_cards.json (word for word): the card for
seconds_per_card, then its clip if docs/fleet/status/spark/death_times.json has one,
scaled to fit 1920x1080 without stretching. Then the patterns card and the closing card.
The single permitted text change (S-68): when the client clock of a death differs from
the card's "Minute m:ss" by more than 20 s, the title carries the client clock.

    .venv/bin/python scripts/linux/review_build.py

Needs Pillow and ffmpeg on PATH.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
CARDS = ROOT / "docs/fleet/planner/death_cards.json"
TIMES = ROOT / "docs/fleet/status/spark/death_times.json"
OUT = ROOT / "runs/dota/review/franco_deaths_review.mp4"
WORK = ROOT / "runs/dota/review/build"
W, H, FPS = 1920, 1080, 30


def font(size: int):
    return ImageFont.load_default(size=size)


def secs(mmss: str) -> int:
    m = re.fullmatch(r"(-?)(\d+):(\d\d)", mmss.strip())
    if not m:
        raise ValueError(mmss)
    v = int(m.group(2)) * 60 + int(m.group(3))
    return -v if m.group(1) else v


def title_with_clock(title: str, client: str | None) -> tuple[str, str | None]:
    """Replace 'Minute m:ss' in the title by the client clock when they differ by > 20 s."""
    if not client:
        return title, None
    m = re.search(r"(Minute )(\d+:\d\d)", title)
    if not m:
        return title, None
    if abs(secs(m.group(2)) - secs(client)) <= 20:
        return title, None
    return title[:m.start(2)] + client + title[m.end(2):], m.group(2)


def wrap(d, text, x, y, f, width, fill, gap=10):
    line, yy = "", y
    for w in str(text).split():
        t = (line + " " + w).strip()
        if d.textlength(t, font=f) <= width:
            line = t
        else:
            d.text((x, yy), line, font=f, fill=fill)
            yy += f.size + gap
            line = w
    if line:
        d.text((x, yy), line, font=f, fill=fill)
        yy += f.size + gap
    return yy


def death_card(title: str, c: dict) -> Image.Image:
    im = Image.new("RGB", (W, H), (18, 20, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 140), fill=(40, 60, 110))
    wrap(d, title, 70, 35, font(56), 1780, (255, 255, 255))
    yy = 180
    for label, key, col in (("What happened", "what_happened", (255, 210, 150)),
                            ("The moment it was lost", "moment_lost", (255, 160, 160)),
                            ("What would have kept you alive", "kept_alive", (170, 240, 170))):
        d.text((70, yy), label, font=font(40), fill=col)
        yy += 58
        yy = wrap(d, c.get(key, ""), 80, yy, font(36), 1760, (235, 235, 235)) + 24
    return im


def list_card(lines: list[str], hdr_fill) -> Image.Image:
    im = Image.new("RGB", (W, H), (18, 20, 28))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 140), fill=hdr_fill)
    d.text((70, 40), str(lines[0]) if lines else "", font=font(52), fill=(255, 255, 255))
    yy = 190
    for ln in lines[1:]:
        yy = wrap(d, "- " + str(ln), 80, yy, font(36), 1760, (235, 235, 235)) + 14
    return im


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("ffmpeg failed: " + r.stderr[-800:])


def still_segment(png: Path, seconds: int, out: Path):
    run(["ffmpeg", "-v", "error", "-y", "-loop", "1", "-framerate", str(FPS), "-i", str(png), "-t", str(seconds),
         "-vf", "format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-r", str(FPS), str(out)])


def clip_segment(clip: Path, out: Path):
    vf = (f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
          f"fps={FPS},format=yuv420p")
    run(["ffmpeg", "-v", "error", "-y", "-i", str(clip), "-an", "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", str(out)])


def main() -> int:
    data = json.loads(CARDS.read_text())
    per = int(data.get("seconds_per_card", 16))
    times = json.loads(TIMES.read_text()) if TIMES.exists() else []
    by_card = {int(t["card"]): t for t in times if t.get("clip")}
    WORK.mkdir(parents=True, exist_ok=True)
    segs, changed = [], []
    for i, c in enumerate(data["cards"], 1):
        t = by_card.get(i)
        title, old = title_with_clock(c["title"], t.get("client_clock") if t else None)
        if old:
            changed.append(f"card {i}: Minute {old} -> {t['client_clock']}")
        png = WORK / f"card_{i:02d}.png"
        death_card(title, c).save(png)
        seg = WORK / f"seg_{i:02d}a.mp4"
        still_segment(png, per, seg)
        segs.append(seg)
        if t:
            clip = ROOT / t["clip"]
            if clip.exists():
                seg = WORK / f"seg_{i:02d}b.mp4"
                clip_segment(clip, seg)
                segs.append(seg)
    for name, fill in (("patterns", (60, 40, 90)), ("closing", (70, 50, 40))):
        png = WORK / f"{name}.png"
        list_card(data.get(name) or [], fill).save(png)
        seg = WORK / f"seg_{name}.mp4"
        still_segment(png, per, seg)
        segs.append(seg)
    lst = WORK / "list.txt"
    lst.write_text("".join(f"file '{s.resolve()}'\n" for s in segs))
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
         "-movflags", "+faststart", str(OUT)])
    dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(OUT)],
                         capture_output=True, text=True).stdout.strip()
    print(f"built {OUT} : {len(segs)} segments, {len(by_card)} clips, {float(dur):.0f} s")
    for ln in changed:
        print("title clock", ln)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
