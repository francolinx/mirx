"""N13: story cards. Refusal tests first; no real Paint needed here."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from mirx import grammar
from mirx.story import (CardDeck, CardPlanner, FixedPlanner, SheetError, card_by_id, next_card, parse_sheet,
                        stamp_line, stroke_title, write_sheet)
from mirx.server.dispatcher import create_app

ROOT_SHEET = __import__("pathlib").Path(__file__).resolve().parents[1] / "src" / "mirx" / "config" / "story_cards.toml"
COLOURS = ["Black", "Red", "Blue"]


def sheet_toml(cards):
    return "".join(f'[[card]]\nid = "{c[0]}"\ntitle = "{c[1]}"\ndraw = "{c[2]}"\n' for c in cards)


class FakeRouter:
    def __init__(self, lines):
        self.lines = lines
        self.calls = 0

    def stream_lines(self, messages, **kw):
        self.calls += 1
        self.messages = messages
        for line in self.lines:
            yield line


# ---------- the cue sheet ----------

def test_draft_sheet_is_valid_and_marked_draft():
    text = ROOT_SHEET.read_text(encoding="utf-8")
    assert text.splitlines()[0].startswith("# DRAFT")
    cards = parse_sheet(text)
    assert 1 <= len(cards) <= 10
    for c in cards:
        assert 1 <= len(c["title"]) <= 12 and stroke_title(c) == c["title"].upper()


@pytest.mark.parametrize("cards,message", [
    ([("c1", "A", "")] * 11, "at most 10 cards"),
    ([("Bad Id", "A", "")], "bad card id"),
    ([("c1", "A", ""), ("c1", "B", "")], "duplicate card id"),
    ([("c1", "X" * 41, "")], "title must be"),
    ([("c1", "", "")], "title must be"),
    ([("c1", "A", "x" * 201)], "draw is one line"),
])
def test_sheet_rules_refuse_bad_sheets(cards, message):
    with pytest.raises(SheetError, match=message):
        parse_sheet(sheet_toml(cards))


def test_stroke_title_is_block_capitals_of_at_most_12():
    assert stroke_title({"id": "a", "title": "the fleet"}) == "THE FLEET"
    with pytest.raises(SheetError, match="block capitals"):
        stroke_title({"id": "a", "title": "THIRTEEN CHAR"})
    with pytest.raises(SheetError, match="letters, digits and spaces"):
        stroke_title({"id": "a", "title": "A+B"})


def test_next_card_walks_the_sheet_in_order():
    cards = [{"id": "a", "title": "A", "draw": ""}, {"id": "b", "title": "B", "draw": ""},
             {"id": "c", "title": "C", "draw": ""}]
    assert next_card(cards, None)["id"] == "a"
    assert next_card(cards, "a")["id"] == "b"
    assert next_card(cards, "c") is None                 # the end of the sheet
    assert next_card(cards, "gone")["id"] == "a"         # unknown last -> start again
    assert card_by_id(cards, "b")["id"] == "b" and card_by_id(cards, "zz") is None


def test_grammar_story_requests():
    assert grammar.story_request("next card") == ("next", None)
    assert grammar.story_request("Next card.") == ("next", None)
    assert grammar.story_request("card intro") == ("card", "intro")
    assert grammar.story_request("clear card") == ("clear", None)
    assert grammar.story_request("keep card intro") == ("keep", "intro")
    assert grammar.story_request("card Bad Id") is None
    assert grammar.story_request("draw a cat") is None


# ---------- the card planner ----------

def test_card_planner_streams_one_plan_with_at_most_60_strokes():
    lines = ['drag 100,100 900,100', 'click "Red"', 'drag 200,200 400,400', "done"]
    router = FakeRouter(lines)
    p = CardPlanner(router, {"id": "a", "title": "MIRX", "draw": "a box"}, canvas_size=(1000, 720),
                    colours=COLOURS, task_id="t1")
    out = list(p('card a', {}))
    assert out == lines and router.calls == 1
    assert "MIRX" in router.messages[0]["content"] and "a box" in router.messages[0]["content"]
    assert "60" in router.messages[0]["content"]


def test_card_planner_refuses_more_than_60_strokes_and_bad_lines():
    many = [f"drag {i},0 {i},10" for i in range(70)]
    p = CardPlanner(FakeRouter(many), {"id": "a", "title": "MIRX", "draw": ""}, colours=COLOURS)
    out = list(p('card a', {}))
    assert len(out) == 61 and out[-1].startswith('done "cannot: refused a line')
    bad = CardPlanner(FakeRouter(['drag 0,0 10,10', 'type #1 "hello"', "done"]),
                      {"id": "a", "title": "MIRX", "draw": ""}, colours=COLOURS)
    out = list(bad('card a', {}))
    assert out[0] == "drag 0,0 10,10" and len(out) == 2 and out[-1].startswith('done "cannot: refused a line')


def test_a_card_with_no_strokes_is_not_finished():
    for lines in (["done"], []):
        p = CardPlanner(FakeRouter(lines), {"id": "a", "title": "MIRX", "draw": ""}, colours=COLOURS)
        out = list(p('card a', {}))
        assert out == ['done "cannot: the plan had no strokes"']
        assert p.refused and p.parser.strokes == 0


def test_kept_card_replays_with_no_model_call():
    router = FakeRouter([])
    kept = ['drag 0,0 500,500', 'click "Red"', 'drag 10,10 20,20', "done"]
    p = CardPlanner(router, {"id": "a", "title": "MIRX", "draw": ""}, colours=COLOURS, replay_lines=kept)
    out = list(p('card a', {}))
    assert out == kept and router.calls == 0
    assert p.plan == ['drag 0,0 500,500', 'click "Red"', 'drag 10,10 20,20']


def test_card_stops_within_a_stroke_when_stopped_or_taken_over():
    stop = {"now": False}
    p = CardPlanner(FakeRouter([f"drag {i},0 {i},10" for i in range(40)]), {"id": "a", "title": "MIRX", "draw": ""},
                    colours=COLOURS, stop_check=lambda: stop["now"])
    p._last_stop_poll = -1.0
    it = iter(p('card a', {}))
    assert next(it) == "drag 0,0 0,10"
    stop["now"] = True
    p._last_stop_poll = -1.0
    assert next(it) == 'done "cannot: stopped"'


# ---------- the stamp and kept plans ----------

def test_stamp_line_carries_true_numbers_and_says_replay_when_replayed():
    assert stamp_line(True, 42, 3.14, "model-x") == "live, 42 strokes, 3.1 s, model-x"
    assert stamp_line(False, 42, 2.5, "model-x") == "replay, 42 strokes, 2.5 s"     # no model call on replay


def test_deck_keeps_the_last_plan_and_stamps_through_the_injected_window(tmp_path):
    spawned = []
    deck = CardDeck(tmp_path, sheet_path=ROOT_SHEET, spawn_stamp=lambda t, x, y, w: spawned.append((t, x, y, w)))
    deck.save_last_plan("mirx", ['drag 0,0 10,10', 'click "Red"'])
    assert deck.keep("nope") is False                    # nothing drawn for that card
    assert deck.keep("mirx") is True
    assert deck.kept_plan("mirx") == ['drag 0,0 10,10', 'click "Red"']
    deck.stamp("live, 2 strokes, 1.0 s, m", 500, 900, 420)
    assert spawned == [("live, 2 strokes, 1.0 s, m", 500, 900, 420)]
    deck.set_last("mirx")
    assert deck.last_id() == "mirx"
    assert deck.cards()[0]["id"] == "opening"


def test_write_sheet_marks_draft_on_the_first_line(tmp_path):
    path = tmp_path / "cards.toml"
    write_sheet(path, [{"id": "a", "title": "MIRX", "draw": "a box"}], draft=True)
    text = path.read_text(encoding="utf-8")
    assert text.splitlines()[0].startswith("# DRAFT")
    assert parse_sheet(text) == [{"id": "a", "title": "MIRX", "draw": "a box"}]


def test_fixed_planner_yields_its_lines_without_a_model():
    p = FixedPlanner(['done "card cleared"'])
    assert list(p("clear card", {})) == ['done "card cleared"'] and p.lines_yielded == 1


# ---------- dispatcher: the card list ----------

def test_dispatcher_serves_the_story_cards(tmp_path):
    app = create_app(db_path=tmp_path / "d.sqlite3", token="tok", runs_dir=tmp_path / "runs")
    c = TestClient(app)
    assert c.get("/api/story_cards").status_code == 401
    r = c.get("/api/story_cards", headers={"X-Fleet-Token": "tok"})
    assert r.status_code == 200
    body = r.json()
    assert len(body["cards"]) >= 1 and body["cards"][0]["title"] == "OPENING" and body["error"] is None
    state = c.get("/api/state", headers={"X-Fleet-Token": "tok"}).json()
    assert "story_cards" in state and len(state["story_cards"]["cards"]) >= 1


# ---------- one machine runs one task at a time (a card waits its turn) ----------

class SlowFakeAgent:
    """Records when each action starts and ends; no real desktop."""

    def __init__(self):
        self.log = []

    def observe(self):
        return {"app": "Notes", "elements": {"#1": "Text area: note"}, "text": ""}

    def act(self, cmd):
        t0 = time.time()
        time.sleep(0.25)
        self.log.append((cmd.raw, t0, time.time()))


def test_a_card_asked_for_while_another_task_runs_waits_its_turn(tmp_path):
    import os
    import socket
    import subprocess
    import sys
    import threading
    import uvicorn
    from mirx.agent_runner import DispatcherClient

    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    srv = uvicorn.Server(uvicorn.Config(create_app(db_path=tmp_path / "d.sqlite3", token="tok",
                                                   runs_dir=tmp_path / "runs"),
                                        host="127.0.0.1", port=port, log_level="error"))
    threading.Thread(target=srv.run, daemon=True).start()
    for _ in range(100):
        if srv.started:
            break
        time.sleep(0.05)
    try:
        client = DispatcherClient(f"http://127.0.0.1:{port}", "tok")
        agent = SlowFakeAgent()
        from mirx.agent_runner import Runner
        from mirx.router import Router
        from mirx.ledger import Ledger
        runner = Runner(client, "windows", "card-box", dry_run=False, runs_dir=tmp_path / "runs",
                        agent_factory=lambda: agent)
        runner.router = Router(Ledger(tmp_path / "runs" / "ledger.jsonl", machine="card-box"))
        runner.register()
        mid = runner.machine_id
        th = threading.Thread(target=runner.loop, kwargs={"once": False, "poll": 0.05, "idle_timeout": 5}, daemon=True)
        th.start()
        t1 = client._call("POST", "/api/tasks", {"machine": mid, "intent": "scroll down"})["id"]
        time.sleep(0.1)
        t2 = client._call("POST", "/api/tasks", {"machine": mid, "intent": "copy"})["id"]
        # the second task (e.g. a card) is still queued while the first one runs
        row = next(t for t in client._call("GET", "/api/tasks") if t["id"] == t2)
        assert row["status"] == "queued"
        end = time.time() + 10
        while time.time() < end:
            tasks = {t["id"]: t["status"] for t in client._call("GET", "/api/tasks")}
            if tasks.get(t1) == "done" and tasks.get(t2) == "done":
                break
            time.sleep(0.05)
        runner._stop = True
        th.join(timeout=5)
        assert tasks[t1] == "done" and tasks[t2] == "done"
        # the two actions never overlapped: the second began after the first ended
        assert len(agent.log) >= 2
        (a1, s1, e1), (a2, s2, e2) = agent.log[0], agent.log[1]
        assert s2 >= e1, "two tasks on one machine overlapped"
    finally:
        srv.should_exit = True
