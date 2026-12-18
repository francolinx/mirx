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
        env = dict(os.environ, FLEET_URL=f"http://127.0.0.1:{port}", FLEET_TOKEN=TOKEN)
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
    env = {k: v for k, v in os.environ.items() if k != "FLEET_URL"}
    env["FLEET_TOKEN"] = TOKEN
    if "FLEET_URL=" in (ROOT / ".env").read_text(encoding="utf-8"):
        pytest.skip("this machine's .env sets FLEET_URL")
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
