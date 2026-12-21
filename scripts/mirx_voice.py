"""Mirx on the laptop by voice: the on-screen strip (state, mute / unmute, stop) and the laptop's own microphone.

    .venv\\Scripts\\python.exe scripts\\mirx_voice.py        starts MUTED: click the microphone or press Ctrl+Alt+M
    ... --listen                       start with the microphone on (the app's Voice control button does)
    ... --automute 0                   never mute by itself (default 3: see below)
    ... --say "draw a monkey"          run one typed command through the same path, then exit
    ... --wav a.wav [--wav b.wav]      transcribe recordings (said one after the other) and run what they say
    ... --wav a.wav --hear-only        transcribe and show what it would do, without doing it
    ... --mic-check                    listen on each recording device for 1.5 s and print loudness; nothing is kept
    (MIRX_MIC=<number or part of the name> picks a recording device; unset uses the Windows default)

What you can say: "draw <anything>" (sketch mode in Paint); with a picture on the canvas, what to add
or change ("put a dolphin in the water", "make the boat red"); "stop"; "mute" (unmute is the button or
the hotkey, since a muted microphone cannot hear "unmute"); "quit" (or right-click the strip); a
task for the sandbox apps (Notepad, Calculator, Paint); or a window command for whatever window is in
front: "minimize the screen", "maximize this window", "bring it back", "show the desktop". A window
command changes the window's state and nothing else: Mirx does not click, type, read or close anything
in a window it did not open (src/mirx/window_cmd.py; MIRX_WINDOW_COMMANDS=0 turns it off).

Real desktop is on from the start (Franco, 21 Dec: "every time I use it, it is the real mode"). "Turn off
real mode" keeps Mirx to the windows it opens itself until you say "turn on real mode";
MIRX_REAL_WORD=1 brings back the box where the word `real` has to be typed first. Then: "open Chrome", "open File
Explorer", "type hello there", "press enter", "new tab", "scroll down", "switch to Notepad", "close this
window", or several in one sentence ("open my browser and search for fireworks ai"). One plain command
is matched with no model call; anything longer is decided by Nexus `auto`, which picks the steps the
words ask for; src/mirx/desktop_cmd.py and the policy gate decide what may run: no
passwords, keys or card numbers, nothing typed into a password field, a terminal or the Start menu,
no Delete key, no Enter in a mail or chat program, no forbidden app.

Anything that needs the screen to be read is a goal (src/mirx/go_task.py): "click Downloads", "go on Amazon,
find a pack of AA batteries and add it to the cart", "order it". Mirx looks at the window in front (its
buttons, links and text by name, read in one pass: src/mirx/see_win.py), Nexus `auto` picks ONE step, the
rules check it, real input carries it out, and it looks again, until the goal is reached. What you say
while it works ("no, the bigger pack") goes into the same goal. It never types a password or a card
number: when a site wants you signed in it asks you to do that and waits for "continue". Before a step
that pays, sends or deletes it stops and asks, each time: click the button under the pill or say the words
(for a payment, "place the order"; a bare "yes" does not spend money). Anything else is a no.
MIRX_REAL_DESKTOP=0 removes all of it.

A long job ("go through all the orders we still have to ship and put them in a sheet") is cut into parts that are done
one after the other (src/mirx/workflow.py); the strip says which part it is on. When it was stopped, or you took the
mouse, "continue" goes on with it, also after a restart. "Remember that <a fact>" keeps a line in runs/know/you.md on
this computer that Mirx reads before every job, "forget what I told you about <it>" drops it. After a job Mirx writes
down, in the same folder, how the sites and programs it worked in work (src/mirx/know.py; MIRX_LEARN=0 turns it off).

While Mirx works the microphone stays open, and your voice interrupts the way your hand on the mouse
does. "Stop" (also "Mirx, stop", "wait", "hold on", "cancel") ends the running picture or task at once.
A new request said while it works takes over: the running task is stopped and the new one starts, as
soon as it is clear that the words are a request (a plain "draw ...", or the model says so). Words that
are not a request (talking about what it is doing, say) stop nothing.

How the words become an action: "stop", "mute", "quit" and a plain "draw ..." are matched by a small
grammar with no model call. Anything else, and anything said while a picture is on the canvas, is
decided by one short Nexus `auto` call (new picture, change, task, or not a request). Tasks go to the
normal planner through `auto` and the policy gate. Pieces of one sentence said with pauses are joined:
nothing is acted on until you have been quiet for about a second. Speech to text is Whisper running
on this laptop (faster-whisper), transcription only: audio never leaves the machine, and while muted
the microphone is closed. Touching the mouse or keyboard pauses a picture; stop (button, Ctrl+Alt+S
or the word) ends the task. Everything is logged under runs/voice/<time>/.

It mutes itself. The words it hears go to Nexus as text to decide what they ask for, so an open
microphone next to a video, a call or a conversation would send that speech out. After 3 things in a
row that were not requests (or 40 s of such speech), or 10 minutes with nothing said, the microphone
is closed and the strip says so; one click or Ctrl+Alt+M opens it again. Speech longer than 25 s with
no pause is never sent. `--automute 0` (or MIRX_AUTOMUTE=0) keeps the microphone open regardless.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import queue
import re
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
from mirx import real_gate  # noqa: E402
from mirx.talk import Talk  # noqa: E402
from mirx.voice_intent import interpret, interpret_real, whole_request  # noqa: E402
from mirx.voice_local import (Listener, StrayCounter, command_of, device_levels, input_devices,  # noqa: E402
                              is_noise, load_local, pick_device, stt_backend, too_long, transcribe)

GRACE_S = 0.9          # quiet time after the last piece of speech before the words are acted on
SYSTEM = sys.platform  # win32, darwin or linux: which parts exist here (tests set it)


class VoiceBar:
    def __init__(self, listen: bool, hear_only: bool = False, idle_minutes: float = 10.0, automute: int = 3):
        self.out = ROOT / "runs" / "voice" / time.strftime("%Y%m%d-%H%M%S")
        self.out.mkdir(parents=True, exist_ok=True)
        self.led = Ledger(self.out / "ledger.jsonl", machine="laptop-voice")
        self.router = Router(self.led, warm_before_call=False)   # warmed when he starts talking, not in front of a call
        self.hear_only = hear_only
        self.idle_s = idle_minutes * 60.0
        self.busy = threading.Event()
        self.quit = threading.Event()
        self.agent = None
        self.takeover = None
        self.paint_hwnd = None                     # the last picture's Paint window, closed before the next
        self.picture: dict | None = None           # the picture on the canvas: {"what": ..., "lines": [...]}
        self.count = 0
        self.last_activity = time.time()
        self.results: list[dict] = []
        self.segments: "queue.Queue" = queue.Queue()
        self.lock = threading.Lock()
        self.pieces: list[str] = []                # transcripts of one sentence said with pauses
        self.pieces_at = 0.0
        self.pieces_t_end: float | None = None
        self.pieces_stt = 0
        self.pieces_seconds = 0.0
        self.stray = StrayCounter(automute)        # speech that was not for Mirx; closes the microphone
        self.hearing = False
        self.transcribing = 0
        self.waiting: tuple | None = None          # one request said while busy: runs when the task ends
        self.took_over = False                     # the running task was stopped to make way for `waiting`
        self.drawing: str | None = None            # what is being drawn right now
        self.go_live = False                       # a goal is being worked on, step by step
        self.go_notes: list[str] = []              # what the person added while it works
        self.pending: dict | None = None           # a question to the person that waits for its answer
        self.sight = None                          # the eyes and hands for goals (src/mirx/see_win.py)
        self.decided: dict[str, dict] = {}         # what the model already said about words that took over
        # Real-desktop steps (open any app, type, keys, goals in any window): ON from the start. "Turn off real
        # mode" ends them until "turn on real mode"; MIRX_REAL_WORD=1 asks for the typed word first (real_gate);
        # MIRX_REAL_DESKTOP=0 takes the possibility away. The steps that pay, send or delete still ask each time.
        self.real_ready = os.environ.get("MIRX_REAL_DESKTOP", "1") != "0"
        self.real_word = os.environ.get("MIRX_REAL_WORD", "0") == "1"
        self.real = self.real_ready and not self.real_word
        self.real_said_off = False
        self.ask_real = real_gate.ask_typed
        self.ov = Overlay(on_event=self.on_event)
        self._log_the_pill()                       # everything the pill shows goes into voice.jsonl too
        self.go_status = ""                        # the step a goal is on, for "what are you doing?"
        self.talk = Talk()                         # what was asked just before, for "the same" and "no, the other one"
        self._notes = None                         # what is known about places and what he said to remember (know.py)
        self.work_file = ROOT / "runs" / "work" / "last.json"      # a job left open: "continue" goes on with it
        if self.ov.alive:
            self.ov.ready.wait(4.0)
        self.ov.set_muted(not listen)
        self.idle_state()
        threading.Thread(target=self._segments_loop, name="mirx-stt", daemon=True).start()
        threading.Thread(target=self._pieces_loop, name="mirx-words", daemon=True).start()

    # ----- the strip -----

    def idle_state(self) -> None:
        if self.busy.is_set():
            return
        if self.ov.muted:
            hint = "Ctrl+Alt+M to unmute" if self.ov.hotkeys.get("mute", True) else "click the mic to unmute"
            self.ov.state("Muted", hint, "muted", detail_ms=3000)      # the hint goes away; the word stays
        elif self.real:
            self.ov.state("Listening", "real desktop is on", "listening", detail_ms=0)
        elif self.real_ready:
            self.ov.state("Listening", 'say "open the calculator", or "turn on real mode"', "listening", detail_ms=7000)
        else:
            self.ov.state("Listening", 'say "open the calculator" or "stop"', "listening", detail_ms=5000)

    def on_event(self, ev: dict) -> None:
        if ev.get("event") == "chip":              # a button under the pill: the answer to an open question
            p = self.pending
            if p is not None and ev.get("id") in ("yes", "no"):
                p["button"] = ev.get("id")
                p["event"].set()
            return
        if ev.get("event") == "mute":
            self.last_activity = time.time()
            self.stray.reset()
            self.log(kind="mute", on=bool(ev.get("on")))
            self.idle_state()

    def warm_model(self, caller=None) -> None:
        """One small step call at start, with the goal loop's own rules as its first part: the connection is open
        and the rules are in the model's cache before the first request (21 Dec: the first step of a goal took
        2.5 to 5 s and every later one about 1 s). MIRX_WARM_UP=0 leaves it out."""
        if os.environ.get("MIRX_WARM_UP", "1") == "0" or not os.environ.get("FIREWORKS_API_KEY"):
            return
        t0 = time.perf_counter()
        try:                                       # the eyes and the notes too: loading them took four seconds of the first request
            _ = self.know
            if self.real_ready and self.sight is None and caller is None:
                self._sight()
        except Exception as exc:  # noqa: BLE001 - the first request loads them then
            self.log(kind="warm_up_eyes", error=type(exc).__name__)
        try:
            from mirx import go_task
            ask = (caller or go_task.model_caller)(self.router, task_id="warm-up", deadline_s=8.0)
            ask([{"role": "system", "content": go_task.SYSTEM},
                 {"role": "user", "content": "Nothing to do yet: this is only a start-up check. Answer "
                                             '{"do":"wait","seconds":0.1}'}])
            self.log(kind="warm_up", ms=int((time.perf_counter() - t0) * 1000))
        except Exception as exc:  # noqa: BLE001 - a cold first step is slower, nothing more
            self.log(kind="warm_up", ms=int((time.perf_counter() - t0) * 1000), error=type(exc).__name__)

    def _log_the_pill(self) -> None:
        """Every note and state the pill shows is also a line in this session's voice.jsonl (Franco, 21 Dec:
        "I need everything, all the input and the output ... logged"). It stays on this computer."""
        note, state = self.ov.note, self.ov.state

        def logged_note(text, *a, **k):
            try:
                self.log(kind="pill", what="note", text=str(text)[:600])
            except Exception:  # noqa: BLE001 - the pill is shown whatever the log does
                pass
            return note(text, *a, **k)

        def logged_state(title, detail="", *a, **k):
            try:
                self.log(kind="pill", what="state", title=str(title)[:80], text=str(detail)[:300])
            except Exception:  # noqa: BLE001
                pass
            return state(title, detail, *a, **k)
        self.ov.note, self.ov.state = logged_note, logged_state

    def log(self, **row) -> None:
        row["ts"] = round(time.time(), 3)
        with self.lock:
            with (self.out / "voice.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, default=str) + "\n")

    def mute_myself(self, why: str, said: str) -> None:
        """Close the microphone without being asked, and say so on the strip."""
        self.ov.set_muted(True)
        self.log(kind="mute", on=True, by="auto", why=why)
        with self.lock:
            self.pieces, self.pieces_seconds = [], 0.0
        self.stray.reset()
        self.idle_state()
        self.ov.note(said + " Click the microphone or press Ctrl+Alt+M when you want me.", None, 12000)

    def not_request(self, seconds: float, why: str) -> bool:
        """Speech that was not for Mirx. True when that closed the microphone."""
        full = self.stray.add(seconds)
        self.log(kind="not_a_request", why=why, seconds=round(seconds, 1), in_a_row=self.stray.n)
        if full and not self.ov.muted:
            self.mute_myself(f"{self.stray.n} in a row not a request ({round(self.stray.s)} s of speech)",
                             "I muted myself: the last things I heard were not requests for me.")
            return True
        return False

    # ----- speech in -----

    def on_hearing(self, speaking: bool) -> None:
        self.hearing = speaking
        ring = getattr(self.ov, "mic", None)       # the ring on the microphone button: listening, and hearing you
        if ring is not None:
            ring(not self.ov.muted, speaking)
        warm = getattr(self.router, "warm_soon", None)
        if speaking and not self.ov.muted and warm is not None:
            try:                                   # after a pause the connection is opened again while he talks
                warm()
            except Exception:  # noqa: BLE001 - a keep-alive never stands in the way of hearing him
                pass
        if speaking and not self.busy.is_set():
            self.ov.state("Hearing you", " ".join(self.pieces)[-60:], "listening")

    def on_segment(self, pcm: bytes, t_end: float) -> None:
        """From the microphone thread: hand the segment to the worker so the microphone keeps being read."""
        self.transcribing += 1
        self.segments.put((pcm, t_end))

    def _segments_loop(self) -> None:
        while not self.quit.is_set():
            try:
                pcm, t_end = self.segments.get(timeout=0.3)
            except queue.Empty:
                continue
            try:
                self.process(pcm, t_end)
            finally:
                self.transcribing = max(0, self.transcribing - 1)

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
        text = res["text"]
        if is_noise(text, res["seconds"]):
            self.log(kind="noise", text=text, seconds=res["seconds"], stt_ms=res["ms"])
            if not self.pieces:
                self.idle_state()
            return
        self.last_activity = time.time()
        self.log(kind="piece", text=text, seconds=res["seconds"], stt_ms=res["ms"])
        kind, _arg = command_of(text)
        if kind in ("stop", "mute", "quit"):       # these act at once and are never joined to a sentence
            with self.lock:
                self.pieces = []
            self.handle(text, t_end=t_end, stt_ms=res["ms"], source="voice")
            return
        with self.lock:
            self.pieces.append(text)
            self.pieces_seconds += float(res["seconds"] or 0.0)
            self.pieces_at, self.pieces_t_end, self.pieces_stt = time.time(), t_end, res["ms"]
            long_one = too_long(self.pieces, self.pieces_seconds)
            if long_one:                           # a video, a call, narration: not a request, not sent
                seconds, self.pieces, self.pieces_seconds = self.pieces_seconds, [], 0.0
        if long_one:
            if not self.not_request(seconds, "long speech with no pause") and not self.busy.is_set():
                self.ov.note("That was a lot of speech with no pause. I take short requests.", None, 3000)
                self.idle_state()
            return
        if not self.busy.is_set():
            self.ov.state("Hearing you", " ".join(self.pieces)[-60:], "listening")

    def _pieces_loop(self) -> None:
        """Join the pieces of one sentence: act only after GRACE_S of quiet with nothing being transcribed."""
        while not self.quit.is_set():
            time.sleep(0.05)
            if not self.pieces or self.hearing or self.transcribing:
                continue
            if time.time() - self.pieces_at < GRACE_S:
                continue
            with self.lock:
                text, self.pieces = " ".join(self.pieces).strip(), []
                t_end, stt_ms = self.pieces_t_end, self.pieces_stt
                seconds, self.pieces_seconds = self.pieces_seconds, 0.0
            if text:
                self.handle(text, t_end=t_end, stt_ms=stt_ms, source="voice", seconds=seconds)

    # ----- what the words do -----

    def handle(self, text: str, t_end: float | None = None, stt_ms: int | None = None, source: str = "typed",
               seconds: float = 0.0) -> None:
        kind, arg = command_of(text)
        self.last_activity = time.time()
        self.log(kind="heard", text=text, command=kind, argument=arg, source=source, stt_ms=stt_ms,
                 since_speech_ms=int((time.time() - t_end) * 1000) if t_end else None)
        if kind == "none":
            return
        if kind in ("stop", "mute", "quit"):
            self.stray.reset()
        if kind == "stop":
            self.waiting = None
            if self.busy.is_set():
                self.ov.stop.set()
                if self.takeover is not None:
                    self.takeover.brake()          # a task (not a picture) ends through the same door as a touch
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
        if kind in ("remember", "forget") and self.remember(kind, arg) and not self.go_live:
            return                                 # said while it works, it goes into that work as well
        last = self.talk.about_the_last(text)
        if last and not self.busy.is_set():        # "no, that's the wrong one": the notes learn from it, and the
            self.learn(last["text"], last["res"], feedback=text)       # words are still looked at as a request
        if kind == "real" and arg == "off":
            self.real, self.real_said_off = False, True
            if self.agent is not None:
                self.agent.release_adopted()       # the windows it was working in are the person's again
            self.log(kind="real", on=False, by="voice")
            self.ov.note("Real desktop is off: I work only in windows I open myself.", None, 3500)
            self.idle_state()
            return
        if self.busy.is_set():
            p = self.pending
            if p is not None:                      # a question is open: these words are its answer
                p["words"] = text
                p["event"].set()
                return
            if self.go_live:                       # said while a goal is worked on: it goes into that goal
                with self.lock:
                    self.go_notes.append(text)
                if PUZZLED.search(text):           # "what are you doing?": the answer at once, no model
                    self.ov.note(f"I'm on: {self.go_status or 'looking at the screen'}. Say what to change, or stop."[:220],
                                 None, 6000)
                else:
                    self.ov.note(f"Added: {text}"[:200], None, 3000)
                return
            self.waiting = (text, t_end, stt_ms, source, seconds)   # the newest words are next
            self.ov.note(f"Next: {text}", None, 3000)
            threading.Thread(target=self.take_over, args=(text,), name="mirx-take-over", daemon=True).start()
            return
        self.busy.set()
        self.ov.note(f"Heard: {text}", None, 2500)
        threading.Thread(target=self.work, args=(text, t_end, stt_ms, source, seconds), daemon=True).start()

    def take_over(self, text: str) -> bool:
        """Words said while Mirx works take over, the way a hand on the mouse does - but only once it is
        clear that they are a request: a plain "draw ..." (no model call), or the model says so. Then the
        running task is stopped and these words run next. Anything else (talking about what it is doing,
        words nobody could classify) stops nothing and is looked at when the task ends, as before."""
        kind, _arg = command_of(text)
        want = None
        if kind in ("continue", "remember", "forget"):
            return False
        if kind not in ("draw", "window", "real"):
            try:
                got = self._interpret(text, self.picture["what"] if self.picture else self.drawing,
                                      f"voice-{self.count}-next")
            except Exception:  # noqa: BLE001 - no answer: nothing is interrupted
                got = {"action": "unknown"}
            if got.get("action") not in ("draw", "change", "task", "desktop", "go"):
                self.log(kind="take_over", text=text, took=False, why=str(got.get("action")))
                return False
            want = dict(got, by="auto")
        with self.lock:
            if not (self.busy.is_set() and self.waiting and self.waiting[0] == text):
                return False                       # the task ended meanwhile, or newer words replaced these
            if want is not None:
                self.decided[text] = want
            self.took_over = True
        self.log(kind="take_over", text=text, took=True, by="auto" if want else "grammar")
        self.ov.stop.set()
        if self.takeover is not None:
            self.takeover.brake()
        self.ov.state("Stopping", f"Next: {text}"[:70], "paused")
        return True

    def _interpret(self, text: str, picture: str | None, tid: str) -> dict:
        """One Nexus `auto` call. With real desktop off it is the same decision as ever (a picture, a change
        to it, a task for Notepad / Calculator / Paint, or nothing); once the person has turned real desktop
        on, real-desktop steps are among the answers."""
        if not (self.real_ready and self.real):
            return interpret(self.router, text, picture, task_id=tid)
        front = ""
        try:
            from mirx import window_cmd
            api = window_cmd.WinApi()
            w = window_cmd.pick_front(api.windows(), api.foreground())
            front = (api.label(w) or "an app window") if w else "the desktop"      # the program's name only
        except Exception:  # noqa: BLE001 - not known: the decision does not depend on it
            front = ""
        return interpret_real(self.router, text, picture, front or None, task_id=tid, before=self.talk.before(2))

    def _real_on(self, asked: bool = False) -> bool:
        """Real-desktop mode for this session: on already; or turned on now by "turn on real mode" (asked);
        or, only with MIRX_REAL_WORD=1, the person types the word now. Off while they said "turn off real mode"."""
        if self.real:
            return True
        if not self.real_ready or (self.real_said_off and not asked):
            return False
        if not self.real_word:
            self.real, self.real_said_off = True, False
            self.log(kind="real", on=True, by="voice")
            return True
        self.ov.state("Waiting for you", "type the word in the box", "paused")
        self.ov.note("That works on your real desktop. Type the word in the box to allow it for this session.",
                     None, 9000)
        ok = bool(self.ask_real())
        self.log(kind="real", on=ok, by="typed word" if ok else "no word typed")
        self.real = ok
        if ok:
            self.real_said_off = False
        return ok

    def decide(self, text: str, tid: str) -> dict:
        """What the words ask for. A plain "draw ..." with an empty canvas needs no model; everything else
        is one short `auto` call, with the grammar as the fallback when the model gives no answer."""
        kind, arg = command_of(text)
        if text in self.decided:                   # these words took over a running task: already decided
            return self.decided.pop(text)
        if kind == "window" and SYSTEM == "win32":   # minimize, maximize, restore, show the desktop: no model
            return {"action": "window", "what": arg, "by": "grammar"}
        if kind == "real":                         # "turn on real mode": the typed box, no model
            return {"action": "real", "what": arg, "by": "grammar"}
        if kind == "continue" and self.real_ready:   # go on with the job left open last
            return {"action": "go", "text": text.strip(), "resume": True, "by": "grammar"}
        if kind == "draw" and self.picture is None:
            return {"action": "draw", "what": arg, "by": "grammar"}
        if self.real_ready and self.real and SYSTEM == "win32":   # one plain command ("new tab"): no model call
            from mirx import desktop_cmd
            plan = desktop_cmd.quick_plan(text)
            if plan:
                return {"action": "desktop", "steps": plan, "by": "grammar"}
        if self.real_ready and self.real and is_goal(text):   # "go to Amazon and order ...": no deciding call
            return {"action": "go", "text": text.strip(), "by": "grammar"}
        got = self._interpret(text, self.picture["what"] if self.picture else None, tid)
        if got["action"] != "unknown":
            got["by"] = "auto"
            if got["action"] == "go":              # his own words are the request; how they were read stands beside them
                got["text"] = whole_request(text, got["text"])
            return got
        if kind == "draw":
            return {"action": "draw", "what": arg, "by": "grammar (no answer from auto)"}
        if len(text.split()) >= 3:
            return {"action": "go" if self.real_ready and self.real else "task", "text": text, "by": "grammar (no answer from auto)"}
        return {"action": "none", "by": "grammar (no answer from auto)"}

    @property
    def know(self):
        if self._notes is None:
            from mirx.know import Know
            self._notes = Know(learned=ROOT / "runs" / "know")
        return self._notes

    def remember(self, kind: str, words: str) -> bool:
        """"Remember that ..." and "forget what I told you about ...": kept or dropped on this computer, no model call.
        False when there was nothing to forget: the words are then a request like any other."""
        if kind == "remember":
            kept = self.know.remember(words)
            self.ov.note(f"I'll remember: {kept}"[:220] if kept else "I don't keep that: it looks like a password, a card number or a way around "
                         "your yes.", None, 4500)
        else:
            gone = self.know.unremember(words)
            if not gone:
                return False
            self.ov.note(f"Forgotten: {'; '.join(gone)}"[:220], None, 4500)
        self.log(kind=kind, done=True)
        return True

    def learn(self, text: str, res: dict, feedback: str = "") -> None:
        """After a job, beside the next one: what it showed about the places it worked in goes into the notes on this
        computer (src/mirx/know.py). His own words about the result count most."""
        if os.environ.get("MIRX_LEARN", "1") == "0" or len([r for r in res.get("steps") or [] if r.get("do") not in ("done", "cannot", "ask")]) < 3:
            return

        def go() -> None:
            try:
                from mirx import go_task
                changed = self.know.learn(text, res, go_task.model_caller(self.router, task_id="notes"), feedback=feedback)
                self.log(kind="learned", places=len(changed), notes=sum(len(v) for v in changed.values()), from_his_words=bool(feedback))
            except Exception as exc:  # noqa: BLE001 - notes are a help, never a reason to fail
                self.log(kind="learned", error=type(exc).__name__)
        threading.Thread(target=go, name="mirx-notes", daemon=True).start()

    def _sight(self):
        if self.sight is None:
            from mirx import see
            self.sight = see.sight()
        return self.sight

    def _wait_answer(self, pending: dict, seconds: float) -> None:
        end = time.time() + seconds
        while time.time() < end and not pending["event"].is_set() and not self.ov.stop.is_set() and not self.quit.is_set():
            pending["event"].wait(0.2)

    def _ask_yes(self, question: str, kind: str) -> bool:
        """The person's yes for ONE step that pays, sends or deletes: a click on the button under the pill, or
        the words (go_task.is_yes: for a payment "yes" alone is not enough). Anything else, a stop, or a
        minute with no answer is a no. No setting, file or program answers this for the person."""
        from mirx import go_task
        label, words = {"pay": ("Yes, place the order", '"place the order"'), "send": ("Yes, send it", '"yes, send it"'),
                        "delete": ("Yes, delete it", '"yes, delete it"')}.get(kind, ("Yes, do it", '"yes, do it"'))
        pending = {"kind": kind, "event": threading.Event(), "words": None, "button": None}
        self.pending = pending
        self.ov.state("Waiting for you", question[:78], "paused")
        self.ov.chips([{"id": "yes", "text": label}, {"id": "no", "text": "No"}])
        self.ov.note(f"{question} Click the button or say {words}. Anything else is no.", None, 60000)
        t_end, explained = time.time() + 60.0, 0
        while True:
            self._wait_answer(pending, max(0.0, t_end - time.time()))
            heard = str(pending["words"] or "")
            if (pending["button"] is None and heard and explained < 2 and PUZZLED.search(heard)
                    and not go_task.NO.search(heard) and not go_task.is_yes(heard, kind)):
                explained += 1                      # "what are you waiting on?" is not a no: say it again, plainly
                self.log(kind="asked_again", what=kind, question=question[:300], heard=heard[:300])
                self.ov.note(f"I'm waiting for your yes to one thing: {question} Click the button or say {words}. "
                             f"Say no to stop.", None, 60000)
                pending["words"] = None
                pending["event"].clear()
                t_end = max(t_end, time.time() + 30.0)
                continue
            break
        self.pending = None
        self.ov.chips([])
        if pending["button"] is not None:
            yes, by = pending["button"] == "yes", "button"
        elif pending["words"]:
            yes, by = go_task.is_yes(pending["words"], kind), "voice"
        else:
            yes, by = False, "nobody"
        self.log(kind="asked", what=kind, yes=bool(yes), by=by, question=question[:300],
                 heard=str(pending["words"] or "")[:300])
        if self.takeover is not None:
            time.sleep(0.3)                             # the click on the button is not a takeover
            self.takeover.clear()
        self.ov.state("Working" if yes else "Stopping", "", "working" if yes else "paused")
        return bool(yes)

    def _ask_words(self, question: str) -> str:
        """A question only the person can answer, or a thing only they may do (signing in). Their next words
        are the answer; five minutes with none is no answer."""
        pending = {"kind": "words", "event": threading.Event(), "words": None, "button": None}
        self.pending = pending
        self.ov.state("Waiting for you", question[:78], "paused")
        self.ov.note(question[:215], None, 300000)
        self._wait_answer(pending, 300.0)
        self.pending = None
        words = str(pending["words"] or "")
        self.log(kind="asked", what="question", answered=bool(words), question=question[:300], heard=words[:300])
        if self.takeover is not None:
            time.sleep(0.3)                             # what the person typed meanwhile is not a takeover
            self.takeover.clear()
        if words:
            self.ov.state("Working", "", "working")
        return words

    def _go(self, goal: str, tid: str, t_end: float | None, resume: bool = False) -> dict:
        """A goal that needs the screen: looked at and worked on step by step (src/mirx/go_task.py) in whatever window
        is in front, a long one part by part (src/mirx/workflow.py). `resume`: go on with the job left open last.
        Returns the fields of the result row."""
        from mirx import go_task, workflow
        work = workflow.load(self.work_file) if resume else None
        if resume and work is None:
            self.ov.note("There is nothing left open to go on with.", None, 4000)
            return {"ok": True, "state": "nothing to continue"}
        goal = work["goal"] if work else goal
        from mirx.agents.guards import TakeoverWatch
        from mirx.policy import Policy
        if self.takeover is None:
            self.takeover = TakeoverWatch().start()
        sight = self._sight()
        time.sleep(0.25)                                # the key that closed the box is not a takeover
        self.takeover.clear()
        self.ov.stop.clear()
        with self.lock:
            self.go_notes = []
        first: dict = {}

        def on_step(step: dict) -> None:
            if step.get("do") not in ("done", "cannot", "ask"):
                first.setdefault("t", time.time())
            self.go_status = str(step.get("step") or "")[:120]
            self.ov.state("Working", str(step.get("step") or "")[:70], "working")

        trace_file = self.out / f"go-{self.count}-trace.jsonl"

        def trace(n: int, shown: str, answer: str) -> None:
            """What the model was shown at each step and what it answered, whole: this session's own folder only."""
            try:
                with trace_file.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps({"n": n, "ts": round(time.time(), 3), "shown": shown, "answer": answer},
                                        default=str) + "\n")
            except OSError:
                pass

        def on_slow(text: str) -> None:
            self.log(kind="check_in", task=tid, text=text)
            self.ov.note(text[:220], None, 15000)

        def on_part(i: int, n: int, words: str) -> None:
            self.log(kind="part", task=tid, part=i, of=n)
            self.ov.note(f"Part {i} of {n}: {words}"[:220], None, 9000)

        def notes() -> list[str]:
            with self.lock:
                out, self.go_notes = self.go_notes, []
            return out

        self.go_live = True
        self.ov.state("Looking", "at the screen", "thinking")
        t0 = time.perf_counter()
        try:
            res = workflow.carry_out(goal, sight, go_task.model_caller(self.router, task_id=tid), work=work, state_file=self.work_file,
                                     on_part=on_part, confirm=self._ask_yes, ask=self._ask_words, notes=notes,
                                     stop=lambda: self.ov.stop.is_set() or self.takeover.touched() or self.quit.is_set(),
                                     on_step=on_step, policy=Policy.load(), trace=trace, on_slow=on_slow, know=self.know,
                                     now=time.strftime("%A, %B %d, %Y, %I:%M %p"), before=self.talk.before())
            if res["say"].startswith("Paused: you took"):   # the Mac's own hands-off watch saw it (the body's)
                res["state"] = "paused_by_user"
        finally:
            self.go_live = False
            self.pending = None
            self.ov.chips([])
        ms = int((time.perf_counter() - t0) * 1000)
        state, say = res["state"], res["say"]
        if state == "stopped" and not self.ov.stop.is_set() and self.takeover.touched():
            state, say = "paused_by_user", "Paused: you took the mouse or keyboard."
        if state == "paused_by_user":
            try:
                sight.begin()                           # the body's own watch starts clean for the next request
            except Exception:  # noqa: BLE001
                pass
        ok = state == "done"
        self.talk.add(goal, state, say, {"steps": res["steps"], "state": state, "say": say})
        if state not in ("stopped", "paused_by_user"):
            self.learn(goal, res)
        if not ok and workflow.load(self.work_file) is not None and "continue" not in say.lower() and state in ("stopped", "paused_by_user", "time", "partly", "stuck"):
            say = f"{say[:170]} Say continue to go on with it."
        kinds: dict[str, int] = {}
        for r in res["steps"]:
            kinds[r["do"]] = kinds.get(r["do"], 0) + 1
        did = ", ".join(f"{k} x{n}" if n > 1 else k for k, n in kinds.items())      # kinds of steps: no page text
        try:                                            # the whole result stays in this session's own folder
            (self.out / f"go-{self.count}.json").write_text(json.dumps(res, indent=1, default=str), encoding="utf-8")
        except OSError:
            pass
        self.led.record(kind="action", command=f"go: {did or 'nothing'}", latency_ms=ms,
                        note=("done" if ok else state) + "; real desktop, step by step")
        self.log(kind="go", task=tid, state=state, steps=len(res["steps"]), seconds=res["seconds"],
                 added=len(res.get("added") or []), last_saw=res.get("last_saw"),
                 trouble=[{k: t[k] for k in ("stage", "code", "steps")} for t in res.get("trouble") or []])
        self.ov.note(say[:220], None, 9000 if ok else 7000)
        return {"ok": ok, "state": "done" if ok else state, "steps": len(res["steps"]), "did": did, "go_ms": ms,
                "first_action_s": round(first["t"] - t_end, 2) if first.get("t") and t_end else None}

    @staticmethod
    def here(want: dict, text: str, system: str | None = None) -> dict:
        """What this system can do with the decision. Blind desktop steps, window commands and the three sandbox
        apps are the Windows parts; on a Mac or on Linux the same words are a goal for the eyes and hands
        (src/mirx/see_mac.py, see_linux.py), and a picture in Paint is something this system cannot do."""
        if (system or SYSTEM) == "win32":
            return want
        if want.get("action") in ("desktop", "task", "window"):
            return {"action": "go", "text": text, "by": want.get("by")}
        if want.get("action") in ("draw", "change"):
            return {"action": "cannot", "why": "Drawing a picture works on the Windows laptop only, for now.",
                    "by": want.get("by")}
        return want

    def _agent(self):
        from mirx.agents.guards import TakeoverWatch
        from mirx.agents.windows import WindowsAgent
        if self.agent is None:
            self.agent = WindowsAgent()
        if self.takeover is None:
            self.takeover = TakeoverWatch().start()
        return self.agent

    def work(self, text: str, t_end: float | None, stt_ms: int | None, source: str = "typed",
             seconds: float = 0.0) -> None:
        self.count += 1
        tid = f"voice-{self.count}"
        row = {"task": tid, "text": text, "stt_ms": stt_ms}
        try:
            self.ov.stop.clear()
            self.took_over = False
            self.ov.state("Thinking", text, "thinking")
            want = self.here(self.decide(text, tid), text)
            plan = ""
            if want["action"] == "desktop":
                from mirx import desktop_cmd
                plan = desktop_cmd.describe(want["steps"])
            row.update(command=want["action"], decided_by=want.get("by"),
                       argument=want.get("what") or want.get("text") or plan or want.get("why") or want.get("say"))
            self.log(kind="decided", task=tid, **{k: v for k, v in want.items() if k != "steps"},
                     **({"plan": plan} if plan else {}))
            if self.hear_only:
                self.ov.note(f"Heard: {text}  ->  {want['action']} "
                             f"{want.get('what') or want.get('text') or plan or want.get('why') or want.get('say') or ''}".strip(), None, 4000)
                row["ok"] = True
            elif want["action"] == "cannot":
                self.stray.reset()
                self.ov.note(("I can't do that yet: " + (want.get("why") or "it needs reading the screen."))[:200],
                             None, 6000)
                row.update(ok=False, state="cannot", error=want.get("why"))
            elif want["action"] == "answer":               # nothing to look up and nothing to do: said at once
                self.stray.reset()
                self.ov.note(want["say"][:220], None, 9000)
                self.talk.add(text, "done", want["say"])
                row.update(ok=True, state="answered")
            elif want["action"] == "real":
                self.stray.reset()
                ok = self._real_on(asked=True)
                self.ov.note("Real desktop is on. Say \"turn off real mode\" to end it." if ok
                             else "Real desktop stays off.", None, 5000)
                row.update(ok=ok, state="real on" if ok else "real off")
            elif want["action"] == "desktop":
                self.stray.reset()
                from mirx.agents.guards import TakeoverWatch
                from mirx.policy import Policy
                if not self._real_on():
                    self.ov.note("Real desktop stays off, so I did not do that.", None, 5000)
                    row.update(ok=False, state="refused: real desktop is off")
                else:
                    if self.takeover is None:
                        self.takeover = TakeoverWatch().start()
                    time.sleep(0.25)                            # the key that closed the box is not a takeover
                    self.takeover.clear()
                    self.ov.stop.clear()
                    t0 = time.perf_counter()
                    first: dict = {}

                    def on_step(step: dict) -> None:
                        first.setdefault("t", time.time())
                        self.ov.state("Working", desktop_cmd.describe([step])[:70], "working")

                    res = desktop_cmd.run_steps(want["steps"], Policy.load(), on_step=on_step,
                                                stop=lambda: self.ov.stop.is_set() or self.takeover.touched())
                    ms = int((time.perf_counter() - t0) * 1000)
                    did = desktop_cmd.describe(res.get("done") or [])
                    self.led.record(kind="action", command=f"desktop: {did or 'nothing'}", latency_ms=ms,
                                    note=("done" if res.get("ok") else f"stopped: {res.get('why')}") + "; real desktop")
                    row.update(ok=bool(res.get("ok")), steps=len(res.get("done") or []), did=did, desktop_ms=ms,
                               error=None if res.get("ok") else res.get("why"),
                               first_action_s=round(first["t"] - t_end, 2) if first.get("t") and t_end else None)
                    self.ov.note(str(res.get("said") or "")[:200], None, 5000)
            elif want["action"] == "go":
                self.stray.reset()
                if not self._real_on():
                    self.ov.note("Real desktop stays off, so I did not do that.", None, 5000)
                    row.update(ok=False, state="refused: real desktop is off")
                else:
                    row.update(self._go(want["text"], tid, t_end, resume=bool(want.get("resume"))))
            elif want["action"] == "none":
                if not (source == "voice" and self.not_request(seconds, "not a request")):
                    self.ov.note(f"Heard: {text[-80:]}  (not a request)", None, 2500)
                row["ok"] = True
            elif want["action"] == "window":
                self.stray.reset()
                from mirx import window_cmd
                t0 = time.perf_counter()
                res = window_cmd.run(want["what"])
                ms = int((time.perf_counter() - t0) * 1000)
                self.led.record(kind="action", command=f"window {want['what']}", latency_ms=ms,
                                note=f"{'done' if res.get('ok') else 'not done'}: {res.get('app') or 'a window'}; "
                                     f"window state only, nothing inside it")
                row.update(ok=bool(res.get("ok")), app=res.get("app") or None, window_ms=ms,
                           error=None if res.get("ok") else res.get("why"),
                           first_action_s=round(time.time() - t_end, 2) if t_end else None)
                self.ov.note(str(res.get("said") or "")[:200], None, 4000)
            elif want["action"] in ("draw", "change"):
                self.stray.reset()
                from mirx.sketch_run import draw_in_paint
                agent = self._agent()
                self.takeover.clear()
                change = want["what"] if (want["action"] == "change" and self.picture) else None
                what = f"{self.picture['what']}; {change}" if change else want["what"]
                self.drawing = what
                res = draw_in_paint(self.router, agent, what, self.out / f"draw-{self.count}", overlay=self.ov,
                                    task_id=tid, takeover=self.takeover, t_request=t_end or time.time(),
                                    base_lines=self.picture["lines"] if change else None, change=change,
                                    close_first=self.paint_hwnd)
                self.paint_hwnd = res.get("hwnd")
                self.drawing = None
                if res.get("plan_lines") and (res.get("ok") or self.took_over):
                    # finished, or stopped for the next words: those may be a change to this very picture
                    self.picture = {"what": what, "lines": res["plan_lines"]}
                elif res.get("hwnd"):
                    self.picture = None                         # a new, unfinished canvas is on screen
                row.update(ok=res.get("ok"), total_s=res.get("total_s"), first_stroke_s=res.get("first_stroke_s"),
                           plan_s=res.get("plan_s"), draw_s=res.get("draw_s"), served=res.get("served"),
                           error=res.get("error"), final=res.get("final"), what=what)
                c = res.get("canvas_on_screen")                  # beside the picture, never on it
                self.ov.note(res.get("summary", ""), (c[0] + c[2] + 16, c[1] + c[3] - 60) if c else None, 7000)
            else:
                self.stray.reset()
                from mirx.executor import run_task
                from mirx.planner import make_planner
                from mirx.policy import Policy
                agent = self._agent()
                self.takeover.clear()
                timing: dict = {}

                def on_step(step: dict) -> None:
                    if step.get("kind") == "action" and step.get("command"):
                        self.ov.state("Working", str(step["command"])[:70], "working")

                out = run_task(want["text"], agent, make_planner(self.router, task_id=tid, desktop="windows"),
                               Policy.load(), self.led, dry_run=False, task_id=tid, max_steps=60, max_rounds=20,
                               timing=timing, t_submit=t_end, takeover=self.takeover, on_step=on_step)
                first = timing.get("t_first_action")
                row.update(ok=bool(out.get("success")), state=out.get("state"), blocked=out.get("blocked"),
                           steps=len(out.get("executed") or []),
                           first_action_s=round(first - t_end, 2) if first and t_end else None)
                said = {"done": "Done.", "paused_by_user": "Paused: you took the mouse or keyboard.",
                        "blocked": f"Could not do that: {out.get('blocked') or 'blocked'}"}.get(out.get("state"), "Done.")
                if out.get("state") == "paused_by_user" and self.ov.stop.is_set():
                    said = "Stopped."                           # by the word or the button, not by a touch
                if out.get("state") == "blocked" and self.real_ready and not self.real:
                    said = (said[:120] + ' Outside Notepad, Calculator and Paint I need real mode: say "turn on '
                            'real mode".')
                self.ov.note(said[:200], None, 5000)
        except Exception as exc:  # noqa: BLE001 - one line on the strip, then back to listening
            row.update(ok=False, error=f"{type(exc).__name__}: {exc}"[:300])
            self.ov.note(plain_error(exc), None, 8000)
        finally:
            self.log(kind="result", **row)
            self.results.append(row)
            self.report()
            self.busy.clear()
            self.last_activity = time.time()
            self.idle_state()
            nxt, self.waiting = self.waiting, None
            if nxt is not None and not self.quit.is_set():
                self.handle(*nxt)

    def wait_idle(self, limit: float = 300.0) -> None:
        end = time.time() + limit
        time.sleep(GRACE_S + 0.4)
        while (self.busy.is_set() or self.pieces or self.waiting) and time.time() < end:
            time.sleep(0.2)

    def report(self, final: bool = False) -> dict | None:
        """The session's report (src/mirx/session_report.py): what was asked, what was done, where it got stuck
        and why. Rewritten after every request, so a pill that is closed hard still leaves one; when Mirx
        closes it is finished and, only if MIRX_REPORT_SEND says so, sent to the owner's collector."""
        try:
            from mirx import session_report
            if final:
                res = session_report.finish(self.out)
                self.log(kind="report", sent=res["sent"], why=res["why"], **res["report"]["counts"])
                return res
            return {"report": session_report.write(self.out)}
        except Exception as exc:  # noqa: BLE001 - the report must never be the thing that breaks a session
            self.log(kind="report_error", error=f"{type(exc).__name__}: {exc}"[:200])
            return None

    def close(self, linger: float = 0.0) -> None:
        if not self.quit.is_set() and self.count:
            res = self.report(final=True)
            if res:
                from mirx import session_report
                line = session_report.one_line(res["report"])
                if line:
                    self.ov.note(line + (" Sent to you." if res.get("sent") else ""), None, 3500)
                    linger = max(linger, 2.5)
        if linger > 0:
            time.sleep(linger)
        self.quit.set()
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


