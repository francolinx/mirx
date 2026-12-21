"""Offline tests for scripts/linux/dota_first_contact.py (pure evaluation, no game, no network)."""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import dota_first_contact as fc  # noqa: E402


def good_status():
    return {
        "age_s": 1.0,
        "game_state": {"posts": 42, "age_s": 0.4},
        "bot": {"connected": True, "requests": 18, "requests_per_minute": 17,
                "last_request_age_s": 1.2,
                "last_intent_delivered": {"intent": "farm", "seq": 3, "source": "model"},
                "last_intent_age_s": 2.1},
    }


def test_all_four_pass_when_the_bridge_is_live():
    checks = fc.evaluate(good_status())
    assert [c["name"] for c in checks] == ["service up", "game state arriving", "bots asking",
                                           "intent delivered in the last 10 seconds"]
    assert all(c["ok"] for c in checks)
    report = fc.format_report(checks)
    assert sum(1 for line in report.splitlines() if line.startswith("PASS ")) == 4
    assert "FAIL" not in report
    assert "All checks PASS" in report


def test_service_down_fails_all_four_with_the_start_hint():
    checks = fc.evaluate(None)
    assert not any(c["ok"] for c in checks)
    report = fc.format_report(checks)
    assert report.count("FAIL") == 4
    assert "Next thing to try: run .venv/bin/python scripts/linux/dota_start.py" in report


def test_no_game_state_post_points_at_the_launch_option():
    st = good_status()
    st["game_state"] = {"posts": 0, "age_s": None}
    checks = fc.evaluate(st)
    assert checks[0]["ok"] and not checks[1]["ok"] and checks[2]["ok"] and checks[3]["ok"]
    report = fc.format_report(checks)
    assert "FAIL  game state arriving" in report
    assert "Next thing to try: add -gamestateintegration" in report


def test_bots_not_asking_points_at_local_dev_script_and_console():
    st = good_status()
    st["bot"]["connected"] = False
    st["bot"]["last_request_age_s"] = None
    checks = fc.evaluate(st)
    assert not checks[2]["ok"]
    assert "Local Dev Script" in checks[2]["next"] and "[Mirx]" in checks[2]["next"]


def test_stale_intent_fails_delivery_check():
    st = good_status()
    st["bot"]["last_intent_age_s"] = 45.0
    checks = fc.evaluate(st)
    assert not checks[3]["ok"]
    assert "Strategy decisions" in checks[3]["next"]
    st2 = good_status()
    st2["bot"]["last_intent_delivered"] = None
    checks2 = fc.evaluate(st2)
    assert not checks2[3]["ok"] and "no decision delivered" in checks2[3]["detail"]


def test_fetch_status_returns_none_when_nothing_is_listening():
    assert fc.fetch_status("http://127.0.0.1:9", timeout=0.2) is None


def test_team_field_groups_seen_and_not_seen():
    rows = [
        {"player_id": 0, "team": "radiant", "hero": "npc_dota_hero_morphling", "bot": False, "human": True,
         "alive": True, "level": 4, "kills": 0, "deaths": 1, "assists": 0, "x": 1, "y": 2, "health": 300,
         "max_health": 700, "net_worth": 1800},
        {"player_id": 7, "team": "dire", "hero": "npc_dota_hero_axe", "bot": True, "human": False,
         "alive": True, "level": 4, "kills": 0, "deaths": 0, "assists": 0, "x": 9, "y": 8, "health": 400,
         "max_health": 800, "visible": True, "last_seen_s": None, "last_x": None, "last_y": None},
        {"player_id": 8, "team": "dire", "hero": "npc_dota_hero_lina", "bot": True, "human": False,
         "alive": True, "level": 4, "kills": 0, "deaths": 0, "assists": 0, "visible": False,
         "last_seen_s": 12.0, "last_x": -50, "last_y": 60},
    ]
    g = fc.team_field_groups(rows, "radiant")
    assert all(g.values()), g
    # without the last-seen fields the group is reported not seen, never raises
    rows[2].pop("last_seen_s")
    g2 = fc.team_field_groups(rows, "radiant")
    assert g2["enemy last seen (last_seen_s, last_x, last_y)"] is False
    assert g2["identity (player_id, team, hero)"] is True
    assert fc.team_field_groups([], "radiant")["identity (player_id, team, hero)"] is False


