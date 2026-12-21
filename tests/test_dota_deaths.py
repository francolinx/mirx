"""P5 (built on the laptop for the Spark, simulator only): S-P1 scripted Morphling mid match and
S-P4 death windows and facts. Pure Python: runs on Windows too."""

from __future__ import annotations

import json

from mirx.dota.deaths import compute_deaths, write_deaths, zone_name
from mirx.dota.gsi_sim import load_morphling_fixture, morphling_mid_samples


def test_fixture_is_data_and_the_match_is_fifteen_minutes():
    fx = load_morphling_fixture()
    assert fx["hero"] == "npc_dota_hero_morphling" and fx["duration_s"] == 900
    assert fx["enemy_mid"] == "npc_dota_hero_lina" and len(fx["bots"]) == 9
    assert [d["t"] for d in fx["deaths"]] == [250, 510, 720, 760, 860]
    samples = morphling_mid_samples(fx)
    assert len(samples) == 901 and samples[0]["clock"] == 0 and samples[-1]["clock"] == 900
    # two posts a second: wall offset 0.1 s a sample; every team table has ten rows, four allies + five enemies
    assert samples[10]["wall_offset"] == 1.0
    assert all(len(s["team"]) == 10 for s in samples)
    assert sum(1 for r in samples[0]["team"] if r["team"] == "radiant") == 5


def test_four_windows_and_two_deaths_share_one():
    windows = [w["window"] for w in compute_deaths(morphling_mid_samples())]
    assert len(windows) == 4
    assert windows[0] == {"start_s": 190, "end_s": 255, "deaths": [250]}
    assert windows[1] == {"start_s": 450, "end_s": 515, "deaths": [510]}
    assert windows[2] == {"start_s": 660, "end_s": 765, "deaths": [720, 760]}     # 12:00 and 12:40 share a window
    assert windows[3] == {"start_s": 800, "end_s": 865, "deaths": [860]}


def test_zone_table_is_approximate_and_plain():
    assert zone_name(0, 0) == "river"
    assert zone_name(-1200, -1200) == "own side of mid"
    assert zone_name(1200, 1200) == "enemy side of mid"
    assert zone_name(-5200, -2000) == "side lane"


def test_death_a_solo_low_hp_against_the_enemy_mid():
    f = compute_deaths(morphling_mid_samples())[0]["facts"][0]
    assert f["death_t"] == 250 and f["zone"] == "own side of mid"
    assert f["killer"] == "npc_dota_hero_lina"
    assert f["enemies_within_1200"]["0"] == {"count": 1, "heroes": ["npc_dota_hero_lina"]}
    assert f["allies_within_1500"]["0"] == []                      # alone in lane
    assert f["fall_started_t"] == 210 and f["fall_started_in"] == 40.0   # 40 s under 35% health
    assert f["health_mana"]["at_death"]["health_frac"] <= 0.35
    assert f["health_mana"]["at_30"]["health_frac"] <= 0.35
    assert f["tp_ready"] is False
    assert f["level"] == 3 and f["enemy_mid_level"] == 5
    assert [a["ability"] for a in f["did"]["abilities_used"]][-1] == "morphling_adaptive_strike_agi"


def test_death_b_gank_three_enemies_two_unseen_no_tp():
    f = compute_deaths(morphling_mid_samples())[1]["facts"][0]
    assert f["death_t"] == 510 and f["zone"] == "river"
    assert f["enemies_within_1200"]["0"]["count"] == 3
    unseen = {u["hero"]: u["seconds"] for u in f["unseen_before_arrival"]}
    assert unseen == {"npc_dota_hero_sven": 25.0, "npc_dota_hero_mirana": 25.0}
    assert f["tp_ready"] is False
    assert f["killer"] == "npc_dota_hero_sven"
    # P6 point 4: health falls over 6 s into the death (was full -> dead in one second)
    assert f["fall_started_in"] == 3.0
    assert 0.5 < f["health_mana"]["at_5"]["health_frac"] < 1.0
    assert f["health_mana"]["at_death"]["health_frac"] == 0.0
    assert f["allies_within_1500"]["0"] == []


