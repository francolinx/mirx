"""P5 / S-P3 (built on the laptop for the Spark, simulator only): the match recorder. Runs on Windows too."""

from __future__ import annotations

import json

from mirx.dota.gsi_sim import morphling_mid_samples
from mirx.dota.recorder import append_sample, record_samples, sample_from_state


def test_one_line_a_second_with_every_section_and_the_team_table(tmp_path):
    samples = morphling_mid_samples()
    out = tmp_path / "samples.jsonl"
    stats = record_samples(samples[:60], out, wall_start=1000.0)
    lines = [json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    assert stats["lines"] == 60 and len(lines) == 60
    row = lines[30]
    assert row["game_clock_s"] == 30 and row["wall_clock_s"] == 1030.0
    for key in ("x", "y", "health", "max_health", "mana", "level", "gold", "gold_reliable",
                "gold_unreliable", "last_hits", "denies", "alive", "respawn_seconds", "buyback_cost",
                "abilities", "items", "team"):
        assert key in row, key
    assert len(row["team"]) == 10
    assert any(it["slot"] == "teleport0" and it["teleport"] for it in row["items"])   # the teleport slot is named (empty at 30 s)
    assert any(it["slot"] == "neutral0" and it["neutral"] for it in row["items"])
    assert any(a["name"] == "morphling_waveform" and "cooldown" in a and "can_cast" in a for a in row["abilities"])


def test_a_teleport_scroll_slot_is_marked_and_a_missing_field_never_raises(tmp_path):
    post = {"hero": {}, "player": {"gold": 500}, "items": {"slot6": {"name": "item_town_portal_scroll", "charges": 1}},
            "abilities": {}}
    row = sample_from_state(None, None, post, None)
    tp = next(it for it in row["items"] if it["slot"] == "slot6")
    assert tp["teleport"] is True and tp["charges"] == 1 and tp["name"] == "item_town_portal_scroll"
    # nothing in the post at all
    empty = sample_from_state(10, 20.0, None, None)
    assert empty["game_clock_s"] == 10 and empty["team"] == [] and empty["health"] is None
    append_sample(tmp_path / "x.jsonl", empty)
    assert json.loads((tmp_path / "x.jsonl").read_text(encoding="utf-8").splitlines()[0])["game_clock_s"] == 10


def test_the_game_shape_reads_max_mana_and_buyback_from_hero():
    post = {"hero": {"name": "npc_dota_hero_morphling", "health": 500, "max_health": 900, "mana": 210,
                     "max_mana": 400, "level": 6, "alive": True, "xpos": 100, "ypos": -200,
                     "respawn_seconds": 12, "buyback_cost": 350, "buyback_cooldown": 40},
            "player": {"player_slot": 5, "team_name": "dire", "gold": 777},
            "items": {}, "abilities": {}}
    row = sample_from_state(300, 1300.0, post, None)
    assert row["mana_max"] == 400 and row["buyback_cost"] == 350 and row["buyback_cooldown"] == 40
    assert row["respawn_seconds"] == 12 and row["x"] == 100 and row["y"] == -200
    assert row["gold"] == 777 and row["mana"] == 210


def test_a_forty_minute_match_stays_under_twenty_megabytes(tmp_path):
    samples = morphling_mid_samples()
    out = tmp_path / "long.jsonl"
    record_samples(samples, out, wall_start=0.0)
    per_line = out.stat().st_size / len(samples)
    assert per_line * 2400 < 20 * 1024 * 1024            # 40 minutes at one line a second


def test_recorder_matches_the_team_row_by_mapped_dire_player_id():
    post = {"hero": {"name": "npc_dota_hero_morphling", "xpos": 1, "ypos": 2},
            "player": {"player_slot": 128, "team_name": "dire", "gold": 600}}
    row = {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_other", "x": 111, "y": 222}
    s = sample_from_state(30, 1000.0, post, [row])
    assert s["x"] == 111 and s["y"] == 222            # matched the row via player_slot 128 -> id 5
