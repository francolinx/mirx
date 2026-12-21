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
