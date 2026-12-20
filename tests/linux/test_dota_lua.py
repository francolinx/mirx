"""Runs the Lua bridge harness against strategy_bridge.lua and team_desires.lua when a Lua
interpreter is available (MIRX_LUA or lua5.4 / lua5.1 / lua on PATH); skipped otherwise."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def lua_binary() -> str | None:
    env = os.environ.get("MIRX_LUA")
    if env and pathlib.Path(env).exists():
        return env
    for name in ("lua5.4", "lua5.1", "lua"):
        found = shutil.which(name)
        if found:
            return found
    return None


def test_lua_bridge_and_team_desires_harness():
    lua = lua_binary()
    if not lua:
        pytest.skip("no Lua interpreter (set MIRX_LUA to run the Lua bridge harness)")
    harness = ROOT / "tests" / "linux" / "lua_bridge_harness.lua"
    r = subprocess.run([lua, str(harness), str(ROOT / "src" / "mirx" / "dota")],
                       capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert "LUA BRIDGE OK" in r.stdout


def test_lua_hero_selection_harness():
    lua = lua_binary()
    if not lua:
        pytest.skip("no Lua interpreter (set MIRX_LUA to run the Lua bridge harness)")
    harness = ROOT / "tests" / "linux" / "lua_hero_selection_harness.lua"
    r = subprocess.run([lua, str(harness), str(ROOT / "src" / "mirx" / "dota")],
                       capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert "HERO SELECTION OK" in r.stdout


def test_lua_ability_hook_harness():
    lua = lua_binary()
    if not lua:
        pytest.skip("no Lua interpreter (set MIRX_LUA to run the Lua ability harness)")
    harness = ROOT / "tests" / "linux" / "lua_ability_harness.lua"
    r = subprocess.run([lua, str(harness), str(ROOT / "src" / "mirx" / "dota")],
                       capture_output=True, text=True, timeout=20)
    assert r.returncode == 0, r.stderr
    assert "ABILITY HOOK OK" in r.stdout
