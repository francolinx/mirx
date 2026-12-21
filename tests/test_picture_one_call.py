"""N03 / parts D1-D3: one call per picture step, two locates for risky clicks, closer look for small targets."""

from __future__ import annotations

import io
from types import SimpleNamespace

import pytest

from mirx import ledger as ledger_mod
from mirx.agents.mock import MockDesktop
from mirx.agents.screenshot import agree, locate, parse_locate
from mirx.executor import run_task
from mirx.picture import PicturePlanner, named_target
from mirx.policy import Policy


def png_bytes(w=400, h=800):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format="PNG")
    return buf.getvalue()


class FakeRouter:
    def __init__(self, locate_answers=None, chat_reply=""):
        self.locate_answers = list(locate_answers or [])
        self.chat_reply = chat_reply
        self.locate_calls, self.chat_calls = [], []

    def stream_json(self, messages, parse, **kw):
        self.locate_calls.append({"messages": messages, **kw})
        text = self.locate_answers.pop(0) if self.locate_answers else '{"not_found": true}'
        return parse(text)

    def chat(self, kind, messages, **kw):
        self.chat_calls.append((kind, messages, kw))
        return SimpleNamespace(text=self.chat_reply)


PNG = png_bytes()
OBS = {"app": "Screen", "picture": True, "elements": {}, "text": "", "size": [400, 800], "png": PNG}


def test_named_target_goes_straight_to_locate():
    assert named_target("tap Settings") == "Settings"
    assert named_target("Click Save.") == "Save"
    assert named_target("open Settings and turn on Bluetooth") is None   # multi-step: one-call path
    router = FakeRouter(locate_answers=['{"x": 500, "y": 250}'])
    lines = list(PicturePlanner(router)(("tap Settings"), OBS))
    assert lines == ["click 200,200"]                 # 500/1000*400, 250/1000*800
    assert len(router.locate_calls) == 1 and router.chat_calls == []


def test_not_found_is_a_clean_failure_and_never_a_click(tmp_path):
    router = FakeRouter(locate_answers=['{"not_found": true}'])
    planner = PicturePlanner(router)
    lines = list(planner("tap Ghost", OBS))
    assert lines and lines[0].startswith('done "cannot: Ghost not on screen"')

    class Agent(MockDesktop):
        def __init__(self):
            super().__init__()
            self.acted = []

        def observe(self):
            return dict(OBS)

        def act(self, cmd):
            self.acted.append(cmd.raw)

    agent = Agent()
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("tap Ghost", agent, planner, Policy(), led, store=None, dry_run=False, task_id="t")
    assert agent.acted == [] and out["success"] is False
    assert "not on screen" in (out["blocked"] or "")


def test_one_call_returns_one_command_line_with_coordinates():
    router = FakeRouter(chat_reply='click 120,340 "Wi-Fi switch"')
    lines = list(PicturePlanner(router)("On the phone, open Settings and turn off Wi-Fi.", OBS))
    assert lines == ["click 120,340"]
    kind, messages, kw = router.chat_calls[0]
    assert kind == "plan" and kw["deadline_s"] == 6.0
    assert messages[1]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert router.locate_calls == []


def test_one_call_risky_click_is_located_again_and_dropped_when_the_two_disagree():
    # model says (120, 340) px = (300, 425) on the grid; locate says (200, 200): more than 3% apart
    router = FakeRouter(chat_reply='delete 120,340 "Delete Bank"', locate_answers=['{"x": 200, "y": 200}'])
    lines = list(PicturePlanner(router)("On the phone, delete the message from Bank.", OBS))
    assert lines[0].startswith('done "cannot: Delete Bank not on screen"')
    assert len(router.locate_calls) == 1

    router = FakeRouter(chat_reply='delete 120,340 "Delete Bank"', locate_answers=['{"x": 305, "y": 420}'])
    lines = list(PicturePlanner(router)("On the phone, delete the message from Bank.", OBS))
    assert lines[0].startswith("delete ")                     # agreed: the verified point is used
    x, y = map(int, lines[0].split()[1].split(","))
    assert abs(x - 122) <= 2 and abs(y - 336) <= 2


def test_always_ask_agent_locates_every_click_again():
    # one-call path: the model's click is checked by an independent locate
    router = FakeRouter(chat_reply='click 100,100 "Weather"', locate_answers=['{"x": 900, "y": 900}'])
    lines = list(PicturePlanner(router, always_ask=True)("On the phone, open Weather and check the time.", OBS))
    assert lines[0].startswith('done "cannot: Weather not on screen"')
    assert len(router.locate_calls) == 1
    # named-target path: two independent locates, and they must agree
    router = FakeRouter(locate_answers=['{"x": 250, "y": 250}', '{"x": 900, "y": 900}'])
    lines = list(PicturePlanner(router, always_ask=True)("tap Weather", OBS))
    assert lines[0].startswith('done "cannot: Weather not on screen"') and len(router.locate_calls) == 2
    router = FakeRouter(locate_answers=['{"x": 250, "y": 250}', '{"x": 260, "y": 255}'])
    lines = list(PicturePlanner(router, always_ask=True)("tap Weather", OBS))
    assert lines == ["click 104,204"] and len(router.locate_calls) == 2   # the verified second answer


def test_agree_tolerance_is_3_percent_of_the_grid():
    assert agree({"x": 100, "y": 100}, {"x": 130, "y": 100}) == {"x": 130, "y": 100}
    assert agree({"x": 100, "y": 100}, {"x": 131, "y": 100}) == {"not_found": True}
    assert agree({"x": 100, "y": 100}, {"not_found": True}) == {"not_found": True}
    assert agree({"box": [100, 100, 200, 200]}, {"x": 150, "y": 150}) == {"x": 150, "y": 150}


