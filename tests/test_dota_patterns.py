"""P5 / S-P8 (built on the laptop for the Spark, simulator only): twenty matches, one note."""

from __future__ import annotations

from types import SimpleNamespace

from mirx.dota import patterns


def _match(mid=1):
    return {
        "match_id": mid, "duration": 2400, "teamfights": [{"start": 700, "end": 740}],
        "players": [
            {"hero_id": 10, "isRadiant": True, "lane_role": 2, "deaths": 4,
             "purchase_log": [{"time": 300, "key": "boots"}, {"time": 1000, "key": "yasha"}],
             "gold_t": [0] * 50, "lh_t": [0] * 50, "xp_t": [0, 300, 700, 1200, 1800, 2500, 3300, 4100, 4900, 5700, 6500, 7300, 8000]},
            {"hero_id": 39, "isRadiant": False, "lane_role": 2, "xp_t": [0] * 13,
             "kills_log": [{"time": 330, "key": "npc_dota_hero_morphling"}, {"time": 720, "key": "npc_dota_hero_morphling"},
                           {"time": 780, "key": "npc_dota_hero_morphling"}]},
            {"hero_id": 7, "isRadiant": False, "lane_role": 1, "kills_log": [{"time": 900, "key": "npc_dota_hero_morphling"}]},
        ],
    }


def test_level_from_xp_thresholds():
    assert patterns.level_from_xp(0) == 1 and patterns.level_from_xp(240) == 2
    assert patterns.level_from_xp(1160) == 4 and patterns.level_from_xp(10000) == 17


def test_deaths_in_a_match_carry_minute_killer_fight_purchase_levels():
    deaths, no_hero = patterns.deaths_in_match(_match())
    assert no_hero == 0 and [d["minute"] for d in deaths] == [5, 12, 13, 15]
    assert deaths[0]["killer"] == "Queen of Pain" and deaths[3]["killer"] == "Earthshaker"
    assert deaths[0]["in_teamfight"] is False and deaths[1]["in_teamfight"] is True
    assert deaths[0]["seconds_since_purchase"] == 30 and deaths[1]["seconds_since_purchase"] == 420
    assert deaths[0]["my_level"] == 6 and deaths[0]["enemy_mid_level"] == 1
    assert deaths[1]["my_level"] > deaths[0]["my_level"]
    assert deaths[0]["gold"] == 0 and deaths[0]["last_hits"] == 0


def test_deaths_with_no_hero_killer_are_counted_apart():
    m = _match()
    m["players"][0]["deaths"] = 5            # one more death than the hero killers explain (a tower or creeps)
    deaths, no_hero = patterns.deaths_in_match(m)
    assert len(deaths) == 4 and no_hero == 1


def test_counts_carry_the_evidence_and_flag_what_public_data_lacks():
    c = patterns.counts_from_matches([_match(1), _match(2)])
    assert c["matches_N"] == 2 and c["deaths_with_hero_killer"] == 8
    assert c["by_phase"]["0_10_min"]["n"] == 2 and c["by_phase"]["10_20_min"]["n"] == 6
    assert c["in_a_fight"]["n"] == 2 and c["caught_alone"]["n"] == 6
    assert c["within_30s_of_buying"]["n"] == 2
    assert c["two_deaths_in_two_minutes"]["n"] == 4 and c["two_deaths_in_two_minutes"]["games"] == 2  # 12-13 and 13-15 min
    assert c["by_phase"]["0_10_min"]["evidence"][0] == {"match": 1, "minute": 5, "t": 330}
    assert "positions second by second" in c["not_available"]


def test_note_is_checked_against_the_counts(tmp_path):
    class Router:
        def __init__(self, text):
            self.text = text

        def call(self, kind, messages, **kw):
            return SimpleNamespace(text=self.text, prompt_tokens=50, completion_tokens=30, cost_usd=0.0001,
                                   served_model="m-auto")

    counts = patterns.counts_from_matches([_match(1)])
    good = Router("Caught alone: 2 deaths in 1 of 1 games; matches 1 min 5,12.\n"
                  "Habit: next game avoid solo deaths.")
    res = patterns.write_note(good, counts, tmp_path / "note.md")
    assert res["accepted"] is True and "Habit" in res["note"]
    bad = Router("Invoker kills you every game at 5:00 in match 99.")
    res2 = patterns.write_note(bad, counts, tmp_path / "note2.md")
    assert res2["accepted"] is False and "rejected" in (tmp_path / "note2.md").read_text(encoding="utf-8")
