"""M-45: short video of the best run we have full frames for (runs/subway/best_run.mp4, not committed).

Frames: runs/subway/deaths/<run>_death_NN.png at their real timing (runs/subway/deaths/<run>_times.json,
ms before the Continue? read). The action and its reason from the trace are printed in a bottom bar
when they were sent. Encodes with imageio-ffmpeg (pip package inside .venv).

Run: .venv/bin/python scripts/mac/subway_best_video.py <run_id> [out.mp4]
"""
from __future__ import annotations

import glob
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
DEATHS = ROOT / "runs" / "subway" / "deaths"


def event_time_ms(r_ms: float, res_ms: float, frame_ms: float) -> float:
    """Put an event on the frame clock. `r_ms` is the event's blackbox ms (since the trace started),
    `res_ms` the trace's result ms, and `frame_ms` the frame-clock time that the result corresponds
    to: the last frame's time for full footage (frames are ms since the run start), +300 ms for the
    death window (frames are ms relative to the Continue? read, the result lands ~300 ms later)."""
    return (r_ms - res_ms) + frame_ms


def main() -> int:
    from PIL import Image, ImageDraw
    import imageio_ffmpeg

    rid = sys.argv[1] if len(sys.argv) > 1 else "40fd91e4ed"
    out = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "runs" / "subway" / "best_run.mp4"
    full = ROOT / "runs" / "subway" / "full" / rid
    if full.is_dir():
        # M-46 footage: all frames of a run over 15 s, times in seconds since the run start
        times_s = {int(i): float(t) for i, t in json.loads((full / "times.json").read_text())}
        files = sorted(full.glob("*.jpg"))
        frames = [(times_s[i] * 1000.0, Image.open(f).convert("RGB")) for i, f in enumerate(files)]
    else:
        files = sorted(DEATHS.glob(f"{rid}_death_*.png"))
        times = {int(i): float(ms) for i, ms in json.loads((DEATHS / f"{rid}_times.json").read_text())}
        frames = [(times[i], Image.open(f).convert("RGB")) for i, f in enumerate(files)]
    # trace: gates and acts (blackbox ms) -> ms relative to the end
    tf = glob.glob(str(ROOT / "runs" / "blackbox" / "*" / f"*_{rid}" / "trace.jsonl"))
    events = []
    if tf:
        rows = [json.loads(l) for l in open(tf[0]) if l.strip()]
        res = [r for r in rows if r.get("kind") == "result"]
        res_ms = res[-1].get("ms", 0) if res else 0
        # full footage: frames are ms since the run start, so the result maps to the last frame;
        # death window: frames are ms relative to the Continue? read, the result lands ~300 ms later
        frame_ms = frames[-1][0] if full.is_dir() else 300.0
        for r in rows:
            if r.get("kind") == "gate" and str(r.get("action", "")).startswith("decide"):
                events.append((event_time_ms(r.get("ms", 0), res_ms, frame_ms),
                               f"{r.get('action','').replace('decide ', '').upper()}: {r.get('rule','')[:70]}"))
            elif r.get("kind") == "act" and r.get("what") == "swipe":
                events.append((event_time_ms(r.get("ms", 0), res_ms, frame_ms),
                               f"swipe {r.get('where', ['?'])[0]} landed={r.get('landed')} tries={r.get('tries')}"))
    events.sort()
    w0, h = frames[0][1].size
    w = w0 + (w0 % 2)                    # libx264 needs even dimensions
    bar = 56
    fps = 28.0
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h + bar}",
           "-r", str(fps), "-i", "-", "-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "23", str(out)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t_first, t_last = frames[0][0], frames[-1][0]
    n_frames = int((t_last - t_first) / 1000.0 * fps) + 1
    fi = 0
    for k in range(n_frames):
        t = t_first + k * 1000.0 / fps
        while fi + 1 < len(frames) and frames[fi + 1][0] <= t:
            fi += 1
        im = frames[fi][1].copy()
        canvas = Image.new("RGB", (w, h + bar), (0, 0, 0))  # 426 x 992
        canvas.paste(im, (0, 0))
        d = ImageDraw.Draw(canvas)
        d.text((6, 4), f"run {rid}  t={t:+.0f} ms", fill=(255, 255, 0))
        last = None
        for et, txt in events:
            if et <= t and et > t - 1200:
                last = (et, txt)
        d.text((6, h + 6), (f"{last[1]}  ({last[0]:+.0f} ms)" if last else "-"), fill=(255, 255, 255))
        proc.stdin.write(canvas.tobytes())
    proc.stdin.close()
    proc.wait()
    print("video:", out, f"{n_frames} frames, {n_frames / fps:.1f} s, {out.stat().st_size} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
