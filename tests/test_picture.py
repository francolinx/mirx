"""H07: browser agent in picture mode on the Practice Phone (marked: needs the sandbox browser)."""

from __future__ import annotations

import socket
import threading
import time

import pytest
import uvicorn

pytestmark = pytest.mark.browser

from mirx.agents.browser import BrowserAgent
from mirx.commands import parse
from mirx.router import RouteResult
from mirx.server.practice import CHECKER_TOKEN, create_app

C = {"X-Checker-Token": CHECKER_TOKEN}


class ScriptedImageRouter:
    """Returns the next scripted observation for each observe_image call (kind 'decide')."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def call(self, kind, messages, **kw):
        self.calls += 1
        obs = self.script[min(self.calls - 1, len(self.script) - 1)]
        return RouteResult(obs, "m-auto", 200, 30, 0, 500, None)


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def office():
    import json
    import urllib.request
    port = free_port()
    srv = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(url + "/", timeout=1).read()
            break
        except Exception:
            time.sleep(0.05)

    def state():
        req = urllib.request.Request(url + "/api/state", headers=C)
        return json.loads(urllib.request.urlopen(req, timeout=5).read())

    yield url, state
    srv.should_exit = True


HOME = ('{"app": "Home", "controls": [{"label": "Button: Settings", "x": 110, "y": 170}, '
        '{"label": "Button: Messages", "x": 250, "y": 170}], "text": "Home screen"}')
SETTINGS = ('{"app": "Settings", "controls": [{"label": "Button: Wi-Fi switch", "x": 296, "y": 96}, '
            '{"label": "Button: Bluetooth switch", "x": 296, "y": 160}], "text": "Settings"}')
AFTER = '{"app": "Settings", "controls": [{"label": "Button: Back", "x": 40, "y": 44}], "text": "Settings"}'
OUTSIDE = '{"app": "Settings", "controls": [{"label": "Button: Ghost", "x": 9999, "y": 9999}], "text": "x"}'


def test_picture_mode_reads_the_canvas_and_clicks_by_coordinates(office):
    # a single canvas is captured as the picture, so the model's coordinates are canvas pixels
    url, state = office
    router = ScriptedImageRouter([HOME, SETTINGS, AFTER])
    agent = BrowserAgent(base_url=url, observe="image", router=router, picture_mode="controls")
    try:
        agent.act(parse('open "Phone"'))
        obs = agent.observe()
        assert obs["app"] == "Home" and "#1" in obs["elements"]
        assert "Settings at (110,170)" in obs["elements"]["#1"]
        agent.act(parse("click #1"))                 # tap the Settings icon at (110,170)
        time.sleep(0.3)
        assert state()["phone"]["screen"] == "settings"
        obs = agent.observe()
        assert obs["app"] == "Settings"
        agent.act(parse("click #1"))                 # tap the Wi-Fi switch at (296,96)
        time.sleep(0.3)
        assert state()["phone"]["settings"]["Wi-Fi"] is False
        obs = agent.observe()
        assert router.calls == 3                     # one observe_image call per changed frame
        agent.act(parse("click #1"))                 # Back
        time.sleep(0.3)
        assert state()["phone"]["screen"] == "home"
    finally:
        agent.close()


def test_picture_mode_refuses_coordinates_outside_the_page(office):
    url, _ = office
    agent = BrowserAgent(base_url=url, observe="image", picture_mode="controls", router=ScriptedImageRouter([OUTSIDE]))
    try:
        agent.act(parse('open "Phone"'))
        obs = agent.observe()
        assert "#1" in obs["elements"]
        with pytest.raises(RuntimeError, match="outside the page") as exc:
            agent.act(parse("click #1"))
        assert "refused" not in str(exc.value)        # recoverable: the click was not made, the planner may retry
    finally:
        agent.close()


def test_text_mode_sees_nothing_readable_on_the_phone_page(office):
    url, _ = office
    agent = BrowserAgent(base_url=url)                 # text mode (default)
    try:
        agent.act(parse('open "Phone"'))
        obs = agent.observe()
        assert obs["elements"] == {} and obs["text"].strip() == ""
    finally:
        agent.close()


def test_picture_mode_open_taps_a_matching_element_label(office):
    url, state = office
    agent = BrowserAgent(base_url=url, observe="image", picture_mode="controls", router=ScriptedImageRouter([HOME, SETTINGS]))
    try:
        agent.act(parse('open "Phone"'))             # Practice Office app name: navigates as usual
        obs = agent.observe()
        assert "#1" in obs["elements"]
        agent.act(parse('open "Settings"'))          # a label on the picture: taps it
        time.sleep(0.3)
        assert state()["phone"]["screen"] == "settings"
        with pytest.raises(RuntimeError, match="no on-screen element named"):
            agent.act(parse('open "Nonexistent"'))   # recoverable error, not a refusal
    finally:
        agent.close()


def test_picture_mode_open_or_type_cannot_tap_a_delete_control(office):
    url, state = office
    danger = ('{"app": "Messages", "controls": [{"label": "Button: Delete (Zoe)", "x": 110, "y": 170}, '
              '{"label": "Button: Send", "x": 250, "y": 170}], "text": "Messages"}')
    agent = BrowserAgent(base_url=url, observe="image", picture_mode="controls", router=ScriptedImageRouter([danger]))
    try:
        agent.act(parse('open "Phone"'))
        obs = agent.observe()
        assert "Delete (Zoe)" in obs["elements"]["#1"]
        with pytest.raises(RuntimeError, match="use click #N"):
            agent.act(parse('open "Delete (Zoe)"'))          # would tap Delete without the gate
        with pytest.raises(RuntimeError, match="use click #N"):
            agent.act(parse('type #1 "x"'))                  # type taps the element too
        with pytest.raises(RuntimeError, match="use click #N"):
            agent.act(parse('open "Send"'))
        time.sleep(0.2)
        assert state()["phone"]["screen"] == "home"          # nothing was tapped
    finally:
        agent.close()



def test_live_mode_streams_frames_during_a_task(office):
    url, state = office
    router = ScriptedImageRouter([HOME, SETTINGS, SETTINGS])
    agent = BrowserAgent(base_url=url, observe="image", router=router, picture_mode="controls")
    try:
        agent.act(parse('open "Phone"'))
        live = agent.start_live(task_id="t-live")
        assert live is not None
        end = time.time() + 10
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.05)
        assert live.frames_sent >= 1                      # streamed before any observe() call
        obs = agent.observe()
        assert obs["app"] == "Home" and "#1" in obs["elements"]
        agent.act(parse("click #1"))
        time.sleep(0.3)
        assert state()["phone"]["screen"] == "settings"
        obs = agent.observe()                             # the streamed observation after the tap
        assert obs["app"] == "Settings"
        agent.stop_live()
        assert agent.last_live["frames_sent"] >= 2 and agent.last_live["tokens"] > 0
    finally:
        agent.close()


def test_live_mode_also_streams_frames_on_a_text_screen(office):
    """Text screens keep the text observation; live frames still stream while the task runs."""
    url, _ = office
    router = ScriptedImageRouter([HOME])
    agent = BrowserAgent(base_url=url, router=router)          # text mode (default)
    try:
        agent.act(parse('open "Mail"'))
        live = agent.start_live(task_id="t-text")
        assert live is not None
        end = time.time() + 10
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.05)
        assert live.frames_sent >= 1
        obs = agent.observe()
        assert obs["url"].endswith("/mail") and obs["elements"]       # text observation, not the picture
        agent.stop_live()
        assert agent.last_live["frames_sent"] >= 1
    finally:
        agent.close()


MESSAGES = ('{"app": "Messages", "controls": [{"label": "Button: Delete (Sam)", "x": 282, "y": 80}], "text": "Messages"}')
MESSAGES_SCROLLED = ('{"app": "Messages", "controls": [{"label": "Button: Delete (Zoe)", "x": 282, "y": 650}], '
                     '"text": "Messages scrolled"}')



class SwitchRouter:
    """HOME on the first call, Messages afterwards; switches to the scrolled list when told to."""

    def __init__(self):
        self.calls, self.scrolled = 0, False

    def call(self, kind, messages, **kw):
        self.calls += 1
        if self.calls == 1:
            return RouteResult(HOME, "m-auto", 100, 20, 0, 50, 0.0001)
        return RouteResult(MESSAGES_SCROLLED if self.scrolled else MESSAGES, "m-auto", 100, 20, 0, 50, 0.0001)


def test_live_mode_observation_is_fresh_after_scroll(office):
    url, state = office
    router = SwitchRouter()
    agent = BrowserAgent(base_url=url, observe="image", router=router, picture_mode="controls")
    try:
        agent.act(parse('open "Phone"'))
        live = agent.start_live(task_id="t-scroll")
        end = time.time() + 10
        while time.time() < end and live.frames_sent < 1:
            time.sleep(0.05)
        assert agent.observe()["app"] == "Home"
        agent.act(parse("click #2"))                 # Messages icon
        time.sleep(0.4)
        obs = agent.observe()
        assert "Delete (Sam)" in obs["elements"]["#1"]
        router.scrolled = True
        agent.act(parse("scroll down"))              # must also mark the streamed observation stale
        time.sleep(0.4)
        obs = agent.observe()
        assert "Delete (Zoe)" in obs["elements"]["#1"], obs      # not the pre-scroll observation
        agent.stop_live()
    finally:
        agent.close()
