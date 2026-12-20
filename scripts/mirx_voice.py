"""Mirx on the laptop by voice: the on-screen strip (state, mute / unmute, stop) and the laptop's own microphone.

    .venv\\Scripts\\python.exe scripts\\mirx_voice.py        starts MUTED: click the microphone or press Ctrl+Alt+M
    ... --listen                       start with the microphone on
    ... --say "draw a monkey"          run one typed command through the same path, then exit
    ... --wav speech.wav               transcribe a recording and run what it says (no microphone needed)
    ... --wav speech.wav --hear-only   transcribe and show what it would do, without doing it
    ... --mic-check                    listen on each recording device for 1.5 s and print loudness; nothing is kept
    (MIRX_MIC=<number or part of the name> picks a recording device; unset uses the Windows default)

What you can say: "draw <anything>" (sketch mode in Paint), "stop", "mute" (unmute is the button or
the hotkey, since a muted microphone cannot hear "unmute"), "quit" (or right-click the strip), or a
task for the sandbox apps
(Notepad, Calculator, Paint), which goes to the normal planner through Nexus `auto` and the policy
gate. Speech to text is Whisper running on this laptop (faster-whisper), transcription only: audio
never leaves the machine, and while muted the microphone is closed. Touching the mouse or keyboard pauses a picture; stop (button, Ctrl+Alt+S or the word) ends
the task. Everything is logged under runs/voice/<time>/ (ledger.jsonl, voice.jsonl, the pictures).
"""

from __future__ import annotations

import argparse
import json
import queue
import sys
import threading
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.overlay import Overlay  # noqa: E402
from mirx.router import Router  # noqa: E402
from mirx.voice_local import (Listener, command_of, device_levels, input_devices, is_noise, load_local,  # noqa: E402
                              pick_device, stt_backend, transcribe)


