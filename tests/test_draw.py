"""N12: draw a picture in Paint, fast. Refusal tests first; no real Paint needed here."""

import pytest

from mirx import grammar
from mirx.draw import DrawParser, DrawPlanner, DrawRefused
from mirx.executor import run_task
from mirx.ledger import Ledger
from mirx.policy import Policy

COLOURS = ["Black", "Red", "Yellow", "Green", "Blue"]


class FakeRouter:
    """Streams the scripted lines one by one, recording when each was produced."""

    def __init__(self, lines):
        self.lines = lines
        self.calls = 0

    def stream_lines(self, messages, **kw):
        self.calls += 1
        self.messages = messages
        for line in self.lines:
            yield line


def test_parser_accepts_only_the_three_allowed_commands():
    p = DrawParser(COLOURS)
    assert p.parse_line("drag 10,20 900,800") == "drag 10,20 900,800"
    assert p.parse_line('click "Red"') == 'click "Red"'
    assert p.parse_line("done") == "done"
    assert p.strokes == 1


@pytest.mark.parametrize("line", [
    "drag 0,0 1001,0",              # a point outside the 0..1000 canvas grid
    "drag -5,0 10,10",
    "drag 10,10",                   # not a full stroke
    'click "#1"',                   # element refs are not colours
    'click "Chartreuse"',           # a colour not on the toolbar
    'type #1 "hello"',              # not one of the three allowed commands
    'open "Notepad"',
    "goto \"https://example.com\"",
    "scroll down",
    "press ctrl+s",
    'done "with words"',
    "",
])
def test_parser_refuses_anything_else(line):
    with pytest.raises(DrawRefused):
        DrawParser(COLOURS).parse_line(line)


def test_parser_accepts_toolbar_colour_names_with_digits_or_percent():
    colours = COLOURS + ["Gray-50%", "Gray-25%", "Color 1"]
    p = DrawParser(colours)
    assert p.parse_line('click "Gray-50%"') == 'click "Gray-50%"'
    assert p.parse_line('click "Color 1"') == 'click "Color 1"'
    assert p.parse_line("click Gray-25%") == 'click "Gray-25%"'
    with pytest.raises(DrawRefused):
        DrawParser(colours).parse_line('click "Chartreuse"')


def test_parser_refuses_more_than_the_stroke_limit():
    p = DrawParser(COLOURS, max_strokes=3)
    for _ in range(3):
        p.parse_line("drag 0,0 10,10")
    with pytest.raises(DrawRefused):
        p.parse_line("drag 0,0 10,10")


def test_planner_streams_validated_lines_and_refusal_stops_the_picture():
    router = FakeRouter(['drag 0,0 1000,0', 'click "Blue"', 'drag 0,0 1000,1000', "done"])
    p = DrawPlanner(router, "fireworks", canvas_size=(800, 600), colours=COLOURS, task_id="t1")
    lines = list(p("draw \"fireworks\"", {}))
    assert lines == ['drag 0,0 1000,0', 'click "Blue"', 'drag 0,0 1000,1000', "done"]
    assert router.calls == 1
    assert "fireworks" in router.messages[1]["content"]

    bad = DrawPlanner(FakeRouter(['drag 0,0 500,500', 'type #1 "x"', 'drag 0,0 10,10']),
                      "fireworks", colours=COLOURS)
    lines = list(bad("draw \"fireworks\"", {}))
    assert lines[0] == "drag 0,0 500,500"
    assert lines[-1].startswith('done "cannot: refused a line')
    assert len(lines) == 2                 # the refused line and everything after it never run
    assert bad.refused


def test_planner_stops_within_a_stroke_when_stopped_or_taken_over():
    stop = {"now": False}
    p = DrawPlanner(FakeRouter([f"drag {i},0 {i},10" for i in range(50)]), "x", colours=COLOURS,
                    stop_check=lambda: stop["now"])
    p._last_stop_poll = -1.0
    it = iter(p("draw \"x\"", {}))
    assert next(it) == "drag 0,0 0,10"
    stop["now"] = True
    p._last_stop_poll = -1.0          # the 0.5 s poll window has passed
    assert next(it) == 'done "cannot: stopped"'
    assert list(it) == []


