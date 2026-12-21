"""H06: live voice by rule (docs/fleet/LIVE_LOOP.md Work 3) with a scripted recognizer."""

from __future__ import annotations

import socket
import threading
import time
from types import SimpleNamespace

import pytest
import uvicorn

pytestmark = pytest.mark.browser

from mirx import ledger as ledger_mod
from mirx.agent_runner import DispatcherClient, Runner
from mirx.router import Router
from mirx.server.dispatcher import create_app

TOKEN = "voice-test-token"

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


class VoiceAgent:
    """A tiny board with two buttons: A (#1) and B (#2). Records every command it carried out."""

    def __init__(self):
        self.log = []
        self.clicked = []

    def observe(self):
        return {"app": "Board", "elements": {"#1": "Button: A", "#2": "Button: B"}, "text": "Board"}

    def act(self, cmd):
        self.log.append(cmd.raw)
        if cmd.verb == "click":
            self.clicked.append(cmd.target)

    def reset(self):
        pass

    def close(self):
        pass


class ScriptModel:
    """Maps the task text to one command: 'click B' clicks #2, anything else clicks #1."""

    def __init__(self):
        self.prompts = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        prompt = kw["messages"][1]["content"]
        self.prompts.append(prompt)
        task = next((l[6:] for l in prompt.splitlines() if l.startswith("Task: ")), "")
        done = next((l[len("Already done: "):] for l in prompt.splitlines() if l.startswith("Already done: ")), "")
        if done.strip():
            text = 'done "clicked"'
        else:
            text = 'click #2' if "click b" in task.lower() else 'click #1'
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=2, prompt_tokens_details=None)

        def gen():
            yield SimpleNamespace(model="m-auto", usage=usage, choices=[
                SimpleNamespace(delta=SimpleNamespace(content=text + "\n"))])
        return gen()


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def serve(app, port):
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    end = time.time() + 10
    while time.time() < end and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started, "the in-process server did not start"
    return srv


def _wait(pred, timeout=10.0):
    end = time.time() + timeout
    while time.time() < end:
        v = pred()
        if v:
            return v
        time.sleep(0.1)
    return None


def test_voice_corrected_helpers(tmp_path):
    from playwright.sync_api import sync_playwright
    from pathlib import Path
    page_url = (Path(__file__).resolve().parents[1] / "src" / "mirx" / "cockpit" / "index.html").as_uri()
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        page = br.new_page()
        page.add_init_script("delete window.webkitSpeechRecognition; delete window.SpeechRecognition;")
        page.goto(page_url, wait_until="domcontentloaded")
        out = page.evaluate("""() => ({
            v: window.MirxVoice,
            corrected: [
              window.MirxVoice.corrected("Click A. No, wait, click B."),
              window.MirxVoice.corrected("Open the Sheet. Actually open the Mail."),
              window.MirxVoice.corrected("Click A. Cancel"),
              window.MirxVoice.corrected("Click A instead"),
              window.MirxVoice.corrected("In the Sheet, enter 42 in cell C3."),
            ],
            early: [
              window.MirxVoice.earlySafe("scroll down"),
              window.MirxVoice.earlySafe("No, wait, page up."),
              window.MirxVoice.earlySafe("scroll down. Actually scroll up"),
              window.MirxVoice.earlySafe("click B"),
              window.MirxVoice.earlySafe("delete the email"),
              window.MirxVoice.earlySafe("scroll"),
            ],
        })""")
        assert out["corrected"] == ["click B.", "open the Mail.", "", "", "In the Sheet, enter 42 in cell C3."]
        assert out["early"] == ["scroll down", "page up", "scroll up", None, None, None]
        assert out["v"]["earlySafeList"] == ["scroll down", "scroll up", "page down", "page up"]
        br.close()


