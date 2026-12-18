"""H11: the --real switch (real apps, prepared and not run). Tests use a fake console; nothing real is launched."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from mirx.agent_runner import (REAL_PHRASE, DispatcherClient, Runner, confirm_real, never_do_lines,
                               replay_allowed_in_real)
from mirx.agents.mock import MockDesktop
from mirx.policy import Policy
from mirx.replay import SkillStore

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "real-test-token"


# ---------- the confirmation phrase ----------

def test_real_mode_needs_a_person_at_the_keyboard():
    out = []
    assert confirm_real(input_fn=lambda _: REAL_PHRASE, print_fn=out.append, is_tty=False) is False
    assert any("refused" in line for line in out)
    assert confirm_real(input_fn=lambda _: REAL_PHRASE, print_fn=lambda _: None, is_tty=True) is True
    assert confirm_real(input_fn=lambda _: "yes", print_fn=lambda _: None, is_tty=True) is False
    assert confirm_real(input_fn=lambda _: REAL_PHRASE.lower(), print_fn=lambda _: None, is_tty=True) is False
    def eof(_):
        raise EOFError
    assert confirm_real(input_fn=eof, print_fn=lambda _: None, is_tty=True) is False


def test_real_mode_cli_refuses_an_unattended_run():
    out = subprocess.run([sys.executable, "-m", "mirx.agent_runner", "--real", "--agent", "mock", "--name", "x",
                          "--url", "http://127.0.0.1:1"],
                         input="", capture_output=True, text=True, timeout=60, cwd=str(ROOT),
                         env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert out.returncode == 2
    assert "Real mode was not confirmed" in out.stdout and "nothing was started" in out.stdout
    assert "REAL APPS MODE" not in out.stdout          # it refused before printing the banner


# ---------- the rules under --real ----------

def test_replay_is_off_for_skills_that_send_delete_or_pay():
    assert replay_allowed_in_real(["click #1", 'type #1 "hi"', "done"]) is True
    assert replay_allowed_in_real(["click #1", "send #3"]) is False
    assert replay_allowed_in_real(["delete #2"]) is False
    assert replay_allowed_in_real(["pay #4"]) is False
    assert replay_allowed_in_real(["not a command"]) is False


def test_never_do_list_is_shown_before_the_first_task():
    lines = never_do_lines(Policy(forbidden_apps=["Terminal", "1Password"], forbidden_verbs=["pay"],
                                  confirm_verbs=["send", "delete"]))
    text = "\n".join(lines)
    assert "Terminal" in text and "pay" in text and "always need approval: send, delete" in text


class FakeModel:
    def __init__(self, script):
        self.script, self.calls = script, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        prompt = kw["messages"][1]["content"]
        text = self.script(prompt)
        usage = SimpleNamespace(prompt_tokens=100, completion_tokens=20, prompt_tokens_details=None)
        if kw.get("stream"):
            def gen():
                yield SimpleNamespace(model="m-auto", usage=usage, choices=[
                    SimpleNamespace(delta=SimpleNamespace(content=text))])
            return gen()
        return SimpleNamespace(model="m-auto", usage=usage,
                               choices=[SimpleNamespace(message=SimpleNamespace(content="yes"))])


def test_real_runner_asks_approval_and_does_not_replay_a_sending_skill(tmp_path, monkeypatch):
    """With real=True: a saved skill containing a send is planned instead of replayed, and the send waits
    for the phone. A fake console confirms real mode; no real app is touched (MockDesktop)."""
    from tests.test_runner import PlannerClient, free_port, next_step, server  # noqa: F401 - reuse fixture
    import uvicorn
    from mirx import ledger as ledger_mod
    from mirx.router import Router
    from mirx.server.dispatcher import create_app

    port = free_port()
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            DispatcherClient(url, TOKEN, timeout=5)._call("GET", "/api/machines")
            break
        except Exception:
            time.sleep(0.05)
    try:
        # a saved skill for this intent that sends
        store = SkillStore(tmp_path / "r" / "skills_real-box.json")
        store.save("email the team", ["send #3", "done"], "Mail", expect={}, steps=[{"line": "send #3"}])
        agent = MockDesktop()
        agent.app = "Mail"
        model = FakeModel(lambda p: next_step(['send #3'], p))
        runner = Runner(DispatcherClient(url, TOKEN), "mock", "real-box", dry_run=True,   # dry_run is forced off
                        router=Router(ledger_mod.Ledger(tmp_path / "r" / "l.jsonl", machine="real-box"), client=model, prices={}),
                        runs_dir=tmp_path / "r", agent_factory=lambda: agent, approval_timeout=10, real=True)
        assert runner.dry_run is False and runner.real is True
        runner.agent = agent
        t = threading.Thread(target=runner.loop, kwargs={"once": True})
        t.start()
        client = DispatcherClient(url, TOKEN)
        for _ in range(100):
            if client._call("GET", "/api/machines"):
                break
            time.sleep(0.05)
        tid = client._call("POST", "/api/tasks", {"machine": runner.machine_id, "intent": "email the team"})["id"]
        aid = None
        for _ in range(200):
            pending = client._call("GET", "/api/approvals?status=pending")
            if pending:
                aid = pending[0]["id"]
                break
            time.sleep(0.05)
        assert aid is not None and pending[0]["command"] == "send #3"      # approval always asked
        assert agent.sent == []
        client._call("POST", f"/api/approvals/{aid}/decide", {"approve": True})
        t.join(timeout=15)
        task = {x["id"]: x for x in client._call("GET", "/api/tasks")}[tid]
        assert task["status"] == "done" and agent.sent == ["Mail"]
        assert len(model.calls) >= 1                                        # planned, not replayed
        rows = client._call("GET", "/api/ledger")
        assert any("replay off" in (r.get("note") or "") for r in rows)
    finally:
        srv.should_exit = True
        th.join(timeout=5)


def test_real_runner_replays_a_safe_skill(tmp_path):
    from tests.test_runner import free_port  # noqa: F401
    import uvicorn
    from mirx import ledger as ledger_mod
    from mirx.router import Router
    from mirx.server.dispatcher import create_app
    port = free_port()
    app = create_app(db_path=tmp_path / "d2.sqlite3", token=TOKEN)
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True)
    th.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            DispatcherClient(url, TOKEN, timeout=5)._call("GET", "/api/machines")
            break
        except Exception:
            time.sleep(0.05)
    try:
        agent = MockDesktop()
        store = SkillStore(tmp_path / "r" / "skills_real-box.json")
        store.save("write a note", ['type #1 "hi"', "done"], "Notes", expect={"#1": "Text area: note body"},
                   steps=[{"line": 'type #1 "hi"', "ref": "#1", "label": "Text area: note body"}])
        model = FakeModel(lambda p: 'done "should not be called"\n')
        runner = Runner(DispatcherClient(url, TOKEN), "mock", "real-box", dry_run=False,
                        router=Router(ledger_mod.Ledger(tmp_path / "r" / "l.jsonl", machine="real-box"), client=model, prices={}),
                        runs_dir=tmp_path / "r", agent_factory=lambda: agent, real=True)
        runner.agent = agent
        t = threading.Thread(target=runner.loop, kwargs={"once": True})
        t.start()
        client = DispatcherClient(url, TOKEN)
        for _ in range(100):
            if client._call("GET", "/api/machines"):
                break
            time.sleep(0.05)
        tid = client._call("POST", "/api/tasks", {"machine": runner.machine_id, "intent": "write a note"})["id"]
        t.join(timeout=15)
        task = {x["id"]: x for x in client._call("GET", "/api/tasks")}[tid]
        assert task["status"] == "done" and agent.note == "hi"
        assert model.calls == []                                            # replayed at zero model calls
    finally:
        srv.should_exit = True
        th.join(timeout=5)


def test_always_ask_agent_sends_every_action_to_approval(tmp_path):
    from mirx.commands import parse
    from mirx.executor import run_task
    from mirx.ledger import Ledger

    class MirrorPhone(MockDesktop):
        always_ask = True
        replay = False

    agent = MirrorPhone()
    asked = []

    def approve(cmd, rule):
        asked.append((cmd.raw, rule))
        return True

    out = run_task("type a note", agent, lambda intent, obs: iter(['type #1 "hi"', 'done "ok"']),
                   Policy(), Ledger(tmp_path / "l.jsonl"), dry_run=False, approve=approve)
    assert out["success"] and asked and asked[0][0] == 'type #1 "hi"'
    assert "every action" in asked[0][1]
    agent2 = MirrorPhone()
    out2 = run_task("type a note", agent2, lambda intent, obs: iter(['type #1 "hi"', 'done "ok"']),
                    Policy(), Ledger(tmp_path / "l2.jsonl"), dry_run=False, approve=lambda c, r: False)
    assert not out2["success"] and "not approved" in out2["blocked"] and agent2.note == ""


def test_agent_with_replay_false_never_replays(tmp_path):
    from mirx.executor import run_task
    from mirx.ledger import Ledger
    from mirx.replay import SkillStore

    class MirrorPhone(MockDesktop):
        always_ask = True
        replay = False

    store = SkillStore(tmp_path / "s.json")
    store.save("write a note", ['type #1 "saved"', "done"], "Notes", expect={}, steps=[])
    agent = MirrorPhone()
    calls = []

    def planner(intent, obs):
        calls.append(1)
        return iter(['type #1 "planned"', 'done "ok"'])

    out = run_task("write a note", agent, planner, Policy(), Ledger(tmp_path / "l.jsonl"), store=store,
                   dry_run=False, approve=lambda c, r: True)
    assert out["success"] and out["source"] == "planner" and calls and agent.note == "planned"


def test_windows_real_mode_apps_and_adopted_windows_left_open(monkeypatch):
    from mirx.agents import windows as W
    assert W.identify({"hwnd": 1, "pid": 5, "title": "Doc1 - Word"}, "word", lambda pid: "winword.exe") is True
    assert W.identify({"hwnd": 1, "pid": 5, "title": "Doc1 - Word"}, "word", lambda pid: "notepad.exe") is False
    assert "word" not in W.WindowsAgent().allowed_apps                 # sandbox agent: the three apps only
    real = W.WindowsAgent(real=True)
    assert {"word", "excel", "outlook"} <= real.allowed_apps
    with pytest.raises(RuntimeError, match="not on the allow-list"):
        real.launch("terminal")
    # an adopted (already open) real-app window is never closed by the agent
    posted = []
    fake_user32 = SimpleNamespace(PostMessageW=lambda h, m, w, l: posted.append(h))
    monkeypatch.setattr(W, "_user32", fake_user32)
    monkeypatch.setattr(W, "_enum_visible", lambda: [{"hwnd": 777, "pid": 5, "title": "Doc1 - Word",
                                                     "class": "OpusApp", "owner": 0}])
    agent = W.WindowsAgent(real=True)
    agent.owned[777] = "word"
    agent.adopted.add(777)
    agent._owned_dialogs = lambda: []
    agent.close()
    assert posted == []                                                 # Word left open with Franco's document
    assert agent.owned == {} and agent.adopted == set()
