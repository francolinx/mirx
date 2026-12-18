"""Strategist bridge: a local HTTP service a Dota bot script posts compact state to.

At most one Nexus Auto call (kind `strategy`) every `min_interval_s` seconds (5 s in the coach page
service, "every few seconds"). The answer must be one intent from a fixed list; unknown, invalid or
late answers fall back to the previous intent. Every real decision is kept in `decisions` with its
latency so the coach page can show how fast each one came back.

    .venv/bin/python -m mirx.dota.bridge --port 8761
"""

from __future__ import annotations

import hmac

import argparse
import json
import os
import statistics
import threading
import time

from pathlib import Path

from fastapi import Body, FastAPI, Header, HTTPException

from ..ledger import Ledger
from ..router import Router

INTENTS = ["push_lane", "defend", "farm", "group", "retreat", "attempt_objective"]
DEFAULT_INTENT = "farm"

SYSTEM = (
    "You advise a Dota 2 bot team in a LOCAL lobby. From the JSON state, pick exactly ONE intent from "
    f"this list: {', '.join(INTENTS)}. Reply with only that word, nothing else.")


class Strategist:
    def __init__(self, router: Router, ledger: Ledger, min_interval_s: float = 10.0, task_id: str = "dota-bridge",
                 intent_file: str | Path | None = None):
        self.router, self.ledger = router, ledger
        self.min_interval_s, self.task_id = min_interval_s, task_id
        self.intent_file = Path(intent_file) if intent_file else None
        self.lock = threading.RLock()
        self.last_call_at: float | None = None
        self.intent = DEFAULT_INTENT
        self.calls = 0
        self.fallbacks = 0
        self.valid = 0
        self.latencies: list[float] = []
        self.decisions: list[dict] = []          # every real call (model or fallback), newest last
        self.last_latency_s: float | None = None

    def _write_intent_file(self, decision: dict) -> None:
        # Optional fallback for bot scripts whose Lua has no HTTP helper: the latest intent on disk.
        if self.intent_file is None:
            return
        tmp = self.intent_file.with_name(self.intent_file.name + ".tmp")
        try:
            self.intent_file.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"intent": self.intent, "clock": decision.get("clock"),
                                       "at": decision.get("at"), "source": decision.get("source")}))
            os.replace(tmp, self.intent_file)
        except OSError:
            try:
                tmp.unlink()
            except OSError:
                pass

    def _record(self, decision: dict) -> None:
        self.decisions.append(decision)
        self.decisions = self.decisions[-30:]
        self._write_intent_file(decision)

    def decide(self, state: dict) -> dict:
        now = time.time()
        with self.lock:
            if self.last_call_at is not None and now - self.last_call_at < self.min_interval_s:
                return {"intent": self.intent, "source": "cached", "calls": self.calls,
                        "last_latency_s": self.last_latency_s}
            self.last_call_at = now
            self.calls += 1
            clock = state.get("clock") if isinstance(state, dict) else None
            t0 = time.perf_counter()
            try:
                res = self.router.call("strategy", [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": json.dumps(state)},
                ], task_id=self.task_id, label="team intent", max_tokens=400, reasoning_effort="low")
                latency = time.perf_counter() - t0
                self.latencies.append(round(latency, 3))
                self.last_latency_s = round(latency, 3)
                answer = res.text.strip().lower().strip(".!\"' ")
                if answer in INTENTS:
                    self.intent = answer
                    self.valid += 1
                    decision = {
                        "at": time.strftime("%H:%M:%S"), "clock": clock, "intent": self.intent,
                        "source": "model", "latency_s": self.last_latency_s,
                        "served_model": getattr(res, "served_model", None),
                        "tokens": int(getattr(res, "prompt_tokens", 0) or 0) + int(getattr(res, "completion_tokens", 0) or 0),
                        "cost_usd": getattr(res, "cost_usd", None), "valid": True,
                    }
                    self._record(decision)
                    return {"intent": self.intent, "source": "model", "latency_s": self.last_latency_s,
                            "served_model": res.served_model, "calls": self.calls}
                self.fallbacks += 1
                self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                                   note=f"invalid intent {answer[:40]!r}; keeping {self.intent}")
                self._record({"at": time.strftime("%H:%M:%S"), "clock": clock, "intent": self.intent,
                              "source": "fallback", "latency_s": self.last_latency_s,
                              "served_model": getattr(res, "served_model", None),
                              "tokens": int(getattr(res, "prompt_tokens", 0) or 0) + int(getattr(res, "completion_tokens", 0) or 0),
                              "cost_usd": getattr(res, "cost_usd", None), "valid": False})
            except Exception as exc:  # noqa: BLE001 - late or failed answer keeps the previous intent
                latency = time.perf_counter() - t0
                self.last_latency_s = round(latency, 3)
                self.fallbacks += 1
                self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                                   note=f"strategy call failed ({type(exc).__name__}); keeping {self.intent}")
                self._record({"at": time.strftime("%H:%M:%S"), "clock": clock, "intent": self.intent,
                              "source": "fallback", "latency_s": self.last_latency_s,
                              "served_model": None, "tokens": 0, "cost_usd": None, "valid": False})
            return {"intent": self.intent, "source": "fallback", "calls": self.calls,
                    "last_latency_s": self.last_latency_s}

    def stats(self) -> dict:
        with self.lock:
            return {
                "intent": self.intent, "calls": self.calls, "valid": self.valid,
                "fallbacks": self.fallbacks, "latencies_s": self.latencies[-20:],
                "last_latency_s": self.last_latency_s,
                "median_latency_s": round(statistics.median(self.latencies), 3) if self.latencies else None,
                "decisions": list(self.decisions[-20:]),
                "min_interval_s": self.min_interval_s,
            }


def create_app(token: str, strategist: Strategist) -> FastAPI:
    if not token:
        raise RuntimeError("bridge token must not be empty")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def check(tok: str | None) -> None:
        if not hmac.compare_digest((tok or "").encode(), token.encode()):
            raise HTTPException(403, "bad bot token")

    # Plain `def` (not `async def`): FastAPI runs it in the thread pool, so the event loop keeps
    # serving GSI posts and the page while a Nexus strategy call is in flight.
    @app.post("/intent")
    def intent(state: dict = Body(...), x_bot_token: str | None = Header(None)):
        check(x_bot_token)
        return strategist.decide(state)

    @app.get("/stats")
    def stats(x_bot_token: str | None = Header(None)):
        check(x_bot_token)
        return strategist.stats()

    return app


def main() -> None:
    import uvicorn
    from ..env import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8761)
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between strategy calls")
    args = parser.parse_args()
    token = os.environ.get("BOT_TOKEN", "mirx-bot")
    led = Ledger("runs/dota_bridge.jsonl", machine="strategist")
    strategist = Strategist(Router(led), led, min_interval_s=args.interval)
    print(f"Strategist bridge on http://127.0.0.1:{args.port}/intent (header X-Bot-Token), "
          f"one call every {args.interval:g} s")
    uvicorn.run(create_app(token, strategist), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
