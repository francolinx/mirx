"""S-P4 (P5): death windows and facts. Everything here is computed in code from the per-second
samples and the team table; the model computes nothing. The zone table is APPROXIMATE until real
map coordinates have been seen in the game (docs/DOTA_COACH.md).

A death window runs from 60 seconds before a death of the player's hero to 5 seconds after it; deaths
less than 60 seconds apart share one window. Facts are written to runs/dota/<match>/deaths/<n>.json.
"""

from __future__ import annotations

import json
from pathlib import Path

HERO = "npc_dota_hero_morphling"
NEAR_AT_DEATH = 1200
NEAR_ALLIES = 1500
ZONES_APPROXIMATE = True


def zone_name(x: int | float, y: int | float, side: str = "radiant") -> str:
    """A plain zone name from map coordinates (APPROXIMATE: the mid lane runs along the diagonal x = y).
    For a Dire player the coordinates are mirrored, so the zones flip."""
    x, y = float(x), float(y)
    if str(side).lower() == "dire":
        x, y = -x, -y
    if abs(x) < 700 and abs(y) < 700:
        return "river"
    if abs(x - y) <= 2400:
        return "own side of mid" if (x + y) < 0 else "enemy side of mid"
    if abs(x) > 3000 or abs(y) > 3000:
        return "side lane"
    return "jungle"


def _dist(a: tuple, b: tuple) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


TOWER_NEAR = 1800
TIER_NAMES = {"tier1": "tier-1", "tier2": "tier-2", "tier3": "tier-3"}


def place_name(x, y, side: str = "radiant", towers: list[dict] | None = None) -> str | None:
    """Name the place from the nearest real tower landmark (rung 2), e.g. 'under the enemy mid
    tier-1 tower' or 'near our top tier-2 tower'. None when no tower is within TOWER_NEAR or no
    tower positions have been sent by the bot script."""
    if not towers or not isinstance(x, (int, float)) or not isinstance(y, (int, float)):
        return None
    best = None
    for t in towers:
        if not isinstance(t, dict):
            continue
        tx, ty = t.get("x"), t.get("y")
        if not isinstance(tx, (int, float)) or not isinstance(ty, (int, float)):
            continue
        d = _dist((float(x), float(y)), (float(tx), float(ty)))
        if best is None or d < best[0]:
            best = (d, t)
    if best is None or best[0] > TOWER_NEAR:
        return None
    t = best[1]
    ours = str(t.get("team", "")).lower() == str(side).lower()
    owner = "our" if ours else "the enemy"
    lane = t.get("lane") if t.get("lane") in ("top", "mid", "bot") else "lane"
    tier = TIER_NAMES.get(str(t.get("tier")), str(t.get("tier")))
    word = "under" if best[0] <= 900 else "near"
    return f"{word} {owner} {lane} {tier} tower"


def _own_row(sample: dict, hero: str = HERO, side: str = "radiant") -> dict:
    """The player's row: the hero named by the game on the side named by the game (fixture default: Morphling, radiant)."""
    for r in sample.get("team") or []:
        if r.get("hero") == hero and str(r.get("team", "")).lower() == str(side).lower():
            return r
    return next((r for r in sample.get("team") or [] if r.get("hero") == hero),
                next((r for r in sample.get("team") or [] if r.get("player_id") == 0), {}))


_franco = _own_row          # backward-compatible alias for older callers


def player_id_from_slot(slot) -> int:
    """Bot/team-table player_id (0-9) from the GSI player_slot (0-4 radiant, 128-132 dire).

    The game's GSI posts use player_slot 128..132 for Dire, while the bot script's team table uses
    player_id 0..9 (Dire 5..9). Values already in 0..9 (tests, some feeds) pass through."""
    try:
        s = int(slot)
    except (TypeError, ValueError):
        return 0
    if 0 <= s <= 9:
        return s
    if 128 <= s <= 132:
        return s - 128 + 5
    return s % 128 if s >= 128 else 0


