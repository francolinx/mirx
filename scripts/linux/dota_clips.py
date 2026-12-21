"""S-P9: cut each death window out of the desktop recording, caption it, and join a reel.

    .venv/bin/python scripts/linux/dota_clips.py <match>
    .venv/bin/python scripts/linux/dota_clips.py <match> --video <file> --started-at <time>
    .venv/bin/python scripts/linux/dota_clips.py <match> --no-burn

Reads runs/dota/<match>/:
  screen.json / screen.webm (or screen.mp4)   from match_record.py start/stop (or --video/--started-at)
  samples.jsonl                               game clock -> wall clock, one line a second (S-P3)
  deaths/<n>.json                             death windows and facts (S-P4 / live.py)
  deaths/reviews.json                         the review for each window (S-P5 / live.py)

Writes in the same folder:
  death_<n>.webm (or .mp4 with ffmpeg), death_<n>.vtt, title_<n>.png/.webm,
  deaths_reel.webm (or .mp4), clips.json (manifest: window, video seconds, clip length, burned).

The captions are the review text as WebVTT cues, burned into the picture with GStreamer's
subtitleoverlay when it can (it is installed here); the .vtt always sits beside the clip.
Encoders: ffmpeg when installed; otherwise GStreamer VP8/WebM (installed). No sudo, no network,
no input to any window: this only reads the recording and writes files under runs/dota/<match>/.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs" / "dota"
FPS = 10
WIDTH, HEIGHT = 1280, 720


# ---------------------------------------------------------------------------------------------
# time mapping
# ---------------------------------------------------------------------------------------------

def parse_time(value: str | float | int) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    try:
        return float(s)
    except ValueError:
        pass
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt.timestamp()


def load_samples(path: Path) -> list[tuple[float, float]]:
    """[(game_clock_s, wall_clock_s)] from samples.jsonl; tolerant of both key spellings."""
    out: list[tuple[float, float]] = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except Exception:  # noqa: BLE001
            continue
        gc = d.get("game_clock_s", d.get("clock"))
        wc = d.get("wall_clock_s", d.get("wall_offset"))
        if gc is None or wc is None:
            continue
        try:
            out.append((float(gc), float(wc)))
        except (TypeError, ValueError):
            continue
    out.sort()
    return out


def clock_to_wall(samples: list[tuple[float, float]], clock_s: float) -> float:
    """Map a game-clock second to wall-clock seconds (linear between samples)."""
    if not samples:
        raise ValueError("no samples.jsonl: cannot map game clock to wall clock")
    if clock_s <= samples[0][0]:
        slope = 1.0
        if len(samples) > 1 and samples[1][0] > samples[0][0]:
            slope = (samples[1][1] - samples[0][1]) / (samples[1][0] - samples[0][0])
        return samples[0][1] + (clock_s - samples[0][0]) * slope
    if clock_s >= samples[-1][0]:
        slope = 1.0
        if len(samples) > 1 and samples[-1][0] > samples[-2][0]:
            slope = (samples[-1][1] - samples[-2][1]) / (samples[-1][0] - samples[-2][0])
        return samples[-1][1] + (clock_s - samples[-1][0]) * slope
    lo, hi = 0, len(samples) - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if samples[mid][0] <= clock_s:
            lo = mid
        else:
            hi = mid
    (g0, w0), (g1, w1) = samples[lo], samples[hi]
    if g1 == g0:
        return w0
    return w0 + (clock_s - g0) * (w1 - w0) / (g1 - g0)


# ---------------------------------------------------------------------------------------------
# captions
# ---------------------------------------------------------------------------------------------

def _vtt_time(seconds: float) -> str:
    seconds = max(0.0, float(seconds))
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}.{ms:03d}"


def clock(sec: float) -> str:
    s = int(round(float(sec)))
    return f"{s // 60}:{s % 60:02d}"


# S-P10 preparation only (NOT built into any input path): Dota 2 replays tick 30 times a second.
# Driving a downloaded replay to the minute before a death would mean typing `demo_gototick <tick>`
# in the game's console, i.e. sending keys to Dota while a replay plays. That is the operator's decision.
REPLAY_TICKS_PER_SECOND = 30


def tick_for_second(seconds: float, tick_rate: int = REPLAY_TICKS_PER_SECOND) -> int:
    return int(round(max(0.0, float(seconds)) * tick_rate))


def replay_tick_before_death(death_s: float, lead_s: float = 60.0,
                             tick_rate: int = REPLAY_TICKS_PER_SECOND) -> int:
    return tick_for_second(max(0.0, float(death_s) - lead_s), tick_rate)


def caption_cues(start_s: float, end_s: float, review: dict | None, death_t: float,
                 zone: str | None) -> list[tuple[float, float, str]]:
    """Cues in the source video's timeline (absolute seconds) so subtitleoverlay stays in sync."""
    dur = max(0.5, end_s - start_s)
    if not isinstance(review, dict):
        text = f"Death at {clock(death_t)}" + (f" - {zone}" if zone else "") + "\nno review this time"
        return [(start_s, end_s, text)]
    what = str(review.get("what_happened") or "").strip()
    moment = str(review.get("moment") or "").strip()
    choices = [str(c).strip() for c in (review.get("other_choices") or []) if str(c).strip()]
    habit = str(review.get("habit") or "").strip()
    cues: list[tuple[float, float, str]] = []
    t = start_s
    parts = []
    if what:
        parts.append((0.42, "What happened\n" + what))
    if moment:
        parts.append((0.14, "The moment\n" + moment))
    if choices:
        parts.append((0.28, "Other choices\n" + "\n".join(f"{i + 1}. {c}" for i, c in enumerate(choices[:3]))))
    if habit:
        parts.append((0.16, "Habit\n" + habit))
    if not parts:
        parts = [(1.0, "no review this time")]
    total = sum(f for f, _ in parts)
    for frac, text in parts:
        seg = dur * frac / total
        cues.append((t, min(end_s, t + seg), text))
        t += seg
    cues[-1] = (cues[-1][0], end_s, cues[-1][2])
    return cues


