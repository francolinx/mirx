"""M-83: on the Mac the pill is started by default and the --listen loop stays up without it.

On 21 Dec 11:13 Franco ran `scripts/mirx_voice.py --listen` on the Mac: it printed READY and left at once. The
pill was never started there (Overlay was opt-in off Windows), and the loop ended when `bar.ov.alive` was false.
"""
import sys
import threading
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))

from mirx import overlay as OV  # noqa: E402
import mirx_voice as V  # noqa: E402


class FakeProc:
    def __init__(self, *a, **kw):
        self.args, self.alive = a, True
        self.stdin = types.SimpleNamespace(write=lambda s: None, flush=lambda: None)
        self.stdout = iter(())            # no events: the reader thread ends quietly

    def poll(self):
        return None if self.alive else 0


def test_the_pill_is_started_by_default_on_the_mac(monkeypatch):
    made = []
    monkeypatch.setattr(OV.sys, "platform", "darwin")
    monkeypatch.delenv("MIRX_OVERLAY", raising=False)
    monkeypatch.delenv("MIRX_OVERLAY_ANY", raising=False)
    monkeypatch.setattr(OV.subprocess, "Popen", lambda *a, **kw: made.append(a) or FakeProc(*a, **kw))
    ov = OV.Overlay()
    assert ov.proc is not None and ov.alive and made, "on darwin the pill must be launched (the M-83 bug)"
    assert "-m" in made[0][0] and "mirx.overlay" in made[0][0]
    monkeypatch.setenv("MIRX_OVERLAY", "0")
    assert OV.Overlay().proc is None                     # still possible to turn it off


class FakeOv:
    def __init__(self, alive=True, quit=False):
        self.alive, self.quit = alive, threading.Event()
        if quit:
            self.quit.set()


class FakeBar:
    def __init__(self, alive=True, quit=False, ov_quit=False):
        self.quit, self.ov = threading.Event(), FakeOv(alive, ov_quit)
        if quit:
            self.quit.set()


class FakeListener:
    def __init__(self, alive=True):
        self._alive = alive

    def is_alive(self):
        return self._alive


def test_the_listen_loop_stays_up_when_the_pill_did_not_start():
    assert V.keep_listening(FakeBar(alive=False), FakeListener()) is True     # the M-83 case: no pill, still listening
    assert V.keep_listening(FakeBar(), FakeListener()) is True
    assert V.keep_listening(FakeBar(ov_quit=True), FakeListener()) is False   # the pill's X was clicked
    assert V.keep_listening(FakeBar(quit=True), FakeListener()) is False      # the word "quit"
    assert V.keep_listening(FakeBar(), FakeListener(alive=False)) is False    # the listener thread is gone


def test_the_pill_gives_the_front_back_on_the_mac(monkeypatch):
    """A Tk window makes its process the front app when it appears and when clicked; the pill gives it back."""
    pytest.importorskip("AppKit")
    import os
    calls = []

    class Prev:
        def processIdentifier(self): return 4242
        def activateWithOptions_(self, opts): calls.append(opts)

    class Me:
        def processIdentifier(self): return os.getpid()
        def activateWithOptions_(self, opts): calls.append("self")

    monkeypatch.setattr(OV.sys, "platform", "darwin")
    OV._mac_give_front_back(Prev())
    assert calls == [2]                                  # NSApplicationActivateIgnoringOtherApps
    OV._mac_give_front_back(Me())
    OV._mac_give_front_back(None)
    assert calls == [2]
    monkeypatch.setattr(OV.sys, "platform", "win32")
    OV._mac_give_front_back(Prev())
    assert calls == [2]                                  # not on Windows