def test_deaths_c_share_a_window_and_have_their_own_killers():
    facts = compute_deaths(morphling_mid_samples())[2]["facts"]
    assert [f["death_t"] for f in facts] == [720, 760]
    assert facts[0]["killer"] == "npc_dota_hero_lina"
    assert facts[1]["killer"] == "npc_dota_hero_sven"
    assert facts[0]["enemies_within_1200"]["0"]["count"] == 2
    assert facts[1]["enemies_within_1200"]["0"]["count"] == 2
    assert facts[0]["tp_ready"] is True and facts[1]["did"]["levels_gained"] == 1


def test_death_d_no_enemy_hero_near():
    f = compute_deaths(morphling_mid_samples())[3]["facts"][0]
    assert f["death_t"] == 860 and f["killer"] == "no enemy hero near" and f["no_enemy_near"] is True
    assert f["enemies_within_1200"]["0"] == {"count": 0, "heroes": []}


def _mirror_dire_slot5(samples):
    """The scripted match as a Dire player in slot 5: sides swapped, coordinates negated, his events
    carry his own player_id (5), and an enemy's ability_used event is mixed in."""
    out = []
    for s in samples:
        rows = []
        for r in s["team"]:
            r2 = dict(r)
            r2["team"] = "dire" if r["team"] == "radiant" else "radiant"
            r2["x"], r2["y"] = -r["x"], -r["y"]
            if r.get("last_x") is not None:
                r2["last_x"], r2["last_y"] = -r["last_x"], -r["last_y"]
            if r.get("player_id") == 0:
                r2["player_id"] = 5
            rows.append(r2)
        post = json.loads(json.dumps(s["player"]))
        post["hero"]["xpos"], post["hero"]["ypos"] = -post["hero"]["xpos"], -post["hero"]["ypos"]
        post["player"]["team_name"] = "dire"
        post["player"]["player_slot"] = 5
        events = []
        for e in s["events"]:
            e2 = dict(e)
            if e2.get("player_id") == 0:
                e2["player_id"] = 5
            events.append(e2)
        if s["clock"] == 240:
            events.append({"type": "ability_used", "player_id": 3, "ability": "lina_laguna_blade", "t": 240})
        out.append({"clock": s["clock"], "player": post, "team": rows, "events": events})
    return out


def test_dire_player_in_slot_5_keeps_his_events_gold_and_mana():
    samples = _mirror_dire_slot5(morphling_mid_samples())
    deaths = compute_deaths(samples, hero="npc_dota_hero_morphling", side="dire")
    assert [w["window"]["deaths"] for w in deaths] == [[250], [510], [720, 760], [860]]
    f = deaths[0]["facts"][0]
    # gold comes from player.gold (a number, never empty)
    assert isinstance(f["gold"], int) and f["gold"] > 0
    # his ability_used events are kept whatever his slot; the enemy's is not
    used = [a["ability"] for a in f["did"]["abilities_used"]]
    assert used and used[-1] == "morphling_adaptive_strike_agi"
    assert "lina_laguna_blade" not in used
    assert f["side"] == "dire" and f["hero"] == "npc_dota_hero_morphling"
    assert f["killer"] == "npc_dota_hero_lina"
    # his own side of the map stays his own side when the sides are swapped
    assert f["zone"] == "own side of mid"
    assert zone_name(1200, 1200, side="dire") == "own side of mid"
    assert zone_name(-1200, -1200, side="dire") == "enemy side of mid"


def test_deaths_are_written_as_json_files(tmp_path):
    paths = write_deaths(morphling_mid_samples(), tmp_path, match_id="morphling-mid-sim")
    assert [p.name for p in paths] == ["1.json", "2.json", "3.json", "4.json"]
    data = json.loads((tmp_path / "3.json").read_text(encoding="utf-8"))
    assert data["match_id"] == "morphling-mid-sim" and data["window"]["deaths"] == [720, 760]
    assert len(data["facts"]) == 2


def test_own_player_id_maps_dire_player_slot_when_the_row_has_no_player_id():
    from mirx.dota.deaths import _own_player_id
    sample = {"player": {"player": {"player_slot": 128}},
              "team": [{"hero": "npc_dota_hero_morphling", "team": "dire"}]}
    assert _own_player_id(sample, "npc_dota_hero_morphling", "dire") == 5
    sample["player"]["player"]["player_slot"] = 132
    assert _own_player_id(sample, "npc_dota_hero_morphling", "dire") == 9
