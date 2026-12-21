"""Strategist bridge: a local HTTP service a Dota bot script posts compact state to.

The bot script posts its state on `/intent` (or `/`, the path-less form of the game's
`CreateHTTPRequest(":8780")`). The answer is sent at once from the last decision, with `seq` and
`age_s` so the script can drop a stale answer; a Nexus Auto call (kind `strategy`) runs in a
background thread from the state stream, at most one every `min_interval_s` seconds (5 s in the
coach page service). The answer must be one intent from a fixed list; unknown, invalid or failed
answers keep the previous intent. Every real decision is kept in `decisions` with its latency so
the coach page can show how fast each one came back.

    .venv/bin/python -m mirx.dota.bridge --port 8780    (the port strategy_bridge.lua posts to;
                                                         the coach page serves this on 8780 too)

The voice-captain override shows the decider label from CAPTAIN_LABEL (default "Franco").
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import re
import statistics
import threading
import time

from collections import deque
from pathlib import Path

from fastapi import Body, FastAPI, Header, HTTPException

from ..ledger import Ledger
from ..router import Router

INTENTS = ["push_lane", "defend", "farm", "group", "retreat", "attempt_objective"]
DEFAULT_INTENT = "farm"
DEFAULT_CAPTAIN_LABEL = "Franco"
LEDGER_PATH = Path(__file__).resolve().parents[3] / "runs" / "dota_bridge.jsonl"


def captain_label_from_env(environ=None) -> str:
    """Decider label for the captain override: CAPTAIN_LABEL, else DEFAULT_CAPTAIN_LABEL."""
    env = os.environ if environ is None else environ
    return str(env.get("CAPTAIN_LABEL") or DEFAULT_CAPTAIN_LABEL)

SYSTEM = (
    "You advise a Dota 2 bot team in a LOCAL lobby. From the JSON state, pick exactly ONE intent from "
    f"this list: {', '.join(INTENTS)}. Reply with only that word, nothing else.\n"
    "Read the numbers in the state, not habit:\n"
    "- push_lane: your team is ahead in heroes alive, hero kills or towers alive, or the lane front has "
    "moved toward the enemy.\n"
    "- defend: your team is behind in towers alive or heroes alive and needs to protect its lanes.\n"
    "- group: most of your heroes are alive and the clock is past 8 minutes, or you just won a fight "
    "and can take an objective together.\n"
    "- attempt_objective: the enemy team is mostly dead (your side has two or more extra heroes alive) "
    "or Roshan is up with a clear advantage.\n"
    "- retreat: your team has fewer heroes alive than the enemy, or is behind in hero kills and levels.\n"
    "- farm: the state is even or it is early game and no other intent clearly fits.\n"
    "The state includes previous_intent. Change the intent when the numbers show the situation "
    "changed; do not repeat the same intent out of habit.")


def parse_intent(text: str) -> str | None:
    """The reply is one intent word. Tolerate model chatter only when the whole reply names exactly
    one distinct valid intent token (e.g. "retreat? wait exact word list: retreat."); an empty
    reply, no intent, or two different intents is rejected (the caller keeps the previous intent)."""
    clean = (text or "").strip().lower().strip(".!\"' ")
    if clean in INTENTS:
        return clean
    tokens = re.findall(r"[a-z_]+", clean)
    found = {w for w in INTENTS if w in tokens}
    if len(found) == 1:
        return next(iter(found))
    return None


class Strategist:
    def __init__(self, router: Router, ledger: Ledger, min_interval_s: float = 10.0, task_id: str = "dota-bridge",
                 intent_file: str | Path | None = None, override_log: str | Path | None = None,
                 override_seconds: float = 45.0, worker_timeout_s: float = 20.0,
                 captain_label: str = DEFAULT_CAPTAIN_LABEL):
        self.router, self.ledger = router, ledger
        self.min_interval_s, self.task_id = min_interval_s, task_id
        self.captain_label = str(captain_label or DEFAULT_CAPTAIN_LABEL)
        self.intent_file = Path(intent_file) if intent_file else None
        self.override_log = Path(override_log) if override_log else None
        self.override_seconds = float(override_seconds)
        self.worker_timeout_s = float(worker_timeout_s)
        self.override_intent: str | None = None
        self.override_until: float = 0.0
        self.override_gen = 0
        self.lock = threading.RLock()
        self.last_call_at: float | None = None
        self.intent = DEFAULT_INTENT
        self.seq = 0
        self.decided_at: float | None = None
        self.calls = 0
        self.fallbacks = 0
        self.valid = 0
        self.latencies: list[float] = []
        self.decisions: list[dict] = []          # every real call (model or fallback), newest last
        self.last_latency_s: float | None = None
        # state stream from the bots (requests answered from the last decision)
        self.requests = 0
        self.request_times: deque[float] = deque()
        self.last_request_at: float | None = None
        self.latest_state: dict | None = None
        self.last_delivered: dict | None = None
        self._worker: threading.Thread | None = None
        self._worker_token = 0
        self._worker_started_at: float | None = None

    def _write_intent_file(self, decision: dict) -> None:
        # The latest intent on disk, for tooling and the console; the Lua bridge uses HTTP only.
        if self.intent_file is None:
            return
        tmp = self.intent_file.with_name(self.intent_file.name + ".tmp")
        try:
            self.intent_file.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps({"intent": self.intent, "seq": decision.get("seq"),
                                       "clock": decision.get("clock"), "at": decision.get("at"),
                                       "source": decision.get("source")}))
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

    # ---- voice captain override ---------------------------------------------------------------
    def override_active(self, now: float | None = None) -> bool:
        now = time.time() if now is None else now
        with self.lock:
            return self.override_intent is not None and now < self.override_until

    def override_remaining(self, now: float | None = None) -> float:
        now = time.time() if now is None else now
        with self.lock:
            if self.override_intent is None or now >= self.override_until:
                return 0.0
            return round(max(0.0, self.override_until - now), 1)

    def _clear_expired_override(self, now: float) -> None:
        if self.override_intent is not None and now >= self.override_until:
            self.override_intent = None
            self.override_until = 0.0

    def set_override(self, intent: str, text: str = "", seconds: float | None = None,
                     clock: int | None = None) -> dict:
        """A captain call (spoken or typed) overrides Nexus for `seconds` with no model call."""
        if intent not in INTENTS:
            raise ValueError(f"unknown intent {intent!r}")
        seconds = self.override_seconds if seconds is None else float(seconds)
        now = time.time()
        with self.lock:
            self.override_gen += 1
            self.override_intent = intent
            self.override_until = now + seconds
            self.intent = intent
            self.seq += 1
            self.decided_at = now
            if clock is None and isinstance(self.latest_state, dict):
                clock = self.latest_state.get("clock")
            decision = {
                "at": time.strftime("%H:%M:%S"), "clock": clock, "intent": intent,
                "seq": self.seq, "source": "captain", "latency_s": 0.0,
                "served_model": None, "tokens": 0, "cost_usd": None, "valid": True,
            }
            self._record(decision)
            self.last_delivered = {"intent": intent, "seq": self.seq, "at": decision["at"],
                                   "clock": clock, "source": "captain"}
            entry = {"at": time.strftime("%Y-%m-%d %H:%M:%S"), "text": text, "intent": intent,
                     "seconds": seconds, "clock": clock, "seq": self.seq}
            if self.override_log is not None:
                try:
                    self.override_log.parent.mkdir(parents=True, exist_ok=True)
                    with self.override_log.open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(entry) + "\n")
                except OSError:
                    pass
            self.ledger.record(task_id=self.task_id, kind="instant", command="captain override",
                               note=f"captain override {intent} for {seconds:g} s")
            return self._snapshot(now)

    def _age(self, now: float | None = None) -> float | None:
        if self.decided_at is None:
            return None
        now = time.time() if now is None else now
        return round(max(0.0, now - self.decided_at), 3)

    def _run_decision(self, state: dict, gen: int | None = None, token: int | None = None) -> dict:
        """One real decision: Nexus call or fallback. Never called with self.lock held."""
        if gen is None:
            with self.lock:
                gen = self.override_gen
        clock = state.get("clock") if isinstance(state, dict) else None
        t0 = time.perf_counter()
        latency = 0.0
        source, valid, answer = "fallback", False, ""
        res = None
        with self.lock:
            payload = dict(state) if isinstance(state, dict) else {}
            payload["previous_intent"] = self.intent
        try:
            res = self.router.call("strategy", [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": json.dumps(payload)},
            ], task_id=self.task_id, label="team intent", max_tokens=8000, reasoning_effort="low")
            latency = time.perf_counter() - t0
            answer = res.text.strip().lower().strip(".!\"' ")
            parsed = parse_intent(res.text)
            if parsed is not None:
                answer = parsed
                source, valid = "model", True
        except Exception as exc:  # noqa: BLE001 - late or failed answer keeps the previous intent
            latency = time.perf_counter() - t0
            with self.lock:
                self.fallbacks += 1
            self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                               note=f"strategy call failed ({type(exc).__name__}); keeping {self.intent}")
        with self.lock:
            if gen != self.override_gen or (token is not None and token != self._worker_token):
                return self._snapshot(time.time())      # override arrived or call abandoned: drop the answer
            self.last_latency_s = round(latency, 3)
            if source == "model":
                self.latencies.append(self.last_latency_s)
                self.intent = answer
                self.valid += 1
            elif valid is False and res is not None:
                self.fallbacks += 1
                self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                                   note=f"invalid intent {answer[:40]!r}; keeping {self.intent}")
            self.seq += 1
            self.decided_at = time.time()
            decision = {
                "at": time.strftime("%H:%M:%S"), "clock": clock, "intent": self.intent,
                "seq": self.seq, "source": source, "latency_s": self.last_latency_s,
                "served_model": getattr(res, "served_model", None) if res is not None else None,
                "tokens": (int(getattr(res, "prompt_tokens", 0) or 0) +
                           int(getattr(res, "completion_tokens", 0) or 0)) if res is not None else 0,
                "cost_usd": getattr(res, "cost_usd", None) if res is not None else None,
                "valid": valid,
            }
            self._record(decision)
            self.last_delivered = {"intent": self.intent, "seq": self.seq, "at": decision["at"],
                                   "clock": clock, "source": source}
            return {"intent": self.intent, "seq": self.seq, "source": source,
                    "latency_s": self.last_latency_s, "age_s": self._age(),
                    "served_model": decision["served_model"], "calls": self.calls}

    def decide(self, state: dict) -> dict:
        """Synchronous decision (tests, tools, simulator helpers). The HTTP endpoint never calls this."""
        now = time.time()
        with self.lock:
            self._clear_expired_override(now)
            if self.override_intent is not None:
                return {"intent": self.intent, "source": "captain", "calls": self.calls,
                        "last_latency_s": self.last_latency_s, "seq": self.seq, "age_s": self._age(now),
                        "decider": self.captain_label, "override_remaining_s": self.override_remaining(now)}
            if self.last_call_at is not None and now - self.last_call_at < self.min_interval_s:
                return {"intent": self.intent, "source": "cached", "calls": self.calls,
                        "last_latency_s": self.last_latency_s, "seq": self.seq, "age_s": self._age(now)}
            self.last_call_at = now
            self.calls += 1
            gen = self.override_gen
        return self._run_decision(state, gen)

    def _snapshot(self, now: float) -> dict:
        active = self.override_intent is not None and now < self.override_until
        return {"intent": self.intent, "seq": self.seq, "age_s": self._age(now),
                "source": "captain" if active else "last", "calls": self.calls,
                "last_latency_s": self.last_latency_s,
                "decider": self.captain_label if active else "Nexus",
                "override_remaining_s": self.override_remaining(now),
                "override_intent": self.override_intent if active else None}

    def _worker_run(self, state: dict, gen: int | None = None, token: int | None = None) -> None:
        try:
            self._run_decision(state, gen, token)
        finally:
            with self.lock:
                if threading.current_thread() is self._worker:
                    self._worker = None
                    self._worker_started_at = None

    def request_intent(self, state: dict) -> dict:
        """Answer at once from the last decision; decide in the background when due."""
        if isinstance(state, dict):
            state = {k: v for k, v in state.items() if k != "token"}
        now = time.time()
        with self.lock:
            self.requests += 1
            self.last_request_at = now
            self.request_times.append(now)
            while self.request_times and now - self.request_times[0] > 60.0:
                self.request_times.popleft()
            self.latest_state = state
            self._clear_expired_override(now)
            if self.override_intent is not None:
                return self._snapshot(now)              # captain call wins; no model call
            due = self.last_call_at is None or now - self.last_call_at >= self.min_interval_s
            busy = self._worker is not None and self._worker.is_alive()
            if busy and self._worker_started_at is not None and now - self._worker_started_at >= self.worker_timeout_s:
                # a hung model call must never stop the strategy for the rest of the match
                self.fallbacks += 1
                self._worker_token += 1
                self._worker = None
                self._worker_started_at = None
                busy = False
                self.ledger.record(task_id=self.task_id, kind="gate", command="intent",
                                   note=f"strategy call timed out after {self.worker_timeout_s:g} s; "
                                        f"keeping {self.intent}")
            if due and not busy:
                self.last_call_at = now
                self.calls += 1
                self._worker_token += 1
                token = self._worker_token
                self._worker_started_at = now
                self._worker = threading.Thread(target=self._worker_run, args=(state, self.override_gen, token),
                                                daemon=True, name="mirx-strategist")
                self._worker.start()
            return self._snapshot(now)

    def wait_idle(self, timeout: float = 30.0) -> bool:
        """Wait for an in-flight background decision (tests and the simulator)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            with self.lock:
                worker = self._worker
            if worker is None or not worker.is_alive():
                return True
            worker.join(timeout=0.05)
        return False

    def stats(self) -> dict:
        now = time.time()
        with self.lock:
            recent = [t for t in self.request_times if now - t <= 60.0]
            return {
                "intent": self.intent, "calls": self.calls, "valid": self.valid,
                "fallbacks": self.fallbacks, "latencies_s": self.latencies[-20:],
                "last_latency_s": self.last_latency_s,
                "median_latency_s": round(statistics.median(self.latencies), 3) if self.latencies else None,
                "decisions": list(self.decisions[-20:]),
                "min_interval_s": self.min_interval_s,
                "seq": self.seq, "age_s": self._age(now),
                "requests": self.requests,
                "requests_per_minute": len(recent),
                "last_request_age_s": (None if self.last_request_at is None
                                       else round(max(0.0, now - self.last_request_at), 2)),
                "last_intent_delivered": self.last_delivered,
                "latest_state": dict(self.latest_state) if isinstance(self.latest_state, dict) else None,
                "decider": self.captain_label if self.override_intent is not None and now < self.override_until else "Nexus",
                "override_active": self.override_intent is not None and now < self.override_until,
                "override_intent": self.override_intent if now < self.override_until else None,
                "override_remaining_s": self.override_remaining(now),
            }