def test_live_checks_include_recorder_and_team_fields():
    st = good_status()
    st.update({"hero_live": "npc_dota_hero_morphling", "side": "radiant", "match": "m1", "samples": 12,
               "deaths": [], "team": {"connected": True, "rows": [
                   {"player_id": 0, "team": "radiant", "hero": "npc_dota_hero_morphling", "bot": False,
                    "human": True, "alive": True, "level": 4, "kills": 0, "deaths": 0, "assists": 0,
                    "x": 1, "y": 2, "health": 300, "max_health": 700, "net_worth": 1800}]}})
    checks = fc.live_checks(st, samples_growth=5, first_post_saved=True, recorder_lines=12)
    by_name = {c["name"]: c for c in checks}
    assert by_name["recorder running"]["ok"] is True
    assert by_name["team feed fields"]["ok"] is True
    assert "identity (player_id, team, hero): seen" in by_name["team feed fields"]["detail"]
    assert "enemy last seen" in by_name["team feed fields"]["detail"]
    assert by_name["team feed"]["ok"] is True and by_name["team feed"]["detail"] == "rows 1 of 10"
    assert by_name["death card"]["warn"] is True
    no_feed = dict(st, team={"connected": False, "rows": []})
    c2 = {c["name"]: c for c in fc.live_checks(no_feed, samples_growth=5, recorder_lines=None)}
    assert c2["team feed fields"]["warn"] is True and not c2["team feed fields"]["ok"]
    assert c2["recorder running"]["warn"] is True
    assert by_name["death card on /deaths within 10 s"]["warn"] is True


def test_two_minute_death_test_checks_the_card_on_deaths_within_ten_seconds():
    st = good_status()
    st.update({"hero_live": "npc_dota_hero_morphling", "side": "radiant", "match": "m1", "samples": 260,
               "clock": 258, "deaths": [{"n": 1, "death_t": 250}],
               "team": {"connected": False, "rows": []}})
    page = "<div class='card' id='death-1'><h2>Death 1 - 4:10</h2>"
    by = {c["name"]: c for c in fc.live_checks(st, samples_growth=5, death_page=page)}
    chk = by["death card on /deaths within 10 s"]
    assert chk["ok"] is True and "8.0 s after the death" in chk["detail"]
    # too late, or no card on the page: FAIL
    late = dict(st, clock=262)
    assert {c["name"]: c for c in fc.live_checks(late, samples_growth=5, death_page=page)}[
        "death card on /deaths within 10 s"]["ok"] is False
    assert {c["name"]: c for c in fc.live_checks(st, samples_growth=5, death_page="<p>no cards</p>")}[
        "death card on /deaths within 10 s"]["ok"] is False


def test_every_check_carries_a_next_step():
    for checks in (fc.evaluate(None), fc.evaluate(good_status()),
                   fc.live_checks({}, samples_growth=None, first_post_saved=False, recorder_lines=0,
                                  death_page=None),
                   fc.live_checks(good_status() | {"hero_live": "npc_dota_hero_morphling", "side": "radiant",
                                                   "match": "m1", "team": {"connected": False, "rows": []}},
                                  samples_growth=0, first_post_saved=False, recorder_lines=None,
                                  death_page=None)):
        for c in checks:
            assert isinstance(c.get("next"), str) and c["next"].strip(), f"check without next: {c}"


def test_format_report_when_every_check_fails_never_raises():
    # Real match crash: a failed live check had no "next" key -> KeyError 'next' in format_report.
    all_failed = [
        {"name": "his hero and side", "ok": False, "warn": False, "detail": "no game post seen yet"},
        {"name": "recorder running", "ok": False, "warn": False, "detail": "no samples.jsonl"},
        {"name": "team feed", "ok": False, "warn": True, "detail": "WARN: bot feed not connected"},
        {"name": "no next at all", "ok": False, "warn": False, "detail": "synthetic"},
    ]
    report = fc.format_report(all_failed)
    lines = report.splitlines()
    assert len(lines) == len(all_failed) + 1
    assert all(line.startswith(("FAIL ", "WARN ")) for line in lines[:-1])
    assert lines[-1].startswith("Next thing to try: ") and fc.DEFAULT_NEXT in lines[-1]
    # every live check fails on an empty status: format the whole report without raising
    st = {"team": {"connected": False, "rows": []}, "deaths": [], "samples": 0}
    checks = fc.evaluate(None) + fc.live_checks(st, samples_growth=0, first_post_saved=False,
                                                recorder_lines=0, death_page=None)
    assert checks and not any(c["ok"] for c in checks if not c.get("warn"))
    report2 = fc.format_report(checks)
    assert "Next thing to try: " in report2
    for c in checks:
        assert c["name"] in report2
