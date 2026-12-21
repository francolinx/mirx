"""Fixes from the second real match (19 Dec, local lobby with Local Dev Script):
- the team feed had no x/y anywhere (GetLocation returned a userdata Vector), and live.py's killer
  lookup used r["x"] on a visible enemy row -> KeyError at the death; _prev never updated, so every
  later post raised too: samples stopped, the death was never recorded or reviewed, and the watcher
  raised KeyError on me["x"] every second (silent all match);
- both teams' bots post the table; the last one won and only filled its own team's net_worth;
- /deaths served the newest deaths.html on disk, i.e. the previous match's card, until a new card
  was written;
- the scoreboard and map tooltips showed npc_dota_hero_ names.
Pure Python, offline, no game, no network."""

from __future__ import annotations

import json
import pathlib
import sys
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota import bridge, death_page, gsi, memory  # noqa: E402
from mirx.dota.live import LiveMatch  # noqa: E402
from mirx.dota.watcher import Watcher  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402

import coach_page  # noqa: E402

GSI_TOKEN, BOT_TOKEN = "gsi-tok", "bot-tok"
HERO = "npc_dota_hero_morphling"


class FakeRouter:
    def call(self, kind, messages, **kw):
        return SimpleNamespace(text="back", prompt_tokens=10, completion_tokens=5, cost_usd=0.0001,
                               served_model="fake-auto")


def _review(window, facts):
    s = int(window["start_s"])
    return {"accepted": True, "review": {"what_happened": "You died in lane.",
                                         "moment": f"{s // 60}:{s % 60:02d}",
                                         "other_choices": ["Back off earlier."],
                                         "habit": "Watch your health."},
            "bad": [], "ms": 5, "served": "fake", "attempts": 1}


def _real_rows(deaths_me=0, alive_me=True):
    """The 19 Dec real-game feed shape: 10 rows, NO x/y anywhere, visible enemies without net_worth
    (older Lua) or with it (new Lua); one enemy unseen."""
    return [
        {"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True, "alive": alive_me,
         "level": 3, "kills": 0, "deaths": deaths_me, "assists": 0, "health": 500 if alive_me else 0,
         "max_health": 520, "net_worth": 900},
        {"player_id": 1, "team": "radiant", "hero": "npc_dota_hero_axe", "bot": True, "human": False,
         "alive": True, "level": 4, "kills": 0, "deaths": 0, "assists": 0, "health": 900, "max_health": 990,
         "net_worth": 1200},
        {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "bot": True, "human": False,
         "alive": True, "level": 4, "kills": 1, "deaths": 0, "assists": 0, "health": 760, "max_health": 780,
         "net_worth": 1500, "visible": True, "last_seen_s": None, "last_x": None, "last_y": None},
        {"player_id": 6, "team": "dire", "hero": "npc_dota_hero_earthshaker", "bot": True, "human": False,
         "alive": True, "level": 3, "kills": 0, "deaths": 0, "assists": 0, "health": 671, "max_health": 780,
         "visible": True, "last_seen_s": None, "last_x": None, "last_y": None},
        {"player_id": 7, "team": "dire", "hero": "npc_dota_hero_juggernaut", "bot": True, "human": False,
         "alive": True, "level": 3, "kills": 0, "deaths": 0, "assists": 0, "visible": False, "last_seen_s": 12.0,
         "last_x": None, "last_y": None},
    ]


def _post(clock, alive=True, deaths=0, matchid="real-1"):
    return {
        "map": {"clock_time": clock, "game_state": "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS", "matchid": matchid},
        "hero": {"name": HERO, "alive": alive, "health": 500 if alive else 0, "max_health": 520, "level": 3,
                 "mana": 200, "max_mana": 300, "xpos": 100 + clock, "ypos": 100, "respawn_seconds": 0 if alive else 8,
                 "buyback_cooldown": 0, "buyback_cost": 0},
        "player": {"team_name": "radiant", "player_slot": 0, "gold": 500, "gold_reliable": 300,
                   "gold_unreliable": 200, "kills": 0, "deaths": deaths, "assists": 0, "last_hits": 5, "denies": 0,
                   "gpm": 400, "xpm": 400},
        "abilities": {}, "items": {},
    }


