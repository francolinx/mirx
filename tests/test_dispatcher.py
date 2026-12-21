"""WP03: dispatcher in-process tests (no network, no real server)."""

import json

import pytest
from fastapi.testclient import TestClient

from mirx.server.dispatcher import create_app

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
    # bad TOML and unknown keys are refused, with a message, and never stored
    bad_toml = "[policy]\nforbidden_verbs = [\n"
    r = client.post("/api/policy", headers=H, json={"policy": bad_toml})
    assert r.status_code == 400 and "not valid TOML" in r.json()["detail"]
    unknown = '[policy]\nallow_everything = true\n'
    r = client.post("/api/policy", headers=H, json={"policy": unknown})
    assert r.status_code == 400 and "unknown policy keys" in r.json()["detail"]
    assert "allow_everything" not in client.get("/api/policy", headers=H).json()["policy"]
    new = '[policy]\nforbidden_verbs = ["pay"]\n'
    assert client.post("/api/policy", headers=H, json={"policy": new}).status_code == 200
    reg = client.post("/api/register", headers=H, json={"name": "x", "kind": "mock"}).json()
    assert reg["policy"] == new


@pytest.mark.parametrize("bad, needle", [
    ("[policy]\nforbidden_verbs = 5\n", "list of strings"),
    ("[policy]\nconfirm_verbs = 1\n", "list of strings"),
    ('[policy]\nforbidden_verbs = "pay"\n', "list of strings"),
    ('[policy]\nforbidden_text = ["("]\n', "not a valid regex"),
    ('[policy]\nforbidden_apps = ["ok", 3]\n', "list of strings"),
    ("# [policy]\nallow_everything = true\n", "must contain a [policy] table"),
    ("[other]\nx = 1\n", "must contain a [policy] table"),
    ("[policy]\nforbidden_verbs = [\n", "not valid TOML"),
    ("[policy]\nallow_everything = true\n", "unknown policy keys"),
])
def test_bad_policy_is_refused_and_never_stored(client, bad, needle):
    r = client.post("/api/policy", headers=H, json={"policy": bad})
    assert r.status_code == 400, r.text
    assert r.json()["detail"].startswith("policy was not saved:") and needle in r.json()["detail"]
    stored = client.get("/api/policy", headers=H).json()["policy"]
    assert stored != bad and "allow_everything" not in stored and "forbidden_verbs = 5" not in stored


def test_a_full_valid_policy_is_still_accepted(client):
    good = ("[policy]\n"
            'forbidden_apps = ["Terminal"]\n'
            'forbidden_domains = ["paypal.com"]\n'
            'forbidden_verbs = ["pay"]\n'
            "forbidden_text = ['(?i)\\bwire transfer\\b']\n"
            'confirm_verbs = ["send", "delete"]\n')
    assert client.post("/api/policy", headers=H, json={"policy": good}).status_code == 200
    assert client.get("/api/policy", headers=H).json()["policy"] == good
    reg = client.post("/api/register", headers=H, json={"name": "x", "kind": "mock"}).json()
    assert reg["policy"] == good


def test_unknown_machine_and_empty_intent_are_refused(client):
    assert client.post("/api/tasks", headers=H, json={"machine": "nope", "intent": "x"}).status_code == 404
    reg = client.post("/api/register", headers=H, json={"name": "x", "kind": "mock"}).json()
    assert client.post("/api/tasks", headers=H, json={"machine": reg["machine_id"], "intent": " "}).status_code == 400


def test_token_required_on_every_api_route(client):
    get_paths = ["/api/machines", "/api/machines/m1/frame", "/api/machines/m1/watching",
                 "/api/machines/m1/tasks/next", "/api/tasks", "/api/tasks/t1/status",
                 "/api/approvals", "/api/approvals/1", "/api/ledger", "/api/summary",
                 "/api/story_cards", "/api/tips", "/api/state", "/api/policy"]
    post_paths = ["/api/register", "/api/machines/m1/heartbeat", "/api/machines/m1/frame",
                  "/api/tasks", "/api/prepare", "/api/tasks/t1/result", "/api/tasks/t1/ledger",
                  "/api/tasks/t1/stop", "/api/tasks/t1/approvals", "/api/drafts", "/api/tips",
                  "/api/approvals/1/decide", "/api/policy", "/api/mic_clock"]
    for path in get_paths:
        assert client.get(path).status_code == 401, path
    for path in post_paths:
        assert client.post(path, json={}).status_code == 401, path
    assert client.delete("/api/machines/m1").status_code == 401
    # the two pages and /health need no token
    assert client.get("/").status_code == 200 and client.get("/mic-clock").status_code == 200
    assert client.get("/health").json() == {"ok": True}
    r = client.get("/api/machines")
    assert r.status_code == 401 and "X-Fleet-Token" in r.json()["detail"]


def test_heartbeat_updates_machine_status(client):
    mid = client.post("/api/register", headers=H, json={"name": "m", "kind": "mock"}).json()["machine_id"]
    assert client.post(f"/api/machines/{mid}/heartbeat", headers=H, json={"status": "busy"}).json() == {"ok": True}
    m = client.get("/api/machines", headers=H).json()[0]
    assert m["status"] == "busy" and m["online"] is True and m["state"] == "busy"
    assert client.post(f"/api/machines/{mid}/heartbeat", headers=H).status_code == 200


