"""Offline tests for MacAgent picture mode and live mode (observe="image", frames.py) with the
fake AX backend: a window PNG through the change gate -> one observe_image call at most; clicks
at picture coordinates inside the owned window only; LiveStream starts only in image mode with a
router, captures only the owned window and stops cleanly."""

from __future__ import annotations

import sys
import time

import pytest

from mirx.agents import mac as M
from mirx.commands import parse
from mirx.router import RouteResult

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
from fake_ax import FakeBackend  # noqa: E402

OBS = ('{"app": "Calculator", "controls": [{"label": "Button: 7", "x": 1, "y": 1}, '
       '{"label": "Button: =", "x": 1, "y": 1}], "text": "Calc"}')


class FakeImageRouter:
    def __init__(self, text=OBS):
        self.calls: list[tuple] = []
        self.text = text

    def call(self, kind, messages, **kw):
        self.calls.append((kind, kw.get("label")))
        return RouteResult(self.text, "m-auto", 100, 10, 0, 50, None)


def new_agent(observe="image", router=None, trusted=True):
    backend = FakeBackend()
    backend.is_trusted = trusted
    agent = M.MacAgent(backend=backend, router=router, observe=observe)
    agent._sleep = lambda _s: None
    return agent, backend


def test_picture_mode_observes_the_owned_window_with_one_image_call():
    router = FakeImageRouter()
    agent, backend = new_agent(router=router)
    agent.act(parse('open "Calculator"'))
    obs = agent.observe()
    assert obs["picture"] is True and obs["app"] == "Calculator"
    assert obs["elements"]["#1"] == "Button: 7 at (1,1)"
    assert router.calls == [("decide", "image observe")]
    wid = next(iter(agent.owned))
    assert backend.captures and set(backend.captures) == {wid}       # only our owned window
    agent.observe()                                                   # same frame: no new call
    assert len(router.calls) == 1
    agent.close()


def test_picture_mode_clicks_and_types_at_window_coordinates_only():
    router = FakeImageRouter()
    agent, backend = new_agent(router=router)
    agent.act(parse('open "Calculator"'))
    obs = agent.observe()
    pid = next(iter(agent.allowed_pids))
    # 2x2 PNG for a 230x408 window: scale = 230/2 = 115; (1,1) -> window (115,115) -> screen (625,610)
    agent.act(parse(f'click {obs["elements"] and "#1"}'))
    clicks = [e for e in backend.events if e[0] == "click"]
    assert clicks == [("click", pid, 625.0, 610.0)]
    agent.act(parse('type #2 "17"'))
    texts = [e for e in backend.events if e[0] == "text"]
    assert texts == [("text", pid, "17")]
    assert len([e for e in backend.events if e[0] == "click"]) == 2
    with pytest.raises(RuntimeError, match="no element"):
        agent.act(parse("click #99"))
    with pytest.raises(RuntimeError, match="picture mode only"):
        agent.act(parse('press cmd+s'))
    with pytest.raises(RuntimeError, match="not on the allow-list"):
        agent.act(parse('open "Terminal"'))
    agent.close()


def test_picture_mode_refuses_a_point_outside_the_owned_window():
    router = FakeImageRouter('{"app": "Calculator", "controls": [{"label": "Button: 7", "x": 900, "y": 1}], "text": ""}')
    agent, backend = new_agent(router=router)
    agent.act(parse('open "Calculator"'))
    agent.observe()
    with pytest.raises(RuntimeError, match="refused"):
        agent.act(parse("click #1"))
    assert not [e for e in backend.events if e[0] == "click"]
    agent.close()


def test_text_mode_streams_live_frames_but_keeps_the_text_observation():
    router = FakeImageRouter()
    agent, backend = new_agent(observe="text", router=router)
    agent.act(parse('open "Calculator"'))
    assert agent.start_live(task_id="t1") is not None     # live mode is on during tasks (needs router)
    end = time.time() + 3.0
    while time.time() < end and agent._live.frames_sent < 1:
        time.sleep(0.05)
    assert agent._live.frames_sent >= 1
    obs = agent.observe()
    assert "picture" not in obs and obs["elements"]["#1"].startswith("Button:")
    assert ("decide", "live frame") in router.calls and ("decide", "image observe") not in router.calls
    agent.stop_live()
    assert agent.start_live(task_id="t1") is not None
    agent.stop_live()
    agent.close()
    no_router, _ = new_agent(observe="text", router=None)
    no_router.act(parse('open "Calculator"'))
    assert no_router.start_live(task_id="t1") is None
    no_router.close()
    with pytest.raises(ValueError):
        M.MacAgent(backend=FakeBackend(), observe="video")


