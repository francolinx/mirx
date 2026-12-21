"""N05 / part C1: decision deadlines. Text: 2.5 s to the first token, retry once with a shorter prompt.
Picture: 6 s, retry once at half size, otherwise not found. A late answer is thrown away."""

from __future__ import annotations

import base64
import io
import json
import time
from types import SimpleNamespace

import pytest

from mirx import ledger as ledger_mod
from mirx.agents.screenshot import locate
from mirx.picture import PicturePlanner
from mirx.planner import StepwisePlanner, build_messages
from mirx.router import DeadlineMissed, Router, default_deadline


def png_bytes(w=400, h=800):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), "white").save(buf, format="PNG")
    return buf.getvalue()


def image_size_from_messages(messages) -> tuple[int, int]:
    url = messages[1]["content"][1]["image_url"]["url"]
    raw = base64.b64decode(url.split(",", 1)[1])
    from PIL import Image
    return Image.open(io.BytesIO(raw)).size


def test_default_deadlines_and_the_off_switch(monkeypatch):
    assert default_deadline(False) == 2.5 and default_deadline(True) == 6.0
    monkeypatch.setenv("MIRX_DEADLINE", "0")
    assert default_deadline(False) is None and default_deadline(True) is None


class PlannerRouter:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)          # "miss" or a list of lines
        self.calls = []

    def stream_lines(self, messages, **kw):
        self.calls.append({"messages": messages, **kw})
        out = self.outcomes.pop(0) if self.outcomes else []
        if out == "miss":
            raise DeadlineMissed("no first token in time")
        for line in out:
            yield line


def test_text_planner_retries_once_with_a_shorter_prompt():
    router = PlannerRouter(["miss", ["click #1", 'done "ok"']])
    p = StepwisePlanner(router, task_id="t", policy_notes=["send needs approval"], opts={})
    obs = {"app": "Mail", "elements": {f"#{i}": f"Button: B{i}" for i in range(1, 30)},
           "text": "x" * 1200, "history": [f"cmd{i}" for i in range(15)], "url": "http://127.0.0.1/mail"}
    lines = list(p("do the thing", obs))
    assert lines == ["click #1", 'done "ok"']
    assert len(router.calls) == 2
    first, second = router.calls
    assert first["deadline_s"] == 2.5 and second["deadline_s"] == 2.5
    assert second["label"] == "plan (short retry)"
    assert len(second["messages"][0]["content"]) < len(first["messages"][0]["content"])
    assert len(second["messages"][1]["content"]) < len(first["messages"][1]["content"])


def test_text_planner_gives_up_cleanly_after_a_second_miss():
    router = PlannerRouter(["miss", "miss"])
    p = StepwisePlanner(router, task_id="t", policy_notes=None, opts={})
    lines = list(p("do it", {"app": "Mail", "elements": {}, "text": ""}))
    assert lines == ['done "cannot: the model did not answer in time"']
    assert len(router.calls) == 2


def test_lines_that_arrived_in_time_are_kept_when_the_deadline_misses_later():
    class PartialThenMiss:
        def __init__(self):
            self.calls = 0

        def stream_lines(self, messages, **kw):
            self.calls += 1
            yield "click #1"
            raise DeadlineMissed("late")

    r = PartialThenMiss()
    p = StepwisePlanner(r, task_id="t", policy_notes=None, opts={})
    assert list(p("do it", {"app": "Mail", "elements": {}, "text": ""})) == ["click #1"]
    assert r.calls == 1                          # no retry: the first command already ran


def test_planner_passes_no_deadline_when_disabled(monkeypatch):
    monkeypatch.setenv("MIRX_DEADLINE", "0")
    router = PlannerRouter([["done"]])
    list(StepwisePlanner(router, task_id="t", policy_notes=None, opts={})("x", {"app": "A"}))
    assert router.calls[0]["deadline_s"] is None


class LocateRouter:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def stream_json(self, messages, parse, **kw):
        self.calls.append({"messages": messages, **kw})
        out = self.outcomes.pop(0)
        if out == "miss":
            raise DeadlineMissed("late")
        return parse(out)


def test_locate_retries_once_at_half_size_and_gives_up_as_not_found():
    png = png_bytes(400, 800)
    router = LocateRouter(["miss", '{"x": 500, "y": 500}'])
    out = locate(router, png, "Settings")
    assert out == {"x": 500, "y": 500}
    assert len(router.calls) == 2
    assert image_size_from_messages(router.calls[0]["messages"]) == (400, 800)
    assert image_size_from_messages(router.calls[1]["messages"]) == (200, 400)
    assert router.calls[0]["deadline_s"] == 6.0 and router.calls[1]["deadline_s"] == 6.0

    router = LocateRouter(["miss", "miss"])
    assert locate(router, png, "Settings") == {"not_found": True}
    assert len(router.calls) == 2


class ChatRouter:
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.calls = []

    def chat(self, kind, messages, **kw):
        self.calls.append({"messages": messages, **kw})
        out = self.outcomes.pop(0)
        if out == "miss":
            raise DeadlineMissed("late")
        return SimpleNamespace(text=out)


