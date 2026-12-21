"""Offline tests for the end-to-end Dota bridge on the simulator (fake model, no network, no game)."""

from __future__ import annotations

import inspect
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import coach_page  # noqa: E402
import dota_sim_e2e  # noqa: E402

from fastapi.testclient import TestClient  # noqa: E402

from mirx.dota import bridge, gsi  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402


class FakeResult:
    def __init__(self, text):
        self.text = text
        self.served_model = "fake-model"
        self.prompt_tokens = 120
        self.completion_tokens = 3
        self.cached_tokens = 0
        self.latency_ms = 55
        self.cost_usd = 0.0002


class FakeRouter:
    def __init__(self, ledger, answers):
        self.ledger = ledger
        self.answers = list(answers)

    def call(self, kind, messages, task_id=None, label="", **kw):
        text = self.answers.pop(0) if self.answers else "farm"
        r = FakeResult(text)
        self.ledger.record(task_id=task_id, kind=kind, command=label, requested_model="auto",
                           served_model=r.served_model, prompt_tokens=r.prompt_tokens,
                           completion_tokens=r.completion_tokens, latency_ms=r.latency_ms,
                           cost_usd=r.cost_usd)
        return r


def test_intent_endpoint_runs_in_threadpool_not_on_the_event_loop(tmp_path):
    """The endpoint answers at once; the strategy call runs in the Strategist's background thread."""
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    strat = bridge.Strategist(FakeRouter(led, []), led, min_interval_s=0.0)
    app = bridge.create_app("tok", strat)
    for path in ("/intent", "/"):
        route = next(r for r in app.routes if getattr(r, "path", "") == path)
        assert not inspect.iscoroutinefunction(route.endpoint)


def test_decisions_record_latency_clock_and_source(tmp_path):
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    strat = bridge.Strategist(FakeRouter(led, ["push_lane", "nonsense"]), led, min_interval_s=10.0)
    c = TestClient(bridge.create_app("tok", strat))
    H = {"X-Bot-Token": "tok"}
    r1 = c.post("/intent", headers=H, json={"clock": 600, "gold_advantage": 100}).json()
    assert r1["source"] == "last" and r1["seq"] == 0 and r1["intent"] == "farm"
    assert strat.wait_idle(5)
    r1b = c.post("/intent", headers=H, json={"clock": 600, "gold_advantage": 100}).json()
    assert r1b["intent"] == "push_lane" and r1b["seq"] == 1 and r1b["age_s"] is not None
    strat.last_call_at = 0
    r2 = c.post("/intent", headers=H, json={"clock": 630, "gold_advantage": 200})
    assert strat.wait_idle(5)
    r2b = c.post("/intent", headers=H, json={"clock": 630, "gold_advantage": 200}).json()
    assert r2b["intent"] == "push_lane" and r2b["seq"] == 2   # nonsense keeps previous
    stats = c.get("/stats", headers=H).json()
    assert stats["calls"] == 2 and stats["fallbacks"] == 1 and stats["valid"] == 1
    assert stats["last_latency_s"] is not None and stats["median_latency_s"] is not None
    d = stats["decisions"]
    assert [x["clock"] for x in d] == [600, 630]
    assert d[0]["source"] == "model" and d[0]["valid"] is True and d[0]["served_model"] == "fake-model"
    assert d[0]["latency_s"] is not None and d[0]["tokens"] == 123 and d[0]["seq"] == 1
    assert d[1]["source"] == "fallback" and d[1]["valid"] is False and d[1]["intent"] == "push_lane"
    assert d[1]["seq"] == 2


def test_cached_answer_does_not_add_a_decision():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        led = Ledger(pathlib.Path(td) / "l.jsonl", machine="test")
        strat = bridge.Strategist(FakeRouter(led, ["farm", "group"]), led, min_interval_s=60.0)
        c = TestClient(bridge.create_app("tok", strat))
        H = {"X-Bot-Token": "tok"}
        c.post("/intent", headers=H, json={"clock": 10})
        assert strat.wait_idle(5)
        r = c.post("/intent", headers=H, json={"clock": 20}).json()
        assert r["source"] == "last" and r["intent"] == "farm" and r["seq"] == 1
        assert r["age_s"] is not None and r["last_latency_s"] is not None
        assert len(strat.decisions) == 1 and strat.calls == 1
        # the sync path inside the interval answers "cached" with the same intent and adds no decision
        cached = strat.decide({"clock": 30})
        assert cached["source"] == "cached" and cached["intent"] == "farm" and cached["seq"] == 1
        assert len(strat.decisions) == 1 and strat.calls == 1


