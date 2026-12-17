"""WP03: dispatcher in-process tests (no network, no real server)."""

import pytest
from fastapi.testclient import TestClient

from fleetdive.server.dispatcher import create_app

TOKEN = "test-token-123"
H = {"X-Fleet-Token": TOKEN}


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN)
    return TestClient(app)


def test_every_route_needs_the_token(client):
    for method, path in [("get", "/api/machines"), ("get", "/api/summary"), ("get", "/api/state"),
                         ("get", "/api/approvals"), ("get", "/api/ledger"), ("get", "/api/policy"),
                         ("post", "/api/tasks"), ("post", "/api/register")]:
        r = client.post(path, json={}) if method == "post" else client.get(path)
        assert r.status_code == 401, path
    assert client.get("/api/machines", headers={"X-Fleet-Token": "wrong"}).status_code == 401


def test_two_machines_two_tasks_approval_and_summary(client):
    a = client.post("/api/register", headers=H, json={"name": "mac-mini", "kind": "mock"}).json()
    b = client.post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"}).json()
    assert a["policy"] and a["machine_id"] != b["machine_id"]
    t1 = client.post("/api/tasks", headers=H, json={"machine": a["machine_id"], "intent": "write a note"}).json()
    t2 = client.post("/api/tasks", headers=H, json={"machine": b["machine_id"], "intent": "email the team"}).json()
    n1 = client.get(f"/api/machines/{a['machine_id']}/tasks/next", headers=H).json()["task"]
    n2 = client.get(f"/api/machines/{b['machine_id']}/tasks/next", headers=H).json()["task"]
    assert n1["id"] == t1["id"] and n2["id"] == t2["id"]
    assert client.get(f"/api/machines/{a['machine_id']}/tasks/next", headers=H).json()["task"] is None

    # machine b asks for approval on a send and blocks until the phone approves
    ap = client.post(f"/api/tasks/{t2['id']}/approvals", headers=H,
                     json={"machine": b["machine_id"], "command": "send #3", "rule": "send needs approval"}).json()
    assert client.get(f"/api/approvals/{ap['approval_id']}", headers=H).json()["status"] == "pending"
    assert len(client.get("/api/approvals", headers=H, params={"status": "pending"}).json()) == 1
    d = client.post(f"/api/approvals/{ap['approval_id']}/decide", headers=H, json={"approve": True}).json()
    assert d["status"] == "approved"

    # ledger rows stream back and aggregate
    for mid, tid, tokens in [(a["machine_id"], t1["id"], 500), (b["machine_id"], t2["id"], 900)]:
        row = {"machine": mid, "task_id": tid, "kind": "plan", "requested_model": "auto",
               "served_model": "m-auto", "prompt_tokens": tokens, "completion_tokens": 100, "cost_usd": None}
        assert client.post(f"/api/tasks/{tid}/ledger", headers=H, json={"rows": [row]}).json()["accepted"] == 1
    client.post(f"/api/tasks/{t1['id']}/result", headers=H, json={"success": True, "result": {"executed": ["done"]}})
    client.post(f"/api/tasks/{t2['id']}/result", headers=H, json={"success": False, "blocked": "not approved"})
    s = client.get("/api/summary", headers=H).json()
    assert s["total"]["model_steps"] == 2 and s["rows"] == 2
    assert s["per_machine"][a["machine_id"]]["model_steps"] == 1
    st = client.get("/api/state", headers=H).json()
    assert len(st["machines"]) == 2 and st["approvals"] == []
    tasks = {t["id"]: t["status"] for t in client.get("/api/tasks", headers=H).json()}
    assert tasks[t1["id"]] == "done" and tasks[t2["id"]] == "blocked"


def test_policy_distribution_and_validation(client):
    assert "[policy]" in client.get("/api/policy", headers=H).json()["policy"]
    assert client.post("/api/policy", headers=H, json={"policy": "nope"}).status_code == 400
    new = '[policy]\nforbidden_verbs = ["pay"]\n'
    assert client.post("/api/policy", headers=H, json={"policy": new}).status_code == 200
    reg = client.post("/api/register", headers=H, json={"name": "x", "kind": "mock"}).json()
    assert reg["policy"] == new


def test_unknown_machine_and_empty_intent_are_refused(client):
    assert client.post("/api/tasks", headers=H, json={"machine": "nope", "intent": "x"}).status_code == 404
    reg = client.post("/api/register", headers=H, json={"name": "x", "kind": "mock"}).json()
    assert client.post("/api/tasks", headers=H, json={"machine": reg["machine_id"], "intent": " "}).status_code == 400