def test_live_mode_streams_changed_frames_of_the_owned_window_only():
    router = FakeImageRouter()
    agent, backend = new_agent(router=router)
    agent.act(parse('open "Calculator"'))
    wid = next(iter(agent.owned))
    live = agent.start_live(task_id="t9")
    assert live is not None and live.running
    end = time.time() + 3.0
    while time.time() < end and live.frames_sent < 1:
        time.sleep(0.05)
    assert live.frames_sent >= 1
    assert any(c == ("decide", "live frame") for c in router.calls)
    assert set(backend.captures) == {wid}
    obs = agent.observe()                          # newest streamed observation, no extra call
    assert obs["picture"] is True and obs["elements"]["#1"] == "Button: 7 at (1,1)"
    calls_before = len(router.calls)
    agent.act(parse("click #1"))                   # live click at picture coords (scale 1 in live)
    assert agent.observe()["picture"] is True
    assert len(router.calls) <= calls_before + 2   # at most one image call per changed frame
    agent.stop_live()
    assert not live.running
    assert agent.last_live is not None and agent.last_live["frames_sent"] >= 1
    assert agent.last_live["tokens"] >= 0
    agent.close()


def test_live_mode_needs_a_router():
    agent, _ = new_agent(router=None)
    agent.act(parse('open "Calculator"'))
    assert agent.start_live(task_id="t1") is None
    with pytest.raises(RuntimeError, match="needs a router"):
        agent.observe()
    agent.close()


def test_close_stops_a_running_live_stream():
    router = FakeImageRouter()
    agent, _ = new_agent(router=router)
    agent.act(parse('open "Calculator"'))
    live = agent.start_live(task_id="t1")
    assert live is not None and live.running
    agent.close()
    assert not live.running
    assert agent.owned == {} and agent.allowed_pids == set()


# ---------- one_call picture lane (D1-D3): PicturePlanner + locate() + hardware click ----------

class FakeLocateRouter:
    """Router for PicturePlanner: locate() gets a 0..1000 grid answer through stream_json."""

    def __init__(self, answer='{"x": 500, "y": 500}'):
        self.answer = answer
        self.calls = []

    def stream_json(self, messages, parse, **kw):
        self.calls.append(kw.get("label"))
        return parse(self.answer)


def test_one_call_observes_png_and_size_without_a_model_call():
    router = FakeLocateRouter()
    agent, backend = new_agent(router=router)
    agent.picture_mode = "one_call"
    agent.act(parse('open "Calculator"'))
    obs = agent.observe()
    assert obs["picture"] is True and obs["elements"] == {} and obs["png"].startswith(b"\x89PNG")
    assert obs["size"] == [2, 2]
    assert router.calls == []


def test_one_call_picture_planner_locates_and_agent_hardware_clicks():
    from mirx.picture import PicturePlanner
    router = FakeLocateRouter('{"x": 500, "y": 500}')
    agent, backend = new_agent(router=router)
    agent.picture_mode = "one_call"
    agent.act(parse('open "Calculator"'))
    obs = agent.observe()
    planner = PicturePlanner(router, task_id="t")
    lines = list(planner("tap 7", obs))                 # named target -> locate() (D1)
    assert lines == ["click 1,1"]                       # 500,500 on a 2x2 picture
    assert router.calls == ["locate"]
    agent.act(parse(lines[0]))
    wid = next(iter(agent.owned))
    pid = agent._win_pids[wid]
    frame = backend.frame(agent._win_els[wid])
    clicks = [e for e in backend.events if e[0] == "click"]
    assert clicks == [("click", pid, frame[0] + frame[2] / 2.0, frame[1] + frame[3] / 2.0)]
    agent.close()


def test_one_call_refuses_coordinates_outside_the_picture():
    agent, backend = new_agent(router=FakeLocateRouter())
    agent.picture_mode = "one_call"
    agent.act(parse('open "Calculator"'))
    agent.observe()
    for bad in ("click 2,0", "click 0,2", "click -1,0", "click 9999,9999"):
        with pytest.raises(RuntimeError, match="outside the picture"):
            agent.act(parse(bad))
    assert [e for e in backend.events if e[0] == "click"] == []
    agent.close()


def test_screen_capture_png_returns_the_owned_window_only():
    agent, backend = new_agent()
    assert agent.screen_capture_png() is None              # no owned window yet
    agent.act(parse('open "Calculator"'))
    png = agent.screen_capture_png()
    assert png is not None and png.startswith(b"\x89PNG")
    wid = next(iter(agent.owned))
    assert set(backend.captures) == {wid}                  # only the window this agent launched
    agent.close()


def test_picture_observation_runs_the_pending_calculator_reset():
    """A picture task must not start with macOS Calculator's restored display (42): the deferred
    Clear + Basic reset runs on the first picture observation too."""
    backend = FakeBackend()
    build = backend.builders["com.apple.calculator"]

    def restored(pid):
        app = build(pid)
        app.display.attrs["AXValue"] = "42"
        return app

    backend.builders["com.apple.calculator"] = restored
    agent = M.MacAgent(backend=backend, router=FakeImageRouter(), observe="image", picture_mode="one_call")
    agent._sleep = lambda _s: None
    try:
        agent.act(parse('open "Calculator"'))
        obs = agent.observe()
        assert obs["png"].startswith(b"\x89PNG")
        wid = next(iter(agent.owned))
        tree = agent._dump(agent._win_els[wid])
        from mirx.agents.mac import _calculator_display
        assert _calculator_display(tree) == "0"
    finally:
        agent.close()