def test_watcher_never_raises_when_rows_have_no_coordinates():
    w = Watcher()
    rows = _real_rows()
    # the enemy mid (only one with lane) unseen 9 s; nobody has x/y
    rows[2].update({"lane": "mid", "visible": False, "last_seen_s": 9.0})
    alerts = w.on_table(100, rows, HERO, "radiant")
    assert [a["code"] for a in alerts] == ["missing"]              # position-free detector still fires
    assert alerts[0]["place"] == "on the map" and "Drow Ranger missing" in alerts[0]["text"]
    # rows with his position but an enemy row without x/y: never raises, skips that enemy
    rows = _real_rows()
    rows[0].update({"x": 0, "y": 0, "health": 100, "max_health": 520})
    rows[2]["x"], rows[2]["y"] = 500, 500
    rows[2]["health"] = 100
    assert isinstance(w.on_table(101, rows, HERO, "radiant"), list)


def test_live_match_reviews_a_death_when_the_feed_has_no_x_y(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=_review).start()
    try:
        for t in range(0, 131):
            alive = not (120 <= t < 124)
            deaths = 1 if t >= 120 else 0
            live.on_team({"clock": t, "rows": _real_rows(deaths_me=deaths, alive_me=alive)})
            live.on_post(_post(t, alive=alive, deaths=deaths))
        end = time.time() + 10
        while time.time() < end and not live.deaths:
            time.sleep(0.05)
        assert live.tracebacks == [], live.tracebacks
        assert len(live.samples) == 131                                   # kept recording after the death
        lines = (tmp_path / "real-1" / "samples.jsonl").read_text(encoding="utf-8").splitlines()
        assert len(lines) == 131
        assert len(live.deaths) == 1
        card = live.deaths[0]
        assert card["death_t"] == 120 and card["accepted"] is True
        assert card["review"]["what_happened"] == "You died in lane."
        # the watcher saw the low-health / missing rows all match without raising
        assert all(not str(tb).startswith("watcher") for tb in live.tracebacks)
    finally:
        live.stop()


def _app(tmp_path):
    mem = memory.GameMemory(root=tmp_path)
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    router = FakeRouter()
    live = LiveMatch(router, led, root=tmp_path, memory=mem).start()
    store = gsi.StateStore(memory=mem, on_post=live.on_post)
    store.live = live
    strategist = bridge.Strategist(router, led, min_interval_s=5.0, task_id="dota-test")
    service = coach_page.CoachService(router, led, store, strategist)
    app = coach_page.build_app(GSI_TOKEN, BOT_TOKEN, service, store, strategist)
    return TestClient(app), live, tmp_path


def test_new_match_clears_the_previous_matches_death_card(tmp_path):
    old = tmp_path / "old-match"
    (old / "deaths").mkdir(parents=True)
    (old / "deaths.html").write_text(
        "<!doctype html><html><body><h1>Deaths - old-match</h1>"
        "<div class='card' id='death-1'><h2>Death 1 - 4:10</h2></div></body></html>", encoding="utf-8")
    (old / "deaths" / "1.json").write_text(json.dumps({"n": 1}), encoding="utf-8")
    client, live, root = _app(tmp_path)
    try:
        r = client.post(f"/gsi?token={GSI_TOKEN}", json=_post(30, matchid="new-match-2"))
        assert r.status_code == 200
        assert live.match_id == "new-match-2"
        assert live.deaths_html_path() is not None
        page = client.get("/deaths")
        assert page.status_code == 200
        assert "new-match-2" in page.text
        assert "Death 1 - 4:10" not in page.text and "old-match" not in page.text
        st = client.get("/status").json()
        assert st["deaths"] == [] and st["alerts"] == []
    finally:
        live.stop()


