"""Open-source readiness audit, round 5: small server and evals fixes. Offline only."""

from __future__ import annotations

import importlib.util
import inspect
import socket
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mirx.evals import suite
from mirx.server.dispatcher import create_app
from mirx.server.practice import CHECKER_TOKEN

TOKEN = "audit-round5-token"
H = {"X-Fleet-Token": TOKEN}
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(db_path=tmp_path / "d.sqlite3", token=TOKEN))


# ---------- dispatcher: heartbeat / result on unknown ids ----------

def test_heartbeat_and_result_report_known_for_unknown_ids(client):
    reg = client.post("/api/register", headers=H, json={"name": "laptop", "kind": "mock"}).json()
    mid = reg["machine_id"]
    assert client.post(f"/api/machines/{mid}/heartbeat", headers=H, json={}).json() == {"ok": True, "known": True}
    assert client.post("/api/machines/nope/heartbeat", headers=H, json={}).json() == {"ok": True, "known": False}

    task = client.post("/api/tasks", headers=H, json={"machine": mid, "intent": "x"}).json()
    assert client.get(f"/api/machines/{mid}/tasks/next", headers=H).json()["task"]["id"] == task["id"]
    r = client.post(f"/api/tasks/{task['id']}/result", headers=H, json={"success": True, "result": {}})
    assert r.json() == {"ok": True, "known": True}
    r = client.post("/api/tasks/nope/result", headers=H, json={"success": True})
    assert r.status_code == 200 and r.json() == {"ok": True, "known": False}
    # the known task's result still sets its machine back to idle
    assert client.get("/api/machines", headers=H).json()[0]["state"] == "idle"


def test_approvals_require_machine_command_and_rule(client):
    for body, missing in [
        ({"command": "send", "rule": "r"}, "machine"),
        ({"machine": "m", "rule": "r"}, "command"),
        ({"machine": "m", "command": "send"}, "rule"),
        ({"machine": "m", "command": "send", "rule": ""}, "rule"),
        ({"machine": "m", "command": "   ", "rule": "r"}, "command"),
        ({"machine": None, "command": "send", "rule": "r"}, "machine"),
    ]:
        r = client.post("/api/tasks/t1/approvals", headers=H, json=body)
        assert r.status_code == 400 and missing in r.json()["detail"], (body, r.status_code, r.text)
    ok = client.post("/api/tasks/t1/approvals", headers=H,
                     json={"machine": "m", "command": "send", "rule": "r"})
    assert ok.status_code == 200 and ok.json()["status"] == "pending"


# ---------- evals: single checker token ----------

def test_suite_checker_token_comes_from_practice_server():
    assert suite.CHECKER == {"X-Checker-Token": CHECKER_TOKEN}
    assert "practice-office-checker" not in inspect.getsource(suite)


def test_suite_imports_without_the_optional_server_extra():
    """fastapi lives in the optional [server] extra; the suite must import without it."""
    import os
    import subprocess
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    code = ("import sys; sys.modules['fastapi'] = None; import mirx.evals.suite as s; "
            "assert s.CHECKER == {'X-Checker-Token': 'practice-office-checker'}; "
            "print(len(s.tasks_for('tuning')))")
    proc = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


# ---------- evals: cost_table uses the constant and a relative import ----------

def test_cost_table_reads_the_skydive_rate_from_the_constant(tmp_path, monkeypatch):
    from mirx.evals import cost_table
    import mirx.results_doc as results_doc

    src = inspect.getsource(cost_table)
    assert "from ..results_doc import write_section" in src
    assert "from mirx.results_doc" not in src
    assert "* 4.60" not in src

    doc = tmp_path / "RESULTS.md"
    doc.write_text(
        "# Task suite: tuning (WP11 pass 1: planner, fresh skills)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 20 | 50% | 3000 | 10.0 | 100 | $0.01 |\n\n---\n\n"
        "# Task suite: tuning (WP11 pass 2: replay on)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 38 | 95% | 1000 | 5.0 | 10 | $0.005 |\n", encoding="utf-8")
    monkeypatch.setattr(cost_table, "RESULTS", doc)
    monkeypatch.setattr(cost_table, "SKYDIVE_PER_HOUR", {
        "A: $5.00/h (test)": 5.00, "B: $9.00/h (test)": 9.00})
    captured = {}
    monkeypatch.setattr(results_doc, "write_section", lambda path, title, text: captured.update(text=text))
    assert cost_table.main() == 0
    # without replay: wall per success = 10 / 0.5 = 20 s -> 20/3600 * 5.00 = 0.0278
    assert "$0.0278" in captured["text"]
    assert "A: $5.00/h (test)" in captured["text"]


