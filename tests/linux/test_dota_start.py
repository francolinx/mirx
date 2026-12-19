"""Offline tests for the one-command Dota launcher and the Lua files for Valve's bot interface."""

from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))

import dota_start  # noqa: E402


def fake_steam(tmp_path, with_bots=False, with_cfg_file=False):
    root = tmp_path / "Steam"
    dota = root / "steamapps" / "common" / "dota 2 beta" / "game" / "dota"
    (dota / "cfg").mkdir(parents=True)
    (dota / "scripts" / "vscripts" / "bots_example").mkdir(parents=True)
    if with_bots:
        (dota / "scripts" / "vscripts" / "bots").mkdir(parents=True)
    if with_cfg_file:
        (dota / "cfg" / "gamestate_integration").mkdir(parents=True)
        (dota / "cfg" / "gamestate_integration" / dota_start.GSI_CONFIG_NAME).write_text("{}", encoding="utf-8")
    return root


def test_find_dota_locates_the_folders_and_reports_what_exists(tmp_path):
    root = fake_steam(tmp_path)
    info = dota_start.find_dota([root])
    assert info["found"] is True
    assert info["gsi_dir"].endswith("cfg/gamestate_integration")
    assert info["gsi_dir_exists"] is False and info["gsi_config_exists"] is False
    assert info["bots_example_exists"] is True and info["bots_dir_exists"] is False
    report = dota_start.check_report([root])
    assert "MISSING (create it)" in report and "cp -r" in report and "strategy_bridge.lua" in report
    root2 = fake_steam(tmp_path / "b", with_bots=True, with_cfg_file=True)
    info2 = dota_start.find_dota([root2])
    assert info2["gsi_config_exists"] and info2["bots_dir_exists"]
    assert "present" in dota_start.check_report([root2])


def test_find_dota_missing_says_so(tmp_path):
    info = dota_start.find_dota([tmp_path / "nope"])
    assert info["found"] is False
    report = dota_start.check_report([tmp_path / "nope"])
    assert "not found" in report


def test_gsi_config_template_has_the_data_fields_and_placeholder_only():
    text = dota_start.GSI_CONFIG_TEMPLATE.replace("__PORT__", "8780")
    for needle in ('"uri"', "http://127.0.0.1:8780/gsi?token=<GSI_TOKEN>", '"timeout"', '"buffer"',
                   '"throttle"', '"heartbeat"', '"provider"', '"map"', '"player"', '"hero"', '"items"',
                   '"abilities"', '"events"'):
        assert needle in text
    assert "<GSI_TOKEN>" in text


def test_no_token_is_ever_printed_by_banner_check_or_template(monkeypatch, tmp_path):
    secret = "super-secret-token-value-123"
    monkeypatch.setenv("GSI_TOKEN", secret)
    monkeypatch.setenv("BOT_TOKEN", secret + "-bot")
    root = fake_steam(tmp_path, with_bots=True, with_cfg_file=True)
    outputs = [dota_start.banner(8780, 5.0, 20.0, str(root)),
               dota_start.check_report([root]), dota_start.GSI_CONFIG_TEMPLATE.replace("__PORT__", "8780")]
    for out in outputs:
        assert secret not in out
    assert "<GSI_TOKEN>" in dota_start.banner(8780, 5.0, 20.0, None)
    assert "every 5 s" in dota_start.banner(8780, 5.0, 20.0, None)


def test_lua_files_target_valve_bot_interface_and_loopback_only():
    import re
    bridge = (ROOT / "src" / "mirx" / "dota" / "strategy_bridge.lua").read_text(encoding="utf-8")
    desires = (ROOT / "src" / "mirx" / "dota" / "team_desires.lua").read_text(encoding="utf-8")
    urls = re.findall(r"https?://[^\s\"']+", bridge + desires)
    assert urls and all(u.startswith("http://127.0.0.1:") for u in urls)
    assert "http://127.0.0.1:8780/intent" in bridge
    for fn in ("UpdatePushLaneDesires", "UpdateDefendLaneDesires", "UpdateFarmLaneDesires",
               "UpdateRoamDesire", "UpdateRoshanDesire"):
        assert f"function {fn}()" in desires
    assert 'require(GetScriptDirectory() .. "/strategy_bridge")' in desires
    assert "Mirx.Think()" in desires
    for intent in ("push_lane", "defend", "farm", "group", "retreat", "attempt_objective"):
        assert intent in bridge and intent in desires
    assert "GetBot()" in bridge and "pcall" in bridge
    assert "CreateRemoteHTTPRequest" in bridge and 'CreateHTTPRequest' in bridge
    assert '":8780"' in bridge and "SetHTTPRequestRawPostBody" in bridge
    assert "ActionImmediate_Chat" in bridge and "[Mirx]" in bridge
    assert "io.open" not in bridge and "HTTPRequest = function" not in bridge
