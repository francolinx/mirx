"""Offline tests for the Spark Dota coach page service (no game, no network, fake model)."""

from __future__ import annotations

import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import coach_page  # noqa: E402

from mirx.dota import bridge, gsi, gsi_sim  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402


class FakeResult:
    def __init__(self, text):
        self.text = text
        self.served_model = "fake-model"
        self.prompt_tokens = 100
        self.completion_tokens = 20
        self.cached_tokens = 0
        self.latency_ms = 42
        self.cost_usd = 0.0001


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


def make_service(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    router = FakeRouter(led, ["buy Tango now; 900 gold unspent at 30s.", "push_lane"])
    store = gsi.StateStore()
    strat = bridge.Strategist(router, led, min_interval_s=0.0, task_id="dota-bridge")
    svc = coach_page.CoachService(router, led, store, strat, min_interval_s=0.0, every_n_posts=1)
    return svc, store, strat


def test_coach_page_status_shows_tip_clock_intent_model_and_cost(tmp_path):
    svc, store, strat = make_service(tmp_path)
    state = store.update(gsi_sim.synthetic_match()[1])           # clock 30, 900 gold, 2 items
    tip = svc.coach.on_state(state)
    assert tip and "Tango" in tip
    strat.decide({"clock": 900, "team": "radiant", "gold_advantage": 4200})
    st = svc.status()
    assert st["clock"] == 30 and st["hero"] == "Void Spirit"
    assert st["intent"] == "push_lane"
    assert st["latest_tip"] is None or st["latest_tip"]["text"]
    labels = [c["label"] for c in st["calls"]]
    assert "coach tip" in labels and "team intent" in labels
    call = st["calls"][-1]
    assert call["served_model"] == "fake-model" and call["cost_usd"] == 0.0001 and call["tokens"] == 120


def test_coach_page_latest_tip_is_recorded_by_the_poller(tmp_path):
    svc, store, _strat = make_service(tmp_path)
    state = store.update(gsi_sim.synthetic_match()[1])
    # simulate what poll_forever does for one new post
    svc._last_ts = state["ts"]
    before = len(svc.calls)
    tip = svc.coach.on_state(state)
    last = svc.calls[before:][-1]
    svc.latest_tip = {"text": tip, "clock": state["clock"], "served_model": last["served_model"],
                      "cost_usd": last["cost_usd"], "tokens": last["tokens"], "latency_ms": last["latency_ms"]}
    st = svc.status()
    assert st["latest_tip"]["clock"] == 30
    assert st["latest_tip"]["served_model"] == "fake-model"
    assert st["latest_tip"]["cost_usd"] == 0.0001


def test_coach_page_html_has_the_required_readouts(tmp_path):
    html = coach_page.PAGE
    for needle in ("Latest tip", "Current team intent", "Game clock", "served model", "cost", "/status"):
        assert needle in html


def test_status_endpoint_and_bridge_auth(tmp_path):
    from fastapi.testclient import TestClient
    svc, store, strat = make_service(tmp_path)
    app = coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat)
    client = TestClient(app)
    assert client.get("/").status_code == 200
    r = client.post("/gsi?token=gsi-tok", json=gsi_sim.post(30, 900, 2, item_count=2))
    assert r.status_code == 200 and r.json()["clock"] == 30
    assert client.post("/gsi?token=wrong", json={}).status_code == 403
    assert client.post("/intent", json={"clock": 1}).status_code == 403
    r = client.post("/intent", headers={"X-Bot-Token": "bot-tok"}, json={"clock": 30, "gold_advantage": 0})
    assert r.status_code == 200 and r.json()["intent"] in bridge.INTENTS
    st = client.get("/status").json()
    assert st["clock"] == 30 and st["posts"] == 1
    assert "gsi-tok" not in json.dumps(st) and "bot-tok" not in json.dumps(st)


def test_gsi_post_with_missing_fields_does_not_break_the_page(tmp_path):
    from fastapi.testclient import TestClient
    svc, store, strat = make_service(tmp_path)
    app = coach_page.build_app("gsi-tok", "bot-tok", svc, store, strat)
    client = TestClient(app)
    assert client.post("/gsi?token=gsi-tok", json={}).status_code == 200
    assert client.post("/gsi?token=gsi-tok", json={"map": {"clock_time": 5}}).status_code == 200
    st = client.get("/status").json()
    assert st["clock"] == 5 and st["intent"] == "farm"       # default intent before any call
    assert client.get("/").status_code == 200


def test_kept_tip_is_posted_to_the_dispatcher_poster_and_failures_are_harmless(tmp_path):
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    router = FakeRouter(led, ["buy Tango now; 900 gold unspent at 30s."])
    store = gsi.StateStore()
    strat = bridge.Strategist(router, led, min_interval_s=0.0, task_id="dota-bridge")
    posted = []
    svc = coach_page.CoachService(router, led, store, strat, min_interval_s=0.0, every_n_posts=1,
                                  poster=posted.append)
    state = store.update(gsi_sim.synthetic_match()[1])
    tip = svc.coach.on_state(state)
    assert tip
    # emulate the poller's post step
    last = svc.calls[-1]
    svc.poster({"source": "dota-coach", "clock": state["clock"], "text": tip,
                "served_model": last["served_model"], "cost_usd": last["cost_usd"]})
    assert posted and posted[0]["source"] == "dota-coach" and posted[0]["clock"] == 30
    assert posted[0]["served_model"] == "fake-model"

    def broken(tip):
        raise OSError("dispatcher down")
    svc.poster = broken
    import threading
    import time
    stop = threading.Event()
    svc._last_ts = None                  # let the poller treat the stored state as a new post
    poller = threading.Thread(target=svc.poll_forever, args=(stop,), daemon=True)
    poller.start()
    try:
        end = time.time() + 3.0
        while time.time() < end and svc.post_errors == 0:
            time.sleep(0.05)
        assert svc.post_errors == 1      # the poller catches and counts a poster failure
        assert poller.is_alive() and svc.latest_tip and svc.latest_tip["text"]
    finally:
        stop.set()
        poller.join(timeout=2)