def test_scoreboard_and_map_tooltips_show_display_names(tmp_path):
    client, live, root = _app(tmp_path)
    try:
        r = client.post(f"/gsi?token={GSI_TOKEN}", json=_post(10))
        assert r.status_code == 200
        page = client.get("/").text
        assert "__HERO_NAMES__" not in page
        assert '"morphling": "Morphling"' in page and '"crystal_maiden": "Crystal Maiden"' in page
        assert "function heroName(" in page and "esc(heroName(r.hero))" in page
    finally:
        live.stop()
    rows = _real_rows()
    rows[1]["x"], rows[1]["y"] = 10, 20
    rows[2]["x"], rows[2]["y"] = 30, 40
    rows[0]["x"], rows[0]["y"] = 0, 0
    svg = death_page.mini_map_svg([{"clock": 10, "team": rows}], {"start_s": 0, "end_s": 20, "deaths": [10]},
                                  [], HERO, "radiant")
    assert "Axe (ally)" in svg and "Drow Ranger seen at" in svg
    assert "npc_dota_hero_" not in svg


def test_no_feed_death_facts_never_claim_no_enemy_was_near(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=_review).start()
    try:
        for t in range(0, 131):
            alive = not (120 <= t < 124)
            deaths = 1 if t >= 120 else 0
            live.on_post(_post(t, alive=alive, deaths=deaths))
        end = time.time() + 10
        while time.time() < end and not live.deaths:
            time.sleep(0.05)
        assert live.tracebacks == []
        card = live.deaths[0]
        f = card["facts"][0]
        assert f["killer"] == "not known (bot feed not connected)"
        assert f["no_enemy_near"] is False
        assert f["enemy_positions"] == "not available (bot feed not connected)"
        assert "no enemy hero near" not in json.dumps(card)
    finally:
        live.stop()


def test_his_own_row_gets_position_and_health_from_the_game_state_post(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=_review).start()
    try:
        rows = _real_rows()
        # the Dire bots' table won the race: his row is an unseen enemy, no health, no x/y
        rows[0] = {"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True,
                   "alive": True, "level": 3, "kills": 0, "deaths": 0, "assists": 0,
                   "visible": False, "last_seen_s": 3.0, "last_x": None, "last_y": None}
        live.on_team({"clock": 10, "rows": rows})
        live.on_post(_post(10))
        own = next(r for r in live.samples[-1]["team"] if r["player_id"] == 0)
        assert (own["x"], own["y"]) == (110, 100)
        assert own["health"] == 500 and own["max_health"] == 520
        assert live.tracebacks == []
    finally:
        live.stop()


def _radiant_view():
    """Radiant bot's table: Radiant ally rows complete, Dire rows are the unseen enemy view."""
    return [
        {"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True, "alive": True,
         "level": 1, "kills": 0, "deaths": 0, "assists": 0, "x": 110, "y": 100, "health": 500,
         "max_health": 520, "net_worth": 900},
        {"player_id": 1, "team": "radiant", "hero": "npc_dota_hero_axe", "bot": True, "human": False,
         "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0, "x": 120, "y": 130,
         "health": 900, "max_health": 990, "net_worth": 850},
        {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "bot": True, "human": False,
         "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0, "visible": False,
         "last_seen_s": 4.0, "last_x": None, "last_y": None},
    ]


def _dire_view():
    """Dire bot's table: Dire ally rows complete, Radiant rows are the unseen enemy view (no x/y)."""
    return [
        {"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True, "alive": True,
         "level": 1, "kills": 0, "deaths": 0, "assists": 0, "visible": False, "last_seen_s": None,
         "last_x": None, "last_y": None},
        {"player_id": 1, "team": "radiant", "hero": "npc_dota_hero_axe", "bot": True, "human": False,
         "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0, "visible": False,
         "last_seen_s": None, "last_x": None, "last_y": None},
        {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "bot": True, "human": False,
         "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0, "x": -5762, "y": 1813,
         "health": 645, "max_health": 645, "net_worth": 865},
    ]


def test_merge_team_tables_keeps_each_teams_own_view():
    from mirx.dota.live import merge_team_tables
    merged = merge_team_tables({"radiant": _radiant_view(), "dire": _dire_view()})
    by_id = {r["player_id"]: r for r in merged}
    assert [r["player_id"] for r in merged] == [0, 1, 5]
    # Radiant rows come from the Radiant table (complete ally stats), not Dire's unseen view
    assert by_id[0]["x"] == 110 and by_id[0]["health"] == 500 and by_id[0]["net_worth"] == 900
    assert by_id[1]["x"] == 120 and by_id[1]["net_worth"] == 850
    # Dire rows come from the Dire table (complete ally stats), not Radiant's unseen view
    assert by_id[5]["x"] == -5762 and by_id[5]["health"] == 645 and by_id[5]["net_worth"] == 865
    # a single old-shape table is passed through unchanged
    assert merge_team_tables({"unknown": _dire_view()}) == _dire_view()


