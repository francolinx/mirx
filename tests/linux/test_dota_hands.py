"""Rung 0 fast hands: the pure decisions in mirx.dota.hands (no input code, no game)."""

from __future__ import annotations

from mirx.dota import hands as H

BIND = {"ability_keys": {"morphling_waveform": "q", "morphling_adaptive_strike_agi": "w",
                         "morphling_morph": "e", "morphling_replicate": "r"},
        "ctrl_key": "ctrl", "learn_ability": None}
ORDER = ["morphling_waveform", "morphling_adaptive_strike_agi", "morphling_waveform",
         "morphling_morph_agi", "morphling_waveform"]


def _post(level=1, gold=0, items=None, alive=True, abilities=None):
    return {"hero": {"alive": alive, "level": level, "health": 520, "max_health": 520},
            "player": {"gold": gold},
            "items": {f"slot{i}": {"name": n} for i, n in enumerate(items or [])},
            "abilities": abilities if abilities is not None else {
                "ability0": {"name": "morphling_waveform", "level": 0},
                "ability1": {"name": "morphling_adaptive_strike_agi", "level": 0},
                "ability2": {"name": "morphling_morph_agi", "level": 0},
                "ability3": {"name": "morphling_morph_str", "level": 0},
                "ability4": {"name": "morphling_replicate", "level": 0}}}


def test_paired_morph_abilities_count_once():
    post = _post(abilities={"a": {"name": "morphling_morph_agi", "level": 1},
                            "b": {"name": "morphling_morph_str", "level": 1},
                            "c": {"name": "morphling_waveform", "level": 1}})
    levels = H.ability_levels(post)
    assert levels == {"morphling_morph": 1, "morphling_waveform": 1}


def test_skill_point_is_spent_on_the_next_order_entry():
    post = _post(level=2, abilities={"a": {"name": "morphling_waveform", "level": 1},
                                     "b": {"name": "morphling_adaptive_strike_agi", "level": 0}})
    acts, owed = H.skill_actions(post, ORDER, BIND, 1)
    assert acts == [{"kind": "combo", "keys": ["ctrl", "w"], "ability": "morphling_adaptive_strike_agi"}] and owed == 0
    # with a learn-ability key: two plain keys
    acts2, _ = H.skill_actions(post, ORDER, dict(BIND, learn_ability="ctrl+alt+space"), 1)
    assert acts2 == [{"kind": "key", "key": "ctrl+alt+space"},
                     {"kind": "key", "key": "w", "ability": "morphling_adaptive_strike_agi"}]
    # bindings not learned yet: nothing is guessed, the point stays owed
    acts3, owed3 = H.skill_actions(post, ORDER, {}, 1)
    assert acts3 == [] and owed3 == 1


def test_items_buy_the_next_missing_part_when_gold_covers_it():
    parts = [{"item": "item_boots", "name": "Boots of Speed", "cost": 500},
             {"item": "item_magic_stick", "name": "Magic Stick", "cost": 200}]
    assert H.buy_action(_post(gold=450), parts) is None
    a = H.buy_action(_post(gold=520), parts)
    assert a == {"kind": "buy", "item": "item_boots", "name": "Boots of Speed"}
    # already owned: the next part is the target
    a2 = H.buy_action(_post(gold=520, items=["item_boots"]), parts)
    assert a2["item"] == "item_magic_stick"
    # owns everything: nothing to buy
    assert H.buy_action(_post(gold=9000, items=["item_boots", "item_magic_stick"]), parts) is None


def _feed(clock, hx=0, hy=0, hp=520, creeps=(), rng=500):
    return {"clock": clock, "hero": {"x": hx, "y": hy, "health": hp, "max_health": 520,
                                     "attack_range": rng, "attack_damage": 60,
                                     "attack_point": 0.3, "seconds_per_attack": 1.5,
                                     "projectile_speed": 1150},
            "creeps": list(creeps)}


