"""The pure parts of scripts/linux/deaths_from_take.py (no ffmpeg, no files)."""
import importlib.util
from pathlib import Path

import numpy as np

_p = Path(__file__).resolve().parents[1] / "scripts" / "linux" / "deaths_from_take.py"
_spec = importlib.util.spec_from_file_location("deaths_from_take", _p)
dft = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(dft)


def test_clock_round_trip():
    assert dft.parse_clock("4:15") == 255
    assert dft.parse_clock("-0:30") == -30
    assert dft.fmt_clock(255) == "4:15"
    assert dft.fmt_clock(-30) == "-0:30"


def test_grey_patch_has_no_chroma_and_colour_has():
    grey = np.full((10, 10, 3), 90, dtype=np.uint8)
    blue = np.zeros((10, 10, 3), dtype=np.uint8)
    blue[..., 2] = 200
    blue[..., 1] = 120
    assert dft.chroma_of(grey) == 0.0
    assert dft.chroma_of(blue) > 0.5


def test_death_is_a_grey_stretch_of_three_seconds():
    fps = 2.0
    dead = [False] * 20 + [True] * 16 + [False] * 10 + [True] * 3 + [False] * 5
    assert dft.death_stretches(dead, fps) == [(20, 35)]  # the 1.5 s blip is not a death


def test_one_living_sample_inside_a_death_is_bridged():
    dead = [False] * 4 + [True] * 5 + [False] + [True] * 5 + [False] * 4
    assert dft.death_stretches(dead, 2.0) == [(4, 14)]


def test_pick_slot_needs_a_clear_winner_among_living_portraits():
    n = 12
    chroma = np.full((n, 10), 0.3, dtype=np.float32)
    scores = np.full((n, 10), 0.1, dtype=np.float32)
    scores[:, 6] = 0.9
    idx, med, reason = dft.pick_slot(scores, chroma, 0.06)
    assert idx == 6 and reason == "ok"
    scores[:, 2] = 0.85  # two look-alikes: refuse to guess
    idx, _, reason = dft.pick_slot(scores, chroma, 0.06)
    assert idx is None and "alike" in reason
    scores[:, 2] = 0.1
    chroma[:, 6] = 0.0  # grey all the time: its scores do not count
    idx, _, _ = dft.pick_slot(scores, chroma, 0.06)
    assert idx is None


def test_sheets_are_named_per_death():
    assert dft.sheet_path("figs/clip_frames_8536.jpg", 2) == "figs/clip_frames_8536_2.jpg"
