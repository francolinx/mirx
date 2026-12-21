"""N02 / part B1: eager start. A stable partial sentence may do read-only work during speech
(observe + first planner command, execute nothing); the final sentence uses it only if the
normalised text, the screen fingerprint and the 20-second age all match."""

from __future__ import annotations

import json
import socket
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn
from fastapi.testclient import TestClient

from mirx import ledger as ledger_mod
from mirx.agent_runner import DispatcherClient, Runner
from mirx.executor import normalise_text, run_task, screen_fingerprint
from mirx.policy import Policy
from mirx.replay import SkillStore
from mirx.router import Router
from mirx.server.dispatcher import create_app

TOKEN = "eager-test-token"
H = {"X-Fleet-Token": TOKEN}


class Board:
    """Two buttons: A (#1) and B (#2). Records every command it carried out."""

    def __init__(self):
        self.acted = []
        self.obs = {"app": "Board", "elements": {"#1": "Button: A", "#2": "Button: B"}, "text": "Board"}

    def observe(self):
        return dict(self.obs)

    def act(self, cmd):
        self.acted.append(cmd.raw)

    def reset(self):
        pass

    def close(self):
        pass


def _planner(calls: list | None = None):
    def plan(intent, obs):
        if calls is not None:
            calls.append(intent)
        if obs.get("history"):
            yield 'done "clicked"'
            return
        yield "click #2" if "click b" in intent.lower() else "click #1"
    plan.stepwise = True
    return plan


def _prepared(agent: Board, first: str = "click #1", text: str = "click a", age: float = 0.0,
              fingerprint: str | None = None) -> dict:
    obs = agent.observe()
    return {"text": normalise_text(text), "fingerprint": fingerprint or screen_fingerprint(obs),
            "first": first, "time": time.time() - age}


def test_correction_never_executes_the_partial_in_15_of_15_runs(tmp_path):
    """Refusal test first: partial "Click A", final "Click A. No, wait, click B" must never click A."""
    for i in range(15):
        led = ledger_mod.Ledger(tmp_path / f"l{i}.jsonl")
        agent = Board()
        prep = _prepared(agent, first="click #1", text="Click A")
        out = run_task("Click A. No, wait, click B.", agent, _planner(), Policy(), led, store=None,
                       dry_run=False, task_id=f"t{i}", prepared=prep)
        assert out["success"] is True
        assert agent.acted == ["click #2"], (i, agent.acted)
        assert "click #1" not in out["executed"]
        notes = [r.get("note") for r in ledger_mod.read(led.path)]
        assert "prepared_discarded" in notes and "prepared_used" not in notes


def test_prepared_used_only_when_text_fingerprint_and_age_match(tmp_path, monkeypatch):
    monkeypatch.setenv("MIRX_INSTANT_PLUS", "0")        # this test is about the planner path, not the instant click
    for case, kwargs, intent in [
        ("same", {}, "Click A"),
        ("trailing punctuation is normalised away", {}, "Click A."),
        ("stale", {"age": 21.0}, "Click A"),
        ("other screen", {"fingerprint": "0000000000000000"}, "Click A"),
        ("other text", {}, "Click A please"),
    ]:
        led = ledger_mod.Ledger(tmp_path / f"{case.split()[0]}.jsonl")
        agent = Board()
        prep = _prepared(agent, **kwargs)
        calls: list = []
        run_task(intent, agent, _planner(calls), Policy(), led, store=None, dry_run=False,
                 task_id="t", prepared=prep)
        notes = [r.get("note") for r in ledger_mod.read(led.path)]
        if case in ("same", "trailing punctuation is normalised away"):
            assert "prepared_used" in notes, case
            assert agent.acted[0] == "click #1", case
            assert calls == [intent]              # the prepared first command was used; the planner was asked again after it
        else:
            assert "prepared_discarded" in notes and "prepared_used" not in notes, case


def test_prepared_risky_command_still_goes_through_the_gate(tmp_path):
    for approved in (False, True):
        led = ledger_mod.Ledger(tmp_path / f"r{approved}.jsonl")
        agent = Board()
        prep = _prepared(agent, first="delete #1", text="delete a")
        asked = []

        def approve(cmd, rule):
            asked.append(cmd.raw)
            return approved

        out = run_task("Delete A", agent, _planner(), Policy(), led, store=None, approve=approve,
                       dry_run=False, task_id="t", prepared=prep)
        assert asked and asked[0] == "delete #1"          # the gate asked about the prepared command
        if approved:
            assert agent.acted == ["delete #1"]
        else:
            assert agent.acted == [] and out["success"] is False


