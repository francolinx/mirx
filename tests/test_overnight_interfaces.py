"""N01: the shared overnight interfaces (OVERNIGHT.md section 5): drag/hold, iphone chords, TakeoverWatch,
locate(), deadline_s on router.chat and stream_lines, and the executor pausing with state paused_by_user."""

from __future__ import annotations

import time
from types import SimpleNamespace

import pytest

from mirx import ledger as ledger_mod
from mirx.agents import guards
from mirx.agents.mock import MockDesktop
from mirx.agents.screenshot import locate, parse_locate
from mirx.commands import ParseError, parse
from mirx.executor import run_task
from mirx.policy import Policy
from mirx.router import DeadlineMissed, Router


# ---------- commands ----------

def test_drag_and_hold_parse():
    d = parse("drag #3 #9")
    assert (d.verb, d.target, d.text) == ("drag", "#3", "#9")
    h = parse("hold ctrl 800")
    assert (h.verb, h.target, h.text) == ("hold", "ctrl", "800")
    for bad in ("drag #3", "drag #1 #2 #3", "hold ctrl", "hold ctrl 0", "hold ctrl 99999", "hold ctrl soon"):
        with pytest.raises(ParseError):
            parse(bad)


# ---------- iphone chords ----------

def test_iphone_chords_allow_exactly_home_app_switcher_spotlight_return():
    for ok in ("cmd+1", "cmd+2", "cmd+3", "return", "cmd+2"):
        assert guards.chord_allowed(ok, "iphone"), ok
    for bad in ("cmd+4", "cmd+s", "cmd+tab", "cmd+space", "cmd+q", "a", "ctrl+c", "cmd+1+2", "{ENTER}", ""):
        assert not guards.chord_allowed(bad, "iphone"), bad


# ---------- takeover watch ----------

def test_takeover_watch_reads_only_the_injected_flag():
    w = guards.TakeoverWatch()
    assert w.touched() is False
    w.on_flags(guards.TakeoverWatch._LLKHF_INJECTED, mouse=False)        # Mirx's own synthetic key
    w.on_flags(guards.TakeoverWatch._LLMHF_INJECTED, mouse=True)         # Mirx's own synthetic click
    assert w.touched() is False
    w.on_flags(0, mouse=False)                                            # a physical key
    assert w.touched() is True
    w.clear()
    assert w.touched() is False
    w.on_flags(0, mouse=True)                                             # a physical mouse move
    assert w.touched() is True


def test_takeover_watch_start_stop_are_safe_off_windows_or_on():
    w = guards.TakeoverWatch()
    w.start()
    try:
        assert w.touched() is False
    finally:
        w.stop()
    w.stop()          # stopping twice is fine


# ---------- executor pause ----------

class _Agent(MockDesktop):
    def __init__(self):
        super().__init__()
        self.acted = []

    def act(self, cmd):
        self.acted.append(cmd.raw)


def test_executor_pauses_before_acting_when_touched(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    agent = _Agent()
    w = guards.TakeoverWatch()
    w.on_flags(0, mouse=True)                 # a physical event
    planner = lambda intent, obs: ["click #1", 'done "ok"']
    out = run_task("do it", agent, planner, Policy(), led, store=None, dry_run=False, task_id="t", takeover=w)
    assert out["state"] == "paused_by_user" and out["success"] is False
    assert agent.acted == []                  # the action never ran
    assert any(r.get("note", "").startswith("paused by user") for r in ledger_mod.read(led.path))


def test_executor_runs_normally_when_only_injected_input_happened(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    agent = _Agent()
    w = guards.TakeoverWatch()
    w.on_flags(guards.TakeoverWatch._LLKHF_INJECTED)   # Mirx's own typing
    out = run_task("do it", agent, lambda i, o: ['done "ok"'], Policy(), led, store=None,
                   dry_run=False, task_id="t", takeover=w)
    assert out["state"] == "done" and out["success"] is True


# ---------- router deadlines ----------

class _TimeoutClient:
    def __init__(self):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        raise TimeoutError("no answer")


class _SlowStreamClient:
    def __init__(self, delay=0.05):
        self.delay = delay
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        def gen():
            yield SimpleNamespace(model="m", usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content="click #1\n"))])
            time.sleep(self.delay)
            yield SimpleNamespace(model="m", usage=None, choices=[SimpleNamespace(delta=SimpleNamespace(content='done "ok"\n'))])
        return gen()


def test_chat_deadline_miss_logs_and_raises(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=_TimeoutClient(), prices={})
    with pytest.raises(DeadlineMissed):
        router.chat("decide", [{"role": "user", "content": "x"}], task_id="t", deadline_s=0.5)
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["note"] == "deadline_missed"


def test_stream_deadline_miss_cancels_logs_and_raises(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=_SlowStreamClient(), prices={})
    got = []
    with pytest.raises(DeadlineMissed):
        for line in router.stream_lines([], task_id="t", deadline_s=0.01):
            got.append(line)
    assert got == ["click #1"]               # the first line arrived in time; the late answer was thrown away
    rows = ledger_mod.read(led.path)
    assert len(rows) == 1 and rows[0]["note"] == "deadline_missed"


# ---------- locate ----------

class _TextRouter:
    def __init__(self, text):
        self.text = text

    def chat(self, kind, messages, **kw):
        assert kw.get("deadline_s") == 6.0
        return SimpleNamespace(text=self.text, served_model="m", prompt_tokens=1, completion_tokens=1,
                               cached_tokens=0, latency_ms=1, cost_usd=None)


def test_locate_returns_exactly_one_shape_on_the_0_1000_grid():
    png = b"\x89PNG fake"
    assert locate(_TextRouter('{"x": 120, "y": 400}'), png, "Settings") == {"x": 120, "y": 400}
    assert locate(_TextRouter('ok {"box": [10, 20, 300, 500]} done'), png, "Save") == {"box": [10, 20, 300, 500]}
    assert locate(_TextRouter('{"start": {"x": 1, "y": 2}, "end": {"x": 3000, "y": -5}}'), png, "slider") == \
        {"start": {"x": 1, "y": 2}, "end": {"x": 1000, "y": 0}}
    assert locate(_TextRouter('{"not_found": true}'), png, "Ghost") == {"not_found": True}
    assert locate(_TextRouter("I cannot see it"), png, "Ghost") == {"not_found": True}
    assert parse_locate('{"x": "left"}') == {"not_found": True}
    assert parse_locate('{"x": 5}') == {"not_found": True}
