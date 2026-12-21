"""End-to-end Dota bridge run on the simulator (the game is never launched).

Starts the real coach page service (`scripts/linux/coach_page.py`) as its own process on 127.0.0.1,
then plays a made-up local match the way the bot script does:

  every tick:  GSI state -> POST /gsi   (what the game would send)
               compact state -> POST /intent with X-Bot-Token   (what the Lua stub sends)
               the returned intent is applied to the simulated match (gold, towers, heroes alive)

Nexus Auto (`auto`, kind `strategy`) picks one intent every `--strategy-interval` seconds (5 s
default); within the window the bridge answers "cached" with the previous intent. At the end the
script checks the bridge, the page (/status) and the ledger, and writes runs/dota_sim_e2e.json.

    .venv/bin/python scripts/linux/dota_sim_e2e.py
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import secrets
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from mirx.dota import bridge, gsi_sim  # noqa: E402
from mirx.ledger import read  # noqa: E402

VALID = set(bridge.INTENTS)


class SimMatch:
    """A tiny deterministic stand-in for a local bot match. Intents change gold, towers and heroes."""

    def __init__(self, clock: int = 600):
        self.clock = clock
        self.heroes_r, self.heroes_d = 5, 5
        self.gold_adv = 0
        self.towers_r, self.towers_d = 9, 9
        self.ticks = 0
        self.deaths = 0

    def bot_state(self) -> dict:
        """The compact state the Lua stub posts to /intent (real Valve getter fields)."""
        return {
            "token": "sim-bot-token",
            "clock": self.clock, "team": "radiant",
            "heroes_alive_radiant": self.heroes_r, "heroes_alive_dire": self.heroes_d,
            "towers_alive_radiant": self.towers_r, "towers_alive_dire": self.towers_d,
            "barracks_alive_radiant": 6, "barracks_alive_dire": 6,
            "lane_front_mid_radiant": 100 + self.ticks * 3,
            "lane_front_mid_dire": 200 - self.ticks * 2,
            "roshan_kill_time": 0,
            "hero_kills_radiant": self.ticks // 4, "hero_kills_dire": self.deaths,
            "hero_levels_radiant": 5 + self.ticks, "hero_levels_dire": 5 + self.ticks,
        }

    def apply(self, intent: str) -> None:
        """What the scripted bots do with the team intent during this tick."""
        if intent == "push_lane":
            self.gold_adv += 350
            if self.gold_adv > 800 and self.heroes_r >= self.heroes_d:
                self.towers_d = max(0, self.towers_d - 1)
        elif intent == "farm":
            self.gold_adv += 500
        elif intent == "defend":
            self.gold_adv += 150
            self.heroes_r = min(5, self.heroes_r + 1)
        elif intent == "group":
            self.gold_adv += 250
            if self.heroes_r >= self.heroes_d and self.heroes_d > 0:
                self.heroes_d -= 1
        elif intent == "retreat":
            self.heroes_r = min(5, self.heroes_r + 2)
            self.gold_adv += 100
        elif intent == "attempt_objective":
            if self.gold_adv >= 2500 and self.heroes_r >= self.heroes_d:
                self.towers_d = max(0, self.towers_d - 2)
                self.gold_adv += 200
            else:
                self.gold_adv -= 150
                self.heroes_r = max(1, self.heroes_r - 1)
        # dire counterplay: every third tick an unguarded radiant hero dies
        self.ticks += 1
        if self.ticks % 3 == 0 and intent not in ("defend", "retreat"):
            self.heroes_r = max(1, self.heroes_r - 1)
            self.deaths += 1
        self.gold_adv = max(-3000, min(9000, self.gold_adv))
        self.clock += 30

    def gsi_post(self, shape: str = "player") -> dict:
        """One GSI post describing the current simulated match (player or spectator shape)."""
        alive = self.heroes_r > 0
        gold = max(0, 600 + self.ticks * 250 + max(0, self.gold_adv) // 2)
        return gsi_sim.post(self.clock, gold, 1 + self.ticks, alive=alive, deaths=self.deaths,
                            kills=self.ticks // 4, item_count=min(6, 1 + self.ticks // 2),
                            health=600 if alive else 0, last_hits=self.ticks * 5, shape=shape)


def _post(url: str, body: dict, headers: dict | None = None, timeout: float = 30.0) -> dict:
    req = urllib.request.Request(url, method="POST", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def _get(url: str, headers: dict | None = None, timeout: float = 5.0) -> dict:
    req = urllib.request.Request(url, headers=headers or {})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode() or "{}")


def run(port: int, strategy_interval: float, tick: float, ticks: int, tip_interval: float,
        ledger: Path, out: Path, gsi_token: str | None = None, bot_token: str | None = None,
        start_delay: float = 0.0, captain_text: str | None = "group up",
        captain_seconds: float = 4.0, captain_tick: int = 2) -> dict:
    gsi_token = gsi_token or secrets.token_hex(8)
    bot_token = bot_token or secrets.token_hex(8)
    base = f"http://127.0.0.1:{port}"
    if ledger.exists():
        ledger.unlink()
    env = dict(os.environ, GSI_TOKEN=gsi_token, BOT_TOKEN=bot_token)
    proc = subprocess.Popen(
        [sys.executable, str(ROOT / "scripts" / "linux" / "coach_page.py"), "--port", str(port),
         "--strategy-interval", str(strategy_interval), "--interval", str(tip_interval),
         "--every-n-posts", "3", "--ledger", str(ledger)],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    try:
        ready = False
        for _ in range(150):
            try:
                _get(base + "/status", timeout=1)
                ready = True
                break
            except Exception:
                if proc.poll() is not None:
                    break
                time.sleep(0.1)
        if not ready:
            log = proc.stdout.read() if proc.stdout else ""
            return {"pass": False, "error": "coach page did not start", "log_tail": log[-800:]}

        match = SimMatch()
        exchanges = []
        captain_resp = None
        for i in range(ticks):
            post = match.gsi_post(shape="spectator" if i % 2 else "player")
            _post(f"{base}/gsi?token={gsi_token}", post)
            state = match.bot_state()
            # The game's Lua sends the state and returns at once; the model decides in the background.
            t0 = time.perf_counter()
            ans = _post(f"{base}/intent", state, {"X-Bot-Token": bot_token})
            rtt = round(time.perf_counter() - t0, 3)
            intent = ans.get("intent")
            exchanges.append({"tick": i, "clock": state["clock"],
                              "towers_alive_dire": state["towers_alive_dire"],
                              "heroes_alive_radiant": state["heroes_alive_radiant"],
                              "intent": intent, "seq": ans.get("seq"), "age_s": ans.get("age_s"),
                              "source": ans.get("source"), "decider": ans.get("decider"),
                              "override_remaining_s": ans.get("override_remaining_s"),
                              "rtt_s": rtt, "latency_s": ans.get("last_latency_s")})
            if intent in VALID:
                match.apply(intent)
            if captain_text and i == captain_tick:
                captain_resp = _post(f"{base}/captain", {"text": captain_text, "seconds": captain_seconds})
            if i < ticks - 1:
                time.sleep(start_delay + tick)

        # let the coach poller see the last GSI post and any in-flight decision finish
        time.sleep(2.5)
        status = _get(base + "/status")
        stats = _get(base + "/stats", {"X-Bot-Token": bot_token})
        html = urllib.request.urlopen(base + "/", timeout=5).read().decode()
        rows = read(ledger) if ledger.exists() else []
        strat_rows = [r for r in rows if r.get("kind") == "strategy" and r.get("command") == "team intent"]
        decisions = status.get("decisions") or []
        model_decisions = [d for d in decisions if d.get("source") == "model"]
        engine_decisions = [d for d in decisions if d.get("source") != "captain"]
        lats = sorted(d["latency_s"] for d in engine_decisions if isinstance(d.get("latency_s"), (int, float)))

        def pct(values, q):
            if not values:
                return None
            k = max(0, min(len(values) - 1, int(q * len(values) + 0.999999) - 1))
            return values[k]
        p50_lat = round(statistics.median(lats), 3) if lats else None
        p90_lat = round(pct(lats, 0.90), 3) if lats else None
        seqs = [e["seq"] for e in exchanges if e.get("seq") is not None]

        checks = {
            "service_started": ready,
            "all_intents_valid": all(e["intent"] in VALID for e in exchanges),
            "answers_at_once": max(e["rtt_s"] for e in exchanges) < 0.5,
            "seq_present_and_nondecreasing": len(seqs) == len(exchanges) and
                                             all(b >= a for a, b in zip(seqs, seqs[1:])),
            "model_decisions_at_least_2": len(model_decisions) >= 2,
            "no_fallbacks": stats.get("fallbacks") == 0 and stats.get("calls") == len(engine_decisions),
            "ledger_strategy_rows_match": len(strat_rows) == len(model_decisions) and
                                          all(r.get("served_model") for r in strat_rows),
            "status_intent_matches_last": bool(decisions) and
                                          status.get("intent") == decisions[-1]["intent"],
            "status_clock_matches_last_gsi": status.get("clock") == exchanges[-1]["clock"],
            "decisions_have_latency": all(d.get("latency_s") is not None for d in engine_decisions) and
                                      len(model_decisions) == len(engine_decisions),
            "median_latency_shown": status.get("median_latency_s") is not None,
            "bot_requests_counted": stats.get("requests") == ticks and stats.get("last_request_age_s") is not None,
            "page_has_readouts": all(k in html for k in ("Current team intent", "Game clock", "Decision speed",
                                                          "Strategy decisions", "Bots", "Game state")),
            "page_status_has_no_tokens": gsi_token not in json.dumps(status) and bot_token not in json.dumps(status),
            "memory_events_recorded": bool(
                (status.get("memory") or {}).get("events", 0) > 0 and
                "item_gained" in ((status.get("memory") or {}).get("types") or [])),
        }
        if captain_text and captain_tick < ticks - 1:
            after = [e for e in exchanges if e["tick"] > captain_tick]
            checks["captain_override_applied"] = bool(
                captain_resp and captain_resp.get("ok") and captain_resp.get("intent") == "group" and
                any(e.get("decider") == bridge.DEFAULT_CAPTAIN_LABEL and e["intent"] == "group" for e in after))
            checks["captain_expires_nexus_resumes"] = bool(
                after and after[-1].get("decider") == "Nexus" and
                status.get("decider") == "Nexus" and status.get("override_remaining_s") == 0)
        else:
            checks["captain_override_applied"] = True
            checks["captain_expires_nexus_resumes"] = True
        result = {
            "date": time.strftime("%Y-%m-%d %H:%M:%S"), "machine": __import__("socket").gethostname(),
            "port": port, "strategy_interval_s": strategy_interval, "tick_s": tick, "ticks": ticks,
            "pass": all(checks.values()), "checks": checks,
            "model_decisions": len(model_decisions),
            "fallbacks": stats.get("fallbacks", 0),
            "answers_from_last": sum(1 for e in exchanges if e["source"] == "last"),
            "bot_requests": ticks,
            "decision_latencies_p50_s": p50_lat,
            "decision_latencies_p90_s": p90_lat,
            "latency_samples": len(lats),
            "max_rtt_s": max(e["rtt_s"] for e in exchanges),
            "distinct_intents": sorted({e["intent"] for e in exchanges} | {d["intent"] for d in decisions}),
            "last_latency_s": status.get("last_latency_s"), "median_latency_s": status.get("median_latency_s"),
            "served_models": sorted({r.get("served_model") for r in strat_rows if r.get("served_model")}),
            "strategy_tokens": sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in strat_rows),
            "strategy_cost_usd": (round(sum(r["cost_usd"] for r in strat_rows), 6)
                                  if strat_rows and all(r.get("cost_usd") is not None for r in strat_rows) else None),
            "captain": captain_resp,
            "exchanges": exchanges,
            "status_summary": {k: status.get(k) for k in ("clock", "intent", "intent_calls", "last_latency_s",
                                                           "median_latency_s", "strategy_interval_s", "posts",
                                                           "latest_tip", "bot", "game_state", "memory")},
            "decisions": decisions,
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(result, indent=2), encoding="utf-8")
        return result
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=18780)
    parser.add_argument("--strategy-interval", type=float, default=5.0)
    parser.add_argument("--tick", type=float, default=2.0, help="seconds between simulated bot ticks")
    parser.add_argument("--ticks", type=int, default=8)
    parser.add_argument("--tip-interval", type=float, default=20.0)
    parser.add_argument("--ledger", default=str(ROOT / "runs" / "dota_sim_e2e.jsonl"))
    parser.add_argument("--out", default=str(ROOT / "runs" / "dota_sim_e2e.json"))
    parser.add_argument("--no-captain", action="store_true", help="skip the captain override step")
    args = parser.parse_args()
    res = run(args.port, args.strategy_interval, args.tick, args.ticks, args.tip_interval,
              Path(args.ledger), Path(args.out), captain_text=None if args.no_captain else "group up")
    summary = {k: v for k, v in res.items() if k not in ("exchanges", "decisions")}
    print(json.dumps(summary, indent=2))
    for e in res.get("exchanges", []):
        print(f"  t={e['clock']:>4}s towers_dire={e['towers_alive_dire']} "
              f"heroes_r={e['heroes_alive_radiant']} -> {e['intent']} (seq={e.get('seq')}, "
              f"age={e.get('age_s')} s, answer {e['rtt_s']} s, {e.get('decider')})")
    for d in res.get("decisions", []):
        print(f"  decision seq={d.get('seq')} clock={d.get('clock')} -> {d['intent']} ({d['source']}"
              + (f", {d.get('latency_s')} s, {d.get('served_model')}" if d.get("served_model") else "") + ")")
    print("DOTA BRIDGE E2E:", "PASS" if res.get("pass") else "FAIL")
    return 0 if res.get("pass") else 1


if __name__ == "__main__":
    raise SystemExit(main())
