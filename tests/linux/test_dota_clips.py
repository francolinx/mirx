"""S-P9: offline tests for match_record.py and dota_clips.py (no display, no network, no game).

A tiny WebM is generated with GStreamer's videotestsrc; the clip cutter, caption writer, title
frame and reel join run on it. Skipped when GStreamer's VP8/WebM elements are not installed.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
sys.path.insert(0, str(ROOT / "src"))

import dota_clips as dc  # noqa: E402
import match_record as mr  # noqa: E402

needs_gst = pytest.mark.skipif(not dc._gst_available(), reason="GStreamer VP8/WebM elements not installed")


def _make_video(path: Path, seconds: float = 3.0, fps: int = 10) -> None:
    Gst, _, GLib = dc._gst()
    frames = int(seconds * fps)
    desc = (f'videotestsrc num-buffers={frames} ! videoconvert ! videoscale ! '
            f'video/x-raw,format=I420,width=1280,height=720,framerate={fps}/1 ! '
            f'vp8enc deadline=1 ! webmmux ! filesink location="{path}"')
    pipeline = Gst.parse_launch(desc)
    loop = GLib.MainLoop()
    bus = pipeline.get_bus()
    bus.add_signal_watch()
    err = {"msg": None}

    def on_msg(_bus, msg):
        if msg.type == Gst.MessageType.EOS:
            loop.quit()
        elif msg.type == Gst.MessageType.ERROR:
            err["msg"] = msg.parse_error()[0].message
            loop.quit()
        return True

    bus.connect("message", on_msg)
    pipeline.set_state(Gst.State.PLAYING)
    GLib.timeout_add_seconds(30, lambda: (loop.quit(), False)[1])
    loop.run()
    pipeline.set_state(Gst.State.NULL)
    assert err["msg"] is None, err["msg"]
    assert path.exists()


def test_parse_time_accepts_iso_and_epoch():
    a = dc.parse_time("2026-12-19T08:30:00-05:00")
    b = dc.parse_time("2026-12-19T13:30:00+00:00")
    assert abs(a - b) < 0.01
    assert dc.parse_time("100.5") == 100.5


def test_clock_to_wall_interpolates_and_extrapolates():
    samples = [(0.0, 1000.0), (10.0, 1010.0), (20.0, 1022.0)]
    assert dc.clock_to_wall(samples, 0) == 1000.0
    assert dc.clock_to_wall(samples, 15) == pytest.approx(1016.0)
    assert dc.clock_to_wall(samples, -5) == pytest.approx(995.0)
    assert dc.clock_to_wall(samples, 25) == pytest.approx(1028.0)
    with pytest.raises(ValueError):
        dc.clock_to_wall([], 5)


def test_captions_from_review_and_rejected_review():
    review = {"what_happened": "You died in lane.", "moment": "3:50",
              "other_choices": ["Back off.", "Buy a Tango.", "Ask for help."], "habit": "Watch your health."}
    cues = dc.caption_cues(10.0, 75.0, review, 70.0, "river")
    assert len(cues) == 4
    assert cues[0][0] == 10.0 and cues[-1][1] == 75.0
    assert "What happened" in cues[0][2] and "You died in lane." in cues[0][2]
    assert "3. Ask for help." in cues[2][2]
    assert "Habit" in cues[3][2]
    for (a, b, _), (c, _, _) in zip(cues, cues[1:]):
        assert b == pytest.approx(c)
        assert b > a
    rejected = dc.caption_cues(10.0, 75.0, None, 70.0, "river")
    assert len(rejected) == 1 and "no review this time" in rejected[0][2] and "1:10" in rejected[0][2]


def test_vtt_and_title_frame(tmp_path):
    vtt = tmp_path / "c.vtt"
    dc.write_vtt(vtt, [(0.0, 1.5, "line one\nline two"), (1.5, 3.0, "end")])
    text = vtt.read_text(encoding="utf-8")
    assert text.startswith("WEBVTT")
    assert "00:00:00.000 --> 00:00:01.500" in text
    assert "line two" in text
    png = tmp_path / "title.png"
    dc.title_png(png, "Death 2 of 4 - 8:30 - the last 60 seconds", "Mirx death review")
    assert png.exists() and png.stat().st_size > 1000
    from PIL import Image
    assert Image.open(png).size == (1280, 720)


def test_match_record_help_and_encoder_probe(tmp_path, monkeypatch):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "linux" / "match_record.py"), "--help"],
                       capture_output=True, text=True, timeout=30)
    assert r.returncode == 0 and "start" in r.stdout and "stop" in r.stdout
    assert mr._which_encoder() in ("ffmpeg", "gstreamer", None)
    monkeypatch.setattr(mr, "RUNS", tmp_path)
    match, d = mr._match_dir("unit-match")
    assert match == "unit-match" and d.name == "unit-match" and d.parent == tmp_path


@needs_gst
def test_build_clips_end_to_end_on_a_tiny_recording(tmp_path):
    match = tmp_path / "m1"
    (match / "deaths").mkdir(parents=True)
    _make_video(match / "screen.webm", seconds=3.0)
    t0 = 1797700000.0
    (match / "screen.json").write_text(json.dumps({"match": "m1", "file": "screen.webm",
                                                    "started_at_unix": t0, "started_at": "2026-12-19T00:00:00-05:00"}))
    (match / "samples.jsonl").write_text("\n".join(
        json.dumps({"game_clock_s": i, "wall_clock_s": t0 + i}) for i in range(10)) + "\n")
    (match / "deaths" / "1.json").write_text(json.dumps({
        "n": 1, "death_t": 2, "window": {"start_s": 0, "end_s": 2, "deaths": [2]},
        "zone": "river", "match_id": "sim-1"}))
    (match / "deaths" / "reviews.json").write_text(json.dumps({"windows": {"1": {
        "accepted": True, "served": "fake-auto", "ms": 10,
        "review": {"what_happened": "You died in the river.", "moment": "0:01",
                   "other_choices": ["Back off.", "Buy a Tango.", "Ask for help."],
                   "habit": "Watch your health."}}}}))
    manifest = dc.build_clips(match, title_seconds=1.0, log=lambda *a: None)
    assert len(manifest["clips"]) == 1
    c = manifest["clips"][0]
    assert c["clip"] == "death_1.webm"
    assert abs(c["clip_duration_s"] - 2.0) <= 0.35          # within a second
    assert abs(c["death_at_s"] - 2.0) <= 0.35               # death at the end of the 0..2 s window
    assert c["captions_burned"] is True
    assert (match / "death_1.vtt").exists() and (match / "title_1.png").exists()
    assert manifest["reel"] == "deaths_reel.webm"
    assert abs(manifest["reel_duration_s"] - 3.0) <= 0.5    # 1 s title + 2 s clip
    assert (match / "clips.json").exists()


@needs_gst
def test_build_clips_accepts_another_programs_recording(tmp_path):
    match = tmp_path / "m2"
    (match / "deaths").mkdir(parents=True)
    other = tmp_path / "obs.webm"
    _make_video(other, seconds=3.0)
    t0 = 1797700500.0
    (match / "samples.jsonl").write_text("\n".join(
        json.dumps({"game_clock_s": i, "wall_clock_s": t0 + i}) for i in range(10)) + "\n")
    (match / "deaths" / "1.json").write_text(json.dumps({
        "n": 1, "death_t": 1.4, "window": {"start_s": 0, "end_s": 1.5, "deaths": [1.4]},
        "zone": "own side of mid", "match_id": "live-x"}))
    manifest = dc.build_clips(match, video=str(other), started_at=str(t0 + 1.0),
                              burn=False, title_seconds=0.5, log=lambda *a: None)
    c = manifest["clips"][0]
    assert c["video_start_s"] == 0.0
    # recording started 1 s after game clock 0: the 0..1.5 s window is video 0..0.5 s
    assert abs(c["clip_duration_s"] - 0.5) <= 0.35
    assert abs(c["death_at_s"] - 0.5) <= 0.35
    assert c["captions_burned"] is False
    assert (match / "death_1.vtt").exists()
    assert c["title"].startswith("Death 1 of 1 - 0:01")


def test_replay_tick_arithmetic():
    # S-P10 preparation only: demo_gototick <tick>; Dota 2 replays tick 30 times a second.
    assert dc.tick_for_second(0) == 0
    assert dc.tick_for_second(60) == 1800
    assert dc.tick_for_second(250) == 7500          # death at 4:10
    assert dc.replay_tick_before_death(250) == 5700  # 3:10, the minute before
    assert dc.replay_tick_before_death(250, lead_s=30) == 6600
    assert dc.replay_tick_before_death(0) == 0
    assert dc.replay_tick_before_death(30) == 0
    assert dc.tick_for_second(10, tick_rate=64) == 640


def test_find_match_data_when_recorder_started_before_the_first_post(tmp_path):
    rec = tmp_path / "desktop-20261219-090000"
    rec.mkdir()
    (rec / "screen.json").write_text(json.dumps({"started_at_unix": 1001.0}), encoding="utf-8")
    live = tmp_path / "live-2026-12-19-090002"
    (live / "deaths").mkdir(parents=True)
    (live / "samples.jsonl").write_text(
        json.dumps({"game_clock_s": 0, "wall_clock_s": 1002.0}) + "\n", encoding="utf-8")
    far = tmp_path / "other-match"
    (far / "deaths").mkdir(parents=True)
    (far / "samples.jsonl").write_text(
        json.dumps({"game_clock_s": 0, "wall_clock_s": 5000.0}) + "\n", encoding="utf-8")
    assert dc.find_match_data(rec, 1001.0, 60.0) == live
    assert dc.find_match_data(rec, 3000.0, 60.0) is None
