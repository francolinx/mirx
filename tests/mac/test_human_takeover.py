"""M-43/M-44: the hands-off guard in the shared input layer (mac_ax.PyObjCBackend) uses the
repo's MacTakeoverWatch (mac_takeover.py); a stand-in watch stands in for the detector here."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents.mac_ax import MIRX_EVENT_TAG, HumanTakeover, PyObjCBackend  # noqa: E402
from mirx.agents.mac_takeover import MacTakeoverWatch  # noqa: E402


class FakeWatch:
    def __init__(self):
        self.is_touched = False
        self.cleared = 0

    def touched(self) -> bool:
        return self.is_touched

    def clear(self) -> None:
        self.cleared += 1
        self.is_touched = False


def make_backend(watch: FakeWatch) -> PyObjCBackend:
    b = object.__new__(PyObjCBackend)          # no AppKit / Quartz needed
    b._takeover_override = watch
    b.human_quiet_s = 5.0
    return b


def test_touch_is_detected_and_guarded():
    w = FakeWatch()
    b = make_backend(w)
    assert b.human_detected() is False
    b.guard_input()                             # nothing raised
    w.is_touched = True                         # the person moved the mouse / typed
    assert b.human_detected() is True
    try:
        b.guard_input()
    except HumanTakeover:
        pass
    else:
        raise AssertionError("guard_input must raise HumanTakeover when the person touched input")


def test_wait_for_human_waits_until_quiet():
    w = FakeWatch()
    b = make_backend(w)
    w.is_touched = True
    stop = threading.Event()

    def toucher():
        for _ in range(6):                      # keep touching for ~0.6 s
            w.is_touched = True
            time.sleep(0.1)
        stop.set()

    t = threading.Thread(target=toucher)
    t.start()
    t0 = time.time()
    b.wait_for_human(quiet_s=0.4)
    elapsed = time.time() - t0
    t.join()
    assert stop.is_set()
    assert elapsed >= 0.4 + 0.5, f"resumed too early: {elapsed:.2f} s"
    assert w.cleared >= 1
    assert b.human_detected() is False


def test_watch_ignores_mirx_tagged_events_and_sees_physical_ones():
    tags = {"e1": MIRX_EVENT_TAG, "e2": 0}
    w = MacTakeoverWatch(event_tag_fn=lambda ev: tags[ev], enabled=True)
    w.on_event("e1")                            # Mirx's own event
    assert w.touched() is False
    w.on_event("e2")                            # a physical (untagged) event: the person
    assert w.touched() is True
    w.clear()
    assert w.touched() is False