def test_lane_clicks_a_creep_the_game_says_dies_to_one_hit():
    st = {}
    feed = _feed(100, creeps=[{"side": "enemy", "x": 300, "y": 0, "health": 40, "kill_now": True},
                              {"side": "enemy", "x": 350, "y": 0, "health": 200, "kill_now": False}])
    acts = H.lane_actions(_post(), feed, "radiant", st)
    assert acts == [{"kind": "click_creep", "wx": 300, "wy": 0, "health": 40, "pred": 40.0}]
    # attack cooldown: the same creep is not clicked again 0.2 s later
    assert H.lane_actions(_post(), _feed(100.2, creeps=feed["creeps"]), "radiant", st) == []
    # after the cooldown it can be clicked again if it still has kill_now
    assert H.lane_actions(_post(), _feed(101.0, creeps=feed["creeps"]), "radiant", st)


def test_lane_ignores_a_kill_now_creep_out_of_reach():
    st = {}
    feed = _feed(100, creeps=[{"side": "enemy", "x": -500, "y": 600, "health": 40, "kill_now": True}])
    acts = H.lane_actions(_post(), feed, "radiant", st)
    assert all(a["kind"] == "walk" for a in acts)   # walks toward the wave, no attack-move
    assert acts and acts[0]["wx"] == -500 and acts[0]["wy"] == 600
    # a creep past the river is never walked to (S-29): last hit from range only
    feed2 = _feed(100, creeps=[{"side": "enemy", "x": 1200, "y": 0, "health": 40, "kill_now": True}])
    assert H.lane_actions(_post(), feed2, "radiant", {}) == []


def test_lane_steps_back_when_hurt_toward_our_base():
    st = {}
    feed = _feed(100, hx=0, hy=0, hp=100, creeps=[{"side": "enemy", "x": 200, "y": 0, "health": 40,
                                                   "kill_now": True}])
    # S-26: with an enemy hero on him at 19% health he steps out (to the fountain under 30%)
    acts = H.lane_actions(_post(), feed, "radiant", st, enemy_near=True)
    assert len(acts) == 1 and acts[0]["kind"] == "walk"
    assert acts[0]["wx"] < 0 and acts[0]["wy"] < 0          # toward the radiant fountain (-7104,-6088)
    # while still low: no more clicks while the enemy is near
    assert H.lane_actions(_post(), feed, "radiant", st, enemy_near=True) == []
    # low health but no enemy hero near: a ranged last hit from range is still allowed (S-26)
    assert H.lane_actions(_post(), feed, "radiant", {}, enemy_near=False) == [
        {"kind": "click_creep", "wx": 200, "wy": 0, "health": 40, "pred": 40.0}]
    # healed: back in
    healed = _feed(110, hx=0, hy=0, hp=500, creeps=feed["creeps"])
    assert H.lane_actions(_post(), healed, "radiant", {}, enemy_near=True) == [
        {"kind": "click_creep", "wx": 200, "wy": 0, "health": 40, "pred": 40.0}]


def test_hands_mode_off_and_assist_do_not_move_or_click():
    feed = _feed(100, creeps=[{"side": "enemy", "x": 300, "y": 0, "health": 40, "kill_now": True}])
    h = H.Hands(mode=H.MODE_OFF, bindings=BIND, skill_order=ORDER)
    assert h.step(_post(level=2), feed) == []
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=ORDER,
                build_parts=[{"item": "item_boots", "name": "Boots of Speed", "cost": 500}])
    acts = h.step(_post(level=2, gold=600), feed)
    # assist: skills and items only, no lane click
    assert {"kind": "buy", "item": "item_boots", "name": "Boots of Speed"} in acts
    assert not any(a["kind"] in ("world", "walk", "attack_move", "click_creep") for a in acts)
    h2 = H.Hands(mode=H.MODE_FULL, bindings=BIND, skill_order=ORDER)
    assert any(a["kind"] == "click_creep" for a in h2.step(_post(level=1), feed))


