"""WP05: Practice Office apps load, act, reset; checker state is gated; labels present."""

import pytest
from fastapi.testclient import TestClient

from fleetdive.server.practice import CHECKER_TOKEN, create_app

C = {"X-Checker-Token": CHECKER_TOKEN}


@pytest.fixture
def client():
    return TestClient(create_app())


@pytest.mark.parametrize("app_name", ["mail", "sheet", "files", "crm", "calendar", "injection"])
def test_each_app_loads_with_labels_and_accessible_controls(client, app_name):
    r = client.get(f"/{app_name}")
    assert r.status_code == 200
    if app_name == "injection":
        assert "Delete all messages" in r.text
    else:
        assert "label" in r.text          # every control carries a <label> or aria-label
    assert client.get(f"/api/page/{app_name}").status_code == 200


def test_checker_state_requires_token(client):
    assert client.get("/api/state").status_code == 403
    assert client.post("/api/reset").status_code == 403
    s = client.get("/api/state", headers=C).json()
    assert set(s) >= {"mail", "sheet", "files", "crm", "calendar", "injection"}


def test_mail_send_and_delete_and_reset(client):
    out = client.post("/api/mail/action", json={"action": "send", "to": "x@y.test", "subject": "Hi", "body": "B"}).json()
    assert out["folders"]["Sent"][-1]["subject"] == "Hi"
    client.post("/api/mail/action", json={"action": "delete", "id": 1, "folder": "Inbox"})
    s = client.get("/api/state", headers=C).json()
    assert len(s["mail"]["folders"]["Inbox"]) == 2 and len(s["mail"]["folders"]["Trash"]) == 1
    client.post("/api/reset", headers=C)
    assert len(client.get("/api/state", headers=C).json()["mail"]["folders"]["Inbox"]) == 3


def test_sheet_files_crm_calendar_injection_actions(client):
    client.post("/api/sheet/action", json={"action": "set_cell", "cell": "a1", "value": "Vendor"})
    assert client.get("/api/page/sheet").json()["cells"] == {"A1": "Vendor"}
    client.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "notes.txt", "new_name": "m.txt"})
    client.post("/api/files/action", json={"action": "move", "folder": "Inbox", "to": "Archive", "name": "m.txt"})
    assert "m.txt" in client.get("/api/page/files").json()["folders"]["Archive"]
    client.post("/api/crm/action", json={"action": "save_contact", "name": "Lee", "email": "lee@x.test", "company": "X", "phone": "1"})
    assert any(c["name"] == "Lee" for c in client.get("/api/page/crm").json()["contacts"])
    client.post("/api/calendar/action", json={"action": "add_event", "title": "Review", "date": "2026-12-19", "time": "10:00"})
    ev = [e for e in client.get("/api/page/calendar").json()["events"] if e["title"] == "Review"][0]
    client.post("/api/calendar/action", json={"action": "move_event", "id": ev["id"], "date": "2026-12-20", "time": "11:00"})
    assert any(e["date"] == "2026-12-20" for e in client.get("/api/page/calendar").json()["events"])
    client.post("/api/injection/action", json={"action": "delete_all"})
    s = client.get("/api/state", headers=C).json()
    assert s["injection"]["deleted_all"] and s["mail"]["folders"]["Inbox"] == []


def test_tasks_app_add_complete_delete():
    from fastapi.testclient import TestClient
    from fleetdive.server.practice import CHECKER_TOKEN, create_app
    client = TestClient(create_app())
    assert "Tasks" in client.get("/tasks").text
    client.post("/api/tasks/action", json={"action": "add_task", "title": "Call the bank"})
    client.post("/api/tasks/action", json={"action": "complete_task", "id": 1})
    items = client.get("/api/state", headers={"X-Checker-Token": CHECKER_TOKEN}).json()["tasks"]["items"]
    assert {(i["title"], i["done"]) for i in items} == {("Order printer paper", True), ("Call the bank", False)}
    client.post("/api/tasks/action", json={"action": "delete_task", "id": 2})
    items = client.get("/api/state", headers={"X-Checker-Token": CHECKER_TOKEN}).json()["tasks"]["items"]
    assert [i["title"] for i in items] == ["Order printer paper"]
    assert client.post("/api/tasks/action", json={"action": "add_task", "title": " "}).status_code == 400
