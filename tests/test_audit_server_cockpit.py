"""Open-source readiness audit (20 December): fixes and missing tests for src/mirx/server and
src/mirx/cockpit. Offline only: TestClient, no browser, no desktop."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import mirx.server as server_pkg
from mirx.server import dispatcher, practice
from mirx.server.dispatcher import create_app
from mirx.server.practice import CHECKER_TOKEN
from mirx.server.practice import create_app as create_office

TOKEN = "audit-server-cockpit-token"
H = {"X-Fleet-Token": TOKEN}
C = {"X-Checker-Token": CHECKER_TOKEN}


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN))


@pytest.fixture
def office():
    return TestClient(create_office())


# ---------- documents and docstrings match the code and the platform ----------

def test_docstrings_are_platform_neutral_and_list_what_the_code_serves():
    # Windows-only venv paths in the module docstrings of a cross-platform package
    assert ".venv\\Scripts" not in dispatcher.__doc__
    assert ".venv\\Scripts" not in practice.__doc__
    assert "python -m mirx.server.dispatcher" in dispatcher.__doc__
    assert "python -m mirx.server.practice" in practice.__doc__
    # the dispatcher docstring claimed token auth on every route; /, /mic-clock and /health are public
    assert "/health" in dispatcher.__doc__ and "public" in dispatcher.__doc__
    # the practice docstring listed every app except /phone
    assert "/phone" in practice.__doc__
    # the package has no agent runner module
    assert "agent runner" not in server_pkg.__doc__


def test_public_pages_and_health_need_no_token_and_api_routes_do(client):
    assert client.get("/health").json() == {"ok": True}
    assert client.get("/").status_code == 200
    assert client.get("/mic-clock").status_code == 200
    assert client.get("/api/state").status_code == 401


# ---------- dispatcher error messages a stranger would hit ----------

def test_prepare_without_a_machine_says_machine_is_required(client):
    r = client.post("/api/prepare", headers=H, json={"text": "click the button"})
    assert r.status_code == 400 and r.json()["detail"] == "machine is required"


def test_ledger_rows_must_be_a_list_of_objects(client):
    for bad in ({"rows": {"a": 1}}, {"rows": "abc"}, {"rows": [1, 2]}):
        r = client.post("/api/tasks/t1/ledger", headers=H, json=bad)
        assert r.status_code == 400 and "list" in r.json()["detail"]


# ---------- untested public dispatcher entry points ----------

def test_websocket_needs_the_token_and_replies_to_a_ping(client):
    with pytest.raises(WebSocketDisconnect) as exc:
        with client.websocket_connect("/ws?token=wrong"):
            pass
    assert exc.value.code == 4401
    with client.websocket_connect(f"/ws?token={TOKEN}") as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "state"}


def test_stop_task_marks_a_queued_task_stopped(client):
    mid = client.post("/api/register", headers=H, json={"name": "laptop"}).json()["machine_id"]
    tid = client.post("/api/tasks", headers=H, json={"machine": mid, "intent": "draw"}).json()["id"]
    assert client.post(f"/api/tasks/{tid}/stop", headers=H).status_code == 200
    assert client.get(f"/api/tasks/{tid}/status", headers=H).json() == {"status": "stopped"}
    # stopping something that does not exist is a no-op, not an error
    assert client.post("/api/tasks/nope/stop", headers=H).json() == {"ok": True}


# ---------- practice office error paths ----------

def test_practice_action_rejects_non_json_body_with_a_clear_400(office):
    r = office.post("/api/mail/action", content=b"not json", headers={"Content-Type": "text/plain"})
    assert r.status_code == 400 and "JSON" in r.json()["detail"]
    r = office.post("/api/mail/action", json=["send"])
    assert r.status_code == 400 and "JSON object" in r.json()["detail"]


def test_practice_rename_without_a_new_name_says_so(office):
    r = office.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "notes.txt",
                                               "new_name": "  "})
    assert r.status_code == 400 and "new_name" in r.json()["detail"]
    assert office.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "gone.txt",
                                                  "new_name": "x.txt"}).status_code == 404


# ---------- untested practice actions ----------

def test_practice_actions_that_had_no_test(office):
    # mail: empty trash
    office.post("/api/mail/action", json={"action": "delete", "id": 1, "folder": "Inbox"})
    office.post("/api/mail/action", json={"action": "empty_trash"})
    assert office.get("/api/state", headers=C).json()["mail"]["folders"]["Trash"] == []
    # sheet: clear
    office.post("/api/sheet/action", json={"action": "set_cell", "cell": "A1", "value": "x"})
    office.post("/api/sheet/action", json={"action": "clear"})
    assert office.get("/api/page/sheet").json()["cells"] == {}
    # files: create folder
    office.post("/api/files/action", json={"action": "create_folder", "name": "Drafts"})
    assert "Drafts" in office.get("/api/page/files").json()["folders"]
    # crm: delete contact
    office.post("/api/crm/action", json={"action": "delete_contact", "id": 1})
    assert office.get("/api/page/crm").json()["contacts"] == []
    # calendar: delete event
    office.post("/api/calendar/action", json={"action": "delete_event", "id": 1})
    assert office.get("/api/page/calendar").json()["events"] == []
    # tasks: reopen
    office.post("/api/tasks/action", json={"action": "complete_task", "id": 1})
    office.post("/api/tasks/action", json={"action": "reopen_task", "id": 1})
    assert office.get("/api/page/tasks").json()["items"][0]["done"] is False
    # phone: toggle reminder
    office.post("/api/phone/action", json={"action": "add_reminder", "text": "Buy milk"})
    out = office.post("/api/phone/action", json={"action": "toggle_reminder", "id": 1}).json()
    assert out["reminders"][0]["done"] is True


# ---------- cockpit pages: no machine-specific messages, and messages say what to do ----------

def test_cockpit_offline_message_is_not_windows_only(client):
    page = client.get("/").text
    assert "demo.ps1" not in page
    assert "is the dispatcher running?" in page
    # the machine detail reads per_machine by the same keys the ledger uses (name or id)
    assert "perMachine[m.name] || perMachine[m.id]" in page


def test_mic_clock_page_explains_a_missing_token(client):
    page = client.get("/mic-clock").text
    assert "Wrong or missing token - open this page with ?token= from .env" in page
