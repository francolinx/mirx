"""P6 point 6: item coach build order, next-item tips, repeat rule, opponent threshold.

Offline: fetched OpenDota data under src/mirx/dota/data/, the scripted Morphling fixture, a fake
router. No key, no network."""

from __future__ import annotations

from types import SimpleNamespace

from mirx.dota import item_coach as ic
from mirx.dota.gsi_sim import morphling_mid_samples


class FakeRouter:
    def __init__(self, reply="Buy Power Treads, you can afford them."):
        self.reply = reply
        self.calls = []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, messages, kw))
        return SimpleNamespace(text=self.reply, prompt_tokens=80, completion_tokens=20,
                               cost_usd=0.0002, served_model="m-auto")


def _walk():
    """Walk the fixture once with the tracker: returns (item causes, all causes)."""
    samples = morphling_mid_samples()
    tracker = ic.ItemTipTracker()
    item_causes, all_causes = [], []
    prev_low = prev_missing = False
    last_tip = -999.0
    for s in samples:
        clock = s["clock"]
        if clock > 900:
            break
        me = next(r for r in s["team"] if r.get("hero") == "npc_dota_hero_morphling"
                  and r.get("team") == "radiant")
        items = [v.get("name") for v in (s["player"].get("items") or {}).values()
                 if v.get("name") not in (None, "", "empty", "item_none")]
        gold = int(s["player"]["player"]["gold"])
        hp = (me.get("health") or 0) / max(1, me.get("max_health") or 1)
        enemy_mid = next((r for r in s["team"] if r.get("team") == "dire" and r.get("lane") == "mid"), {})
        missing = (not enemy_mid.get("visible", True)) and float(enemy_mid.get("last_seen_s") or 0) >= 8.0
        low = hp < 0.35
        cause, cause_item = tracker.note(clock, gold, items)
        reason = None
        if cause:
            reason = f"{cause}: {cause_item}"
        elif low and not prev_low:
            reason, cause_item = "low health", None
        elif missing and not prev_missing:
            reason, cause_item = "enemy mid missing", None
        elif clock in (300, 600):
            reason, cause_item = "last-hit checkpoint", None
        prev_low, prev_missing = low, missing
        if reason is None or clock - last_tip < ic.TIP_INTERVAL_S:
            continue
        last_tip = clock
        all_causes.append((clock, reason, cause_item, gold))
        if cause:
            item_causes.append((clock, cause_item, reason, gold))
    return item_causes, all_causes


def test_build_order_per_phase_is_ranked_by_share_and_drops_under_20_percent():
    orders = ic.build_orders()
    for phase in ic.PHASES:
        shares = [r["share"] for r in orders[phase]]
        assert shares == sorted(shares, reverse=True), phase
        assert all(r["share"] >= ic.MIN_BUILD_SHARE and r["games"] > 0 for r in orders[phase]), phase
        assert all(r["games"] == round(r["share"] * r["n"]) for r in orders[phase]), phase
    early = [r["key"] for r in orders["early_0_10"]]
    # data: Power Treads 59/60; components (boots, gloves, ...) folded into their finished item
    assert early[0] == "power_treads" and orders["early_0_10"][0]["games"] == 59
    assert "boots" not in early and "boots_of_elves" not in early and "gloves" not in early
    assert [r["key"] for r in orders["mid_10_15"]][:3] == ["yasha", "vladmir", "tpscroll"]


def test_next_item_skips_owned_items_and_components_of_owned_items():
    orders = ic.build_orders()
    assert ic.next_item("early_0_10", [], orders)["key"] == "power_treads"
    assert ic.next_item("early_0_10", ["item_power_treads"], orders)["key"] == "tango"
    assert ic.next_item("early_0_10", ["item_power_treads", "item_tango"], orders)["key"] == "magic_wand"
    # owning the finished item covers its components
    assert ic.next_item("mid_10_15", ["item_yasha"], orders)["key"] == "vladmir"
    assert ic.next_item("mid_10_15", ["item_blade_of_alacrity"], orders)["key"] == "yasha"