def _own_player_id(sample: dict, hero: str = HERO, side: str = "radiant"):
    """His player_id as the game reports it: his row's player_id, else the post's player_slot
    mapped from the GSI slot space (128-132 for Dire) to the team-table id space (0-9)."""
    row = _own_row(sample, hero, side)
    if row.get("player_id") is not None:
        return row.get("player_id")
    post = sample.get("player") or {}
    raw = (post.get("player") or {}).get("player_slot") if isinstance(post.get("player"), dict) else 0
    return player_id_from_slot(raw)


def _hero_short(hero: str) -> str:
    return str(hero).replace("npc_dota_hero_", "")


EMPTY_ITEMS = ("", "empty", "item_none", "none")
TP_ITEMS = ("item_tpscroll", "item_town_portal_scroll")


def _items(player_post: dict) -> list[str]:
    """Every item he holds (carried, backpack, teleport), both spellings of an empty slot skipped."""
    out = []
    for slot, v in (player_post.get("items") or {}).items():
        name = (v or {}).get("name")
        if name and name not in EMPTY_ITEMS and not str(slot).startswith(("neutral", "slot_neutral")):
            out.append(name)
    return out


def _tp_ready(player_post: dict) -> bool:
    """Teleport scroll ready: teleport0 (or slot6) holds item_tpscroll (or item_town_portal_scroll), cooldown 0."""
    for slot, v in (player_post.get("items") or {}).items():
        if str(slot).startswith(("teleport", "slot6")) and isinstance(v, dict):
            if v.get("name") in TP_ITEMS and int(v.get("cooldown") or 0) == 0:
                return True
    return False


def _abilities(player_post: dict) -> list[dict]:
    out = []
    for slot, a in (player_post.get("abilities") or {}).items():
        if isinstance(a, dict):
            out.append({"name": a.get("name"), "level": a.get("level"), "cooldown": a.get("cooldown", 0),
                        "ready": bool(a.get("can_cast", a.get("cooldown", 0) == 0))})
    return out


def death_times(samples: list[dict]) -> list[int]:
    out = []
    for s in samples:
        for e in s.get("events") or []:
            if e.get("type") == "death":
                out.append(int(s["clock"]))
    return sorted(set(out))


def windows_for(times: list[int]) -> list[dict]:
    """Windows: 60 s before each death to 5 s after; deaths less than 60 s apart share one window."""
    wins: list[dict] = []
    for t in sorted(times):
        if wins and t - wins[-1]["deaths"][-1] < 60:
            wins[-1]["deaths"].append(t)
            wins[-1]["end_s"] = t + 5
        else:
            wins.append({"start_s": t - 60, "deaths": [t], "end_s": t + 5})
    return wins


def _at(samples: list[dict], t: int) -> dict | None:
    return next((s for s in samples if int(s["clock"]) == t), None)


def _xy(r: dict):
    """(x, y) when the row has numeric coordinates; None when it does not (a real-game feed can
    lack them; the row is skipped for position facts instead of raising)."""
    if not isinstance(r, dict):
        return None
    x, y = r.get("x"), r.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return (x, y)
    return None


