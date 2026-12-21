"""Open-source audit round 5: neutral wording, live.py guard, PHASE_WINDOWS, scripts sweep."""

from __future__ import annotations

import ast
import os
import sys
from pathlib import Path

import pytest

from mirx.dota import bridge, item_coach, live, watcher

ROOT = Path(__file__).resolve().parents[1]
LINUX = ROOT / "scripts" / "linux"


# 1. Personal names in scripts/linux (docstrings/messages); the pinned decider default stays.

def test_personal_name_removed_from_five_scripts():
    for name in ("dota_install.py", "match_record.py", "dota_clips.py",
                 "franco_replays_run.py", "dota_sim_e2e.py"):
        text = (LINUX / name).read_text(encoding="utf-8")
        assert "Franco" not in text, name
        assert "franco's" not in text.lower(), name


def test_coach_page_only_keeps_the_pinned_captain_label_default():
    text = (LINUX / "coach_page.py").read_text(encoding="utf-8")
    for i, line in enumerate(text.splitlines(), 1):
        if "Franco" in line:
            assert "CAPTAIN_LABEL" in line, (i, line)
    assert 'const CAPTAIN_LABEL = "Franco";' in text
    # docstrings no longer say 'default "Franco"'
    assert 'default "Franco"' not in text


def test_dota_sim_e2e_uses_the_bridge_default_label():
    text = (LINUX / "dota_sim_e2e.py").read_text(encoding="utf-8")
    assert "bridge.DEFAULT_CAPTAIN_LABEL" in text
    assert '== "Franco"' not in text


def test_coach_page_default_captain_label_is_unchanged(monkeypatch):
    sys.path.insert(0, str(LINUX))
    import coach_page  # noqa: E402
    monkeypatch.delenv("CAPTAIN_LABEL", raising=False)
    assert coach_page.captain_label() == "Franco"
    assert bridge.DEFAULT_CAPTAIN_LABEL == "Franco"


# 2. scripts/linux docstrings: no Windows interpreter paths left.

def test_scripts_linux_have_no_windows_python_paths():
    files = sorted(LINUX.glob("*.py"))
    assert files
    for p in files:
        text = p.read_text(encoding="utf-8-sig")
        assert ".venv\\Scripts" not in text, p.name
        assert "Scripts\\python" not in text, p.name
        assert "python.exe" not in text, p.name


# 3. live.py: deaths_mod_fountain after the import block; linux_dota import guarded.

def test_live_imports_come_before_function_definitions():
    tree = ast.parse((ROOT / "src" / "mirx" / "dota" / "live.py").read_text(encoding="utf-8"))
    last_import = max(n.lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)))
    defs = [n.lineno for n in tree.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))]
    assert defs and last_import < min(defs)
    assert callable(live.deaths_mod_fountain)
    assert live.deaths_mod_fountain("radiant") == live.deaths_mod_fountain("unknown")


def test_live_hands_need_linux_x11_message(monkeypatch):
    import mirx.agents as agents
    monkeypatch.setitem(sys.modules, "mirx.agents.linux_dota", None)
    monkeypatch.delattr(agents, "linux_dota", raising=False)
    with pytest.raises(RuntimeError, match="hands need Linux X11"):
        live._linux_dota()
    monkeypatch.setenv("MIRX_DOTA_LOCAL_LOBBY", "1")
    sender = live.make_dota_sender()
    with pytest.raises(RuntimeError, match="hands need Linux X11"):
        sender([])


def test_live_imports_without_x11():
    """live.py must import on a machine with no X11 (the Dota target stays lazy)."""
    code = "import mirx.dota.live as m; print(callable(m.make_dota_sender))"
    env = {k: v for k, v in os.environ.items() if k != "DISPLAY"}
    env["PYTHONPATH"] = str(ROOT / "src")
    proc = __import__("subprocess").run([sys.executable, "-c", code], cwd=ROOT / "src",
                                        env=env, capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr


# 4. watcher.py docstrings/comments: neutral wording, no behavior change.

def test_watcher_docstrings_and_comments_use_neutral_wording():
    text = (ROOT / "src" / "mirx" / "dota" / "watcher.py").read_text(encoding="utf-8")
    assert watcher.__doc__ and not __import__("re").search(r"\b(he|him|his)\b", watcher.__doc__)
    for phrase in ("closing on him", "while he stands", "he is under", "while he is dead"):
        assert phrase not in text
    # behavior unchanged: an enemy mid unseen for 8 s still fires "missing"
    w = watcher.Watcher(cooldown_s=0.0)
    rows = [
        {"hero": watcher.HERO, "team": "radiant", "alive": True, "x": 0, "y": 0,
         "health": 1000, "max_health": 1000},
        {"hero": "npc_dota_hero_lina", "team": "dire", "alive": True, "visible": False,
         "lane": "mid", "last_seen_s": 9.0},
    ]
    alerts = w.on_table(100.0, rows)
    assert any(a["code"] == "missing" for a in alerts)


# 5. item_coach: PHASE_WINDOWS agrees with phase_for at clock 0.

def test_phase_windows_match_phase_for_boundaries():
    assert item_coach.phase_for(-1) == "start"
    assert item_coach.phase_for(0) == "early_0_10"
    assert item_coach.phase_for(599) == "early_0_10"
    assert item_coach.phase_for(600) == "mid_10_15"
    assert item_coach.PHASE_WINDOWS["start"][1] == 0
    assert item_coach.PHASE_WINDOWS["early_0_10"] == (0, 600)
    for clock in (-1, 0, 300, 700):
        phase = item_coach.phase_for(clock)
        a, b = item_coach.PHASE_WINDOWS[phase]
        assert a <= clock < b, (clock, phase)


def test_purchase_at_clock_zero_is_in_early_not_start():
    games = [{"purchases": [{"item": "branches", "t": -5}, {"item": "tango", "t": 0}]}]
    start = {it["key"] for it in item_coach.build_order("start", games=games)}
    early = {it["key"] for it in item_coach.build_order("early_0_10", games=games)}
    assert start == {"branches"}
    assert early == {"tango"}
