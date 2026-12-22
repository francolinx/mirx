"""Dates and sums worked out in code (src/mirx/reckon.py), and how the loop uses them."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import test_general as TG  # noqa: E402
import test_go_task as T  # noqa: E402

from mirx import go_task as G  # noqa: E402
from mirx import reckon as R  # noqa: E402


@pytest.mark.parametrize("what, result", [
    ("2026-12-21 + 30 days", "2027-01-20"), ("Dec 21, 2026 + 10 business days", "Jan 4, 2027"), ("December 5, 2026 + 1 month", "January 5, 2027"),
    ("1/31/2027 + 1 month", "2/28/2027"), ("01/05/2027 - 6 days", "12/30/2026"), ("21 Dec 2026 + 2 weeks", "4 Jan 2027"), ("2026-12-01 to 2026-12-21", "20 days"),
    ("2026-12-19 + 1 business day", "2026-12-21"), ("(12 * 27.35) * 1.07", "351.17"), ("$1,234.50 * 7%", "86.42"), ("1.005 * 1", "1.01"), ("100 / 4", "25"), ("-3 + 1", "-2")])
def test_what_is_worked_out(what, result):
    assert R.work_out(what) == result


@pytest.mark.parametrize("what", ["__import__('os')", "2 ** 9", "A1 + B2", "Dec 45, 2026 + 1 day", "1 / 0", "", "2026-12-21 + soon", "[1, 2]", "9" * 500])
def test_nothing_else_is_worked_out(what):
    with pytest.raises(ValueError):
        R.work_out(what)


def test_only_what_stands_in_double_braces_is_touched():
    assert R.filled_in("Due {{2026-12-21 + 30 days}}, total ${{2 * 833.96}}") == ("Due 2027-01-20, total $1667.92", "")
    assert R.filled_in("=SUM(A1:A3) {x}") == ("=SUM(A1:A3) {x}", "") and R.filled_in("{{next week}}") == ("{{next week}}", "next week")


def test_the_loop_types_the_result_and_asks_again_when_there_is_none():
    form = TG.Form()
    model = TG.say({"steps": [{"do": "type", "id": 1, "text": "{{the day after}}"}]},
                   {"steps": [{"do": "type", "id": 1, "text": "{{2026-12-21 + 30 days}}"}, {"do": "type", "id": 2, "text": "Dayton"}, {"do": "click", "id": 4}], "note": "total {{2 * 5}}"},
                   {"do": "done", "say": "Due {{2026-12-21 + 30 days}}."})
    res = G.run("fill it in", form, model, **T.KW)
    assert res["state"] == "done" and res["say"] == "Due 2027-01-20."
    assert form.log == ["type 2027-01-20 into Name", "type Dayton into Town", "click Save"]                  # nothing was typed for the first
    assert "cannot be worked out" in model.seen[1][1] and "total 10" in model.seen[2][1]
