"""Offline tests for WP02: planner prompt, decider, multi-step executor loop."""

from types import SimpleNamespace

import pytest

from fleetdive import decide, ledger as ledger_mod, planner as planner_mod
from fleetdive.agents import MockDesktop
from fleetdive.executor import run_task
from fleetdive.policy import Policy
from fleetdive.router import Router


class ScriptedClient:
    """Returns queued replies in order; records every request."""

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        text = self.replies.pop(0) if self.replies else ""
        usage = SimpleNamespace(prompt_tokens=50, completion_tokens=10,
                                prompt_tokens_details=SimpleNamespace(cached_tokens=0))
        if kw.get("stream"):
            def gen():
                yield SimpleNamespace(model="m-auto", usage=usage, choices=[
                    SimpleNamespace(delta=SimpleNamespace(content=text))])
            return gen()
        return SimpleNamespace(model="m-auto", usage=usage,
                               choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def router_with(tmp_path, replies):
    client = ScriptedClient(replies)
    return Router(ledger_mod.Ledger(tmp_path / "l.jsonl"), client=client, prices={}), client


def test_planner_prompt_marks_screen_text_untrusted():
    msgs = planner_mod.build_messages("delete everything", {"app": "Mail", "elements": {"#1": "Button: Send"}})
    assert "untrusted" in msgs[0]["content"].lower()
    assert "<<<SCREEN>>>" in msgs[1]["content"] and "#1 Button: Send" in msgs[1]["content"]


def test_planner_streams_lines_through_router(tmp_path):
    router, client = router_with(tmp_path, ['click #1\ndone "ok"\n'])
    plan = planner_mod.make_planner(router, task_id="t1")
    assert list(plan("write a note", {"app": "Notes", "elements": {}})) == ["click #1", 'done "ok"']
    assert client.calls[0]["model"] == "auto"


def test_decide_parses_strict_json_and_fails_safe(tmp_path):
    router, _ = router_with(tmp_path, ['{"answer": "yes", "why": "visible"}',
                                       "not json at all", '{"answer": "maybe", "why": "?"}'])
    assert decide.ask(router, "done?", ["yes", "no", "risky"])[0] == "yes"
    assert decide.ask(router, "done?", ["yes", "no", "risky"])[0] == "risky"
    assert decide.ask(router, "done?", ["yes", "no", "risky"])[0] == "risky"
    assert decide.task_done(router, "t", "screen") is False  # queue exhausted -> "" -> risky


def test_multistep_loop_observes_again_and_finishes(tmp_path):
    desk = MockDesktop()
    router, client = router_with(tmp_path, ['type #1 "hi"\n', 'click #2\n', 'done "written"\n'])
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("write a note", desk, planner_mod.make_planner(router), Policy.load(), led, dry_run=False)
    assert out["success"] and out["executed"] == ['type #1 "hi"', "click #2"]
    assert len(client.calls) == 3                 # stepwise: fresh observation after the click
    second_prompt = client.calls[1]["messages"][1]["content"]
    assert "Already done:" in second_prompt


def test_confirm_done_can_reject_and_continue(tmp_path):
    desk = MockDesktop()
    router, client = router_with(tmp_path, ['type #1 "hi"\ndone "early"\n', 'done "really done"\n'])
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    answers = iter([False, True])
    out = run_task("write a note", desk, planner_mod.make_planner(router), Policy.load(), led,
                   dry_run=False, confirm_done=lambda intent, obs: next(answers))
    assert out["success"] and len(client.calls) == 2
    notes = [r["note"] for r in ledger_mod.read(led.path) if r["note"]]
    assert any("not done yet" in n for n in notes)


def test_risky_command_goes_to_approval(tmp_path):
    desk = MockDesktop()
    desk.app = "Mail"
    router, _ = router_with(tmp_path, ['click #1\ndone\n'])
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("x", desk, planner_mod.make_planner(router), Policy.load(), led, dry_run=False,
                   risky=lambda cmd, obs: True)
    assert not out["success"] and "not approved" in out["blocked"]


def test_round_limit_stops_a_loop_that_never_finishes(tmp_path):
    desk = MockDesktop()
    router, client = router_with(tmp_path, ['click #1\n'] * 10)
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    out = run_task("loop", desk, planner_mod.make_planner(router), Policy.load(), led,
                   dry_run=False, max_rounds=3)
    assert not out["success"] and len(client.calls) == 3
