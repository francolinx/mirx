"""Rung 0 rescue path and black box: hash chain, parse, bounds, camera lock, gate lines."""

from __future__ import annotations

import json
import time
from types import SimpleNamespace

from mirx.dota.blackbox import BlackBox, verify
from mirx.dota.hands import camera_lock_events
from mirx.dota.live import LiveMatch
from mirx.dota.rescue import Rescue, events_for, parse_rescue
from mirx.ledger import Ledger

HERO = "npc_dota_hero_morphling"
PNG = b"\x89PNG\r\n\x1a\nfake"


def test_blackbox_hash_chain_verifies_and_detects_edits(tmp_path):
    box = BlackBox(tmp_path / "bb", run_id="m1")
    box.line("command", text="rescue buy", source="watchdog", target="dota")
    box.line("act", what="burst", keys=["g"], sent=1, trigger="rescue", ms_to_sent=12)
    box.line("result", ok=True, total_ms=120)
    box.close({"ok": True})
    ok, n, why = verify(tmp_path / "bb")
    assert ok and n == 3, why
    assert json.loads((tmp_path / "bb" / "summary.json").read_text())["lines"] == 3
    # editing a line breaks the chain
    lines = (tmp_path / "bb" / "trace.jsonl").read_text().splitlines()
    row = json.loads(lines[1]); row["sent"] = 0
    lines[1] = json.dumps(row)
    (tmp_path / "bb" / "trace.jsonl").write_text("\n".join(lines) + "\n")
    ok2, n2, why2 = verify(tmp_path / "bb")
    assert not ok2 and n2 == 3                     # the break shows at the line after the edit


def test_rescue_parses_steps_and_builds_safe_events():
    assert parse_rescue('noise {"action": "key", "key": "g"} tail')["key"] == "g"
    assert parse_rescue("not json") is None
    assert events_for({"action": "key", "key": "g"}, 1600, 900) == [{"key": "g"}]
    assert events_for({"action": "combo", "keys": ["ctrl", "q"]}, 1600, 900) == [{"keys": ["ctrl", "q"]}]
    assert events_for({"action": "type", "text": "dota_camera_lock 1"}, 1600, 900)[-1] == {"key": "enter"}
    assert events_for({"action": "click", "x": 10, "y": 20, "button": 3}, 1600, 900) == [{"click": [10, 20], "button": 3}]
    assert events_for({"action": "click", "x": 5000, "y": 20}, 1600, 900) is None   # outside the window
    assert events_for({"action": "type", "text": "caf\u00e9"}, 1600, 900) is None     # non-ASCII refused
    assert events_for({"action": "done"}, 1600, 900) is None


def test_rescue_is_bounded_and_stops_when_the_goal_is_met(tmp_path):
    box = BlackBox(tmp_path / "bb", run_id="r1")
    state = {"done": False, "calls": 0, "sent": []}

    class R:
        def call(self, kind, messages, **kw):
            state["calls"] += 1
            return SimpleNamespace(text='{"action": "key", "key": "g"}', served_model="fake", prompt_tokens=1,
                                   completion_tokens=1)
    r = Rescue(R(), lambda ev: state["sent"].append(ev) or len(ev), lambda: PNG, box=box, max_steps=3,
               max_seconds=10)
    out = r.run("learn waveform", "level=2", lambda: state["done"])
    assert not out["ok"] and state["calls"] == 3 and len(state["sent"]) == 3     # bounded by max_steps
    state["done"] = True
    out2 = r.run("learn waveform", "level=2", lambda: state["done"])
    assert out2["ok"] and out2["steps"] == []
    box.close()
    assert verify(tmp_path / "bb")[0]
    kinds = [json.loads(l)["kind"] for l in (tmp_path / "bb" / "trace.jsonl").read_text().splitlines()]
    assert kinds.count("model") == 3 and kinds.count("act") == 3 and kinds.count("result") == 2


def _rows():
    return [
        {"player_id": 0, "team": "radiant", "hero": HERO, "bot": False, "human": True, "alive": True,
         "level": 1, "kills": 0, "deaths": 0, "assists": 0, "health": 520, "max_health": 520},
        {"player_id": 5, "team": "dire", "hero": "npc_dota_hero_drow_ranger", "bot": True, "human": False,
         "alive": True, "level": 1, "kills": 0, "deaths": 0, "assists": 0, "visible": True},
    ]


