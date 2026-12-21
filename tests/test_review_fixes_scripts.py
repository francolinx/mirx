"""Regression tests for clear bugs fixed in top-level scripts/ (code review H22, step 8)."""
from __future__ import annotations

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_script(name: str):
    path = ROOT / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"script_{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_every_script_parses_as_python_311():
    """scripts/parallel_long.py used a PEP 701 nested-quote f-string (3.12+ only); the project supports 3.11."""
    files = sorted((ROOT / "scripts").glob("*.py"))
    files += sorted((ROOT / "scripts" / "linux").glob("*.py"))
    files += sorted((ROOT / "scripts" / "mac").glob("*.py"))
    assert files, "no scripts found"
    bad = []
    for p in files:
        try:
            ast.parse(p.read_text(encoding="utf-8-sig"), filename=str(p), feature_version=(3, 11))
        except SyntaxError as exc:
            bad.append(f"{p.relative_to(ROOT)}: {exc}")
    assert not bad, "not valid Python 3.11:\n" + "\n".join(bad)


def test_parallel_long_desk_intent_builds():
    mod = load_script("parallel_long")
    text = mod.desk({"tag": "p", "sums": [(1, "+", 2)]})
    assert "Mirx long task p" in text and "long_p.txt" in text


def test_make_public_copy_find_text_containing(tmp_path):
    mod = load_script("make_public_copy")
    (tmp_path / "a.txt").write_text("hello <account id removed> world", encoding="utf-8")
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "b.md").write_text("nothing here", encoding="utf-8")
    (tmp_path / "sub" / "c.bin").write_bytes(b"\xff\xfe<account id removed>")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "d.txt").write_text("<account id removed>", encoding="utf-8")
    hits = mod.find_text_containing(tmp_path, "<account id removed>")
    assert hits == ["a.txt", "sub/c.bin"]
    assert mod.find_text_containing(tmp_path, "absent-value") == []


def test_fetch_vendor_timeout_is_reported_not_raised(tmp_path, monkeypatch, capsys):
    mod = load_script("fetch_vendor")
    monkeypatch.setattr(mod, "__file__", str(tmp_path / "scripts" / "fetch_vendor.py"))
    calls = {"n": 0}

    def fake_run(cmd, **kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise subprocess.TimeoutExpired(cmd, 600)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    monkeypatch.setattr(mod, "PRIMARY", {"slow": "https://example.invalid/slow", "fast": "https://example.invalid/fast"})
    monkeypatch.setattr(sys, "argv", ["fetch_vendor.py"])
    mod.main()
    out = capsys.readouterr().out
    assert "FAILED slow: timed out" in out
    assert "cloned or present: 1; failed: 1 ['slow']" in out
    assert calls["n"] == 2


def test_paint_timelapse_build_film_empty_raises_value_error(tmp_path):
    mod = load_script("paint_timelapse")
    with pytest.raises(ValueError, match="no frames"):
        mod.build_film([], tmp_path / "film.webp", 8.0, 1.0, 0, "m")


def test_story_measure_cost_of_missing_price_is_none():
    try:
        mod = load_script("story_measure")
    except Exception as exc:  # noqa: BLE001 - Windows-only imports at module load
        pytest.skip(f"story_measure not importable here: {exc}")
    assert mod.cost_of([{"cost_usd": 0.001}, {"cost_usd": 0.002}]) == 0.003
    assert mod.cost_of([{"cost_usd": 0.001}, {}]) is None
    assert mod.cost_of([{"cost_usd": None}]) is None
    assert mod.cost_of([]) is None
