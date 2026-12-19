"""Offline tests for Dota game memory (part H1): both GSI shapes, events on disk, queries, review join."""

from __future__ import annotations

import json
import pathlib
import sys

from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

from mirx.dota import gsi, gsi_sim, memory, review, validator  # noqa: E402


def memory_from_single(tmp_path):
    mem = memory.GameMemory(root=tmp_path)
    store = gsi.StateStore(memory=mem)
    for p in gsi_sim.synthetic_match():
        store.update(p)
    return mem, store


def memory_from_spectator(tmp_path):
    mem = memory.GameMemory(root=tmp_path)
    store = gsi.StateStore(memory=mem)
    for p in gsi_sim.synthetic_spectator_match():
        store.update(p)
    return mem, store


def test_receiver_accepts_both_shapes_and_never_raises_on_missing_fields(tmp_path):
    mem = memory.GameMemory(root=tmp_path)
    store = gsi.StateStore(memory=mem)
    app = gsi.create_app("tok", store)
    c = TestClient(app)
    # single player shape
    r = c.post("/gsi?token=tok", json=gsi_sim.synthetic_match()[3])
    assert r.status_code == 200
    st = c.get("/state?token=tok").json()["state"]
    assert st["shape"] == "player" and len(st["players"]) == 1 and st["players"][0]["key"] == "me"
    assert st["players"][0]["hero"] == gsi_sim.HERO and st["deaths"] == 1
    # spectator shape
    r = c.post("/gsi?token=tok", json=gsi_sim.synthetic_spectator_match()[2])
    assert r.status_code == 200
    st = c.get("/state?token=tok").json()["state"]
    assert st["shape"] == "spectator" and len(st["players"]) == 10
    assert {p["slot"] for p in st["players"]} == set(gsi_sim.SLOTS)
    # malformed / sparse posts never raise
    for bad in ({}, {"map": {}}, {"allplayers": {}}, {"allplayers": {"0": {}}},
                {"allplayers": {"0": {"items": None, "abilities": "x"}}},
                {"player": {}, "hero": None, "items": [None, "item_blink"]}):
        assert c.post("/gsi?token=tok", json=bad).status_code == 200
    assert mem.on_state(None) == []
    weird = mem.on_state({"players": [None, 5, {"key": "me", "items": "bad"}]})
    assert not any(e.get("item") in ("b", "a", "d") for e in weird)


def test_single_player_memory_writes_events_to_disk(tmp_path):
    mem, store = memory_from_single(tmp_path)
    assert mem.match_id == "sim-1"
    path = tmp_path / "sim-1" / "events.jsonl"
    assert path.is_file()
    events = memory.load_events(path)
    assert events and events == mem.events
    types = {e["type"] for e in events}
    assert {"item_gained", "death", "kill", "gold_xp"} <= types
    gained = [(e["clock"], e["item"]) for e in events if e["type"] == "item_gained"]
    assert (30, "item_branches") in gained and (180, "item_blink") in gained
    death = next(e for e in events if e["type"] == "death")
    assert death["clock"] == 90 and death["player"] == "me" and death["where"] == "unknown"
    kill = next(e for e in events if e["type"] == "kill")
    assert kill["clock"] == 240 and kill["kills"] == 1
    minutes = [e["minute"] for e in events if e["type"] == "gold_xp"]
    assert minutes == sorted(minutes) and set(minutes) == {0, 1, 2, 3, 4}
    # every line on disk is valid JSON
    lines = path.read_text(encoding="utf-8").splitlines()
    assert all(json.loads(line) for line in lines)


def test_spectator_memory_records_all_ten_players_and_positions(tmp_path):
    mem, store = memory_from_spectator(tmp_path)
    events = memory.load_events(tmp_path / "sim-1" / "events.jsonl")
    types = {e["type"] for e in events}
    assert {"item_gained", "death", "kill", "gold_xp", "ability_level", "buyback"} <= types
    players = {e["player"] for e in events}
    assert len(players) == 10                                  # all ten players recorded
    death = next(e for e in events if e["type"] == "death" and e["player"] == "0")
    assert death["clock"] == 90 and death["where"] == {"x": 1000, "y": 500}
    buyback = next(e for e in events if e["type"] == "buyback")
    assert buyback["clock"] == 180 and buyback["player"] == "0"
    assert any(e["type"] == "ability_level" and e["player"] == "0" for e in events)


def test_item_lost_and_ability_level_changes(tmp_path):
    mem = memory.GameMemory(root=tmp_path, match_id="m1")
    base = gsi_sim.post(60, 1000, 3, item_count=3)
    mem.on_state(gsi.extract(base))
    later = gsi_sim.post(90, 1100, 3, item_count=2)             # magic_stick lost
    later["abilities"]["ability0"]["level"] = 2                 # ability levelled up
    mem.on_state(gsi.extract(later))
    events = memory.load_events(tmp_path / "m1" / "events.jsonl")
    assert any(e["type"] == "item_lost" and e["item"] == "item_magic_stick" for e in events)
    assert any(e["type"] == "ability_level" and e["level"] == 2 and e["ability"] == "void_spirit_dissimilate"
               for e in events)