def create_app(token: str, strategist: Strategist, team_sink=None, creeps_sink=None) -> FastAPI:
    if not token:
        raise RuntimeError("bridge token must not be empty")
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    def check(tok: str | None) -> None:
        if not hmac.compare_digest((tok or "").encode(), token.encode()):
            raise HTTPException(403, "bad bot token: set BOT_TOKEN in .env and patch the same value into "
                                     "strategy_bridge.lua")

    # Plain `def` (not `async def`): FastAPI runs it in the thread pool. It answers from the last
    # decision at once; the model call runs in the Strategist's background thread.
    @app.post("/intent")
    @app.post("/")
    def intent(body: dict | None = Body(None), x_bot_token: str | None = Header(None)):
        body = body if isinstance(body, dict) else {}
        tok = x_bot_token if x_bot_token is not None else body.get("token")
        check(tok)
        # S-P2 path-less form: CreateHTTPRequest(":8780") cannot carry a path, so the team table
        # arrives on "/" with {"kind": "team", ...}.
        if body.get("kind") == "team" and team_sink is not None:
            return team_sink(body)
        # rung 0 creep feed, same path-less form; never counted as an intent request
        if body.get("kind") == "creeps":
            return creeps_sink(body) if creeps_sink is not None else {"ok": True, "creeps": 0}
        return strategist.request_intent(body)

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
    parser.add_argument("--port", type=int, default=8780)
    parser.add_argument("--interval", type=float, default=5.0, help="seconds between strategy calls")
    args = parser.parse_args()
    token = os.environ.get("BOT_TOKEN", "mirx-bot")
    led = Ledger(LEDGER_PATH, machine="strategist")
    strategist = Strategist(Router(led), led, min_interval_s=args.interval,
                            captain_label=captain_label_from_env())
    print(f"Strategist bridge on http://127.0.0.1:{args.port}/intent (header X-Bot-Token or body token), "
          f"one background call every {args.interval:g} s")
    uvicorn.run(create_app(token, strategist), host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