def test_team_status_merges_both_tables_and_fills_his_row_from_the_post(tmp_path):
    client, live, root = _app(tmp_path)
    hdr = {"X-Bot-Token": BOT_TOKEN}
    try:
        client.post(f"/gsi?token={GSI_TOKEN}", json=_post(10))
        assert client.post("/team", json={"clock": 10, "rows": _radiant_view(), "poster_team": "radiant"},
                           headers=hdr).status_code == 200
        # the other team's table arrives second (used to replace the first and blank Radiant rows)
        assert client.post("/team", json={"clock": 10, "rows": _dire_view(), "poster_team": "dire"},
                           headers=hdr).status_code == 200
        st = client.get("/status").json()
        rows = {r["player_id"]: r for r in st["team"]["rows"]}
        assert rows[0]["x"] == 110 and rows[0]["health"] == 500 and rows[0]["net_worth"] == 900
        assert rows[1]["x"] == 120 and rows[1]["net_worth"] == 850
        assert rows[5]["x"] == -5762 and rows[5]["net_worth"] == 865
        # when both teams' tables list his row without position/health, the GSI post fills it
        client.post("/team", json={"clock": 11, "rows": _dire_view(), "poster_team": "dire"}, headers=hdr)
        client.post("/team", json={"clock": 11, "rows": _dire_view(), "poster_team": "radiant"}, headers=hdr)
        st2 = client.get("/status").json()
        own = next(r for r in st2["team"]["rows"] if r["player_id"] == 0)
        assert (own["x"], own["y"]) == (110, 100)
        assert own["health"] == 500 and own["max_health"] == 520
    finally:
        live.stop()


def test_merged_enemy_rows_carry_our_sides_visibility_not_the_enemy_teams_own_view():
    from mirx.dota.live import clean_team_row, merge_team_tables
    rad = [
        {"player_id": 0, "team": "radiant", "hero": HERO, "human": True, "alive": True, "x": 10, "y": 10,
         "health": 500, "max_health": 520, "net_worth": 900},
        {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "alive": True,
         "visible": True, "x": 700, "y": 700, "health": 300, "max_health": 780, "last_seen_s": None,
         "last_x": None, "last_y": None},
        {"player_id": 6, "team": "dire", "hero": "npc_dota_hero_earthshaker", "alive": True,
         "visible": False, "last_seen_s": 12.0, "last_x": 500, "last_y": 400},
    ]
    dire = [
        {"player_id": 0, "team": "radiant", "hero": HERO, "human": True, "alive": True, "visible": False,
         "last_seen_s": None, "last_x": None, "last_y": None},
        {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "alive": True, "x": -5762,
         "y": 1813, "health": 645, "max_health": 645, "net_worth": 865},
        {"player_id": 6, "team": "dire", "hero": "npc_dota_hero_earthshaker", "alive": True, "x": -1,
         "y": 2, "health": 600, "max_health": 640, "net_worth": 700},
    ]
    merged = {r["player_id"]: r for r in merge_team_tables({"radiant": rad, "dire": dire}, side="radiant")}
    # enemy rows keep the Dire own-team stats but take visibility from the Radiant (our side) table
    assert merged[5]["x"] == -5762 and merged[5]["net_worth"] == 865
    assert merged[5]["visible"] is True
    assert merged[6]["visible"] is False and merged[6]["last_seen_s"] == 12.0 and merged[6]["last_x"] == 500
    # our own rows are always visible to us
    assert merged[0]["visible"] is True and merged[0]["x"] == 10
    # GetNetWorth() = -1 for enemy units is dropped instead of shown
    assert "net_worth" not in clean_team_row({"player_id": 1, "team": "radiant", "net_worth": -1})


