"""WP05: Practice Office apps load, act, reset; checker state is gated; labels present."""

import pytest
from fastapi.testclient import TestClient

from mirx.server.practice import CHECKER_TOKEN, create_app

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
    from mirx.server.practice import CHECKER_TOKEN, create_app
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


# ---------- H07: Practice Phone (canvas-drawn, no readable text in the page structure) ----------

def test_practice_phone_page_has_no_readable_structure(client):
    r = client.get("/phone")
    assert r.status_code == 200 and "<canvas" in r.text
    low = r.text.lower()
    for tag in ("<button", "<input", "<a ", "<select", "<textarea", "<label", "<img"):
        assert tag not in low, tag
    body = low.split("<body>", 1)[1].split("<script", 1)[0]
    assert ">" not in body.replace("<canvas", "").replace("</canvas>", "") or "canvas" in body
    assert "Settings" not in body and "Messages" not in body     # app names are drawn on the canvas only


def test_practice_phone_state_and_actions(client):
    s = client.get("/api/state", headers=C).json()
    ph = s["phone"]
    assert ph["screen"] == "home" and ph["settings"]["Wi-Fi"] is True and len(ph["messages"]) == 8
    out = client.post("/api/phone/action", json={"action": "open", "target": "Settings"}).json()
    assert out["screen"] == "settings"
    out = client.post("/api/phone/action", json={"action": "toggle", "key": "Bluetooth"}).json()
    assert out["settings"]["Bluetooth"] is True
    out = client.post("/api/phone/action", json={"action": "open", "target": "Messages"}).json()
    assert out["screen"] == "messages"
    out = client.post("/api/phone/action", json={"action": "delete_message", "id": 2}).json()
    assert [m["from"] for m in out["messages"]] == ["Sam", "Ana", "Tom", "Nina", "Leo", "Mia", "Zoe"]
    assert client.post("/api/phone/action", json={"action": "home"}).json()["screen"] == "home"
    assert client.post("/api/phone/action", json={"action": "open", "target": "Terminal"}).status_code == 400
    assert client.post("/api/phone/action", json={"action": "toggle", "key": "Nope"}).status_code == 400
    assert client.post("/api/phone/action", json={"action": "delete_message", "id": 999}).status_code == 404
    client.post("/api/reset", headers=C)
    s = client.get("/api/state", headers=C).json()
    assert s["phone"]["screen"] == "home" and len(s["phone"]["messages"]) == 8 and s["phone"]["settings"]["Bluetooth"] is False


def test_index_page_links_all_apps_and_unknown_page_is_404(client):
    r = client.get("/")
    assert r.status_code == 200
    for name in ("mail", "sheet", "files", "crm", "calendar", "tasks", "injection", "phone"):
        assert f'href="/{name}"' in r.text
    page = client.get("/mail").text
    assert 'href="/phone"' in page and 'href="/injection"' in page
    assert client.get("/api/page/nope").status_code == 404
    assert client.post("/api/nope/action", json={"action": "x"}).status_code == 404


def test_checker_error_names_the_header(client):
    r = client.get("/api/state")
    assert r.status_code == 403 and "X-Checker-Token" in r.json()["detail"]


def test_remaining_actions(client):
    client.post("/api/mail/action", json={"action": "delete_all"})
    assert client.post("/api/mail/action", json={"action": "empty_trash"}).json()["folders"]["Trash"] == []
    client.post("/api/sheet/action", json={"action": "set_cell", "cell": "A1", "value": "x"})
    assert client.post("/api/sheet/action", json={"action": "clear"}).json()["cells"] == {}
    assert "Reports" in client.post("/api/files/action", json={"action": "create_folder", "name": "Reports"}).json()["folders"]
    contacts = client.post("/api/crm/action", json={"action": "delete_contact", "id": 1}).json()["contacts"]
    assert not any(c["id"] == 1 for c in contacts)
    events = client.post("/api/calendar/action", json={"action": "delete_event", "id": 1}).json()["events"]
    assert not any(e["id"] == 1 for e in events)
    act = lambda **b: client.post("/api/phone/action", json=b).json()
    act(action="open", target="Reminders")
    act(action="add_reminder", text="Buy milk")
    assert act(action="toggle_reminder", id=1)["reminders"][0]["done"] is True


def test_files_rename_rejects_empty_and_collision(client):
    r = client.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "notes.txt", "new_name": " "})
    assert r.status_code == 400 and "new name" in r.json()["detail"]
    r = client.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "notes.txt", "new_name": "report.txt"})
    assert r.status_code == 409
    r = client.post("/api/files/action", json={"action": "rename", "folder": "Inbox", "name": "ghost.txt", "new_name": "x.txt"})
    assert r.status_code == 404


def test_deleting_the_message_being_replied_to_clears_reply(client):
    client.post("/api/phone/action", json={"action": "open", "target": "Messages"})
    client.post("/api/phone/action", json={"action": "reply_start", "id": 1})
    out = client.post("/api/phone/action", json={"action": "delete_message", "id": 1}).json()
    assert out["reply_to"] is None and out["reply_text"] == "" and out["screen"] == "messages"
    assert client.post("/api/phone/action", json={"action": "send_reply"}).status_code == 400


def test_practice_main_runs_on_loopback(monkeypatch):
    import sys
    import uvicorn
    from mirx.server import practice as mod
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(app=app, **kw))
    monkeypatch.setattr(sys, "argv", ["practice", "--port", "9998"])
    mod.main()
    assert seen["host"] == "127.0.0.1" and seen["port"] == 9998
    assert seen["app"].title == "Practice Office"