def write_vtt(path: Path, cues: list[tuple[float, float, str]]) -> None:
    lines = ["WEBVTT", ""]
    for i, (a, b, text) in enumerate(cues, 1):
        lines.append(str(i))
        lines.append(f"{_vtt_time(a)} --> {_vtt_time(b)}")
        lines.extend(text.splitlines())
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def title_png(path: Path, title: str, subtitle: str) -> None:
    from PIL import Image, ImageDraw, ImageFont
    img = Image.new("RGB", (WIDTH, HEIGHT), (14, 18, 24))
    d = ImageDraw.Draw(img)
    font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
    small_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    try:
        font = ImageFont.truetype(font_path, 46)
        small = ImageFont.truetype(small_path, 28)
    except Exception:  # noqa: BLE001
        font = small = ImageFont.load_default()
    # wrap the title into at most two lines
    words = title.split()
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = (cur + " " + w).strip()
        if d.textlength(trial, font=font) <= WIDTH - 120 or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    y = 260 if len(lines) == 1 else 220
    for line in lines:
        w = d.textlength(line, font=font)
        d.text(((WIDTH - w) / 2, y), line, fill=(240, 244, 250), font=font)
        y += 64
    if subtitle:
        w = d.textlength(subtitle, font=small)
        d.text(((WIDTH - w) / 2, y + 30), subtitle, fill=(120, 200, 220), font=small)
    img.save(path)


# ---------------------------------------------------------------------------------------------
# GStreamer helpers
# ---------------------------------------------------------------------------------------------

def _gst():
    import gi
    gi.require_version("Gst", "1.0")
    gi.require_version("GstApp", "1.0")
    from gi.repository import Gst, GstApp, GLib  # noqa: F401
    Gst.init(None)
    return Gst, GstApp, GLib


def _gst_available() -> bool:
    try:
        Gst, _, _ = _gst()
        for name in ("decodebin", "vp8enc", "webmmux", "filesink"):
            if Gst.ElementFactory.find(name) is None:
                return False
        return True
    except Exception:  # noqa: BLE001
        return False


def video_duration(path: Path) -> float | None:
    try:
        import gi
        gi.require_version("Gst", "1.0")
        gi.require_version("GstPbutils", "1.0")
        from gi.repository import Gst, GstPbutils
        Gst.init(None)
        d = GstPbutils.Discoverer.new(5 * Gst.SECOND)
        info = d.discover_uri(path.resolve().as_uri())
        dur = info.get_duration()
        return dur / Gst.SECOND if dur and dur > 0 else None
    except Exception:  # noqa: BLE001
        return None