def test_unseen_enemy_at_death_means_killer_is_not_known(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=_review).start()
    try:
        for t in range(0, 131):
            alive = not (120 <= t < 124)
            deaths = 1 if t >= 120 else 0
            rows = _real_rows(deaths_me=deaths, alive_me=alive)
            rows[0].update({"x": 100 + t, "y": 100, "health": 500 if alive else 0})
            rows[2].update({"visible": True, "x": 9000, "y": 9000, "health": 500})
            rows[3].update({"visible": False, "last_seen_s": 20.0, "last_x": 0, "last_y": 0})
            live.on_team({"clock": t, "rows": rows})
            live.on_post(_post(t, alive=alive, deaths=deaths))
        end = time.time() + 10
        while time.time() < end and not live.deaths:
            time.sleep(0.05)
        f = live.deaths[0]["facts"][0]
        assert f["killer"] == "not known (enemy heroes unseen)"
        assert f["no_enemy_near"] is False
        assert "no enemy hero near" not in json.dumps(live.deaths[0])
    finally:
        live.stop()


def test_watcher_does_not_call_a_dead_enemy_missing():
    w = Watcher()
    rows = _real_rows()
    rows[0].update({"x": 0, "y": 0, "health": 500, "max_health": 520})
    rows[2].update({"lane": "mid", "visible": False, "last_seen_s": 12.0, "alive": False})
    assert w.on_table(100, rows, HERO, "radiant") == []


def _kill_lag_samples(death_t=84, kill_rise_at=85, near=True, unseen_other=True):
    """Real match 9156063804 shape: the death event lands at clock 84 while the enemy mid (Nevermore)
    stands 281 away, and his kill counter goes 0 -> 1 only at clock 85. Another enemy (Mirana) is
    unseen far away."""
    samples = []
    for t in range(death_t - 3, death_t + 4):
        alive = t < death_t
        nevermore_kills = 1 if t >= kill_rise_at else 0
        rows = [
            {"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True, "alive": alive,
             "level": 1, "kills": 0, "deaths": 0 if alive else 1, "assists": 0,
             "health": 520 if alive else 0, "max_health": 520, "net_worth": 600,
             "x": 1305, "y": 631, "visible": True},
            {"player_id": 9, "team": "dire", "hero": "npc_dota_hero_nevermore", "bot": True, "human": False,
             "alive": True, "level": 2, "kills": nevermore_kills, "deaths": 0, "assists": 0,
             "health": 620, "max_health": 620, "net_worth": 700, "visible": True,
             "x": 1026 if near else 6000, "y": 672 if near else 6000, "last_seen_s": None},
            {"player_id": 8, "team": "dire", "hero": "npc_dota_hero_mirana", "bot": True, "human": False,
             "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0,
             "health": 560, "max_health": 560, "net_worth": 600, "visible": not unseen_other,
             "x": 6181, "y": -3912, "last_seen_s": 0.4 if unseen_other else None},
        ]
        samples.append({
            "clock": t, "team": rows,
            "events": [{"type": "death"}] if t == death_t else [],
            "player": {"hero": {"name": HERO, "alive": alive, "health": 520 if alive else 0,
                                "max_health": 520, "mana": 303, "max_mana": 303},
                       "player": {"team_name": "radiant", "player_slot": 0, "gold": 822, "deaths": 0 if alive else 1},
                       "items": {}, "abilities": {}},
        })
    return samples


def test_killer_named_when_the_kill_counter_rises_the_second_after_the_death():
    from mirx.dota.deaths import compute_deaths
    f = compute_deaths(_kill_lag_samples(kill_rise_at=85))[0]["facts"][0]
    assert f["death_t"] == 84
    assert f["killer"] == "npc_dota_hero_nevermore" and f["no_enemy_near"] is False


def test_killer_not_named_when_no_enemy_kill_counter_rises():
    from mirx.dota.deaths import compute_deaths
    f = compute_deaths(_kill_lag_samples(kill_rise_at=999))[0]["facts"][0]
    # Mirana is unseen at the death, so the coach cannot claim nobody was near
    assert f["killer"] == "not known (enemy heroes unseen)" and f["no_enemy_near"] is False
    # all enemies visible and no kill rose: no enemy hero near
    f2 = compute_deaths(_kill_lag_samples(kill_rise_at=999, unseen_other=False))[0]["facts"][0]
    assert f2["killer"] == "no enemy hero near" and f2["no_enemy_near"] is True