class DrawFakeAgent:
    """Records the draw commands in order; the executor's gate and loop are the real ones."""

    def __init__(self):
        self.cmds = []

    def observe(self):
        return {"app": "Paint", "elements": {}, "text": "canvas"}

    def act(self, cmd):
        self.cmds.append(cmd.raw)


def test_executor_carries_out_each_line_as_it_arrives(tmp_path):
    agent = DrawFakeAgent()
    p = DrawPlanner(FakeRouter(['drag 10,10 20,20', 'click "Red"', 'drag 20,20 30,30', "done"]),
                    "a line", colours=COLOURS, task_id="t1")
    out = run_task('draw "a line"', agent, p, Policy.load(), Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, task_id="t1", max_steps=50)
    assert out["success"] is True
    assert agent.cmds == ['drag 10,10 20,20', 'click "Red"', 'drag 20,20 30,30']
    assert p.lines_yielded == 4


def test_executor_executes_nothing_after_a_refused_line(tmp_path):
    agent = DrawFakeAgent()
    p = DrawPlanner(FakeRouter(['drag 10,10 20,20', 'delete #1', 'drag 0,0 50,50']),
                    "a line", colours=COLOURS, task_id="t2")
    out = run_task('draw "a line"', agent, p, Policy.load(), Ledger(tmp_path / "l.jsonl"),
                   dry_run=False, task_id="t2", max_steps=50)
    assert out["success"] is False and "refused a line" in (out.get("blocked") or "")
    assert agent.cmds == ['drag 10,10 20,20']


def test_draw_request_in_instant_grammar():
    assert grammar.draw_request('draw "fireworks over a city skyline"') == "fireworks over a city skyline"
    assert grammar.draw_request('Draw "a sailboat at sunset".') == "a sailboat at sunset"
    assert grammar.draw_request("scroll down") is None
    assert grammar.draw_request("draw") is None


def test_agent_refuses_draw_points_outside_the_canvas_and_foreign_windows():
    from mirx.agents.windows import WindowsAgent
    a = WindowsAgent(allowed_apps=("paint",))
    a.draw_canvas = (100, 200, 400, 300)          # left, top, w, h
    x0, y0 = a._draw_point("0,0")          # inset a little from the edge (the resize handles sit there)
    x1, y1 = a._draw_point("1000,1000")
    assert 100 < x0 < 130 and 200 < y0 < 230
    assert 470 < x1 < 499 and 470 < y1 < 499
    with pytest.raises(RuntimeError):
        a._draw_point("1001,500")
    with pytest.raises(RuntimeError):
        a._draw_point("Red")
    # a window this agent did not launch is refused for drawing
    from mirx.commands import parse
    a._draw_hwnd = 12345
    with pytest.raises(RuntimeError, match="refused"):
        a._draw_act(parse("drag 0,0 10,10"))
    # an owned window that is not Paint is refused too
    a.owned[12345] = "notepad"
    with pytest.raises(RuntimeError, match="refused"):
        a._draw_act(parse('click "Red"'))
    # draw_setup refuses when the front window is not an owned Paint window
    import mirx.agents.windows as W
    orig = W._user32
    class FakeUser32:
        @staticmethod
        def GetForegroundWindow():
            return 999
    try:
        W._user32 = FakeUser32
        assert a.draw_setup() is None
    finally:
        W._user32 = orig

def test_a_plan_with_no_strokes_is_not_a_finished_picture():
    for lines in (["done"], []):
        p = DrawPlanner(FakeRouter(lines), "a line", colours=COLOURS)
        out = list(p('draw "a line"', {}))
        assert out == ['done "cannot: the plan had no strokes"'] and p.refused
