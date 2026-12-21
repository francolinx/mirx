"""Code-review fixes for src/mirx/cockpit: two browser tests.

1. mic_clock.html: the listen button stays disabled when the browser has no SpeechRecognition.
2. index.html: an early-safe phrase already sent from an interim result is not sent again when the
   final transcript has trailing punctuation ("Scroll down.").
"""

from __future__ import annotations

import json
import socket
import threading
import time

import pytest
import uvicorn
from fastapi.testclient import TestClient

from mirx.server.dispatcher import create_app

pytestmark = pytest.mark.browser

TOKEN = "review-fixes-cockpit-token"
H = {"X-Fleet-Token": TOKEN}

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


def _serve(app):
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    srv = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    end = time.time() + 10
    while time.time() < end and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started, "the in-process server did not start"
    return srv, port


def test_mic_clock_listen_button_stays_disabled_without_speech_recognition(tmp_path):
    from playwright.sync_api import sync_playwright

    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    srv, port = _serve(app)
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script("delete window.webkitSpeechRecognition; delete window.SpeechRecognition;")
            page.goto(f"http://127.0.0.1:{port}/mic-clock?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('command').textContent === 'scroll down'", timeout=5000)
            assert page.locator("#listenBtn").is_disabled()
            assert "speech recognition" in page.inner_text("#micNote").lower()

            # with a recognizer present the button is enabled again (the fix is not "always disabled")
            page2 = br.new_page(viewport={"width": 390, "height": 844})
            page2.add_init_script(FAKE_SR)
            page2.goto(f"http://127.0.0.1:{port}/mic-clock?token={TOKEN}", wait_until="domcontentloaded")
            page2.wait_for_function("document.getElementById('command').textContent === 'scroll down'", timeout=5000)
            assert page2.locator("#listenBtn").is_enabled()
            br.close()
    finally:
        srv.should_exit = True


def test_cockpit_does_not_resend_an_early_safe_phrase_after_trailing_punctuation(tmp_path):
    from playwright.sync_api import sync_playwright

    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    srv, port = _serve(app)
    try:
        TestClient(app).post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"})
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(FAKE_SR)
            sent = []
            page.on("request", lambda req: sent.append(json.loads(req.post_data or "{}"))
                    if req.url.endswith("/api/tasks") and req.method == "POST" else None)
            page.goto(f"http://127.0.0.1:{port}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.check("#liveVoice")
            page.click("#micBtn")
            page.evaluate("__emit([{t: 'scroll down', final: false}])")     # early-safe: sent at once
            page.wait_for_timeout(300)
            assert [s["intent"] for s in sent] == ["scroll down"]
            page.evaluate("__emit([{t: 'Scroll down.', final: true}])")     # same phrase, trailing full stop
            page.wait_for_timeout(300)
            assert [s["intent"] for s in sent] == ["scroll down"]           # not sent a second time
            br.close()
    finally:
        srv.should_exit = True


def test_cockpit_error_toast_is_platform_neutral_and_clock_page_fixes():
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "src" / "mirx" / "cockpit"
    index = (root / "index.html").read_text(encoding="utf-8")
    assert "demo.ps1" not in index and "python -m mirx.server.dispatcher" in index
    assert '(state.summary.per_machine || {})[m.name] || (state.summary.per_machine || {})[m.id]' in index
    clock = (root / "mic_clock.html").read_text(encoding="utf-8")
    assert "transcript.toLowerCase().trim()" in clock
    assert 'median_ms == null ? "not measured"' in clock
    assert "open this page with ?token=" in clock


def test_mic_clock_page_explains_a_missing_token(tmp_path):
    from playwright.sync_api import sync_playwright
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    srv, port = _serve(app)
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"http://127.0.0.1:{port}/mic-clock", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('micNote').textContent.includes('?token=')", timeout=5000)
            br.close()
    finally:
        srv.should_exit = True


def test_cockpit_machine_detail_counts_steps_logged_by_machine_id(tmp_path):
    from playwright.sync_api import sync_playwright
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    srv, port = _serve(app)
    try:
        c = TestClient(app)
        mid = c.post("/api/register", headers=H, json={"name": "box", "kind": "mock"}).json()["machine_id"]
        tid = c.post("/api/tasks", headers=H, json={"machine": mid, "intent": "x"}).json()["id"]
        c.post(f"/api/tasks/{tid}/ledger", headers=H, json={"rows": [
            {"machine": mid, "task_id": tid, "kind": "plan", "served_model": "m", "prompt_tokens": 10,
             "completion_tokens": 5, "cost_usd": 0.001}]})
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"http://127.0.0.1:{port}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.wait_for_function("document.getElementById('machineDetail').textContent.includes('1 model steps')", timeout=5000)
            br.close()
    finally:
        srv.should_exit = True


def test_mic_clock_marks_a_padded_final_transcript_ok(tmp_path):
    import time as _time
    from playwright.sync_api import sync_playwright
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    srv, port = _serve(app)
    try:
        c = TestClient(app)
        c.post("/api/register", headers=H, json={"name": "box", "kind": "mock"})
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(FAKE_SR)
            page.route("**/api/tasks", lambda route: route.fulfill(
                status=200, content_type="application/json", body=json.dumps({"id": "t1"})))
            page.route("**/api/ledger*", lambda route: route.fulfill(
                status=200, content_type="application/json",
                body=json.dumps([{"task_id": "t1", "timing": {"t_first_action": _time.time() + 1.0}}])))
            page.goto(f"http://127.0.0.1:{port}/mic-clock?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('command').textContent === 'scroll down'", timeout=5000)
            page.click("#listenBtn")
            page.evaluate("__emit([{t: ' scroll down ', final: true}])")
            page.wait_for_selector("#results table", timeout=5000)
            assert "scroll down" in page.inner_text("#results")
            assert page.locator("#results td.ok").count() == 1
            br.close()
    finally:
        srv.should_exit = True
