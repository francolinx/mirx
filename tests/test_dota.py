"""Offline tests for Phase D: GSI receiver, validator, coach, review, strategist bridge."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from mirx import ledger as ledger_mod
from mirx.dota import bridge, coach, gsi, gsi_sim, review, validator
from mirx.router import Router

TOKEN = "gsi-secret"


class FakeClient:
    """Returns queued texts for non-streamed calls; records requests."""
    def __init__(self, replies, sleep_s=0.0):
        self.replies, self.calls = list(replies), []
        self.sleep_s = sleep_s
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        import time as _time
        self.calls.append(kw)
        if self.sleep_s:
            _time.sleep(self.sleep_s)
        text = self.replies.pop(0) if self.replies else ""
        usage = SimpleNamespace(prompt_tokens=200, completion_tokens=40, prompt_tokens_details=None)
        return SimpleNamespace(model="m-auto", usage=usage, choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


def router_with(tmp_path, replies):
    client = FakeClient(replies)
    led = ledger_mod.Ledger(tmp_path / "l.jsonl")
    return Router(led, client=client, prices={}), led, client


# ---------- WP13 GSI ----------

def test_gsi_rejects_wrong_token_and_keeps_rolling_state():
    app = gsi.create_app(TOKEN)
    c = TestClient(app)
    assert c.post("/gsi", json=gsi_sim.post(0, 600, 1)).status_code == 403
    assert c.get("/state").status_code == 403
    assert c.post("/gsi", json=["not", "an", "object"], headers={"X-GSI-Token": TOKEN}).status_code == 400
    for p in gsi_sim.synthetic_match():
        r = c.post(f"/gsi?token={TOKEN}", json=p)
        assert r.status_code == 200
    s = c.get(f"/state?token={TOKEN}").json()["state"]
    assert s["hero"] == "npc_dota_hero_void_spirit"
    assert s["level"] == 7 and s["gold"] == 3400 and s["clock"] == 240
    assert "item_blink" in s["items"] and s["abilities"]
    assert len(s["recent_events"]) >= 0 and s["deaths"] == 1 and s["alive"] is True


def test_gsi_partial_posts_merge_into_rolling_state():
    store = gsi.StateStore()
    store.update({"map": {"clock_time": 10}})
    store.update({"player": {"gold": 500}})
    cur = store.current()
    assert cur["clock"] == 10 and cur["gold"] == 500


# ---------- WP14 coach ----------

def test_validator_rejects_invented_hero_and_accepts_facts():
    facts = {"clock": 180, "hero": "Void Spirit", "level": 6, "gold": 2900, "items": ["Boots of Speed", "Blink Dagger"],
             "deaths": 1, "alive": True}
    strings, numbers = validator.allowed_from(facts)
    assert validator.validate_text("You have 2900 gold at 3:00; finish Blink Dagger and push.", strings, numbers)[0]
    ok, bad = validator.validate_text("Buy a Morphling Blink Dagger now.", strings, numbers)
    assert not ok and "Morphling" in bad
    ok, bad = validator.validate_text("You have 9999 gold, buy a Refresher Orb.", strings, numbers)
    assert not ok and "9999" in bad and "Refresher" in bad


def test_coach_drops_invented_tip_and_keeps_valid_one(tmp_path):
    router, led, client = router_with(tmp_path, [
        "Buy a Morphling and fight at 9:59.",
        "You have 3400 gold at 4:00; finish Blink Dagger and push the lane.",
    ])
    c = coach.LiveCoach(router, led, min_interval_s=0)
    store = gsi.StateStore()
    final = None
    for p in gsi_sim.synthetic_match():
        final = store.update(p)
    first = c.on_state(final)             # invented hero + invented timestamp -> dropped
    assert first is None and c.stats.rejected == 1
    c.last_tip_at = None
    tip = c.on_state(final)               # facts-only tip -> kept
    assert tip and "Blink Dagger" in tip and c.stats.tips == 1
    assert any("Morphling" in e for e in c.stats.rejected_examples)
    rows = ledger_mod.read(led.path)
    assert any("tip rejected" in (r.get("note") or "") for r in rows)
    assert all(call["model"] == "auto" for call in client.calls)


def test_coach_key_events_detect_death_gold_swing_and_item():
    prev = {"alive": True, "gold": 1000, "items": ["Boots of Speed"]}
    cur = {"alive": False, "gold": 1600, "items": ["Boots of Speed", "Blink Dagger"]}
    ev = coach.key_events(prev, cur)
    assert "hero_died" in ev and "gold_gain_600" in ev and any(e.startswith("item_completed_") for e in ev)


# ---------- WP15 review ----------

def test_review_timeline_built_from_sample_match_and_invented_claim_rejected(tmp_path):
    import json
    from pathlib import Path
    match = json.loads((Path(__file__).resolve().parents[1] / "samples" / "match_9149377385.json").read_text(encoding="utf-8"))
    heroes, items = review.load_names()
    facts = review.build_timeline(match, heroes, items)
    assert facts["match_id"] == 9149377385 and len(facts["players"]) == 10
    assert len(facts["timeline"]) > 5 and facts["players"][0]["hero"] == "Void Spirit"
    router, led, _ = router_with(tmp_path, ["Mistake 1: you played Morphling badly [players[0].kills_log]."])
    text, ok, bad = review.make_review(router, facts)
    assert not ok and "Morphling" in bad
    valid = "What went well: Void Spirit had 10 kills [players[0].kills_log]."
    strings, numbers = validator.allowed_from(facts)
    assert validator.validate_text(valid, strings, numbers)[0]


# ---------- WP16 bridge ----------

def test_bridge_answers_at_once_and_decides_in_the_background(tmp_path):
    """POST /intent answers from the last decision at once; Nexus runs in the background."""
    import time
    router, led, client = router_with(tmp_path, ["push_lane", "nonsense intent", ""])
    client.sleep_s = 0.4
    strat = bridge.Strategist(router, led, min_interval_s=10.0)
    c = TestClient(bridge.create_app("bot-token", strat))
    H = {"X-Bot-Token": "bot-token"}
    assert c.post("/intent", json={"gold": 100}, headers={}).status_code == 403
    t0 = time.perf_counter()
    r1 = c.post("/intent", json={"gold": 100}, headers=H).json()
    assert time.perf_counter() - t0 < 0.25                  # never waits on the 0.4 s model call
    assert r1["intent"] == "farm" and r1["source"] == "last" and r1["seq"] == 0 and r1["age_s"] is None
    assert strat.wait_idle(5)
    r2 = c.post("/intent", json={"gold": 200}, headers=H).json()
    assert r2["intent"] == "push_lane" and r2["seq"] == 1 and r2["age_s"] is not None
    assert len(client.calls) == 1                           # at most one call per 10 s
    strat.last_call_at = 0                                  # pretend 10 s passed
    c.post("/intent", json={"gold": 300}, headers=H)
    assert strat.wait_idle(5)
    r3 = c.post("/intent", json={"gold": 300}, headers=H).json()
    assert r3["intent"] == "push_lane" and r3["seq"] == 2   # invalid -> previous intent kept
    strat.last_call_at = 0
    c.post("/intent", json={"gold": 400}, headers=H)
    assert strat.wait_idle(5)
    r4 = c.post("/intent", json={"gold": 400}, headers=H).json()
    assert r4["intent"] == "push_lane" and r4["seq"] == 3   # empty -> previous intent kept
    assert strat.calls == 3 and strat.fallbacks == 2 and strat.valid == 1
    stats = c.get("/stats", headers=H).json()
    assert stats["intent"] == "push_lane" and stats["calls"] == 3
    assert stats["requests"] >= 4 and stats["last_request_age_s"] is not None
    assert stats["last_intent_delivered"]["intent"] == "push_lane"
    assert stats["last_intent_delivered"]["seq"] == 3
    assert [d["source"] for d in stats["decisions"]] == ["model", "fallback", "fallback"]
    assert [d["seq"] for d in stats["decisions"]] == [1, 2, 3]


def test_bridge_accepts_token_in_body_and_pathless_post_and_strips_token_from_state(tmp_path):
    router, led, client = router_with(tmp_path, ["defend"])
    strat = bridge.Strategist(router, led, min_interval_s=10.0)
    c = TestClient(bridge.create_app("bot-token", strat))
    assert c.post("/", json={"token": "wrong", "clock": 1}).status_code == 403
    r = c.post("/", json={"token": "bot-token", "clock": 1, "team": "radiant"}).json()
    assert r["source"] == "last" and r["intent"] == "farm"
    assert strat.wait_idle(5)
    # token came in the body, was stripped, and is not in the state sent to the model
    sent = client.calls[0]["messages"][1]["content"]
    assert "bot-token" not in sent and '"clock": 1' in sent
    r2 = c.post("/intent", headers={"X-Bot-Token": "bot-token"}, json={"clock": 2}).json()
    assert r2["intent"] == "defend" and r2["seq"] == 1
    assert len(client.calls) == 1


def test_bridge_does_not_start_two_model_calls_at_once(tmp_path):
    import time
    router, led, client = router_with(tmp_path, ["farm", "group"])
    client.sleep_s = 0.3
    strat = bridge.Strategist(router, led, min_interval_s=0.0)
    c = TestClient(bridge.create_app("tok", strat))
    H = {"X-Bot-Token": "tok"}
    c.post("/intent", headers=H, json={"clock": 1})
    c.post("/intent", headers=H, json={"clock": 2})         # worker still busy
    c.post("/intent", headers=H, json={"clock": 3})
    assert strat.wait_idle(5)
    assert len(client.calls) == 1                           # one in flight at a time
    c.post("/intent", headers=H, json={"clock": 4})
    assert strat.wait_idle(5)
    assert len(client.calls) == 2


def test_parse_intent_accepts_exact_word_or_unambiguous_chatter_and_rejects_ambiguity():
    assert bridge.parse_intent("push_lane") == "push_lane"
    assert bridge.parse_intent("  Retreat. ") == "retreat"
    assert bridge.parse_intent("retreat? wait exact word list: retreat.") == "retreat"
    assert bridge.parse_intent("attempt_objective") == "attempt_objective"
    assert bridge.parse_intent("") is None
    assert bridge.parse_intent("nonsense intent") is None
    assert bridge.parse_intent("push_lane or defend") is None      # two different intents
    assert bridge.parse_intent("I would farm maybe") == "farm"     # one distinct intent token


def test_bridge_recovers_from_unambiguous_model_chatter(tmp_path):
    router, led, client = router_with(tmp_path, ["retreat? wait exact word list: retreat."])
    strat = bridge.Strategist(router, led, min_interval_s=0.0)
    res = strat.decide({"clock": 900})
    assert res["intent"] == "retreat" and res["source"] == "model" and strat.fallbacks == 0


# ---------- WP17 meeting trigger ----------

def test_meeting_parse_rejects_quotes_not_in_transcript():
    from mirx import meeting
    lines = [{"speaker": "Maya", "text": "I'll send the price comparison after this call."},
             {"speaker": "Tom", "text": "Sounds good."}]
    ok = meeting.parse_commitments('[{"quote": "I\'ll send the price comparison after this call.", "speaker": "Maya", "task": "Send price comparison"}]', lines)
    assert len(ok) == 1 and ok[0].line_index == 0 and ok[0].speaker == "Maya"
    invented = meeting.parse_commitments('[{"quote": "I will call the bank tomorrow", "speaker": "Tom", "task": "Call bank"}]', lines)
    assert invented == []
    assert meeting.parse_commitments("not json", lines) == []


def test_meeting_watcher_dedupes_and_posts_drafts_to_approval_queue(tmp_path):
    import json
    from fastapi.testclient import TestClient
    from mirx import meeting
    from mirx.server.dispatcher import create_app
    sample = json.loads((__import__("pathlib").Path(__file__).resolve().parents[1] / "samples" / "meeting_sample.json").read_text(encoding="utf-8"))
    router, led, _ = router_with(tmp_path, [
        '[]',
        '[]',
        '[]',
        '[{"quote": "I\'ll send the price comparison to the team right after this call.", "speaker": "Maya", "task": "Send the price comparison to the team"}]',
        '[{"quote": "I\'ll send the price comparison to the team right after this call.", "speaker": "Maya", "task": "Send the price comparison to the team"}]',
    ])
    w = meeting.MeetingWatcher(router, led, window=3)
    found = []
    for line in sample["lines"][:6]:
        found += w.feed(line)
    assert len(found) == 1 and found[0].speaker == "Maya"      # second sighting is deduped
    app = create_app(db_path=tmp_path / "d.db", token="t")
    c = TestClient(app)
    H = {"X-Fleet-Token": "t"}
    aid = c.post("/api/drafts", headers=H, json={"intent": found[0].task, "speaker": found[0].speaker,
                                                "quote": found[0].quote}).json()["approval_id"]
    pending = c.get("/api/approvals", headers=H, params={"status": "pending"}).json()
    assert pending and pending[0]["id"] == aid and pending[0]["machine"] == "meeting"
    assert "price comparison" in pending[0]["command"] and "Maya" in pending[0]["rule"]


def test_lua_stub_only_talks_to_loopback():
    from pathlib import Path
    import re
    text = (Path(__file__).resolve().parents[1] / "src" / "mirx" / "dota" / "strategy_bridge.lua").read_text(encoding="utf-8")
    urls = re.findall(r"https?://[^\s\"']+", text)
    assert urls and all(u.startswith("http://127.0.0.1:") for u in urls)
    assert "INTENTS" not in text or "push_lane" in text
    for intent in ("push_lane", "defend", "farm", "group", "retreat", "attempt_objective"):
        assert intent in text
