#!/usr/bin/env python3
"""Find Morphling's deaths in a recorded Dota 2 replay take, from the top bar.

In the top bar a living hero's portrait is in colour, with a health and a mana bar under
it. A dead hero's portrait is grey, with the respawn seconds under it. This script samples
the take a few times a second, measures the colour of ONE portrait and lists every stretch
where it is grey. It reads no digits, and it does not depend on the camera or on which
hero the HUD shows.

It also finds WHICH portrait is his: it compares the ten portraits with Morphling's
top-bar icon (morphling_topbar.png, beside this file). His side and slot change from match
to match, and the match page lists players by lane role, not in top-bar order, so do not
count portraits by hand.

Measured on real replay frames (1600x900): grey portraits have chroma 0.00 to 0.04,
living ones 0.09 to 0.5; Morphling's is about 0.3.

Needs numpy, Pillow and the ffmpeg / ffprobe binaries. Nothing else.

    # one screenshot: which portraits are alive, and which one is Morphling
    python scripts/linux/deaths_from_take.py --probe shot.png

    # his deaths in a take (works on a .mkv that is still being written)
    python scripts/linux/deaths_from_take.py take_8536.mkv --name 8536 --start-clock -0:30

    # the same, plus a clip per death and a proof sheet per death (..._1.jpg, ..._2.jpg)
    python scripts/linux/deaths_from_take.py take_8536.mkv --name 8536 --start-clock -0:30 \
        --cut --sheet docs/fleet/status/spark/figures/clip_frames_8536.jpg
"""
from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# Geometry of the Dota 2 top bar in a 1600x900 frame (measured). Everything is scaled
# by the frame size, so a take of another size works too.
BASE_W, BASE_H = 1600, 900
PORTRAIT_W = 52
RADIANT_X0 = (455, 507, 559, 611, 663)
DIRE_X0 = (887, 939, 991, 1043, 1095)
SLOTS = [("radiant", i + 1, x) for i, x in enumerate(RADIANT_X0)] + \
        [("dire", i + 1, x) for i, x in enumerate(DIRE_X0)]
# The part of a portrait whose colour is measured: the middle, away from the small icons
# that sit in its lower corners and from the neighbours' edges.
BOX_DX = (16, 36)
BOX_Y = (6, 21)
STRIP_H = 52  # rows of the frame that are decoded for the series

# Morphling's top-bar icon: rows 3..25 of his 52 px portrait, cut from a real frame.
ICON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "morphling_topbar.png")
ICON_Y = (3, 25)
ICON_USE = (12, 40, 0, 16)  # x0, x1, y0, y1 inside the icon that are compared (no corner icons)
ICON_MIN_SCORE = 0.55
ICON_MIN_MARGIN = 0.10

# Crops for the proof sheet (x0, y0, x1, y1 in 1600x900).
CROP_CLOCK = (750, 8, 850, 42)
CROP_KDA = (0, 48, 210, 90)
CROP_NAME = (430, 765, 600, 785)
CROP_HP = (690, 846, 890, 892)


def chroma_of(box: np.ndarray) -> float:
    """Mean colourfulness of an RGB patch, 0 (pure grey) to 1."""
    b = box.astype(np.int16)
    return float((b.max(axis=2) - b.min(axis=2)).mean() / 255.0)


def slot_x0(side: str, slot: int) -> int:
    xs = RADIANT_X0 if side == "radiant" else DIRE_X0
    if not 1 <= slot <= 5:
        raise SystemExit("--slot is 1 to 5")
    return xs[slot - 1]


def slot_name(x0: int) -> str:
    for side, n, x in SLOTS:
        if x == x0:
            return f"{side} slot {n}"
    return f"x0={x0}"


def box_for(x0: int, sx: float, sy: float) -> tuple[int, int, int, int]:
    return (
        int(round((x0 + BOX_DX[0]) * sx)),
        int(round(BOX_Y[0] * sy)),
        int(round((x0 + BOX_DX[1]) * sx)),
        int(round(BOX_Y[1] * sy)),
    )


def load_icon(path: str = ICON_PATH) -> np.ndarray | None:
    try:
        return np.asarray(Image.open(path).convert("RGB"), dtype=np.float32)
    except OSError:
        return None


