"""P5 / S-P7 (built on the laptop for the Spark, simulator only): the watcher's detectors on the
scripted Morphling match and on small made-up team tables. Pure Python: runs on Windows too."""

from __future__ import annotations

from mirx.dota.gsi_sim import morphling_mid_samples
from mirx.dota.watcher import Watcher, load_timers, on_enemy_side_of_river


def _row(hero, team, x, y, health=600, max_health=600, visible=True, last_seen_s=None, lane="", pid=1,
         alive=True, net_worth=1000, kills=0, deaths=0):
    return {"player_id": pid, "team": team, "hero": hero, "bot": True, "human": False, "alive": alive,
            "level": 5, "kills": kills, "deaths": deaths, "assists": 0, "x": x, "y": y, "health": health,
            "max_health": max_health, "net_worth": net_worth, "visible": visible, "last_seen_s": last_seen_s,
            "last_x": None, "last_y": None, "lane": lane}


def _table(me_hp=600, me_max=900, me_x=0, me_y=0, enemies=None, allies=None):
    rows = [_row("npc_dota_hero_morphling", "radiant", me_x, me_y, me_hp, me_max, pid=0, lane="mid")]
    for e in enemies or []:
        rows.append(_row(**e))
    for a in allies or []:
        rows.append(_row(**a))
    return rows


def test_enemy_mid_unseen_for_eight_seconds_says_missing():
    w = Watcher()
    enemies = [dict(hero="npc_dota_hero_lina", team="dire", x=900, y=900, visible=False, last_seen_s=7.0, lane="mid")]
    assert w.on_table(100, _table(enemies=enemies)) == []
    enemies[0]["last_seen_s"] = 8.0
    alerts = w.on_table(101, _table(enemies=enemies))
    assert [a["text"] for a in alerts] == ["Lina missing, you are in the river"]
    # at most once in 30 seconds
    assert w.on_table(110, _table(enemies=enemies)) == []
    assert w.on_table(132, _table(enemies=enemies)) == [
        {"t": 132, "code": "missing", "place": "in the river", "text": "Lina missing, you are in the river"}]


def test_two_enemies_closing_say_back():
    w = Watcher()
    e1 = dict(hero="npc_dota_hero_lina", team="dire", x=2500, y=0, lane="mid")
    e2 = dict(hero="npc_dota_hero_sven", team="dire", x=0, y=2600, lane="off")
    for t, d in ((10, 0), (11, -200), (12, -400), (13, -900)):
        e1["x"] = 2500 + d
        e2["y"] = 2600 + d
        alerts = w.on_table(t, _table(enemies=[e1, e2]))
    assert any(a["code"] == "back_closing" and a["text"] == "back, they are closing on you in the river" for a in alerts)


def test_one_enemy_closing_does_not_say_back():
    w = Watcher()
    e1 = dict(hero="npc_dota_hero_lina", team="dire", x=2500, y=0, lane="mid")
    for t, d in ((10, 0), (11, -200), (12, -400), (13, -900)):
        e1["x"] = 2500 + d
        alerts = w.on_table(t, _table(enemies=[e1]))
    assert alerts == []


def test_side_lane_enemies_unseen_15_s_on_enemy_side_say_back():
    w = Watcher()
    enemies = [dict(hero="npc_dota_hero_sven", team="dire", x=-279, y=-279, visible=False, last_seen_s=14.0, lane="off")]
    assert w.on_table(500, _table(me_x=300, me_y=300, enemies=enemies)) == []
    enemies[0]["last_seen_s"] = 15.0
    assert [a["text"] for a in w.on_table(501, _table(me_x=300, me_y=300, enemies=enemies))] == [
        "back, enemies missing, you are in the river"]
    # the same table on his own side of the river does not fire
    w2 = Watcher()
    assert w2.on_table(501, _table(me_x=-300, me_y=-300, enemies=enemies)) == []
    assert on_enemy_side_of_river(300, 300) and not on_enemy_side_of_river(-300, -300)


