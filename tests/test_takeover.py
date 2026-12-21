"""N04 / part E1: takeover detection. A physical mouse or keyboard event pauses the task (state
paused_by_user) before the next action; Mirx's own injected input never trips it."""

from __future__ import annotations

import json
import socket
import threading
import time

import pytest
import uvicorn
from fastapi.testclient import TestClient

from mirx import ledger as ledger_mod
from mirx.agent_runner import Runner
from mirx.agents import guards
from mirx.agents.guards import TakeoverWatch
from mirx.commands import parse
from mirx.executor import run_task
from mirx.policy import Policy
from mirx.server.dispatcher import create_app

TOKEN = "takeover-test-token"
H = {"X-Fleet-Token": TOKEN}


class Board:
    def __init__(self):
        self.acted = []

    def observe(self):
        return {"app": "Board", "elements": {"#1": "Button: One"}, "text": "Board"}

    def act(self, cmd):
        self.acted.append(cmd.raw)

    def reset(self):
        pass

    def close(self):
        pass


def _plan(intent, obs):
    if obs.get("history"):
        yield 'done "ok"'
        return
    yield "click #1"


_plan.stepwise = True


def test_executor_pauses_within_the_200ms_budget_on_a_physical_event(tmp_path):
    w = TakeoverWatch()
    w.start()
    try:
        agent = Board()
        w.on_flags(0, mouse=False)                      # a physical key event (simulated hook callback)
        t0 = time.time()
        out = run_task("click one", agent, _plan, Policy(), ledger_mod.Ledger(tmp_path / "l.jsonl"), store=None,
                       dry_run=False, task_id="t", takeover=w)
        assert out["state"] == "paused_by_user" and agent.acted == []
        assert time.time() - t0 < 0.2
    finally:
        w.stop()


def test_executor_ignores_injected_events_from_both_hooks(tmp_path):
    w = TakeoverWatch()
    w.on_flags(TakeoverWatch._LLKHF_INJECTED, mouse=False)
    w.on_flags(TakeoverWatch._LLMHF_INJECTED, mouse=True)
    agent = Board()
    out = run_task("click one", agent, _plan, Policy(), ledger_mod.Ledger(tmp_path / "l.jsonl"), store=None,
                   dry_run=False, task_id="t", takeover=w)
    assert out["state"] == "done" and out["success"] is True and agent.acted == ["click #1"]


class _Client:
    def __init__(self):
        self.finished, self.ledger_rows, self.approvals = [], [], []

    def register(self, *a, **k):
        return {"machine_id": "m1", "policy": "[policy]\n"}

    def push_ledger(self, tid, rows):
        self.ledger_rows.extend(rows)

    def finish(self, tid, result):
        self.finished.append((tid, result))

    def ask_approval(self, tid, machine, command, rule):
        self.approvals.append((command, rule))
        return len(self.approvals)

    def wait_approval(self, aid, timeout=0):
        return True


def test_runner_reports_paused_by_user(tmp_path):
    class NoRouter:
        pass

    agent = Board()
    watch = TakeoverWatch()
    watch.on_flags(0, mouse=True)                        # the person touched the mouse
    r = Runner(_Client(), "mock", "laptop", dry_run=False, runs_dir=tmp_path, agent_factory=lambda: agent)
    r.agent = agent
    r.machine_id = "m1"
    r.policy = Policy()
    r.takeover = watch
    from mirx.ledger import Ledger

    class _Router:
        def __init__(self, led):
            self.ledger = led

        def stream_lines(self, messages, **kw):
            yield "click #1"
            yield 'done "ok"'

    r.router = _Router(Ledger(tmp_path / "l.jsonl", machine="laptop"))
    r.run_one({"id": "t1", "intent": "click one"})
    tid, result = r.client.finished[-1]
    assert tid == "t1" and result["result"]["state"] == "paused_by_user"
    assert agent.acted == []


@pytest.mark.windows
def test_live_notepad_mirx_own_typing_does_not_trip_the_watch():
    from mirx.agents.windows import WindowsAgent
    w = TakeoverWatch().start()
    agent = WindowsAgent()
    try:
        agent.launch("notepad")
        # type into the document through the agent's own path (UIA value), then send real injected keys
        obs = agent.observe()
        target = next((ref for ref, label in obs["elements"].items() if "Document" in label or "Edit" in label), None)
        if target:
            agent.act(parse(f'type {target} "hello from mirx"'))
        from pywinauto.keyboard import send_keys
        send_keys("mirx keys", with_spaces=True)             # injected key events (as the agent's press/type use)
        time.sleep(0.3)
        assert w.touched() is False, "Mirx's own typing must not count as a takeover"
    finally:
        w.stop()
        agent.close()


@pytest.mark.browser
def test_cockpit_shows_you_took_control_with_continue_and_stop(tmp_path):
    from playwright.sync_api import sync_playwright
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)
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
    try:
        c = TestClient(app)
        mid = c.post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"}).json()["machine_id"]
        tid = c.post("/api/tasks", headers=H, json={"machine": mid, "intent": "type the note"}).json()["id"]
        c.post(f"/api/tasks/{tid}/result", headers=H,
               json={"success": False, "result": {"state": "paused_by_user", "blocked": "paused by user"}})
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"http://127.0.0.1:{port}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".takeover", timeout=10000)
            assert "You took control" in page.inner_text(".takeover")
            page.click(".takeover button[data-act=continue]")
            page.wait_for_timeout(500)
            tasks = c.get("/api/tasks", headers=H).json()
            assert any(t["intent"] == "type the note" and t["status"] == "queued" for t in tasks)
            page.wait_for_selector(".takeover", timeout=10000)
            page.click(".takeover button[data-act=stop]")
            page.wait_for_timeout(400)
            assert c.get("/api/tasks", headers=H).json()[0]["status"] in ("stopped", "queued")
            br.close()
    finally:
        srv.should_exit = True

def test_a_paused_task_does_not_pause_the_next_one_continue_works(tmp_path):
    """Mac request #15: one stray physical event paused every later task; the runner clears the watch
    before each task so the cockpit's Continue (a new task) can act."""
    from types import SimpleNamespace

    class FakeWatch:
        def __init__(self):
            self.touched_flag = True          # a physical event happened earlier
            self.clears = 0

        def clear(self):
            self.clears += 1
            self.touched_flag = False

        def touched(self):
            return self.touched_flag

        def stop(self):
            pass

    class Client:
        def __init__(self):
            self.finished = []
            self.done = False

        def register(self, *a, **k):
            return {"machine_id": "m1", "policy": "[policy]\n"}

        def next_message(self, mid, wait=0.0):
            if self.done:
                return {"task": None, "prepare": None}
            self.done = True
            return {"task": {"id": "t1", "intent": "scroll down", "created": time.time()}, "prepare": None}

        def push_ledger(self, tid, rows):
            pass

        def finish(self, tid, result):
            self.finished.append(result)

        def heartbeat(self, mid):
            pass

    client = Client()
    runner = Runner(client, "mock", "box", dry_run=False, runs_dir=tmp_path)
    runner.agent = Board()
    watch = FakeWatch()
    runner.takeover = watch
    runner.loop(once=True, poll=0.01, idle_timeout=2)
    assert watch.clears == 1
    assert client.finished and client.finished[0]["success"] is True
