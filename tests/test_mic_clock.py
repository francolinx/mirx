"""Part A1: the real-microphone clock. Timing maths tested with recorded event timelines (no microphone)."""

import json

import pytest
from fastapi.testclient import TestClient

from mirx.mic_clock import FIXED_COMMANDS, row, summarize, write_table
from mirx.server.dispatcher import create_app

TOKEN = "test-token-mic"


def test_ten_fixed_commands():
    assert len(FIXED_COMMANDS) == 10 and len(set(FIXED_COMMANDS)) == 10


def test_row_from_a_recorded_event_timeline():
    # the person says "scroll down": interim changes at -1.50 s and -1.20 s, final at 0, first action +0.31 s
    r = row("scroll down", "scroll down", [100.0 - 1.50, 100.0 - 1.20], 100.0, 100.31)
    assert r["interim_changes"] == 2
    assert r["last_interim_before_final_ms"] == 1200.0
    assert r["ms_to_first_action"] == 310.0
    assert r["ok"] is True


def test_row_with_no_interim_or_no_action():
    r = row("copy", "copy", [], 50.0, 50.42)
    assert r["last_interim_before_final_ms"] is None and r["ms_to_first_action"] == 420.0 and r["ok"]
    r = row("copy", "copy", [], 50.0, None)
    assert r["ms_to_first_action"] is None and r["ok"] is False
    # what was heard must be the command, ignoring case and a full stop
    assert row("save", "Save.", [], 10.0, 10.2)["ok"] is True
    assert row("save", "safe", [], 10.0, 10.2)["ok"] is False


def test_summary_median_and_p90():
    rows = [row("copy", "copy", [], 0.0, ms / 1000.0) for ms in (200, 300, 400, 900, 1200)]
    s = summarize(rows)
    assert s["median_ms"] == 400.0 and s["p90_ms"] == 1200.0 and s["measured"] == 5
    bad = summarize([row("copy", "nope", [], 0.0, 0.2)])
    assert bad["median_ms"] is None and bad["measured"] == 0


def test_write_table_and_dispatcher_endpoint(tmp_path):
    rows = [row(c, c, [], 0.0, 0.25) for c in FIXED_COMMANDS]
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    c = TestClient(app)
    assert c.post("/api/mic_clock", json={"rows": rows}).status_code == 401
    r = c.post("/api/mic_clock", json={"rows": rows}, headers={"X-Fleet-Token": TOKEN})
    assert r.status_code == 200 and r.json()["summary"]["median_ms"] == 250.0
    saved = json.loads((tmp_path / "runs" / "mic_clock.json").read_text(encoding="utf-8"))
    assert len(saved["rows"]) == 10 and saved["summary"]["ok"] == 10
    assert c.post("/api/mic_clock", json={"rows": []}, headers={"X-Fleet-Token": TOKEN}).status_code == 400
    page = c.get("/mic-clock")
    assert page.status_code == 200 and "Real-microphone clock" in page.text


@pytest.mark.browser
def test_mic_clock_page_asks_for_the_first_command(tmp_path):
    import time
    import threading
    import socket
    import uvicorn
    from playwright.sync_api import sync_playwright
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN,
                                                   runs_dir=tmp_path / "runs"),
                                        host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    end = time.time() + 10
    while time.time() < end and not srv.started:          # poll, never a fixed sleep
        time.sleep(0.02)
    assert srv.started
    try:
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.goto(f"http://127.0.0.1:{port}/mic-clock?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('command').textContent === 'scroll down'", timeout=5000)
            assert "Command 1 of 10" in page.inner_text("#progress")
            assert page.locator("#listenBtn").is_visible()
            br.close()
    finally:
        srv.should_exit = True


def test_summarize_rejects_bad_row_types():
    with pytest.raises(ValueError):
        summarize([{"command": "copy", "said": "copy", "ms_to_first_action": "200", "ok": True}])
    with pytest.raises(ValueError):
        summarize([{"command": "copy", "said": "copy", "ms_to_first_action": None, "ok": "yes"}])
    with pytest.raises(ValueError):
        summarize([{"command": "copy", "said": "copy", "ms_to_first_action": float("nan"), "ok": True}])
    with pytest.raises(ValueError):
        summarize([{"command": "copy", "said": "copy", "ms_to_first_action": 10 ** 400, "ok": True}])
    with pytest.raises(ValueError):
        summarize([{"command": "copy", "said": "copy", "ms_to_first_action": 200.0,
                    "last_interim_before_final_ms": float("inf"), "ok": True}])


def test_write_table_writes_nothing_when_a_row_is_bad(tmp_path):
    path = tmp_path / "runs" / "mic_clock.json"
    with pytest.raises(ValueError):
        write_table(path, [{"command": "copy", "said": "copy", "ms_to_first_action": "200", "ok": True}])
    assert not path.exists() and not path.parent.exists()