def test_ally_with_a_low_enemy_in_reach_says_go():
    w = Watcher()
    enemies = [dict(hero="npc_dota_hero_lina", team="dire", x=1000, y=1000, health=200, max_health=900, lane="mid")]
    allies = [dict(hero="npc_dota_hero_axe", team="radiant", x=1100, y=900, pid=2)]
    alerts = w.on_table(300, _table(enemies=enemies, allies=allies))
    assert any(a["text"] == "go, Axe has Lina low, you are in the river" for a in alerts)


def test_low_health_with_enemy_near_and_no_ally_says_back():
    w = Watcher()
    enemies = [dict(hero="npc_dota_hero_lina", team="dire", x=600, y=600, lane="mid")]
    assert [a["text"] for a in w.on_table(210, _table(me_hp=270, me_max=925, enemies=enemies))] == [
        "back, low health, you are in the river"]
    w2 = Watcher()
    allies = [dict(hero="npc_dota_hero_axe", team="radiant", x=300, y=300, pid=2)]
    assert w2.on_table(210, _table(me_hp=270, me_max=925, enemies=enemies, allies=allies)) == []
    w3 = Watcher()
    far = [dict(hero="npc_dota_hero_lina", team="dire", x=3000, y=3000, lane="mid")]
    assert w3.on_table(210, _table(me_hp=270, me_max=925, enemies=far)) == []


def test_who_is_ahead_from_the_team_table():
    w = Watcher()
    rows = _table(enemies=[dict(hero="npc_dota_hero_lina", team="dire", x=0, y=0, net_worth=3000, kills=2, deaths=0, lane="mid")],
                  allies=[dict(hero="npc_dota_hero_axe", team="radiant", x=0, y=0, net_worth=4000, kills=1, deaths=3, pid=2)])
    text = w.who_is_ahead(rows)
    assert text.startswith("Radiant ahead by") and "most deaths: Axe (3)" in text


def test_timers_ship_off_and_marked_unverified():
    t = load_timers()
    assert t.get("enabled") is False and "UNVERIFIED" in str(t.get("status"))


def test_detectors_fire_on_the_scripted_match():
    w = Watcher()
    fired = []
    for s in morphling_mid_samples():
        for a in w.on_table(s["clock"], s["team"]):
            fired.append((a["t"], a["code"], a["text"]))
    codes = [c for _, c, _ in fired]
    assert "back_low_hp" in codes              # under 30% health from 3:30 with Lina near and no ally
    assert "back_side" in codes                # Sven and Mirana unseen 15 s from 8:21 on the enemy side
    assert "missing" in codes and "go" in codes   # P6 point 5: both scripted moments fire on the fixture
    assert next(t for t, c, _ in fired if c == "missing") == 568   # Lina unseen 8 s from 9:20
    assert next(t for t, c, _ in fired if c == "go") == 620        # Axe has Sven low in reach
    assert all(text.startswith(("back, ", "go, ")) or "missing" in text for _, _, text in fired)
    # P6 point 5: no coordinates or raw distances in any sentence; every line names the place
    assert all("x=" not in text and "y=" not in text and "within " not in text for _, _, text in fired)
    assert all(a.get("place") for s in morphling_mid_samples() for a in Watcher().on_table(s["clock"], s["team"]))
    # each detector at most once in 30 s
    last = {}
    for t, code, _ in fired:
        assert code not in last or t - last[code] >= 30
        last[code] = t
    # the low-health "back" fires at 3:55 (235), the first second the enemy mid is within 1,500 units
    assert next(t for t, c, _ in fired if c == "back_low_hp") == 235
    assert next(t for t, c, _ in fired if c == "back_side") == 500


def test_nothing_fires_while_he_is_dead():
    # P6 point 5: a dead hero gets no alerts (no "back" while dead)
    from mirx.dota.watcher import Watcher
    w = Watcher()
    rows = [
        {"player_id": 0, "team": "radiant", "hero": "npc_dota_hero_morphling", "alive": False,
         "x": 0, "y": 0, "health": 0, "max_health": 900, "lane": "mid"},
        {"player_id": 1, "team": "dire", "hero": "npc_dota_hero_lina", "alive": True, "visible": True,
         "x": 200, "y": 200, "health": 900, "max_health": 900, "lane": "mid"},
    ]
    for t in range(100, 140):
        assert w.on_table(float(t), rows) == []
