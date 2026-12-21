"""A page drawn from a saved plan, the way the app's buttons start it: what the pill says, that the
microphone brake is started and closed, how a finished page and a page stopped by voice end. The
drawing, the pill and the microphone are stand-ins; the program's own flow is the real one."""

from __future__ import annotations

import importlib.util
import json
import sys
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


class FakeOverlay:
    made: list = []

    def __init__(self, enabled=True, on_event=None):
        self.alive, self.muted = True, False
        self.ready, self.stop, self.quit = threading.Event(), threading.Event(), threading.Event()
        self.ready.set()
        self.states: list[tuple] = []
        self.hidden = 0
        self.closed = False
        FakeOverlay.made.append(self)

    def state(self, title, sub="", kind="", detail_ms=0):
        self.states.append((title, sub, kind))

    def note(self, *a, **k):
        pass

    def hide(self):
        self.hidden += 1

    def set_muted(self, on):
        self.muted = bool(on)

    def close(self, after=0.0):
        self.closed = True


class FakeGuard:
    made: list = []
    words = ""

    def __init__(self, overlay, **_kw):
        self.ov, self.started, self.closed = overlay, False, False
        FakeGuard.made.append(self)

    def start(self, microphone=True):
        self.started = True
        return self

    def close(self):
        self.closed = True

    @property
    def stop_words(self):
        return FakeGuard.words

    def report(self):
        return {"on": True, "why_off": "", "heard": [], "mic_open": True}


@pytest.fixture()
def book(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("paint_book_app", ROOT / "scripts" / "paint_book.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    src = tmp_path / "plan"
    (src / "page_01").mkdir(parents=True)
    (src / "page_02").mkdir()
    (src / "story.json").write_text(json.dumps([{"words": "Hello! I am Mirx"}, {"words": "Hey! Watch me draw."}]),
                                    encoding="utf-8")
    for d in ("page_01", "page_02"):
        (src / d / "plan.txt").write_text("blob Red 100,100 300,100 300,300 100,300 the fire truck\n", encoding="utf-8")
    import mirx.agents.windows as win
    import mirx.overlay as overlay
    import mirx.sketch_run as sketch_run
    import mirx.sketch_win as sketch_win
    import mirx.voice_guard as voice_guard
    FakeOverlay.made, FakeGuard.made, FakeGuard.words = [], [], ""
    closed: list = []
    monkeypatch.setattr(overlay, "Overlay", FakeOverlay)
    monkeypatch.setattr(voice_guard, "VoiceGuard", FakeGuard)
    monkeypatch.setattr(win, "WindowsAgent", lambda: object())
    monkeypatch.setattr(sketch_win, "close_paint", lambda agent, hwnd, patience=2.5: closed.append(hwnd) or "ended")
    monkeypatch.setattr(mod, "Router", lambda led, **kw: object())
    monkeypatch.setattr(mod, "load_dotenv", lambda: None)
    monkeypatch.setattr(mod, "join_book", lambda out, files: {"pages": 0})
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    monkeypatch.delenv("MIRX_PAINT_QUICK_CLOSE", raising=False)
    mod.src, mod.closed, mod.sketch_run = src, closed, sketch_run
    return mod


def _run(book, monkeypatch, draw, *more):
    monkeypatch.setattr(book.sketch_run, "draw_in_paint", draw)
    monkeypatch.setattr(sys, "argv", ["paint_book.py", "--from", str(book.src), "--only", "1", "--keep", "0.05",
                                      "--quick-close", *more])
    return book.main()


def test_a_page_from_a_saved_plan_says_so_and_ends_as_done(book, monkeypatch, capsys):
    seen = {}

    def draw(router, agent, what, out, **kw):
        seen.update(what=what, plan=kw.get("plan_text"), quick=book.os.environ.get("MIRX_PAINT_QUICK_CLOSE"))
        return {"ok": True, "hwnd": 77, "stats": {"stopped": False, "line_match": 1.0}}

    assert _run(book, monkeypatch, draw) == 0
    ov, guard = FakeOverlay.made[0], FakeGuard.made[0]
    assert seen["plan"].startswith("blob Red") and seen["quick"] == "1"
    assert ov.states[0] == ("Working", "Page 1 of 2: from the plan saved earlier", "working")   # no "Thinking": no model call
    assert ("Done", "Page 1 of 2: Hello! I am Mirx", "done") in ov.states                       # as soon as the page is finished
    assert ov.states[-1][0] == "Done" and ov.closed
    assert guard.started and guard.closed and book.closed == [77]
    assert "VOICE " in capsys.readouterr().out


def test_a_page_stopped_by_voice_says_who_stopped_it_and_is_not_a_failure(book, monkeypatch):
    def draw(router, agent, what, out, overlay=None, **kw):
        FakeGuard.words = "Merx, stop."
        overlay.stop.set()                                           # what the microphone brake does
        return {"ok": False, "hwnd": 78, "stats": {"stopped": True}}

    assert _run(book, monkeypatch, draw) == 3                        # 3: stopped by the person, the app says "Stopped"
    ov = FakeOverlay.made[0]
    assert ov.states[-1] == ("Stopped", "Stopped by voice. Heard: Merx, stop.", "error")
    assert ov.hidden >= 1 and FakeGuard.made[0].closed and book.closed == [78]


def test_no_voice_means_no_microphone(book, monkeypatch):
    def draw(router, agent, what, out, **kw):
        return {"ok": True, "hwnd": 79, "stats": {"stopped": False}}

    assert _run(book, monkeypatch, draw, "--no-voice") == 0
    assert FakeGuard.made == []
