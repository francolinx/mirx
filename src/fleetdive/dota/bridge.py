"""Strategist bridge: a local HTTP service a Dota bot script posts compact state to.

At most one Nexus Auto call (kind `strategy`) every 10 seconds. The answer must be one intent from
a fixed list; unknown, invalid or late answers fall back to the previous intent.

    .venv\\Scripts\\python.exe -m fleetdive.dota.bridge --port 8761
"""

from __future__ import annotations

import hmac

import argparse
import json
import os
import threading
import time

from fastapi import FastAPI, Header, HTTPException, Request

from ..ledger import Ledger
from ..router import Router

INTENTS = ["push_lane", "defend", "farm", "group", "retreat", "attempt_objective"]
DEFAULT_INTENT = "farm"

SYSTEM = (
    "You advise a Dota 2 bot team in a LOCAL lobby. From the JSON state, pick exactly ONE intent from "
    f"this list: {', '.join(INTENTS)}. Reply with only that word, nothing else.")


class Strategist:
    def __init__(self, router: Router, ledger: Ledger, min_interval_s: float = 10.0, task_id: str = "dota-bridge"):
        self.router, self.ledger = router, ledger
        self.min_interval_s, self.task_id = min_interval_s, task_id
        self.lock = threading.RLock()
        self.last_call_at: float | None = None
        self.intent = DEFAULT_INTENT
        self.calls = 0
        self.fallbacks = 0
        self.valid = 0
        self.latencies: list[float] = []

    def decide(self, state: dict) -> dict:
        now = time.time()
        with self.lock:
            if self.last_call_at is not None and now - self.last_call_at < self.min_interval_s:
                return {"intent": self.intent, "source": "cached", "calls": self.calls}
            self.last_call_at = now
            self.calls += 1
            t0 = time.perf_counter()
            try:
                res = self.router.call("strategy", [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": json.dumps(state)},
                ], task_id=self.task_id, label="team intent", max_tokens=400, reasoning_effort="low")
                latency = time.perf_counter() - t0
                self.latencies.append(round(latency, 3))
                answer = res.text.strip().lower().strip(".!\"' ")
                if answer in INTENTS:
                    self.intent = answer
                    self.valid += 1
                    return {"intent": self.intent, "source": "model", "latency_s": round(latency, 3),
                            "served_model": res.served_model}
                self.fallbacks += 1
                self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                                   note=f"invalid intent {answer[:40]!r}; keeping {self.intent}")
            except Exception as exc:  # noqa: BLE001 - late or failed answer keeps the previous intent
                self.fallbacks += 1
                self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                                   note=f"strategy call failed ({type(exc).__name__}); keeping {self.intent}")
            return {"intent": self.intent, "source": "fallback", "calls": self.calls}


def create_app(token: str, strategist: Strategist) -> FastAPI:
    if not token:
        raise RuntimeError("bridge token must not be empty")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.post("/intent")
    async def intent(request: Request, x_bot_token: str | None = Header(None)):
        if not hmac.compare_digest((x_bot_token or "").encode(), token.encode()):
            raise HTTPException(403, "bad bot token")
        state = await request.json()
        return strategist.decide(state)

    @app.get("/stats")
    def stats(x_bot_token: str | None = Header(None)):
        if not hmac.compare_digest((x_bot_token or "").encode(), token.encode()):
            raise HTTPException(403, "bad bot token")
        return {"intent": strategist.intent, "calls": strategist.calls, "valid": strategist.valid,
                "fallbacks": strategist.fallbacks, "latencies_s": strategist.latencies[-20:]}

    return app


def main() -> None:
    import uvicorn
    from ..env import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8761)
    args = parser.parse_args()
    token = os.environ.get("BOT_TOKEN", "fleetdive-bot")
    led = Ledger("runs/dota_bridge.jsonl", machine="strategist")
    strategist = Strategist(Router(led), led)
    print(f"Strategist bridge on http://127.0.0.1:{args.port}/intent (header X-Bot-Token)")
    uvicorn.run(create_app(token, strategist), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
