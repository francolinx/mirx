"""P3: the phone chores practice set. Practice Phone actions, the confirm gate, phone typing refused by default."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from mirx import ledger as ledger_mod
from mirx.agent_runner import confirm_phone_typing
from mirx.commands import parse
from mirx.evals.suite import CHORE_TASKS
from mirx.executor import run_task
from mirx.policy import Policy
from mirx.server.practice import CHECKER_TOKEN, create_app as create_office

C = {"X-Checker-Token": CHECKER_TOKEN}


def test_ten_phone_chore_tasks_are_tagged_and_checked():
    assert len(CHORE_TASKS) == 10
    assert all("phone-chore" in t.tags and t.observe == "image" for t in CHORE_TASKS)
    assert len({t.id for t in CHORE_TASKS}) == 10


def test_each_phone_chore_action_reaches_its_check():
    client = TestClient(create_office())
    for task in CHORE_TASKS:
        client.post("/api/reset", headers=C)
        # do what the chore asks through the phone's own actions, then the task's check must pass
        act = lambda **b: client.post("/api/phone/action", json=b).json()
        if task.id == "c1":
            act(action="set_alarm", time="06:30")
        elif task.id == "c2":
            act(action="open", target="Reminders"); act(action="add_reminder", text="Call the dentist")
        elif task.id == "c3":
            act(action="open", target="Calendar"); act(action="add_event", title="Dentist 10:00")
        elif task.id == "c4":
            act(action="open", target="Messages"); act(action="reply_start", id=3)
            act(action="reply_text", text="Yes, see you then"); act(action="send_reply")
        elif task.id == "c5":
            act(action="open", target="Settings"); act(action="toggle", key="Do not disturb")
        elif task.id == "c6":
            act(action="open", target="Weather"); act(action="refresh_weather")
        elif task.id == "c7":
            act(action="open", target="Notes"); act(action="add_note", text="Milk, eggs, bread")
        elif task.id == "c8":
            act(action="open", target="Photos"); act(action="select_photo", id=2); act(action="add_to_album", album="Favorites")
        elif task.id == "c9":
            act(action="open", target="Mail"); act(action="unsubscribe", id=1); act(action="confirm_unsubscribe")
        elif task.id == "c10":
            act(action="open", target="Maps"); act(action="directions")
        state = client.get("/api/state", headers=C).json()
        assert task.check(state), f"{task.id}: its own actions did not satisfy its check"


def test_phone_chore_actions_refuse_unknown_presets():
    client = TestClient(create_office())
    client.post("/api/reset", headers=C)
    for body in ({"action": "set_alarm", "time": "23:59"}, {"action": "add_reminder", "text": "anything"},
                 {"action": "add_note", "text": "free text"}, {"action": "reply_text", "text": "custom"},
                 {"action": "add_to_album", "album": "Favorites"}):        # no photo picked yet
        r = client.post("/api/phone/action", json=body)
        assert r.status_code in (400, 404), body


def test_click_on_a_confirm_or_unsubscribe_control_needs_approval():
    policy = Policy()
    for label in ("Button: Confirm", "Button: Unsubscribe", "Button: Approve"):
        verdict = policy.check(parse("click #4"), element_label=label)
        assert verdict.decision == "confirm", label
    assert policy.check(parse("click #4"), element_label="Button: Reply").decision == "allow"


def test_typing_on_a_phone_surface_is_refused_by_default(tmp_path):
    class PictureAgent:
        observe_mode = "image"

        def __init__(self):
            self.acted = []

        def observe(self):
            return {"app": "Practice Phone", "elements": {"#1": "Field: text"}, "text": "", "picture": True}

        def act(self, cmd):
            self.acted.append(cmd.raw)

    planner = lambda intent, obs: iter(['type #1 "hello"', 'done "ok"'])     # noqa: E731
    agent = PictureAgent()
    out = run_task("type hello", agent, planner, Policy(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, task_id="t1")
    assert out["success"] is False and "phone surface" in (out["blocked"] or "")
    assert agent.acted == []                       # nothing typed

    agent2 = PictureAgent()
    agent2.allow_phone_typing = True               # only the explicit switch (with its phrase) allows it
    out2 = run_task("type hello", agent2, planner, Policy(), ledger_mod.Ledger(tmp_path / "l2.jsonl"),
                    dry_run=False, task_id="t2")
    assert out2["success"] is True and agent2.acted == ['type #1 "hello"']


def test_allow_phone_typing_needs_a_person_and_its_own_phrase():
    assert confirm_phone_typing(is_tty=False, print_fn=lambda *_: None) is False
    assert confirm_phone_typing(input_fn=lambda _: "ALLOW PHONE TYPING", is_tty=True, print_fn=lambda *_: None) is True
    assert confirm_phone_typing(input_fn=lambda _: "yes", is_tty=True, print_fn=lambda *_: None) is False
    assert confirm_phone_typing(input_fn=lambda _: "I AM AT THE KEYBOARD", is_tty=True, print_fn=lambda *_: None) is False

def test_picture_screens_never_replay_saved_taps(tmp_path):
    from mirx.replay import SkillStore
    from mirx.policy import Policy
    from mirx.executor import run_task
    from mirx import ledger as ledger_mod

    class PicAgent:
        observe_mode = "image"

        def __init__(self):
            self.acted = []

        def observe(self):
            return {"app": "Practice Phone", "picture": True, "elements": {}, "text": "", "size": [360, 720],
                    "png": b"x"}

        def act(self, cmd):
            self.acted.append(cmd.raw)

    store = SkillStore(tmp_path / "skills.json")
    store.save("tap Settings", ["click 10,20", "done"], "Practice Phone", expect={},
               steps=[{"line": "click 10,20", "ref": None, "label": ""}, {"line": "done", "ref": None, "label": ""}])
    agent = PicAgent()
    planner_calls = []

    def planner(intent, obs):
        planner_calls.append(intent)
        yield 'done "planned"'

    out = run_task("tap Settings", agent, planner, Policy(), ledger_mod.Ledger(tmp_path / "l.jsonl"),
                   store=store, dry_run=False, task_id="t1")
    assert planner_calls == ["tap Settings"]          # the planner ran; the saved taps were not replayed blind
    assert "click 10,20" not in agent.acted and out["source"] == "planner"