def test_sim_match_intents_change_gold_towers_and_heroes():
    m = dota_sim_e2e.SimMatch()
    m.apply("farm")                                    # tick 1
    assert m.gold_adv == 500 and m.towers_d == 9 and m.heroes_r == 5
    m.apply("group")                                   # tick 2: kills one dire hero
    assert m.heroes_d == 4 and m.gold_adv == 750
    m.apply("attempt_objective")                       # tick 3: gold below 2500, and dire counterplay
    assert m.gold_adv == 600 and m.heroes_r == 3 and m.towers_d == 9
    m.gold_adv, m.heroes_r = 3000, 5
    m.apply("attempt_objective")                       # tick 4: success takes two dire towers
    assert m.towers_d == 7 and m.gold_adv == 3200
    m.apply("push_lane")                               # tick 5: enough gold and heroes -> one more tower
    assert m.towers_d == 6 and m.gold_adv == 3550
    m.apply("retreat")                                 # tick 6: heroes recover, no counterplay death
    assert m.heroes_r == 5
    m.heroes_r = 1
    m.apply("defend")                                  # tick 7: defended, no counterplay death
    assert m.heroes_r == 2


def test_sim_bot_state_matches_the_lua_stub_fields():
    lua = (ROOT / "src" / "mirx" / "dota" / "strategy_bridge.lua").read_text(encoding="utf-8")
    for key in dota_sim_e2e.SimMatch().bot_state():
        assert f'"{key}"' in lua, f"Lua stub does not post {key}"


def test_simulated_match_end_to_end_through_the_page_app():
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        led = Ledger(pathlib.Path(td) / "l.jsonl", machine="test")
        router = FakeRouter(led, ["farm", "push_lane", "attempt_objective", "defend",
                                  "buy Tango now; 900 gold unspent at 30s."])
        store = gsi.StateStore()
        strat = bridge.Strategist(router, led, min_interval_s=0.0, task_id="dota-bridge")
        svc = coach_page.CoachService(router, led, store, strat, min_interval_s=0.0, every_n_posts=1)
        app = coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat)
        c = TestClient(app)
        match = dota_sim_e2e.SimMatch()
        got = []
        for _ in range(3):
            assert c.post("/gsi?token=gsi-tok", json=match.gsi_post()).status_code == 200
            ans = c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json=match.bot_state()).json()
            assert ans["source"] == "last"
            got.append(ans["intent"])
            match.apply(ans["intent"])
            assert strat.wait_idle(5)                 # fake model answers at once
        st = c.get("/status").json()
        # each answer came from the decision before it; the last decision finished in the background
        assert got == ["farm", "farm", "push_lane"]
        assert st["clock"] == match.clock - 30 and st["intent"] == "attempt_objective"
        assert [d["intent"] for d in st["decisions"]] == ["farm", "push_lane", "attempt_objective"]
        assert len(st["decisions"]) == 3 and all(d["latency_s"] is not None for d in st["decisions"])
        assert st["last_latency_s"] is not None and st["median_latency_s"] is not None
        assert st["strategy_interval_s"] == 0.0
        assert [d["clock"] for d in st["decisions"]] == [600, 630, 660]
        assert st["bot"]["connected"] is True and st["bot"]["requests"] == 3
        assert st["bot"]["requests_per_minute"] >= 3
        assert st["bot"]["last_intent_delivered"]["intent"] == "attempt_objective"
        assert st["game_state"]["posts"] == 3 and st["game_state"]["age_s"] is not None
        assert "gsi-tok" not in json.dumps(st) and "bot-tok" not in json.dumps(st)
        html = c.get("/").text
        assert "Strategy decisions" in html and "Decision speed" in html and "came back" in html
        assert "Bots" in html and "Game state" in html and "botline" in html


def test_live_coach_keeps_at_most_one_tip_per_min_interval():
    import tempfile
    from mirx.dota import coach, gsi_sim
    with tempfile.TemporaryDirectory() as td:
        led = Ledger(pathlib.Path(td) / "l.jsonl", machine="test")
        router = FakeRouter(led, ["buy Tango now; 900 gold unspent at 30s."] * 2)
        live = coach.LiveCoach(router, led, min_interval_s=60.0, every_n_posts=1)
        store = gsi.StateStore()
        post = gsi_sim.synthetic_match()[1]          # clock 30, 900 gold
        first = live.on_state(store.update(post))
        second = live.on_state(store.update(post))
        assert first and second is None and live.stats.tips == 1 and len(router.answers) == 1
        live.last_ask_at = 0.0                       # pretend a minute passed
        third = live.on_state(store.update(post))
        assert third and live.stats.tips == 2