OBS = {"app": "Screen", "picture": True, "elements": {}, "text": "", "size": [400, 800], "png": png_bytes()}


def test_picture_step_retries_at_half_size_then_answers_not_found():
    router = ChatRouter(["miss", 'click 120,340 "Wi-Fi"'])
    lines = list(PicturePlanner(router)("On the phone, turn off Wi-Fi and open Settings.", OBS))
    assert lines == ["click 120,340"]
    assert len(router.calls) == 2
    assert image_size_from_messages(router.calls[0]["messages"]) == (400, 800)
    assert image_size_from_messages(router.calls[1]["messages"]) == (200, 400)
    assert router.calls[0]["deadline_s"] == 6.0

    router = ChatRouter(["miss", "miss"])
    lines = list(PicturePlanner(router)("On the phone, turn off Wi-Fi and open Settings.", OBS))
    assert lines == ['done "cannot: the picture step timed out"']


def test_late_answer_is_thrown_away_by_the_router(tmp_path):
    """A streamed answer that arrives after the deadline is cancelled, logged and never used."""
    class Slow:
        def __init__(self):
            self.calls = 0
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kw):
            self.calls += 1
            if self.calls == 1:
                def slow():
                    time.sleep(0.15)
                    yield SimpleNamespace(model="m", usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content='LATE\n'))])
                return slow()
            def fast():
                yield SimpleNamespace(model="m", usage=SimpleNamespace(prompt_tokens=10, completion_tokens=2,
                                                                       prompt_tokens_details=None),
                                      choices=[SimpleNamespace(delta=SimpleNamespace(content='FRESH\n'))])
            return fast()

    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=Slow(), prices={})
    got = []
    try:
        for line in router.stream_lines([], task_id="t", deadline_s=0.05):
            got.append(line)
    except DeadlineMissed:
        pass
    assert got == []                             # the late line never arrived in time
    got2 = list(router.stream_lines([], task_id="t", deadline_s=1.0))
    assert got2 == ["FRESH"]
    rows = ledger_mod.read(led.path)
    assert rows[0]["note"] == "deadline_missed"
    assert rows[1]["ttft_ms"] is not None and rows[1]["ttft_ms"] >= 0

def test_slow_stream_open_counts_against_the_deadline(tmp_path):
    """Waiting on the model to open the stream is model wait, so it counts toward deadline_s."""
    class SlowOpen:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kw):
            time.sleep(0.1)
            def gen():
                yield SimpleNamespace(model="m", usage=None,
                                      choices=[SimpleNamespace(delta=SimpleNamespace(content='click #1\n'))])
            return gen()

    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=SlowOpen(), prices={})
    with pytest.raises(DeadlineMissed):
        list(router.stream_lines([], task_id="t", deadline_s=0.02))
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["note"] == "deadline_missed"


def test_executor_time_between_lines_does_not_count_against_the_deadline(tmp_path):
    """The deadline counts model waits only: slow work between two lines must not cancel the stream."""
    class Stream:
        def __init__(self):
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kw):
            def gen():
                yield SimpleNamespace(model="m", usage=None,
                                      choices=[SimpleNamespace(delta=SimpleNamespace(content="click #1\n"))])
                time.sleep(0.005)
                yield SimpleNamespace(model="m", usage=None,
                                      choices=[SimpleNamespace(delta=SimpleNamespace(content='done "ok"\n'))])
            return gen()

    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=Stream(), prices={})
    it = router.stream_lines([], task_id="t", deadline_s=0.05)
    assert next(it) == "click #1"
    time.sleep(0.12)                             # the executor acts on line 1 before asking for line 2
    assert list(it) == ['done "ok"']
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["note"] is None


def test_empty_reply_then_missed_retry_ends_cleanly():
    # first reply is empty (no lines), the empty-reply retry misses its deadline: clean "cannot", no exception
    router = PlannerRouter([[], "miss"])
    p = StepwisePlanner(router, task_id="t", policy_notes=None, opts={})
    lines = list(p("do it", {"app": "Mail", "elements": {}, "text": ""}))
    assert lines == ['done "cannot: the model did not answer in time"']
    assert len(router.calls) == 2 and router.calls[1]["label"] == "plan (retry)"

def test_a_timeout_while_opening_the_stream_counts_as_a_missed_deadline(tmp_path):
    from mirx.ledger import Ledger
    from mirx.router import Router

    class APITimeoutError(Exception):
        pass

    class Completions:
        def create(self, **kw):
            raise APITimeoutError("Request timed out.")

    class Client:
        chat = SimpleNamespace(completions=Completions())

    r = Router(Ledger(tmp_path / "l.jsonl"))
    r._client = Client()
    with pytest.raises(DeadlineMissed):
        list(r.stream_lines([{"role": "user", "content": "x"}], deadline_s=2.5, label="plan"))
    with pytest.raises(DeadlineMissed):
        r.stream_json([{"role": "user", "content": "x"}], lambda b: None, deadline_s=6.0)
    rows = [json.loads(l) for l in (tmp_path / "l.jsonl").read_text(encoding="utf-8").splitlines()]
    assert rows and all(row.get("note") == "deadline_missed" for row in rows)
