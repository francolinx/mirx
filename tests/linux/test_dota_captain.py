"""Offline and Playwright tests for the Dota voice captain override on the coach page."""

from __future__ import annotations

import json
import pathlib
import sys
import threading
import time

import pytest
from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
sys.path.insert(0, str(ROOT / "src"))

import coach_page  # noqa: E402
from mirx.dota import bridge, gsi, gsi_sim  # noqa: E402
from mirx.ledger import Ledger, read  # noqa: E402


class FakeResult:
    def __init__(self, text):
        self.text = text
        self.served_model = "fake-model"
        self.prompt_tokens = 100
        self.completion_tokens = 20
        self.cached_tokens = 0
        self.latency_ms = 40
        self.cost_usd = 0.0001


class FakeRouter:
    def __init__(self, ledger, answers, sleep_s=0.0):
        self.ledger = ledger
        self.answers = list(answers)
        self.sleep_s = sleep_s
        self.calls = 0

    def call(self, kind, messages, task_id=None, label="", **kw):
        self.calls += 1
        if self.sleep_s:
            time.sleep(self.sleep_s)
        text = self.answers.pop(0) if self.answers else "farm"
        r = FakeResult(text)
        self.ledger.record(task_id=task_id, kind=kind, command=label, requested_model="auto",
                           served_model=r.served_model, prompt_tokens=r.prompt_tokens,
                           completion_tokens=r.completion_tokens, latency_ms=r.latency_ms,
                           cost_usd=r.cost_usd)
        return r


def make_app(tmp_path, answers=("farm", "push_lane", "defend", "group"), sleep_s=0.0, min_interval=10.0):
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    router = FakeRouter(led, list(answers), sleep_s=sleep_s)
    store = gsi.StateStore()
    overrides = tmp_path / "dota_overrides.jsonl"
    strat = bridge.Strategist(router, led, min_interval_s=min_interval, task_id="dota-bridge",
                              override_log=overrides, override_seconds=45.0)
    svc = coach_page.CoachService(router, led, store, strat, min_interval_s=0.0, every_n_posts=1)
    app = coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat)
    return app, svc, store, strat, router, led, overrides


def test_parse_captain_phrases_maps_all_six_and_rejects_unknown():
    cases = {
        "Push mid": "push_lane", "push the lane": "push_lane", "PUSH!": "push_lane",
        "defend": "defend", "Defend mid!": "defend",
        "group up": "group", "Group mid": "group", "team fight": "group",
        "go Roshan": "attempt_objective", "roshan": "attempt_objective", "objective": "attempt_objective",
        "back": "retreat", "back off": "retreat", "retreat": "retreat", "fall back": "retreat",
        "farm": "farm", "keep farming": "farm",
    }
    for text, want in cases.items():
        assert coach_page.parse_captain(text) == want, text
    for text in ("", "   ", "hello there", "what time is it"):
        assert coach_page.parse_captain(text) is None, text


def test_override_sets_intent_logs_and_blocks_model_calls(tmp_path):
    app, svc, store, strat, router, led, overrides = make_app(tmp_path)
    c = TestClient(app)
    store.update(gsi_sim.synthetic_match()[1])                 # clock 30
    r = c.post("/captain", json={"text": "group up"})
    assert r.status_code == 200
    j = r.json()
    assert j["ok"] and j["intent"] == "group" and j["decider"] == "captain" and j["seconds"] == 45.0
    assert 0 < j["override_remaining_s"] <= 45.0
    st = c.get("/status").json()
    assert st["intent"] == "group" and st["decider"] == "captain"
    assert st["override_intent"] == "group" and st["override_remaining_s"] > 40
    # bot requests during the override are answered from the captain call; no model call happens
    a1 = c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json={"clock": 30}).json()
    a2 = c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json={"clock": 60}).json()
    assert a1["intent"] == a2["intent"] == "group"
    assert a1["source"] == "captain" and a1["decider"] == "captain"
    assert strat.wait_idle(2)
    assert router.calls == 0 and strat.calls == 0
    # the override is logged, with the phrase and intent
    lines = [json.loads(x) for x in overrides.read_text(encoding="utf-8").splitlines() if x.strip()]
    assert len(lines) == 1 and lines[0]["text"] == "group up" and lines[0]["intent"] == "group"
    assert lines[0]["seconds"] == 45.0 and lines[0]["clock"] == 30
    assert any(r.get("command") == "captain override" and "group" in (r.get("note") or "")
               for r in read(led.path))
    # expire the override: Nexus takes over again on the next bot request
    strat.override_until = time.time() - 1
    c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json={"clock": 90})
    assert strat.wait_idle(2)
    st2 = c.get("/status").json()
    assert st2["decider"] == "Nexus" and st2["override_remaining_s"] == 0
    assert st2["intent"] == "farm" and router.calls == 1


def test_override_drops_an_in_flight_model_answer(tmp_path):
    app, svc, store, strat, router, led, overrides = make_app(tmp_path, answers=["push_lane"], sleep_s=0.25)
    c = TestClient(app)
    c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json={"clock": 10})   # starts slow model call
    time.sleep(0.05)
    j = c.post("/captain", json={"text": "back"}).json()
    assert j["ok"] and j["intent"] == "retreat"
    assert strat.wait_idle(3)
    st = c.get("/status").json()
    assert st["intent"] == "retreat" and st["decider"] == "captain"
    assert router.calls == 1                        # the call ran, but its answer was discarded


def test_captain_endpoint_rejects_unknown_phrase_and_clamps_seconds(tmp_path):
    app, svc, store, strat, router, led, overrides = make_app(tmp_path)
    c = TestClient(app)
    r = c.post("/captain", json={"text": "make me a sandwich"})
    assert r.status_code == 400 and r.json()["ok"] is False
    assert c.get("/status").json()["intent"] == "farm"
    r2 = c.post("/captain", json={"text": "push mid", "seconds": 0})
    assert r2.status_code == 200 and r2.json()["seconds"] == 1.0
    r3 = c.post("/captain", json={"text": "defend", "seconds": 99999})
    assert r3.status_code == 200 and r3.json()["seconds"] == 600.0


def test_page_html_has_mic_textbox_and_decider(tmp_path):
    html = coach_page.PAGE
    for needle in ("Deciding", 'id="decider"', 'id="mic"', 'id="captainText"', 'id="captainSend"',
                   "/captain", "SpeechRecognition", "Captain", "Nexus", "override_remaining_s"):
        assert needle in html, needle


@pytest.mark.browser
def test_playwright_captain_textbox_overrides_then_nexus_resumes(tmp_path):
    from playwright.sync_api import sync_playwright
    import uvicorn
    app, svc, store, strat, router, led, overrides = make_app(tmp_path, answers=["farm", "push_lane"])
    strat.override_seconds = 1.2
    store.update(gsi_sim.synthetic_match()[1])
    import socket
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('decider').textContent === 'Nexus'", timeout=5000)
            assert page.locator("#mic").is_visible()
            page.fill("#captainText", "group up")
            page.click("#captainSend")
            page.wait_for_function("document.getElementById('intent').textContent === 'group'", timeout=5000)
            assert "Captain" in page.locator("#decider").text_content()
            assert "override" in page.locator("#decider").text_content()
            page.wait_for_function("document.getElementById('decider').textContent === 'Nexus'", timeout=6000)
            assert "group up" in page.locator("#captainMsg").text_content()
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
