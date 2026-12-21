"""P7 (built on the laptop for the Spark, simulator only): the live match object through the real
HTTP routes of the coach page, with a fake router. Runs on Windows too."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from types import SimpleNamespace

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
sys.path.insert(0, str(ROOT / "tests" / "linux"))

from mirx.dota import bridge, gsi, memory  # noqa: E402
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.dota.live import LiveMatch  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402

import coach_page  # noqa: E402

GSI_TOKEN, BOT_TOKEN = "gsi-tok", "bot-tok"


class FakeRouter:
    """Answers like `auto` would: a valid review whose moment is the window start, a short tip, an explain line."""

    def call(self, kind, messages, **kw):
        label = str(kw.get("label") or "")
        text = "back"
        if label == "death review":
            try:
                payload = json.loads(messages[1]["content"])
                s = int(payload["window"]["start_s"])
                text = json.dumps({"what_happened": "You died in lane.", "moment": f"{s // 60}:{s % 60:02d}",
                                   "other_choices": ["Back off earlier."], "habit": "Watch your health."})
            except Exception:  # noqa: BLE001
                text = json.dumps({"what_happened": "You died.", "moment": "0:00",
                                   "other_choices": ["Back off."], "habit": "Be careful."})
        elif label == "item tip":
            text = "Buy Tango."
        return SimpleNamespace(text=text, prompt_tokens=50, completion_tokens=20, cost_usd=0.0001,
                               served_model="fake-auto")


def _app(tmp_path):
    mem = memory.GameMemory(root=tmp_path)
    led = Ledger(tmp_path / "ledger.jsonl", machine="test")
    router = FakeRouter()
    live = LiveMatch(router, led, root=tmp_path, memory=mem).start()
    store = gsi.StateStore(memory=mem, on_post=live.on_post)
    store.live = live
    strategist = bridge.Strategist(router, led, min_interval_s=5.0, task_id="dota-test")
    service = coach_page.CoachService(router, led, store, strategist)
    app = coach_page.build_app(GSI_TOKEN, BOT_TOKEN, service, store, strategist)
    return TestClient(app), live, tmp_path


def _post_match(client, samples, feed=True, speed=0.0):
    for s in samples:
        r = client.post(f"/gsi?token={GSI_TOKEN}", json=s["player"])
        assert r.status_code == 200
        if feed:
            r = client.post("/team", json={"clock": s["clock"], "rows": s["team"]},
                            headers={"X-Bot-Token": BOT_TOKEN})
            assert r.status_code == 200
        if speed:
            time.sleep(1.0 / speed)


def _wait_deaths(client, n, timeout=20.0):
    end = time.time() + timeout
    while time.time() < end:
        st = client.get("/status").json()
        if len(st.get("deaths") or []) >= n:
            return st
        time.sleep(0.05)
    return client.get("/status").json()


def _mirror(samples):
    """The scripted match as a Dire player with player_id 7: sides swapped, every coordinate negated."""
    out = []
    for s in samples:
        rows = []
        for r in s["team"]:
            r2 = dict(r)
            r2["team"] = "dire" if r["team"] == "radiant" else "radiant"
            r2["x"], r2["y"] = -r["x"], -r["y"]
            if r.get("last_x") is not None:
                r2["last_x"], r2["last_y"] = -r["last_x"], -r["last_y"]
            if r.get("player_id") == 0:
                r2["player_id"] = 7
            rows.append(r2)
        post = json.loads(json.dumps(s["player"]))
        post["hero"]["xpos"], post["hero"]["ypos"] = -post["hero"]["xpos"], -post["hero"]["ypos"]
        post["player"]["team_name"] = "dire"
        post["player"]["player_slot"] = 7
        events = [dict(e, player_id=7) if e.get("player_id") == 0 else dict(e) for e in s["events"]]
        out.append({"clock": s["clock"], "player": post, "team": rows, "events": events})
    return out


def test_live_match_with_feed_records_samples_and_makes_four_cards(tmp_path):
    client, live, root = _app(tmp_path)
    samples = morphling_mid_samples()
    _post_match(client, samples, feed=True)
    st = _wait_deaths(client, 4)
    assert st["samples"] == 901
    assert len(st["deaths"]) == 4
    assert [d["death_t"] for d in st["deaths"]] == [860, 760, 510, 250]          # newest first
    assert st["deaths"][1]["deaths"] == [720, 760]                                # 12:00 and 12:40 share one window
    assert all(d["review"] and d["accepted"] for d in st["deaths"])
    assert st["deaths"][0]["zone"] == "enemy side of mid"
    lines = (root / "morphling-mid-sim" / "samples.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 901
    assert json.loads(lines[100])["game_clock_s"] == 100
    page = client.get("/deaths")
    assert page.status_code == 200 and "Death 1 - 4:10" in page.text and "SIMULATED MATCH" not in page.text
    assert "no review this time" not in page.text
    assert live.tracebacks == []


def test_live_match_without_a_team_feed_works_on_his_own_row_only(tmp_path):
    client, live, root = _app(tmp_path)
    samples = morphling_mid_samples()
    _post_match(client, samples, feed=False)
    st = _wait_deaths(client, 4)
    assert st["samples"] == 901 and len(st["deaths"]) == 4
    facts = st["deaths"][0]["facts"][0]
    assert facts["enemy_positions"] == "not available (bot feed not connected)"
    assert facts["enemies_within_1200"]["0"] == {"count": 0, "heroes": []}
    assert facts["killer"] == "not known (bot feed not connected)" and facts["no_enemy_near"] is False
    assert st["deaths"][0]["accepted"] is True
    assert live.tracebacks == []
    assert st["alerts"] == []                      # the detectors that need other heroes stay silent


def test_live_match_as_dire_flips_the_zones(tmp_path):
    client, live, root = _app(tmp_path)
    _post_match(client, _mirror(morphling_mid_samples()), feed=True)
    st = _wait_deaths(client, 4)
    assert st["samples"] == 901 and len(st["deaths"]) == 4
    assert st["side"] == "dire" and st["hero_live"] == "npc_dota_hero_morphling"
    zones = {d["death_t"]: d["zone"] for d in st["deaths"]}
    # the mirrored match is the same situation seen from the other side: his own side stays his own side
    assert zones[250] == "own side of mid" and zones[510] == "river" and zones[860] == "enemy side of mid"
    # the zone names flip for the same coordinates when the player is Dire
    from mirx.dota.deaths import zone_name
    assert zone_name(-729, -729) == "own side of mid" and zone_name(-729, -729, side="dire") == "enemy side of mid"
    assert zone_name(729, 729, side="dire") == "own side of mid"


def test_team_routes_check_token_types_and_limits(tmp_path):
    client, live, root = _app(tmp_path)
    assert client.get("/team", headers={"X-Bot-Token": "wrong"}).status_code == 403
    assert client.post("/team", json={"rows": []}, headers={"X-Bot-Token": "wrong"}).status_code == 403
    bad = client.post("/team", json={"rows": [{}] * 11}, headers={"X-Bot-Token": BOT_TOKEN})
    assert bad.status_code == 400
    big = client.post("/team", content=b"{" + b" " * 17000 + b"}", headers={"X-Bot-Token": BOT_TOKEN})
    assert big.status_code == 413
    rows = [{"player_id": 0, "team": "radiant", "hero": "npc_dota_hero_morphling", "level": "3", "x": 10,
             "y": "20", "visible": True, "unknown_field": "dropped", "net_worth": 500}]
    r = client.post("/team", json={"clock": 42, "rows": rows}, headers={"X-Bot-Token": BOT_TOKEN})
    assert r.status_code == 200 and r.json() == {"ok": True, "rows": 1}
    got = client.get("/team", headers={"X-Bot-Token": BOT_TOKEN}).json()
    row = got["rows"][0]
    assert row["player_id"] == 0 and row["level"] == 3 and row["y"] == 20 and "unknown_field" not in row
    assert got["connected"] is True and got["age_s"] is not None and got["age_s"] < 5


def test_deaths_are_worked_out_from_the_posts_and_the_game_shape_is_read(tmp_path):
    client, live, root = _app(tmp_path)
    samples = morphling_mid_samples()
    _post_match(client, samples[:60], feed=True)
    with live.lock:
        ev = [e for s in live.samples for e in s["events"]]
        assert any(e["type"] == "purchase" and e["item"] == "item_tango" for e in ev)
        assert not any(e["type"] == "death" for e in ev)
    _post_match(client, samples[60:511], feed=True)
    with live.lock:
        ev = [e for s in live.samples for e in s["events"]]
        assert any(e["type"] == "ability_used" and e["ability"] == "morphling_waveform" for e in ev)
    st = _wait_deaths(client, 1)
    assert len(st["deaths"]) == 1 and st["deaths"][0]["death_t"] == 250
    assert st["deaths"][0]["facts"][0]["tp_ready"] is False
    # teleport0 holds item_tpscroll while he carries the scroll (470..494) and is empty at 510
    with live.lock:
        s480 = next(s for s in live.samples if s["clock"] == 480)
        s510 = next(s for s in live.samples if s["clock"] == 510)
    assert s480["player"]["items"]["teleport0"]["name"] == "item_tpscroll"
    assert s510["player"]["items"]["teleport0"]["name"] == "empty"

def test_death_review_has_its_own_worker_never_behind_a_slow_tip(tmp_path):
    import threading
    live = LiveMatch(router=None, root=tmp_path)
    gate, done = threading.Event(), threading.Event()
    live._do_coach = lambda *a: gate.wait(5)        # a slow tip holding the tips/explains worker
    live._do_review = lambda times: done.set()
    live.start()
    try:
        live._enqueue(("coach", 0, {}, []))
        time.sleep(0.05)
        live._enqueue(("review", [250]))
        assert done.wait(1.0)                        # the review lands while the tip still runs
    finally:
        gate.set()
        live.stop()


def test_first_contact_live_lines_warn_without_feed_and_pass_with_death():
    import dota_first_contact as fc
    live_checks = fc.live_checks
    st = {"hero_live": "npc_dota_hero_morphling", "side": "radiant", "match": "m1", "samples": 120,
          "team": {"connected": False, "rows": []}, "deaths": []}
    checks = live_checks(st, samples_growth=5, first_post_saved=True)
    by = {c["name"]: c for c in checks}
    assert by["his hero and side"]["ok"] and "radiant" in by["his hero and side"]["detail"]
    assert by["one sample a second being written"]["ok"]
    assert by["team feed"]["warn"] and "bot feed not connected" in by["team feed"]["detail"]
    assert by["death card"]["warn"] and "armed" in by["death card"]["detail"]
    st2 = dict(st, team={"connected": True, "rows": [{}] * 10}, deaths=[{"death_t": 250}])
    by2 = {c["name"]: c for c in live_checks(st2, samples_growth=5, first_post_saved=False)}
    assert by2["team feed"]["ok"] and by2["team feed"]["detail"] == "rows 10 of 10"
    assert by2["death card"]["ok"] and "4:10" in by2["death card"]["detail"]
    assert by2["first post saved for the next builder"]["warn"]


def test_dire_player_slot_128_maps_to_team_player_id_5(tmp_path):
    from mirx.dota import gsi_sim
    from mirx.dota.deaths import _own_player_id, player_id_from_slot
    assert [player_id_from_slot(s) for s in (0, 4, 128, 132, 7)] == [0, 4, 5, 9, 7]
    lm = LiveMatch(root=tmp_path)
    rows = [{"player_id": 5, "team": "dire", "hero": "npc_dota_hero_morphling", "alive": True,
             "level": 1, "kills": 0, "deaths": 0, "assists": 0, "x": 10, "y": 20, "health": 600,
             "max_health": 900, "visible": True}]
    lm.on_team({"clock": 0, "poster_team": "dire", "rows": rows})
    p1 = gsi_sim.post(0, 600, 1, item_count=1)
    p1["player"].update({"team_name": "dire", "player_slot": 128})
    p2 = gsi_sim.post(1, 600, 1, item_count=2)
    p2["player"].update({"team_name": "dire", "player_slot": 128})
    lm.on_post(p1)
    lm.on_post(p2)
    assert lm.own_id == 5
    with lm.lock:
        s = lm.samples[-1]
        assert _own_player_id(s, "npc_dota_hero_morphling", "dire") == 5
        assert any(e.get("type") == "purchase" and e.get("player_id") == 5 for e in s["events"])


def test_make_dota_sender_refuses_without_the_flag_and_without_a_window(monkeypatch):
    import pytest
    from mirx.dota.live import make_dota_sender
    monkeypatch.delenv("MIRX_DOTA_LOCAL_LOBBY", raising=False)
    send = make_dota_sender()
    with pytest.raises(RuntimeError, match="MIRX_DOTA_LOCAL_LOBBY=1"):
        send([{"key": "q"}])
    monkeypatch.setenv("MIRX_DOTA_LOCAL_LOBBY", "1")
    import mirx.agents.linux_dota as ld
    monkeypatch.setattr(ld, "find_dota_window", lambda: None)
    with pytest.raises(RuntimeError, match="open Dota 2"):
        send([{"key": "q"}])


def test_rescue_refuses_clearly_when_the_dota_window_is_missing(tmp_path, monkeypatch):
    import time
    from mirx.dota import gsi_sim
    import mirx.agents.linux_dota as ld
    monkeypatch.setattr(ld, "find_dota_window", lambda: None)
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    sent = []
    lm = LiveMatch(router=SimpleNamespace(call=lambda *a, **k: None), led=led, root=tmp_path,
                   hands_sender=lambda ev: sent.append(ev) or len(ev))
    p = gsi_sim.post(10, 600, 1)
    p["map"]["matchid"] = "m-rescue"
    lm.on_post(p)                                        # starts the match and its black box
    lm.hands.stuck = {"kind": "buy", "item": "item_boots", "name": "Boots of Speed"}
    lm._run_rescue(p)
    assert lm.rescue is None and lm.rescues == [] and lm.hands.stuck is None
    assert lm._rescue_tries == {}                        # a failed build does not burn the two tries
    assert lm._rescue_after > time.time()                # backoff set
    assert sent == []                                    # nothing was sent
    assert lm.box is not None
    lm.box.close()
    rows = [json.loads(x) for x in (lm.box.dir / "trace.jsonl").read_text().splitlines()]
    errs = [r for r in rows if r.get("kind") == "error" and r.get("where") == "rescue.build"]
    assert errs and "open Dota 2" in errs[0].get("text", "")
