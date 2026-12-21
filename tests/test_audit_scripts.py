"""Regression tests for the small, certain fixes made in the open-source readiness audit of scripts/."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _load_in_dir(rel: str, name: str):
    """Load a script from scripts/ (or a subfolder) with that folder importable."""
    folder = (ROOT / rel).parent
    added = str(folder) not in sys.path
    if added:
        sys.path.insert(0, str(folder))
    try:
        return _load(ROOT / rel, name)
    finally:
        if added:
            sys.path.remove(str(folder))


def _src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8-sig")


# 1. picture_mode.run_mode: "text" is the old controls path, "picture" is one call per step
#    (scripts/mac/picture_mode_mac.py and scripts/linux/picture_spark.py pass these names).

def test_picture_mode_run_mode_maps_text_and_picture_modes(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "picture_mode.py", "audit_picture_mode")
    monkeypatch.setattr(mod, "RUNS", tmp_path)
    seen = []

    def fake_run_task_live(task, router, office, ledger_path, skills_path, **kw):
        seen.append((task.id, kw.get("picture_mode")))
        return {"id": task.id, "passed": True, "tokens": 0, "wall_s": 0.0, "model_calls": 0,
                "note": "", "cost_usd": 0.0, "served_models": []}

    monkeypatch.setattr(mod, "run_task_live", fake_run_task_live)

    class Task:
        def __init__(self, tid):
            self.id = tid

    for mode in ("text", "before", "picture", "after"):
        mod.run_mode(mode, [Task(mode)], office=None)
    assert seen == [("text", "controls"), ("before", "controls"), ("picture", "one_call"), ("after", "one_call")]


# 2. match_record / dota_clips: the "no encoder" message tells a stranger what to install, no name

def test_match_record_no_encoder_message_is_actionable(tmp_path, monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "linux" / "match_record.py", "audit_match_record")
    monkeypatch.setattr(mod, "RUNS", tmp_path)
    monkeypatch.setattr(mod, "_which_encoder", lambda: None)
    args = type("A", (), {"match": "m1", "display": None, "fps": 10})()
    assert mod.cmd_start(args) == 2
    out = capsys.readouterr().out
    assert "sudo apt install ffmpeg" in out
    assert "Franco" not in out


def test_dota_clips_no_encoder_message_is_actionable(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "linux" / "dota_clips.py", "audit_dota_clips")
    d = tmp_path / "m1"
    (d / "deaths").mkdir(parents=True)
    (d / "screen.webm").write_bytes(b"")
    (d / "screen_started_at.txt").write_text("2026-12-20T10:00:00+00:00", encoding="utf-8")
    (d / "samples.jsonl").write_text(json.dumps({"game_clock_s": 60, "wall_clock_s": 10.0}) + "\n", encoding="utf-8")
    (d / "deaths" / "1.json").write_text(json.dumps({"n": 1, "window": {"start_s": 0, "end_s": 5}}), encoding="utf-8")
    monkeypatch.setattr(mod.shutil, "which", lambda _name: None)
    monkeypatch.setattr(mod, "_gst_available", lambda: False)
    with pytest.raises(SystemExit) as exc:
        mod.build_clips(d)
    msg = str(exc.value)
    assert "sudo apt install ffmpeg" in msg
    assert "Franco" not in msg


# 3. phone_rung6: weather check accepts any city/day answer, not one hardcoded forecast

def test_phone_rung6_weather_answer_does_not_hardcode_a_forecast():
    mod = _load(ROOT / "scripts" / "mac" / "phone_rung6.py", "audit_phone_rung6")
    assert mod.weather_answer("Tomorrow in Denver: high 58°F, 20% chance of rain (low 47°F).")
    assert mod.weather_answer("High of 61 degrees with a 15% chance of rain tomorrow.")
    assert not mod.weather_answer("It looks nice tomorrow.")
    assert not mod.weather_answer("high 58°F")
    assert not mod.weather_answer("")
    assert "56" not in _src("scripts/mac/phone_rung6.py")


# 4. phone_subway_play: no personal Mac account name written into the bench file

def test_phone_subway_play_bench_header_has_no_account_name():
    src = _src("scripts/mac/phone_subway_play.py")
    assert "x2yx" not in src
    assert "the Mac user's phone" in src


# 5. docstrings that did not match the code

def test_subway_decision_docstring_matches_its_constants():
    mod = _load_in_dir("scripts/mac/subway_decision.py", "audit_subway_decision")
    doc = mod.__doc__
    assert str(mod.ACT_BOTTOM) in doc
    assert str(mod.TTC_ACT) in doc
    assert "470" not in doc and "0.45" not in doc


def test_subway_reader_docstring_matches_the_train_and_kind_rules():
    mod = _load_in_dir("scripts/mac/subway_reader.py", "audit_subway_reader")
    doc = mod.__doc__
    assert "25%" in doc and "35%" in doc
    assert "chevron" in doc.lower()
    assert "90" not in doc


def test_dota_patterns_docstring_matches_the_public_cache_and_dead_code_is_gone():
    src = _src("scripts/linux/dota_patterns.py")
    mod = _load(ROOT / "scripts" / "linux" / "dota_patterns.py", "audit_dota_patterns")
    assert "runs/dota/public" in mod.__doc__
    assert "dota_public_placeholder" not in src


def test_review_build_docstring_says_titles_are_verbatim():
    mod = _load(ROOT / "scripts" / "linux" / "review_build.py", "audit_review_build")
    assert "verbatim" in mod.__doc__


def test_story_plan_docstring_matches_the_title_length():
    mod = _load(ROOT / "scripts" / "story_plan.py", "audit_story_plan")
    assert "40" in mod.__doc__
    assert "12 CHARACTERS" in mod.SYSTEM


def test_iphone_first_contact_docstring_says_five_taps():
    mod = _load(ROOT / "scripts" / "mac" / "iphone_first_contact.py", "audit_iphone_fc")
    assert "five approved taps" in mod.__doc__


# 6. scripts that took sys.argv[1] without a usage message

def test_death_review_without_arguments_prints_usage(monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "linux" / "death_review.py", "audit_death_review")
    monkeypatch.setattr(sys, "argv", ["death_review.py"])
    assert mod.main() == 2
    assert "usage:" in capsys.readouterr().out


def test_morph_death_review_without_arguments_prints_usage(monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "linux" / "morph_death_review.py", "audit_morph_death_review")
    monkeypatch.setattr(sys, "argv", ["morph_death_review.py"])
    assert mod.main() == 2
    assert "usage:" in capsys.readouterr().out


def test_hands_replay_without_arguments_prints_usage(monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "linux" / "hands_replay.py", "audit_hands_replay")
    monkeypatch.setattr(sys, "argv", ["hands_replay.py"])
    assert mod.main() == 2
    assert "usage:" in capsys.readouterr().out


def test_dota_minimap_calibrate_bad_point_prints_usage(monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "linux" / "dota_minimap_calibrate.py", "audit_minimap_calibrate")
    monkeypatch.setattr(sys, "argv", ["dota_minimap_calibrate.py", "not-a-point"])
    assert mod.main() == 2
    assert "usage:" in capsys.readouterr().out


def test_dota_replay_selftest_missing_config_says_what_to_write(tmp_path, monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "linux" / "dota_replay_selftest.py", "audit_replay_selftest")
    monkeypatch.setattr(mod, "OUT", tmp_path)
    assert mod.main() == 2
    out = capsys.readouterr().out
    assert "selftest_match.json" in out and "replay_url" in out


# 7. messages that pointed at one person's workflow

def test_dota_first_contact_hints_do_not_address_one_person():
    src = _src("scripts/linux/dota_first_contact.py")
    assert "Spark builder" not in src
    assert "project chat or issue tracker" in src


# 8. scripts run the Python that is running them, not a fixed .venv path

@pytest.mark.parametrize("rel", [
    "scripts/cockpit_shot.py",
    "scripts/demo_rehearsal.py",
    "scripts/parallel_fleet.py",
    "scripts/parallel_long.py",
    "scripts/linux/fleet_of_one.py",
    "scripts/linux/live_fleet_check.py",
])
def test_py_is_the_running_interpreter(rel):
    mod = _load_in_dir(rel, "audit_" + Path(rel).stem)
    assert mod.PY == sys.executable


# 9. PowerShell launchers: no stale date, and a missing .env is explained

def test_run_overnight_has_no_past_default_and_rejects_a_past_stop_time():
    src = _src("scripts/run_overnight.ps1")
    assert "2026-12-18" not in src
    assert 'StopAt = ""' in src
    assert "already in the past" in src


def test_demo_ps1_explains_a_missing_env_file():
    src = _src("scripts/demo.ps1")
    assert "Test-Path $envFile" in src
    assert "scripts\\first_run.py" in src