def icon_score(strip: np.ndarray, x0: int, sx: float, sy: float, icon: np.ndarray) -> float:
    """How much the portrait at x0 looks like the icon: 1 is identical, 0 is unrelated."""
    ih, iw = icon.shape[:2]
    px0, px1 = int(round(x0 * sx)), int(round((x0 + PORTRAIT_W) * sx))
    py0, py1 = int(round(ICON_Y[0] * sy)), int(round(ICON_Y[1] * sy))
    patch = strip[py0:py1, px0:px1]
    if patch.shape[0] < 4 or patch.shape[1] < 8:
        return 0.0
    if patch.shape[:2] != (ih, iw):
        patch = np.asarray(Image.fromarray(patch).resize((iw, ih), Image.BILINEAR))
    ux0, ux1, uy0, uy1 = ICON_USE
    a = patch[uy0:uy1, ux0:ux1].astype(np.float32)
    b = icon[uy0:uy1, ux0:ux1]
    a = a - a.mean()
    b = b - b.mean()
    den = float(np.sqrt((a * a).sum() * (b * b).sum()))
    return float((a * b).sum() / den) if den > 0 else 0.0


def pick_slot(scores: np.ndarray, chroma: np.ndarray, threshold: float):
    """Choose his portrait from icon scores [n, 10] and chroma [n, 10].

    Only frames where a portrait is in colour count for that portrait. Returns
    (index or None, per-slot medians, reason).
    """
    med = np.zeros(len(SLOTS))
    for j in range(len(SLOTS)):
        ok = chroma[:, j] >= threshold
        med[j] = float(np.median(scores[ok, j])) if ok.sum() >= 3 else 0.0
    order = np.argsort(med)[::-1]
    best, second = int(order[0]), int(order[1])
    if med[best] < ICON_MIN_SCORE:
        return None, med, f"no portrait looks like the icon (best {med[best]:.2f})"
    if med[best] - med[second] < ICON_MIN_MARGIN:
        return None, med, (f"two portraits look alike ({med[best]:.2f} and {med[second]:.2f})")
    return best, med, "ok"


def death_stretches(dead: list[bool], fps: float, min_dead_s: float = 3.0) -> list[tuple[int, int]]:
    """(first, last) sample index of every stretch that stays dead for min_dead_s.

    A single living sample inside a dead stretch (a flash on the portrait) is bridged.
    """
    d = list(dead)
    for i in range(1, len(d) - 1):
        if not d[i] and d[i - 1] and d[i + 1]:
            d[i] = True
    out: list[tuple[int, int]] = []
    start = None
    for i, v in enumerate(d + [False]):
        if v and start is None:
            start = i
        elif not v and start is not None:
            if (i - start) / fps >= min_dead_s:
                out.append((start, i - 1))
            start = None
    return out


def parse_clock(text: str) -> int:
    """'4:15' -> 255, '-0:30' -> -30."""
    t = text.strip()
    neg = t.startswith("-")
    t = t.lstrip("+-")
    m, s = t.split(":")
    v = int(m) * 60 + int(s)
    return -v if neg else v


def fmt_clock(seconds: float) -> str:
    neg = seconds < 0
    s = int(round(abs(seconds)))
    return f"{'-' if neg else ''}{s // 60}:{s % 60:02d}"


def probe_size(path: str) -> tuple[int, int]:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=width,height", "-of", "csv=p=0:s=x", path],
        capture_output=True, text=True, check=True,
    ).stdout.strip().splitlines()[0]
    w, h = out.split("x")[:2]
    return int(w), int(h)


def series_from_take(path: str, fps: float, icon: np.ndarray | None):
    """Chroma [n, 10] and icon score [n, 10] of the ten portraits for every sampled frame."""
    w, h = probe_size(path)
    sx, sy = w / BASE_W, h / BASE_H
    strip_h = max(8, int(round(STRIP_H * sy)))
    boxes = [box_for(x0, sx, sy) for _, _, x0 in SLOTS]
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", f"fps={fps},crop={w}:{strip_h}:0:0",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    n = w * strip_h * 3
    chroma: list[list[float]] = []
    scores: list[list[float]] = []
    assert proc.stdout is not None
    i = 0
    while True:
        buf = proc.stdout.read(n)
        if len(buf) < n:
            break
        frame = np.frombuffer(buf, dtype=np.uint8).reshape(strip_h, w, 3)
        chroma.append([chroma_of(frame[b[1]:b[3], b[0]:b[2]]) for b in boxes])
        # the icon is compared on the first minute, then on every tenth sample
        if icon is not None and (i < 120 or i % 10 == 0):
            scores.append([icon_score(frame, x0, sx, sy, icon) for _, _, x0 in SLOTS])
        else:
            scores.append([np.nan] * len(SLOTS))
        i += 1
    proc.stdout.close()
    proc.wait()
    return np.array(chroma, dtype=np.float32).reshape(-1, len(SLOTS)), \
        np.array(scores, dtype=np.float32).reshape(-1, len(SLOTS)), (w, h)


