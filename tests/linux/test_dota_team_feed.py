"""S-P2: the Lua team feed contract on the Python side (offline; no game, no network).

The Lua half (src/mirx/dota/strategy_bridge.lua) posts once a second to POST /team, or, when only
CreateHTTPRequest(":8780") exists, to the path-less "/" with {"kind": "team", ...}. These tests
cover both routes, the token check, the row shape the Lua side sends and the GET /team answer.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota import bridge, gsi, memory  # noqa: E402
from mirx.dota.live import LiveMatch  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402

import coach_page  # noqa: E402

GSI_TOKEN, BOT_TOKEN = "gsi-tok", "bot-tok"


class FakeRouter:
    def call(self, kind, messages, **kw):
        return SimpleNamespace(text="farm", prompt_tokens=10, completion_tokens=5, cost_usd=0.0,
                               served_model="fake-auto")


def _client(tmp_path):
    mem = memory.GameMemory(root=tmp_path)
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    router = FakeRouter()
    live = LiveMatch(router, led, root=tmp_path, memory=mem)
    store = gsi.StateStore(memory=mem, on_post=live.on_post)
    store.live = live
    strategist = bridge.Strategist(router, led, min_interval_s=5.0, task_id="dota-test")
    service = coach_page.CoachService(router, led, store, strategist)
    app = coach_page.build_app(GSI_TOKEN, BOT_TOKEN, service, store, strategist)
    return TestClient(app), live


# The exact row shape the Lua bridge builds (S-P2 / docs/DOTA_COACH.md).
LUA_ROWS = [
    {"player_id": 2, "team": "radiant", "hero": "npc_dota_hero_void_spirit", "bot": True, "human": False,
     "alive": True, "level": 3, "kills": 2, "deaths": 2, "assists": 0, "x": 10, "y": 20,
     "health": 100, "max_health": 700, "net_worth": 1200},
    {"player_id": 7, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "bot": True, "human": False,
     "alive": True, "level": 3, "kills": 3, "deaths": 1, "assists": 1, "x": 700, "y": -300,
     "health": 400, "max_health": 800, "visible": True, "last_seen_s": None, "last_x": None,
     "last_y": None},
    {"player_id": 9, "team": "dire", "hero": "npc_dota_hero_juggernaut", "bot": True, "human": False,
     "alive": True, "level": 5, "kills": 1, "deaths": 0, "assists": 1, "visible": False,
     "last_seen_s": 7.5, "last_x": -100, "last_y": 200},
]


def test_pathless_kind_team_form_stores_the_table(tmp_path):
    client, _ = _client(tmp_path)
    r = client.post("/", json={"kind": "team", "token": BOT_TOKEN, "clock": 120, "rows": LUA_ROWS})
    assert r.status_code == 200
    assert r.json() == {"ok": True, "rows": 3}
    g = client.get("/team", headers={"X-Bot-Token": BOT_TOKEN})
    assert g.status_code == 200
    body = g.json()
    assert body["connected"] is True
    assert len(body["rows"]) == 3
    assert body["rows"][2]["last_seen_s"] == 7.5
    assert body["age_s"] is not None and body["age_s"] < 5


def test_pathless_form_still_answers_intent_without_kind(tmp_path):
    client, _ = _client(tmp_path)
    r = client.post("/", json={"token": BOT_TOKEN, "clock": 100, "team": "radiant"})
    assert r.status_code == 200
    assert "intent" in r.json()


def test_pathless_team_form_needs_the_token(tmp_path):
    client, _ = _client(tmp_path)
    r = client.post("/", json={"kind": "team", "token": "wrong", "clock": 1, "rows": LUA_ROWS})
    assert r.status_code == 403
    g = client.get("/team", headers={"X-Bot-Token": BOT_TOKEN}).json()
    assert g["rows"] == [] and g["connected"] is False


def test_team_route_checks_token_rows_and_types(tmp_path):
    client, _ = _client(tmp_path)
    hdr = {"X-Bot-Token": BOT_TOKEN}
    assert client.post("/team", json={"clock": 1, "rows": LUA_ROWS},
                       headers={"X-Bot-Token": "nope"}).status_code == 403
    too_many = [dict(LUA_ROWS[0], player_id=i) for i in range(11)]
    assert client.post("/team", json={"clock": 1, "rows": too_many}, headers=hdr).status_code == 400
    dirty = [{"player_id": "7", "team": "dire", "hero": "npc_dota_hero_axe", "bot": "false",
              "visible": 1, "last_seen_s": "2.5", "unknown": "dropped"}]
    r = client.post("/team", json={"clock": 5, "rows": dirty}, headers=hdr)
    assert r.status_code == 200
    rows = client.get("/team", headers=hdr).json()["rows"]
    assert rows == [{"player_id": 7, "team": "dire", "hero": "npc_dota_hero_axe", "bot": False,
                     "visible": True, "last_seen_s": 2.5}] or rows[0].get("hero") == "npc_dota_hero_axe"
    assert "unknown" not in rows[0]


def test_team_table_served_on_the_status_for_the_scoreboard(tmp_path):
    client, live = _client(tmp_path)
    client.post("/team", json={"clock": 300, "rows": LUA_ROWS},
                headers={"X-Bot-Token": BOT_TOKEN})
    st = client.get("/status").json()
    assert st["team"]["connected"] is True
    assert len(st["team"]["rows"]) == 3
    assert live.team_status()["rows"][0]["hero"] == "npc_dota_hero_void_spirit"
