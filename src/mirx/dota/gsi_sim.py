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

# ---------- S-P1 (P5): the scripted Morphling mid match, built from data ----------

FIXTURE = "tests/linux/fixtures/dota/morphling_mid.json"


def load_morphling_fixture(path=None) -> dict:
    """The scripted match as data (tests/linux/fixtures/dota/morphling_mid.json)."""
    import os
    p = path or os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))))), FIXTURE)
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def _item_cost(name: str) -> int:
    import os
    try:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
        data = json.load(open(os.path.join(root, "samples", "items.json"), encoding="utf-8"))
        return int((data.get(name.replace("item_", "")) or {}).get("cost") or 0)
    except Exception:  # noqa: BLE001 - cost is a convenience
        return 0


def _lane_point(lanes: dict, lane: str, frac: float) -> tuple[int, int]:
    a, b = lanes.get(lane, [[-1800, -1800], [1800, 1800]])
    return int(round(a[0] + (b[0] - a[0]) * frac)), int(round(a[1] + (b[1] - a[1]) * frac))


def morphling_mid_samples(fixture: dict | None = None) -> list[dict]:
    """One sample a second for the scripted 15-minute match (901 samples, t = 0..900).

    Each sample: {"clock": int, "wall_offset": float, "player": GSI player-shape post (the player's
    hero only), "team": [team-table rows, shape of S-P2], "events": [...]}. Deaths, ganks, purchases,
    casts, last hits and levels all come from the fixture data."""
    fx = fixture or load_morphling_fixture()
    dur = int(fx["duration_s"])
    lanes = fx["lanes"]
    hero = fx["hero"]
    deaths = sorted(fx["deaths"], key=lambda d: d["t"])
    death_times = {d["t"]: d for d in deaths}
    # who is near the player around each death, who was unseen before it, who gets the kill
    near_spans: dict[str, list[tuple[int, int, tuple[int, int]]]] = {}
    unseen_spans: dict[str, list[tuple[int, int]]] = {}
    kill_at: dict[int, list[str]] = {}
    for d in deaths:
        kill_at[d["t"]] = list(d.get("killers") or [])
        for h in d.get("near") or []:
            near_spans.setdefault(h, []).append((d["t"] - 15, d["t"] + 4, (d["t"] % 7 * 60 - 180, d["t"] % 5 * 60 - 120)))
        for h, since in (d.get("unseen") or {}).items():
            unseen_spans.setdefault(h, []).append((int(since), d["t"]))
    # purchases / items
    changes: dict[int, list[dict]] = {}
    for ch in fx.get("item_changes") or []:
        changes.setdefault(int(ch["t"]), []).append(ch)
    purchases = sorted(fx.get("purchases") or [], key=lambda p: p["t"])
    casts = fx.get("ability_casts") or []
    last_hits = {int(k): v for k, v in (fx.get("last_hits") or {}).items()}
    levels = {int(k): v for k, v in (fx.get("levels") or {}).items()}
    respawn = int(fx.get("respawn_s") or 8)
    bots = fx["bots"]
    # P6 point 5: one scripted moment each for the "missing" and "go" watcher detectors
    missing_cfg = fx.get("enemy_mid_missing") or {}
    go_cfg = fx.get("go_moment") or {}
    gold = float(fx.get("start_gold", 600))
    spent = 0
    kills = deaths_done = 0
    bot_by_hero_team = {(b["hero"], b["team"]): b["player_id"] for b in bots}
    bot_kills = {b["player_id"]: 0 for b in bots}
    bot_deaths = {b["player_id"]: 0 for b in bots}
    bot_levels = {b["player_id"]: 1 for b in bots}
    held: list[str] = []
    dead_until = -1
    last_death_t = None
    out = []
    for t in range(dur + 1):
        events = []
        # the player's position along mid: own side -> enemy side over the laning phase
        frac = min(1.0, max(0.0, t / 840.0))
        fx_, fy_ = _lane_point(lanes, "mid", frac)
        # purchases at this second
        for p in purchases:
            if int(p["t"]) == t:
                spent += _item_cost(p["item"])
                events.append({"type": "purchase", "player_id": 0, "item": p["item"], "t": t})
        gold = max(0.0, float(fx.get("start_gold", 600)) + float(fx.get("gold_per_s", 3.2)) * t
                   + 42.0 * (last_hits.get(t, last_hits.get(t - t % 30, 0))) - spent)
        lvl = max((v for k, v in levels.items() if k <= t), default=1) if levels else 1 + t // 90
        # items held
        for ch in changes.get(t, []):
            if ch.get("delta", 1) < 0:
                if ch["item"] in held:
                    held.remove(ch["item"])
            else:
                held.append(ch["item"])
        # health: a slow low-hp phase (death a), a fall over 4-8 s into every death, full otherwise, dead after
        max_hp = 700 + 75 * lvl
        alive = True
        health = max_hp
        for d in deaths:
            low_from = d.get("low_hp_from")
            dt = int(d["t"])
            hp_frac = float(d.get("hp_frac", 0.30))
            if low_from is not None and int(low_from) <= t < dt:
                health = int(max_hp * hp_frac)
            fall_s = int(d.get("fall_s", 6))
            if dt - fall_s <= t < dt:
                top = hp_frac if low_from is not None else 1.0
                lo = hp_frac if low_from is not None else 0.0
                frac = (dt - t) / fall_s
                health = int(max_hp * (lo + (top - lo) * frac))
            if dt <= t < dt + respawn:
                alive = False
                health = 0
        respawn_s = 0
        for d in deaths:
            if int(d["t"]) <= t < int(d["t"]) + respawn:
                respawn_s = int(d["t"]) + respawn - t
        # death events at the second of death
        if t in death_times:
            d = death_times[t]
            deaths_done += 1
            killers = list(d.get("killers") or [])
            for k in killers:
                pid = bot_by_hero_team.get((k, "dire"))
                if pid is not None:
                    bot_kills[pid] += 1
            events.append({"type": "death", "player_id": 0, "t": t, "killers": killers,
                           "x": fx_, "y": fy_, "kind": d.get("kind")})
            if d.get("tp_ready") is False:
                events.append({"type": "no_tp_ready", "t": t})
            last_death_t = t
        for c in casts:
            if int(c["t"]) == t:
                events.append({"type": "ability_used", "player_id": 0, "ability": c["ability"], "t": t})
        # team table (S-P2 shape)
        rows = [{
            "player_id": 0, "team": "radiant", "hero": hero, "bot": False, "human": True, "alive": alive,
            "level": lvl, "kills": kills, "deaths": deaths_done, "assists": 0, "x": fx_, "y": fy_,
            "health": health, "max_health": max_hp, "net_worth": int(gold + 200 * lvl), "visible": True,
            "last_seen_s": None, "last_x": None, "last_y": None,
        }]
        for b in bots:
            h = b["hero"]
            b_lvl = max(1, 1 + t // 95 + (2 if b.get("lane") == "mid" else 0))
            bot_levels[h] = b_lvl
            if b.get("lane") == "mid":
                bx, by = -fx_ + 80, -fy_ + 60
                if t >= 840:
                    bx, by = -3200, -3200          # the enemy mid walked back before 14:20
            else:
                bx, by = _lane_point(lanes, b.get("lane", "top"), frac)
                if b["team"] == "dire":
                    bx, by = -bx, -by
            visible = True
            last_seen_s = None
            last_x = last_y = None
            # unseen spans: an enemy is hidden from the team feed from `since` until it arrives at the death
            hidden = None
            for since, dt in unseen_spans.get(h, []):
                if since < t <= dt:
                    hidden = (since, dt)
                    break
            if hidden is not None:
                since, dt = hidden
                visible = (t == dt)             # arrives at dt; the feed then says when it was last seen
                last_seen_s = float(t - since)
                ax, ay = _lane_point(lanes, b.get("lane", "top"), min(1.0, since / 840.0))
                last_x, last_y = (-ax if b["team"] == "dire" else ax), (-ay if b["team"] == "dire" else ay)
                if not visible:
                    bx, by = last_x, last_y
                else:
                    for d0, d1, (ox, oy) in near_spans.get(h, []):
                        if d0 <= t <= d1:
                            bx, by = fx_ + ox, fy_ + oy
                            break
            else:
                # near the player around a death: placed within 400 units of his position (from arrival on)
                for d0, d1, (ox, oy) in near_spans.get(h, []):
                    if d0 <= t <= d1:
                        bx, by = fx_ + ox, fy_ + oy
                        break
            pid = b["player_id"]
            hp = int((650 + 60 * b_lvl) * (0.6 if b.get("lane") == "mid" and any(int(d["t"]) <= t < int(d["t"]) + 12 for d in deaths) else 1.0))
            if missing_cfg and h == missing_cfg.get("hero") and int(missing_cfg.get("from", -1)) < t <= int(missing_cfg.get("to", -1)):
                visible, last_seen_s = False, float(t - int(missing_cfg["from"]))
                last_x, last_y = int(bx), int(by)
            if go_cfg and t == int(go_cfg.get("t", -1)):
                if h == go_cfg.get("ally"):
                    bx, by = fx_ + 200, fy_ - 200
                if h == go_cfg.get("enemy"):
                    bx, by = fx_ + 600, fy_ - 200
                    hp, visible, last_seen_s = int(go_cfg.get("enemy_health", 200)), True, None
            rows.append({
                "player_id": pid, "team": b["team"], "hero": h, "bot": bool(b.get("bot", True)),
                "human": False, "alive": hp > 0, "level": b_lvl, "kills": bot_kills.get(pid, 0),
                "deaths": bot_deaths.get(pid, 0), "assists": 0, "x": int(bx), "y": int(by), "health": hp,
                "lane": b.get("lane", ""),
                "max_health": 650 + 60 * b_lvl, "net_worth": int(500 + 9.0 * t + 40 * b_lvl),
                "visible": visible, "last_seen_s": last_seen_s, "last_x": last_x, "last_y": last_y,
            })
        abilities_state = {}
        for i, ab in enumerate(fx.get("abilities") or []):
            used = [c for c in casts if c["ability"] == ab and t - 12 < int(c["t"]) <= t]
            cd = max(0, 12 - (t - max([int(c["t"]) for c in used], default=t - 99))) if used else 0
            abilities_state[f"ability{i}"] = {"name": ab, "level": max(1, lvl // 2), "cooldown": cd,
                                              "can_cast": alive and cd == 0}
        # P7 point 1: the game's own shape: slot0..slot8 (six carried, three backpack), teleport0, neutral0;
        # an empty slot is named `empty`; position, respawn and buyback are in `hero`; player.team_name
        carried = [n for n in held if n != "item_town_portal_scroll"]
        tps = "item_tpscroll" if "item_town_portal_scroll" in held else "empty"
        items_slots = {f"slot{i}": {"name": carried[i] if i < len(carried) else "empty", "purchaser": 0,
                                    "can_cast": True, "cooldown": 0, "passive": False, "charges": 1}
                       for i in range(9)}
        items_slots["teleport0"] = {"name": tps, "purchaser": 0, "can_cast": tps != "empty", "cooldown": 0,
                                    "passive": False, "charges": 1 if tps != "empty" else 0}
        items_slots["neutral0"] = {"name": "empty", "purchaser": 0, "can_cast": False, "cooldown": 0,
                                   "passive": False, "charges": 0}
        player = {
            "map": {"clock_time": t, "game_state": "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS", "matchid": fx["match_id"]},
            "hero": {"name": hero, "level": lvl, "alive": alive, "health": health, "max_health": max_hp,
                     "mana": 300 if alive else 0, "max_mana": 400, "xpos": fx_, "ypos": fy_,
                     "respawn_seconds": respawn_s, "buyback_cost": 200 + 50 * lvl, "buyback_cooldown": 0},
            "player": {"player_slot": 0, "team_name": "radiant", "gold": int(gold),
                       "gold_reliable": int(gold * 0.6), "gold_unreliable": int(gold * 0.4),
                       "kills": kills, "deaths": deaths_done, "assists": 0,
                       "last_hits": last_hits.get(t, last_hits.get(t - t % 30, 0)),
                       "denies": max(0, t // 150), "gpm": round(gold / max(t / 60, 1)),
                       "xpm": round(float(fx.get("xp_per_s", 5.0)) * t / max(t / 60, 1))},
            "items": items_slots, "abilities": abilities_state, "events": events,
        }
        out.append({"clock": t, "wall_offset": round(t / 10.0, 3), "player": player, "team": rows, "events": events})
    return out
