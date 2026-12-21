"""Round-2 tests-audit additions: the missing-token message and the Paint-only verbs path/fill/size."""

from __future__ import annotations

import sys
import types

import pytest

from mirx import env as env_mod
from mirx.commands import ParseError, parse


# ---------- mirx.env.fleet_token: the error says what to do next ----------

def test_fleet_token_missing_names_the_variable_and_the_file(tmp_path, monkeypatch):
    monkeypatch.setattr(env_mod, "ROOT", tmp_path)        # no .env in this directory
    monkeypatch.delenv("FLEET_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match=r"FLEET_TOKEN is not set.*\.env"):
        env_mod.fleet_token()


def test_fleet_token_reads_a_non_empty_value(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("FLEET_TOKEN" + "=from-the-env-file\n", encoding="utf-8")
    monkeypatch.setattr(env_mod, "ROOT", tmp_path)
    monkeypatch.delenv("FLEET_TOKEN", raising=False)
    assert env_mod.fleet_token() == "from-the-env-file"
    monkeypatch.delenv("FLEET_TOKEN", raising=False)       # load_dotenv set it; leave the process clean


# ---------- command verbs path / fill / size ----------

def test_path_fill_and_size_parse():
    p = parse("path 10,10 20,20 30,40")
    assert (p.verb, p.target, p.text) == ("path", "10,10 20,20 30,40", None)
    f = parse("fill 500,500")
    assert (f.verb, f.target, f.text) == ("fill", "500,500", None)
    s = parse("size 2")
    assert (s.verb, s.target, s.text) == ("size", "2", None)
    twelve = " ".join(f"{i * 10},{i * 10}" for i in range(12))
    assert parse(f"path {twelve}").target == twelve


@pytest.mark.parametrize("line", [
    "path", "path 1,1 2,2",                                  # fewer than 3 points
    "path " + " ".join(f"{i},0" for i in range(13)),         # more than 12 points
    "fill", "fill 1,1 2,2",
    "size", "size 1 2",
])
def test_path_fill_and_size_refuse_bad_arguments(line):
    with pytest.raises(ParseError):
        parse(line)


def _paint_agent():
    from mirx.agents import windows as W
    agent = W.WindowsAgent(allowed_apps=("paint",))
    agent.owned = {12345: "paint"}
    agent._draw_hwnd = 12345
    agent.is_allowed = lambda hwnd: True
    agent.draw_canvas = (100, 200, 400, 300)             # left, top, w, h
    calls = []
    agent._mouse_path = lambda pts: calls.append(("path", list(pts)))
    agent._click_at = lambda x, y: calls.append(("click", x, y))
    agent._draw_fill = (150, 260)
    agent._draw_brush = (160, 260)
    agent._draw_size = (170, 260)
    return agent, calls


def test_path_draws_every_point_inside_the_owned_paint_canvas():
    agent, calls = _paint_agent()
    agent._draw_act(parse("path 0,0 500,500 1000,1000"))
    assert len(calls) == 1 and calls[0][0] == "path" and len(calls[0][1]) == 3
    for x, y in calls[0][1]:
        assert 100 <= x < 500 and 200 <= y < 500


def test_fill_picks_the_bucket_clicks_the_point_and_returns_to_the_brush():
    agent, calls = _paint_agent()
    agent._draw_act(parse("fill 500,500"))
    assert [c[0] for c in calls] == ["click", "click", "click"]
    assert calls[0][1:] == agent._draw_fill
    assert 100 <= calls[1][1] < 500 and 200 <= calls[1][2] < 500
    assert calls[2][1:] == agent._draw_brush
    agent._draw_fill = None
    with pytest.raises(RuntimeError, match="Fill tool is not available"):
        agent._draw_act(parse("fill 500,500"))


def test_size_clicks_the_slider_and_sends_the_right_key_count(monkeypatch):
    sent = []
    fake_kb = types.ModuleType("pywinauto.keyboard")
    fake_kb.send_keys = lambda keys, pause=0: sent.append(keys)
    fake_pkg = types.ModuleType("pywinauto")
    fake_pkg.keyboard = fake_kb
    monkeypatch.setitem(sys.modules, "pywinauto", fake_pkg)
    monkeypatch.setitem(sys.modules, "pywinauto.keyboard", fake_kb)

    agent, calls = _paint_agent()
    agent._draw_act(parse("size 2"))
    assert calls == [("click", *agent._draw_size)]
    assert sent == ["{HOME}" + "{RIGHT}" * (4 - 2)]       # HOME = 4 (thickest), each RIGHT thinner
    for bad in ("0", "5"):
        with pytest.raises(RuntimeError, match="brush size"):
            agent._draw_act(parse(f"size {bad}"))
    agent._draw_size = None
    with pytest.raises(RuntimeError, match="brush size"):
        agent._draw_act(parse("size 2"))


def test_paint_verbs_are_refused_outside_an_owned_paint_window():
    agent, calls = _paint_agent()
    agent.owned = {}
    for line in ("path 0,0 500,500 1000,1000", "fill 500,500", "size 2"):
        with pytest.raises(RuntimeError, match="refused: drawing is only allowed in a Paint window"):
            agent._draw_act(parse(line))
    assert calls == []
    agent2, calls2 = _paint_agent()
    with pytest.raises(RuntimeError, match="outside the 0..1000 canvas grid"):
        agent2._draw_act(parse("path 0,0 1001,0 10,10"))
    assert calls2 == []