def test_prepare_executes_nothing_and_skips_instant_and_replay(tmp_path):
    from mirx.ledger import Ledger

    class TextModel:
        def __init__(self, text):
            self.text, self.calls = text, []
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

        def _create(self, **kw):
            self.calls.append(kw)
            def gen():
                yield SimpleNamespace(model="m-auto", usage=SimpleNamespace(
                    prompt_tokens=10, completion_tokens=2, prompt_tokens_details=None),
                    choices=[SimpleNamespace(delta=SimpleNamespace(content=self.text))])
            return gen()

    store = SkillStore(tmp_path / "skills.json")
    agent = Board()
    model = TextModel('click #1\ndone "ok"\n')
    router = Router(Ledger(tmp_path / "l.jsonl"), client=model, prices={})
    r = Runner.__new__(Runner)
    r.agent, r.router, r.policy, r.kind, r.store, r._prepared = agent, router, Policy(), "mock", store, None

    r.handle_prepare("click the big red button")
    assert agent.acted == []                                   # nothing executed
    assert r._prepared and r._prepared["first"] == "click #1"
    assert len(model.calls) == 1

    r._prepared = None
    r.handle_prepare("scroll down")                            # instant grammar: nothing to prepare
    assert r._prepared is None and len(model.calls) == 1

    store.save("click the big red button", ["click #1", 'done "ok"'], "Board", expect={"#1": "Button: A"})
    r.handle_prepare("click the big red button")               # replay matches this screen: nothing to prepare
    assert r._prepared is None and len(model.calls) == 1


def test_dispatcher_prepare_is_delivered_once_and_never_becomes_a_task(tmp_path):
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)
    c = TestClient(app)
    mid = c.post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"}).json()["machine_id"]
    assert c.post("/api/prepare", json={"machine": mid, "text": "click the button"}).status_code == 401
    assert c.post("/api/prepare", headers=H, json={"machine": "nope", "text": "x"}).status_code == 404
    assert c.post("/api/prepare", headers=H, json={"machine": mid, "text": " "}).status_code == 400
    assert c.post("/api/prepare", headers=H, json={"machine": mid, "text": "click the button"}).json()["ok"]
    msg = c.get(f"/api/machines/{mid}/tasks/next", headers=H).json()
    assert msg["task"] is None and msg["prepare"]["text"] == "click the button"
    msg2 = c.get(f"/api/machines/{mid}/tasks/next", headers=H).json()
    assert msg2["prepare"] is None and msg2["task"] is None
    assert c.get("/api/tasks", headers=H).json() == []         # a prepare is never a task


def test_runner_handle_prepare_through_real_dispatcher_client(tmp_path):
    app = create_app(db_path=tmp_path / "d2.sqlite3", token=TOKEN)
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
        client = DispatcherClient(f"http://127.0.0.1:{port}", TOKEN)
        mid = client.register("laptop", "mock")["machine_id"]
        assert client._call("POST", "/api/prepare", {"machine": mid, "text": "click the blue button"})["ok"]
        msg = client.next_message(mid, wait=0.2)
        assert msg["prepare"]["text"] == "click the blue button" and msg["task"] is None
    finally:
        srv.should_exit = True


# ---------- cockpit: the 300 ms debounce (browser) ----------

pytestmark_browser = pytest.mark.browser

FAKE_SR = """
window.webkitSpeechRecognition = class {
  start() { window.__rec = this; }
  stop() { this.onend && this.onend(); }
};
window.SpeechRecognition = window.webkitSpeechRecognition;
window.__emit = function (results) {
  window.__rec.onresult({results: results.map(function (r) {
    var a = [ {transcript: r.t} ]; a.isFinal = !!r.final; return a;
  })});
};
"""


@pytest.mark.browser
def test_cockpit_sends_prepare_after_300ms_of_unchanged_interim(tmp_path):
    from playwright.sync_api import sync_playwright
    app = create_app(db_path=tmp_path / "d3.sqlite3", token=TOKEN)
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
        c.post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"})
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(FAKE_SR)
            sent = []
            page.on("request", lambda req: sent.append(json.loads(req.post_data or "{}"))
                    if req.url.endswith("/api/prepare") else None)
            page.goto(f"http://127.0.0.1:{port}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.check("#liveVoice")
            page.click("#micBtn")
            page.evaluate("__emit([{t: 'click', final: false}])")                    # one word: no prepare
            page.wait_for_timeout(450)
            assert sent == []
            page.evaluate("__emit([{t: 'click the big red button', final: false}])")
            page.wait_for_timeout(120)
            assert sent == []                                                       # not yet 300 ms
            page.wait_for_timeout(350)
            assert len(sent) == 1 and sent[0]["text"] == "click the big red button"  # stable: one prepare
            page.wait_for_timeout(400)
            assert len(sent) == 1                                                   # unchanged interim: not resent
            page.evaluate("__emit([{t: 'click the big red button', final: true}])")  # final sends the task only
            page.wait_for_timeout(300)
            assert len(sent) == 1
            tasks = c.get("/api/tasks", headers=H).json()
            assert len(tasks) == 1 and tasks[0]["intent"] == "click the big red button"
            br.close()
    finally:
        srv.should_exit = True
