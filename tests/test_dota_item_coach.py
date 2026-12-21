"""P5 / S-P6 (built on the laptop for the Spark, simulator only): the Morphling item coach.
Offline: the fetched OpenDota data under src/mirx/dota/data/ and a fake router."""

from __future__ import annotations

import json
from types import SimpleNamespace

from mirx.dota import item_coach as ic


class FakeRouter:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, messages, kw))
        text = self.replies.pop(0) if self.replies else ""
        return SimpleNamespace(text=text, prompt_tokens=80, completion_tokens=20, cost_usd=0.0002,
                               served_model="m-auto")


def test_data_is_kept_with_the_date_and_no_personal_fields():
    manifest = json.loads((ic.DATA / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["fetched"] == "2026-12-19" and manifest["hero_id"] == 10
    assert manifest["matches_kept"] >= 20
    for name in ("item_popularity_10.json", "matchups_10.json", "benchmarks_10.json"):
        assert (ic.DATA / name).exists(), name
    text = (ic.DATA / "matches" / f"{manifest['match_ids'][0]}.json").read_text(encoding="utf-8")
    assert "personaname" not in text and "account_id" not in text


def test_phase_lists_come_from_item_popularity_with_counts():
    lists = ic.phase_lists()
    assert [k for k, _ in lists["start"]][:2] == ["branches", "circlet"]
    assert any(k == "power_treads" for k, _ in lists["early_0_10"])
    assert all(c > 0 for _, c in lists["mid_10_15"])
    assert ic.phase_for(-10) == "start" and ic.phase_for(300) == "early_0_10" and ic.phase_for(700) == "mid_10_15"


def test_sample_summary_counts_are_pooled_when_no_mid_games_exist():
    s = ic.sample_summary()
    assert s["games"] >= 20 and s["pooled"]["n"] == s["games"]
    assert s["mid_only"] is False          # none of the fetched pro matches had Morphling mid: pooled, labelled
    assert s["pooled"]["lh5_median"] is not None and s["pooled"]["lh10_median"] is not None
    assert all(isinstance(n, int) and n > 0 for _, n in s["pooled"]["purchases"])


def test_build_order_a_phase_from_sampled_games_with_counts_and_a_20_percent_cut():
    games, _ = ic.sampled_games()
    n = len(games)
    for phase in ("start", "early_0_10", "mid_10_15"):
        order = ic.build_order(phase)
        assert order, phase
        assert all(it["share"] >= 0.20 and it["games"] == round(it["share"] * n) for it in order)
        assert [it["games"] for it in order] == sorted((it["games"] for it in order), reverse=True)
        # every count is the number of sampled games that bought the item in that phase window
        a, b = ic.PHASE_WINDOWS[phase]
        for it in order:
            count = sum(1 for g in games if any(p["item"] == it["key"] and a <= p["t"] < b for p in g["purchases"]))
            assert count == it["games"], (phase, it["key"])
    # early: Power Treads is the completed item nearly every game buys; late items under 20% are left out
    early = {it["key"]: it for it in ic.build_order("early_0_10")}
    assert early["power_treads"]["share"] >= 0.9
    mid = {it["key"] for it in ic.build_order("mid_10_15")}
    assert "vladmir" in mid and "specialists_array" not in mid


def test_facts_offer_the_next_item_and_its_components_only():
    f = ic.live_facts(500, 800, ["item_tango", "item_bottle"], opponent_id=39)
    assert "tango" not in f["allowed_items"] and "bottle" not in f["allowed_items"]
    assert f["next_item"] in f["allowed_items"]
    assert f["allowed_items"][f["next_item"]]["role"] == "next item"
    assert all(it["role"] in ("next item", "component") for it in f["allowed_items"].values())
    assert all(f["allowed_items"][k]["cost"] <= 800 for k in f["can_afford"])
    assert all(f["allowed_items"][k]["cost"] > 800 for k in f["allowed_items"] if k not in f["can_afford"])
    assert "N" in f["label"]


def test_opponent_named_only_with_at_least_three_sampled_games():
    s = ic.sample_summary()
    small = ic.live_facts(500, 800, [], opponent_id=39)      # Queen of Pain: not in the sampled games
    assert "enemy_mid" not in small and "enemy_mid_sampled_games" not in small
    hero_id = next(k for k, v in s["by_enemy_mid"].items() if v["n"] >= 3)
    f = ic.live_facts(500, 800, [], opponent_id=hero_id)
    assert f["enemy_mid"]["hero"] and f["enemy_mid_sampled_games"]["N"] >= 3


def test_an_item_outside_the_next_item_and_its_components_is_rejected():
    f = ic.live_facts(500, 5000, [], opponent_id=39)
    ok, bad = ic.validate_item_tip("Buy a Blink Dagger next.", f)
    assert not ok and any("not the next item" in b for b in bad)


def test_an_owned_item_is_never_suggested():
    f = ic.live_facts(500, 5000, ["item_bottle", "item_power_treads"], opponent_id=39)
    ok, bad = ic.validate_item_tip("Get a Bottle and Power Treads.", f)
    assert not ok and any("owned" in b for b in bad)


def test_a_component_tip_must_say_what_it_builds_into_and_the_named_item_is_the_cause():
    # early phase: he already has the first three items, so Power Treads is next; Belt of Strength is its component
    f = ic.live_facts(500, 2000, ["item_boots_of_elves", "item_gloves", "item_boots"], opponent_id=39)
    assert f["next_item"] == "power_treads"
    assert "belt_of_strength" in f["allowed_items"]
    assert f["allowed_items"]["belt_of_strength"]["builds_into"] == ["Power Treads"]
    ok, bad = ic.validate_item_tip("Buy Belt of Strength.", f)
    assert not ok and any("builds into" in b for b in bad)
    r = ic.coach_tip(FakeRouter(["Buy Belt of Strength; it builds into Power Treads."]), f)
    assert r["accepted"] and r["item"] == "belt_of_strength"
    r2 = ic.coach_tip(FakeRouter(["Buy Power Treads."]), f)
    assert r2["accepted"] and r2["item"] == "power_treads"


def test_the_same_item_is_not_suggested_twice_unless_gold_fell_and_came_back():
    f = ic.live_facts(500, 2000, ["item_boots_of_elves", "item_gloves", "item_boots"], opponent_id=39,
                      do_not_repeat=["power_treads"])
    ok, bad = ic.validate_item_tip("Buy Power Treads.", f)
    assert not ok and any("repeat" in b for b in bad)
    # another component of the next item is still allowed
    assert ic.validate_item_tip("Buy Belt of Strength; it builds into Power Treads.", f)[0]


def test_affordable_never_fires_below_the_cost():
    f = ic.live_facts(500, 50, [], opponent_id=39)             # 50 gold: nothing is affordable
    assert f["can_afford"] == []
    key = f["next_item"]
    name = f["allowed_items"][key]["name"]
    ok, bad = ic.validate_item_tip(f"You can afford {name} now.", f)
    assert not ok and any("affordable below cost" in b for b in bad)
    f2 = ic.live_facts(500, 5000, [], opponent_id=39)
    ok2, bad2 = ic.validate_item_tip(f"You can afford {name} now.", f2)
    assert ok2, bad2


def test_naming_what_the_next_item_builds_into_is_not_a_second_item_and_nothing_is_silence():
    # 10:00+ phase: Blade of Alacrity is next; the model may say what it builds into (Yasha, ...)
    f = ic.live_facts(700, 2095, [], opponent_id=39)
    assert f["next_item"] == "blade_of_alacrity"
    tip = "Buy Blade of Alacrity now; it builds into Yasha or Dragon Lance."
    ok, bad = ic.validate_item_tip(tip, f)
    assert ok, bad
    r = ic.coach_tip(FakeRouter([tip]), f)
    assert r["accepted"] and r["item"] == "blade_of_alacrity"
    silent = ic.coach_tip(FakeRouter(["nothing"]), f)
    assert silent["accepted"] is False and silent["silent"] is True


def test_coach_tip_accepts_a_valid_tip_and_drops_a_rejected_one():
    f = ic.live_facts(500, 5000, [], opponent_id=39)
    name = f["allowed_items"][f["next_item"]]["name"]
    good = FakeRouter([f"Buy {name} next."])
    r = ic.coach_tip(good, f)
    assert r["accepted"] and name in r["tip"] and r["item"] == f["next_item"] and good.calls[0][0] == "strategy"
    bad = FakeRouter(["Rush a Blink Dagger."])
    r2 = ic.coach_tip(bad, f)
    assert r2["accepted"] is False and r2["tip"] is None and r2["bad"]


def test_scope_label_uses_the_manifest_match_count(monkeypatch):
    assert ic.fetched_match_count() >= 1
    monkeypatch.setattr(ic, "fetched_match_count", lambda: 7)   # a different count proves the label reads it
    facts = ic.live_facts(100, 500, [])
    assert "7 fetched pro matches" in facts["sampled_games_scope"]
