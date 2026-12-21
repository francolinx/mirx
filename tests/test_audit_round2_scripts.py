"""Round-2 audit tests for scripts/: round-1 regressions and fixes for what round 1 missed."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _src(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8-sig")


# 1. hands_replay: round 1 added a usage message with return 2, but the script called main()
#    without SystemExit, so the process still exited 0.

def test_hands_replay_process_exits_2_without_arguments():
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "linux" / "hands_replay.py")],
                       capture_output=True, text=True, cwd=ROOT, timeout=60)
    assert p.returncode == 2
    assert "usage:" in p.stdout


# 2. make_public_copy: no personal account id hardcoded, no malformed dead REDACT regex, and an
#    omitted --account-id no longer treats the empty string as present in every file.

def test_make_public_copy_has_no_hardcoded_account_id_or_dead_redact():
    src = _src("scripts/make_public_copy.py")
    assert "181617941" not in src
    assert "REDACT" not in src


def _fake_git(root: Path, files: list[str]):
    def run(cmd, *a, **kw):
        if cmd[:2] == ["git", "rev-parse"]:
            return types.SimpleNamespace(stdout=str(root) + "\n", returncode=0)
        if cmd[:2] == ["git", "ls-files"]:
            data = ("\0".join(files) + "\0")
            stdout = data if kw.get("text") else data.encode("utf-8")
            return types.SimpleNamespace(stdout=stdout, returncode=0)
        return types.SimpleNamespace(stdout="", returncode=0)
    return run


def test_make_public_copy_without_account_id_keeps_text_and_succeeds(tmp_path, monkeypatch, capsys):
    mod = _load(ROOT / "scripts" / "make_public_copy.py", "r2_make_public_copy")
    root = tmp_path / "repo"
    (root / "sub").mkdir(parents=True)
    (root / "a.md").write_text("match id 123456789 stays\n", encoding="utf-8")
    (root / "sub" / "b.py").write_text("x = 1\n", encoding="utf-8")
    (root / ".env").write_text("FLEET_TOKEN=abcdefabcdefabcdef\n", encoding="utf-8")
    monkeypatch.setattr(mod.subprocess, "run", _fake_git(root, ["a.md", "sub/b.py", ".env"]))
    out = tmp_path / "public"
    monkeypatch.setattr(sys, "argv", ["make_public_copy.py", "--out", str(out)])
    monkeypatch.delenv("MIRX_ACCOUNT_ID", raising=False)
    assert mod.main() == 0
    assert "123456789" in (out / "a.md").read_text(encoding="utf-8")
    assert "<account id removed>" not in (out / "a.md").read_text(encoding="utf-8")
    assert not (out / ".env").exists()
    assert "no --account-id" in capsys.readouterr().out


def test_make_public_copy_replaces_given_account_id(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "make_public_copy.py", "r2_make_public_copy_2")
    root = tmp_path / "repo"
    root.mkdir()
    (root / "a.md").write_text("match id 123456789 here\n", encoding="utf-8")
    monkeypatch.setattr(mod.subprocess, "run", _fake_git(root, ["a.md"]))
    out = tmp_path / "public"
    monkeypatch.setattr(sys, "argv", ["make_public_copy.py", "--out", str(out), "--account-id", "123456789"])
    assert mod.main() == 0
    assert (out / "a.md").read_text(encoding="utf-8") == "match id <account id removed> here\n"


# 3. dota_patterns: the DOTA_ACCOUNT_ID branch globbed runs/dota/public/*.json for ids but loaded
#    matches/<id>.json from the package data folder, so the cached public files were never read.

def test_dota_patterns_load_public_matches_reads_the_public_folder(tmp_path):
    mod = _load(ROOT / "scripts" / "linux" / "dota_patterns.py", "r2_dota_patterns")
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "1234567890.json").write_text(json.dumps({"match_id": 1234567890}), encoding="utf-8")
    (pub / "1234567891.json").write_text(json.dumps({"match_id": 1234567891}), encoding="utf-8")
    (pub / "notes.json").write_text(json.dumps({"not": "a match"}), encoding="utf-8")
    (pub / "1234567892.json").write_text("{not json", encoding="utf-8")
    assert [m["match_id"] for m in mod.load_public_matches(pub, 20)] == [1234567890, 1234567891]
    assert [m["match_id"] for m in mod.load_public_matches(pub, 1)] == [1234567890]
    assert mod.load_public_matches(tmp_path / "missing", 20) == []


def test_dota_patterns_main_uses_the_public_cache_when_account_id_is_set(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "linux" / "dota_patterns.py", "r2_dota_patterns_main")
    pub = tmp_path / "runs" / "dota" / "public"
    pub.mkdir(parents=True)
    (pub / "1234567890.json").write_text(json.dumps({"match_id": 1234567890}), encoding="utf-8")
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr(mod, "ROOT", tmp_path)
    monkeypatch.setattr(mod, "OUT", out)
    monkeypatch.setattr(mod, "load_dotenv", lambda: None)
    monkeypatch.setenv("DOTA_ACCOUNT_ID", "42")
    seen = []

    def fake_counts(matches):
        seen.extend(matches)
        b = {"n": 0, "games": 0, "evidence": []}
        keys = ("0_10_min", "10_20_min", "after_20_min", "in_a_fight", "caught_alone",
                "behind_in_levels", "within_30s_of_buying")
        counts = {k: dict(b) for k in keys}
        counts["by_phase"] = {k: dict(b) for k in keys}
        counts["two_deaths_in_two_minutes"] = {"n": 0, "games": 0, "evidence": []}
        counts["deaths_with_hero_killer"] = 0
        counts["deaths_with_no_hero_killer"] = 0
        counts["matches_N"] = len(matches)
        return counts

    monkeypatch.setattr(mod.patterns, "counts_from_matches", fake_counts)
    monkeypatch.setattr(mod.patterns, "write_note",
                        lambda *a, **k: {"note": "n", "accepted": True, "ms": 1, "tokens": 1,
                                         "cost": 0.0, "served": "auto"})
    monkeypatch.setattr(mod, "Router", lambda *a, **k: object())
    monkeypatch.setattr(sys, "argv", ["dota_patterns.py", "--hero", "10", "--no-write"])
    assert mod.main() == 0
    assert [m["match_id"] for m in seen] == [1234567890]


# 4. morph_study_find: round 1 added this script with a dead `if False else` duplicate request
#    and no mkdir for the output folder.

def test_morph_study_find_writes_candidates_and_creates_the_folder(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "linux" / "morph_study_find.py", "r2_morph_study_find")
    calls = []

    def fake_get(url):
        calls.append(url)
        if "explorer" in url:
            return {"rows": [{"match_id": 111, "duration": 1800, "leagueid": 0}]}
        return {"duration": 1800, "leagueid": 0, "replay_url": "https://example.invalid/r.dem.bz2",
                "players": [{"hero_id": 10, "lane_role": 2, "win": True}]}

    monkeypatch.setattr(mod, "get", fake_get)
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)
    out = tmp_path / "runs" / "dota" / "replays" / "study_candidates.json"
    monkeypatch.setattr(mod, "OUT", out)
    assert mod.main() == 0
    rows = json.loads(out.read_text(encoding="utf-8"))
    assert len(rows) == 1 and rows[0]["match_id"] == 111 and rows[0]["replay"] is True
    assert "if False" not in _src("scripts/linux/morph_study_find.py")


# 5. death_cards_build: main() returns 1 when there is nothing to build, but the script called
#    main() without SystemExit, so the process exited 0.

def test_death_cards_build_process_exits_1_when_no_timelines(tmp_path):
    script = tmp_path / "scripts" / "linux" / "death_cards_build.py"
    script.parent.mkdir(parents=True)
    script.write_text(_src("scripts/linux/death_cards_build.py"), encoding="utf-8")
    p = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                       cwd=tmp_path, timeout=60)
    assert p.returncode == 1
    assert "no timelines" in p.stdout


# 6. morph_study_candidates: writes runs/dota/replays/study_candidates.json; a fresh clone has no
#    runs/ folder yet, so main must create it.

def test_morph_study_candidates_creates_the_replays_folder(tmp_path, monkeypatch):
    mod = _load(ROOT / "scripts" / "linux" / "morph_study_candidates.py", "r2_morph_study_candidates")

    def fake_get(url):
        if url.endswith("/proMatches"):
            return [{"match_id": 222, "duration": 1800}]
        return {"duration": 1800, "players": [{"hero_id": 10, "lane_role": 2, "win": True}],
                "replay_url": "https://example.invalid/r.dem.bz2"}

    monkeypatch.setattr(mod, "get", fake_get)
    monkeypatch.setattr(mod.time, "sleep", lambda _s: None)
    out = tmp_path / "runs" / "dota" / "replays" / "study_candidates.json"
    monkeypatch.setattr(mod, "OUT", out)
    assert mod.main() is None
    rows = json.loads(out.read_text(encoding="utf-8"))
    assert [r["match_id"] for r in rows] == [222]