def keep_listening(bar, listener) -> bool:
    """The --listen loop stays until the pill's X (bar.ov.quit) or the word quit (bar.quit) or the listener
    thread is gone. It does NOT end because the pill could not start or has died (M-83: on the Mac the pill was
    not started at all, so the loop left the moment it printed READY); the microphone is retried by the listener
    and never ends it."""
    return not bar.quit.is_set() and not bar.ov.quit.is_set() and listener.is_alive()


GOAL_START = re.compile(
    r"(?i)^(?:(?:ok(?:ay)?|um+|uh+|hey|so|now|alright|all right|and|then|please|mirx|yeah|yes)[,.!]?\s+)*"
    r"(?:(?:can|could|would|will) you\s+|please\s+|i (?:want|need) you to\s+)?"
    r"(?:go (?:to|on|back to|over to)|search(?: for)?|find|look up|order|buy|get me|add|check ?out|put)\b")
GOAL_PLACE = re.compile(r"(?i)\b(amazon|ebay|walmart|target|best ?buy|youtube|wikipedia|etsy|costco|facebook|"
                        r"marketplace|craigslist|offerup|zillow|reddit|google maps|"
                        r"[a-z0-9-]+(?:\.| dot )(?:com|org|net|io|co)|cart|check ?out)\b")