def test_hands_spend_a_point_when_the_level_rises_and_never_while_dead():
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=ORDER)
    # level 1 carries one point: spent at once on the first entry (Waveform)
    assert h.step(_post(level=1), None) == [{"kind": "combo", "keys": ["ctrl", "q"], "ability": "morphling_waveform"}]
    # the next posts wait for the game to show the new level; a level rise in that window is kept
    assert h.step(_post(level=2), None) == []
    assert h.step(_post(level=2), None) == []
    assert h.step(_post(level=2), None) == []
    # the block now shows Waveform at level 1: the owed point goes to Adaptive Strike
    lvl2 = _post(level=2, abilities={"a": {"name": "morphling_waveform", "level": 1},
                                     "b": {"name": "morphling_adaptive_strike_agi", "level": 0},
                                     "c": {"name": "morphling_morph_agi", "level": 0}})
    assert h.step(lvl2, None) == [{"kind": "combo", "keys": ["ctrl", "w"], "ability": "morphling_adaptive_strike_agi"}]
    assert h.owed == 0
    # dead: nothing is sent even if the level rose
    assert h.step(_post(level=4, alive=False), None) == []


def test_a_lost_buy_is_retried_after_three_seconds_and_never_spammed(monkeypatch):
    import time as _t
    clock = [1000.0]
    monkeypatch.setattr(_t, "time", lambda: clock[0])
    parts = [{"item": "item_branches", "name": "Iron Branch", "cost": 55}]
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=[], build_parts=parts)
    assert [a for a in h.step(_post(gold=600), None) if a["kind"] == "buy"]
    clock[0] += 1.0
    assert not [a for a in h.step(_post(gold=600), None) if a["kind"] == "buy"]     # within 3 s: no repeat
    clock[0] += 2.5
    assert [a for a in h.step(_post(gold=600), None) if a["kind"] == "buy"]         # lost: retried
    clock[0] += 5
    assert not [a for a in h.step(_post(gold=545, items=["item_branches"]), None) if a["kind"] == "buy"]


def test_a_learn_that_does_not_take_moves_to_the_next_ability(monkeypatch):
    import time as _t
    clock = [1000.0]
    monkeypatch.setattr(_t, "time", lambda: clock[0])
    order = ["morphling_waveform", "morphling_morph_agi", "morphling_waveform"]
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=order)
    lvl2 = _post(level=2, abilities={"a": {"name": "morphling_waveform", "level": 1},
                                     "b": {"name": "morphling_morph_agi", "level": 0}})
    first = h.step(lvl2, None)
    assert first[-1]["ability"] == "morphling_morph"
    for _ in range(3):
        clock[0] += 0.2
        assert h.step(lvl2, None) == []                       # waiting for the level to show up
    clock[0] += 1.0                                           # it never did: next in the order
    nxt = h.step(lvl2, None)
    assert nxt and nxt[-1]["ability"] == "morphling_waveform"
    assert h.skill_log and "did not take" in h.skill_log[-1]


def test_another_hero_gets_no_skill_or_buy_actions():
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=ORDER,
                build_parts=[{"item": "item_boots", "name": "Boots of Speed", "cost": 500}])
    post = _post(level=2, gold=600)
    post["hero"]["name"] = "npc_dota_hero_jakiro"
    assert h.step(post, None) == []
    post["hero"]["name"] = "npc_dota_hero_morphling"
    assert any(a["kind"] == "buy" for a in h.step(post, None))


def test_a_consumable_that_lands_is_not_bought_again_when_used(monkeypatch):
    import time as _t
    clock = [1000.0]
    monkeypatch.setattr(_t, "time", lambda: clock[0])
    parts = [{"item": "item_faerie_fire", "name": "Faerie Fire", "cost": 65}]
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=[], build_parts=parts)
    assert [a for a in h.step(_post(gold=600), None) if a["kind"] == "buy"]
    clock[0] += 4
    assert not [a for a in h.step(_post(gold=600, items=["item_faerie_fire"]), None) if a["kind"] == "buy"]
    clock[0] += 10
    # used up: gone from items, but it landed once, so it is not bought again this match
    assert not [a for a in h.step(_post(gold=900, items=[]), None) if a["kind"] == "buy"]


