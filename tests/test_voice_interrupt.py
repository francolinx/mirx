"""Your voice interrupts the way your hand on the mouse does: the stop words (however the recogniser
spells the name), the microphone brake in the drawing programs, and a request that takes over in voice
mode. The microphone, the recogniser and the model are stand-ins here."""

from __future__ import annotations

import importlib.util
import threading
import time
from pathlib import Path

import pytest

from mirx import voice_guard
from mirx.agents.guards import TakeoverWatch
from mirx.voice_local import RATE, command_of

ROOT = Path(__file__).resolve().parents[1]


class FakeOverlay:
    def __init__(self, on_event=None, **_kw):
        self.on_event = on_event
        self.alive = False
        self.ready, self.stop, self.quit = threading.Event(), threading.Event(), threading.Event()
        self.muted = False
        self.notes: list[str] = []
        self.states: list[tuple] = []
    hotkeys: dict = {}

    def set_muted(self, on: bool) -> None:
        self.muted = bool(on)

    def state(self, title, sub="", kind="", detail_ms=0) -> None:
        self.states.append((title, sub))

    def note(self, text, where=None, ms=0) -> None:
        self.notes.append(text)

    def hide(self) -> None:
        self.notes.append("(hidden)")

    def close(self) -> None:
        pass


@pytest.mark.parametrize("said", ["stop", "Stop.", "Mirx, stop.", "Mertz, stop!", "Merks stop it", "ok stop now",
                                  "Stop, Mirx.", "stop mertz", "hey mirx stop", "wait", "Hold on.", "cancel that",
                                  "stop stop stop", "I say stop", "please stop"])
def test_these_stop_a_running_task(said):
    assert command_of(said)[0] == "stop"


@pytest.mark.parametrize("said", ["don't stop", "do not stop", "never stop", "stop the timer", "stop recording now",
                                  "now it is drawing the head", "it stops at the bus stop", "draw a stop sign",
                                  "make the boat red"])
def test_these_do_not(said):
    assert command_of(said)[0] != "stop"


def test_a_brake_that_is_not_the_mouse():
    w = TakeoverWatch()
    assert w.touched() is False
    w.brake()
    assert w.touched() is True
    w.clear()
    assert w.touched() is False


def _guard(monkeypatch, texts, available=True):
    calls: list[int] = []

    def fake_transcribe(pcm):
        calls.append(len(pcm))
        return {"text": texts.pop(0), "ms": 300, "seconds": round(len(pcm) / 2 / RATE, 2), "model": "stand-in"}

    monkeypatch.setattr(voice_guard, "transcribe", fake_transcribe)
    monkeypatch.setattr(voice_guard, "load_local", lambda: None)
    monkeypatch.setattr(voice_guard, "unavailable", lambda: "" if available else "faster-whisper is not installed")
    ov = FakeOverlay()
    g = voice_guard.VoiceGuard(ov).start(microphone=False)
    return g, ov, calls


def _wait(cond, limit=3.0):
    end = time.time() + limit
    while not cond() and time.time() < end:
        time.sleep(0.01)
    return cond()


def test_the_word_stop_sets_the_same_flag_as_the_stop_button(monkeypatch):
    g, ov, calls = _guard(monkeypatch, ["Mertz, stop."])
    try:
        assert g.feed(b"\0\0" * int(RATE * 0.9)) is True
        assert _wait(ov.stop.is_set)
        assert ov.states[-1][0] == "Stopping" and "stop" in ov.states[-1][1].lower()
        assert g.report()["heard"][-1]["stop"] is True
    finally:
        g.close()


def test_talking_over_the_work_stops_nothing_and_long_speech_is_not_even_transcribed(monkeypatch):
    g, ov, calls = _guard(monkeypatch, ["now it is drawing the head"])
    try:
        assert g.feed(b"\0\0" * int(RATE * 6.0)) is False            # six seconds of talk: skipped, not transcribed
        assert g.feed(b"\0\0" * int(RATE * 1.5)) is True             # a short remark: heard, compared, dropped
        assert _wait(lambda: len(calls) == 1)
        time.sleep(0.05)
        assert not ov.stop.is_set() and len(calls) == 1
        assert g.report()["heard"][0] == {"seconds": 6.0, "skipped": "long"}
        assert "text" not in g.report()["heard"][1]                  # what was said is not written down
    finally:
        g.close()


def test_a_closed_microphone_hears_nothing(monkeypatch):
    g, ov, calls = _guard(monkeypatch, ["stop"])
    try:
        ov.muted = True                                              # the person clicked the microphone button
        g.feed(b"\0\0" * int(RATE * 0.8))
        time.sleep(0.4)
        assert not ov.stop.is_set() and calls == []
    finally:
        g.close()


def test_the_microphone_button_shows_listening_and_hearing(monkeypatch):
    g, ov, calls = _guard(monkeypatch, [])
    rings: list[tuple] = []
    ov.mic = lambda live, hearing=False: rings.append((live, hearing))
    try:
        g._ring(True)
        g._ring(True, True)                                          # speech started
        g._ring(True, False)                                         # and ended
    finally:
        g.close()
    assert rings == [(True, False), (True, True), (True, False)]


