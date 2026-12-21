"""Regression tests for the four clear bugs fixed after the code review of src/mirx/dota."""

from __future__ import annotations

import queue

from mirx.dota import gsi_sim
from mirx.dota.blackbox import BlackBox, verify
from mirx.dota.live import LiveMatch
from mirx.dota.memory import GameMemory


def test_new_match_resets_the_item_coach_clock_and_tip(tmp_path):
    lm = LiveMatch(root=tmp_path)
    p1 = gsi_sim.post(900, 1000, 10)
    p1["map"]["matchid"] = "m1"
    lm.on_post(p1)
    assert lm._last_coach_at == 900
    lm.item_tip = {"clock": 900, "text": "stale"}
    p2 = gsi_sim.post(0, 600, 1)
    p2["map"]["matchid"] = "m2"
    lm.on_post(p2)
    assert lm.match_id == "m2"
    assert lm._last_coach_at < 20
    assert lm.item_tip is None


def test_review_finishing_after_a_new_match_writes_nothing_into_it(tmp_path):
    lm = LiveMatch(root=tmp_path)
    for clock in range(0, 96):
        alive = clock != 90
        p = gsi_sim.post(clock, 600, 3, alive=alive, deaths=0 if clock < 90 else 1)
        p["map"]["matchid"] = "m1"
        lm.on_post(p)
    assert lm.pending == [90]
    old_dir = lm.match_dir

    def reviewer(window, facts):
        # the model is slow: a new match starts before the answer comes back
        p = gsi_sim.post(0, 600, 1)
        p["map"]["matchid"] = "m2"
        lm.on_post(p)
        return {"accepted": True, "review": {"what_happened": "x", "moment": "1:30",
                                             "other_choices": ["a"], "habit": "b"},
                "bad": [], "ms": 5, "served": "m", "attempts": 1}

    lm.reviewer = reviewer
    lm._do_review([90])
    assert lm.match_id == "m2"
    assert lm.deaths == []
    assert lm.pending == []
    assert not (lm.match_dir / "deaths" / "1.json").exists()
    assert not (old_dir / "deaths" / "1.json").exists()


def test_blackbox_queue_full_drop_keeps_the_hash_chain_valid(tmp_path):
    box = BlackBox(tmp_path / "bb", "run-1")
    original = box._q.put_nowait

    def full(item):
        raise queue.Full

    box._q.put_nowait = full
    box.line("act", what="dropped")
    assert box.seq == 0 and box.prev == ""
    box._q.put_nowait = original
    box.line("act", what="kept")
    box.close()
    ok, lines, why = verify(tmp_path / "bb")
    assert (ok, lines) == (True, 1), why


def test_memory_picks_up_a_real_match_id_after_match_unknown(tmp_path):
    mem = GameMemory(root=tmp_path)
    mem.on_state({"clock": -60, "players": []})
    assert mem.match_id == "match-unknown"
    mem.on_state({"clock": 60, "matchid": 123,
                  "players": [{"key": "me", "slot": 0, "hero": "npc_dota_hero_morphling",
                               "items": ["item_tango"], "kills": 0, "deaths": 0, "abilities": {}}]})
    assert mem.match_id == "123"
    assert mem.path == tmp_path / "123" / "events.jsonl"
    assert mem.path.exists()
    assert "item_gained" in mem.path.read_text(encoding="utf-8")
