"""Real match 2 fault: the strategist model chose `farm` about 30 times in a row.

Cause: the strategy system prompt listed the six intents with no criteria for choosing between
them, and the state sent to the model carried no memory of the previous intent, so the cheapest
answer (the default `farm`) was repeated by habit. Fix: the prompt now states what each intent
means in the state's numbers and tells the model to change when the numbers change; every model
call carries `previous_intent`. Offline, no network, no game.
"""

from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota import bridge  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402


class FakeResult:
    def __init__(self, text):
        self.text = text
        self.served_model = "fake-auto"
        self.prompt_tokens = 100
        self.completion_tokens = 10
        self.cost_usd = 0.0001


class RecordingRouter:
    def __init__(self, answers):
        self.answers = list(answers)
        self.calls: list[list[dict]] = []

    def call(self, kind, messages, **kw):
        self.calls.append(messages)
        return FakeResult(self.answers.pop(0) if self.answers else "farm")


def test_system_prompt_gives_criteria_for_every_intent_and_forbids_habit():
    s = bridge.SYSTEM
    for intent in bridge.INTENTS:
        assert intent in s, intent
    assert "previous_intent" in s and "habit" in s
    # every intent has its own guidance line, not just the bare list
    for word in ("push_lane:", "defend:", "group:", "attempt_objective:", "retreat:", "farm:"):
        assert word in s, word


def test_every_model_call_carries_the_previous_intent(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    router = RecordingRouter(["farm", "group"])
    strat = bridge.Strategist(router, led, min_interval_s=0.0, task_id="dota-test")
    d1 = strat.decide({"clock": 300, "heroes_alive_radiant": 5, "heroes_alive_dire": 5})
    assert d1["intent"] == "farm"
    d2 = strat.decide({"clock": 600, "heroes_alive_radiant": 5, "heroes_alive_dire": 2})
    assert d2["intent"] == "group"
    first = json.loads(router.calls[0][1]["content"])
    second = json.loads(router.calls[1][1]["content"])
    assert first["previous_intent"] == "farm"          # the initial default
    assert second["previous_intent"] == "farm"         # what the model chose last time
    # the caller's state dict is not mutated
    state = {"clock": 700}
    strat.decide(state)
    assert "previous_intent" not in state


def test_hung_strategy_call_is_abandoned_and_a_later_answer_wins(tmp_path):
    import threading
    import time
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    release_first = threading.Event()
    calls = {"n": 0}

    class SlowThenFast:
        def call(self, kind, messages, **kw):
            calls["n"] += 1
            if calls["n"] == 1:
                release_first.wait(5.0)
                return FakeResult("retreat")
            return FakeResult("group")

    strat = bridge.Strategist(SlowThenFast(), led, min_interval_s=0.0, task_id="dota-test",
                              worker_timeout_s=0.15)
    strat.request_intent({"clock": 100})
    time.sleep(0.25)                                  # first call is stuck past the timeout
    strat.request_intent({"clock": 105})              # abandons it and starts a new call
    assert strat.wait_idle(2.0)
    assert strat.intent == "group"
    release_first.set()                               # the abandoned answer arrives late: dropped
    time.sleep(0.1)
    assert strat.intent == "group"
    assert strat.fallbacks == 1
    assert any("timed out" in (r.get("note") or "") for r in
               [json.loads(x) for x in (tmp_path / "l.jsonl").read_text().splitlines() if x.strip()])