def gst_cut(src: Path, out: Path, start_s: float, end_s: float, vtt: Path | None = None,
            timeout_s: int = 180) -> tuple[bool, bool, str | None]:
    """Cut [start_s, end_s) out of src into out (VP8/WebM). Optionally burn the .vtt captions.

    Returns (ok, burned, error). Frames are dropped before the encoder (a probe on vp8enc's sink
    pad) and EOS is sent into that pad at end_s; nothing is seeked, so it works on any container
    decodebin can read. If the caption pipeline fails it retries without captions.
    """
    Gst, _, GLib = _gst()
    start_ns, end_ns = int(start_s * Gst.SECOND), int(end_s * Gst.SECOND)

    def run(with_vtt: bool) -> tuple[bool, str | None]:
        if with_vtt and vtt is not None:
            desc = (
                f'filesrc location="{src}" ! decodebin ! videoconvert ! ov.video_sink '
                f'filesrc location="{vtt}" ! subparse ! ov.subtitle_sink '
                f'subtitleoverlay name=ov ! videoconvert ! videoscale ! videorate ! videoconvert ! '
                f'video/x-raw,format=I420,width={WIDTH},height={HEIGHT},framerate={FPS}/1 ! '
                f'vp8enc name=enc deadline=1 ! webmmux ! filesink name=sink location="{out}"'
            )
        else:
            desc = (
                f'filesrc location="{src}" ! decodebin ! videoconvert ! videoscale ! videorate ! videoconvert ! '
                f'video/x-raw,format=I420,width={WIDTH},height={HEIGHT},framerate={FPS}/1 ! '
                f'vp8enc name=enc deadline=1 ! webmmux ! filesink name=sink location="{out}"'
            )
        pipeline = Gst.parse_launch(desc)
        enc = pipeline.get_by_name("enc")
        loop = GLib.MainLoop()
        st = {"eos": False, "eosing": False, "err": None, "kept": 0}

        bus = pipeline.get_bus()
        bus.add_signal_watch()

        def on_msg(_bus, msg):
            if msg.type == Gst.MessageType.EOS:
                st["eos"] = True
                loop.quit()
            elif msg.type == Gst.MessageType.ERROR:
                st["err"] = msg.parse_error()[0].message
                loop.quit()
            return True

        bus.connect("message", on_msg)

        def do_eos():
            if not st["eosing"]:
                st["eosing"] = True
                enc.get_static_pad("sink").send_event(Gst.Event.new_eos())
            return False

        def probe(_pad, info):
            buf = info.get_buffer()
            if buf is not None and buf.pts != Gst.CLOCK_TIME_NONE:
                if buf.pts < start_ns:
                    return Gst.PadProbeReturn.DROP
                if buf.pts >= end_ns:
                    if not st["eosing"]:
                        GLib.idle_add(do_eos)
                    return Gst.PadProbeReturn.DROP
                st["kept"] += 1
            return Gst.PadProbeReturn.OK

        enc.get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, probe)
        pipeline.set_state(Gst.State.PLAYING)
        GLib.timeout_add_seconds(timeout_s, lambda: (loop.quit(), False)[1])
        loop.run()
        pipeline.set_state(Gst.State.NULL)
        if st["err"]:
            return False, st["err"]
        if not st["kept"]:
            return False, "no frames in the requested range"
        return True, None

    if vtt is not None:
        ok, err = run(True)
        if ok:
            return True, True, None
        burn_err = err
        ok2, err2 = run(False)
        if ok2:
            return True, False, f"captions not burned ({burn_err})"
        return False, False, err2
    ok, err = run(False)
    return ok, False, err