def _post(clock=10, level=1, gold=600, items=(), abilities=None):
    return {"map": {"clock_time": clock, "matchid": "m-bb"},
            "hero": {"name": HERO, "alive": True, "health": 520, "max_health": 520, "level": level,
                     "xpos": 1, "ypos": 2},
            "player": {"team_name": "radiant", "player_slot": 0, "gold": gold},
            "items": {f"slot{i}": {"name": n} for i, n in enumerate(items)},
            "abilities": abilities or {"a": {"name": "morphling_waveform", "level": 0}}}


def test_camera_lock_goes_out_once_the_feed_is_fresh_and_gates_are_logged(tmp_path):
    sent = []
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=lambda w, f: {"accepted": True, "review": None},
                     hands_sender=lambda ev: sent.append(ev) or len(ev),
                     skill_order=["morphling_waveform"]).start()
    live.hands.bindings = {"ability_keys": {"morphling_waveform": "q"}, "ctrl_key": "ctrl"}
    live.set_hands_mode("assist")
    live.on_post(_post(5))                                   # before any team feed: refused + gate line
    time.sleep(0.3)
    assert sent == []
    live.on_team({"clock": 6, "poster_team": "radiant", "rows": _rows()})
    live.on_post(_post(6))                                   # fresh: camera lock, then the skill point
    end = time.time() + 2
    while time.time() < end and len(sent) < 2:
        time.sleep(0.02)
    assert any(ev and any(e.get("key") == "\\" for e in ev) for ev in sent), sent   # console opened for the camera lock
    assert any(ev == [{"keys": ["ctrl", "q"]}] for ev in sent), sent
    box_dir = live.match_dir / "blackbox" if live.match_dir else None
    if live.box is not None:
        time.sleep(0.2)
        live.box.close()
        ok, n, why = verify(live.box.dir)
        assert ok and n >= 2, why
        kinds = [json.loads(l)["kind"] for l in (live.box.dir / "trace.jsonl").read_text().splitlines()]
        assert "gate" in kinds and "act" in kinds


def test_reopening_a_run_mid_match_keeps_the_chain_valid(tmp_path):
    b1 = BlackBox(tmp_path / "bb", run_id="m1")
    b1.line("act", what="burst", keys=["q"], sent=1)
    b1.close()
    b2 = BlackBox(tmp_path / "bb", run_id="m1")          # coach restarted
    b2.line("act", what="buy", where="item_boots", sent=1)
    b2.close()
    ok, n, why = verify(tmp_path / "bb")
    assert ok and n == 2, why


def test_world_actions_become_minimap_clicks_and_the_watchdog_fires(tmp_path):
    import json as _json
    cal = tmp_path / "hands_calibration.json"
    cal.write_text(_json.dumps({"1600x900": {"minimap": {"ax": 0.0137, "bx": 112.0, "ay": -0.0137, "by": 112.0},
                        "screen": {"affine": [0.5, 0.0, 800.0, 0.0, -0.5, 380.0], "hero_center": [800.0, 380.0]}}}))
    sent = []
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=lambda w, f: {"accepted": True, "review": None},
                     hands_sender=lambda ev: sent.append(ev) or len(ev), calibration_path=cal).start()
    live.set_hands_mode("full")
    live.on_team({"clock": 100, "poster_team": "radiant", "rows": _rows()})
    feed = {"clock": 100, "hero": {"x": 0, "y": 0, "health": 520, "max_health": 520, "attack_range": 400,
                                   "attack_damage": 50},
            "creeps": [{"side": "enemy", "x": 300, "y": 0, "health": 40, "kill_now": True}]}
    live.on_creeps(feed)
    live.on_post(_post(100))                     # hero at (1,2) is in the fountain: no lane action
    time.sleep(0.3)
    post = _post(110)
    post["hero"]["xpos"], post["hero"]["ypos"] = 0, 0      # outside the fountain
    live.on_creeps(feed)                                   # keep the creep feed fresh
    live.on_post(post)
    end = time.time() + 2
    while time.time() < end and not any(any(e.get("move") for e in ev or []) for ev in sent):
        time.sleep(0.02)
    clicks = [ev for ev in sent if any(e.get("move") for e in ev)]
    assert clicks, sent
    ev = clicks[0]
    # click_creep on the creep at world (300, 0) relative to the hero at (0, 0): 800+0.5*300, 380
    assert ev[0]["move"] == [950, 380] and any(e.get("click") == [950, 380] and e.get("button") == 3 for e in ev)
    assert any(e.get("wait_ms") == 60 for e in ev)        # pointer settles on the creep before the click
    assert not any(e.get("key") == "a" for e in ev)       # last hit is a right-click, not an attack-move
    # the watchdog: hero still for 60 s outside the fountain
    live._still_since = time.time() - 61
    live._last_hero_xy = (0, 0)
    live._watchdog_step(post, True)
    assert live.watchdog and "has not moved for 60 s" in live.watchdog["text"]
    assert live.hands_status()["watchdog"] == live.watchdog


