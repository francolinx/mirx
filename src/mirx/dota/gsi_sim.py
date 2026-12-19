"""Synthetic GSI match posts for tests and demos (no game needed)."""

from __future__ import annotations

import json
import urllib.request

HERO = "npc_dota_hero_void_spirit"
ITEMS = ["item_tango", "item_branches", "item_magic_stick", "item_boots", "item_blink", "item_black_king_bar"]
HEROES = [HERO, "npc_dota_hero_axe", "npc_dota_hero_lina", "npc_dota_hero_sven", "npc_dota_hero_mirana",
          "npc_dota_hero_juggernaut", "npc_dota_hero_crystal_maiden", "npc_dota_hero_drow_ranger",
          "npc_dota_hero_earthshaker", "npc_dota_hero_nevermore"]
SLOTS = [0, 1, 2, 3, 4, 128, 129, 130, 131, 132]


def post(clock: int, gold: int, level: int, alive: bool = True, deaths: int = 0, kills: int = 0,
         item_count: int = 3, health: int = 600, last_hits: int = 10, events: list | None = None,
         hero: str = HERO, shape: str = "player") -> dict:
    """One GSI-shaped post: `player` shape (playing) or `spectator` shape (all ten players)."""
    if shape == "spectator":
        return spectator_post(clock, gold, level, alive=alive, deaths=deaths, kills=kills,
                              item_count=item_count, health=health, last_hits=last_hits,
                              events=events, hero=hero)
    items = {f"slot{i}": {"name": name} for i, name in enumerate(ITEMS[:item_count])}
    items["slot_neutral"] = {"name": "item_none"}
    abilities = {f"ability{i}": {"name": n, "level": 1 + clock // 120} for i, n in enumerate(
        ["void_spirit_dissimilate", "void_spirit_aether_remnant", "void_spirit_resonant_pulse"])}
    return {
        "map": {"clock_time": clock, "game_state": "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS",
                "matchid": "sim-1"},
        "hero": {"name": hero, "level": level, "alive": alive, "health": health if alive else 0,
                 "max_health": 900, "mana": 300, "mana_max": 400},
        "player": {"player_slot": 0, "gold": gold, "kills": kills, "deaths": deaths, "assists": 1,
                   "last_hits": last_hits, "gpm": round(gold / max(clock / 60, 1)), "xpm": 400,
                   "team_name": "radiant"},
        "items": items,
        "abilities": abilities,
        "events": events or [],
    }


def spectator_post(clock: int, gold: int, level: int, alive: bool = True, deaths: int = 0, kills: int = 0,
                   item_count: int = 3, health: int = 600, last_hits: int = 10,
                   events: list | None = None, hero: str = HERO) -> dict:
    """GSI spectator shape: `allplayers` with all ten players (player 0 is the same hero as `post`)."""
    allplayers = {}
    for i, (slot, h) in enumerate(zip(SLOTS, HEROES)):
        n = max(0, item_count - (i % 3)) if i else item_count
        items = {f"slot{j}": {"name": name} for j, name in enumerate(ITEMS[:min(6, n)])}
        items["slot_neutral"] = {"name": "item_none"}
        abilities = {f"ability{j}": {"name": f"ability_{j}", "level": max(0, min(4, 1 + clock // 120 - (i % 2)))}
                     for j in range(2)}
        allplayers[str(i)] = {
            "player_slot": slot,
            "name": "Player" if i == 0 else f"Player {i}",
            "hero": h if i == 0 else HEROES[i],
            "gold": max(0, gold - i * 150),
            "kills": max(0, kills - (1 if i in (2, 5) and kills > 0 else 0)),
            "deaths": (deaths + (1 if i == 2 and deaths > 0 else 0)),
            "assists": i % 4,
            "last_hits": max(0, last_hits - i),
            "denies": i,
            "gpm": round(max(0, gold - i * 150) / max(clock / 60, 1)),
            "xpm": 400 - i * 10,
            "level": max(1, level - (i % 3)),
            "items": items,
            "abilities": abilities,
            "xpos": 1000 + i * 100,
            "ypos": 500 + i * 10,
        }
    return {
        "map": {"clock_time": clock, "game_state": "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS",
                "matchid": "sim-1"},
        "allplayers": allplayers,
        "events": events or [],
    }


def synthetic_spectator_match() -> list[dict]:
    """A short made-up spectator match: ten players, item gains, a death with position, a kill,
    an ability level-up and a buyback event."""
    posts = []
    for clock, item_count, deaths, kills in [(0, 1, 0, 0), (30, 2, 0, 0), (60, 3, 0, 0),
                                             (90, 3, 1, 0), (120, 4, 1, 0), (150, 4, 1, 0),
                                             (180, 5, 1, 1), (240, 5, 1, 1)]:
        events = [{"buyback_log": {"time": 180, "playerid": 0}}] if clock == 180 else []
        posts.append(spectator_post(clock, 600 + clock * 12, 1 + clock // 30,
                                    alive=deaths == 0, deaths=deaths, kills=kills,
                                    item_count=item_count, last_hits=clock // 6, events=events))
    return posts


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