def grab_frame(path: str, t: float) -> Image.Image | None:
    t = max(0.0, t)
    res = subprocess.run(
        ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", path, "-frames:v", "1",
         "-f", "image2pipe", "-vcodec", "png", "-"],
        capture_output=True,
    )
    if not res.stdout:
        return None
    return Image.open(io.BytesIO(res.stdout)).convert("RGB")


def _font(size: int):
    try:
        return ImageFont.load_default(size=size)
    except TypeError:  # older Pillow
        return ImageFont.load_default()


def _crop_scaled(im: Image.Image, box, factor: float) -> Image.Image:
    sx, sy = im.width / BASE_W, im.height / BASE_H
    b = (int(box[0] * sx), int(box[1] * sy), int(box[2] * sx), int(box[3] * sy))
    size = (int((box[2] - box[0]) * factor), int((box[3] - box[1]) * factor))
    return im.crop(b).resize(size, Image.LANCZOS)


def proof_row(im: Image.Image, label: str, x0: int) -> Image.Image:
    """One row of the proof sheet: the frame, and the parts a checker has to read, enlarged."""
    row = Image.new("RGB", (1810, 430), (18, 18, 20))
    d = ImageDraw.Draw(row)
    d.text((6, 3), label, fill=(255, 235, 140), font=_font(16))
    row.paste(im.resize((640, 360), Image.LANCZOS), (0, 26))
    small = _font(12)
    grey = (170, 170, 170)
    row.paste(_crop_scaled(im, CROP_CLOCK, 5), (650, 26))
    d.text((652, 198), "clock x5", fill=grey, font=small)
    top = (max(0, x0 - 60), 0, min(BASE_W, x0 + PORTRAIT_W + 60), 50)
    row.paste(_crop_scaled(im, top, 3), (1160, 26))
    d.text((1162, 178), "top bar x3, his portrait in the middle (grey with a number = dead)", fill=grey, font=small)
    row.paste(_crop_scaled(im, CROP_KDA, 3), (650, 214))
    d.text((652, 342), "K / D / A x3", fill=grey, font=small)
    row.paste(_crop_scaled(im, CROP_NAME, 3), (1290, 214))
    d.text((1292, 276), "hero name x3", fill=grey, font=small)
    row.paste(_crop_scaled(im, CROP_HP, 2.5), (1290, 296))
    d.text((1292, 413), "hp / mana x2.5 (0 hp or a respawn number = dead)", fill=grey, font=small)
    return row


MAX_SIDE = 2000  # a picture larger than this can break the session that opens it


def write_sheet(rows: list[Image.Image], path: str) -> None:
    if not rows:
        return
    sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)), (0, 0, 0))
    y = 0
    for r in rows:
        sheet.paste(r, (0, y))
        y += r.height
    if max(sheet.size) > MAX_SIDE:
        f = MAX_SIDE / max(sheet.size)
        sheet = sheet.resize((int(sheet.width * f), int(sheet.height * f)), Image.LANCZOS)
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    sheet.save(path, quality=85)


def sheet_path(base: str, k: int) -> str:
    stem, ext = os.path.splitext(base)
    return f"{stem}_{k}{ext or '.jpg'}"


def cut_clip(path: str, start: float, dur: float, out: str) -> bool:
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    res = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", path, "-t", f"{dur:.3f}",
         "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", out],
        capture_output=True, text=True,
    )
    return res.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0


