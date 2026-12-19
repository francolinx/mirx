"""Part F1: hardware-level click refusal tests (offline).

A hardware click lands wherever the front app is, so it is allowed only on a window this agent
owns, whose app is the front app, with the point inside that window's frame. These tests cover
the refusal table and that MacAgent.click_at / IPhoneMirrorSession.click go through it when the
backend offers `hardware_click`.
"""

from __future__ import annotations

import pathlib
import sys

import pytest

from mirx.agents import mac_ax as AX
from mirx.agents import mac_iphone as I
from mirx.agents.mac import MacAgent
from mirx.commands import parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from fake_ax import FakeBackend  # noqa: E402

FRAME = (100.0, 200.0, 300.0, 400.0)


def test_refusal_table():
    ok = AX.hardware_click_refusal(owned=True, pid=10, front_pid=10, x=150, y=250, frame=FRAME)
    assert ok is None
    # window not owned
    assert "not launched" in AX.hardware_click_refusal(owned=False, pid=10, front_pid=10, x=150, y=250, frame=FRAME)
    # the owned app is not the front app
    assert "front" in AX.hardware_click_refusal(owned=True, pid=10, front_pid=11, x=150, y=250, frame=FRAME)
    assert "front" in AX.hardware_click_refusal(owned=True, pid=10, front_pid=None, x=150, y=250, frame=FRAME)
    # point outside the owned window's frame (edges are inside, just beyond is not)
    for x, y in ((99, 250), (150, 199), (401, 250), (150, 601)):
        assert "outside" in AX.hardware_click_refusal(owned=True, pid=10, front_pid=10, x=x, y=y, frame=FRAME)
    assert AX.hardware_click_refusal(owned=True, pid=10, front_pid=10, x=100, y=200, frame=FRAME) is None
    assert AX.hardware_click_refusal(owned=True, pid=10, front_pid=10, x=400, y=600, frame=FRAME) is None
    # unreadable frame
    assert "frame" in AX.hardware_click_refusal(owned=True, pid=10, front_pid=10, x=150, y=250, frame=None)
    assert "frame" in AX.hardware_click_refusal(owned=True, pid=10, front_pid=10, x=150, y=250,
                                                frame=(0, 0, 0, 0))


class HWBackend(FakeBackend):
    """Fake backend that offers the hardware-level click, recording every call."""

    def __init__(self, front=None):
        super().__init__()
        self.front = front
        self.hw_calls: list[tuple] = []

    def front_pid(self):
        return self.front

    def hardware_click(self, pid, x, y, *, frame=None, owned=True, hold_ms=AX.DEFAULT_HOLD_MS):
        reason = AX.hardware_click_refusal(owned=owned, pid=pid, front_pid=self.front, x=x, y=y, frame=frame)
        if reason is not None:
            raise RuntimeError(f"refused: {reason}")
        self.hw_calls.append((pid, x, y, frame, hold_ms))
        self.events.append(("hw_click", pid, x, y))


def new_agent(front=None):
    backend = HWBackend(front=front)
    agent = MacAgent(backend=backend)
    agent._sleep = lambda _s: None
    agent.act(parse('open "Calculator"'))
    wid = next(iter(agent.owned))
    pid = agent._win_pids[wid]
    frame = backend.frame(agent._win_els[wid])
    return agent, backend, wid, pid, frame


def test_click_at_uses_hardware_click_inside_the_owned_window():
    agent, backend, wid, pid, frame = new_agent()
    backend.front = pid
    agent.click_at(wid, 10, 20)
    assert backend.hw_calls == [(pid, frame[0] + 10.0, frame[1] + 20.0, frame, AX.DEFAULT_HOLD_MS)]
    assert [e for e in backend.events if e[0] == "click"] == []       # no process-posted click
    agent.close()


def test_click_at_refuses_when_the_owned_app_is_not_front():
    agent, backend, wid, pid, frame = new_agent()
    backend.front = 999                                               # someone else is in front
    with pytest.raises(RuntimeError, match="refused"):
        agent.click_at(wid, 10, 20)
    assert backend.hw_calls == []
    agent.close()


def test_click_at_refuses_outside_frame_and_unowned_window():
    agent, backend, wid, pid, frame = new_agent()
    backend.front = pid
    with pytest.raises(RuntimeError, match="refused"):
        agent.click_at(wid, frame[2] + 5, 10)
    with pytest.raises(RuntimeError, match="refused"):
        agent.click_at(wid + 999, 10, 10)
    assert backend.hw_calls == []
    agent.close()


class MirrorHWBackend(HWBackend):
    def __init__(self, front=777):
        super().__init__(front=front)
        self.bundles = {777: I.IPHONE_BUNDLE_ID}
        self._cg = [{"id": 501, "pid": 777, "owner": "iPhone Mirroring", "name": "iPhone Mirroring",
                     "layer": 0, "x": 100.0, "y": 200.0, "w": 200.0, "h": 400.0}]

    def bundle_id(self, pid: int) -> str:
        return self.bundles.get(pid, "")

    def cg_windows(self, pid=None):
        return [w for w in self._cg if pid is None or w["pid"] == pid]

    def capture_window(self, window_id):
        from test_mac_iphone import png_header
        return png_header(200, 400) if window_id == 501 else None


def make_session(front=777):
    backend = MirrorHWBackend(front=front)
    s = I.IPhoneMirrorSession(backend, router=object(), allow_iphone_mirror=True, confirmed=True,
                              observe_fn=lambda *a, **k: {"app": "iPhone", "elements": {
                                  "#1": "Button: Messages at (40,90)"}, "text": ""})
    s.observe()
    return s, backend


def test_iphone_session_click_uses_hardware_click_with_the_window_frame():
    s, backend = make_session()
    s.act(parse("click #1"))
    assert backend.hw_calls == [(777, 140.0, 290.0, (100.0, 200.0, 200.0, 400.0), AX.DEFAULT_HOLD_MS)]
    assert [e for e in backend.events if e[0] == "click"] == []
    s.close()


def test_iphone_session_click_refused_when_mirroring_is_not_front():
    s, backend = make_session(front=888)
    with pytest.raises(RuntimeError, match="refused"):
        s.act(parse("click #1"))
    assert backend.hw_calls == []
    s.close()


def test_event_tag_is_a_marker_only():
    assert AX.MIRX_EVENT_TAG == 0x4D495258
    assert AX.DEFAULT_HOLD_MS == 60
