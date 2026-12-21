"""Dota 2 Game State Integration receiver: a local HTTP endpoint the game posts state to.

Validates the shared token (query `?token=` or header `X-GSI-Token`) and keeps a rolling state:
clock, hero, level, gold, items, abilities, kills/deaths, alive flag and recent events. Accepts
both shapes of game state: one player (`player` + `hero`, when playing) and all ten players
(`allplayers`, when spectating). Missing fields never raise.

    .venv/bin/python -m mirx.dota.gsi --port 8780

The GSI config written by scripts/linux/dota_start.py posts to port 8780 (the combined coach-page
service); running this module alone is for tests and tools.
"""

from __future__ import annotations

import argparse
import hmac
import sys
import threading
import time
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Request


EMPTY_ITEMS = ("", "empty", "item_none", "none")


def _items_from(raw: Any) -> list[str]:
    """Carried items (slot0..slot8, stash, teleport0, neutral0); `empty` and `item_none` both mean none."""
    if isinstance(raw, dict):
        out = []
        for k, v in sorted(raw.items()):
            key = str(k)
            if (key.startswith(("slot", "stash", "teleport", "neutral"))) and isinstance(v, dict):
                name = v.get("name")
                if name and name not in EMPTY_ITEMS:
                    out.append(name)
        return out
    if isinstance(raw, list):
        return [str(x) for x in raw if x and str(x) not in EMPTY_ITEMS]
    return []