def _feed_rows(clock, me=(0, 0), enemies=()):
    """Real-feed shape: no lane field on any row."""
    rows = [{"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True, "alive": True,
             "level": 1, "kills": 0, "deaths": 0, "assists": 0, "health": 520, "max_health": 520,
             "x": me[0], "y": me[1], "visible": True}]
    for i, e in enumerate(enemies):
        rows.append({"player_id": 5 + i, "team": "dire", "hero": e["hero"], "bot": True, "human": False,
                     "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0,
                     "health": 600, "max_health": 600, "visible": e.get("visible", True),
                     "x": e.get("x"), "y": e.get("y"), "last_seen_s": e.get("last_seen_s")})
    return rows


def test_watcher_does_not_call_a_fogged_pre_horn_enemy_the_mid():
    # match 9156063804 at clock 6: Earthshaker unseen 8.5 s with a fogged position on the diagonal
    # (he went bot) while the real mid, Shadow Fiend, was elsewhere. No missing alert before an
    # enemy has actually been seen in mid.
    w = Watcher()
    enemies = [dict(hero="npc_dota_hero_earthshaker", visible=False, last_seen_s=8.5, x=4408, y=4357),
               dict(hero="npc_dota_hero_nevermore", visible=False, last_seen_s=6.0, x=-2173, y=78)]
    assert w.on_table(6, _feed_rows(6, me=(-7104, -6088), enemies=enemies)) == []
    # after two visible mid sightings of Shadow Fiend he is the enemy mid and the alert names him
    w2 = Watcher()
    for t in (10, 11):
        w2.on_table(t, _feed_rows(t, enemies=[
            dict(hero="npc_dota_hero_earthshaker", visible=True, x=6061, y=-1399),
            dict(hero="npc_dota_hero_nevermore", visible=True, x=900 + t, y=800 + t)]))
    alerts = w2.on_table(40, _feed_rows(40, enemies=[
        dict(hero="npc_dota_hero_earthshaker", visible=False, last_seen_s=20.0, x=6061, y=-1399),
        dict(hero="npc_dota_hero_nevermore", visible=False, last_seen_s=29.0, x=1000, y=-600)]))
    assert [a["text"] for a in alerts] == ["Nevermore missing, you are in the river"]


TOWERS = [
    {"team": "radiant", "tier": "tier1", "lane": "top", "x": -6400, "y": -6000},
    {"team": "radiant", "tier": "tier1", "lane": "mid", "x": -1200, "y": -1200},
    {"team": "radiant", "tier": "tier1", "lane": "bot", "x": -6000, "y": -6400},
    {"team": "dire", "tier": "tier1", "lane": "top", "x": 6000, "y": 6400},
    {"team": "dire", "tier": "tier1", "lane": "mid", "x": 1200, "y": 1200},
    {"team": "dire", "tier": "tier1", "lane": "bot", "x": 6400, "y": 6000},
]


def test_place_is_named_from_the_nearest_tower_landmark():
    from mirx.dota.deaths import place_name
    # death at clock 84 of match 9156063804 was at (1305, 631): 330 from the enemy mid tier-1 tower
    assert place_name(1305, 631, side="radiant", towers=TOWERS) == "under the enemy mid tier-1 tower"
    assert place_name(-1300, -1100, side="radiant", towers=TOWERS) == "under our mid tier-1 tower"
    assert place_name(-6500, -6300, side="radiant", towers=TOWERS) == "under our top tier-1 tower"
    # the same spot for a Dire player: Radiant towers are the enemy's
    assert place_name(-1300, -1100, side="dire", towers=TOWERS) == "under the enemy mid tier-1 tower"
    # far from every tower: no landmark name, the caller falls back to the zone table
    assert place_name(0, 3000, side="radiant", towers=TOWERS) is None
    assert place_name(1305, 631, side="radiant", towers=None) is None


