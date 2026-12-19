"""N06 / parts D4 and F4 on Windows: mss capture of one owned window, WindowsAgent(observe="image"),
live frames for desktop apps, drag and hold (one line drawn in a self-launched Paint)."""

from __future__ import annotations

import time

import pytest

from mirx.commands import parse
from mirx.router import RouteResult

pytestmark = pytest.mark.windows


class FakeRouter:
    def __init__(self):
        self.calls = []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, kw.get("label")))
        return RouteResult('{"app": "Paint", "controls": [{"label": "Button: Brush", "x": 50, "y": 50}], '
                           '"text": "Paint"}', "m-auto", 100, 10, 0, 50, None)


def _changed_pixels(a: bytes, b: bytes) -> int:
    from io import BytesIO
    from PIL import Image, ImageChops
    ia, ib = Image.open(BytesIO(a)).convert("L"), Image.open(BytesIO(b)).convert("L")
    if ia.size != ib.size:
        return 10 ** 9
    diff = ImageChops.difference(ia, ib)
    return sum(1 for v in diff.getdata() if v > 20)


def test_paint_drag_through_the_picture_lane_draws_one_line():
    from pathlib import Path
    from mirx.agents.windows import WindowsAgent
    from mirx.agents.windows_capture import window_rect
    # open Paint on a fresh blank canvas inside runs/: Paint remembers the last canvas size, and a drag
    # that crosses a canvas-edge resize handle would resize the canvas instead of drawing a line
    runs = Path(__file__).resolve().parents[1] / "runs"
    runs.mkdir(exist_ok=True)
    canvas_file = runs / "test_paint_canvas.png"
    from PIL import Image
    Image.new("RGB", (1000, 720), (255, 255, 255)).save(canvas_file)
    agent = WindowsAgent(observe="image", router=FakeRouter())
    try:
        hwnd = agent.launch("paint", str(canvas_file.resolve()))
        agent._wrapper(hwnd).set_focus()
        time.sleep(0.8)
        obs = agent.observe()
        assert obs["picture"] is True and obs["elements"] == {} and isinstance(obs["png"], bytes)
        w, h = obs["size"]
        assert w > 100 and h > 100
        before = obs["png"]
        # one line across the middle of the canvas (well inside the edge handles)
        x1, y1 = int(w * 0.35), int(h * 0.55)
        x2, y2 = int(w * 0.70), int(h * 0.55)
        agent.act(parse(f"drag {x1},{y1} {x2},{y2}"))
        time.sleep(0.4)
        after = agent.observe()["png"]
        assert _changed_pixels(before, after) > 50, "the drag must draw visible pixels in the window picture"
        assert window_rect(hwnd) is not None      # the window is still there (the drag did not resize the canvas away)
    finally:
        agent.close()
        canvas_file.unlink(missing_ok=True)


def test_picture_coordinates_outside_the_window_are_refused():
    from mirx.agents.windows import WindowsAgent
    agent = WindowsAgent(observe="image")
    try:
        agent.launch("notepad")
        agent.observe()
        with pytest.raises(RuntimeError, match="outside the picture"):
            agent.act(parse("click 99999,99999"))
    finally:
        agent.close()


def test_hold_key_in_text_mode_and_live_frames_for_desktop_apps():
    from mirx.agents.windows import WindowsAgent
    router = FakeRouter()
    agent = WindowsAgent(observe="text", router=router)
    try:
        agent.launch("notepad")
        agent.observe()
        agent.act(parse("hold ctrl 150"))          # held and released; nothing raised
        with pytest.raises(RuntimeError, match="not allowed"):
            agent.act(parse("hold win 100"))       # system key refused
        live = agent.start_live(task_id="t-win-live")
        assert live is not None
        end = time.time() + 10
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.05)
        assert live.frames_sent >= 1 and router.calls      # a frame of the owned window went through the router
        agent.stop_live()
        assert agent.last_live["frames_sent"] >= 1
    finally:
        agent.close()