def test_three_same_actions_with_no_movement_stop_the_fast_path(tmp_path):
    import json as _json
    cal = tmp_path / "cal.json"
    cal.write_text(_json.dumps({"1600x900": {"minimap": {"ax": 0.0137, "bx": 112.0, "ay": -0.0137, "by": 112.0},
                        "screen": {"affine": [0.5, 0.0, 800.0, 0.0, -0.5, 380.0], "hero_center": [800.0, 380.0]}}}))
    sent = []
    led = Ledger(tmp_path / "l.jsonl", machine="test")
    live = LiveMatch(None, led, root=tmp_path, reviewer=lambda w, f: {"accepted": True, "review": None},
                     hands_sender=lambda ev: sent.append(ev) or len(ev), calibration_path=cal).start()
    live.set_hands_mode("full")
    live.on_team({"clock": 100, "poster_team": "radiant", "rows": _rows()})
    live.on_post(_post(50))                  # first post of the match: camera lock burst
    time.sleep(2.5)                          # let it finish
    sent.clear()
    for clock in (100, 101, 102):
        live.on_creeps({"clock": clock, "hero": {"x": 0, "y": 0, "health": 520, "max_health": 520,
                                                 "attack_range": 400, "attack_damage": 50},
                        "creeps": [{"side": "enemy", "x": 300, "y": 0, "health": 40, "kill_now": True}]})
        post = _post(clock)
        post["hero"]["xpos"], post["hero"]["ypos"] = 0, 0
        live.on_post(post)
        time.sleep(1.0)                      # let the previous burst finish
    end = time.time() + 3
    while time.time() < end and len(sent) < 3:
        time.sleep(0.02)
    assert len(live.repeats) == 1 and live.repeats[0]["sig"].startswith("click_creep")
    assert live.hands_status()["mode"] == "full"


def _console_png(open_):
    import io
    from PIL import Image
    im = Image.new("RGB", (1600, 900), (120, 160, 90))
    if open_:
        for x in range(60, 700):
            for y in range(60, 420):
                im.putpixel((x, y), (18, 18, 18))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return buf.getvalue()


def test_camera_lock_opens_the_console_then_confirms_then_types(tmp_path):
    state = {"open": False}
    sent = []

    def send(ev):
        sent.append(ev)
        if any(e.get("key") == "\\" for e in ev):
            state["open"] = True                 # the game opens the console on backslash
        return len(ev)

    live = LiveMatch(None, Ledger(tmp_path / "l.jsonl", machine="test"), root=tmp_path,
                     reviewer=lambda w, f: {"accepted": True, "review": None},
                     hands_sender=send, hands_capture=lambda: _console_png(state["open"]),
                     skill_order=["morphling_waveform"]).start()
    live.hands.bindings = {"ability_keys": {"morphling_waveform": "q"}, "ctrl_key": "ctrl"}
    live.set_hands_mode("assist")
    live.on_team({"clock": 6, "poster_team": "radiant", "rows": _rows()})
    live.on_post(_post(6))
    end = time.time() + 3
    while time.time() < end and not any(ev == camera_lock_events(console_open=True) for ev in sent):
        time.sleep(0.02)
    assert sent and sent[0] == [{"key": "\\"}, {"wait_ms": 300}]     # console opened first
    assert any(ev == camera_lock_events(console_open=True) for ev in sent), sent  # confirmed, typed, no toggle
    assert not any(e.get("key") == "escape" for ev in sent for e in ev)           # console never closed
    live.stop()