class VoiceBar:
    def __init__(self, listen: bool, hear_only: bool = False, idle_minutes: float = 30.0):
        self.out = ROOT / "runs" / "voice" / time.strftime("%Y%m%d-%H%M%S")
        self.out.mkdir(parents=True, exist_ok=True)
        self.led = Ledger(self.out / "ledger.jsonl", machine="laptop-voice")
        self.router = Router(self.led)
        self.hear_only = hear_only
        self.idle_s = idle_minutes * 60.0
        self.busy = threading.Event()
        self.quit = threading.Event()
        self.agent = None
        self.takeover = None
        self.paint_hwnd = None                     # the last picture's Paint window, closed before the next
        self.count = 0
        self.last_activity = time.time()
        self.results: list[dict] = []
        self.segments: "queue.Queue" = queue.Queue()
        threading.Thread(target=self._segments_loop, name="mirx-stt", daemon=True).start()
        self.ov = Overlay(on_event=self.on_event)
        if self.ov.alive:
            self.ov.ready.wait(4.0)
        self.ov.set_muted(not listen)
        self.idle_state()

    # ----- the strip -----

    def idle_state(self) -> None:
        if self.busy.is_set():
            return
        if self.ov.muted:
            self.ov.state("Muted", "click the microphone or press Ctrl+Alt+M", "muted")
        else:
            self.ov.state("Listening", 'say "draw a monkey" or "stop"', "listening")

    def on_event(self, ev: dict) -> None:
        if ev.get("event") == "mute":
            self.last_activity = time.time()
            self.log(kind="mute", on=bool(ev.get("on")))
            self.idle_state()

    def log(self, **row) -> None:
        row["ts"] = round(time.time(), 3)
        with (self.out / "voice.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, default=str) + "\n")

    # ----- speech in -----

    def on_hearing(self, speaking: bool) -> None:
        if speaking and not self.busy.is_set():
            self.ov.state("Hearing you", "", "listening")

    def on_segment(self, pcm: bytes, t_end: float) -> None:
        """From the microphone thread: hand the segment to the worker so the microphone keeps being read."""
        self.segments.put((pcm, t_end))

    def _segments_loop(self) -> None:
        while not self.quit.is_set():
            try:
                pcm, t_end = self.segments.get(timeout=0.3)
            except queue.Empty:
                continue
            self.process(pcm, t_end)

    def process(self, pcm: bytes, t_end: float) -> None:
        if self.ov.muted:
            return
        try:
            res = transcribe(pcm)
        except Exception as exc:  # noqa: BLE001 - say it and keep listening
            self.log(kind="stt_error", error=f"{type(exc).__name__}: {exc}"[:200])
            self.ov.note(f"Speech to text failed ({type(exc).__name__}).", None, 3000)
            self.idle_state()
            return
        self.led.record(kind="action", command="speech to text", latency_ms=res["ms"],
                        note=f"{res['model']}, {res['seconds']} s of speech, transcription only")
        if is_noise(res["text"], res["seconds"]):
            self.log(kind="noise", text=res["text"], seconds=res["seconds"], stt_ms=res["ms"])
            self.idle_state()
            return
        self.handle(res["text"], t_end=t_end, stt_ms=res["ms"], source="voice")

    # ----- what the words do -----

    def handle(self, text: str, t_end: float | None = None, stt_ms: int | None = None, source: str = "typed") -> None:
        kind, arg = command_of(text)
        self.last_activity = time.time()
        self.log(kind="heard", text=text, command=kind, argument=arg, source=source, stt_ms=stt_ms,
                 since_speech_ms=int((time.time() - t_end) * 1000) if t_end else None)
        if kind == "none":
            return
        if self.hear_only:
            self.ov.note(f"Heard: {text}  →  {kind} {arg}".strip(), None, 4000)
            self.results.append({"text": text, "command": kind, "argument": arg, "stt_ms": stt_ms})
            return
        if kind == "stop":
            if self.busy.is_set():
                self.ov.stop.set()
                self.ov.state("Stopping", text, "paused")
            else:
                self.ov.note("Nothing is running.", None, 1500)
            return
        if kind == "mute":
            self.ov.set_muted(True)
            self.log(kind="mute", on=True, by="voice")
            self.idle_state()
            return
        if kind == "quit":
            self.quit.set()
            return
        if self.busy.is_set():
            self.ov.note('Busy with the last request. Say "stop" to interrupt.', None, 2500)
            return
        if kind == "task" and len(text.split()) < 3:
            self.ov.note(f"Heard: {text}  (too short to act on)", None, 2500)      # a stray word is not a task
            self.idle_state()
            return
        self.ov.note(f"Heard: {text}", None, 2500)
        self.busy.set()
        threading.Thread(target=self.work, args=(kind, arg, text, t_end, stt_ms), daemon=True).start()

    def _agent(self):
        from mirx.agents.guards import TakeoverWatch
        from mirx.agents.windows import WindowsAgent
        if self.agent is None:
            self.agent = WindowsAgent()
        if self.takeover is None:
            self.takeover = TakeoverWatch().start()
        return self.agent

    def work(self, kind: str, arg: str, text: str, t_end: float | None, stt_ms: int | None) -> None:
        self.count += 1
        tid = f"voice-{self.count}"
        row = {"task": tid, "text": text, "command": kind, "stt_ms": stt_ms}
        try:
            self.ov.stop.clear()
            self.ov.state("Thinking", text, "thinking")
            agent = self._agent()
            self.takeover.clear()
            if kind == "draw":
                from mirx.sketch_run import draw_in_paint
                from mirx.sketch_win import close_paint
                close_paint(agent, self.paint_hwnd)             # the last picture's window, if any
                res = draw_in_paint(self.router, agent, arg, self.out / f"draw-{self.count}", overlay=self.ov,
                                    task_id=tid, takeover=self.takeover, t_request=t_end or time.time())
                self.paint_hwnd = res.get("hwnd")
                row.update(ok=res.get("ok"), total_s=res.get("total_s"), first_stroke_s=res.get("first_stroke_s"),
                           plan_s=res.get("plan_s"), draw_s=res.get("draw_s"), served=res.get("served"),
                           error=res.get("error"), final=res.get("final"))
                self.ov.note(res.get("summary", ""), None, 7000)
            else:
                from mirx.executor import run_task
                from mirx.planner import make_planner
                from mirx.policy import Policy
                timing: dict = {}

                def on_step(step: dict) -> None:
                    if step.get("kind") == "action" and step.get("command"):
                        self.ov.state("Working", str(step["command"])[:70], "working")

                out = run_task(text, agent, make_planner(self.router, task_id=tid, desktop="windows"), Policy.load(),
                               self.led, dry_run=False, task_id=tid, max_steps=60, max_rounds=20, timing=timing,
                               t_submit=t_end, takeover=self.takeover, on_step=on_step)
                first = timing.get("t_first_action")
                row.update(ok=bool(out.get("success")), state=out.get("state"), blocked=out.get("blocked"),
                           steps=len(out.get("executed") or []),
                           first_action_s=round(first - t_end, 2) if first and t_end else None)
                said = {"done": "Done.", "paused_by_user": "Paused: you took the mouse or keyboard.",
                        "blocked": f"Could not finish: {out.get('blocked') or 'blocked'}"}.get(out.get("state"), "Done.")
                self.ov.note(said[:200], None, 5000)
        except Exception as exc:  # noqa: BLE001 - one line on the strip, then back to listening
            row.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
            self.ov.note(f"Could not do that ({type(exc).__name__}).", None, 4000)
        finally:
            self.log(kind="result", **row)
            self.results.append(row)
            self.busy.clear()
            self.last_activity = time.time()
            self.idle_state()

    def wait_idle(self, limit: float = 300.0) -> None:
        end = time.time() + limit
        time.sleep(0.2)
        while self.busy.is_set() and time.time() < end:
            time.sleep(0.2)

    def close(self, linger: float = 0.0) -> None:
        if linger > 0:
            time.sleep(linger)
        if self.takeover is not None:
            self.takeover.stop()
        if self.agent is not None:
            try:
                from mirx.sketch_win import close_paint
                close_paint(self.agent, self.paint_hwnd)
            except Exception:  # noqa: BLE001
                pass
        self.ov.close()


def read_wav(path: str) -> bytes:
    with wave.open(path, "rb") as w:
        if w.getnchannels() != 1 or w.getsampwidth() != 2 or w.getframerate() != 16000:
            raise SystemExit("the recording must be 16 kHz, mono, 16-bit")
        return w.readframes(w.getnframes())


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", action="store_true", help="start with the microphone on (default: muted)")
    ap.add_argument("--say", default="", help="one typed command, then exit")
    ap.add_argument("--wav", default="", help="a 16 kHz mono 16-bit recording to transcribe and run")
    ap.add_argument("--hear-only", action="store_true", help="show what would be done, do nothing")
    ap.add_argument("--mic-check", action="store_true")
    ap.add_argument("--keep", type=float, default=6.0, help="seconds the result stays on screen (--say / --wav)")
    ap.add_argument("--idle-minutes", type=float, default=30.0, help="leave after this long with nothing said")
    args = ap.parse_args()
    load_dotenv()

    if args.mic_check:
        rows = device_levels(1.5)
        chosen = pick_device()
        print("MIC " + json.dumps({"devices": rows, "using": "Windows default" if chosen is None else chosen}), flush=True)
        return 0 if rows else 1

    bar = VoiceBar(listen=args.listen, hear_only=args.hear_only, idle_minutes=args.idle_minutes)
    try:
        if stt_backend() == "local" and not args.say:
            bar.ov.state("Loading", "the speech model (first time: a download)", "thinking")
            t0 = time.time()
            load_local()
            bar.log(kind="stt_model_loaded", seconds=round(time.time() - t0, 2))
            bar.idle_state()
        if args.say or args.wav:
            if args.wav:
                pcm = read_wav(args.wav)
                bar.ov.set_muted(False)
                bar.process(pcm, time.time())
            else:
                bar.handle(args.say, t_end=time.time(), source="typed")
            bar.wait_idle()
            print("RESULT " + json.dumps(bar.results, default=str), flush=True)
            bar.close(linger=args.keep if bar.results and not args.hear_only else 1.5)
            return 0 if bar.results and all(r.get("ok", True) for r in bar.results) else 1
        def mic_error(text: str) -> None:
            bar.log(kind="mic_error", error=text[:200])
            bar.ov.state("No microphone", text[:60], "error")
            bar.ov.note("The microphone could not be opened. Check that a recording device is on and that "
                        "desktop apps may use the microphone.", None, 6000)

        quiet = {"n": 0}

        def mic_level(peak: float, noise: float) -> None:
            bar.log(kind="mic", peak=peak, noise=noise)
            quiet["n"] = quiet["n"] + 1 if peak < 40 else 0
            if quiet["n"] == 2 and not bar.busy.is_set():        # ten seconds of digital silence
                names = input_devices()
                bar.ov.note("I hear nothing from the microphone. Check the laptop's mic mute key, or which "
                            "recording device Windows uses" + (f" ({', '.join(names)})." if names else "."), None, 8000)
                bar.ov.state("Listening", "no sound from the microphone", "paused")

        listener = Listener(bar.on_segment, is_muted=lambda: bar.ov.muted, on_hearing=bar.on_hearing,
                            on_error=mic_error, on_level=mic_level, device=pick_device())
        listener.start()
        print("READY " + json.dumps({"muted": bar.ov.muted, "log": str(bar.out)}), flush=True)
        while not bar.quit.is_set() and not bar.ov.quit.is_set() and bar.ov.alive and listener.is_alive():
            time.sleep(0.25)
            if not bar.busy.is_set() and time.time() - bar.last_activity > bar.idle_s:
                break
        listener.stop()
        bar.wait_idle(2.0)
        print("RESULT " + json.dumps(bar.results, default=str), flush=True)
        bar.close()
        return 0
    except KeyboardInterrupt:
        bar.close()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
