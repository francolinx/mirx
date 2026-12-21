"""WP09: dispatcher + browser runner + Windows runner + cockpit at 390 px (marked: needs browser + Windows)."""

import re
import socket
import threading
import time
from pathlib import Path
from types import SimpleNamespace

import pytest
import uvicorn

pytestmark = pytest.mark.browser

from mirx import ledger as ledger_mod
from mirx.agent_runner import DispatcherClient, Runner
from mirx.router import Router
from mirx.server.dispatcher import create_app
from mirx.server.practice import create_app as create_office

TOKEN = "cockpit-test-token"


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def serve(app, port):
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    th = threading.Thread(target=srv.run, daemon=True); th.start()
    end = time.time() + 10
    while time.time() < end and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started, "the in-process server did not start"
    return srv, th


class ScriptModel:
    """Fake stepwise planner: returns the n-th scripted command, where n = commands done so far.
    `{Needle}` placeholders resolve to the #N element whose label contains Needle in this prompt."""

    def __init__(self, scripts):
        self.scripts = scripts
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        prompt = kw["messages"][1]["content"]
        task = next((l[6:] for l in prompt.splitlines() if l.startswith("Task: ")), "")
        elements = {}
        done = []
        for l in prompt.splitlines():
            if l.startswith("#") and " " in l:
                r, _, label = l.partition(" ")
                elements[r] = label
            if l.startswith("Already done: "):
                done = [x.strip() for x in l[len("Already done: "):].split(" ; ")]
        text = 'done "finished"'
        for key, cmds in self.scripts.items():
            if key in task:
                if len(done) < len(cmds):
                    text = cmds[len(done)]
                    def resolve(m):
                        needle = m.group(1).lower()
                        hit = next((r for r, lab in elements.items() if needle in lab.lower()), None)
                        return hit or m.group(0)
                    text = re.sub(r"\{([^}]+)\}", resolve, text)
                break
        usage = SimpleNamespace(prompt_tokens=40, completion_tokens=8, prompt_tokens_details=None)

        def gen():
            yield SimpleNamespace(model="m-auto", usage=usage, choices=[
                SimpleNamespace(delta=SimpleNamespace(content=text + "\n"))])
        return gen()


