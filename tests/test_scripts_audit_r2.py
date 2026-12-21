"""Round-2 open-source audit fixes in scripts/: mode mapping, public-copy scan, error messages,
personal paths, docstrings, and tests for secret_scan / fetch_match / side_by_side."""
from __future__ import annotations

import dataclasses
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"


def load_script(name: str, subdir: str = ""):
    path = SCRIPTS / subdir / f"{name}.py"
    if subdir == "linux":
        sys.path.insert(0, str(SCRIPTS / "linux"))
    spec = importlib.util.spec_from_file_location(f"r2_{subdir}_{name}".replace("/", "_"), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------- picture_mode mode mapping

@pytest.mark.parametrize("mode,expected_picture,expected_observe", [
    ("before", "controls", "image"),
    ("after", "one_call", "image"),
    ("picture", "one_call", "image"),
    ("text", None, "text"),
])
def test_run_mode_maps_text_to_text_mode_and_picture_to_picture_mode(tmp_path, monkeypatch, mode, expected_picture,
                                                                      expected_observe):
    pm = load_script("picture_mode")
    seen = []

    class FakeRouter:
        def __init__(self, *_a, **_k):
            pass

    class FakeLedger:
        def __init__(self, *_a, **_k):
            pass

    def fake_run_task_live(task, router, office, ledger_path, skills_path, **kw):
        seen.append((task.observe, kw.get("picture_mode")))
        return {"passed": True, "tokens": 1, "wall_s": 0.1, "model_calls": 0, "note": "", "cost_usd": 0.0}

    monkeypatch.setattr(pm, "RUNS", tmp_path)
    monkeypatch.setattr(pm, "Router", FakeRouter)
    monkeypatch.setattr(pm, "Ledger", FakeLedger)
    monkeypatch.setattr(pm, "run_task_live", fake_run_task_live)
    from mirx.evals.suite import Task
    task = Task("p1", "tuning", "browser", "On the phone, open Settings.", observe="image")
    pm.run_mode(mode, [task], office=None)
    assert seen == [(expected_observe, expected_picture)]


def test_run_mode_rejects_unknown_mode():
    pm = load_script("picture_mode")
    with pytest.raises(ValueError, match="unknown mode"):
        pm.run_mode("bogus", [], office=None)


# ---------------------------------------------------------------- make_public_copy

def test_make_public_copy_has_no_personal_account_id_or_dead_redact():
    src = (SCRIPTS / "make_public_copy.py").read_text(encoding="utf-8")
    assert ("1816" + "17941") not in src
    assert "REDACT" not in src


def _git_repo(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    return repo


@pytest.mark.skipif(shutil.which("git") is None, reason="git needed")
def test_make_public_copy_scans_secret_shaped_text_in_test_paths(tmp_path, monkeypatch, capsys):
    mod = load_script("make_public_copy")
    repo = _git_repo(tmp_path)
    (repo / "tests").mkdir()
    (repo / "tests" / "leak.py").write_text('FLEET_TOKEN' + '="abcdefghijklmnop1234"\n', encoding="utf-8")
    (repo / ".env.example").write_text("FLEET_TOKEN=\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    out = tmp_path / "out"
    monkeypatch.chdir(repo)
    monkeypatch.setenv("MIRX_ACCOUNT_ID", "")
    monkeypatch.setattr(sys, "argv", ["make_public_copy.py", "--out", str(out), "--allow-no-account-id"])
    assert mod.main() == 3
    assert "tests/leak.py" in capsys.readouterr().out
    assert not (out / ".git").exists()          # stopped before the commit


@pytest.mark.skipif(shutil.which("git") is None, reason="git needed")
def test_make_public_copy_refuses_without_an_account_id_unless_allowed(tmp_path, monkeypatch, capsys):
    mod = load_script("make_public_copy")
    repo = _git_repo(tmp_path)
    (repo / "notes.md").write_text("hello world\n", encoding="utf-8")
    (repo / ".env.example").write_text("FLEET_TOKEN=\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    out = tmp_path / "out"
    monkeypatch.chdir(repo)
    monkeypatch.setenv("MIRX_ACCOUNT_ID", "")
    monkeypatch.setattr(sys, "argv", ["make_public_copy.py", "--out", str(out)])
    assert mod.main() == 2
    assert "account-id" in capsys.readouterr().err
    assert not out.exists()
    monkeypatch.setattr(sys, "argv", ["make_public_copy.py", "--out", str(out), "--allow-no-account-id"])
    assert mod.main() == 0
    assert (out / "notes.md").read_text(encoding="utf-8") == "hello world\n"


def test_the_tracked_repo_has_no_secret_shaped_text_for_the_public_copy_scan():
    mod = load_script("make_public_copy")
    root = ROOT
    files = subprocess.run(["git", "ls-files", "-z"], cwd=root, capture_output=True, check=True).stdout.decode().split("\0")
    hits = []
    for f in files:
        if not f or f == ".env.example" or pathlib.Path(f).suffix.lower() not in mod.TEXT_EXT:
            continue
        p = root / f
        if not p.is_file():
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if mod.SECRET.search(line):
                hits.append(f"{f}:{n}")
    assert hits == []


# ---------------------------------------------------------------- deaths_from_take ffmpeg check

def test_deaths_from_take_without_ffmpeg_prints_install_hint(monkeypatch, capsys):
    mod = load_script("deaths_from_take", "linux")
    monkeypatch.setattr(mod.shutil, "which", lambda _name: None)
    assert mod.main(["take.mkv"]) == 2
    err = capsys.readouterr().err
    assert "ffmpeg" in err and "sudo apt install ffmpeg" in err


# ---------------------------------------------------------------- secret_scan

def test_secret_scan_env_secrets_reads_secret_names_only(tmp_path, monkeypatch):
    mod = load_script("secret_scan")
    env = tmp_path / ".env"
    env.write_text("FIREWORKS_API_KEY" + "=fw_example_1234567890\nFLEET_TOKEN=short\nNOTES=hello world\n", encoding="utf-8")
    monkeypatch.setattr(mod, "ENV", env)
    secrets = mod.env_secrets()
    assert secrets == {"FIREWORKS_API_KEY": "fw_example_1234567890"}


def test_secret_scan_patterns_finds_key_shaped_strings_without_printing_value(capsys):
    mod = load_script("secret_scan")
    raw = (b"commit abcdef1234567890\n"
           b"diff --git a/x.py b/x.py\n"
           b"+API = 'fw_" + b"A1b2C3d4E5f6G7h8I9j0K1l2" + b"'\n")
    random_hits, placeholder_hits = mod.scan_patterns(raw)
    out = capsys.readouterr().out
    assert random_hits >= 1
    assert "fw_A1b2C3d4" not in out           # never prints a value
    assert "RANDOM-LOOKING" in out


def test_secret_scan_exact_reports_commit_and_path_without_value(capsys):
    mod = load_script("secret_scan")
    raw = b"commit 1234567890ab\ndiff --git a/a.txt b/a.txt\n+token is s3cr3t-value-here\n"
    hits = mod.scan_exact(raw, {"FLEET_TOKEN": "s3cr3t-value-here"})
    out = capsys.readouterr().out
    assert hits == 1 and "a.txt" in out and "s3cr3t-value-here" not in out


# ---------------------------------------------------------------- fetch_match

def test_fetch_match_strips_personal_fields():
    mod = load_script("fetch_match")
    data = {"players": [{"account_id": 1, "personaname": "someone", "hero_id": 10}],
            "radiant_name": "team a", "dire_name": "team b", "match_id": 1}
    out = mod.strip_personal(data)
    assert out["players"] == [{"hero_id": 10}]
    assert out["radiant_name"] is None and out["dire_name"] is None and out["match_id"] == 1


# ---------------------------------------------------------------- side_by_side

def test_side_by_side_escapes_labels_and_builds_filter_graph():
    mod = load_script("side_by_side")
    assert mod._esc("A:B'c%") == "A\\:B\u2019c\\%"
    g = mod.graph(["Mirx", "Sky:dive"], [0.0, 3.0], [10.0, 5.0], [0.0, 4.0], 720, 1.0, None)
    assert "trim=start=3.000" in g and "tpad=stop_mode=clone:stop_duration=5.000" in g
    assert "Sky\\:dive" in g and "hstack=inputs=2" in g
    g2 = mod.graph(["a", "b"], [0, 0], [2, 2], [0, 0], 720, 4.0, None)
    assert "setpts=PTS/4.0000" in g2


# ---------------------------------------------------------------- dota_patterns DOTA_ACCOUNT_ID branch

def test_dota_patterns_loads_own_matches_from_public_cache(tmp_path, monkeypatch):
    mod = load_script("dota_patterns", "linux")
    pub = tmp_path / "runs" / "dota" / "public"
    pub.mkdir(parents=True)
    (pub / "9156417103.json").write_text('{"match_id": 9156417103, "players": []}', encoding="utf-8")
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    monkeypatch.setenv("DOTA_ACCOUNT_ID", "123456")
    seen = {}

    def fake_counts(ms):
        seen["matches"] = ms
        zero = {"n": 0, "games": 0, "evidence": []}
        by_phase = {k: zero for k in ("0_10_min", "10_20_min", "after_20_min", "in_a_fight", "caught_alone",
                                      "behind_in_levels", "within_30s_of_buying")}
        return {"by_phase": by_phase, "two_deaths_in_two_minutes": zero, "deaths_with_hero_killer": 0,
                "matches_N": len(ms), "deaths_with_no_hero_killer": 0}

    monkeypatch.setattr(mod, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setattr(mod.patterns, "counts_from_matches", fake_counts)
    monkeypatch.setattr(mod.patterns, "write_note",
                        lambda *a, **k: {"note": "n", "accepted": True, "ms": 1, "tokens": 1, "cost": 0.0,
                                         "served": "x"})
    monkeypatch.setattr(mod, "Router", lambda *_a, **_k: object())
    monkeypatch.setattr(mod, "Ledger", lambda *_a, **_k: object())
    monkeypatch.setattr(mod, "write_section", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["dota_patterns.py", "--no-write"])
    assert mod.main() == 0
    assert [m["match_id"] for m in seen["matches"]] == [9156417103]


# ---------------------------------------------------------------- strings / docstrings / static checks

def test_no_personal_name_left_in_scripts():
    hits = []
    for p in list(SCRIPTS.rglob("*.py")) + list(SCRIPTS.rglob("*.ps1")) + list(SCRIPTS.rglob("*.sh")):
        if "Franco" in p.read_text(encoding="utf-8", errors="replace"):
            hits.append(str(p.relative_to(ROOT)))
    assert hits == []


def test_no_hardcoded_user_home_or_account_id_in_scripts():
    for p in SCRIPTS.rglob("*.py"):
        text = p.read_text(encoding="utf-8", errors="replace")
        assert "/Users/x2yx" not in text, p
        assert ("1816" + "17941") not in text, p


def test_machine_specific_error_messages_are_neutral():
    assert "ask Franco" not in (SCRIPTS / "linux" / "dota_clips.py").read_text(encoding="utf-8")
    assert "Ask Franco" not in (SCRIPTS / "linux" / "match_record.py").read_text(encoding="utf-8")
    assert "Spark builder" not in (SCRIPTS / "linux" / "dota_first_contact.py").read_text(encoding="utf-8")
    coach = (SCRIPTS / "linux" / "coach_page.py").read_text(encoding="utf-8")
    assert "Franco" not in coach and "Captain (override" in coach
    assert '"Franco"' not in (SCRIPTS / "linux" / "dota_sim_e2e.py").read_text(encoding="utf-8")


def test_docstring_fixes_hold():
    assert "raises when the token is missing" not in (SCRIPTS / "mac" / "join_check.sh").read_text(encoding="utf-8")
    assert "raises KeyError on Linux" not in (SCRIPTS / "linux" / "run_linux_tasks.py").read_text(encoding="utf-8")
    assert "at most 12 characters" in (SCRIPTS / "story_plan.py").read_text(encoding="utf-8")
    assert "0.45 s" not in (SCRIPTS / "mac" / "subway_decision.py").read_text(encoding="utf-8")
    assert "team_desires.lua and" not in (SCRIPTS / "linux" / "dota_start.py").read_text(encoding="utf-8")
    assert "hero_selection.lua" in (SCRIPTS / "linux" / "dota_start.py").read_text(encoding="utf-8")
    assert "laptop.tailnet.ts.net" not in (SCRIPTS / "fleet_demo_check.py").read_text(encoding="utf-8")
    assert "DOTA_FRANCO_DEATHS" not in (SCRIPTS / "linux" / "death_review.py").read_text(encoding="utf-8")
    assert "DOTA_DEATHS_REVIEW.md" in (SCRIPTS / "linux" / "death_cards_build.py").read_text(encoding="utf-8")
    assert "DOTA_DEATHS_REVIEW.md" in (SCRIPTS / "linux" / "franco_deaths_build.py").read_text(encoding="utf-8")
    assert "the two files above" not in (SCRIPTS / "linux" / "dota_install.py").read_text(encoding="utf-8")


def test_shell_launcher_fixes_hold():
    demo = (SCRIPTS / "demo.ps1").read_text(encoding="utf-8")
    assert "Test-Path $envFile" in demo and "first_run.py" in demo
    assert "2026-12-18" not in (SCRIPTS / "run_overnight.ps1").read_text(encoding="utf-8")
    assert "Hour -ne 8" not in (SCRIPTS / "night.ps1").read_text(encoding="utf-8")
    assert '"08"' not in (SCRIPTS / "night.sh").read_text(encoding="utf-8")
    assert "missing machines:" in (SCRIPTS / "demo_check.py").read_text(encoding="utf-8")
    assert "2.5 s" in (SCRIPTS / "mac" / "iphone_first_contact.py").read_text(encoding="utf-8")
    assert "getpass.getuser()" in (SCRIPTS / "mac" / "phone_subway_play.py").read_text(encoding="utf-8")
    assert "dota_public_placeholder" not in (SCRIPTS / "linux" / "dota_patterns.py").read_text(encoding="utf-8")
    assert "opendota\").replace" not in (SCRIPTS / "linux" / "dota_fetch_items.py").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("bash") is None, reason="bash needed")
def test_shell_scripts_parse():
    for p in list(SCRIPTS.glob("*.sh")) + list(SCRIPTS.rglob("*.sh")):
        r = subprocess.run(["bash", "-n", str(p)], capture_output=True, text=True)
        assert r.returncode == 0, f"{p}: {r.stderr}"
