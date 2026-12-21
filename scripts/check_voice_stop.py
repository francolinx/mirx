"""Check the spoken stop without drawing anything: the pill, the local speech model and the stop words.

    .venv\\Scripts\\python.exe scripts\\check_voice_stop.py --mic 12        listen for 12 s: say "Mirx, stop"
    .venv\\Scripts\\python.exe scripts\\check_voice_stop.py --wav stop.wav  feed a recording instead (16 kHz mono)

It prints what each short stretch of speech was heard as, whether it counts as a stop, and how long
after the end of the speech the stop flag was set. Speech is turned into text on this machine; nothing
is sent anywhere and nothing is kept.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.overlay import Overlay  # noqa: E402
from mirx.voice_guard import VoiceGuard  # noqa: E402
from mirx.voice_local import RATE  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mic", type=float, default=0.0, help="listen on the microphone for this many seconds")
    ap.add_argument("--wav", action="append", default=[], help="a recording to feed in (may be given more than once)")
    ap.add_argument("--no-overlay", action="store_true")
    args = ap.parse_args()
    ov = Overlay(enabled=not args.no_overlay)
    if ov.alive:
        ov.ready.wait(4.0)
    ov.state("Working", "checking the spoken stop", "working")
    guard = VoiceGuard(ov, keep_text=True).start(microphone=args.mic > 0)     # a check: show what was heard
    if guard.why_off:
        print("OFF " + json.dumps({"why": guard.why_off}), flush=True)
        ov.close()
        return 1
    t0 = time.time()
    guard.ready.wait(60.0)
    print("READY " + json.dumps({"model_s": round(time.time() - t0, 2)}), flush=True)
    rows = []
    for path in args.wav:
        with wave.open(path, "rb") as w:
            ok = (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (RATE, 1, 2)
            pcm = w.readframes(w.getnframes())
        if not ok:
            print("SKIP " + json.dumps({"wav": path, "why": "must be 16 kHz, mono, 16-bit"}), flush=True)
            continue
        ov.stop.clear()
        n, t = len(guard.heard), time.time()
        fed = guard.feed(pcm, t)
        end = time.time() + 8.0
        while fed and len(guard.heard) == n and time.time() < end:
            time.sleep(0.01)
        row = {"wav": Path(path).name, "seconds": round(len(pcm) / 2 / RATE, 2), "transcribed": fed,
               "stopped": ov.stop.is_set(), "ms_to_decision": int((time.time() - t) * 1000),
               "heard": guard.heard[-1] if len(guard.heard) > n else None}
        rows.append(row)
        print("WAV " + json.dumps(row), flush=True)
        time.sleep(0.6)
    if args.mic > 0:
        ov.stop.clear()
        ov.state("Listening", 'say "Mirx, stop"', "listening")
        end = time.time() + args.mic
        while time.time() < end and not ov.stop.is_set():
            time.sleep(0.05)
        time.sleep(0.3)
        print("MIC " + json.dumps({"stopped": ov.stop.is_set(), **guard.report()}), flush=True)
    guard.close()
    ov.state("Done", "", "done")
    time.sleep(0.8)
    ov.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
