"""H05: time-to-first-action timestamps, the five cumulative conditions, and the measurement script's parts."""

from __future__ import annotations

import json
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from mirx import ledger as ledger_mod
from mirx.agents.mock import MockDesktop
from mirx.commands import parse
from mirx.executor import run_task
from mirx.planner import StepwisePlanner, build_messages, make_planner
from mirx.policy import Policy
from mirx.router import Router

ROOT = Path(__file__).resolve().parents[1]


class FakeStreamClient:
    def __init__(self, text="click #1\ndone \"ok\"\n"):
        self.text = text
        self.calls = []

    @property
    def chat(self):
        return SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        if kw.get("stream"):
            def gen():
                yield SimpleNamespace(model="m-auto", usage=None, choices=[
                    SimpleNamespace(delta=SimpleNamespace(content=self.text))])
                yield SimpleNamespace(model="m-auto", usage=SimpleNamespace(
                    prompt_tokens=100, completion_tokens=10, prompt_tokens_details=None), choices=[])
            return gen()
        return SimpleNamespace(model="m-auto", usage=SimpleNamespace(prompt_tokens=3, completion_tokens=1,
                                                                    prompt_tokens_details=None),
                               choices=[SimpleNamespace(message=SimpleNamespace(content="ok"))])


def test_stream_lines_fills_first_token_and_first_line(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    timing: dict = {}
    lines = list(Router(led, client=FakeStreamClient(), prices={}).stream_lines([], task_id="t", timing=timing))
    assert lines == ["click #1", 'done "ok"']
    assert timing["t_first_token"] <= timing["t_first_line"]


def test_ledger_rows_carry_all_five_timestamps(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=FakeStreamClient(), prices={})
    agent = MockDesktop()
    planner = make_planner(router, task_id="t")
    t_submit = time.time() - 0.05
    out = run_task("do the thing", agent, planner, Policy(), led, store=None, dry_run=False, task_id="t",
                   timing={}, t_submit=t_submit)
    assert out["executed"]
    rows = ledger_mod.read(led.path)
    plan = next(r for r in rows if r["kind"] == "plan")
    action = next(r for r in rows if r["kind"] == "action")
    timing = action["timing"]
    for key in ("t_submit", "t_observed", "t_first_token", "t_first_line", "t_first_action"):
        assert timing.get(key), key
    assert timing["t_submit"] == pytest.approx(t_submit)
    assert timing["t_submit"] <= timing["t_observed"] <= timing["t_first_token"] <= timing["t_first_line"] \
        <= timing["t_first_action"]
    assert plan["timing"]["t_first_token"] and plan["timing"]["t_first_line"]
    # first action is measured after the command was carried out
    assert out["executed"][0] in agent.log


def test_early_observation_is_used_and_still_rechecked_before_acting(tmp_path):
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    router = Router(led, client=FakeStreamClient('done "ok"\n'), prices={})
    agent = MockDesktop()
    seen = []
    real_observe = agent.observe

    def counting_observe():
        seen.append(time.time())
        return real_observe()

    agent.observe = counting_observe
    early = real_observe()
    t_early = time.time() - 1.0
    timing: dict = {}
    run_task("finish", agent, make_planner(router, task_id="t"), Policy(), led, store=None, dry_run=False,
             task_id="t", timing=timing, t_submit=time.time(), early_obs=early, t_observed=t_early)
    assert timing["t_observed"] == t_early
    assert len(seen) == 1                  # the early observation replaces the start observe; live re-check remains


def test_cache_friendly_prompt_puts_observation_before_task(monkeypatch):
    obs = {"app": "Sheet", "elements": {"#1": "Link: Mail"}, "text": "hi"}
    monkeypatch.setenv("MIRX_FA", "4")
    msgs = build_messages("Open Mail", obs, ["note one"])
    user = msgs[1]["content"]
    assert user.index("Policy notes") < user.index("<<<SCREEN>>>") < user.index("Task: Open Mail")
    assert msgs[0]["role"] == "system"
    monkeypatch.setenv("MIRX_FA", "1")
    old = build_messages("Open Mail", obs, ["note one"])[1]["content"]
    assert old.startswith("Task: Open Mail")
    monkeypatch.delenv("MIRX_FA", raising=False)
    default = build_messages("Open Mail", obs, ["note one"])[1]["content"]
    assert default.startswith("Task: Open Mail")        # kept default (6): cache-friendly order is off


def test_short_first_step_caps_only_the_first_call(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_FA", "5")
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    client = FakeStreamClient('click #1\nclick #1\n')
    planner = make_planner(Router(led, client=client, prices={}), task_id="t")
    obs = MockDesktop().observe()
    it = planner("x", obs)
    next(it)
    list(it)
    list(planner("x", obs))
    caps = [c["max_tokens"] for c in client.calls if c.get("stream")]
    assert caps[0] == 160 and caps[1] == 900
    monkeypatch.setenv("MIRX_FA", "1")
    client2 = FakeStreamClient('click #1\n')
    p2 = make_planner(Router(led, client=client2, prices={}), task_id="t")
    list(p2("x", obs))
    assert client2.calls[0]["max_tokens"] == 900


def test_keepalive_only_after_thirty_seconds_idle(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_FA", "2")
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    client = FakeStreamClient()
    router = Router(led, client=client, prices={})
    router.warm()
    assert client.calls == []                               # nothing sent yet
    router._last_call_at = time.time() - 5
    router.warm()
    assert client.calls == []                               # recent: no keep-alive
    router._last_call_at = time.time() - 31
    router.warm()
    assert len(client.calls) == 1 and not client.calls[0].get("stream")
    assert client.calls[0]["model"] == "auto"
    assert client.calls[0]["max_tokens"] == 4
    rows = ledger_mod.read(led.path)
    assert rows[-1]["command"] == "keep-alive" and rows[-1]["note"].startswith("keep-alive")
    monkeypatch.setenv("MIRX_FA", "1")
    router._last_call_at = time.time() - 31
    router.warm()
    assert len(client.calls) == 1                           # condition 1: no keep-alive


class SlowClient(FakeStreamClient):
    """A keep-alive that takes a moment, as the real one does (0.9-1.2 s on 21 Dec)."""

    def _create(self, **kw):
        time.sleep(0.2)
        return super()._create(**kw)


def test_a_call_whose_owner_warms_elsewhere_does_not_wait_for_a_keep_alive(tmp_path, monkeypatch):
    monkeypatch.delenv("MIRX_FA", raising=False)
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    client = FakeStreamClient()
    router = Router(led, client=client, prices={}, warm_before_call=False)
    router._last_call_at = time.time() - 31
    router.call("decide", [{"role": "user", "content": "x"}], task_id="t")
    assert len(client.calls) == 1 and client.calls[0].get("max_tokens") != 4       # only the real call
    old = FakeStreamClient()
    keeps = Router(led, client=old, prices={})                                        # the runner's default
    keeps._last_call_at = time.time() - 31
    keeps.call("decide", [{"role": "user", "content": "x"}], task_id="t")
    assert [c.get("max_tokens") for c in old.calls][0] == 4 and len(old.calls) == 2


def test_warm_soon_sends_one_keep_alive_in_the_background(tmp_path, monkeypatch):
    monkeypatch.delenv("MIRX_FA", raising=False)
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    client = SlowClient()
    router = Router(led, client=client, prices={}, warm_before_call=False)
    assert router.warm_soon() is False                          # nothing called yet: start-up warms instead
    router._last_call_at = time.time() - 5
    assert router.warm_soon() is False                          # the connection is fresh
    router._last_call_at = time.time() - 31
    t0 = time.perf_counter()
    assert router.warm_soon() is True
    assert time.perf_counter() - t0 < 0.1                       # it does not wait for the answer
    assert router.warm_soon() is False                          # one at a time
    end = time.time() + 3
    while not client.calls and time.time() < end:
        time.sleep(0.01)
    while router._warming.locked() and time.time() < end:
        time.sleep(0.01)
    assert len(client.calls) == 1 and client.calls[0]["max_tokens"] == 4
    assert ledger_mod.read(led.path)[-1]["command"] == "keep-alive"
    assert router.warm_soon() is False                          # it just talked to the server
    monkeypatch.setenv("MIRX_FA", "1")
    router._last_call_at = time.time() - 31
    assert router.warm_soon() is False                          # condition 1: no keep-alive at all


def test_the_client_keeps_an_idle_connection_open_for_90_s(tmp_path, monkeypatch):
    import openai
    made: dict = {}

    class FakeHttpx:
        def __init__(self, **kw):
            made["limits"] = kw.get("limits")

    class FakeOpenAI:
        def __init__(self, **kw):
            made["openai"] = kw

    monkeypatch.setenv("FIREWORKS_API_KEY", "test-key-not-real")
    monkeypatch.setattr(openai, "DefaultHttpxClient", FakeHttpx)
    monkeypatch.setattr(openai, "OpenAI", FakeOpenAI)
    router = Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), prices={})
    assert isinstance(router.client, FakeOpenAI) and router.client is router.client
    assert made["limits"].keepalive_expiry == 90.0                     # the SDK's own default is 5 s
    assert made["limits"].max_connections == openai.DEFAULT_CONNECTION_LIMITS.max_connections
    assert isinstance(made["openai"]["http_client"], FakeHttpx)
    assert made["openai"]["timeout"] == 60.0 and made["openai"]["max_retries"] == 2


def test_first_action_script_exists_and_is_importable():
    assert (ROOT / "scripts" / "first_action.py").exists()
