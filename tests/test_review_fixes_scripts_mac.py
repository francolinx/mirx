"""Offline tests for the clear bugs fixed in scripts/mac after the code review.

No phone, no screen, no macOS: only pure helpers, module loading and fake backends.
"""

from __future__ import annotations

import ast
import importlib.util
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MAC = ROOT / "scripts" / "mac"


def _load(name: str):
    """Load a scripts/mac module by file path (its top-level imports are stdlib/mirx only)."""
    spec = importlib.util.spec_from_file_location(f"mac_script_{name}", MAC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _src(name: str) -> str:
    return (MAC / f"{name}.py").read_text(encoding="utf-8")


# 1. phone_subway_play.py: dec_state is persistent per run (bar readings and shift survive frames)

def test_decide_keeps_bar_readings_and_shift_when_the_state_dict_persists(monkeypatch):
    if str(MAC) not in sys.path:
        sys.path.insert(0, str(MAC))
    import subway_decision as SD
    import subway_reader as SR

    monkeypatch.setattr(SR, "TRACK_SHIFT", 0.0)
    # no picture in this test: the rail anchor, the early look-ahead and the covered-band check are
    # picture code and are covered by the Mac's own frame tests; keep decide() on the runner shift
    monkeypatch.setattr(SD.SS, "set_shift_gated", lambda im, lane: None)
    monkeypatch.setattr(SD.SS, "own_block", lambda im, lane, row, W=425.0: None)
    monkeypatch.setattr(SD.SS, "barrier_kind", lambda im, lane, top, bottom, W=425.0: ("high", 1.2, None))
    monkeypatch.setattr(SR, "ground_fraction", lambda im, lane, y0, y1, W=425.0: 1.0)
    bottom = {"v": 350}
    monkeypatch.setattr(SD.SR, "read_lanes", lambda im, W=425.0, runner=None: {
        0: [], 2: [],
        1: [{"kind": "high", "top": 300, "bottom": bottom["v"], "y": bottom["v"], "lane": 1, "why": "t"}],
    })
    state = {"lane": 1, "run_start_t": 0.0, "runner": (210.0, 700.0, 20.0), "hist": {}}
    results = []
    for t, b in ((2.1, 350), (2.2, 360), (2.3, 370), (2.4, 450)):
        bottom["v"] = b
        state["runner"] = (210.0, 700.0, 20.0)
        results.append(SD.decide(None, t, state))
    assert [a for a, _ in results] == ["none", "none", "none", "down"]
    # the majority vote only works because the readings accumulated across frames
    assert state["bar"]["readings"] == ["high", "high", "high", "high"]
    assert "4H/0L readings" in results[-1][1]
    # shift is stored in the same persistent state and smoothed across calls
    first = state["shift"]
    assert first is not None
    state["runner"] = (230.0, 700.0, 20.0)
    SD.decide(None, 2.5, state)
    shift_now = (230.0 - 0.48 * 425.0) / (700.0 - SR.TRACK_Y0)
    assert abs(state["shift"] - (0.6 * first + 0.4 * shift_now)) < 1e-9


def test_play_loop_builds_dec_state_once_before_the_loop():
    src = _src("phone_subway_play")
    assert src.count("dec_state: dict = {") == 1
    assert src.count("dec_state = {") == 0
    loop_at = src.index("while time.time() - t_start < max_seconds:")
    assert src.index("dec_state: dict = {") < loop_at
    assert 'dec_state = {"lane": lane' not in src
    assert 'dec_state["lane"] = lane' in src
    assert 'dec_state["runner"] = pos' in src
    # the side-key lock bookkeeping lives in one side_state dict per run, built before the loop too
    assert src.count("side_state: dict = {") == 1
    assert src.index("side_state: dict = {") < loop_at


# 2. subway_best_video.py: events put on the frame clock

def test_event_time_ms_aligns_events_to_the_frame_clock():
    mod = _load("subway_best_video")
    # full footage: frames are ms since the run start; the result maps to the last frame
    assert mod.event_time_ms(17500, 18000, 18000) == 17500
    assert mod.event_time_ms(18000, 18000, 18000) == 18000
    # an act 500 ms before the result lands 500 ms before the last frame, inside the 1200 ms window
    last = mod.event_time_ms(17500, 18000, 18000)
    assert abs(18000 - last) <= 1200
    # death window: frames are ms relative to the Continue? read; the result lands ~300 ms later
    assert mod.event_time_ms(9900, 10000, 300.0) == 200.0


# 3. phone_subway_swipes.py: release_mouse runs with the window size read inside the helper

def test_release_mouse_center_uses_window_size_and_never_raises():
    mod = _load("phone_subway_swipes")
    calls = []

    class FakeBackend:
        def release_mouse(self, pid, x, y, *, frame=None, owned=True):
            calls.append((pid, x, y, frame, owned))

    w = {"id": 1, "pid": 7, "x": 10.0, "y": 20.0, "w": 200.0, "h": 400.0}
    mod.release_mouse_center(FakeBackend(), 7, w)
    assert calls == [(7, 110.0, 220.0, (10.0, 20.0, 200.0, 400.0), True)]
    mod.release_mouse_center(object(), 7, w)          # no release_mouse: silently skipped
    assert "release_mouse_center(backend, pid, w)" in _src("phone_subway_swipes")


# 4. phone_subway_swipe_exp.py: median_send_ms is the real median, not a constant 0.0

def test_median_or_none_and_no_hardcoded_zero():
    mod = _load("phone_subway_swipe_exp")
    assert mod.median_or_none([]) is None
    assert mod.median_or_none([10.0]) == 10.0
    assert mod.median_or_none([10.0, 30.0]) == 30.0
    assert mod.median_or_none([9.0, 1.0, 5.0]) == 5.0
    assert "sorted([0])" not in _src("phone_subway_swipe_exp")
    assert '"median_send_ms": median_or_none(sends)' in _src("phone_subway_swipe_exp")


# 5. phone_subway_right_probe.py: the summary line never calls min/max on an empty list

def test_swipe_line_handles_no_blob():
    mod = _load("phone_subway_right_probe")
    empty = mod.swipe_line(0, 100.0, [])
    assert "no runner blob" in empty and "#1" in empty
    line = mod.swipe_line(2, 100.0, [10.0, 50.0, 30.0])
    assert "x range 10..50" in line and "moved 40 px" in line and "#3" in line


# 6. live_desktop_mac.py: start_live() returning None is reported, not dereferenced

def test_require_live_handles_none():
    mod = _load("live_desktop_mac")
    result: dict = {}
    assert mod.require_live(None, result) is False
    assert result["live_started"] is False and "live_error" in result
    result = {}
    assert mod.require_live(object(), result) is True
    assert result["live_started"] is True and "live_error" not in result
    src = _src("live_desktop_mac")
    assert "if not require_live(live, result):" in src
    assert "return 1" in src[src.index("if not require_live(live, result):"):][:200]


# 7. phone_subway_keys.py: lanes_w is always defined before clean_stretch reads it

def test_clean_stretch_and_lanes_w_initialised():
    mod = _load("phone_subway_keys")
    assert mod.clean_stretch(0, None) is False
    assert mod.clean_stretch(400, None) is False
    assert mod.clean_stretch(500, {0: [], 1: [], 2: []}) is True
    assert mod.clean_stretch(500, {0: [], 1: [{"kind": "blocked"}], 2: []}) is False
    assert mod.clean_stretch(399, {0: [], 1: [], 2: []}) is False
    src = _src("phone_subway_keys")
    assert "lanes_w = None" in src
    assert "if clean_stretch(fr, lanes_w):" in src


# every script under scripts/mac parses as Python 3.11

def test_every_scripts_mac_file_parses_as_python_311():
    files = sorted(MAC.glob("*.py"))
    assert len(files) >= 30
    for path in files:
        ast.parse(path.read_text(encoding="utf-8"), filename=str(path), feature_version=(3, 11))