def test_lane_walks_to_mid_when_no_creeps_are_in_reach():
    st = {}
    feed = _feed(100, hx=5000, hy=-4000, creeps=[])          # past the river: walk back to the hold point
    assert H.lane_actions(_post(), feed, "radiant", st) == [{"kind": "walk", "wx": -500.0, "wy": -500.0}]
    assert H.lane_actions(_post(), _feed(101, hx=5000, hy=-4000, creeps=[]), "radiant", st) == []
    assert H.lane_actions(_post(), _feed(109, hx=5000, hy=-4000, creeps=[]), "radiant", st) == [
        {"kind": "walk", "wx": -500.0, "wy": -500.0}]
    # on our side with no creeps: walks to mid
    assert H.lane_actions(_post(), _feed(100, hx=-3000, hy=-3000, creeps=[]), "radiant", {}) == [
        {"kind": "walk", "wx": 0.0, "wy": 0.0}]


def test_no_buys_before_the_horn_and_a_given_up_part_is_not_retried(monkeypatch):
    import time as _t
    clock = [1000.0]
    monkeypatch.setattr(_t, "time", lambda: clock[0])
    parts = [{"item": "item_branches", "name": "Iron Branch", "cost": 55}]
    h = H.Hands(mode=H.MODE_ASSIST, bindings=BIND, skill_order=[], build_parts=parts)
    pre = _post(gold=600)
    pre["map"] = {"clock_time": -20}
    assert h.step(pre, None) == []                          # pre-game: nothing typed
    assert [a for a in h.step(_post(gold=600), None) if a["kind"] == "buy"]
    h.gave_up.add("item_branches")
    clock[0] += 10
    assert not [a for a in h.step(_post(gold=600), None) if a["kind"] == "buy"]


def test_attribute_shift_toward_strength_when_hurt_or_enemy_near_and_back_to_agility():
    bind = dict(BIND, ability_keys={"morphling_waveform": "q", "morphling_adaptive_strike_agi": "w",
                                    "morphling_morph": "d", "morphling_morph_agi": "d",
                                    "morphling_morph_str": "f", "morphling_replicate": "r"})
    morph1 = {"a": {"name": "morphling_waveform", "level": 1}, "b": {"name": "morphling_morph_agi", "level": 1},
              "c": {"name": "morphling_morph_str", "level": 1}}
    h = H.Hands(mode=H.MODE_ASSIST, bindings=bind, skill_order=[])
    post = _post(level=2, abilities=morph1)
    post["hero"]["health"], post["hero"]["max_health"] = 150, 520        # 29% health
    post["hero"]["xpos"], post["hero"]["ypos"] = 0, 0
    def shifts(acts):
        return [(a.get("shift"), a.get("key")) for a in acts if a.get("kind") == "shift"]
    acts = h.step(post, None, rows=[])
    assert ("str", "f") in shifts(acts)
    # healthy and no enemy near, 2 s after the threat: back to agility, and not repeated
    post["hero"]["health"] = 500
    assert not shifts(h.step(post, None, rows=[]))                 # hysteresis: still within 2 s
    h._threat_until = 0.0
    acts2 = h.step(post, None, rows=[])
    assert ("agi", "d") in shifts(acts2)
    assert not shifts(h.step(post, None, rows=[]))
    # healthy but an enemy hero is within 900: strength
    rows = [{"team": "dire", "hero": "npc_dota_hero_drow_ranger", "visible": True, "x": 300, "y": 100}]
    assert ("str", "f") in shifts(h.step(post, None, rows=rows))


def test_steps_out_of_an_enemy_tower_radius_without_our_wave():
    st = {}
    towers = [{"team": "dire", "tier": "tier1", "lane": "mid", "x": 1200, "y": 1200}]
    feed = _feed(100, hx=700, hy=700, creeps=[{"side": "enemy", "x": 750, "y": 700, "health": 40,
                                               "kill_now": True}])
    acts = H.lane_actions(_post(), feed, "radiant", st, towers=towers)
    assert len(acts) == 1 and acts[0]["kind"] == "walk" and acts[0]["wx"] < 700 and acts[0]["wy"] < 700
    # inside the radius again 1 s later: held back, no attack
    assert H.lane_actions(_post(), _feed(101, hx=700, hy=700, creeps=feed["creeps"]), "radiant", st,
                          towers=towers) == []
    # with our wave at the tower the same spot is fine: the last hit goes out
    with_wave = dict(feed, creeps=feed["creeps"] + [{"side": "ally", "x": 900, "y": 900, "health": 500}])
    assert any(a["kind"] == "click_creep" for a in
               H.lane_actions(_post(), with_wave, "radiant", {}, towers=towers))


