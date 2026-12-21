"""H04: reaching the fleet - registry fields and away state, host-independent cockpit, https addresses,
and scripts/fleet_check.py against a real local dispatcher."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from fastapi.testclient import TestClient

from mirx.agent_runner import DispatcherClient, machine_system
from mirx.server.dispatcher import create_app

ROOT = Path(__file__).resolve().parents[1]
TOKEN = "test-token-123"
H = {"X-Fleet-Token": TOKEN}


def _minimal_env(**extra):
    """Only what a subprocess needs to start Python: never the caller's API keys or FLEET_* values."""
    env = {k: os.environ[k] for k in ("PATH", "SYSTEMROOT", "COMSPEC", "PYTHONPATH") if k in os.environ}
    env.update(extra)
    return env


def _dotenv_sets_fleet_url() -> bool:
    """True only when .env has an active (non-comment, non-empty) FLEET_URL= line."""
    path = ROOT / ".env"
    if not path.exists():
        return False
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s and not s.startswith("#") and s.startswith("FLEET_URL=") and s.split("=", 1)[1].strip():
            return True
    return False


@pytest.fixture
def app(tmp_path):
    return create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)


def test_registry_records_system_kind_commit_and_shows_away_after_30s(app):
    client = TestClient(app)
    reg = client.post("/api/register", headers=H,
                      json={"name": "mac-mini", "kind": "mac", "system": "mac", "commit": "abc1234"}).json()
    m = client.get("/api/machines", headers=H).json()[0]
    assert (m["name"], m["kind"], m["system"], m["commit"]) == ("mac-mini", "mac", "mac", "abc1234")
    assert m["online"] is True and m["state"] == "idle" and m["last_seen"]
    app.state.db.execute("UPDATE machines SET last_seen=? WHERE id=?", (time.time() - 31, reg["machine_id"]))
    app.state.db.commit()
    m = client.get("/api/machines", headers=H).json()[0]
    assert m["online"] is False and m["state"] == "away"


def test_remove_machine_needs_token_and_forgets_it(app):
    client = TestClient(app)
    mid = client.post("/api/register", headers=H, json={"name": "tmp", "kind": "mock"}).json()["machine_id"]
    assert client.delete(f"/api/machines/{mid}").status_code == 401
    assert client.delete(f"/api/machines/{mid}", headers=H).json()["ok"] is True
    assert client.get("/api/machines", headers=H).json() == []


def test_cockpit_and_api_work_at_another_host_name(app):
    client = TestClient(app, base_url="https://laptop-name.tailnet.ts.net")
    r = client.get("/")
    assert r.status_code == 200 and "Mirx" in r.text
    assert "127.0.0.1" not in r.text and "ws://" not in r.text and "wss://" not in r.text
    assert "localStorage.setItem(\"fd_token\"" in r.text and "history.replaceState" in r.text
    assert client.get("/api/state", headers=H).status_code == 200


def test_dispatcher_client_builds_addresses_from_its_base():
    https = DispatcherClient("https://laptop-name.tailnet.ts.net", "t")       # Tailscale Serve: no port
    assert https.address("/api/state") == "https://laptop-name.tailnet.ts.net/api/state"
    assert https.address("api/tasks") == "https://laptop-name.tailnet.ts.net/api/tasks"
    local = DispatcherClient("http://127.0.0.1:8765/", "t")                    # trailing slash tolerated
    assert local.address("/api/register") == "http://127.0.0.1:8765/api/register"
    assert DispatcherClient("https://h.ts.net/", "t").address("/api/state") == "https://h.ts.net/api/state"
    assert machine_system() in ("windows", "mac", "linux")


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_fleet_check_passes_against_a_live_dispatcher(tmp_path):
    port = _free_port()
    app = create_app(db_path=tmp_path / "fc.sqlite3", token=TOKEN)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        env = _minimal_env(FLEET_URL=f"http://127.0.0.1:{port}", FLEET_TOKEN=TOKEN)
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / "fleet_check.py")],
                             capture_output=True, text=True, env=env, timeout=60)
        assert out.returncode == 0, out.stdout + out.stderr
        assert "FLEET CHECK PASS" in out.stdout
        assert TOKEN not in out.stdout and TOKEN not in out.stderr
        assert "removed the temporary runner" in out.stdout
        client = TestClient(app)
        assert client.get("/api/machines", headers=H).json() == []          # it removed itself
        assert any(t["intent"] == "scroll down" and t["status"] == "done"
                   for t in client.get("/api/tasks", headers=H).json())
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_fleet_check_fails_cleanly_without_url():
    if _dotenv_sets_fleet_url():
        pytest.skip("this machine's .env sets FLEET_URL")
    env = _minimal_env(FLEET_TOKEN=TOKEN)
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "fleet_check.py")],
                         capture_output=True, text=True, env=env, timeout=60)
    assert out.returncode == 1 and "FAIL FLEET_URL is set" in out.stdout and "FLEET CHECK PASS" not in out.stdout


