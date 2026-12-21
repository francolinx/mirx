"""The Mirx bar on a Mac: what it does, without the drawing.

`scripts/mac/mirx_bar.py` draws the bar with AppKit (a floating panel that does not take the front spot when a
button on it is clicked) and hands every click and every timer tick to the `Bar` class here. Nothing in this
file touches macOS, so the whole of the bar's behaviour is tested off a Mac.

The one thing the bar has to get right: the game player sends its swipes only while iPhone Mirroring is the
front app. So a click on Play first makes sure of that. If the phone window is in front already, the set starts
at once. If it is not, the bar tries the ways macOS has for bringing an app forward, one after the other, and if
none of them is honoured it says so ON THE BAR and waits for one click on iPhone Mirroring in the Dock.
"""
from __future__ import annotations

import re
import time

PHONE = "com.apple.ScreenContinuity"            # iPhone Mirroring
# "open" asks LaunchServices, which macOS 27 honours from a background process (the Mac session measured 0.06 s);
# NSRunningApplication.activate, the first thing one would try, is ignored there.
WAYS = ("open", "handoff", "accessibility", "activate")
STEP_S = 0.8                                    # how long each way gets before the next is tried
ASK_S = 60.0                                    # how long the bar waits for the click in the Dock

IDLE, FRONTING, RUNNING = "idle", "fronting", "running"

TEXT_IDLE = "iPhone Mirroring must be open on the game."
TEXT_FRONTING = "Bringing iPhone Mirroring to the front."
TEXT_ASK = "Click iPhone Mirroring in the Dock. The set starts when it is in front."
TEXT_RUNNING = "Playing a set of {n}. Take the mouse and it waits."
TEXT_LOOP = "Playing, set {k}. It keeps going until you click Stop."
TEXT_HANDS = "Take your hand off the mouse. It goes on when the mouse is still."
QUICK_S = 3.0                                   # a set that is over sooner than this did not really play


def parse_bundle(text: str) -> str:
    """The bundle id in what `lsappinfo info -only bundleid <ASN>` prints. Some macOS versions print the one
    line `"CFBundleIdentifier"="com.apple.Terminal"`; others add lines of `[ NULL ]` around it."""
    m = re.search(r'(?:CFBundleIdentifier|bundleID)"?\s*=\s*"([^"]+)"', text or "", re.I)
    if m:
        return m.group(1)
    m = re.search(r'^\s*"?([A-Za-z0-9-]+(?:\.[A-Za-z0-9_-]+)+)"?\s*$', text or "", re.M)
    return m.group(1) if m else ""


def why_it_ended(log_text: str, code: int | None) -> tuple[str, str]:
    """(outcome, words) of a finished set, from what the player printed. outcome: done | failed."""
    lines = [ln.strip() for ln in (log_text or "").splitlines() if ln.strip()]
    bad = [ln for ln in lines if re.match(r"^(FAIL|refused|ERROR|Traceback)", ln)]
    if bad:
        if bad[-1].startswith("Traceback"):          # the error itself is the last line of a traceback, with its place
            place = next((ln for ln in reversed(lines) if ln.startswith("File ")), "")
            return "failed", (lines[-1] + (f"  [{place}]" if place else ""))[:300]
        return "failed", bad[-1][:200]
    if code not in (0, None):
        return "failed", (lines[-1][:200] if lines else f"it stopped with code {code}")
    return "done", (lines[-1][:200] if lines else "the set is over")


def reason_code(words: str) -> str:
    """A short code for a reason line, for a report that carries no free text."""
    w = (words or "").lower()
    for needle, code in (("not the front app", "not_front"), ("no iphone mirroring window", "no_phone_window"),
                         ("refused", "refused"), ("traceback", "crash"), ("permission", "permission"),
                         ("not in front", "not_front"), ("stopped by you", "stopped")):
        if needle in w:
            return code
    m = re.match(r"^([A-Z][A-Za-z]+(?:Error|Exception))", words or "")
    return m.group(1) if m else ("failed" if w else "")