def test_death_facts_carry_the_tower_place_and_the_zone():
    from mirx.dota.deaths import compute_deaths
    samples = _kill_lag_samples(kill_rise_at=85)
    for s in samples:
        s["team"][0]["x"], s["team"][0]["y"] = 1305, 631
    f = compute_deaths(samples, towers=TOWERS)[0]["facts"][0]
    assert f["place"] == "under the enemy mid tier-1 tower"
    assert f["zone"] == "enemy side of mid"                 # kept as the fallback name
    f_no_towers = compute_deaths(samples)[0]["facts"][0]
    assert f_no_towers["place"] is None and f_no_towers["zone"] == "enemy side of mid"


def test_team_post_towers_are_stored_and_bad_ones_dropped(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=_review).start()
    try:
        live.on_team({"clock": 10, "poster_team": "radiant", "rows": _real_rows(),
                      "towers": TOWERS + [{"team": "neutral", "tier": "tier1", "lane": "mid", "x": 1, "y": 1},
                                          {"team": "dire", "tier": "tier1", "lane": "mid", "x": "x", "y": 1}]})
        assert live.towers == TOWERS
        # a later post without towers keeps the landmarks
        live.on_team({"clock": 11, "poster_team": "radiant", "rows": _real_rows()})
        assert live.towers == TOWERS
    finally:
        live.stop()


def test_death_card_shows_the_tower_place_when_present(tmp_path):
    from mirx.dota.death_page import facts_html
    from mirx.dota.deaths import compute_deaths
    samples = _kill_lag_samples(kill_rise_at=85)
    for s in samples:
        s["team"][0]["x"], s["team"][0]["y"] = 1305, 631
    f = compute_deaths(samples, towers=TOWERS)[0]["facts"][0]
    html = facts_html(f)
    assert "under the enemy mid tier-1 tower" in html and "nearest tower landmark" in html
    assert "zone table approximate" not in html
    f2 = dict(f, place=None)
    html2 = facts_html(f2)
    assert "enemy side of mid" in html2 and "zone table approximate" in html2


def test_item_tips_are_logged_per_match_for_the_audit(tmp_path):
    from mirx.dota.item_coach import live_facts, sample_summary, validate_item_tip
    summary = sample_summary()
    facts = live_facts(300, 600, [], summary=summary)
    item_key = next(iter(facts["allowed_items"]))
    name = facts["allowed_items"][item_key]["name"]
    text = f"Consider {name}."
    assert validate_item_tip(text, facts)[0]

    class TipRouter:
        def call(self, kind, messages, **kw):
            return SimpleNamespace(text=text, prompt_tokens=10, completion_tokens=5, cost_usd=0.0001,
                                   served_model="fake-auto")

    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(TipRouter(), led, root=tmp_path, reviewer=_review).start()
    live._summary = summary
    live.match_dir = tmp_path / "m1"
    live.match_id = "m1"
    post = _post(300)
    post["player"]["gold"] = 600
    live._do_coach(300, post, _real_rows())
    assert len(live.item_tips) == 1
    assert live.status()["item_tips"][0]["item"] == item_key
    # the match folder keeps the tips for the audit
    files = list(tmp_path.rglob("item_tips.jsonl"))
    assert len(files) == 1
    row = json.loads(files[0].read_text(encoding="utf-8").splitlines()[0])
    assert row["item"] == item_key and row["gold"] == 600 and row["clock"] == 300


def test_creep_feed_route_stores_the_feed_and_drops_bad_rows(tmp_path):
    client, live, root = _app(tmp_path)
    try:
        bad = client.post("/creeps", json={"clock": 1, "hero": {}, "creeps": []}, headers={"X-Bot-Token": "wrong"})
        assert bad.status_code == 403
        body = {"clock": 12.3, "hero": {"x": 100, "y": 200, "health": 500, "max_health": 520,
                                        "attack_damage": 60, "attack_range": 500, "attack_point": 0.3,
                                        "seconds_per_attack": 1.5, "projectile_speed": 1150},
                "creeps": [{"side": "enemy", "x": 300, "y": 200, "health": 40, "max_health": 550, "dist": 200,
                            "kill_now": True, "incoming": 60, "unit": "npc_dota_creep_badguys_melee"},
                           {"side": "nobody", "x": 1, "y": 1, "health": 5},
                           {"side": "ally", "x": "x", "y": 1, "health": 5}]}
        r = client.post("/creeps", json=body, headers={"X-Bot-Token": BOT_TOKEN})
        assert r.status_code == 200 and r.json() == {"ok": True, "creeps": 1}
        st = client.get("/status").json()
        assert st["creeps"]["clock"] == 12.3 and st["creeps"]["hero"]["attack_damage"] == 60
        assert len(st["creeps"]["creeps"]) == 1 and st["creeps"]["creeps"][0]["kill_now"] is True
        assert st["creeps_age_s"] is not None and st["creeps_age_s"] < 5
        assert live.creeps_fresh()
    finally:
        live.stop()


