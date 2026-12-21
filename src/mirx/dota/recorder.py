"""S-P3 (P5, simulator only): one line a second - the match recorder.

runs/dota/<match>/samples.jsonl: one line a second with the game clock and the wall clock. From the
game state: the player's x, y, health, max health, mana, level, gold (reliable and unreliable), last hits,
denies, alive, respawn seconds, buyback, every ability with level, cooldown and can-cast, every item
slot including the teleport slot and the neutral slot with cooldown and charges. Plus the latest team
table. A missing field never raises. A 40-minute match stays under 20 MB (about 1 KB a line).

The GSI config scripts/linux/dota_start.py writes asks for provider, map, player, hero, items,
abilities and events with throttle 0.1 s (10 posts a second), so every section this recorder reads
arrives at least twice a second; --apply does not need to be run again for it.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .deaths import player_id_from_slot

HERO = "npc_dota_hero_morphling"
TELEPORT_SLOTS = ("teleport0", "slot6", "slot7", "slot8", "slot9")
NEUTRAL_SLOTS = ("neutral0", "slot_neutral", "neutral")


def _team_table_for(team_table: list[dict] | None) -> list[dict]:
    return list(team_table or [])


def sample_from_state(clock: int | float | None, wall: float | None, post: dict | None,
                      team_table: list[dict] | None = None) -> dict:
    """One recorder line from a GSI player-shape post and the latest team table. Never raises."""
    post = post if isinstance(post, dict) else {}
    hero = post.get("hero") or {}
    player = post.get("player") or {}
    hero_name = hero.get("name") or HERO
    own_id = player_id_from_slot(player.get("player_slot", 0))
    me = next((r for r in (team_table or []) if r.get("hero") == hero_name
               or r.get("player_id") == own_id), {})
    abilities = []
    for slot, a in (post.get("abilities") or {}).items():
        if isinstance(a, dict):
            abilities.append({"slot": slot, "name": a.get("name"), "level": a.get("level"),
                              "cooldown": a.get("cooldown", 0), "can_cast": bool(a.get("can_cast", False))})
    items = []
    for slot, it in (post.get("items") or {}).items():
        if not isinstance(it, dict):
            continue
        items.append({"slot": slot, "name": it.get("name"), "cooldown": it.get("cooldown", 0),
                      "charges": it.get("charges"), "teleport": slot in TELEPORT_SLOTS,
                      "neutral": slot in NEUTRAL_SLOTS})
    gold = player.get("gold")
    return {
        "game_clock_s": int(clock) if clock is not None else None,
        "wall_clock_s": round(wall if wall is not None else time.time(), 3),
        "x": me.get("x") if me.get("x") is not None else hero.get("xpos"),
        "y": me.get("y") if me.get("y") is not None else hero.get("ypos"),
        "health": hero.get("health"), "max_health": hero.get("max_health"),
        "mana": hero.get("mana"), "mana_max": hero.get("max_mana", hero.get("mana_max")),
        "level": hero.get("level", me.get("level")),
        "gold": gold,
        "gold_reliable": player.get("gold_reliable", gold),
        "gold_unreliable": player.get("gold_unreliable", gold),
        "last_hits": player.get("last_hits"), "denies": player.get("denies"),
        "alive": hero.get("alive", me.get("alive")),
        "respawn_seconds": hero.get("respawn_seconds", player.get("respawn_seconds", 0)),
        "buyback_cost": hero.get("buyback_cost", player.get("buyback_cost")),
        "buyback_cooldown": hero.get("buyback_cooldown", player.get("buyback_cooldown", 0)),
        "abilities": abilities, "items": items,
        "team": _team_table_for(team_table),
    }


def append_sample(path: str | Path, sample: dict) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(sample, separators=(",", ":")) + "\n")


def record_samples(samples: list[dict], out_path: str | Path, *, wall_start: float | None = None) -> dict:
    """Write one recorder line a second from the match samples (S-P1 shape); returns count and bytes."""
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("", encoding="utf-8")
    t0 = wall_start if wall_start is not None else time.time()
    for s in samples:
        clock = s.get("clock")
        wall = t0 + float(clock or 0)
        append_sample(p, sample_from_state(clock, wall, s.get("player"), s.get("team")))
    return {"lines": len(samples), "bytes": p.stat().st_size}