def probe_image(path: str, threshold: float, icon: np.ndarray | None) -> int:
    im = np.asarray(Image.open(path).convert("RGB"))
    h, w = im.shape[:2]
    sx, sy = w / BASE_W, h / BASE_H
    print(f"{path}: {w}x{h}")
    best = (None, -1.0)
    lines = []
    for side, n, x0 in SLOTS:
        bx0, by0, bx1, by1 = box_for(x0, sx, sy)
        c = chroma_of(im[by0:by1, bx0:bx1])
        s = icon_score(im, x0, sx, sy, icon) if icon is not None else float("nan")
        if c >= threshold and s > best[1]:
            best = ((side, n), s)
        lines.append((side, n, c, s))
    for side, n, c, s in lines:
        mark = ""
        if best[0] == (side, n) and best[1] >= ICON_MIN_SCORE:
            mark = "   <- looks like Morphling"
        print(f"  {side:8s} slot {n}: chroma {c:.2f} {'DEAD ' if c < threshold else 'ALIVE'}  icon {s:5.2f}{mark}")
    if best[1] < ICON_MIN_SCORE:
        print("  no living portrait looks like Morphling in this picture "
              "(he may be dead in it, or this is not a replay frame)")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("take", nargs="?", help="the recorded take (.mkv or .mp4)")
    ap.add_argument("--probe", metavar="IMAGE", help="one screenshot: ALIVE / DEAD for the ten portraits, and which is Morphling")
    ap.add_argument("--side", choices=("radiant", "dire"), help="his side (default: found from the icon)")
    ap.add_argument("--slot", type=int, help="1 to 5, left to right on his side (default: found from the icon)")
    ap.add_argument("--x0", type=int, help="left edge of his portrait in a 1600-wide frame (instead of --side/--slot)")
    ap.add_argument("--icon", default=ICON_PATH, help="top-bar icon of the hero to look for")
    ap.add_argument("--all", action="store_true", help="also list the grey stretches of all ten portraits")
    ap.add_argument("--fps", type=float, default=2.0, help="samples per second (default 2)")
    ap.add_argument("--threshold", type=float, default=0.06, help="portrait chroma under this is grey = dead")
    ap.add_argument("--min-dead", type=float, default=3.0, help="a death is a grey stretch of at least this many seconds")
    ap.add_argument("--name", default="take", help="label for files, e.g. the last four digits of the match")
    ap.add_argument("--start-clock", help="game clock on the take's first frame, e.g. -0:30 or 13:02")
    ap.add_argument("--out", default="runs/dota/review", help="folder for clips/ and the json")
    ap.add_argument("--cut", action="store_true", help="write a clip per death: --before s before to --after s after")
    ap.add_argument("--before", type=float, default=60.0)
    ap.add_argument("--after", type=float, default=12.0)
    ap.add_argument("--sheet", help="proof sheets, one per death (three rows, under 2000 px): "
                                    "NAME.jpg gives NAME_1.jpg, NAME_2.jpg, ...")
    a = ap.parse_args(argv)

    icon = load_icon(a.icon)
    if a.probe:
        return probe_image(a.probe, a.threshold, icon)
    if not a.take:
        ap.error("give a take, or --probe IMAGE")
    if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
        print("ffmpeg and ffprobe are needed to read a take (install ffmpeg: sudo apt install ffmpeg); "
              "only --probe IMAGE works without them.", file=sys.stderr)
        return 2

    chroma, scores, (w, h) = series_from_take(a.take, a.fps, icon)
    if len(chroma) == 0:
        print("no frames could be read from the take", file=sys.stderr)
        return 2
    length_s = len(chroma) / a.fps
    print(f"take {a.take}: {w}x{h}, {fmt_clock(length_s)} read")

    warnings: list[str] = []
    how = "given"
    if a.x0 is not None:
        x0 = a.x0
    elif a.side and a.slot:
        x0 = slot_x0(a.side, a.slot)
    else:
        how = "found from the icon"
        if icon is None:
            print(f"the icon file {a.icon} is missing: give --side and --slot", file=sys.stderr)
            return 2
        have = ~np.isnan(scores[:, 0])
        idx, med, reason = pick_slot(scores[have], chroma[have], a.threshold)
        print("icon match per portrait: " + "  ".join(
            f"{s[0][0].upper()}{s[1]} {m:.2f}" for s, m in zip(SLOTS, med)))
        if idx is None:
            print(f"cannot tell which portrait is his: {reason}. Click his portrait in the client "
                  "(Directed Camera) until the HUD name reads MORPHLING, then give --side and --slot.",
                  file=sys.stderr)
            return 3
        x0 = SLOTS[idx][2]
    j = [s[2] for s in SLOTS].index(x0) if x0 in [s[2] for s in SLOTS] else None
    if j is None:  # a custom x0: measure that column again
        print("custom --x0 is not one of the ten slots; use --side/--slot", file=sys.stderr)
        return 2
    series = chroma[:, j]
    print(f"his portrait: {slot_name(x0)} ({how})")

    dead = [bool(c < a.threshold) for c in series]
    stretches = death_stretches(dead, a.fps, a.min_dead)
    alive_level = float(np.percentile(series, 90))
    start_clock = parse_clock(a.start_clock) if a.start_clock else None
    print(f"portrait chroma: living level {alive_level:.2f}, lowest {float(series.min()):.2f}, threshold {a.threshold:.2f}")
    if alive_level < 3 * a.threshold:
        warnings.append("the portrait is grey almost all the time: wrong slot, or not the Dota window. "
                        "Run --probe on a frame of the take.")
    if dead[0]:
        warnings.append("the take starts with the portrait grey: start the take earlier.")
    for msg in warnings:
        print("WARNING: " + msg)

    if a.all:
        for k, (side, n, _) in enumerate(SLOTS):
            st = death_stretches([bool(c < a.threshold) for c in chroma[:, k]], a.fps, a.min_dead)
            times = ", ".join(fmt_clock(i0 / a.fps) for i0, _ in st) or "none"
            print(f"  {side:8s} slot {n}: {len(st)} grey stretch(es) at file time {times}")

    deaths = []
    for k, (i0, i1) in enumerate(stretches, 1):
        t = i0 / a.fps
        entry = {
            "n": k,
            "file_time_s": round(t, 1),
            "file_time": fmt_clock(t),
            "grey_for_s": round((i1 - i0 + 1) / a.fps, 1),
            "still_grey_at_end": bool(i1 == len(series) - 1),
        }
        line = f"death {k}: file time {fmt_clock(t)} ({t:.1f} s), grey for {entry['grey_for_s']} s"
        if start_clock is not None:
            entry["expected_clock"] = fmt_clock(start_clock + t)
            line += f", expected game clock {entry['expected_clock']}"
        print(line)
        if a.cut:
            start = max(0.0, t - a.before)
            out = os.path.join(a.out, "clips", f"clip_{a.name}_{k}.mp4")
            ok = cut_clip(a.take, start, (t - start) + a.after, out)
            entry["clip"] = out if ok else None
            entry["clip_starts_at_s"] = round(start, 1)
            entry["death_at_s_in_clip"] = round(t - start, 1)
            print(f"  clip: {out if ok else 'FAILED'} (the death is {t - start:.0f} s into it)")
        if a.sheet:
            rows: list[Image.Image] = []
            for tag, dt in (("10 s before", -10.0), ("the death", 1.0), ("5 s after", 5.0)):
                im = grab_frame(a.take, t + dt)
                if im is None:
                    continue
                label = (f"{a.name}   death {k} of {len(stretches)}   file time {fmt_clock(t)}   "
                         f"[{tag}: frame at {fmt_clock(t + dt)}]")
                if start_clock is not None:
                    label += f"   clock should read about {fmt_clock(start_clock + t + dt)}"
                rows.append(proof_row(im, label, x0))
            if rows:
                sp = sheet_path(a.sheet, k)
                write_sheet(rows, sp)
                entry["sheet"] = sp
                print(f"  proof sheet: {sp} ({len(rows)} rows)")
        deaths.append(entry)

    if not stretches:
        print("no death found in this take")

    os.makedirs(a.out, exist_ok=True)
    summary = {
        "take": a.take, "size": [w, h], "read_s": round(length_s, 1), "fps": a.fps,
        "portrait": slot_name(x0), "portrait_how": how, "x0": x0, "threshold": a.threshold,
        "living_level": round(alive_level, 3), "start_clock": a.start_clock,
        "warnings": warnings, "deaths": deaths,
    }
    jpath = os.path.join(a.out, f"deaths_{a.name}.json")
    with open(jpath, "w") as f:
        json.dump(summary, f, indent=1)
    print(f"json: {jpath}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
