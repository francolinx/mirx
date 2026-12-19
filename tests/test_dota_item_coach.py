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


def test_facts_list_only_unowned_items_and_can_afford_by_gold():
    f = ic.live_facts(500, 800, ["item_tango", "item_bottle"], opponent_id=39)
    assert "tango" not in f["allowed_items"] and "bottle" not in f["allowed_items"]   # owned items are not offered
    assert all(f["allowed_items"][k]["cost"] <= 800 for k in f["can_afford"])
    assert all(f["allowed_items"][k]["cost"] > 800 for k in f["allowed_items"] if k not in f["can_afford"])
    # P6 point 6: the opponent is left out unless at least 3 sampled games exist against that hero
    assert "enemy_mid" not in f and "N" in f["label"]
    f2 = ic.live_facts(500, 800, ["item_tango", "item_bottle"], opponent_id=107)
    assert f2["enemy_mid"]["hero"] == "Earth Spirit" and f2["enemy_mid_sampled_games"]["N"] >= 3


def test_an_item_outside_the_lists_is_rejected():
    f = ic.live_facts(500, 5000, [], opponent_id=39)
    ok, bad = ic.validate_item_tip("Buy a Blink Dagger next.", f)
    assert not ok and any("Blink" in b or "blink" in b for b in bad)


def test_an_owned_item_is_never_suggested():
    f = ic.live_facts(500, 5000, ["item_bottle", "item_power_treads"], opponent_id=39)
    ok, bad = ic.validate_item_tip("Get a Bottle and Power Treads.", f)
    assert not ok and any("owned" in b for b in bad)


def test_affordable_never_fires_below_the_cost():
    f = ic.live_facts(500, 50, [], opponent_id=39)             # 50 gold: nothing is affordable
    assert f["can_afford"] == []
    ok, bad = ic.validate_item_tip("You can afford Power Treads now.", f)
    assert not ok and any("affordable below cost" in b for b in bad)
    f2 = ic.live_facts(500, 1500, [], opponent_id=39)
    ok2, bad2 = ic.validate_item_tip("You can afford Power Treads now.", f2)
    assert ok2, bad2


def test_coach_tip_accepts_a_valid_tip_and_drops_a_rejected_one():
    f = ic.live_facts(500, 1500, [], opponent_id=39)
    good = FakeRouter(["Buy Power Treads: you can afford them now."])
    r = ic.coach_tip(good, f)
    assert r["accepted"] and "Power Treads" in r["tip"] and good.calls[0][0] == "strategy"
    bad = FakeRouter(["Rush a Blink Dagger."])
    r2 = ic.coach_tip(bad, f)
    assert r2["accepted"] is False and r2["tip"] is None and r2["bad"]