def gst_title_clip(png: Path, out: Path, duration_s: float = 2.0) -> bool:
    Gst, _, GLib = _gst()
    desc = (
        f'multifilesrc location="{png}" caps=image/png,framerate=1/1 ! pngdec ! imagefreeze ! '
        f'videoconvert ! videoscale ! videorate ! videoconvert ! '
        f'video/x-raw,format=I420,width={WIDTH},height={HEIGHT},framerate={FPS}/1 ! '
        f'vp8enc name=enc deadline=1 ! webmmux ! filesink name=sink location="{out}"'
    )
    pipeline = Gst.parse_launch(desc)
    enc = pipeline.get_by_name("enc")
    loop = GLib.MainLoop()
    st = {"eos": False, "eosing": False, "err": None, "n": 0}
    bus = pipeline.get_bus()
    bus.add_signal_watch()

    def on_msg(_bus, msg):
        if msg.type == Gst.MessageType.EOS:
            st["eos"] = True
            loop.quit()
        elif msg.type == Gst.MessageType.ERROR:
            st["err"] = msg.parse_error()[0].message
            loop.quit()
        return True

    bus.connect("message", on_msg)
    end_ns = int(duration_s * Gst.SECOND)

    def do_eos():
        if not st["eosing"]:
            st["eosing"] = True
            enc.get_static_pad("sink").send_event(Gst.Event.new_eos())
        return False

    def probe(_pad, info):
        buf = info.get_buffer()
        if buf is not None and buf.pts != Gst.CLOCK_TIME_NONE:
            if buf.pts >= end_ns:
                if not st["eosing"]:
                    GLib.idle_add(do_eos)
                return Gst.PadProbeReturn.DROP
            st["n"] += 1
        return Gst.PadProbeReturn.OK

    enc.get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, probe)
    pipeline.set_state(Gst.State.PLAYING)
    GLib.timeout_add_seconds(15, lambda: (loop.quit(), False)[1])
    loop.run()
    pipeline.set_state(Gst.State.NULL)
    return not st["err"] and st["n"] > 0


def gst_concat(inputs: list[Path], out: Path, timeout_s: int = 600) -> tuple[bool, str | None]:
    """Join VP8/WebM clips (all 1280x720 10 fps) into one WebM with appsrc (GstApp)."""
    Gst, _, GLib = _gst()
    p_out = Gst.parse_launch(
        f'appsrc name=src format=time caps=video/x-raw,format=I420,width={WIDTH},height={HEIGHT},'
        f'framerate={FPS}/1 ! videoconvert ! vp8enc deadline=1 ! webmmux ! filesink name=sink '
        f'location="{out}"'
    )
    appsrc = p_out.get_by_name("src")
    bus_out = p_out.get_bus()
    bus_out.add_signal_watch()
    p_out.set_state(Gst.State.PLAYING)
    idx = 0
    err: str | None = None
    for f in inputs:
        p_in = Gst.parse_launch(
            f'filesrc location="{f}" ! decodebin ! videoconvert ! videoscale ! videorate ! videoconvert ! '
            f'video/x-raw,format=I420,width={WIDTH},height={HEIGHT},framerate={FPS}/1 ! '
            f'appsink name=app sync=false max-buffers=4'
        )
        app = p_in.get_by_name("app")
        bus_in = p_in.get_bus()
        p_in.set_state(Gst.State.PLAYING)
        while True:
            sample = app.try_pull_sample(Gst.SECOND)
            if sample is None:
                msg = bus_in.pop_filtered(Gst.MessageType.ERROR | Gst.MessageType.EOS)
                if msg is not None:
                    if msg.type == Gst.MessageType.ERROR:
                        err = msg.parse_error()[0].message
                    break
                if p_in.get_state(0)[0] == Gst.StateChangeReturn.FAILURE:
                    err = f"could not decode {f.name}"
                    break
                continue
            buf = sample.get_buffer()
            data = buf.extract_dup(0, buf.get_size())
            nb = Gst.Buffer.new_wrapped(data)
            nb.pts = idx * (Gst.SECOND // FPS)
            nb.duration = Gst.SECOND // FPS
            appsrc.emit("push-buffer", nb)
            idx += 1
        p_in.set_state(Gst.State.NULL)
        if err:
            break
    if err:
        p_out.set_state(Gst.State.NULL)
        return False, err
    appsrc.emit("end-of-stream")
    loop = GLib.MainLoop()
    st = {"eos": False, "err": None}

    def on_msg(_bus, msg):
        if msg.type == Gst.MessageType.EOS:
            st["eos"] = True
            loop.quit()
        elif msg.type == Gst.MessageType.ERROR:
            st["err"] = msg.parse_error()[0].message
            loop.quit()
        return True

    bus_out.connect("message", on_msg)
    GLib.timeout_add_seconds(timeout_s, lambda: (loop.quit(), False)[1])
    loop.run()
    p_out.set_state(Gst.State.NULL)
    if st["err"]:
        return False, st["err"]
    return st["eos"] and idx > 0, None if st["eos"] else "reel did not finish"


# ---------------------------------------------------------------------------------------------
# ffmpeg helpers (used when ffmpeg is installed; not on this Spark)
# ---------------------------------------------------------------------------------------------

def ffmpeg_cut(src: Path, out: Path, start_s: float, end_s: float, vtt: Path | None) -> tuple[bool, bool, str | None]:
    dur = max(0.0, end_s - start_s)
    base = ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start_s:.3f}", "-t", f"{dur:.3f}", "-i", str(src)]
    if vtt is not None:
        tmp = out.with_suffix(".noburn.mp4")
        r = subprocess.run(base + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                                   "-an", str(tmp)], capture_output=True, text=True)
        if r.returncode == 0:
            r2 = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-i", str(vtt),
                                 "-vf", "subtitles=" + str(vtt).replace(":", r"\\:"), "-c:v", "libx264",
                                 "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-an", str(out)],
                                capture_output=True, text=True)
            if r2.returncode == 0:
                tmp.unlink(missing_ok=True)
                return True, True, None
        r3 = subprocess.run(base + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                                    "-an", str(out)], capture_output=True, text=True)
        return (r3.returncode == 0), False, (None if r3.returncode == 0 else r3.stderr.strip())
    r = subprocess.run(base + ["-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-an",
                               str(out)], capture_output=True, text=True)
    return (r.returncode == 0), False, (None if r.returncode == 0 else r.stderr.strip())


