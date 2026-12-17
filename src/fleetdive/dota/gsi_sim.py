"""Synthetic GSI match posts for tests and demos (no game needed)."""

from __future__ import annotations

import json
import urllib.request

HERO = "npc_dota_hero_void_spirit"
ITEMS = ["item_tango", "item_branches", "item_magic_stick", "item_boots", "item_blink", "item_black_king_bar"]


def post(clock: int, gold: int, level: int, alive: bool = True, deaths: int = 0, kills: int = 0,
         item_count: int = 3, health: int = 600, last_hits: int = 10, events: list | None = None,
         hero: str = HERO) -> dict:
    """One GSI-shaped post."""
    items = {f"slot{i}": {"name": name} for i, name in enumerate(ITEMS[:item_count])}
    items["slot_neutral"] = {"name": "item_none"}
    abilities = {f"ability{i}": {"name": n, "level": 1} for i, n in enumerate(
        ["void_spirit_dissimilate", "void_spirit_aether_remnant", "void_spirit_resonant_pulse"])}
    return {
        "map": {"clock_time": clock, "game_state": "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS",
                "matchid": "sim-1"},
        "hero": {"name": hero, "level": level, "alive": alive, "health": health if alive else 0,
                 "max_health": 900, "mana": 300, "mana_max": 400},
        "player": {"gold": gold, "kills": kills, "deaths": deaths, "assists": 1, "last_hits": last_hits,
                   "gpm": round(gold / max(clock / 60, 1)), "xpm": 400, "team_name": "radiant"},
        "items": items,
        "abilities": abilities,
        "events": events or [],
    }


def synthetic_match() -> list[dict]:
    """A short made-up lane phase: farm, a death, an item completion, a gold swing."""
    posts = [
        post(0, 600, 1, item_count=1, last_hits=0),
        post(30, 900, 2, item_count=2, last_hits=4),
        post(60, 1300, 3, item_count=3, last_hits=9),
        post(90, 1500, 4, alive=False, deaths=1, item_count=3, last_hits=14),
        post(120, 1100, 4, deaths=1, item_count=3, last_hits=18),
        post(150, 2600, 5, deaths=1, item_count=4, last_hits=25),     # +1500 gold swing: bought boots
        post(180, 2900, 6, deaths=1, item_count=5, last_hits=31),     # completed Blink
        post(240, 3400, 7, deaths=1, kills=1, item_count=5, last_hits=40),
    ]
    return posts


def replay(posts: list[dict], url: str, token: str, delay: float = 0.0) -> list[dict]:
    """POST each synthetic state to a running receiver; returns the receiver's rolling state each time."""
    out = []
    for p in posts:
        req = urllib.request.Request(f"{url.rstrip('/')}/gsi?token={token}", method="POST",
                                     data=json.dumps(p).encode(), headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=5) as r:
            out.append(json.loads(r.read().decode()))
        if delay:
            import time
            time.sleep(delay)
    return out
