"""The jobs that go from one program to another (src/mirx/bench/across.py): their words, their checks and what they may
see of the desktop, without a desktop."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mirx.bench import across as A  # noqa: E402
from mirx.bench.native import make_folder  # noqa: E402
from mirx.bench.tasks import Run  # noqa: E402
from mirx.bench.world import World  # noqa: E402


@pytest.fixture
def company():
    world = World()
    try:
        yield world, world.new("a1", 1)
    finally:
        world.close()


def test_nothing_done_is_never_right_and_the_words_name_what_is_there(company, tmp_path):
    world, s = company
    f = make_folder(tmp_path)
    for job, (opens, make) in A.JOBS.items():
        goal, ok = make(s, f)
        assert len(goal) > 20 and ok(world.state("a1"), Run(say="Done.", state="done")), job
        assert all(o.partition(":")[0] in ("chrome", "notepad", "explorer") for o in opens), job


def test_the_note_counts_only_with_its_old_lines_untouched(company, tmp_path):
    world, s = company
    f = make_folder(tmp_path)
    goal, ok = A.tracking(s, f)
    n = next(int(w) for w in goal.split() if w.isdigit())
    track = next(o["tracking"] for o in s["admin"]["orders"] if o["id"] == n)
    note, was = f / "notes.txt", (f / "notes.txt").read_text(encoding="utf-8")
    note.write_text(was + f"Order {n}: {track}\n", encoding="utf-8")
    assert ok(world.state("a1"), Run()) == ""
    note.write_text(f"Order {n}: {track}\n", encoding="utf-8")
    assert "changed" in ok(world.state("a1"), Run())


def test_a_table_of_six_invoices_needs_every_one_with_its_sender_and_total(company, tmp_path):
    world, s = company
    f = make_folder(tmp_path)
    _goal, ok = A.six_invoices(s, f)
    assert len(list(f.glob("invoice *.txt"))) == 6 and all(n in (f / f"invoice {n}.txt").read_text(encoding="utf-8") for n, *_ in A.SIX)
    live = world.companies["a1"] if hasattr(world, "companies") else None
    e = world.state("a1") if live is None else live
    cells = {"A1": "Number", "B1": "From", "C1": "Total"}
    for i, (n, v, t, _x) in enumerate(A.SIX, 2):
        cells.update({f"A{i}": n, f"B{i}": v, f"C{i}": "$" + t})
    e["sheets"]["files"]["s9"] = {"name": "Invoices", "cells": cells}
    assert ok(e, Run()) == ""
    cells["C3"] = "$1,280.40"
    assert "2117" in ok(e, Run())


def test_the_check_sees_only_windows_that_came_after_it_started():
    class Desk:
        there = [{"hwnd": 1, "exe": "C:\\x\\chrome.exe", "title": "Mail - the person's own"}, {"hwnd": 2, "exe": "slack.exe", "title": "Slack"}]

        def windows(self): return list(self.there)
        def app_windows(self): return list(self.there)
        def foreground(self): return 1
    desk = Desk()
    own = A.OwnOnly(desk)
    desk.there = desk.there + [{"hwnd": 3, "exe": "chrome.exe", "title": "Start page"}, {"hwnd": 4, "exe": "teams.exe", "title": "A call"}]
    assert [w["hwnd"] for w in own.app_windows()] == [3] and [w["hwnd"] for w in own.windows()] == [3, 4]
    assert own.mine(desk.there[2]) and not own.mine(desk.there[0]) and not own.mine(desk.there[3]) and not own.mine(None)
    assert own.foreground() == 1                                       # everything else goes to the real one
    with pytest.raises(RuntimeError):
        own.launch("notepad")                                          # and nothing is started by it
