"""S-88 (first terminal): scripts/linux/ output folders are created before writing."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SL = ROOT / "scripts" / "linux"


def test_hands_calibration_writers_create_runs_dota_first():
    for name in ("dota_hands_calibrate.py", "dota_minimap_calibrate.py", "dota_screen_calibrate.py"):
        src = (SL / name).read_text(encoding="utf-8")
        assert src.index("OUT.parent.mkdir(parents=True, exist_ok=True)") < src.index("OUT.write_text("), name


def test_patterns_and_deaths_demo_create_output_folders_first():
    src = (SL / "dota_patterns.py").read_text(encoding="utf-8")
    assert src.index("OUT.mkdir(parents=True, exist_ok=True)") < src.index('(OUT / "death_patterns.html").write_text')
    src = (SL / "dota_deaths_demo.py").read_text(encoding="utf-8")
    assert src.index('(match_dir / "deaths").mkdir(parents=True, exist_ok=True)') < src.index('(match_dir / "deaths" / "reviews.json").write_text')


def _load_script(name):
    import importlib.util, sys
    p = SL / name
    spec = importlib.util.spec_from_file_location("spark_audit_" + name[:-3], p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_death_review_missing_dump_says_how_to_make_one(capsys, monkeypatch):
    mod = _load_script("death_review.py")
    monkeypatch.setattr("sys.argv", ["death_review.py", "0000000000"])
    assert mod.main() == 1
    out = capsys.readouterr().out
    assert "no replay dump" in out and "parse the replay first" in out


def test_screen_calibrate_feed_error_names_url_and_env(monkeypatch):
    mod = _load_script("dota_screen_calibrate.py")
    def boom(*a, **k):
        raise OSError("Connection refused")
    monkeypatch.setattr(mod.urllib.request, "urlopen", boom)
    try:
        mod.feed()
    except SystemExit as e:
        msg = str(e)
    else:
        raise AssertionError("expected SystemExit")
    assert "MIRX_COACH_URL" in msg and "/status" in msg


def test_live_replay_doc_has_no_windows_path():
    src = (SL / "dota_live_replay.py").read_text(encoding="utf-8")
    assert "Scripts\\python.exe" not in src


def test_hands_calibration_affine_schema_matches_live_reader():
    mod = _load_script("dota_screen_calibrate.py")
    aff = mod.fit_affine([((dx, dy), (800 + 0.5 * dx, 380 - 0.5 * dy)) for dx, dy in ((0, 0), (100, 0), (0, 100), (100, 100))])
    assert abs(aff[0] - 0.5) < 1e-6 and abs(aff[4] + 0.5) < 1e-6 and abs(aff[2] - 800) < 1e-6 and abs(aff[5] - 380) < 1e-6