def _abilities_from(raw: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    if isinstance(raw, dict):
        for k, v in sorted(raw.items()):
            if str(k).startswith("ability") and isinstance(v, dict) and v.get("name"):
                lvl = v.get("level")
                out[str(v["name"])] = int(lvl) if isinstance(lvl, (int, float)) else 1
    elif isinstance(raw, list):
        for name in raw:
            if name:
                out[str(name)] = 1
    return out


def _position(raw: dict) -> dict | None:
    for key in ("pos", "position"):
        p = raw.get(key)
        if isinstance(p, dict) and isinstance(p.get("x"), (int, float)) and isinstance(p.get("y"), (int, float)):
            return {"x": p["x"], "y": p["y"]}
    if isinstance(raw.get("xpos"), (int, float)) and isinstance(raw.get("ypos"), (int, float)):
        return {"x": raw["xpos"], "y": raw["ypos"]}
    return None


def _player_entry(entry: dict, key: str) -> dict:
    return {
        "key": key,
        "slot": entry.get("player_slot", entry.get("slot")),
        "name": entry.get("name") or entry.get("player_name"),
        "hero": entry.get("hero") or entry.get("hero_name") or entry.get("unit"),
        "gold": entry.get("gold"),
        "kills": entry.get("kills"),
        "deaths": entry.get("deaths"),
        "assists": entry.get("assists"),
        "last_hits": entry.get("last_hits"),
        "denies": entry.get("denies"),
        "gpm": entry.get("gpm"),
        "xpm": entry.get("xpm"),
        "xp": entry.get("xp"),
        "level": entry.get("level"),
        "items": _items_from(entry.get("items")),
        "abilities": _abilities_from(entry.get("abilities")),
        "pos": _position(entry),
    }


def extract_players(post: dict) -> list[dict]:
    """Both shapes: allplayers (spectating, up to ten) or the single player (playing)."""
    ap = post.get("allplayers")
    out: list[dict] = []
    if isinstance(ap, dict):
        for key, entry in sorted(ap.items(), key=lambda kv: str(kv[0])):
            if isinstance(entry, dict):
                out.append(_player_entry(entry, str(key)))
    elif isinstance(ap, list):
        for i, entry in enumerate(ap):
            if isinstance(entry, dict):
                out.append(_player_entry(entry, str(entry.get("player_slot", i))))
    if out:
        return out
    p = post.get("player") if isinstance(post.get("player"), dict) else {}
    h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
    own = dict(p)
    if h:
        own.setdefault("hero", h.get("name"))
        own.setdefault("level", h.get("level"))
        own.setdefault("pos", _position(h))
    own["items"] = post.get("items") if post.get("items") is not None else own.get("items")
    own["abilities"] = post.get("abilities") if post.get("abilities") is not None else own.get("abilities")
    if p or h or own.get("items") or own.get("abilities"):
        return [_player_entry(own, "me")]
    return []


def extract(post: dict) -> dict:
    """Pull the rolling facts we care about out of one GSI post. Missing fields stay None."""
    if not isinstance(post, dict):
        return {"ts": round(time.time(), 3), "events": [], "players": []}
    m = post.get("map") if isinstance(post.get("map"), dict) else {}
    h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
    p = post.get("player") if isinstance(post.get("player"), dict) else {}
    inv = _items_from(post.get("items"))
    abilities = list(_abilities_from(post.get("abilities")).keys())
    players = extract_players(post)
    own = next((pl for pl in players if pl.get("key") == "me"), players[0] if players else {})
    if not inv and own:
        inv = list(own.get("items") or [])
    if not abilities and own:
        abilities = list((own.get("abilities") or {}).keys())
    hero_name = h.get("name") or own.get("hero")
    return {
        "ts": round(time.time(), 3),
        "clock": m.get("clock_time"),
        "game_state": m.get("game_state"),
        "matchid": m.get("matchid"),
        "hero": hero_name,
        "level": h.get("level") if h.get("level") is not None else own.get("level"),
        "alive": h.get("alive"),
        "health": h.get("health"),
        "max_health": h.get("max_health"),
        "mana": h.get("mana"),
        "max_mana": h.get("max_mana", h.get("mana_max")),
        "xpos": h.get("xpos"), "ypos": h.get("ypos"),
        "respawn_seconds": h.get("respawn_seconds", p.get("respawn_seconds")),
        "buyback_cost": h.get("buyback_cost", p.get("buyback_cost")),
        "buyback_cooldown": h.get("buyback_cooldown", p.get("buyback_cooldown")),
        "gold": p.get("gold") if p.get("gold") is not None else own.get("gold"),
        "kills": p.get("kills") if p.get("kills") is not None else own.get("kills"),
        "deaths": p.get("deaths") if p.get("deaths") is not None else own.get("deaths"),
        "assists": p.get("assists") if p.get("assists") is not None else own.get("assists"),
        "last_hits": p.get("last_hits") if p.get("last_hits") is not None else own.get("last_hits"),
        "gpm": p.get("gpm") if p.get("gpm") is not None else own.get("gpm"),
        "xpm": p.get("xpm") if p.get("xpm") is not None else own.get("xpm"),
        "items": inv,
        "abilities": abilities,
        "ability_levels": _abilities_from(post.get("abilities")) or dict(own.get("abilities") or {}),
        "team_name": p.get("team_name"),
        "own_player_slot": p.get("player_slot"),
        "own_name": p.get("name"),
        "pos": _position(h) or own.get("pos"),
        "players": players,
        "shape": "spectator" if isinstance(post.get("allplayers"), (dict, list)) and post.get("allplayers") else "player",
        "events": list(post.get("events") or []),
        "draft": post.get("draft"),
    }


class StateStore:
    """Rolling state built from successive GSI posts; optionally feeds GameMemory."""

    HISTORY_KEEP = 600          # about a minute of posts at ten a second; `posts` counts them all

    def __init__(self, memory=None, on_post=None):
        self.lock = threading.RLock()
        self.state: dict = {}
        self.history: list[dict] = []
        self.posts = 0
        self.latest_post: dict | None = None
        self.last_post_at: float | None = None
        self.memory = memory
        self.on_post = on_post          # called with the whole post (P7: the live match)

    def update(self, post: dict) -> dict:
        facts = extract(post)
        with self.lock:
            self.latest_post = post if isinstance(post, dict) else None
            self.posts += 1
            prev = dict(self.state)
            merged = dict(prev)
            for k, v in facts.items():
                if v is not None and v != [] and v != {}:
                    merged[k] = v
            # players from the newest post replace the previous list when present
            if facts.get("players"):
                merged["players"] = facts["players"]
            # events accumulate until consumed
            merged["recent_events"] = ((prev.get("recent_events") or []) + facts["events"])[-20:]
            merged["ts"] = facts["ts"]
            self.state = merged
            self.last_post_at = time.time()
            self.history.append(merged)
            if len(self.history) > self.HISTORY_KEEP:
                del self.history[: len(self.history) - self.HISTORY_KEEP]
            if self.memory is not None:
                try:
                    self.memory.on_state(merged)
                except Exception:  # noqa: BLE001 - memory must never break the receiver
                    pass
        if self.on_post is not None and isinstance(post, dict):
            try:
                self.on_post(post)
            except Exception:  # noqa: BLE001 - the live match must never break the receiver
                pass
        return merged

    def current(self) -> dict:
        with self.lock:
            return dict(self.state)

    def age(self) -> float | None:
        return None if self.last_post_at is None else round(time.time() - self.last_post_at, 2)


def create_app(token: str, store: StateStore | None = None) -> FastAPI:
    if not token:
        raise RuntimeError("GSI token must not be empty")
    store = store or StateStore()
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.state.store = store

    def check(tok_q: str | None, tok_h: str | None) -> None:
        if not hmac.compare_digest((tok_q or tok_h or "").encode(), token.encode()):
            raise HTTPException(403, "bad GSI token")

    @app.post("/gsi")
    async def post_state(request: Request, token_q: str | None = Query(None, alias="token"),
                         x_gsi_token: str | None = Header(None)):
        check(token_q, x_gsi_token)
        try:
            body: Any = await request.json()
        except ValueError:
            raise HTTPException(400, "state post must be valid JSON: send one JSON object")
        if not isinstance(body, dict):
            raise HTTPException(400, "state post must be a JSON object: send one JSON object")
        return store.update(body)

    @app.get("/state")
    def get_state(token_q: str | None = Query(None, alias="token"), x_gsi_token: str | None = Header(None)):
        check(token_q, x_gsi_token)
        return {"state": store.current(), "age_s": store.age(), "posts": store.posts}

    return app


def main() -> None:
    import uvicorn
    from ..env import load_dotenv
    import os
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8760)
    args = parser.parse_args()
    token = os.environ.get("GSI_TOKEN")
    if not token:
        token = "mirx-gsi"
        print("warning: GSI_TOKEN is not set; using the loopback default token 'mirx-gsi' "
              "(set GSI_TOKEN in .env)", file=sys.stderr)
    print(f"GSI receiver on http://127.0.0.1:{args.port}/gsi?token=<GSI_TOKEN>")
    uvicorn.run(create_app(token), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