class Bar:
    """The bar's behaviour. The caller gives it four things it can do on the Mac:

    front()        -> the bundle id of the app in front now
    bring(way)     -> try one way of bringing iPhone Mirroring forward (never raises)
    start()        -> start the player; returns a handle with poll() -> exit code or None, and stop()
    read_log()     -> everything the player has printed so far
    """

    def __init__(self, *, front, bring, start, read_log, on_event=None, clock=time.time, runs: int = 3,
                 ways: tuple = WAYS, loop: bool = False):
        self.front, self.bring, self.start, self.read_log = front, bring, start, read_log
        self.on_event = on_event or (lambda ev: None)
        self.clock, self.runs, self.ways = clock, runs, tuple(ways)
        self.loop = loop                        # True: set after set, until Stop or a set that fails
        self.sets = 0                           # sets finished since Play was clicked
        self.quick = 0                          # sets in a row that were over at once
        self.last = ""                          # the last set's own last line (its scores)
        self.state = IDLE
        self.status = TEXT_IDLE
        self.mood = "idle"                      # idle | busy | ask | ok | bad: the colour of the status line
        self.since = 0.0
        self.tried: list[tuple[str, float]] = []
        self.front_by = ""
        self.proc = None
        self.started = 0.0
        self.stopping = False

    # ---- what the buttons do ----
    def press_play(self) -> None:
        if self.state != IDLE:
            return
        self.since, self.tried, self.front_by, self.stopping = self.clock(), [], "", False
        self.sets, self.quick, self.last = 0, 0, ""
        if self.front() == PHONE:
            self.front_by = "it was in front"
            self._start()
            return
        self.state, self.status, self.mood = FRONTING, TEXT_FRONTING, "busy"
        self._try_next()

    def press_stop(self) -> None:
        if self.state == FRONTING:
            self._end("stopped", "stopped by you before it started")
        elif self.state == RUNNING and self.proc is not None:
            self.stopping = True
            try:
                self.proc.stop()
            except Exception:  # noqa: BLE001
                pass

    def play_label(self) -> str:
        return "Start" if self.state == IDLE else "Stop"

    # ---- the timer ----
    def tick(self) -> None:
        if self.state == FRONTING:
            now = self.clock()
            if self.front() == PHONE:
                last = self.tried[-1] if self.tried else None
                self.front_by = last[0] if last and now - last[1] <= STEP_S + 0.5 else "your click"
                self._start()
                return
            waited = now - self.since
            if len(self.tried) < len(self.ways) and waited >= len(self.tried) * STEP_S:
                self._try_next()
            elif len(self.tried) >= len(self.ways) and waited >= len(self.ways) * STEP_S:
                self.status, self.mood = TEXT_ASK, "ask"
            if waited > ASK_S:
                self._end("not started", "iPhone Mirroring was not in front, so nothing was started")
        elif self.state == RUNNING and self.proc is not None:
            code = self.proc.poll()
            if code is None:
                log = self.read_log()
                tail = next((ln for ln in reversed(log.splitlines()) if ln.strip()), "")
                if "you have the mouse" in tail.lower():
                    self.status, self.mood = TEXT_HANDS, "ask"
                else:
                    self.status, self.mood = self._playing(), "busy"
                return
            outcome, words = why_it_ended(self.read_log(), code)
            if self.stopping:
                outcome, words = "stopped", "stopped by you"
            took = self.clock() - self.started
            if self.loop and outcome == "done":
                self.quick = self.quick + 1 if took < QUICK_S else 0
                if self.quick >= 2:
                    self._end("failed", "the player ended at once, twice in a row", code)
                    return
                self.sets, self.last = self.sets + 1, words
                self._report("done", words, code, took)
                self._start()                   # the next set; the player brings the phone forward itself if it must
                return
            self._end(outcome, words, code)

    # ---- inside ----
    def _try_next(self) -> None:
        way = self.ways[len(self.tried)]
        self.tried.append((way, self.clock()))
        try:
            self.bring(way)
        except Exception:  # noqa: BLE001 - a way that fails is only a way that did not work
            pass

    def _start(self) -> None:
        try:
            self.proc = self.start()
        except Exception as exc:  # noqa: BLE001
            self.proc = None
            self._end("failed", f"the player did not start: {type(exc).__name__}: {exc}"[:200])
            return
        self.state, self.started = RUNNING, self.clock()
        self.status, self.mood = self._playing(), "busy"

    def _playing(self) -> str:
        if not self.loop:
            return TEXT_RUNNING.format(n=self.runs)
        return TEXT_LOOP.format(k=self.sets + 1) + (f" Last set: {self.last}" if self.last else "")

    def _report(self, outcome: str, words: str, code: int | None, took: float) -> None:
        self.on_event({"button": "subway", "outcome": outcome, "why": words if outcome != "done" else None,
                       "result": words if outcome == "done" else None, "code": code, "seconds": round(took, 1),
                       "front_by": self.front_by or None, "tried": [w for w, _ in self.tried],
                       "set": self.sets if self.loop else None})

    def _end(self, outcome: str, words: str, code: int | None = None) -> None:
        took = self.clock() - (self.started or self.since)
        self.state, self.proc = IDLE, None
        played = f" {self.sets} set{'s' if self.sets != 1 else ''} played." if self.loop and self.sets else ""
        if outcome == "done":
            self.status, self.mood = f"The set is over. {words}", "ok"
        elif outcome == "stopped":
            self.status, self.mood = "Stopped." + played + (f" Last set: {self.last}" if self.last else ""), "idle"
        elif outcome == "not started":
            self.status, self.mood = "iPhone Mirroring was not in front. Nothing was started.", "bad"
        else:
            self.status, self.mood = f"It did not run: {words}" + played, "bad"
        self._report(outcome, words, code, took)
        self.started = 0.0
