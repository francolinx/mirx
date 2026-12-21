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
    time.sleep(0.6)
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