def test_d3_small_box_crops_and_maps_the_answer_back():
    # first answer is a 10-unit box at grid (500,500): smaller than 2.5% -> crop, locate again, map back
    router = FakeRouter(locate_answers=['{"box": [500, 500, 510, 510]}', '{"x": 500, "y": 500}'])
    out = locate(router, PNG, "tiny switch")
    assert len(router.locate_calls) == 2
    assert "x" in out and abs(out["x"] - 505) <= 3 and abs(out["y"] - 505) <= 3


def test_locate_returns_first_complete_object_without_waiting_for_the_stream():
    """stream_json parses as soon as a complete object has arrived (real Router with a fake client)."""
    from mirx.ledger import Ledger
    from mirx.router import Router

    class SlowTail:
        def __init__(self):
            self.calls = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kw):
            def gen():
                yield SimpleNamespace(model="m", usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content='{"x": 10, '))])
                yield SimpleNamespace(model="m", usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content='"y": 20}'))])
                import time
                time.sleep(0.6)                  # the rest of the stream arrives late
                yield SimpleNamespace(model="m", usage=SimpleNamespace(prompt_tokens=50, completion_tokens=8,
                                                                       prompt_tokens_details=None), choices=[])
            return gen()

    import pathlib
    import tempfile
    led = Ledger(pathlib.Path(tempfile.mkdtemp()) / "l.jsonl")
    router = Router(led, client=SlowTail(), prices={})
    import time
    t0 = time.time()
    from mirx.agents.screenshot import _candidate
    out = router.stream_json([], lambda buf: _candidate(buf), task_id="t", deadline_s=2.0)
    took = time.time() - t0
    assert out == {"x": 10, "y": 20}
    assert took < 0.4                         # returned well before the 0.6 s late tail arrived
    time.sleep(0.9)                           # the drain thread finishes and logs the full usage
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["prompt_tokens"] == 50 and rows[0]["kind"] == "decide"


# ---------- browser: the one_call picture agent on the Practice Phone ----------

@pytest.mark.browser
def test_browser_one_call_observe_has_no_model_call_and_clicks_by_coordinates():
    import threading
    import time
    import uvicorn
    from mirx.agents.browser import BrowserAgent
    from mirx.commands import parse
    from mirx.server.practice import create_app

    app = create_app()
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    end = time.time() + 10
    while time.time() < end and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started
    url = f"http://127.0.0.1:{port}"
    agent = BrowserAgent(base_url=url, observe="image", router=None, live=False)
    try:
        agent.page.goto(url + "/phone", wait_until="domcontentloaded")
        obs = agent.observe()
        assert obs["picture"] is True and obs["elements"] == {} and obs["size"][0] > 100
        assert isinstance(obs["png"], bytes) and obs["png"][:4] == b"\x89PNG"
        assert agent.start_live() is None                     # one_call: no separate live frame stream
        with pytest.raises(RuntimeError, match="outside the picture"):
            agent.act(parse("click 9999,9999"))               # never clicks outside the picture
    finally:
        agent.close()
        srv.should_exit = True

def test_risky_second_locate_asks_for_the_control_in_words():
    router = FakeRouter(chat_reply='delete 150,300 "Delete (Bank)"',
                        locate_answers=['{"x": 375, "y": 375}'])
    lines = list(PicturePlanner(router)("On the phone, open Messages and delete the message from Bank.", OBS))
    assert lines == ["delete 150,300"]
    asked = router.locate_calls[0]["messages"][1]["content"][0]["text"]
    assert asked == "Find: the Delete control for Bank"

def test_locate_retries_an_intermittent_not_found():
    from mirx.agents.screenshot import locate
    router = FakeRouter(locate_answers=['{"not_found": true}', '{"x": 400, "y": 250}'])
    assert locate(router, PNG, "Bluetooth") == {"x": 400, "y": 250}
    assert len(router.locate_calls) == 2
    # truly absent: after the retries it is still a clean not_found
    absent = FakeRouter(locate_answers=[])
    assert locate(absent, PNG, "Ghost") == {"not_found": True}
    assert len(absent.locate_calls) >= 1


@pytest.mark.browser
def test_browser_one_call_pay_verb_clicks_by_coordinates():
    import json
    import socket
    import threading
    import time
    import urllib.request
    import uvicorn
    from mirx.agents.browser import BrowserAgent
    from mirx.commands import parse
    from mirx.server.practice import create_app

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(), host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    deadline = time.time() + 10
    while time.time() < deadline and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started
    url = f"http://127.0.0.1:{port}"

    def phone_state():
        with urllib.request.urlopen(url + "/api/page/phone", timeout=3) as r:
            return json.loads(r.read())

    agent = BrowserAgent(base_url=url, observe="image", router=None, live=False)
    try:
        agent.page.goto(url + "/phone", wait_until="domcontentloaded")
        obs = agent.observe()
        w, h = obs["size"]
        assert phone_state()["screen"] == "home"
        # the Settings app tile on the 360x720 canvas: (60,76)-(160,176) -> centre (110,126)
        x, y = int(round(w * 110 / 360)), int(round(h * 126 / 720))
        agent.act(parse(f"pay {x},{y}"))                  # same click path as send/delete
        deadline = time.time() + 5
        state = phone_state()
        while time.time() < deadline and state["screen"] != "settings":
            time.sleep(0.05)
            state = phone_state()
        assert state["screen"] == "settings"              # the pay click really reached the page
    finally:
        agent.close()
        srv.should_exit = True