PUZZLED = re.compile(r"(?i)(\?\s*$|\bwhat (?:are|is) (?:you|it) (?:doing|waiting|waiting on|waiting for)\b|"
                     r"\bwhat(?:'s| is) (?:going on|happening|wrong|the hold ?up)\b|\bwhy (?:are|is|did) (?:you|it)\b|"
                     r"\bare you (?:stuck|there|working)\b|\bhello\b|\bwhat now\b)")


def is_goal(text: str) -> bool:
    """Words that plainly ask for work on a website ("go to Amazon and order a screen protector"): they go to
    the goal loop at once, without the call that decides what the words are. The verb has to open the sentence,
    so a remark that only mentions a site ("I was on Amazon yesterday") is still decided by the model."""
    t = str(text or "").strip()
    return bool(t) and len(t.split()) <= 45 and bool(GOAL_START.match(t)) and bool(GOAL_PLACE.search(t))


NO_KEY = (f"No Fireworks key: Mirx can hear you and cannot decide anything. Put FIREWORKS_API_KEY=... in "
          f"{ROOT / '.env'} and start Mirx again.")


def plain_error(exc: BaseException) -> str:
    """One line for the pill that says what is wrong and what to do, never only the error's class name."""
    text = str(exc)
    if "FIREWORKS_API_KEY" in text:
        return NO_KEY
    name = type(exc).__name__
    if name in ("AuthenticationError", "PermissionDeniedError"):
        return "Fireworks refused the key in .env. Check FIREWORKS_API_KEY and start Mirx again."
    if name in ("APIConnectionError", "APITimeoutError", "ConnectError", "TimeoutError"):
        return "Could not reach Fireworks: check the internet connection, then say it again."
    if name == "RateLimitError":
        return "Fireworks is limiting requests right now. Wait a moment and say it again."
    return f"Could not do that ({name}: {text[:90]})."


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--listen", action="store_true", help="start with the microphone on (default: muted)")
    ap.add_argument("--say", action="append", default=[], help="a typed command; repeat for several in a row")
    ap.add_argument("--wav", action="append", default=[], help="a 16 kHz mono 16-bit recording; repeat for pieces")
    ap.add_argument("--hear-only", action="store_true", help="show what would be done, do nothing")
    ap.add_argument("--as-real", action="store_true",
                    help="with --hear-only: decide as if real desktop were on (still nothing is done)")
    ap.add_argument("--mic-check", action="store_true")
    ap.add_argument("--keep", type=float, default=6.0, help="seconds the result stays on screen (--say / --wav)")
    ap.add_argument("--idle-minutes", type=float, default=10.0,
                    help="mute after this long with the microphone open and nothing said")
    ap.add_argument("--automute", type=int, default=int(os.environ.get("MIRX_AUTOMUTE", "3") or 3),
                    help="mute after this many things in a row that were not requests (0: never)")
    args = ap.parse_args()
    load_dotenv()
    no_key = not os.environ.get("FIREWORKS_API_KEY")

    if args.mic_check:
        rows = device_levels(1.5)
        chosen = pick_device()
        print("MIC " + json.dumps({"devices": rows, "using": "the default device" if chosen is None else chosen}), flush=True)
        return 0 if rows else 1

    if sys.platform == "win32":                    # the main thread keeps COM alive for the threads that read
        try:                                       # the screen (src/mirx/see_win.py)
            from mirx import see_win
            see_win.com_here()
        except Exception:  # noqa: BLE001 - without it the first look switches COM on itself
            pass
    bar = VoiceBar(listen=args.listen, hear_only=args.hear_only, idle_minutes=args.idle_minutes,
                   automute=args.automute)
    if args.as_real and args.hear_only:            # a look at the decisions only: hear-only never acts
        bar.real = True
    try:
        from mirx import session_report, voice_local
        ears = (f"{voice_local.local_engine()} (local)" if stt_backend() in ("local", "parakeet", "whisper")
                else f"{stt_backend()} (hosted)")
        bar.log(kind="session", mirx=session_report.version(), os=f"{platform.system()} {platform.release()}",
                ears=ears, hear_only=bool(args.hear_only), typed=bool(args.say), listen=bool(args.listen))
        threading.Thread(target=session_report.send_pending, args=(ROOT / "runs" / "voice",), daemon=True).start()
        bar.log(kind="preflight", key=not no_key, env_file=(ROOT / ".env").exists())
        if no_key and not args.hear_only:              # said before the first request, not after it failed
            bar.ov.note(NO_KEY, None, 20000)
            print("ERROR " + NO_KEY, flush=True)
        if stt_backend() in ("local", "parakeet", "whisper") and not args.say:
            bar.ov.state("Loading", "the speech model (first time: a download)", "thinking")
            t0 = time.time()
            try:
                load_local()
            except Exception as exc:  # noqa: BLE001 - without it Mirx cannot hear: say so and end
                why = f"{type(exc).__name__}: {exc}"[:300]
                bar.log(kind="stt_model_error", error=why)
                bar.ov.state("I can't hear you", "the speech model did not load", "error")
                print("ERROR I can't hear you: the speech model did not load. " + why, flush=True)
                bar.close(linger=5.0)
                return 2
            bar.log(kind="stt_model_loaded", seconds=round(time.time() - t0, 2), ears=voice_local._local.get("name"),
                    whisper_took_over=voice_local._parakeet_off.get("why"))
            bar.idle_state()
        if not (args.say or args.wav or args.hear_only):        # the model is ready before the first words
            threading.Thread(target=bar.warm_model, name="mirx-warm-up", daemon=True).start()
        if args.say or args.wav:
            bar.ov.set_muted(False)
            for path in args.wav:                       # pieces of speech, one after the other: they are joined
                bar.process(read_wav(path), time.time())
                time.sleep(0.25)
            if args.wav:
                bar.wait_idle()
            for text in args.say:                       # typed requests, one after the other
                bar.handle(text, t_end=time.time(), source="typed")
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
            # peak and noise are loudness only; starts / short say whether sound was taken for speech at all
            bar.log(kind="mic", peak=peak, noise=noise, floor=listener.seg.floor, starts=listener.seg.starts,
                    short=listener.seg.short)
            quiet["n"] = quiet["n"] + 1 if peak < 3 else 0
            if quiet["n"] == 6 and not bar.busy.is_set():        # thirty seconds with no sound at all
                names = input_devices()
                bar.ov.note("No sound at all from the microphone for 30 s. If you are speaking, check the laptop's "
                            "mic mute key or which recording device Windows uses"
                            + (f" ({', '.join(names)})." if names else "."), None, 8000)

        listener = Listener(bar.on_segment, is_muted=lambda: bar.ov.muted, on_hearing=bar.on_hearing,
                            on_error=mic_error, on_level=mic_level, device=pick_device())
        listener.start()
        print("READY " + json.dumps({"muted": bar.ov.muted, "log": str(bar.out)}), flush=True)
        while keep_listening(bar, listener):
            time.sleep(0.25)
            if not bar.busy.is_set() and not bar.ov.muted and time.time() - bar.last_activity > bar.idle_s:
                bar.mute_myself("nothing said", f"Muted: nothing was said for {round(bar.idle_s / 60)} minutes.")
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
