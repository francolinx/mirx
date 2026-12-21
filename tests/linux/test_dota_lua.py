"""Runs the Lua bridge harness against strategy_bridge.lua and team_desires.lua when a Lua
interpreter is available (MIRX_LUA or lua5.4 / lua5.1 / lua on PATH); skipped otherwise."""

from __future__ import annotations

import os
import pathlib
import shutil
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]


def lua_binary(which=None) -> str | None:
    env = os.environ.get("MIRX_LUA")
    if env and pathlib.Path(env).exists():
        return env
    # Dota 2's Lua is 5.1 and the harness uses newproxy / module(), so 5.1 comes first.
    which = which or shutil.which
    for name in ("lua5.1", "lua5.4", "lua"):
        found = which(name)
        if found:
            return found
    return None


def test_lua_binary_prefers_lua51_when_both_are_installed(monkeypatch):
    monkeypatch.delenv("MIRX_LUA", raising=False)
    found = {"lua5.1": "/usr/bin/lua5.1", "lua5.4": "/usr/bin/lua5.4", "lua": "/usr/bin/lua"}
    assert lua_binary(found.get) == "/usr/bin/lua5.1"
    assert lua_binary(lambda name: found.get(name) if name != "lua5.1" else None) == "/usr/bin/lua5.4"
    assert lua_binary(lambda name: None) is None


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