def test_where_it_cannot_listen_the_button_shows_red(monkeypatch):
    monkeypatch.setattr(voice_guard.sys, "platform", "win32")        # on Windows, where it normally listens
    g, ov, calls = _guard(monkeypatch, [], available=False)
    assert ov.muted is True and g.report()["on"] is False and "faster-whisper" in g.report()["why_off"]
    g.close()


# ----- voice mode: a request said while it works takes over -----

@pytest.fixture()
def bar(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("mirx_voice_script2", ROOT / "scripts" / "mirx_voice.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    asked: list[str] = []

    def fake_interpret(router, text, picture=None, task_id=None):
        asked.append(text)
        return {"action": "task", "text": text} if text.startswith("open") else {"action": "none"}

    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(mod, "Overlay", FakeOverlay)
    monkeypatch.setattr(mod, "Router", lambda led, **kw: object())
    monkeypatch.setattr(mod, "interpret", fake_interpret)
    b = mod.VoiceBar(listen=True, hear_only=False, automute=0)
    b.real = False                                       # these tests use the sandbox decisions (real is on by default)
    b.asked = asked
    yield b
    b.quit.set()


class _Brake:
    braked = False

    def brake(self):
        self.braked = True


def test_a_new_drawing_said_while_it_works_takes_over_without_a_model_call(bar):
    bar.busy.set()                                                   # something is running
    bar.takeover = _Brake()
    bar.handle("draw a cat", t_end=time.time(), source="voice")
    assert _wait(bar.ov.stop.is_set)
    assert bar.took_over is True and bar.takeover.braked is True
    assert bar.waiting[0] == "draw a cat" and bar.asked == []
    assert bar.ov.states[-1][0] == "Stopping"


def test_talking_about_what_it_is_doing_stops_nothing(bar):
    bar.busy.set()
    bar.handle("now it is drawing the head", t_end=time.time(), source="voice")
    assert _wait(lambda: bar.asked == ["now it is drawing the head"])
    time.sleep(0.05)
    assert not bar.ov.stop.is_set() and bar.took_over is False
    assert bar.waiting[0] == "now it is drawing the head"            # looked at when the task ends, as before


def test_a_task_the_model_recognises_takes_over_and_is_not_asked_about_twice(bar):
    bar.busy.set()
    bar.handle("open notepad and type hello", t_end=time.time(), source="voice")
    assert _wait(bar.ov.stop.is_set)
    assert bar.asked == ["open notepad and type hello"]
    got = bar.decide("open notepad and type hello", "t1")
    assert got["action"] == "task" and got["by"] == "auto"
    assert bar.asked == ["open notepad and type hello"]              # the first answer was kept


def test_the_word_stop_also_ends_a_task_that_is_not_a_picture(bar):
    bar.busy.set()
    bar.takeover = _Brake()
    bar.handle("stop", t_end=time.time(), source="voice")
    assert bar.ov.stop.is_set() and bar.takeover.braked is True and bar.waiting is None


def test_short_speech_that_is_not_a_stop_goes_to_the_caller_and_noise_does_not(monkeypatch):
    got: list[str] = []
    calls: list[int] = []
    texts = ["Draw a monkey.", "Thank you.", "the weather is nice"]

    def fake_transcribe(pcm):
        calls.append(len(pcm))
        return {"text": texts.pop(0), "ms": 300, "seconds": 0.9, "model": "stand-in"}

    monkeypatch.setattr(voice_guard, "transcribe", fake_transcribe)
    monkeypatch.setattr(voice_guard, "load_local", lambda: None)
    monkeypatch.setattr(voice_guard, "unavailable", lambda: "")
    ov = FakeOverlay()
    g = voice_guard.VoiceGuard(ov, on_words=lambda t: got.append(t) or t.startswith("Draw"), act=False).start(microphone=False)
    try:
        for _ in range(3):
            g.feed(b"\0\0" * int(RATE * 0.9))
        assert _wait(lambda: len(calls) == 3)
        time.sleep(0.05)
    finally:
        g.close()
    assert got == ["Draw a monkey.", "the weather is nice"]          # "Thank you." is what silence turns into
    heard = g.report()["heard"]
    assert heard[0].get("used") is True and heard[0]["text"] == "Draw a monkey."
    assert "text" not in heard[2]                                    # not a command: its words are not kept
    assert not ov.stop.is_set()


def test_with_act_off_a_stop_only_tells_the_caller(monkeypatch):
    stops: list[dict] = []
    monkeypatch.setattr(voice_guard, "transcribe", lambda pcm: {"text": "Stop.", "ms": 200, "seconds": 0.6, "model": "x"})
    monkeypatch.setattr(voice_guard, "load_local", lambda: None)
    monkeypatch.setattr(voice_guard, "unavailable", lambda: "")
    ov = FakeOverlay()
    g = voice_guard.VoiceGuard(ov, on_stop=stops.append, act=False).start(microphone=False)
    try:
        g.feed(b"\0\0" * int(RATE * 0.6))
        assert _wait(lambda: len(stops) == 1)
    finally:
        g.close()
    assert not ov.stop.is_set() and ov.states == []                  # the app decides what a stop does


def test_a_paused_listener_hears_nothing(monkeypatch):
    g, ov, calls = _guard(monkeypatch, ["stop"])
    try:
        g.pause(True)
        g.feed(b"\0\0" * int(RATE * 0.8))
        time.sleep(0.4)
        assert calls == [] and not ov.stop.is_set()
    finally:
        g.close()