@pytest.mark.windows          # builds a WindowsAgent: runs on Windows only (skipped elsewhere by conftest)
def test_cockpit_with_browser_and_windows_runners(tmp_path):
    from mirx.agents.browser import BrowserAgent
    from mirx.agents.windows import WindowsAgent

    dport, oport = free_port(), free_port()
    d_srv, d_th = serve(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN), dport)
    o_srv, o_th = serve(create_office(), oport)
    url, office_url = f"http://127.0.0.1:{dport}", f"http://127.0.0.1:{oport}"

    def ref(obs, needle):
        for r, label in obs["elements"].items():
            if needle.lower() in label.lower():
                return r
        raise AssertionError(needle)

    browser_script = {"enter 7 in cell C3": ['click {Link: Sheet}', 'type {Cell C3} "7"'],
                      "send the email": ['click {Link: Mail}', 'click {Button: Send}']}
    win_script = {"compute 2 plus 3": [
        'open "Calculator"', 'click {Button: Two}', 'click {Button: Plus}',
        'click {Button: Three}', 'click {Button: Equals}']}

    b_model = ScriptModel(browser_script)
    w_model = ScriptModel(win_script)
    b_runner = Runner(DispatcherClient(url, TOKEN), "browser", "laptop-browser", dry_run=False,
                      router=Router(ledger_mod.Ledger(tmp_path / "b.jsonl", machine="laptop-browser"), client=b_model, prices={}),
                      runs_dir=tmp_path / "b", agent_factory=lambda: BrowserAgent(base_url=office_url))
    w_runner = Runner(DispatcherClient(url, TOKEN), "windows", "laptop-win", dry_run=False,
                      router=Router(ledger_mod.Ledger(tmp_path / "w.jsonl", machine="laptop-win"), client=w_model, prices={}),
                      runs_dir=tmp_path / "w", agent_factory=lambda: WindowsAgent())
    threads = [threading.Thread(target=r.loop, daemon=True) for r in (b_runner, w_runner)]
    for t in threads:
        t.start()
    client = DispatcherClient(url, TOKEN)
    try:
        for _ in range(100):
            if len(client._call("GET", "/api/machines")) == 2:
                break
            time.sleep(0.05)
        ms = {m["name"]: m["id"] for m in client._call("GET", "/api/machines")}
        t1 = client._call("POST", "/api/tasks", {"machine": ms["laptop-browser"], "intent": "enter 7 in cell C3"})["id"]
        t2 = client._call("POST", "/api/tasks", {"machine": ms["laptop-win"], "intent": "compute 2 plus 3"})["id"]
        # an approval-gated task on the browser machine: clicking Send asks the phone
        t3 = client._call("POST", "/api/tasks", {"machine": ms["laptop-browser"], "intent": "send the email: click Send"})["id"]

        state = None
        for _ in range(300):
            state = client._call("GET", "/api/state")
            tasks = {t["id"]: t["status"] for t in state["tasks"]}
            if tasks.get(t1) == "done" and tasks.get(t2) == "done" and state["approvals"]:
                break
            time.sleep(0.1)
        if not (tasks[t1] == "done" and tasks[t2] == "done"):
            for x in state["tasks"]:
                print("TASK", x["id"], x["intent"], x["status"], (x["result"] or "")[:260])
        assert tasks[t1] == "done" and tasks[t2] == "done"
        assert state["approvals"] and "send/delete" in state["approvals"][0]["rule"]
        assert "target: Button: Send" in state["approvals"][0]["rule"]        # the phone sees what #N is
        machines_in_ledger = {r["machine"] for r in state["ledger"]}
        assert {"laptop-browser", "laptop-win"} <= machines_in_ledger
        assert any(r["kind"] == "plan" and r["served_model"] == "m-auto" for r in state["ledger"])
        before = state["summary"]["total"]["model_steps"]
        assert before >= 4 and state["summary"]["total"]["blocked"] == 0

        # the cockpit at 390 px: screenshot with the approval card visible
        from playwright.sync_api import sync_playwright
        fig = tmp_path / "figures"                      # tmp_path, never the committed docs/figures/
        fig.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844}, device_scale_factor=2)
            page.goto(f"{url}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".approval", timeout=10000)
            page.wait_for_selector(".step", timeout=10000)
            page.screenshot(path=str(fig / "cockpit_390_approval.png"), full_page=False)
            # approve from the page and watch the meter/tasks update
            page.click('.approval button[data-act="approve"]')
            page.wait_for_selector(".approval", state="detached", timeout=10000)
            for _ in range(100):
                tasks = {t["id"]: t["status"] for t in client._call("GET", "/api/tasks")}
                if tasks.get(t3) == "done":
                    break
                time.sleep(0.1)
            assert tasks[t3] == "done"
            page.wait_for_timeout(600)
            page.screenshot(path=str(fig / "cockpit_390_after.png"), full_page=True)
            # dark scheme capture too
            page.emulate_media(color_scheme="dark")
            page.wait_for_timeout(300)
            page.screenshot(path=str(fig / "cockpit_390_dark.png"), full_page=False)
            br.close()
        after = client._call("GET", "/api/summary")["total"]
        assert after["model_steps"] > before and after["blocked"] == 0
        assert any(r.get("gate") == "confirm" for r in client._call("GET", "/api/ledger"))
        assert any("approved" in (r.get("note") or "") for r in client._call("GET", "/api/ledger"))
    finally:
        for r in (b_runner, w_runner):
            r._stop = True
        for t in threads:
            t.join(timeout=10)
        d_srv.should_exit = True; o_srv.should_exit = True


FAKE_SR = """
window.webkitSpeechRecognition = class {
  start() { window.__rec = this; }
  stop() { this.onend && this.onend(); }
};
window.SpeechRecognition = window.webkitSpeechRecognition;
"""


def test_cockpit_speech_fills_the_task_box_and_typing_still_works(tmp_path):
    from playwright.sync_api import sync_playwright
    dport = free_port()
    d_srv, _ = serve(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN), dport)
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            # no recognizer at all: mic hidden, the typed box is the fallback
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script("delete window.webkitSpeechRecognition; delete window.SpeechRecognition;")
            page.goto(f"http://127.0.0.1:{dport}/?token={TOKEN}", wait_until="domcontentloaded")
            assert page.is_hidden("#micBtn") and page.is_editable("#intent")
            # a recognizer: speaking fills the box, never sends by itself
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(FAKE_SR)
            page.goto(f"http://127.0.0.1:{dport}/?token={TOKEN}", wait_until="domcontentloaded")
            assert page.is_visible("#micBtn")
            page.click("#micBtn")
            assert page.get_attribute("#micBtn", "aria-pressed") == "true"
            page.evaluate("""window.__rec.onresult({results: [[{transcript: 'In the Sheet, enter 42'}],
                                                             [{transcript: 'in cell C3.'}]]}); window.__rec.stop();""")
            assert page.input_value("#intent") == "In the Sheet, enter 42 in cell C3."
            assert page.get_attribute("#micBtn", "aria-pressed") == "false"
            assert DispatcherClient(f"http://127.0.0.1:{dport}", TOKEN)._call("GET", "/api/tasks") == []
            br.close()
    finally:
        d_srv.should_exit = True


