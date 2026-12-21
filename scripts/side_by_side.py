"""Two screen recordings side by side with a name over each and one running clock.

    python scripts/side_by_side.py mirx.mp4 skydive.mp4 --labels Mirx Skydive -o race.mp4
    ... --start 3.5 12.0      # seconds into each recording at which its run begins (both start at 0:00)
    ... --finish 251 0        # seconds (after its start) at which each one finished; 0 = not marked
    ... --height 720 --speed 4  # a 4x time-lapse; the clock still shows real seconds

Needs ffmpeg and ffprobe on PATH. The shorter recording holds its last frame until the longer one
ends. No sound is kept (the person speaks over it in the video).
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

FONTS = ["C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/arial.ttf", "/System/Library/Fonts/Helvetica.ttc",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"]


def find_font() -> str | None:
    for f in FONTS:
        if Path(f).exists():
            return f
    return None


def _esc(text: str) -> str:
    return str(text).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\u2019").replace("%", "\\%")


def _font_arg(font: str | None) -> str:
    return "" if not font else "fontfile='" + font.replace("\\", "/").replace(":", "\\:") + "':"


def duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", path],
                         capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def graph(labels, starts, lengths, finishes, height: int, speed: float, font: str | None) -> str:
    """The ffmpeg filter graph. lengths = seconds of each recording after its start."""
    total = max(lengths)
    fa = _font_arg(font)
    parts = []
    for i in (0, 1):
        pad = max(0.0, total - lengths[i])
        xpos = "24" if i == 0 else "w-tw-24"          # names at the outer edges; the clock sits in the middle
        chain = (f"[{i}:v]trim=start={starts[i]:.3f},setpts=PTS-STARTPTS,fps=30,scale=-2:{height},"
                 f"tpad=stop_mode=clone:stop_duration={pad:.3f},"
                 f"drawtext={fa}text='{_esc(labels[i])}':x={xpos}:y=18:fontsize={height // 18}:fontcolor=white:"
                 f"box=1:boxcolor=black@0.6:boxborderw=10")
        if finishes[i] > 0:
            m, s = divmod(int(round(finishes[i])), 60)
            chain += (f",drawtext={fa}text='{_esc(f'finished {m}:{s:02d}')}':x={xpos}:y={18 + height // 12}:"
                      f"fontsize={height // 22}:fontcolor=white:box=1:boxcolor=0x1b7f3b@0.85:boxborderw=8:"
                      f"enable='gte(t,{finishes[i]:.2f})'")
        parts.append(chain + f"[v{i}]")
    clock = (f"[v0][v1]hstack=inputs=2,drawtext={fa}text='%{{pts\\:gmtime\\:0\\:%M\\\\\\:%S}}':x=(w-tw)/2:y=14:"
             f"fontsize={height // 14}:fontcolor=white:box=1:boxcolor=black@0.7:boxborderw=10")
    if speed and abs(speed - 1.0) > 1e-6:
        clock += f",setpts=PTS/{speed:.4f}"
    parts.append(clock + "[v]")
    return ";".join(parts)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("left")
    ap.add_argument("right")
    ap.add_argument("--labels", nargs=2, default=["Mirx", "Skydive"])
    ap.add_argument("--start", nargs=2, type=float, default=[0.0, 0.0])
    ap.add_argument("--finish", nargs=2, type=float, default=[0.0, 0.0])
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("-o", "--out", default="side_by_side.mp4")
    a = ap.parse_args()
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        print("ffmpeg and ffprobe are needed on PATH", file=sys.stderr)
        return 2
    lengths = [max(0.1, duration(a.left) - a.start[0]), max(0.1, duration(a.right) - a.start[1])]
    fg = graph(a.labels, a.start, lengths, a.finish, a.height, a.speed, find_font())
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", a.left, "-i", a.right, "-filter_complex", fg, "-map", "[v]", "-an",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", a.out]
    r = subprocess.run(cmd)
    if r.returncode == 0:
        print(json.dumps({"out": a.out, "seconds": round(max(lengths) / max(a.speed, 1e-6), 1),
                          "left_s": round(lengths[0], 1), "right_s": round(lengths[1], 1)}))
    return r.returncode


if __name__ == "__main__":
    raise SystemExit(main())