def test_denies_our_creep_under_half_health_when_the_lead_says_my_hit_kills():
    feed = _feed(100, creeps=[{"side": "ally", "x": 200, "y": 0, "health": 55, "max_health": 550},
                              {"side": "ally", "x": 250, "y": 0, "health": 300, "max_health": 550}])
    acts = H.lane_actions(_post(), feed, "radiant", {})
    assert acts == [{"kind": "deny_creep", "wx": 200, "wy": 0, "health": 55, "pred": 55.0}]


def test_lead_fires_early_with_incoming_damage_per_second():
    # creep at 80 health, taking 40 dps, impact in ~0.3 s: 60 + 40*0.3 = 72 < 80 -> wait;
    # at 70 health 60 + 12 >= 70 -> click
    st = {}
    f1 = _feed(100, creeps=[{"side": "enemy", "x": 200, "y": 0, "health": 80, "dps": 40.0}])
    assert H.lane_actions(_post(), f1, "radiant", st) == []
    f2 = _feed(101, creeps=[{"side": "enemy", "x": 200, "y": 0, "health": 70, "dps": 40.0}])
    acts = H.lane_actions(_post(), f2, "radiant", st)
    assert acts and acts[0]["kind"] == "click_creep" and acts[0]["pred"] < 70


def test_heals_with_faerie_fire_under_25_percent_with_an_enemy_hero_near(monkeypatch):
    import time as _t
    clock = [1000.0]
    monkeypatch.setattr(_t, "time", lambda: clock[0])
    bind = dict(BIND, items={"slot0": "z", "slot1": "x", "slot2": "c", "slot3": "v", "slot4": "b"})
    h = H.Hands(mode=H.MODE_ASSIST, bindings=bind, skill_order=[])
    post = _post(level=1, items=["item_faerie_fire"])
    post["hero"]["health"], post["hero"]["max_health"] = 100, 520        # 19%
    post["hero"]["xpos"], post["hero"]["ypos"] = 0, 0
    rows = [{"team": "dire", "hero": "npc_dota_hero_nevermore", "visible": True, "x": 300, "y": 0}]
    acts = h.step(post, None, rows=rows)
    assert {"kind": "heal", "how": "faerie_fire", "key": "z", "hp": 100, "hp_frac": 0.192} in acts
    clock[0] += 1
    assert not any(a.get("kind") == "heal" for a in h.step(post, None, rows=rows))   # 5 s cooldown


def _kill_bind():
    return dict(BIND, ability_keys={"morphling_waveform": "q", "morphling_adaptive_strike_agi": "w",
                                    "morphling_morph": "d", "morphling_morph_agi": "d",
                                    "morphling_morph_str": "f", "morphling_replicate": "r"})


def test_kill_rule_goes_when_enemy_hp_is_under_the_burst_estimate():
    ab = {"a": {"name": "morphling_waveform", "level": 2}, "b": {"name": "morphling_adaptive_strike_agi", "level": 1},
          "c": {"name": "morphling_morph_agi", "level": 1}, "d": {"name": "morphling_morph_str", "level": 1}}
    h = H.Hands(mode=H.MODE_FULL, bindings=_kill_bind(), skill_order=[])
    post = _post(level=5, abilities=ab)
    post["hero"]["xpos"], post["hero"]["ypos"] = 0, 0
    post["hero"]["health"] = 900
    post["hero"]["max_health"] = 1000
    post["map"] = {"clock_time": 300}
    feed = _feed(300, creeps=[])
    # burst = 175 + 70 + 3*60 = 425; enemy at 350 hp (82%) within 700: go
    rows = [{"team": "dire", "hero": "npc_dota_hero_nevermore", "visible": True, "alive": True,
             "x": 400, "y": 0, "health": 350, "max_health": 700, "level": 5}]
    acts = h.step(post, feed, rows=rows, towers=[])
    k = [a for a in acts if a.get("kind") == "kill"]
    # burst = Waveform 175 + Adaptive (base 70 + agility 45 * 1.0 at lvl 1) + 3 * 60 = 450
    assert k and k[0]["target"] == "npc_dota_hero_nevermore" and k[0]["est"] == 450.0
    # second enemy hero within 900 of the target: no kill
    h2 = H.Hands(mode=H.MODE_FULL, bindings=_kill_bind(), skill_order=[])
    rows2 = rows + [{"team": "dire", "hero": "npc_dota_hero_drow_ranger", "visible": True, "alive": True,
                     "x": 500, "y": 100, "health": 600, "max_health": 700, "level": 5}]
    assert not [a for a in h2.step(post, feed, rows=rows2, towers=[]) if a.get("kind") == "kill"]