def test_cockpit_explains_a_wrong_token_in_plain_words(tmp_path):
    import socket, threading, time
    import uvicorn
    from playwright.sync_api import sync_playwright
    from mirx.server.dispatcher import create_app
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(db_path=tmp_path / "d.sqlite3", token="right"), host="127.0.0.1",
                                        port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    end = time.time() + 10
    while time.time() < end and not srv.started:
        time.sleep(0.02)
    assert srv.started
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page()
            page.goto(f"http://127.0.0.1:{port}/?token=wrong", wait_until="domcontentloaded")
            msg = page.evaluate("api('/api/tasks').then(() => 'ok', e => e.message)")
            assert msg.startswith("Wrong or missing token")
            page.wait_for_function("document.getElementById('connText').textContent.includes('wrong token')", timeout=5000)
            br.close()
    finally:
        srv.should_exit = True


def test_screen_text_in_an_approval_card_is_shown_as_text(tmp_path):
    from playwright.sync_api import sync_playwright
    dport = free_port()
    d_srv, _ = serve(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN), dport)
    try:
        client = DispatcherClient(f"http://127.0.0.1:{dport}", TOKEN)
        mid = client.register("box", "browser")["machine_id"]
        tid = client._call("POST", "/api/tasks", {"machine": mid, "intent": "x"})["id"]
        client.ask_approval(tid, "box", "click #1", 'gate (target: Button: <img src=x onerror="window.pwned=1">)')
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page()
            page.goto(f"http://127.0.0.1:{dport}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".approval", timeout=10000)
            assert page.locator(".approval img").count() == 0
            assert "<img" in page.inner_text(".approval")
            assert page.evaluate("window.pwned === undefined")
            br.close()
    finally:
        d_srv.should_exit = True


def test_fleet_cockpit_five_machines_multi_send_timeline_and_approvals(tmp_path):
    """H09: one card per machine with system, state and current step at 390 px; send one instruction to
    several machines at once; a fleet timeline with model, tokens, cost and a fleet total; approvals in
    one queue naming machine and target."""
    from fastapi.testclient import TestClient
    port = free_port()
    app = create_app(db_path=tmp_path / "fleet.sqlite3", token=TOKEN)
    srv, _ = serve(app, port)
    H = {"X-Fleet-Token": TOKEN}
    cl = TestClient(app)
    kinds = [("laptop-a", "browser", "windows"), ("laptop-b", "browser", "windows"), ("laptop-win", "windows", "windows"),
             ("mac-mini", "mac", "mac"), ("spark", "linux", "linux")]
    ids = {}
    for name, kind, system in kinds:
        ids[name] = cl.post("/api/register", headers=H, json={"name": name, "kind": kind, "system": system,
                                                              "commit": "abc1234"}).json()["machine_id"]
    # one ledger step from three machines, with model, tokens and list-price cost
    for name, model, tokens, cost in [("laptop-a", "deepseek-v4p1-flash-1214-ultrafast", 900, 0.0002),
                                      ("mac-mini", "glm-5p3-flash", 700, 0.0001),
                                      ("spark", "kimi-k3p1-pro-ultrafast", 1100, 0.0004)]:
        tid = cl.post("/api/tasks", headers=H, json={"machine": ids[name], "intent": "demo"}).json()["id"]
        row = {"machine": name, "task_id": tid, "kind": "plan", "requested_model": "auto", "served_model": model,
               "prompt_tokens": tokens - 50, "completion_tokens": 50, "cost_usd": cost, "command": "click #1"}
        if name == "laptop-a":
            row["timing"] = {"t_submit": 100.0, "t_observed": 100.05, "t_first_line": 100.9, "t_first_action": 100.95}
        cl.post(f"/api/tasks/{tid}/ledger", headers=H, json={"rows": [row]})
        if name == "spark":       # live-mode frames (cost per minute shown in the cockpit)
            cl.post(f"/api/tasks/{tid}/ledger", headers=H, json={"rows": [
                {"machine": name, "task_id": tid, "kind": "decide", "command": "live frame", "served_model": model,
                 "prompt_tokens": 400, "completion_tokens": 40, "cost_usd": 0.0002, "ts": 200.0},
                {"machine": name, "task_id": tid, "kind": "decide", "command": "live frame", "served_model": model,
                 "prompt_tokens": 400, "completion_tokens": 40, "cost_usd": 0.0002, "ts": 212.0}]})
    # an approval waiting from the Mac, naming its target
    t_mac = cl.post("/api/tasks", headers=H, json={"machine": ids["mac-mini"], "intent": "send"}).json()["id"]
    cl.post(f"/api/tasks/{t_mac}/approvals", headers=H, json={
        "machine": "mac-mini", "command": "send #4", "rule": "send needs approval (target: Button: Send [Compose])"})
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"http://127.0.0.1:{port}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.wait_for_function("document.querySelectorAll('.machine').length === 5", timeout=10000)
            cards = page.eval_on_selector_all(".machine", "els => els.map(e => e.innerText)")
            assert len(cards) == 5
            text = "\n".join(cards)
            for name in ("laptop-a", "laptop-win", "mac-mini", "spark"):
                assert name in text
            assert "mac · mac" in text and "linux · linux" in text          # system beside each machine
            assert "now: click #1" in text                                   # current step on the card
            total = page.inner_text("#fleetTotal")
            assert "Fleet total" in total and "3,580" in total and "5/5 machines online" in total
            assert "$" in total                                              # fleet dollar total
            approval = page.inner_text("#approvals")
            assert "mac-mini" in approval and "Button: Send [Compose]" in approval
            steps = page.inner_text("#steps")
            assert "glm-5p3-flash" in steps and "deepseek-v4p1-flash-1214-ultrafast" in steps and "tok" in steps
            assert "first action 0.95 s" in page.inner_text("#tasks")          # measured first-action time on screen
            assert page.inner_text("#mLive").startswith("$")                   # live cost per minute tile
            # send one instruction to every online machine at once
            page.check("#sendAll")
            page.fill("#intent", "In the Sheet, enter 9 in cell B2.")
            page.click("#sendBtn")
            page.wait_for_function("document.getElementById('toast').textContent.includes('5 machines')", timeout=5000)
            tasks = cl.get("/api/tasks", headers=H).json()
            sent = [t for t in tasks if t["intent"] == "In the Sheet, enter 9 in cell B2."]
            assert len(sent) == 5 and {t["machine"] for t in sent} == set(ids.values())
            page.wait_for_timeout(600)
            fig = tmp_path / "figures"
            fig.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(fig / "cockpit_fleet_390.png"), full_page=True)
            br.close()
    finally:
        srv.should_exit = True
