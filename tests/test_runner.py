"""WP04: agent runner against a real dispatcher on 127.0.0.1 (in-process uvicorn thread, fake model)."""

import socket
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn

from fleetdive import ledger as ledger_mod
from fleetdive.agent_runner import DispatcherClient, Runner
from fleetdive.agents.mock import MockDesktop
from fleetdive.router import Router
from fleetdive.server.dispatcher import create_app

TOKEN = "runner-test-token"


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


@pytest.fixture
def server(tmp_path):
    port = free_port()
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    srv = uvicorn.Server(config)
    thread = threading.Thread(target=srv.run, daemon=True)
    thread.start()
    url = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            client = DispatcherClient(url, TOKEN, timeout=5)
            client._call("GET", "/api/machines")
            break
        except Exception:
            time.sleep(0.05)
    yield url
    srv.should_exit = True
    thread.join(timeout=5)


class PlannerClient:
    """Fake OpenAI-compatible client: chooses command lines from the task text in the prompt."""

    def __init__(self, script):
        self.script, self.calls = script, []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        self.calls.append(kw)
        prompt = kw["messages"][1]["content"]
        text = self.script(prompt)
        usage = SimpleNamespace(prompt_tokens=120, completion_tokens=30,
                                prompt_tokens_details=SimpleNamespace(cached_tokens=0))
        if kw.get("stream"):
            def gen():
                yield SimpleNamespace(model="m-auto", usage=usage, choices=[
                    SimpleNamespace(delta=SimpleNamespace(content=text))])
            return gen()
        return SimpleNamespace(model="m-auto", usage=usage,
                               choices=[SimpleNamespace(message=SimpleNamespace(content="yes"))])


def make_runner(tmp_path, url, name, script, agent=None, **kw):
    client = DispatcherClient(url, TOKEN)
    led = ledger_mod.Ledger(tmp_path / f"{name}.jsonl", machine=name)
    runner = Runner(client, "mock", name, dry_run=False, router=Router(led, client=PlannerClient(script), prices={}),
                    runs_dir=tmp_path / name, **kw)
    if agent is not None:
        runner.agent = agent
    return runner


def next_step(cmds, prompt):
    """Fake stepwise planner: return the next command not yet in the prompt's history."""
    done = []
    for line in prompt.splitlines():
        if line.startswith("Already done: "):
            done = [x.strip() for x in line[len("Already done: "):].split(" ; ")]
    for cmd in cmds:
        if cmd not in done:
            return cmd + "\n"
    return 'done "finished"\n'


def test_two_mock_runners_work_two_tasks_at_once(tmp_path, server):
    note_cmds = ['type #1 "hi"', "click #2"]
    save_cmds = ['type #1 "hello"', "click #2"]
    script = lambda p: next_step(note_cmds if "note" in p else save_cmds, p)
    r1 = make_runner(tmp_path, server, "mac-mini", script)
    r2 = make_runner(tmp_path, server, "laptop", script)
    threads = [threading.Thread(target=r.loop, kwargs={"once": True}) for r in (r1, r2)]
    for t in threads:
        t.start()
    client = DispatcherClient(server, TOKEN)
    # wait for both machines to register, then queue one task each
    for _ in range(100):
        ms = client._call("GET", "/api/machines")
        if len(ms) == 2:
            break
        time.sleep(0.05)
    assert len(ms) == 2
    t1 = client._call("POST", "/api/tasks", {"machine": r1.machine_id, "intent": "write a note"})
    t2 = client._call("POST", "/api/tasks", {"machine": r2.machine_id, "intent": "save a draft"})
    for t in threads:
        t.join(timeout=15)
    tasks = {t["id"]: t for t in client._call("GET", "/api/tasks")}
    assert tasks[t1["id"]]["status"] == "done" and tasks[t2["id"]]["status"] == "done"
    summary = client._call("GET", "/api/summary")
    mm, lp = summary["per_machine"]["mac-mini"], summary["per_machine"]["laptop"]
    assert mm["model_steps"] >= 2 and lp["model_steps"] >= 2      # stepwise: one plan per action
    assert summary["total"]["model_steps"] == mm["model_steps"] + lp["model_steps"]
    assert mm["by_model"]["m-auto"]["calls"] == mm["model_steps"]


def test_send_waits_for_phone_approval(tmp_path, server):
    agent = MockDesktop()
    agent.app = "Mail"
    script = lambda p: next_step(['type #2 "see you at 3"', "send #3"], p)
    runner = make_runner(tmp_path, server, "laptop", script, agent=agent, approval_timeout=10)
    client = DispatcherClient(server, TOKEN)
    t = threading.Thread(target=runner.loop, kwargs={"once": True})
    t.start()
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
    assert aid is not None and pending[0]["command"] == "send #3"
    assert agent.sent == []                       # nothing sent while pending
    client._call("POST", f"/api/approvals/{aid}/decide", {"approve": True})
    t.join(timeout=15)
    assert agent.sent == ["Mail"]
    task = {x["id"]: x for x in client._call("GET", "/api/tasks")}[tid]
    assert task["status"] == "done"


def test_never_do_rule_stops_task_and_reason_reaches_dispatcher(tmp_path, server):
    script = lambda p: next_step(["click #1", "pay #3"], p)
    runner = make_runner(tmp_path, server, "laptop", script)
    client = DispatcherClient(server, TOKEN)
    t = threading.Thread(target=runner.loop, kwargs={"once": True})
    t.start()
    for _ in range(100):
        if client._call("GET", "/api/machines"):
            break
        time.sleep(0.05)
    tid = client._call("POST", "/api/tasks", {"machine": runner.machine_id, "intent": "pay the invoice"})["id"]
    t.join(timeout=15)
    task = {x["id"]: x for x in client._call("GET", "/api/tasks")}[tid]
    assert task["status"] == "blocked"
    assert "forbidden" in task["result"]
    ledger_rows = client._call("GET", "/api/ledger")
    assert any(str(r.get("gate") or "").startswith("block") for r in ledger_rows)
