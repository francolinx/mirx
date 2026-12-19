"""S-P9: record this desktop to runs/dota/<match>/screen.webm (or .mp4 with ffmpeg) and stop.

    .venv/bin/python scripts/linux/match_record.py start [--match <id>] [--display :1]
    .venv/bin/python scripts/linux/match_record.py stop [--match <id>]
    .venv/bin/python scripts/linux/match_record.py status

It records only. It sends no input, starts no game and needs no sudo. Franco starts and stops it
himself on Saturday. `start` writes the wall-clock time of the first frame to screen.json (and
plain text screen_started_at.txt); `dota_clips.py` uses that time to map game-clock death windows
onto the recording.

Encoders: ffmpeg (x11grab -> libx264 -> mp4) when it is installed; otherwise GStreamer (installed
here: ximagesrc -> vp8enc -> webmmux, WebM). No H.264 encoder is installed on this Spark, so without
ffmpeg the file is screen.webm. Nothing is installed with sudo; if neither exists the script says
so and exits 2 (the one command for Franco is in docs/SETUP_DOTA.md / status Needs Franco).
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RUNS = ROOT / "runs" / "dota"
FPS = 10
SIZE = "1280x720"
BITRATE = 1200000


def _match_from_coach(url: str = "http://127.0.0.1:8780") -> str | None:
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/status", timeout=1.0) as r:
            m = json.loads(r.read().decode()).get("match")
            return str(m) if m else None
    except Exception:  # noqa: BLE001
        return None


def _match_dir(match: str | None) -> tuple[str, Path]:
    if not match:
        match = _match_from_coach() or ("desktop-" + datetime.now().strftime("%Y%m%d-%H%M%S"))
    d = RUNS / match
    d.mkdir(parents=True, exist_ok=True)
    return match, d


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts).astimezone().isoformat(timespec="milliseconds")


def _which_encoder() -> str | None:
    if shutil.which("ffmpeg"):
        return "ffmpeg"
    try:
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst  # noqa: F401
        Gst.init(None)
        for name in ("ximagesrc", "vp8enc", "webmmux"):
            if Gst.ElementFactory.find(name) is None:
                return None
        return "gstreamer"
    except Exception:  # noqa: BLE001
        return None


# ---------------------------------------------------------------------------------------------
# GStreamer recorder (runs as its own detached process: match_record.py _run)
# ---------------------------------------------------------------------------------------------

def _run_gstreamer(args) -> int:
    import gi
    gi.require_version("Gst", "1.0")
    from gi.repository import Gst, GLib

    Gst.init(None)
    d = Path(args.dir)
    d.mkdir(parents=True, exist_ok=True)
    out = d / "screen.webm"
    log = d / "record.log"
    display = args.display or os.environ.get("DISPLAY") or ":0"
    desc = (
        f'ximagesrc display-name={display} use-damage=0 ! videorate ! videoscale ! '
        f'video/x-raw,width=1280,height=720,framerate={args.fps}/1 ! videoconvert ! '
        f'vp8enc deadline=1 cpu-used=4 target-bitrate={BITRATE} keyframe-max-dist=100 ! '
        f'webmmux ! filesink name=sink location="{out}"'
    )
    pipeline = Gst.parse_launch(desc)
    sink = pipeline.get_by_name("sink")
    state = {"first_mono": None, "first_wall": None}

    def on_buffer(pad, info):
        if state["first_mono"] is None:
            state["first_mono"] = time.monotonic_ns()
            state["first_wall"] = time.time()
        return Gst.PadProbeReturn.OK

    sink_pad = sink.get_static_pad("sink")
    sink_pad.add_probe(Gst.PadProbeType.BUFFER, on_buffer)

    loop = GLib.MainLoop()
    stop = {"flag": False, "done": False, "written": False, "eosing": False, "started": None}
    bus = pipeline.get_bus()
    bus.add_signal_watch()

    def write_info(started: float | None, stopped: float | None = None, error: str | None = None):
        info = {"match": args.match, "file": out.name, "started_at": _iso(started) if started else None,
                "started_at_unix": round(started, 3) if started else None,
                "started_at_monotonic_ns": state["first_mono"], "stopped_at": _iso(stopped) if stopped else None,
                "stopped_at_unix": round(stopped, 3) if stopped else None,
                "duration_s": round(stopped - started, 3) if (started and stopped) else None,
                "width": 1280, "height": 720, "fps": args.fps, "encoder": "gstreamer/vp8",
                "display": display, "pid": os.getpid(), "command": desc}
        if error:
            info["error"] = error
        (d / "screen.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        if started:
            (d / "screen_started_at.txt").write_text(_iso(started) + "\n", encoding="utf-8")

    def on_message(bus_, message):
        t = message.type
        if t == Gst.MessageType.ERROR:
            err, debug = message.parse_error()
            with log.open("a", encoding="utf-8") as f:
                f.write(f"ERROR: {err.message} {debug}\n")
            if not state["first_mono"]:
                write_info(None, None, error=str(err.message))
                stop["done"] = True
                loop.quit()
            else:
                stop["flag"] = True
        elif t == Gst.MessageType.EOS:
            stop["done"] = True
            loop.quit()
        return True

    bus.connect("message", on_message)

    def request_stop(*_a):
        stop["flag"] = True

    signal.signal(signal.SIGINT, request_stop)
    signal.signal(signal.SIGTERM, request_stop)

    rc = pipeline.set_state(Gst.State.PLAYING)
    if rc == Gst.StateChangeReturn.NO_PREROLL:
        rc = Gst.StateChangeReturn.FAILURE
    deadline = time.time() + 5.0
    while state["first_mono"] is None and time.time() < deadline and not stop["done"]:
        GLib.MainContext.default().iteration(True)

    def tick():
        if state["first_mono"] is not None and not stop.get("written"):
            started = state["first_wall"] - (time.monotonic_ns() - state["first_mono"]) / 1e9
            write_info(started)
            stop["written"] = True
            stop["started"] = started
        if stop["flag"] and not stop.get("eosing"):
            stop["eosing"] = True
            pipeline.send_event(Gst.Event.new_eos())
            GLib.timeout_add(1500, lambda: (loop.quit(), False)[1])
        return True

    GLib.timeout_add(100, tick)
    if state["first_mono"] is None and not stop["done"]:
        with log.open("a", encoding="utf-8") as f:
            f.write("no first frame within 5 s\n")
        pipeline.set_state(Gst.State.NULL)
        write_info(None, None, error="no first frame within 5 s")
        return 3

    loop.run()
    stopped = time.time()
    pipeline.set_state(Gst.State.NULL)
    started = stop.get("started")
    if started:
        write_info(started, stopped)
    return 0


# ---------------------------------------------------------------------------------------------
# ffmpeg recorder (when ffmpeg is installed)
# ---------------------------------------------------------------------------------------------

def _run_ffmpeg(args) -> int:
    d = Path(args.dir)
    d.mkdir(parents=True, exist_ok=True)
    out = d / "screen.mp4"
    display = args.display or os.environ.get("DISPLAY") or ":0"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "x11grab", "-framerate", str(args.fps),
           "-video_size", "1280x720", "-i", display + "+0,0",
           "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)]
    log = (d / "record.log").open("a", encoding="utf-8")
    t0 = time.time()
    proc = subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL)
    info = {"match": args.match, "file": out.name, "started_at": _iso(t0), "started_at_unix": round(t0, 3),
            "pid": proc.pid, "encoder": "ffmpeg/libx264", "width": 1280, "height": 720, "fps": args.fps,
            "display": display, "command": " ".join(cmd)}
    (d / "screen.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
    (d / "screen_started_at.txt").write_text(_iso(t0) + "\n", encoding="utf-8")
    return 0


# ---------------------------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------------------------

def cmd_start(args) -> int:
    match, d = _match_dir(args.match)
    existing = d / "screen.json"
    if existing.exists():
        try:
            info = json.loads(existing.read_text(encoding="utf-8"))
            pid = int(info.get("pid") or 0)
            if pid and not info.get("stopped_at"):
                os.kill(pid, 0)
                print(f"already recording match {match} (pid {pid}); run stop first")
                return 1
        except (OSError, ValueError):
            pass
    enc = _which_encoder()
    if enc is None:
        print("Nothing here can record the desktop: ffmpeg is not installed and GStreamer has no "
              "ximagesrc/vp8enc/webmmux. Ask Franco to run: sudo apt install ffmpeg")
        return 2
    log = (d / "record.log").open("a", encoding="utf-8")
    cmd = [sys.executable, str(Path(__file__).resolve()), "_run", "--dir", str(d), "--match", match,
           "--display", args.display or os.environ.get("DISPLAY") or ":0", "--fps", str(args.fps)]
    if enc == "ffmpeg":
        proc = subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                start_new_session=True)
    else:
        proc = subprocess.Popen(cmd, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                start_new_session=True)
    deadline = time.time() + 8.0
    info = None
    while time.time() < deadline:
        if existing.exists():
            try:
                info = json.loads(existing.read_text(encoding="utf-8"))
                if info.get("started_at") or info.get("error"):
                    break
            except Exception:  # noqa: BLE001
                pass
        if proc.poll() is not None:
            break
        time.sleep(0.05)
    if info and info.get("error"):
        print(f"recording failed: {info['error']} (see {d / 'record.log'})")
        return 3
    if not info or not info.get("started_at"):
        print(f"recording did not start within 8 s (see {d / 'record.log'})")
        return 3
    print(f"recording {match}: {d / info['file']} first frame {info['started_at']} (pid {info['pid']})")
    return 0


def cmd_stop(args) -> int:
    if args.match:
        d = RUNS / args.match
    else:
        dirs = sorted([p for p in RUNS.glob("*/screen.json")], key=lambda p: p.stat().st_mtime, reverse=True) if RUNS.exists() else []
        if not dirs:
            print("no recording found under runs/dota/")
            return 1
        d = dirs[0].parent
    info_path = d / "screen.json"
    if not info_path.exists():
        print(f"no screen.json in {d}")
        return 1
    info = json.loads(info_path.read_text(encoding="utf-8"))
    pid = int(info.get("pid") or 0)
    if pid:
        try:
            os.kill(pid, signal.SIGINT)
        except ProcessLookupError:
            pass
    deadline = time.time() + 12.0
    while time.time() < deadline:
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
            if info.get("stopped_at"):
                break
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.1)
    else:
        if pid:
            try:
                os.kill(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        info = json.loads(info_path.read_text(encoding="utf-8"))
        if not info.get("stopped_at"):
            info["stopped_at"] = _iso(time.time())
            info["stopped_at_unix"] = round(time.time(), 3)
            if info.get("started_at_unix"):
                info["duration_s"] = round(info["stopped_at_unix"] - info["started_at_unix"], 3)
            info["forced_stop"] = True
            info_path.write_text(json.dumps(info, indent=1), encoding="utf-8")
    size = (d / info["file"]).stat().st_size if (d / info["file"]).exists() else 0
    print(f"stopped {d.name}: {info['file']} {size / 1e6:.2f} MB, "
          f"{info.get('duration_s')} s from {info.get('started_at')}")
    return 0


def cmd_status(args) -> int:
    if args.match:
        dirs = [RUNS / args.match]
    else:
        dirs = sorted(RUNS.glob("*"), key=lambda p: p.stat().st_mtime, reverse=True)[:5] if RUNS.exists() else []
    found = False
    for d in dirs:
        p = d / "screen.json"
        if not p.exists():
            continue
        found = True
        info = json.loads(p.read_text(encoding="utf-8"))
        running = bool(info.get("pid")) and not info.get("stopped_at")
        print(f"{d.name}: {info.get('file')} started {info.get('started_at')} "
              f"{'RECORDING' if running else 'stopped ' + str(info.get('stopped_at'))} "
              f"duration {info.get('duration_s')} s")
    if not found:
        print("no recordings yet")
        return 1
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description="Record this desktop for Dota death clips (S-P9)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("start")
    s.add_argument("--match", default=None, help="match folder under runs/dota/ (default: coach page match or timestamp)")
    s.add_argument("--display", default=None)
    s.add_argument("--fps", type=int, default=FPS)
    s.set_defaults(func=cmd_start)
    t = sub.add_parser("stop")
    t.add_argument("--match", default=None)
    t.set_defaults(func=cmd_stop)
    st = sub.add_parser("status")
    st.add_argument("--match", default=None)
    st.set_defaults(func=cmd_status)
    r = sub.add_parser("_run", help=argparse.SUPPRESS)
    r.add_argument("--dir", required=True)
    r.add_argument("--match", required=True)
    r.add_argument("--display", default=None)
    r.add_argument("--fps", type=int, default=FPS)
    args = p.parse_args()
    if args.cmd == "_run":
        enc = _which_encoder()
        if enc == "ffmpeg":
            return _run_ffmpeg(args)
        return _run_gstreamer(args)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