def test_hands_act_only_while_the_bot_feed_is_fresh(tmp_path):
    sent = []
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    bind = {"ability_keys": {"morphling_waveform": "q", "morphling_adaptive_strike_agi": "w",
                             "morphling_morph": "e", "morphling_replicate": "r"}, "ctrl_key": "ctrl"}
    live = LiveMatch(None, led, root=tmp_path, reviewer=_review,
                     hands_sender=lambda events: sent.append(events) or len(events),
                     skill_order=["morphling_waveform", "morphling_adaptive_strike_agi"],
                     build_parts=[]).start()
    live.hands.bindings = bind
    live.set_hands_mode("assist")
    post = _post(10)
    post["hero"]["level"] = 1
    post["abilities"] = {"a": {"name": "morphling_waveform", "level": 0},
                         "b": {"name": "morphling_adaptive_strike_agi", "level": 0}}
    live.on_post(post)                                  # no team feed yet: the hands must stay off
    end = time.time() + 1.0
    while time.time() < end and live.hands_status()["skipped_not_fresh"] == 0:
        time.sleep(0.02)
    assert sent == [] and live.hands_status()["skipped_not_fresh"] >= 1
    # the bot feed arrives: now the same post spends the starting point
    live.on_team({"clock": 10, "poster_team": "radiant", "rows": _real_rows()})
    live.on_post(post)
    end = time.time() + 2.0
    while time.time() < end and len(sent) < 2:
        time.sleep(0.02)
    # first the camera lock (console), then the skill point
    assert any(e.get("key") == "\\" for e in sent[0]) and any(e.get("key") == "enter" for e in sent[0])
    assert sent[1] == [{"keys": ["ctrl", "q"]}]
    acts = live.hands_status()["actions"]
    assert acts[-1]["sent"] is True and acts[-1]["kind"] == "combo" and acts[-1]["ms_to_sent"] >= 0
    assert any(a["kind"] == "camera" and a["sent"] for a in acts)
    # the switch: off stops the hands, an unknown mode is refused
    assert live.set_hands_mode("off") == "off" and live.set_hands_mode("fast") is None


def test_hands_switch_route(tmp_path):
    client, live, root = _app(tmp_path)
    try:
        bad = client.post("/hands", json={"mode": "fast"})
        assert bad.status_code == 400
        ok = client.post("/hands", json={"mode": "assist"})
        assert ok.status_code == 200 and ok.json() == {"ok": True, "mode": "assist"}
        st = client.get("/status").json()
        assert st["hands"]["mode"] == "assist" and "actions" in st["hands"]
        assert client.post("/hands", json={"mode": "off"}).json()["mode"] == "off"
    finally:
        live.stop()


def test_path_less_creep_post_goes_to_the_creep_feed_not_the_strategist(tmp_path):
    client, live, root = _app(tmp_path)
    try:
        before = client.get("/stats", headers={"X-Bot-Token": BOT_TOKEN}).json()["requests"]
        body = {"kind": "creeps", "token": BOT_TOKEN, "clock": 5.0,
                "hero": {"x": 1, "y": 2, "attack_damage": 50},
                "creeps": [{"side": "enemy", "x": 10, "y": 20, "health": 30, "kill_now": True}]}
        r = client.post("/", json=body)
        assert r.status_code == 200 and r.json() == {"ok": True, "creeps": 1}
        assert client.get("/stats", headers={"X-Bot-Token": BOT_TOKEN}).json()["requests"] == before
        assert live.creeps["creeps"][0]["kill_now"] is True
    finally:
        live.stop()
