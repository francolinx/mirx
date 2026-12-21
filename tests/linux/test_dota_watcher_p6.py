"""P6 point 5: watcher explain lines carry no coordinates, and the model never sees them."""

from __future__ import annotations

import json
from types import SimpleNamespace

from mirx.dota import watcher as W


class FakeRouter:
    def __init__(self, reply):
        self.reply = reply
        self.messages = None

    def call(self, kind, messages, **kw):
        self.messages = messages
        return SimpleNamespace(text=self.reply, prompt_tokens=50, completion_tokens=10,
                               cost_usd=0.0001, served_model="m-auto")


ROWS = [
    {"player_id": 0, "team": "radiant", "hero": "npc_dota_hero_morphling", "alive": True, "level": 8,
     "x": 100, "y": 200, "health": 300, "max_health": 900, "kills": 0, "deaths": 1, "assists": 0,
     "net_worth": 1200, "visible": True, "last_seen_s": None, "last_x": None, "last_y": None},
    {"player_id": 1, "team": "dire", "hero": "npc_dota_hero_lina", "alive": True, "level": 10,
     "x": 1401, "y": 1101, "health": 900, "max_health": 900, "kills": 2, "deaths": 0, "assists": 0,
     "net_worth": 3000, "visible": True, "last_seen_s": None, "last_x": None, "last_y": None},
]
ALERT = {"t": 700, "code": "back_low_hp", "text": "back"}


def test_explain_payload_has_no_coordinates_and_coordinate_lines_are_rejected():
    r = FakeRouter("Lina at 1401,1101 is closing on you; back off.")
    out = W.explain_alert(r, ALERT, ROWS)
    assert out["accepted"] is False and out["line"] is None
    payload = json.loads(r.messages[1]["content"])
    for row in payload["team"]:
        for k in ("x", "y", "last_x", "last_y"):
            assert k not in row
    r2 = FakeRouter("Lina level 10 is nearby; back off and heal.")
    out2 = W.explain_alert(r2, ALERT, ROWS)
    assert out2["accepted"] is True and "1401" not in out2["line"]


def test_explain_rejects_a_hero_that_is_not_in_the_rows():
    out = W.explain_alert(FakeRouter("Sven is nearby; back off."), ALERT, ROWS)
    assert out["accepted"] is False and any("Sven" in b for b in out["bad"])
    out2 = W.explain_alert(FakeRouter("Lina is nearby; back off and heal."), ALERT, ROWS)
    assert out2["accepted"] is True