def test_scripted_correction_produces_exactly_one_click_on_b(tmp_path):
    from playwright.sync_api import sync_playwright
    port = free_port()
    app = create_app(db_path=tmp_path / "v.sqlite3", token=TOKEN)
    srv = serve(app, port)
    url = f"http://127.0.0.1:{port}"
    client = DispatcherClient(url, TOKEN)
    agent = VoiceAgent()
    model = ScriptModel()
    runner = Runner(client, "mock", "voice-runner", dry_run=False, runs_dir=tmp_path / "r",
                    router=Router(ledger_mod.Ledger(tmp_path / "r" / "l.jsonl", machine="voice-runner"),
                                  client=model, prices={}),
                    agent_factory=lambda: agent)
    th = threading.Thread(target=runner.loop, kwargs={"idle_timeout": 60}, daemon=True)
    th.start()
    try:
        mid = _wait(lambda: next((m["id"] for m in client._call("GET", "/api/machines") if m["name"] == "voice-runner"), None))
        assert mid
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(FAKE_SR)
            page.goto(f"{url}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            assert page.is_checked("#liveVoice") is False          # off by default
            # live voice OFF: the transcript only fills the box, nothing is sent
            page.click("#micBtn")
            page.evaluate("__emit([{t: 'Click A. No, wait, click B.', final: true}])")
            assert page.input_value("#intent") == "Click A. No, wait, click B."
            assert client._call("GET", "/api/tasks") == []
            page.evaluate("__rec.stop()")
            page.fill("#intent", "")
            # live voice ON: the correction discards what came before it; one task, on B
            page.check("#liveVoice")
            page.click("#micBtn")
            page.evaluate("__emit([{t: 'Click A', final: false}])")
            page.evaluate("__emit([{t: 'Click A', final: false}, {t: ' No, wait', final: false}])")
            time.sleep(0.5)
            assert client._call("GET", "/api/tasks") == []          # nothing ran before the final transcript
            page.evaluate("__emit([{t: 'Click A. No, wait, click B.', final: true}])")
            done = _wait(lambda: [t for t in client._call("GET", "/api/tasks") if t["status"] == "done"])
            assert done, "the final corrected transcript should run"
            tasks = client._call("GET", "/api/tasks")
            assert len(tasks) == 1
            assert tasks[0]["intent"].lower() in ("click b", "click b.")
            assert agent.log == ["click #2"] and agent.clicked == ["#2"]   # one click, on B, nothing else
            assert all("click b" in p.lower() for p in model.prompts)      # every plan saw the corrected task only
            br.close()
    finally:
        runner._stop = True
        th.join(timeout=10)
        srv.should_exit = True


def test_live_voice_early_safe_only_and_no_duplicate(tmp_path):
    from playwright.sync_api import sync_playwright
    port = free_port()
    app = create_app(db_path=tmp_path / "v2.sqlite3", token=TOKEN)
    srv = serve(app, port)
    url = f"http://127.0.0.1:{port}"
    client = DispatcherClient(url, TOKEN)
    agent = VoiceAgent()
    runner = Runner(client, "mock", "voice-runner", dry_run=False, runs_dir=tmp_path / "r",
                    router=Router(ledger_mod.Ledger(tmp_path / "r" / "l2.jsonl", machine="voice-runner"),
                                  client=ScriptModel(), prices={}),
                    agent_factory=lambda: agent)
    th = threading.Thread(target=runner.loop, kwargs={"idle_timeout": 60}, daemon=True)
    th.start()
    try:
        mid = _wait(lambda: next((m["id"] for m in client._call("GET", "/api/machines") if m["name"] == "voice-runner"), None))
        assert mid
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page()
            page.add_init_script(FAKE_SR)
            page.goto(f"{url}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.check("#liveVoice")
            page.click("#micBtn")
            # not early-safe: waits for the final transcript (nothing sent)
            page.evaluate("__emit([{t: 'delete the email', final: false}])")
            time.sleep(0.4)
            assert client._call("GET", "/api/tasks") == []
            # early-safe: runs at once from the interim result, once
            page.evaluate("__emit([{t: 'scroll down', final: false}])")
            _wait(lambda: [t for t in client._call("GET", "/api/tasks") if t["status"] == "done"])
            page.evaluate("__emit([{t: 'scroll down', final: false}])")      # repeated interim: no second send
            page.evaluate("__emit([{t: 'scroll down', final: true}])")       # final repeats it: no second send
            time.sleep(0.8)
            tasks = client._call("GET", "/api/tasks")
            assert [t["intent"] for t in tasks] == ["scroll down"]
            assert tasks[0]["status"] == "done"
            assert agent.log == ["scroll down"]
            br.close()
    finally:
        runner._stop = True
        th.join(timeout=10)
        srv.should_exit = True