def _facts_for_death(samples: list[dict], win: dict, t: int, hero: str = HERO, side: str = "radiant",
                     towers: list[dict] | None = None) -> dict:
    me_t = _at(samples, t)
    me = _own_row(me_t, hero, side)
    enemy_side = "dire" if str(side).lower() == "radiant" else "radiant"
    has_feed = len(me_t.get("team") or []) > 1
    pos = _xy(me)

    def hm(tt: int) -> dict | None:
        s = _at(samples, tt)
        if s is None:
            return None
        f = _own_row(s, hero, side)
        h = s["player"].get("hero") or {}
        return {"t": tt, "health": f.get("health"), "max_health": f.get("max_health"),
                "health_frac": round((f.get("health") or 0) / max(1, f.get("max_health") or 1), 3),
                "mana": h.get("mana")}

    # the second health began the fall it never recovered from: earliest second in the window from
    # which health stayed at or under 50% until the death
    fall_s = t
    for s in samples:
        tt = int(s["clock"])
        if win["start_s"] <= tt <= t:
            f = _own_row(s, hero, side)
            if (f.get("health") or 0) <= 0.5 * max(1, f.get("max_health") or 1):
                fall_s = tt
                break
    # enemies through the window
    enemies = {}
    for s in samples:
        tt = int(s["clock"])
        if not (win["start_s"] <= tt <= win["end_s"]):
            continue
        for r in s["team"]:
            if r["team"] == enemy_side:
                e = enemies.setdefault(_hero_short(r["hero"]), {"hero": r["hero"], "distances": [],
                                                                "last_seen": None})
                rp = _xy(r)
                if r.get("visible") and rp is not None and pos is not None:
                    e["distances"].append({"t": tt, "distance": int(_dist(rp, pos))})
                    e["last_seen"] = {"t": tt, "x": rp[0], "y": rp[1]}
    at_death = []
    for r in me_t["team"]:
        if r["team"] != enemy_side:
            continue
        rp = _xy(r)
        d = _dist(rp, pos) if (rp is not None and pos is not None) else None
        at_death.append({"hero": r["hero"], "short": _hero_short(r["hero"]),
                         "distance": int(d) if d is not None else None,
                         "visible": bool(r.get("visible")), "health": r.get("health"),
                         "last_seen_s": r.get("last_seen_s"),
                         "last_seen_x": r.get("last_x"), "last_seen_y": r.get("last_y")})
    within = {}
    for back in (10, 5, 0):
        s = _at(samples, t - back)
        if s is None:
            continue
        f = _own_row(s, hero, side)
        p = _xy(f)
        near = [r["hero"] for r in s["team"] if r.get("team") == enemy_side and r.get("visible")
                and p is not None and _xy(r) is not None and _dist(_xy(r), p) <= NEAR_AT_DEATH]
        within[str(back)] = {"count": len(near), "heroes": near}
    unseen = []
    for r in me_t["team"]:
        if r["team"] == enemy_side and r.get("visible") and r.get("last_seen_s") is not None:
            unseen.append({"hero": r["hero"], "seconds": r["last_seen_s"],
                           "last_seen_x": r.get("last_x"), "last_seen_y": r.get("last_y")})
    allies = {}
    for back in (10, 0):
        s = _at(samples, t - back)
        if s is None:
            continue
        f = _own_row(s, hero, side)
        p = _xy(f)
        allies[str(back)] = [r["hero"] for r in s["team"] if r.get("team") == side and r is not f
                             and r.get("hero") != hero and p is not None and _xy(r) is not None
                             and _dist(_xy(r), p) <= NEAR_ALLIES]
    # killer: enemies within 1200 at the death whose kills went up at that second or the next two
    # (in a real game the bot table's kill counter updates a second after the death event: match
    # 9156063804 death at clock 84, Nevermore kills 0 -> 1 at clock 85)
    before = _at(samples, t - 1)
    kills_before = {r["hero"]: r.get("kills", 0) for r in before["team"]} if before else {}
    killer = None
    for r in me_t["team"]:
        rp = _xy(r)
        if (r.get("team") != enemy_side or rp is None or pos is None
                or _dist(rp, pos) > NEAR_AT_DEATH):
            continue
        kills = [r.get("kills", 0)]
        for ahead in (1, 2):
            s_a = _at(samples, t + ahead)
            if s_a is None:
                continue
            ra = next((x for x in s_a["team"]
                       if x.get("hero") == r["hero"] and x.get("team") == enemy_side), None)
            if ra is not None:
                kills.append(ra.get("kills", 0))
        if max(kills) > kills_before.get(r["hero"], 0):
            killer = r["hero"]
            break
    enemy_mid = next((r for r in me_t["team"] if r["team"] == enemy_side and r.get("lane") == "mid"), None)
    s10 = _at(samples, t - 10)
    bought, used = [], []
    for s in samples:
        tt = int(s["clock"])
        if not (win["start_s"] <= tt <= t):
            continue
        own_id = _own_player_id(s, hero, side)
        for e in s.get("events") or []:
            if e.get("type") == "purchase":
                bought.append({"t": tt, "item": e["item"]})
            elif e.get("type") == "ability_used" and e.get("player_id") in (own_id, None):
                used.append({"t": tt, "ability": e["ability"]})
    start = _at(samples, win["start_s"])
    lvl_start = _own_row(start, hero, side)["level"] if start else me["level"]
    items_now = _items(me_t["player"])
    # an enemy that was unseen at the death could have been next to him: the coach cannot know
    unseen_at_death = [r for r in me_t["team"]
                       if r.get("team") == enemy_side and not r.get("visible", True)]
    if killer is not None:
        killer_text, no_enemy_near = killer, False
    elif not has_feed:
        killer_text, no_enemy_near = "not known (bot feed not connected)", False
    elif unseen_at_death:
        killer_text, no_enemy_near = "not known (enemy heroes unseen)", False
    else:
        killer_text, no_enemy_near = "no enemy hero near", True
    return {
        "death_t": t,
        "zone": zone_name(*pos, side=side) if pos is not None else "unknown",
        "place": place_name(*pos, side=side, towers=towers) if pos is not None else None,
        "hero": hero, "side": side,
        "zone_table_approximate": ZONES_APPROXIMATE,
        "x": pos[0] if pos is not None else None, "y": pos[1] if pos is not None else None,
        "health_mana": {"at_60": hm(t - 60), "at_30": hm(t - 30), "at_10": hm(t - 10), "at_5": hm(t - 5),
                        "at_death": hm(t)},
        "fall_started_t": fall_s,
        "fall_started_in": round(t - fall_s, 1),
        "enemies": {k: {"hero": v["hero"],
                        "min_distance": min((d["distance"] for d in v["distances"]), default=None),
                        "max_distance": max((d["distance"] for d in v["distances"]), default=None),
                        "last_seen": v["last_seen"]} for k, v in enemies.items()},
        "enemies_at_death": at_death,
        "enemies_within_1200": within,
        "unseen_before_arrival": unseen,
        "allies_within_1500": allies,
        "items": items_now,
        "gold": (me_t["player"].get("player") or {}).get("gold"),
        "tp_ready": _tp_ready(me_t["player"]),
        "abilities_at_10": _abilities(s10["player"]) if s10 else [],
        "abilities_at_death": _abilities(me_t["player"]),
        "level": me["level"],
        "enemy_mid": enemy_mid["hero"] if enemy_mid else None,
        "enemy_mid_level": enemy_mid["level"] if enemy_mid else None,
        "did": {"bought": bought, "abilities_used": used, "levels_gained": me["level"] - lvl_start},
        # without a bot feed, or with an enemy unseen at the death, the coach cannot see every
        # enemy hero: never claim none was near
        "killer": killer_text,
        "no_enemy_near": no_enemy_near,
        "enemy_positions": None if has_feed else "not available (bot feed not connected)",
    }


def compute_deaths(samples: list[dict], hero: str = HERO, side: str = "radiant",
                   towers: list[dict] | None = None) -> list[dict]:
    """All death windows and their facts, in order. towers: real tower landmarks from the bot script."""
    wins = windows_for(death_times(samples))
    out = []
    for i, win in enumerate(wins, 1):
        facts = [_facts_for_death(samples, win, t, hero, side, towers) for t in win["deaths"]]
        out.append({"n": i, "window": {"start_s": win["start_s"], "end_s": win["end_s"],
                                       "deaths": win["deaths"]}, "facts": facts})
    return out


def write_deaths(samples: list[dict], out_dir: str | Path, match_id: str | None = None,
                 hero: str = HERO, side: str = "radiant", towers: list[dict] | None = None) -> list[Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = []
    for w in compute_deaths(samples, hero, side, towers=towers):
        payload = dict(w)
        if match_id:
            payload["match_id"] = match_id
        p = out / f"{w['n']}.json"
        p.write_text(json.dumps(payload, indent=1), encoding="utf-8")
        paths.append(p)
    return paths