def test_answers_from_memory_are_validator_checked(tmp_path):
    mem, store = memory_from_single(tmp_path)
    events = memory.load_events(tmp_path / "sim-1" / "events.jsonl")
    inv = memory.answer_question("what did I have at minute 3", events)
    assert inv["ok"], inv
    assert "Blink Dagger" in inv["text"] and "Boots of Speed" in inv["text"]
    assert inv["facts"]["minute"] == 3 and inv["facts"]["clock"] == 180
    inv1 = memory.answer_question("what did I have at minute 1", events)
    assert inv1["ok"] and "Blink Dagger" not in inv1["text"] and "Magic Stick" in inv1["text"]
    inv0 = memory.answer_inventory(events, 0)
    assert inv0["ok"] and "Tango" in inv0["text"]
    got = memory.answer_question("when did I get Blink Dagger", events)
    assert got["ok"] and got["text"] == "You got Blink Dagger at 3:00."
    assert got["facts"]["clock"] == 180
    got_raw = memory.answer_question("when did I get item_blink", events)
    assert got_raw["ok"] and "3:00" in got_raw["text"]
    missing = memory.answer_question("when did I get Refresher Orb", events)
    assert missing["ok"] and "did not get" in missing["text"]
    deaths = memory.answer_question("when and where did I die", events)
    assert deaths["ok"] and deaths["facts"]["count"] == 1 and "1:30" in deaths["text"]
    # a model answer with an invented item is rejected by the same validator
    strings, numbers = validator.allowed_from(inv["facts"])
    ok, bad = validator.validate_text("At minute 3 you had Blink Dagger and Refresher Orb.", strings, numbers)
    assert not ok and "Refresher" in bad or "Refresher" in " ".join(bad)
    assert memory.answer_question("what is the weather", events)["ok"] is False


def test_spectator_death_answer_includes_position(tmp_path):
    mem, store = memory_from_spectator(tmp_path)
    events = memory.load_events(tmp_path / "sim-1" / "events.jsonl")
    ans = memory.answer_deaths(events, player="0")
    assert ans["ok"], ans
    assert ans["facts"]["count"] == 1 and "1:30" in ans["text"]
    assert "(1000, 500)" in ans["text"]


def test_review_joins_public_match_data_with_memory_timeline(tmp_path):
    sample = json.loads((ROOT / "samples" / "match_9149377385.json").read_text(encoding="utf-8"))
    heroes, items = review.load_names()
    mem, store = memory_from_single(tmp_path)
    events = memory.load_events(tmp_path / "sim-1" / "events.jsonl")
    plain = review.build_timeline(sample, heroes, items)
    joined = review.build_timeline(sample, heroes, items, memory_events=events)
    assert "memory_events" not in plain
    assert joined["memory_events"] == len(events) and joined["memory_source"] == "memory:events.jsonl"
    mem_rows = [r for r in joined["timeline"] if r["field"] == "memory:events.jsonl"]
    assert mem_rows and any("Blink Dagger" in r["text"] for r in mem_rows)
    assert any(r["type"] == "death" and "died" in r["text"] for r in mem_rows)
    times = [r["time"] for r in joined["timeline"] if isinstance(r.get("time"), (int, float))]
    assert times == sorted(times)
    md = review.render_markdown("ok", joined, True, [], "fake")
    assert "game-memory events" in md and "memory:events.jsonl" in md


def test_coach_page_status_reports_memory_events(tmp_path):
    import coach_page
    from mirx.dota import bridge
    from mirx.ledger import Ledger

    class FakeRouter:
        def call(self, *a, **k):
            raise AssertionError("no model call expected")
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    mem = memory.GameMemory(root=tmp_path / "runs_dota")
    store = gsi.StateStore(memory=mem)
    router = FakeRouter()
    strat = bridge.Strategist(router, led, min_interval_s=10.0)
    svc = coach_page.CoachService(router, led, store, strat, min_interval_s=0.0, every_n_posts=1)
    app = coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat)
    c = TestClient(app)
    c.post("/gsi?token=gsi-tok", json=gsi_sim.synthetic_match()[0])
    c.post("/gsi?token=gsi-tok", json=gsi_sim.synthetic_spectator_match()[1])
    c.post("/gsi?token=gsi-tok", json=gsi_sim.synthetic_match()[2])
    st = c.get("/status").json()
    assert st["memory"]["match_id"] == "sim-1" and st["memory"]["events"] > 0
    assert "item_gained" in st["memory"]["types"]
    assert (tmp_path / "runs_dota" / "sim-1" / "events.jsonl").is_file()
