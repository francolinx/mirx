"""Round-2 audit fixes for src/mirx/dota/ (tests for each small fix)."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from mirx.dota import bridge, deaths, live, watcher
from mirx.ledger import Ledger


def _strategist(tmp_path, **kw):
    led = Ledger(tmp_path / "l.jsonl")
    return bridge.Strategist(router=None, ledger=led, min_interval_s=0.0, **kw), led


def test_bridge_decider_label_defaults_to_franco_for_existing_callers(tmp_path):
    strat, _ = _strategist(tmp_path)
    strat.set_override("group", "group up", seconds=30)
    assert strat.decide({})["decider"] == "Franco"
    assert strat.stats()["decider"] == "Franco"
    assert strat._snapshot(__import__("time").time())["decider"] == "Franco"


def test_bridge_decider_label_is_configurable(tmp_path):
    strat, _ = _strategist(tmp_path, captain_label="Alex")
    strat.set_override("group", "group up", seconds=30)
    assert strat.decide({})["decider"] == "Alex"
    assert strat.stats()["decider"] == "Alex"
    assert strat.request_intent({"clock": 1})["decider"] == "Alex"
    c = TestClient(bridge.create_app("tok", strat))
    r = c.post("/intent", headers={"X-Bot-Token": "tok"}, json={"clock": 2})
    assert r.status_code == 200 and r.json()["decider"] == "Alex"
    strat.override_until = 0
    assert strat.stats()["decider"] == "Nexus"


def test_bridge_captain_label_from_env():
    assert bridge.captain_label_from_env({}) == "Franco"
    assert bridge.captain_label_from_env({"CAPTAIN_LABEL": ""}) == "Franco"
    assert bridge.captain_label_from_env({"CAPTAIN_LABEL": "Alex"}) == "Alex"


def test_bridge_ledger_path_is_inside_the_repo_not_cwd():
    p = bridge.LEDGER_PATH
    assert p.is_absolute()
    assert p.parts[-2:] == ("runs", "dota_bridge.jsonl")
    assert p.parent.parent.name == "mirx" or (p.parent.parent / "pyproject.toml").exists()


def test_timers_toml_has_no_personal_name_and_stays_off():
    text = watcher.TIMERS_FILE.read_text(encoding="utf-8")
    assert "Franco" not in text
    assert "enabled = false" in text
    assert watcher.load_timers().get("enabled") is False


def test_dota_sender_flag_off_error_says_what_to_do(monkeypatch):
    monkeypatch.delenv("MIRX_DOTA_LOCAL_LOBBY", raising=False)
    send = live.make_dota_sender()
    with pytest.raises(RuntimeError, match="MIRX_DOTA_LOCAL_LOBBY=1"):
        send([])


def test_deaths_helper_docstrings_are_neutral():
    assert "His " not in (deaths._own_player_id.__doc__ or "")
    assert " he " not in (deaths._items.__doc__ or "")
