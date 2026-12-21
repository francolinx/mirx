"""Offline tests for the clear bugs fixed after the scripts/linux code review (no game, no network)."""

from __future__ import annotations

import json
import pathlib
import sys
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import coach_page  # noqa: E402
import death_cards_build  # noqa: E402
import death_review  # noqa: E402

from mirx.ledger import Ledger  # noqa: E402


# ---------------------------------------------------------------------------------------------
# 1. coach_page.CoachService.poll_forever keeps the served model past the 12-row calls cap
# ---------------------------------------------------------------------------------------------

class FakeStore:
    def __init__(self):
        self.history = []
        self._state = {"ts": 1, "clock": 600, "hero": "npc_dota_hero_morphling"}

    def current(self):
        return self._state

    def age(self):
        return 0.0


class RecordingCoach:
    """Stands in for coach.LiveCoach: records one strategy ledger row and returns a tip."""

    def __init__(self, ledger):
        self.ledger = ledger

    def on_state(self, _state):
        self.ledger.record(task_id="dota-live", kind="strategy", command="coach tip",
                           requested_model="auto", served_model="after-cap-model",
                           prompt_tokens=10, completion_tokens=5, latency_ms=7, cost_usd=0.002)
        return "ward the river"


def test_poll_forever_keeps_served_model_after_calls_cap(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    svc = coach_page.CoachService(router=None, ledger=led, store=FakeStore(), strategist=None)
    # fill the 12-row ring so the next row trims the list back to the same length
    for i in range(12):
        svc._on_row({"kind": "strategy", "command": "old", "served_model": f"old-{i}",
                     "prompt_tokens": 1, "completion_tokens": 1, "cost_usd": 0.0, "latency_ms": 1})
    assert len(svc.calls) == 12
    svc.coach = RecordingCoach(led)

    stop = threading.Event()
    th = threading.Thread(target=svc.poll_forever, args=(stop,), daemon=True)
    th.start()
    deadline = time.time() + 5
    while svc.latest_tip is None and time.time() < deadline:
        time.sleep(0.05)
    stop.set()
    th.join(timeout=3)

    assert len(svc.calls) == 12
    tip = svc.latest_tip
    assert tip is not None and tip["text"] == "ward the river"
    assert tip["served_model"] == "after-cap-model"
    assert tip["tokens"] == 15
    assert tip["cost_usd"] == 0.002
    assert tip["latency_ms"] == 7


# ---------------------------------------------------------------------------------------------
# 2. death_cards_build: list input, committed timeline header, clean-row rate, empty timelines
# ---------------------------------------------------------------------------------------------

def test_cards_from_json_accepts_a_list_and_a_dict():
    cards = [{"title": "Death 1", "what_happened": "x"}]
    assert death_cards_build.cards_from_json(cards) == cards
    assert death_cards_build.cards_from_json({"cards": cards}) == cards
    assert death_cards_build.cards_from_json({"cards": []}) == []


def test_parse_timeline_reads_the_committed_wrapper_header(tmp_path):
    p = tmp_path / "death_01.txt"
    p.write_text("\n".join([
        "death 1 of 10 (file death_03_9146476397_431.txt)",
        "death 3 game 9146476397 stat-clock 431 s (combat-log row 461 s, lag +30 s)",
        "-60s hp 106/240 mana 272 str 0.6 agi 62.4",
        "-55s hp 115/240 mana 278 str 0.6 agi 62.4",
        "damage in 60 s by source: sniper 541, creep_goodguys_ranged 36",
        "casts: [(-51.0, 'waveform'), (-48.5, 'morph_str')]",
    ]), encoding="utf-8")
    game, z, clean, srcs, casts = death_cards_build.parse_timeline(p)
    assert game == "9146476397" and z == 431
    assert len(clean) == 2 and srcs["Sniper"] == 541
    assert casts[0] == (-51.0, "waveform")


def test_parse_timeline_without_a_header_raises(tmp_path):
    p = tmp_path / "death_99.txt"
    p.write_text("nothing useful here\n", encoding="utf-8")
    try:
        death_cards_build.parse_timeline(p)
    except ValueError:
        return
    raise AssertionError("parse_timeline should raise ValueError when no header line is present")


def test_shift_rate_ignores_dropped_outlier_rows(tmp_path):
    p = tmp_path / "death_02.txt"
    p.write_text("\n".join([
        "death 1 game 123 stat-clock 60 s",
        "-10s hp 100/300 mana 200 str 5.0 agi 40.0",
        "-5s hp 140/300 mana 200 str 10.0 agi 35.0",
        "0s hp 140/900 mana 200 str 110.0 agi 0.0",      # max hp jumps 300 -> 900: outlier
    ]), encoding="utf-8")
    _game, _z, clean, _srcs, _casts = death_cards_build.parse_timeline(p)
    assert len(clean) == 2
    assert death_cards_build.shift_rate(clean) == 1.0   # 5 str points in 5 s, not 20 from the outlier


def test_main_returns_early_when_there_are_no_timelines(tmp_path, monkeypatch):
    monkeypatch.setattr(death_cards_build, "ROOT", tmp_path)
    assert death_cards_build.main() == 1


# ---------------------------------------------------------------------------------------------
# 3. death_review: a dump with no horn row prints and returns 1 instead of raising
# ---------------------------------------------------------------------------------------------

def test_death_review_without_horn_returns_1(tmp_path, monkeypatch, capsys):
    replays = tmp_path / "runs" / "dota" / "replays"
    replays.mkdir(parents=True)
    (replays / "123.dump.jsonl").write_text(
        json.dumps({"k": "combatlog", "ts": 10.0, "type": "DOTA_COMBATLOG_DAMAGE", "target": "npc_dota_hero_morphling"}) + "\n",
        encoding="utf-8")
    monkeypatch.setattr(death_review, "ROOT", tmp_path)
    monkeypatch.setattr(sys, "argv", ["death_review.py", "123"])
    assert death_review.main() == 1
    assert "no horn" in capsys.readouterr().out
    assert not (tmp_path / "docs").exists()