def test_websocket_ping_and_wrong_token(tmp_path):
    from fastapi import WebSocketDisconnect
    app = create_app(db_path=tmp_path / "w.sqlite3", token=TOKEN)
    c = TestClient(app)
    with c.websocket_connect(f"/ws?token={TOKEN}") as ws:
        ws.send_text("ping")
        assert ws.receive_json() == {"type": "state"}
    with pytest.raises(WebSocketDisconnect):
        with c.websocket_connect("/ws?token=wrong") as ws:
            ws.receive_json()


def test_create_app_needs_fleet_token(tmp_path, monkeypatch):
    monkeypatch.setattr("mirx.server.dispatcher.load_dotenv", lambda: None)
    monkeypatch.delenv("FLEET_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="FLEET_TOKEN is not set"):
        create_app(db_path=tmp_path / "x.sqlite3")
    with pytest.raises(RuntimeError, match="FLEET_TOKEN is not set"):
        create_app(db_path=tmp_path / "x.sqlite3", token="")


def test_tip_cost_must_be_a_finite_number(client):
    for bad in ("free", "inf", "nan", "-inf", True, False):
        r = client.post("/api/tips", headers=H, json={"text": "x", "cost_usd": bad})
        assert r.status_code == 400 and r.json()["detail"] == "cost_usd must be a finite number", bad
    for good in (0.002, 1, "0.5"):
        assert client.post("/api/tips", headers=H, json={"text": "x", "cost_usd": good}).status_code == 200, good
    assert client.post("/api/tips", headers=H, json={"text": "x", "cost_usd": None}).status_code == 200
    # a huge JSON integer overflows float(); it must be a 400, not a 500
    raw = '{"text": "x", "cost_usd": ' + "9" * 400 + "}"
    r = client.post("/api/tips", headers={**H, "Content-Type": "application/json"}, content=raw)
    assert r.status_code == 400 and r.json()["detail"] == "cost_usd must be a finite number"


def test_mic_clock_rows_are_validated_and_path_is_relative(tmp_path, monkeypatch):
    app = create_app(db_path=tmp_path / "m.sqlite3", token=TOKEN, runs_dir=tmp_path / "runs")
    c = TestClient(app)
    good = {"command": "copy", "said": "copy", "ms_to_first_action": 200.0, "ok": True}
    assert c.post("/api/mic_clock", headers=H, json={"rows": ["copy"]}).status_code == 400
    for bad in ({**good, "ms_to_first_action": "200"},
                {**good, "ms_to_first_action": True},
                {**good, "ok": "yes"},
                {**good, "command": 7},
                {**good, "said": None}):
        r = c.post("/api/mic_clock", headers=H, json={"rows": [good, bad]})
        assert r.status_code == 400, bad
    raw = json.dumps({"rows": [good]}).replace("200.0", "Infinity")   # httpx refuses inf; raw JSON carries it
    assert c.post("/api/mic_clock", headers={**H, "Content-Type": "application/json"}, content=raw).status_code == 400
    interim = {**good, "last_interim_before_final_ms": 200.0}
    raw = json.dumps({"rows": [interim]}).replace("200.0", "NaN")    # NaN in the other timing column too
    assert c.post("/api/mic_clock", headers={**H, "Content-Type": "application/json"}, content=raw).status_code == 400
    raw = json.dumps({"rows": [good]}).replace("200.0", "9" * 400)   # huge int overflows float(): 400, not 500
    assert c.post("/api/mic_clock", headers={**H, "Content-Type": "application/json"}, content=raw).status_code == 400
    r = c.post("/api/mic_clock", headers=H, json={"rows": [good, {**good, "ms_to_first_action": None, "ok": False}]})
    assert r.status_code == 200 and r.json()["path"] == "runs/mic_clock.json"
    # runs_dir "." must not produce an absolute path like /mic_clock.json
    monkeypatch.chdir(tmp_path)
    app2 = create_app(db_path=tmp_path / "m2.sqlite3", token=TOKEN, runs_dir=".")
    c2 = TestClient(app2)
    r2 = c2.post("/api/mic_clock", headers=H, json={"rows": [good]})
    assert r2.status_code == 200 and r2.json()["path"] == "mic_clock.json"
    # a nested relative runs_dir keeps its folders in the returned path
    app3 = create_app(db_path=tmp_path / "m3.sqlite3", token=TOKEN, runs_dir="data/runs")
    c3 = TestClient(app3)
    r3 = c3.post("/api/mic_clock", headers=H, json={"rows": [good]})
    assert r3.status_code == 200 and r3.json()["path"] == "data/runs/mic_clock.json"


def test_dispatcher_main_refuses_non_loopback_and_passes_flags(tmp_path, monkeypatch):
    import sys
    import uvicorn
    from mirx.server import dispatcher as mod
    monkeypatch.setattr(sys, "argv", ["dispatcher", "--host", "0.0.0.0"])
    with pytest.raises(SystemExit) as exc:
        mod.main()
    assert "non-loopback" in str(exc.value)
    seen = {}
    monkeypatch.setattr(uvicorn, "run", lambda app, **kw: seen.update(app=app, **kw))
    monkeypatch.setenv("FLEET_TOKEN", TOKEN)
    monkeypatch.setattr(sys, "argv", ["dispatcher", "--port", "9999", "--db", str(tmp_path / "cli.sqlite3")])
    mod.main()
    assert seen["host"] == "127.0.0.1" and seen["port"] == 9999
    assert seen["app"].state.token == TOKEN and (tmp_path / "cli.sqlite3").exists()
