"""Dota 2 Game State Integration receiver: a local HTTP endpoint the game posts state to.

Validates the shared token (query `?token=` or header `X-GSI-Token`) and keeps a rolling state:
clock, hero, level, gold, items, abilities, kills/deaths, alive flag and recent events.

    .venv\\Scripts\\python.exe -m fleetdive.dota.gsi --port 8760
"""

from __future__ import annotations

import hmac

import argparse
import threading
import time
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Query, Request


def extract(post: dict) -> dict:
    """Pull the rolling facts we care about out of one GSI post. Missing fields stay None."""
    m = post.get("map") or {}
    h = post.get("hero") or {}
    p = post.get("player") or {}
    items = post.get("items") or {}
    abil = post.get("abilities") or {}
    inv = [v.get("name") for k, v in sorted(items.items()) if k.startswith("slot") and isinstance(v, dict) and v.get("name")]
    abilities = [v.get("name") for k, v in sorted(abil.items()) if k.startswith("ability") and isinstance(v, dict) and v.get("name")]
    return {
        "ts": round(time.time(), 3),
        "clock": m.get("clock_time"),
        "game_state": m.get("game_state"),
        "hero": h.get("name"),
        "level": h.get("level"),
        "alive": h.get("alive"),
        "health": h.get("health"),
        "max_health": h.get("max_health"),
        "mana": h.get("mana"),
        "gold": p.get("gold"),
        "kills": p.get("kills"),
        "deaths": p.get("deaths"),
        "assists": p.get("assists"),
        "last_hits": p.get("last_hits"),
        "gpm": p.get("gpm"),
        "xpm": p.get("xpm"),
        "items": inv,
        "abilities": abilities,
        "team_name": p.get("team_name"),
        "events": list(post.get("events") or []),
        "draft": post.get("draft"),
    }


class StateStore:
    """Rolling state built from successive GSI posts."""

    def __init__(self):
        self.lock = threading.RLock()
        self.state: dict = {}
        self.history: list[dict] = []
        self.last_post_at: float | None = None

    def update(self, post: dict) -> dict:
        facts = extract(post)
        with self.lock:
            prev = dict(self.state)
            merged = dict(prev)
            for k, v in facts.items():
                if v is not None and v != [] and v != {}:
                    merged[k] = v
            # events accumulate until consumed
            merged["recent_events"] = ((prev.get("recent_events") or []) + facts["events"])[-20:]
            merged["ts"] = facts["ts"]
            self.state = merged
            self.last_post_at = time.time()
            self.history.append(merged)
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
        body: Any = await request.json()
        if not isinstance(body, dict):
            raise HTTPException(400, "state post must be a JSON object")
        return store.update(body)

    @app.get("/state")
    def get_state(token_q: str | None = Query(None, alias="token"), x_gsi_token: str | None = Header(None)):
        check(token_q, x_gsi_token)
        return {"state": store.current(), "age_s": store.age(), "posts": len(store.history)}

    return app


def main() -> None:
    import uvicorn
    from ..env import load_dotenv
    import os
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8760)
    args = parser.parse_args()
    token = os.environ.get("GSI_TOKEN", "fleetdive-gsi")
    print(f"GSI receiver on http://127.0.0.1:{args.port}/gsi?token=<GSI_TOKEN>")
    uvicorn.run(create_app(token), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