def ffmpeg_title_clip(png: Path, out: Path, duration_s: float = 2.0) -> bool:
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-t", f"{duration_s:.3f}",
                        "-i", str(png), "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                        "-r", str(FPS), str(out)], capture_output=True, text=True)
    return r.returncode == 0


def ffmpeg_concat(inputs: list[Path], out: Path) -> tuple[bool, str | None]:
    lst = out.with_suffix(".txt")
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in inputs), encoding="utf-8")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
                        "-c", "copy", str(out)], capture_output=True, text=True)
    lst.unlink(missing_ok=True)
    return r.returncode == 0, (None if r.returncode == 0 else r.stderr.strip())


# ---------------------------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------------------------

def _load_recording(match_dir: Path, video: str | None, started_at: str | None) -> tuple[Path, float]:
    if video:
        if not started_at:
            raise SystemExit("--video needs --started-at <wall clock time of the first frame>")
        return Path(video), parse_time(started_at)
    info_path = match_dir / "screen.json"
    if info_path.exists():
        info = json.loads(info_path.read_text(encoding="utf-8"))
        f = match_dir / str(info.get("file") or "screen.webm")
        ts = info.get("started_at_unix")
        if ts is None and info.get("started_at"):
            ts = parse_time(info["started_at"])
        if f.exists() and ts is not None:
            return f, float(ts)
    for name in ("screen.webm", "screen.mp4"):
        f = match_dir / name
        if f.exists():
            txt = match_dir / "screen_started_at.txt"
            if txt.exists():
                return f, parse_time(txt.read_text(encoding="utf-8").strip())
            raise SystemExit(f"{f} exists but screen.json / screen_started_at.txt is missing; pass --video and --started-at")
    raise SystemExit(f"no recording found in {match_dir}: run match_record.py start first, or pass --video <file> --started-at <time>")


def find_match_data(match_dir: Path, t0: float, duration: float | None = None) -> Path | None:
    """When the recording folder has no samples/deaths (e.g. the recorder was started before the
    first post, so the live match named its own folder), pick the sibling match folder whose first
    sample wall clock is closest to the recording's first frame and inside its span."""
    parent = match_dir.parent
    try:
        siblings = sorted(parent.iterdir())
    except OSError:
        return None
    end = t0 + (duration if duration else 3600.0)
    best, best_delta = None, None
    for d in siblings:
        if d == match_dir or not d.is_dir():
            continue
        if not (d / "samples.jsonl").exists() or not (d / "deaths").is_dir():
            continue
        samples = load_samples(d / "samples.jsonl")
        if not samples:
            continue
        first_wall = samples[0][1]
        if first_wall < t0 - 30 or first_wall > end + 30:
            continue
        delta = abs(first_wall - t0)
        if best_delta is None or delta < best_delta:
            best, best_delta = d, delta
    return best


