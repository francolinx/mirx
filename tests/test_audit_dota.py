"""Open-source readiness audit fixes for src/mirx/dota/ (tests for each small fix)."""

from __future__ import annotations

import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from mirx.dota import bars, bridge, death_page, death_review, gsi, item_coach, review
from mirx.ledger import Ledger


def test_gsi_bad_token_error_says_what_to_do():
    c = TestClient(gsi.create_app("tok"))
    r = c.post("/gsi", json={"map": {}})
    assert r.status_code == 403
    detail = r.json()["detail"]
    assert "GSI_TOKEN" in detail and "gamestate_integration" in detail


def test_gsi_malformed_json_is_a_400_not_a_500():
    c = TestClient(gsi.create_app("tok"))
    r = c.post("/gsi?token=tok", content="not json", headers={"Content-Type": "application/json"})
    assert r.status_code == 400
    assert "JSON object" in r.json()["detail"]


def test_bridge_bad_token_error_says_what_to_do(tmp_path):
    led = Ledger(tmp_path / "l.jsonl")
    strat = bridge.Strategist(router=None, ledger=led)
    c = TestClient(bridge.create_app("tok", strat))
    r = c.post("/intent", json={"clock": 1})
    assert r.status_code == 403
    detail = r.json()["detail"]
    assert "BOT_TOKEN" in detail and "strategy_bridge.lua" in detail


def test_bridge_docstring_names_the_port_the_lua_posts_to():
    assert "8780" in (bridge.__doc__ or "")
    assert "8761" not in (bridge.__doc__ or "")


def test_cli_docstrings_use_the_linux_python_path():
    for mod in (gsi, review):
        doc = mod.__doc__ or ""
        assert "Scripts" not in doc and ".venv/bin/python" in doc


def test_bars_docstring_matches_the_constants_and_a_19_and_139_px_bar():
    assert "20-120" not in (bars.__doc__ or "")
    assert "18-140" in (bars.__doc__ or "")
    assert bars.BAR_MIN_W == 18 and bars.BAR_MAX_W == 140
    # the code accepts the full 18..140 range, as the docstring now says
    assert len(bars._group([(10, 100, 19)])) == 1
    assert len(bars._group([(10, 100, 139)])) == 1
    b = bars._group([(10, 100, 19)])[0]
    assert b["y"] == 100 and b["body_y"] == 100 + bars.BAR_TO_BODY   # y is the top edge, not the bottom


def test_item_coach_scope_count_comes_from_the_manifest_not_a_hard_coded_60():
    manifest = json.loads((item_coach.DATA / "manifest.json").read_text(encoding="utf-8"))
    assert item_coach.fetched_count() == len(manifest["match_ids"])
    facts = item_coach.live_facts(500, 100, [])
    assert f"the {len(manifest['match_ids'])} fetched pro matches" in facts["sampled_games_scope"]


def test_display_ability_maps_after_the_duplicate_replace_removed():
    assert death_review.display_ability("morphling_waveform") == "Waveform"
    assert death_review.display_ability("morphling_attribute_shift") == "Attribute Shift"
    assert death_review.display_ability("npc_dota_hero_lina") == "Lina"


def test_deaths_page_finds_clips_written_by_dota_clips(tmp_path):
    ddir = tmp_path / "deaths"
    ddir.mkdir()
    (ddir / "1.json").write_text(json.dumps({
        "n": 1, "window": {"start_s": 0, "end_s": 10, "deaths": [10]},
        "facts": [{"fall_started_t": 5, "fall_started_in": 5.0, "killer": "no enemy hero near",
                   "zone": "river", "x": 0, "y": 0}]}), encoding="utf-8")
    # dota_clips.py writes death_<n>.<ext> beside deaths.html (the match folder)
    (tmp_path / "death_1.mp4").write_bytes(b"")
    page = death_page.render_deaths_html(tmp_path, [], "m1")
    assert "<video src='death_1.mp4'" in page
    # older layout: <n>.<ext> under deaths/, linked relative to the match folder
    (tmp_path / "death_1.mp4").unlink()
    (ddir / "1.webm").write_bytes(b"")
    page = death_page.render_deaths_html(tmp_path, [], "m1")
    assert "<video src='deaths/1.webm'" in page


def test_deaths_own_row_helper_still_finds_the_player():
    from mirx.dota import deaths
    row = {"hero": "npc_dota_hero_morphling", "team": "radiant", "player_id": 0}
    assert deaths._own_row({"team": [row]}) is row