def test_live_coach_does_not_re_ask_every_poll_after_a_rejected_tip():
    import tempfile
    from mirx.dota import coach, gsi_sim
    with tempfile.TemporaryDirectory() as td:
        led = Ledger(pathlib.Path(td) / "l.jsonl", machine="test")
        router = FakeRouter(led, ["buy Refresher Orb now; 900 gold unspent at 30s.",
                                  "buy Tango now; 900 gold unspent at 30s."])
        live = coach.LiveCoach(router, led, min_interval_s=60.0, every_n_posts=1)
        store = gsi.StateStore()
        post = gsi_sim.synthetic_match()[1]          # clock 30, 900 gold
        assert live.on_state(store.update(post)) is None
        assert live.stats.rejected == 1 and len(router.answers) == 1     # one ask, not one per poll
        for _ in range(5):
            assert live.on_state(store.update(post)) is None
        assert live.stats.rejected == 1 and len(router.answers) == 1
        live.last_ask_at = 0.0
        assert live.on_state(store.update(post)) and live.stats.tips == 1


def test_live_coach_skips_menus_hero_select_and_posts_without_a_clock():
    import tempfile
    from mirx.dota import coach, gsi, gsi_sim
    with tempfile.TemporaryDirectory() as td:
        led = Ledger(pathlib.Path(td) / "l.jsonl", machine="test")
        router = FakeRouter(led, ["buy Tango now; 900 gold unspent at 30s."])
        live = coach.LiveCoach(router, led, min_interval_s=0.0, every_n_posts=1)
        store = gsi.StateStore()
        menu = {"map": {"game_state": "DOTA_GAMERULES_STATE_HERO_SELECTION", "clock_time": None},
                "player": {"gold": 0}}
        assert live.on_state(store.update(menu)) is None and live.stats.tips == 0 and len(router.answers) == 1
        assert live.on_state({"player": {"gold": 500}}) is None          # no clock: no tip
        assert live.stats.tips == 0 and len(router.answers) == 1
        post = store.update(gsi_sim.synthetic_match()[1])                # in progress, clock 30
        assert live.on_state(post) and live.stats.tips == 1


def test_strategist_writes_latest_intent_file(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    out = tmp_path / "runs" / "dota_intent.json"
    strat = bridge.Strategist(FakeRouter(led, ["retreat", "group"]), led, min_interval_s=0.0,
                              intent_file=out)
    strat.decide({"clock": 200, "team": "radiant"})
    first = json.loads(out.read_text())
    assert first == {"intent": "retreat", "seq": 1, "clock": 200, "at": first["at"], "source": "model"}
    strat.decide({"clock": 260, "team": "radiant"})
    second = json.loads(out.read_text())
    assert second["intent"] == "group" and second["clock"] == 260 and second["seq"] == 2
    assert not (tmp_path / "runs" / "dota_intent.json.tmp").exists()
    # a failed write path (directory where the file should be) never breaks a decision
    bad = tmp_path / "bad"
    bad.mkdir()
    strat2 = bridge.Strategist(FakeRouter(led, ["farm"]), led, min_interval_s=0.0, intent_file=bad)
    assert strat2.decide({"clock": 10})["intent"] == "farm"


def test_captain_override_in_simulated_match_then_nexus_resumes(tmp_path):
    import time
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    router = FakeRouter(led, ["push_lane", "defend"])
    store = gsi.StateStore()
    strat = bridge.Strategist(router, led, min_interval_s=0.0, task_id="dota-bridge")
    svc = coach_page.CoachService(router, led, store, strat, min_interval_s=0.0, every_n_posts=1)
    app = coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat)
    c = TestClient(app)
    match = dota_sim_e2e.SimMatch()
    c.post("/gsi?token=gsi-tok", json=match.gsi_post())
    c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json=match.bot_state())
    assert strat.wait_idle(5)                                    # Nexus picks push_lane
    r = c.post("/captain", json={"text": "group up", "seconds": 30}).json()
    assert r["ok"] and r["intent"] == "group"
    a = c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json=match.bot_state()).json()
    assert a["intent"] == "group" and a["source"] == "captain" and a["decider"] == "captain"
    assert c.get("/status").json()["decider"] == "captain"
    strat.override_until = time.time() - 1
    c.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json=match.bot_state())
    assert strat.wait_idle(5)
    st = c.get("/status").json()
    assert st["decider"] == "Nexus" and st["intent"] == "defend"
    assert [d["source"] for d in st["decisions"]] == ["model", "captain", "model"]