def build_clips(match_dir: Path, video: str | None = None, started_at: str | None = None,
                burn: bool = True, title_seconds: float = 2.0, log=print,
                data_match: str | None = None) -> dict:
    src, t0 = _load_recording(match_dir, video, started_at)
    data_dir = match_dir
    if data_match:
        data_dir = match_dir.parent / data_match
    elif not load_samples(match_dir / "samples.jsonl"):
        alt = find_match_data(match_dir, t0, video_duration(src))
        if alt is not None:
            data_dir = alt
            log(f"no samples in {match_dir.name}; using match data from {alt.name} "
                f"(closest first sample to the recording start)")
    samples = load_samples(data_dir / "samples.jsonl")
    if not samples:
        raise SystemExit(f"no samples.jsonl in {match_dir} (nor a nearby match folder): "
                         f"cannot map game clock to wall clock")
    deaths_dir = data_dir / "deaths"
    death_files = sorted(deaths_dir.glob("*.json"), key=lambda p: int(p.stem) if p.stem.isdigit() else 9999)
    death_files = [p for p in death_files if p.stem.isdigit()]
    if not death_files:
        raise SystemExit(f"no deaths/<n>.json in {match_dir}: run the coach page on a match or dota_deaths_demo.py first")
    reviews = {}
    rev_path = deaths_dir / "reviews.json"
    if rev_path.exists():
        try:
            reviews = (json.loads(rev_path.read_text(encoding="utf-8")).get("windows") or {})
        except Exception:  # noqa: BLE001
            reviews = {}
    use_ffmpeg = shutil.which("ffmpeg") is not None and shutil.which("ffprobe") is not None
    if not use_ffmpeg and not _gst_available():
        raise SystemExit("neither ffmpeg nor GStreamer video elements are installed; "
                         "install ffmpeg (for example: sudo apt install ffmpeg)")
    ext = ".mp4" if use_ffmpeg else ".webm"
    total_dur = video_duration(src)
    manifest: dict = {"match": match_dir.name, "source": str(src), "started_at_unix": t0,
                      "recording_duration_s": total_dur, "encoder": "ffmpeg" if use_ffmpeg else "gstreamer/vp8",
                      "clips": []}
    segments: list[Path] = []
    windows = []
    for p in death_files:
        try:
            w = json.loads(p.read_text(encoding="utf-8"))
            windows.append(w)
        except Exception as exc:  # noqa: BLE001
            log(f"skipping {p.name}: {exc}")
    windows.sort(key=lambda w: int(w.get("n") or 0))
    total = len(windows)
    for w in windows:
        n = int(w.get("n") or 0)
        win = w.get("window") or {}
        start_s = float(win.get("start_s", 0))
        end_s = float(win.get("end_s", start_s + 65))
        facts0 = (w.get("facts") or [{}])[0] if isinstance(w.get("facts"), list) else {}
        death_t = float(w.get("death_t", facts0.get("death_t", (win.get("deaths") or [end_s - 5])[-1])))
        zone = w.get("zone") or (facts0.get("zone") if isinstance(facts0, dict) else None)
        wall_start = clock_to_wall(samples, start_s)
        wall_end = clock_to_wall(samples, end_s)
        v_start = max(0.0, wall_start - t0)
        v_end = max(v_start + 0.2, wall_end - t0)
        if total_dur is not None:
            if v_start >= total_dur - 0.2:
                log(f"death {n}: window starts at {v_start:.1f} s, past the end of the recording ({total_dur:.1f} s); skipped")
                continue
            v_end = min(v_end, total_dur)
        rv = reviews.get(str(n)) or {}
        review = rv.get("review") if rv.get("accepted") else None
        clip = match_dir / f"death_{n}{ext}"
        vtt_path = match_dir / f"death_{n}.vtt"
        dur_s = v_end - v_start
        # the .vtt beside the clip is clip-relative (starts at 0); the burn pass needs source times
        write_vtt(vtt_path, caption_cues(0.0, dur_s, review, death_t, zone))
        burn_vtt = None
        if burn:
            if use_ffmpeg:
                burn_vtt = vtt_path
            else:
                burn_vtt = match_dir / f".death_{n}_burn.vtt"
                write_vtt(burn_vtt, caption_cues(v_start, v_end, review, death_t, zone))
        if use_ffmpeg:
            ok, burned, err = ffmpeg_cut(src, clip, v_start, v_end, burn_vtt)
        else:
            ok, burned, err = gst_cut(src, clip, v_start, v_end, burn_vtt)
        if burn_vtt is not None and burn_vtt != vtt_path:
            burn_vtt.unlink(missing_ok=True)
        if not ok:
            log(f"death {n}: clip failed: {err}")
            manifest["clips"].append({"n": n, "error": err})
            continue
        clip_dur = video_duration(clip) or (v_end - v_start)
        # title frame
        title_text = f"Death {n} of {total} - {clock(death_t)} - the last 60 seconds"
        match_id = str(w.get("match_id") or manifest["match"])
        sub = ("simulated match - Mirx death review" if match_id.startswith("sim")
               else "Mirx death review")
        tpng = match_dir / f"title_{n}.png"
        tclip = match_dir / f"title_{n}{ext}"
        title_png(tpng, title_text, sub)
        if use_ffmpeg:
            tok = ffmpeg_title_clip(tpng, tclip, title_seconds)
        else:
            tok = gst_title_clip(tpng, tclip, title_seconds)
        entry = {"n": n, "death_t": death_t, "death_clock": clock(death_t), "zone": zone,
                 "window_start_s": start_s, "window_end_s": end_s,
                 "video_start_s": round(v_start, 3), "video_end_s": round(v_end, 3),
                 "clip": clip.name, "vtt": vtt_path.name, "clip_duration_s": round(clip_dur, 3),
                 "expected_duration_s": round(v_end - v_start, 3),
                 "death_at_s": round((clock_to_wall(samples, death_t) - t0) - v_start, 3),
                 "captions_burned": bool(burned), "burn_note": err, "title": title_text,
                 "title_clip": tclip.name if tok else None,
                 "review_accepted": bool(rv.get("accepted")), "served": rv.get("served")}
        manifest["clips"].append(entry)
        log(f"death {n}: {clip.name} {clip_dur:.1f} s (window {v_end - v_start:.1f} s, death {entry['death_at_s']:.1f} s in), "
            f"captions {'burned' if burned else 'beside only'}")
        if tok:
            segments.extend([tclip, clip])
    reel = match_dir / f"deaths_reel{ext}"
    if segments:
        if use_ffmpeg:
            ok, err = ffmpeg_concat(segments, reel)
        else:
            ok, err = gst_concat(segments, reel)
        if ok:
            manifest["reel"] = reel.name
            manifest["reel_duration_s"] = round(video_duration(reel) or 0.0, 3)
            manifest["reel_expected_s"] = round(sum(title_seconds + c["clip_duration_s"]
                                                    for c in manifest["clips"] if "clip_duration_s" in c), 3)
            log(f"reel: {reel.name} {manifest['reel_duration_s']:.1f} s")
        else:
            manifest["reel_error"] = err
            log(f"reel failed: {err}")
    (match_dir / "clips.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    return manifest


def main() -> int:
    p = argparse.ArgumentParser(description="Cut death clips and the reel out of a desktop recording (S-P9)")
    p.add_argument("match", help="match folder under runs/dota/")
    p.add_argument("--video", default=None, help="recording made by another program")
    p.add_argument("--started-at", default=None, help="wall clock time of the recording's first frame")
    p.add_argument("--no-burn", action="store_true", help="write .vtt beside each clip, do not burn captions in")
    p.add_argument("--title-seconds", type=float, default=2.0)
    p.add_argument("--root", default=None)
    p.add_argument("--match-data", default=None,
                   help="match folder to read samples.jsonl and deaths/ from (default: this folder, "
                        "else the sibling whose first sample is closest to the recording start)")
    args = p.parse_args()
    match_dir = Path(args.root) / args.match if args.root else RUNS / args.match
    if not match_dir.exists():
        raise SystemExit(f"no such match folder: {match_dir}")
    manifest = build_clips(match_dir, args.video, args.started_at, burn=not args.no_burn,
                           title_seconds=args.title_seconds, data_match=args.match_data)
    return 0 if manifest.get("clips") and all("clip" in c for c in manifest["clips"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