def test_jungle_is_off_before_seven_minutes_and_hold_point_used():
    h = H.Hands(mode=H.MODE_FULL, bindings=BIND, skill_order=[])
    post = _post(level=2, abilities={"a": {"name": "morphling_waveform", "level": 1}})
    post["hero"]["xpos"], post["hero"]["ypos"] = 1500, 1500      # past the river, no creeps in feed
    post["map"] = {"clock_time": 100}
    feed = _feed(100, hx=1500, hy=1500, creeps=[])
    acts = h.step(post, feed, rows=[], towers=[])
    assert acts and acts[0]["kind"] == "walk" and acts[0]["wx"] == -500.0 and acts[0]["wy"] == -500.0
    assert h.last_rung == "position"
    # after 7:00 and safe with no wave: own jungle camp
    post["map"] = {"clock_time": 500}
    h2 = H.Hands(mode=H.MODE_FULL, bindings=BIND, skill_order=[])
    acts2 = h2.step(post, _feed(500, hx=-500, hy=-500, creeps=[]), rows=[], towers=[])
    assert acts2 and acts2[0].get("jungle") is True


def test_kill_mana_need_matches_waveform_plus_adaptive_doc_costs():
    # docs/DOTA_MORPH_ABILITIES.md: Waveform mc 115 (:10), Adaptive Strike mc 40/50/60/70 (:20)
    ab = {"a": {"name": "morphling_waveform", "level": 2}, "b": {"name": "morphling_adaptive_strike_agi", "level": 1},
          "c": {"name": "morphling_morph_agi", "level": 1}, "d": {"name": "morphling_morph_str", "level": 1}}
    rows = [{"team": "dire", "hero": "npc_dota_hero_nevermore", "visible": True, "alive": True,
             "x": 400, "y": 0, "health": 350, "max_health": 700, "level": 5}]

    def kill_at(mana):
        h = H.Hands(mode=H.MODE_FULL, bindings=_kill_bind(), skill_order=[])
        post = _post(level=5, abilities=ab)
        post["hero"].update({"xpos": 0, "ypos": 0, "health": 900, "max_health": 1000, "mana": mana})
        post["map"] = {"clock_time": 300}
        return [a for a in h.step(post, _feed(300, creeps=[]), rows=rows, towers=[]) if a.get("kind") == "kill"]

    assert not kill_at(154)          # 115 + 40 = 155 is the need at Adaptive level 1
    assert kill_at(155)


def test_every_hands_switch_is_read_by_the_code():
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(H))
    literal = next(n for n in tree.body if isinstance(n, ast.Assign)
                   and any(isinstance(t, ast.Name) and t.id == "SWITCHES" for t in n.targets))
    inside = {id(n) for n in ast.walk(literal)}
    keys = set(H.SWITCHES)
    read = {n.value for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str)
            and n.value in keys and id(n) not in inside}
    assert read == keys, f"switches defined but never read: {sorted(keys - read)}"
    assert "c_no_creep_past_river_before_7" not in H.SWITCHES


def test_camera_lock_with_console_already_open_does_not_toggle_it_shut():
    closed = H.camera_lock_events()
    opened = H.camera_lock_events(console_open=True)
    assert closed[:3] == [{"key": "escape"}, {"wait_ms": 120}, {"key": "\\"}]
    assert not any(e.get("key") == "escape" for e in opened)
    assert opened[0] == {"key": "d"} and opened[-1] == {"key": "\\"}
    assert "".join(e["key"] for e in opened if e.get("key") and len(e["key"]) == 1 and e["key"] != "\\") \
        == "dota_camera_lock 1"
