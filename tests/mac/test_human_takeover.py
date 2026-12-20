"""M-43: the hands-off guard in the shared input layer (mac_ax.PyObjCBackend).

Uses stand-in pointer / HID readers (no real mouse needed)."""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.agents.mac_ax import HumanTakeover, PyObjCBackend  # noqa: E402


def make_backend(pointer: list, hid: list) -> PyObjCBackend:
    b = object.__new__(PyObjCBackend)          # no AppKit / Quartz needed
    b._last_agent_pointer = None
    b._last_agent_input_t = 0.0
    b.human_quiet_s = 5.0
    b._pointer_reader = lambda: tuple(pointer)
    b._hid_reader = lambda: hid[0]
    return b


def test_pointer_move_is_detected_and_guarded():
    pointer = [100.0, 100.0]
    hid = [10.0]                                # no recent HID event
    b = make_backend(pointer, hid)
    b._note_agent_input((100.0, 100.0))
    assert b.human_detected() is False
    b.guard_input()                             # nothing raised
    pointer[0] += 2.0                           # <= 3 px: still the agent's own spot
    assert b.human_detected() is False
    pointer[0] += 5.0                           # > 3 px: the person moved it
    assert b.human_detected() is True
    try:
        b.guard_input()
    except HumanTakeover:
        pass
    else:
        raise AssertionError("guard_input must raise HumanTakeover when the pointer moved")


def test_hid_event_after_agent_input_is_the_person():
    pointer = [50.0, 50.0]
    hid = [0.01]                                # a HID event 10 ms ago
    b = make_backend(pointer, hid)
    b._last_agent_input_t = time.time() - 1.0   # the agent's own input was 1 s ago
    assert b.human_detected() is True           # someone typed / clicked since
    b._last_agent_input_t = time.time()         # the agent just sent it itself
    assert b.human_detected() is False


def test_wait_for_human_waits_until_quiet():
    pointer = [10.0, 10.0]
    hid = [10.0]
    b = make_backend(pointer, hid)
    b._note_agent_input((10.0, 10.0))
    stop = threading.Event()

    def mover():
        for _ in range(6):                      # keep moving for ~0.6 s
            pointer[0] += 4.0
            time.sleep(0.1)
        stop.set()

    t = threading.Thread(target=mover)
    t.start()
    t0 = time.time()
    b.wait_for_human(quiet_s=0.4)
    elapsed = time.time() - t0
    t.join()
    assert stop.is_set()
    assert elapsed >= 0.4 + 0.5, f"resumed too early: {elapsed:.2f} s"
    assert b.human_detected() is False          # pointer stayed where the wait left it
