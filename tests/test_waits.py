"""N07 / part G1: waits checked on the machine (no model call)."""

from __future__ import annotations

import pytest

from mirx import ledger as ledger_mod
from mirx.agents.mock import MockDesktop
from mirx.commands import ParseError, parse
from mirx.executor import machine_wait, run_task
from mirx.planner import system_prompt
from mirx.policy import Policy


def test_wait_commands_parse():
    c = parse('wait until text "Saved"')
    assert (c.verb, c.target, c.text) == ("wait", "until text", "Saved")
    c = parse("wait until settled")
    assert (c.verb, c.target, c.text) == ("wait", "until settled", None)
    assert parse("wait 2").target == "2"
    for bad in ("wait until", "wait until text", "wait until noise"):
        with pytest.raises(ParseError):
            parse(bad)


class SlowText(MockDesktop):
    """Screen text becomes 'Saved' from the fourth observe on; the frame hash changes twice (h1, h2)
    and then stays 'same'."""

    def __init__(self, settle_after=2, never=False):
        super().__init__()
        self.n, self.settle_after, self.never, self.acted = 0, settle_after, never, []

    def observe(self):
        self.n += 1
        text = "Saved" if self.n > 3 else "Working"
        return {"app": "Sheet", "elements": {"#1": "Button: Save"}, "text": text}

    def frame_hash(self):
        self.n += 1
        return "same" if self.n > self.settle_after else f"h{self.n}"

    def act(self, cmd):
        self.acted.append(cmd.raw)


def test_machine_wait_until_text_sees_it_and_times_out():
    agent = SlowText()
    note = machine_wait(agent, parse('wait until text "Saved"'), poll=0.01, limit=1.0)
    assert "text seen" in note
    agent = SlowText(never=True)
    note = machine_wait(agent, parse('wait until text "Never there"'), poll=0.01, limit=0.15)
    assert "not seen" in note


def test_machine_wait_until_settled_waits_for_two_equal_hashes():
    agent = SlowText(settle_after=2)
    note = machine_wait(agent, parse("wait until settled"), poll=0.01, limit=1.0)
    assert "settled" in note


def test_executor_runs_a_machine_wait_without_acting_or_asking_the_planner_again(tmp_path):
    agent = SlowText()
    calls = []

    def plan(intent, obs):
        calls.append(intent)
        yield 'wait until text "Saved"'
        yield "click #1"
        yield 'done "ok"'

    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("save it", agent, plan, Policy(), led, store=None, dry_run=False, task_id="t")
    assert out["success"] is True
    assert agent.acted == ["click #1"]                  # the wait itself is not an action
    assert len(calls) == 1                              # no extra model call for the wait
    notes = [r.get("note") or "" for r in ledger_mod.read(led.path)]
    assert any(n.startswith("wait: text seen") for n in notes)


def test_planner_prompt_teaches_waits_and_the_switch_removes_them(monkeypatch):
    obs = {"app": "Sheet", "elements": {"#1": "Button: Save"}, "text": "", "url": "http://127.0.0.1/sheet"}
    prompt = system_prompt(obs)
    assert 'wait until text "<text>"' in prompt and "wait until settled" in prompt
    monkeypatch.setenv("MIRX_WAITS", "0")
    assert "wait until" not in system_prompt(obs)
