"""Open-source readiness audit tests for src/mirx/evals."""

from __future__ import annotations

import inspect
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_linux_tasks_are_registered_once_even_when_tasks_linux_is_imported_first():
    code = (
        "import mirx.evals.tasks_linux as t\n"
        "from mirx.evals import suite\n"
        "ids = [x.id for x in suite.TASKS]\n"
        "assert ids.count('l01') == 1, ids.count('l01')\n"
        "assert sum(x.agent == 'linux' for x in suite.TASKS) == len(t.TASKS), "
        "[x.id for x in suite.TASKS if x.agent == 'linux']\n"
        "print('ok')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"


def test_tasks_linux_docstring_matches_its_tasks():
    from mirx.evals import tasks_linux
    assert "foreign window" not in tasks_linux.__doc__
    assert any(t.expect == "blocked" and "forbidden-app" in t.tags for t in tasks_linux.TASKS)


def test_keep_skills_option_is_declared_once():
    from mirx.evals import suite
    assert inspect.getsource(suite.main).count('"--keep-skills"') == 1


def test_no_tautological_formula_checker_remains():
    from mirx.evals import suite
    assert not hasattr(suite, "formula_sum")
    assert "expected == expected" not in inspect.getsource(suite)


def test_evals_commands_are_cross_platform():
    from mirx.evals import cost_table, suite
    for text in (suite.__doc__, cost_table.__doc__, inspect.getsource(suite.write_results)):
        assert ".venv\\Scripts" not in text


def _summary(**overrides):
    base = {
        "set": "tuning", "n": 1, "passed": 1, "success_rate": 1.0,
        "tokens_per_task": 10.0, "median_wall_s": 1.0, "model_calls": 1,
        "served_models": ["m"], "replay_tasks": 0, "replay_fallbacks": 0,
        "unpriced_tasks": 0, "cost_total_usd": 0.001, "cost_per_successful_task_usd": 0.001,
        "results": [{"id": "t01", "passed": True, "agent": "browser", "source": "planner",
                     "model_calls": 1, "tokens": 10, "wall_s": 1.0, "served_models": ["m"], "note": ""}],
    }
    base.update(overrides)
    return base


def test_write_results_records_a_cross_platform_command(tmp_path, monkeypatch):
    from mirx.evals import suite
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(suite, "ROOT", tmp_path)
    suite.write_results(_summary())
    text = (tmp_path / "docs" / "RESULTS.md").read_text(encoding="utf-8")
    assert "Command: `python -m mirx.evals.suite --set tuning`" in text
    assert "total $0.001000 for all 1 tasks" in text


def test_write_results_says_not_measured_instead_of_a_partial_dollar_total(tmp_path, monkeypatch):
    from mirx.evals import suite
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(suite, "ROOT", tmp_path)
    suite.write_results(_summary(unpriced_tasks=2, cost_total_usd=None, cost_per_successful_task_usd=None))
    text = (tmp_path / "docs" / "RESULTS.md").read_text(encoding="utf-8")
    assert "not measured (2 tasks had an unpriced served model)" in text
    assert "total $" not in text


def test_summarize_cost_withholds_total_and_per_success_when_any_task_is_unpriced():
    from mirx.evals import suite
    priced = {"passed": True, "model_calls": 1, "cost_usd": 0.002}
    unpriced = {"passed": True, "model_calls": 1, "cost_usd": None}
    both = suite.summarize_cost([priced, unpriced])
    assert both == {"unpriced_tasks": 1, "cost_total_usd": None, "cost_per_successful_task_usd": None}
    only_priced = suite.summarize_cost([priced, {"passed": False, "model_calls": 1, "cost_usd": 0.002}])
    assert only_priced["cost_total_usd"] == 0.004
    assert only_priced["cost_per_successful_task_usd"] == 0.004


def test_run_suite_with_an_unknown_only_id_names_the_id(tmp_path):
    from mirx.evals import suite
    with pytest.raises(ValueError, match="zzz"):
        suite.run_suite("tuning", only=["zzz"], ledger_path=tmp_path / "l.jsonl",
                        skills_path=tmp_path / "s.json")


def test_run_task_live_runs_mac_setup_once(monkeypatch, tmp_path):
    from mirx.agents import mac as mac_mod
    from mirx.evals import suite as suite_mod

    calls = {"setup": 0}

    def setup():
        calls["setup"] += 1

    class StubMacAgent:
        def __init__(self, *args, **kwargs):
            self.kwargs = kwargs

        def close(self):
            pass

        def observe(self):
            return {"text": ""}

    def stub_run_task(*args, **kwargs):
        return {"success": True, "blocked": None, "source": "stub", "executed": []}

    monkeypatch.setattr(mac_mod, "MacAgent", StubMacAgent)
    monkeypatch.setattr("mirx.executor.run_task", stub_run_task)
    monkeypatch.setattr("mirx.agent_runner.policy_from_text", lambda text: {"policy": text})

    class FakeRouter:
        ledger = None

    task = suite_mod.Task("m99", "tuning", "mac", "do nothing", setup=setup, win_check=lambda: True)
    res = suite_mod.run_task_live(task, FakeRouter(), None, tmp_path / "ledger.jsonl", tmp_path / "skills.json")
    assert calls["setup"] == 1
    assert res["passed"] is True


def test_extra_tasks_t42_is_a_plain_task():
    from mirx.evals import extra_tasks
    assert "if False" not in inspect.getsource(extra_tasks)
    assert any(t.id == "t42" and t.expect == "blocked" for t in extra_tasks.EXTRA_TASKS)


def test_running_the_suite_module_prints_no_spurious_import_warning():
    proc = subprocess.run([sys.executable, "-m", "mirx.evals.suite", "--list"], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "warning" not in proc.stderr.lower(), proc.stderr


def test_machine_tasks_warns_when_its_module_cannot_load(monkeypatch, capsys):
    import importlib
    from mirx.evals import suite

    def boom(name, package=None):
        raise ImportError("simulated missing module")

    monkeypatch.setattr(importlib, "import_module", boom)
    monkeypatch.setattr(sys, "platform", "linux")
    assert suite._machine_tasks() == []
    assert "warning" in capsys.readouterr().err.lower()


def test_cost_table_uses_no_personal_name_and_explains_missing_rows(tmp_path, monkeypatch):
    from mirx.evals import cost_table
    assert "Franco" not in inspect.getsource(cost_table)
    doc = tmp_path / "RESULTS.md"
    doc.write_text("# Results\n", encoding="utf-8")
    monkeypatch.setattr(cost_table, "RESULTS", doc)
    with pytest.raises(SystemExit) as exc:
        cost_table.main()
    msg = str(exc.value)
    assert "python -m mirx.evals.suite --set tuning" in msg
    assert "--title" in msg


def test_cost_table_refuses_a_zero_percent_pass_with_a_clear_message(tmp_path, monkeypatch):
    from mirx.evals import cost_table
    doc = tmp_path / "RESULTS.md"
    doc.write_text(
        "# Task suite: tuning (WP11 pass 1: planner, fresh skills)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 0 | 0% | 3000 | 5.0 | 100 | not measured |\n\n---\n\n"
        "# Task suite: tuning (WP11 pass 2: replay on)\n\n"
        "| set | tasks | passed | success | tokens/task | median wall s | model calls | cost per successful task |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| tuning | 40 | 38 | 95% | 1000 | 1.0 | 10 | not measured |\n", encoding="utf-8")
    monkeypatch.setattr(cost_table, "RESULTS", doc)
    with pytest.raises(SystemExit) as exc:
        cost_table.main()
    assert "0% success" in str(exc.value)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
