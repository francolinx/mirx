"""Open-source readiness audit, round 2: break round 1's fixes and cover what round 1 missed in
src/mirx/server and src/mirx/cockpit. Offline only: TestClient, no browser, no desktop."""

from __future__ import annotations

import sys

import pytest
import uvicorn
from fastapi.testclient import TestClient

from mirx.server import dispatcher, practice
from mirx.server.dispatcher import create_app
from mirx.server.practice import CHECKER_TOKEN
from mirx.server.practice import create_app as create_office

TOKEN = "audit-round2-token"
H = {"X-Fleet-Token": TOKEN}
C = {"X-Checker-Token": CHECKER_TOKEN}


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN))


@pytest.fixture
def office():
    return TestClient(create_office())


# ---------- a malformed ledger row must not poison /api/summary and /api/state forever ----------

def test_bad_ledger_row_fields_are_400_and_do_not_break_the_summary(tmp_path):
    c = TestClient(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN), raise_server_exceptions=False)
    bad_rows = [
        {"machine": ["m"]},
        {"machine": "m", "ts": "soon"},
        {"machine": "m", "kind": "plan", "cost_usd": "abc"},
        {"machine": "m", "kind": "plan", "prompt_tokens": "x", "completion_tokens": 1},
        {"machine": "m", "kind": "plan", "cost_usd": True},
    ]
    for row in bad_rows:
        r = c.post("/api/tasks/t1/ledger", headers=H, json={"rows": [row]})
        assert r.status_code == 400, row
        assert "ledger row" in r.json()["detail"]
    assert c.post("/api/tasks/t1/ledger", headers=H, json={"rows": 0}).status_code == 400
    # nothing was stored, so the cockpit snapshot still works
    assert c.get("/api/summary", headers=H).status_code == 200
    assert c.get("/api/state", headers=H).status_code == 200


# ---------- remaining 500s on malformed JSON bodies ----------

def test_malformed_bodies_get_400_not_500(client):
    reg = client.post("/api/register", headers=H, json={"name": "laptop"}).json()
    mid = reg["machine_id"]
    for path, body in [
        ("/api/mic_clock", {"rows": [1, 2]}),
        ("/api/tips", {"text": "hi", "cost_usd": "abc"}),
        ("/api/tasks", {"machine": ["a"], "intent": "x"}),
        ("/api/tasks", {"machine": 5, "intent": "x"}),
        ("/api/prepare", {"machine": ["a"], "text": "x"}),
        (f"/api/tasks/t1/approvals", {"machine": ["a"], "command": "send", "rule": "r"}),
        (f"/api/tasks/t1/approvals", {"machine": mid, "command": {"a": 1}, "rule": "r"}),
    ]:
        r = client.post(path, headers=H, json=body)
        assert r.status_code == 400, (path, body, r.status_code)
    # missing required approval fields are now 400, naming the field
    r = client.post("/api/tasks/t1/approvals", headers=H, json={"command": "send"})
    assert r.status_code == 400 and "machine" in r.json()["detail"]
    r = client.post("/api/tasks/t1/approvals", headers=H, json={"machine": mid, "command": "send"})
    assert r.status_code == 400 and "rule" in r.json()["detail"]
    # a numeric string cost is still accepted
    assert client.post("/api/tips", headers=H, json={"text": "hi", "cost_usd": "0.5"}).status_code == 200


def test_practice_unhashable_folder_is_400_not_500(office):
    r = office.post("/api/mail/action", json={"action": "delete", "id": 1, "folder": ["Inbox"]})
    assert r.status_code == 400 and "folder" in r.json()["detail"]
    r = office.post("/api/files/action", json={"action": "rename", "folder": ["Inbox"], "name": "notes.txt",
                                               "new_name": "x.txt"})
    assert r.status_code == 400 and "folder" in r.json()["detail"]
    for body in ({"action": "move", "folder": ["Inbox"], "name": "notes.txt", "to": "Archive"},
                 {"action": "move", "folder": "Inbox", "name": "notes.txt", "to": ["Archive"]}):
        r = office.post("/api/files/action", json=body)
        assert r.status_code == 400 and "folder" in r.json()["detail"]


# ---------- error messages say what to do next ----------

def test_auth_errors_name_the_header_and_the_setup_command(client, office):
    assert "X-Fleet-Token" in client.get("/api/state").json()["detail"]
    assert "X-Checker-Token" in office.get("/api/state").json()["detail"]


def test_missing_fleet_token_message_points_at_first_run(tmp_path, monkeypatch):
    monkeypatch.setattr(dispatcher, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("FLEET_TOKEN", raising=False)
    with pytest.raises(RuntimeError) as exc:
        create_app(db_path=tmp_path / "d.sqlite3", token=None)
    assert "scripts/first_run.py" in str(exc.value)


# ---------- public CLI entry points ----------

def test_dispatcher_main_refuses_non_loopback_host(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["dispatcher", "--host", "0.0.0.0"])
    with pytest.raises(SystemExit) as exc:
        dispatcher.main()
    assert "loopback" in str(exc.value)


def test_dispatcher_main_binds_loopback_and_uses_the_port(tmp_path, monkeypatch):
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(kw))
    monkeypatch.setenv("FLEET_TOKEN", TOKEN)
    monkeypatch.setattr(sys, "argv", ["dispatcher", "--port", "18765", "--db", str(tmp_path / "d.sqlite3")])
    dispatcher.main()
    assert seen["host"] == "127.0.0.1" and seen["port"] == 18765


def test_practice_main_binds_loopback_and_uses_the_port(monkeypatch):
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(kw))
    monkeypatch.setattr(sys, "argv", ["practice", "--port", "18770"])
    practice.main()
    assert seen["host"] == "127.0.0.1" and seen["port"] == 18770