# ---------- evals: skip foreign desktop tasks ----------

def _stub_result(task):
    return {
        "id": task.id, "set": task.set, "agent": task.agent, "intent": task.intent, "tags": task.tags,
        "expect": task.expect, "passed": True, "success": True, "source": "stub", "blocked": None,
        "executed": [], "approvals": [], "model_calls": 0, "tokens": 0, "cost_usd": 0.0,
        "wall_s": 0.01, "served_models": [], "note": "", "replay_fallback": False,
    }


def _patch_runner(monkeypatch):
    class FakeOffice:
        def __init__(self, port=8790):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

    monkeypatch.setattr(suite, "OfficeServer", FakeOffice)
    monkeypatch.setattr(suite, "run_task_live",
                        lambda task, router, office, ledger_path, skills_path, **k: _stub_result(task))


def test_foreign_desktop_tasks_are_only_skipped_when_asked(tmp_path, monkeypatch):
    _patch_runner(monkeypatch)
    monkeypatch.setattr(sys, "platform", "linux")
    ledger, skills = tmp_path / "l.jsonl", tmp_path / "s.json"
    default = suite.run_suite("tuning", ledger_path=ledger, skills_path=skills)
    assert default["n"] == len(suite.tasks_for("tuning"))
    assert any(r["agent"] == "windows" for r in default["results"])
    skipped = suite.run_suite("tuning", ledger_path=ledger, skills_path=skills, skip_foreign_desktop=True)
    assert skipped["n"] == default["n"] - sum(1 for t in suite.tasks_for("tuning") if t.agent == "windows")
    assert not any(r["agent"] == "windows" for r in skipped["results"])
    # browser tasks are never considered foreign
    assert not suite._foreign_desktop(suite.tasks_for("tuning")[0])
    # on Windows nothing is foreign
    monkeypatch.setattr(sys, "platform", "win32")
    assert not any(suite._foreign_desktop(t) for t in suite.tasks_for("tuning"))


def test_skip_foreign_desktop_flag_is_declared_and_documented():
    src = inspect.getsource(suite.main)
    assert src.count('"--skip-foreign-desktop"') == 1
    assert "--skip-foreign-desktop" in suite.__doc__


# ---------- evals: router_models_note and OfficeServer live start ----------

def test_write_results_records_router_models_note_when_given(tmp_path, monkeypatch):
    summary = {
        "set": "tuning", "n": 1, "passed": 1, "success_rate": 1.0,
        "tokens_per_task": 10.0, "median_wall_s": 1.0, "model_calls": 1,
        "served_models": ["m"], "replay_tasks": 0, "replay_fallbacks": 0,
        "unpriced_tasks": 0, "cost_total_usd": 0.001, "cost_per_successful_task_usd": 0.001,
        "results": [{"id": "t01", "passed": True, "agent": "browser", "source": "planner",
                     "model_calls": 1, "tokens": 10, "wall_s": 1.0, "served_models": ["m"], "note": ""}],
    }
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(suite, "ROOT", tmp_path)
    suite.write_results(summary)
    plain = (tmp_path / "docs" / "RESULTS.md").read_text(encoding="utf-8")
    assert "Router models note" not in plain
    suite.write_results(summary, extra_title="with note", router_models_note="auto served by m")
    text = (tmp_path / "docs" / "RESULTS.md").read_text(encoding="utf-8")
    assert "Router models note: auto served by m" in text
    assert "router_models_note" in inspect.signature(suite.write_results).parameters


def test_office_server_starts_in_a_thread_and_serves_state():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with suite.OfficeServer(port=port) as office:
        state = office.state()
        assert "mail" in state and "files" in state
        office.reset()
        assert office.state() == state


# ---------- scripts/first_run.py: documented exit status ----------

def _load_first_run(monkeypatch, *, key_set: bool):
    spec = importlib.util.spec_from_file_location("r5_first_run", ROOT / "scripts" / "first_run.py")
    fr = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fr)
    monkeypatch.setattr(fr, "prepare_env", lambda *a, **k: {
        "env_made": False, "token_made": False, "key_set": key_set})
    monkeypatch.setattr(fr, "installed", lambda: [("model calls", "llm", True, True)])
    monkeypatch.setattr(fr, "chromium_installed", lambda *a, **k: True)
    return fr


def test_first_run_documents_and_keeps_report_only_exit_zero(monkeypatch, capsys):
    fr = _load_first_run(monkeypatch, key_set=False)
    assert "exits 0" in fr.__doc__ and "--check" in fr.__doc__
    monkeypatch.setattr(sys, "argv", ["first_run.py"])
    assert fr.main() == 0
    assert "NOT READY YET" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["first_run.py", "--check"])
    assert fr.main() == 1
