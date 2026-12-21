"""M-P1: moving around an app on the phone (offline).

`scroll up` / `scroll down` are swipes, `drag <from> <to>` is a drag (the hub's verb) and
`press back` is a swipe from the left edge. Every one posts hardware-level events at the HID tap
(tagged, like the hardware click) and only on an owned window whose app is the front app with
both endpoints inside the window. Refusals happen before any event is posted.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

from mirx.agents import mac_ax as AX
from mirx.agents import mac_iphone as I
from mirx.commands import parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from test_mac_iphone import MirrorBackend, png_header  # noqa: E402

FRAME = (100.0, 200.0, 300.0, 400.0)


def test_drag_refusal_table():
    ok = AX.hardware_drag_refusal(owned=True, pid=10, front_pid=10, x1=150, y1=250, x2=300, y2=400, frame=FRAME)
    assert ok is None
    # window not owned
    assert "not launched" in AX.hardware_drag_refusal(owned=False, pid=10, front_pid=10, x1=150, y1=250,
                                                      x2=300, y2=400, frame=FRAME)
    # the owned app is not the front app
    assert "front" in AX.hardware_drag_refusal(owned=True, pid=10, front_pid=11, x1=150, y1=250,
                                               x2=300, y2=400, frame=FRAME)
    assert "front" in AX.hardware_drag_refusal(owned=True, pid=10, front_pid=None, x1=150, y1=250,
                                               x2=300, y2=400, frame=FRAME)
    # start point outside the frame
    for x, y in ((99, 250), (150, 199), (401, 250), (150, 601)):
        assert "outside" in AX.hardware_drag_refusal(owned=True, pid=10, front_pid=10, x1=x, y1=y,
                                                     x2=300, y2=400, frame=FRAME)
    # end point outside the frame (start is fine)
    for x, y in ((99, 250), (150, 199), (401, 250), (150, 601)):
        assert "outside" in AX.hardware_drag_refusal(owned=True, pid=10, front_pid=10, x1=150, y1=250,
                                                     x2=x, y2=y, frame=FRAME)
    # unreadable frame
    assert "frame" in AX.hardware_drag_refusal(owned=True, pid=10, front_pid=10, x1=150, y1=250,
                                               x2=300, y2=400, frame=None)


class DragBackend(MirrorBackend):
    """MirrorBackend with the hardware-level drag, recording every call and refusing like the real
    backend (owned, front app, both endpoints inside the frame)."""

    def __init__(self, front=777):
        super().__init__()
        self.front = front
        self.drags: list[tuple] = []

    def front_pid(self):
        return self.front

    def hardware_drag(self, pid, x1, y1, x2, y2, *, frame=None, owned=True, hold_ms=AX.DEFAULT_HOLD_MS,
                      steps=AX.DEFAULT_DRAG_STEPS, step_ms=AX.DEFAULT_DRAG_STEP_MS):
        reason = AX.hardware_drag_refusal(owned=owned, pid=pid, front_pid=self.front,
                                          x1=x1, y1=y1, x2=x2, y2=y2, frame=frame)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        self.drags.append((pid, x1, y1, x2, y2, frame))
        self.events.append(("hw_drag", pid, x1, y1, x2, y2))


def make_session(backend=None, obs=None):
    backend = backend or DragBackend()
    obs = obs or {"app": "iPhone", "elements": {
        "#1": "Button: Messages at (40,90)",
        "#2": "Button: Photos at (160,300)",
    }, "text": ""}
    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: obs)
    s.observe()
    return s, backend


def test_scroll_down_swipes_up_and_scroll_up_swipes_down_inside_the_window():
    s, backend = make_session()
    s.act(parse("scroll down"))
    s.act(parse("scroll up"))
    assert len(backend.drags) == 2
    pid, x1, y1, x2, y2, frame = backend.drags[0]
    assert pid == 777 and frame == (100.0, 200.0, 200.0, 400.0)
    assert x1 == x2 == 100.0 + 100.0                  # middle of the window horizontally
    assert y2 < y1                                    # finger moves up -> content moves down
    assert 200.0 <= y2 <= 600.0 and 200.0 <= y1 <= 600.0
    _, _, uy1, _, uy2, _ = backend.drags[1]
    assert uy2 > uy1                                  # scroll up: finger moves down
    assert [e for e in backend.events if e[0] == "click"] == []
    s.close()


def test_scroll_refuses_unknown_directions():
    s, backend = make_session()
    for bad in ("scroll left", "scroll right", "scroll sideways"):
        with pytest.raises(RuntimeError, match="refused"):
            s.act(parse(bad))
    assert backend.drags == []
    s.close()


def test_drag_uses_element_refs_and_picture_coordinates():
    s, backend = make_session()
    s.act(parse("drag #1 #2"))                        # #1 at (40,90) -> #2 at (160,300) in the 200x400 picture
    s.act(parse("drag 10,20 30,40"))                  # pixel coordinates
    assert len(backend.drags) == 2
    _, x1, y1, x2, y2, _ = backend.drags[0]
    assert (x1, y1, x2, y2) == (100.0 + 40.0, 200.0 + 90.0, 100.0 + 160.0, 200.0 + 300.0)
    _, x1, y1, x2, y2, _ = backend.drags[1]
    assert (x1, y1, x2, y2) == (100.0 + 10.0, 200.0 + 20.0, 100.0 + 30.0, 200.0 + 40.0)
    s.close()


def test_drag_refuses_a_start_or_end_point_outside_the_window():
    s, backend = make_session()
    for bad in ("drag 10,10 999,10", "drag -5,10 30,40", "drag 10,10 #9", "drag nope 10,10"):
        with pytest.raises(RuntimeError, match="refused|no element"):
            s.act(parse(bad))
    assert backend.drags == []
    s.close()


def test_drag_refused_when_the_window_is_not_owned():
    s, backend = make_session()
    s.owned.clear()                                   # the window is gone / was never ours
    backend._cg.clear()                               # and no iPhone Mirroring window exists now
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("drag 10,10 30,40"))
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("scroll down"))
    assert backend.drags == []
    s.close()


def test_swipe_refused_when_mirroring_is_not_the_front_app():
    s, backend = make_session(backend=DragBackend(front=888))
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("scroll down"))
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("drag 10,10 30,40"))
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("press back"))
    assert backend.drags == []
    s.close()


def test_press_back_swipes_from_the_left_edge():
    s, backend = make_session()
    s.act(parse("press back"))
    assert len(backend.drags) == 1
    _, x1, y1, x2, y2, _ = backend.drags[0]
    assert x1 <= 100.0 + 8.0                          # starts at the left edge (within 8 points)
    assert x2 > x1 + 50.0 and abs(y2 - y1) <= 1.0     # moves right, horizontal
    assert 200.0 <= y1 <= 600.0
    s.close()


def test_drag_requires_a_hardware_drag_on_the_backend():
    class NoDrag(MirrorBackend):
        pass
    s, backend = make_session(backend=NoDrag())
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("scroll down"))
    s.close()


class WheelBackend(DragBackend):
    """A backend with hardware_scroll, as PyObjCBackend has."""

    def __init__(self, front=777):
        super().__init__(front=front)
        self.scrolls: list[tuple] = []

    def hardware_scroll(self, pid, x, y, dy, **kw):
        self.scrolls.append((pid, x, y, dy, kw.get("frame"), kw.get("owned")))


def test_scroll_uses_the_scroll_wheel_when_the_backend_has_it():
    backend = WheelBackend()
    s, _ = make_session(backend=backend)
    s.act(parse("scroll down"))
    s.act(parse("scroll up"))
    assert backend.drags == []                        # no drag: a drag does not scroll on the phone
    assert len(backend.scrolls) == 2
    pid, x, y, dy, frame, owned = backend.scrolls[0]
    assert pid == 777 and dy < 0 and owned is True and frame == (100.0, 200.0, 200.0, 400.0)
    assert x == 100.0 + 100.0 and y == 200.0 + 200.0
    assert backend.scrolls[1][3] > 0                  # scroll up goes the other way
    s.close()
