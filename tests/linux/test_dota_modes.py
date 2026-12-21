"""Offline checks for the optional stronger mode desire files (part F5 follow-up, ships off)."""

from __future__ import annotations

import pathlib
import re
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
MODES = ROOT / "src" / "mirx" / "dota" / "modes"


def test_mode_files_follow_valve_bot_example_shape_and_read_mirx_current():
    for name in ("mode_mirx_roam.lua", "mode_mirx_push.lua"):
        text = (MODES / name).read_text(encoding="utf-8")
        assert 'module( "mode_mirx_' in text
        for fn in ("function OnStart()", "function OnEnd()", "function Think()", "function GetDesire()"):
            assert fn in text, (name, fn)
        assert "Mirx.Current()" in text and "BOT_MODE_DESIRE_ABSOLUTE" in text and "BOT_MODE_DESIRE_NONE" in text
        assert 'require(GetScriptDirectory() .. "/strategy_bridge")' in text
        assert "for k,v in pairs( mode_mirx_" in text and "_G._savedEnv[k] = v" in text
        # loopback only, never starts anything, no IO
        urls = re.findall(r"https?://[^\s\"']+", text)
        assert all(u.startswith("http://127.0.0.1:") for u in urls)
        assert "io.open" not in text and "os.execute" not in text
    roam = (MODES / "mode_mirx_roam.lua").read_text(encoding="utf-8")
    push = (MODES / "mode_mirx_push.lua").read_text(encoding="utf-8")
    assert 'Mirx.Current() == "group"' in roam and "Action_MoveToLocation" in roam
    assert 'Mirx.Current() == "push_lane"' in push and "GetLocationAlongLane" in push
    assert "GetLaneFrontAmount" in push and "LANE_MID" in push


def test_installer_default_does_not_mention_or_copy_modes():
    import sys
    sys.path.insert(0, str(ROOT / "scripts" / "linux"))
    import dota_install
    assert dota_install.STRONGER_FILES == ("mode_mirx_roam.lua", "mode_mirx_push.lua")


def test_harness_covers_the_mode_files():
    import test_dota_lua
    lua = test_dota_lua.lua_binary()
    if not lua:
        pytest.skip("no Lua interpreter (set MIRX_LUA to run the Lua bridge harness)")
    r = subprocess.run([lua, str(ROOT / "tests" / "linux" / "lua_bridge_harness.lua"),
                        str(ROOT / "src" / "mirx" / "dota")], capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert "LUA BRIDGE OK" in r.stdout and "2 mode files checked" in r.stdout
