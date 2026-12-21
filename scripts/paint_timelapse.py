"""P1: make a time-lapse film from the Paint window captures at 5 a second.

    .venv\\Scripts\\python.exe scripts\\paint_timelapse.py --dir runs\\paint\\skyline_1 --speed 8 ^
        --real-time 38.4 --strokes 412 --model deepseek-v4p1-flash-1214-ultrafast [--out ...\\timelapse.webp]

Writes an animated WebP with Pillow (licence recorded in docs/THIRD_PARTY.md; ffmpeg is not installed).
The label is drawn into every frame: `time-lapse <speed>x - drawn by Mirx in <real time> - <n> strokes -
<served model>`. There is no option that leaves the label out.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

FPS = 5.0
WIDTH = 480


def label_text(speed: float, real_time: float, strokes: int, model: str) -> str:
    sp = f"{speed:g}x"
    return f"time-lapse {sp} - drawn by Mirx in {real_time:.1f} s - {int(strokes)} strokes - {model}"


def build_film(frames: list[Path], out: Path, speed: float, real_time: float, strokes: int,
               model: str, width: int = WIDTH) -> dict:
    """Animated WebP from JPEG frames, the label drawn into every frame. Returns stats."""
    if not frames:
        raise ValueError("no frames")
    from PIL import Image, ImageDraw, ImageFont
    text = label_text(speed, real_time, strokes, model)
    def _font(size):
        try:
            return ImageFont.truetype("segoeui.ttf", size)
        except Exception:  # noqa: BLE001 - Pillow's built-in font always exists
            return ImageFont.load_default()

    probe = Image.new("RGB", (10, 10))
    size = 14
    while size > 8:                       # shrink the label until the whole line fits the frame width
        font = _font(size)
        tw = ImageDraw.Draw(probe).textbbox((0, 0), text, font=font)[2]
        if tw <= width - 16:
            break
        size -= 1
    images = []
    for p in frames:
        img = Image.open(p).convert("RGB")
        if img.width > width:
            img = img.resize((width, int(img.height * width / img.width)))
        d = ImageDraw.Draw(img)
        box = d.textbbox((0, 0), text, font=font)
        tw, th = box[2] - box[0], box[3] - box[1]
        d.rectangle((0, img.height - th - 12, tw + 16, img.height), fill=(15, 23, 42))
        d.text((8, img.height - th - 6), text, fill=(226, 232, 240), font=font)
        images.append(img)
    out.parent.mkdir(parents=True, exist_ok=True)
    duration = max(10, int(round(1000.0 / (FPS * max(0.1, speed)))))
    images[0].save(out, format="WEBP", save_all=True, append_images=images[1:], duration=duration, loop=0,
                   quality=60, method=4)
    return {"frames": len(images), "duration_ms": duration, "bytes": out.stat().st_size, "label": text}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--speed", type=float, default=8.0)
    ap.add_argument("--real-time", type=float, required=True)
    ap.add_argument("--strokes", type=int, required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()
    d = Path(args.dir)
    frames = sorted((d / "frames").glob("frame_*.jpg"))
    if not frames:
        print(f"no frames in {d / 'frames'}")
        return 1
    out = Path(args.out) if args.out else d / "timelapse.webp"
    stats = build_film(frames, out, args.speed, args.real_time, args.strokes, args.model)
    print(f"wrote {out}: {stats['frames']} frames, {stats['duration_ms']} ms each, {stats['bytes']} bytes; label: {stats['label']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