def test_tip_may_only_name_the_next_item_or_its_component_and_says_what_it_builds_into():
    f = ic.live_facts(500, 900, ["item_tango"], cause="next item", cause_item="power_treads")
    assert f["next_item"]["key"] == "power_treads"
    assert set(f["allowed_items"]) == {"power_treads", "boots", "gloves", "belt_of_strength"}
    ok, bad = ic.validate_item_tip("Buy Power Treads next.", f)
    assert ok, bad
    # an allowed item that is not the cause item is rejected (the named item must be the cause)
    ok2, bad2 = ic.validate_item_tip("Buy Boots of Speed.", f)
    assert not ok2 and any("caused it" in b for b in bad2)
    # a component tip must say what it builds into
    f2 = ic.live_facts(500, 500, ["item_tango"], cause="affordable", cause_item="boots")
    ok3, bad3 = ic.validate_item_tip("You can afford Boots of Speed.", f2)
    assert not ok3 and any("builds into" in b for b in bad3)
    ok4, bad4 = ic.validate_item_tip("You can afford Boots of Speed, they build into Power Treads.", f2)
    assert ok4, bad4


def test_opponent_named_only_with_at_least_three_sampled_games():
    summary = ic.sample_summary()
    assert 107 in summary["by_enemy_mid"] and summary["by_enemy_mid"][107]["n"] >= 3
    f = ic.live_facts(500, 800, [], opponent_id=107, summary=summary)
    assert f["enemy_mid"]["hero"] == "Earth Spirit"
    assert f["enemy_mid_sampled_games"]["N"] == summary["by_enemy_mid"][107]["n"]
    # Lina (the fixture's enemy mid) has no sampled games: the opponent is left out
    lina = ic.hero_id_by_name("npc_dota_hero_lina")
    assert lina is not None and lina not in summary["by_enemy_mid"]
    f2 = ic.live_facts(500, 800, [], opponent_id=lina, summary=summary)
    assert "enemy_mid" not in f2 and "enemy_mid_sampled_games" not in f2


def test_already_suggested_item_is_rejected_until_gold_dips_and_returns():
    t = ic.ItemTipTracker()
    assert t.note(0, 1500, []) == ("next item", "power_treads")
    blocked = t.repeat_blocked(1500)
    assert "power_treads" in blocked and t.repeat_blocked(1500, exclude="power_treads") == []
    f = ic.live_facts(500, 1500, [], cause="low health", suggested_blocked=blocked)
    ok, bad = ic.validate_item_tip("Low health: buy Power Treads now.", f)
    assert not ok and any("repeated item" in b for b in bad)
    # after gold dips below cost and comes back, the item may be named again
    assert t.note(1, 1000, []) == (None, None)
    assert t.note(2, 1500, []) == ("affordable", "power_treads")
    # suggested again at cost: blocked again until the next dip below cost and return
    assert t.repeat_blocked(1500) == ["power_treads"]


def test_tracker_repeat_rule_needs_gold_to_dip_below_cost_and_come_back():
    t = ic.ItemTipTracker()
    assert t.note(0, 2000, []) == ("next item", "power_treads")     # gold above cost: suggested once
    assert t.note(1, 2100, []) == (None, None)
    assert t.note(2, 1400, []) == (None, None)                      # at cost, never dipped below
    assert t.note(3, 1399, []) == (None, None)                      # dips below
    assert t.note(4, 1450, []) == ("affordable", "power_treads")    # came back: may suggest again
    assert t.note(5, 1500, []) == (None, None)


def test_fixture_has_at_most_eight_item_tips_and_each_is_the_next_item_or_component():
    item_causes, all_causes = _walk()
    assert len(item_causes) <= 8, item_causes
    orders = ic.build_orders()
    table = ic.item_table()
    for clock, item, reason, gold in item_causes:
        assert reason in ("next item: " + item, "affordable: " + item)
        assert item in table
        # item is on that phase's build order or a component of the next item on it
        phase = ic.phase_for(clock)
        order_keys = {r["key"] for r in orders[phase]}
        next_after = ic.next_item(phase, [], orders)["key"]
        assert item in order_keys or item in ic.components_of(next_after)
    # every item cause names the item that caused it and the cause is on the phase order path
    assert any(item == "power_treads" for _, item, _, _ in item_causes)
    # the same item is never suggested twice without a gold dip below its cost in between
    samples = {s["clock"]: int(s["player"]["player"]["gold"]) for s in morphling_mid_samples()}
    last: dict[str, int] = {}
    for clock, item, _, gold in item_causes:
        cost = table[item]["cost"]
        if item in last:
            dipped = any(samples[t] < cost for t in samples if last[item] < t < clock)
            assert dipped, (item, clock)
        last[item] = clock