def test_camera_lock_with_console_already_open_types_without_opening_it_again(tmp_path):
    state = {"open": True}
    sent = []

    def send(ev):
        sent.append(ev)
        if any(e.get("key") == "\\" for e in ev):
            state["open"] = not state["open"]    # backslash toggles the console
        return len(ev)

    live = LiveMatch(None, Ledger(tmp_path / "l.jsonl", machine="test"), root=tmp_path,
                     reviewer=lambda w, f: {"accepted": True, "review": None},
                     hands_sender=send, hands_capture=lambda: _console_png(state["open"]),
                     skill_order=["morphling_waveform"]).start()
    live.hands.bindings = {"ability_keys": {"morphling_waveform": "q"}, "ctrl_key": "ctrl"}
    live.set_hands_mode("assist")
    live.on_team({"clock": 6, "poster_team": "radiant", "rows": _rows()})
    live.on_post(_post(6))
    end = time.time() + 3
    while time.time() < end and not any(ev == camera_lock_events(console_open=True) for ev in sent):
        time.sleep(0.02)
    assert sent and sent[0] == camera_lock_events(console_open=True), sent   # typed straight away
    assert not any(e.get("key") == "escape" for ev in sent for e in ev)
    assert state["open"] is False                # the command's closing backslash closed the console
    live.stop()


def test_camera_lock_types_nothing_when_the_console_never_opens(tmp_path):
    sent = []
    live = LiveMatch(None, Ledger(tmp_path / "l.jsonl", machine="test"), root=tmp_path,
                     reviewer=lambda w, f: {"accepted": True, "review": None},
                     hands_sender=lambda ev: sent.append(ev) or len(ev),
                     hands_capture=lambda: _console_png(False),
                     skill_order=["morphling_waveform"]).start()
    live.hands.bindings = {"ability_keys": {"morphling_waveform": "q"}, "ctrl_key": "ctrl"}
    live.set_hands_mode("assist")
    live.on_team({"clock": 6, "poster_team": "radiant", "rows": _rows()})
    live.on_post(_post(6))
    time.sleep(0.5)
    live.on_post(_post(7))                       # not retried: the gate refused once
    time.sleep(0.3)
    assert sent.count([{"key": "\\"}, {"wait_ms": 300}]) == 1
    assert not any(ev in (camera_lock_events(), camera_lock_events(console_open=True)) for ev in sent), sent
    assert live._camera_pending is False
    live.stop()
    if live.box is not None:
        live.box.close()
        rows = [json.loads(x) for x in (live.box.dir / "trace.jsonl").read_text().splitlines()]
        gates = [r for r in rows if r.get("kind") == "gate" and r.get("action") == "camera"]
        assert len(gates) == 1 and "console not confirmed open" in gates[0].get("rule", "")


def test_blackbox_machine_is_env_or_host_not_a_fixed_machine_name(tmp_path, monkeypatch):
    import platform
    from mirx.dota.blackbox import default_machine
    monkeypatch.delenv("MIRX_MACHINE", raising=False)
    monkeypatch.setattr(platform, "node", lambda: "test-host-42")
    box = BlackBox(tmp_path / "bb1", "r1")
    assert box.machine == "test-host-42" and box.machine == default_machine()
    box.line("command", text="x")
    box.close()
    rows = [json.loads(x) for x in (tmp_path / "bb1" / "trace.jsonl").read_text().splitlines()]
    assert rows and rows[0]["machine"] == "test-host-42"
    monkeypatch.setenv("MIRX_MACHINE", "my-box")
    box2 = BlackBox(tmp_path / "bb2", "r2")
    assert box2.machine == "my-box"
    box2.close()