@pytest.mark.browser
def test_cockpit_keeps_token_in_local_storage_and_clears_the_address_bar(tmp_path):
    from playwright.sync_api import sync_playwright
    port = _free_port()
    app = create_app(db_path=tmp_path / "ck.sqlite3", token=TOKEN)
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
            ctx = browser.new_context()
            page = ctx.new_page()
            page.goto(f"http://127.0.0.1:{port}/?token={TOKEN}", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('connText').textContent === 'live'", timeout=10000)
            assert TOKEN not in page.url and page.url.rstrip("/") == f"http://127.0.0.1:{port}"
            assert page.evaluate("localStorage.getItem('fd_token')") == TOKEN
            # a later visit without ?token= still works from local storage
            page.goto(f"http://127.0.0.1:{port}/", wait_until="domcontentloaded")
            page.wait_for_function("document.getElementById('connText').textContent === 'live'", timeout=10000)
            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)


def test_fleet_demo_check_expected_machines_and_missing(tmp_path):
    from mirx import ledger as ledger_mod
    from mirx.agent_runner import Runner
    from mirx.router import Router
    port = _free_port()
    app = create_app(db_path=tmp_path / "fd.sqlite3", token=TOKEN)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    runner = None
    try:
        for _ in range(100):
            if server.started:
                break
            time.sleep(0.05)
        url = f"http://127.0.0.1:{port}"
        client = DispatcherClient(url, TOKEN)
        runner = Runner(client, "mock", "laptop-a", dry_run=True, runs_dir=tmp_path / "r",
                        router=Router(ledger_mod.Ledger(tmp_path / "r" / "l.jsonl", machine="laptop-a"), client=None, prices={}))
        rth = threading.Thread(target=runner.loop, kwargs={"idle_timeout": 30}, daemon=True)
        rth.start()
        for _ in range(100):
            if any(m["name"] == "laptop-a" and m["online"] for m in client._call("GET", "/api/machines")):
                break
            time.sleep(0.05)
        env = _minimal_env(FLEET_URL=url, FLEET_TOKEN=TOKEN)
        out = subprocess.run([sys.executable, str(ROOT / "scripts" / "fleet_demo_check.py"), "--expect", "laptop-a"],
                             capture_output=True, text=True, env=env, timeout=60)
        assert out.returncode == 0, out.stdout + out.stderr
        assert "FLEET DEMO CHECK PASS" in out.stdout and "laptop-a" in out.stdout and "done" in out.stdout
        assert TOKEN not in out.stdout
        out2 = subprocess.run([sys.executable, str(ROOT / "scripts" / "fleet_demo_check.py"), "--expect", "laptop-a,ghost", "--wait", "2"],
                              capture_output=True, text=True, env=env, timeout=60)
        assert out2.returncode == 1 and "FLEET DEMO CHECK FAIL" in out2.stdout and "not registered" in out2.stdout
        runner._stop = True
        rth.join(timeout=5)
    finally:
        if runner is not None:
            runner._stop = True
        server.should_exit = True
        thread.join(timeout=5)


def test_coach_tips_endpoint_and_state(tmp_path):
    from fastapi.testclient import TestClient
    app = create_app(db_path=tmp_path / "tips.sqlite3", token=TOKEN)
    client = TestClient(app)
    assert client.post("/api/tips", json={"text": "x"}).status_code == 401
    assert client.post("/api/tips", headers=H, json={"text": " "}).status_code == 400
    r = client.post("/api/tips", headers=H, json={"source": "coach", "clock": "12:30", "text": "Push top tower",
                                                  "served_model": "m-auto", "cost_usd": 0.0002}).json()
    assert r["id"] == 1
    tips = client.get("/api/tips", headers=H).json()
    assert len(tips) == 1 and tips[0]["text"] == "Push top tower" and tips[0]["clock"] == "12:30"
    st = client.get("/api/state", headers=H).json()
    assert st["tips"][0]["served_model"] == "m-auto" and st["tips"][0]["cost_usd"] == 0.0002


def test_summary_reports_live_cost_per_minute(tmp_path):
    from fastapi.testclient import TestClient
    app = create_app(db_path=tmp_path / "live.sqlite3", token=TOKEN)
    client = TestClient(app)
    mid = client.post("/api/register", headers=H, json={"name": "fa", "kind": "browser"}).json()["machine_id"]
    tid = client.post("/api/tasks", headers=H, json={"machine": mid, "intent": "x"}).json()["id"]
    for ts, cost in [(1000.0, 0.0003), (1005.0, 0.0003), (1010.0, 0.0003)]:
        client.post(f"/api/tasks/{tid}/ledger", headers=H, json={"rows": [
            {"machine": "fa", "task_id": tid, "kind": "decide", "command": "live frame", "served_model": "m-auto",
             "prompt_tokens": 500, "completion_tokens": 50, "cost_usd": cost, "ts": ts}]})
    live = client.get("/api/state", headers=H).json()["summary"]["live"]
    assert live["frames"] == 3 and live["tokens"] == 1650 and live["cost_usd"] == 0.0009
    assert live["per_minute_usd"] == pytest.approx(0.0009 / (10.0 / 60.0), rel=1e-3)   # 10 s span -> per minute
    assert live["span_s"] == 10.0
