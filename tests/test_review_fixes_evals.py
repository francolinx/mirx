"""Regression tests for two clear bugs found in the evals review (step 8).

1. On macOS each mac task was registered twice in mirx.evals.suite (tasks_mac extended suite.TASKS
   at import time and suite extended again with the same list).
2. run_task_live built LinuxAgent without the router, so live frames / the Dota lane were dead.
"""

from __future__ import annotations

import importlib
import sys
import urllib.request  # noqa: F401  (imported before sys.platform is faked to "darwin")

import pytest


def test_mac_tasks_are_registered_once_on_macos(monkeypatch):
    names = [n for n in sys.modules if n == "mirx.evals" or n.startswith("mirx.evals.")]
    saved = {n: sys.modules.pop(n) for n in names}
    monkeypatch.setattr(sys, "platform", "darwin")
    try:
        suite = importlib.import_module("mirx.evals.suite")
        ids = [t.id for t in suite.TASKS]
        assert ids.count("t54") == 1
        assert ids.count("h11") == 1
        held_mac = [t for t in suite.tasks_for("heldout") if t.agent == "mac"]
        assert len(held_mac) == 2
        assert len(held_mac) == len({t.id for t in held_mac})
    finally:
        for n in [n for n in sys.modules if n == "mirx.evals" or n.startswith("mirx.evals.")]:
            sys.modules.pop(n, None)
        sys.modules.update(saved)
        # keep the parent package's attributes consistent with the restored modules
        pkg = sys.modules.get("mirx.evals")
        if pkg is not None:
            for attr in ("suite", "tasks_mac", "tasks_linux", "extra_tasks", "cost_table"):
                mod = sys.modules.get(f"mirx.evals.{attr}")
                if mod is not None:
                    setattr(pkg, attr, mod)


def test_run_task_live_gives_linux_agent_the_router(monkeypatch, tmp_path):
    from mirx.agents import linux as linux_mod
    from mirx.evals import suite as suite_mod

    captured = {}

    class StubLinuxAgent:
        def __init__(self, *args, **kwargs):
            captured["args"] = args
            captured["kwargs"] = kwargs

        def close(self):
            pass

        def observe(self):
            return {}

    def stub_run_task(*args, **kwargs):
        return {"success": False, "blocked": None, "source": "stub", "executed": []}

    monkeypatch.setattr(linux_mod, "LinuxAgent", StubLinuxAgent)
    monkeypatch.setattr("mirx.executor.run_task", stub_run_task)
    monkeypatch.setattr("mirx.agent_runner.policy_from_text", lambda text: {"policy": text})

    class FakeRouter:
        ledger = None

    router = FakeRouter()
    task = suite_mod.Task("l99", "tuning", "linux", "do nothing", tags=["linux"])
    ledger_path = tmp_path / "ledger.jsonl"
    skills_path = tmp_path / "skills.json"

    suite_mod.run_task_live(task, router, None, ledger_path, skills_path)

    assert captured["kwargs"].get("router") is router


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))
