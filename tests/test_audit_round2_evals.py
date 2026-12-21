"""Round-2 audit tests for src/mirx/evals: extra_tasks registration in every import order."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_extra_tasks_are_registered_when_extra_tasks_is_imported_first():
    code = (
        "from mirx.evals import extra_tasks\n"
        "from mirx.evals import suite\n"
        "ids = [x.id for x in suite.TASKS]\n"
        "assert all(ids.count(t.id) == 1 for t in extra_tasks.EXTRA_TASKS), "
        "[(t.id, ids.count(t.id)) for t in extra_tasks.EXTRA_TASKS]\n"
        "assert len(ids) == len(set(ids)), 'duplicate task ids'\n"
        "print('ok')\n"
    )
    proc = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert proc.stdout.strip() == "ok"


def test_extra_tasks_are_registered_once_in_normal_import_order():
    from mirx.evals import extra_tasks, suite
    ids = [t.id for t in suite.TASKS]
    assert len(ids) == len(set(ids)), "duplicate task ids in suite.TASKS"
    for t in extra_tasks.EXTRA_TASKS:
        assert ids.count(t.id) == 1, t.id


def test_suite_cli_list_has_extra_tasks_once_and_no_warning():
    proc = subprocess.run([sys.executable, "-m", "mirx.evals.suite", "--list"], cwd=ROOT,
                          capture_output=True, text=True)
    assert proc.returncode == 0, proc.stderr
    assert "warning" not in proc.stderr.lower(), proc.stderr
    ids = [line.split("\t", 1)[0] for line in proc.stdout.splitlines() if line.strip()]
    assert len(ids) == len(set(ids)), "duplicate task ids from --list"
    assert ids.count("t36") == 1 and ids.count("t42") == 1 and ids.count("t53") == 1
