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
