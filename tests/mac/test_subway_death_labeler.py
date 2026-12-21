from __future__ import annotations

import datetime as dt
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import sys
import threading
import time


SPEC = importlib.util.spec_from_file_location(
    "subway_death_labeler",
    Path(__file__).resolve().parents[2] / "scripts" / "mac" / "subway_death_labeler.py",
)
LABELER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(LABELER)


def make_run(source: Path, run_id: str, count: int, finished: float) -> None:
    (source / "deaths").mkdir(exist_ok=True)
    for index in range(count):
        (source / f"{run_id}_last2s_{index:02d}.png").write_bytes(b"saved frame placeholder")
    marker = source / "deaths" / f"{run_id}_times.json"
    marker.write_text("[]", encoding="utf-8")
    os.utime(marker, (finished, finished))


def test_finished_runs_last_twelve_newest_first(tmp_path):
    old = time.time() - 100
    make_run(tmp_path, "aaaaaaaaaa", 14, old)
    make_run(tmp_path, "bbbbbbbbbb", 12, old + 10)
    make_run(tmp_path, "cccccccccc", 11, old + 20)
    make_run(tmp_path, "eeeeeeeeee", 12, old + 30)
    (tmp_path / "deaths" / "eeeeeeeeee_times.json").unlink()

    runs = LABELER.finished_runs(tmp_path)

    assert [run[0] for run in runs] == ["bbbbbbbbbb", "aaaaaaaaaa"]
    assert [p.name for p in runs[1][2]] == [
        f"aaaaaaaaaa_last2s_{index:02d}.png" for index in range(2, 14)
    ]


def test_finished_runs_falls_back_to_last_twelve_death_frames(tmp_path):
    old = time.time() - 100
    make_run(tmp_path, "dddddddddd", 2, old)
    for index in range(14):
        (tmp_path / "deaths" / f"dddddddddd_death_{index:02d}.png").write_bytes(b"saved frame")

    runs = LABELER.finished_runs(tmp_path)

    assert len(runs) == 1
    assert [p.name for p in runs[0][2]] == [
        f"dddddddddd_death_{index:02d}.png" for index in range(2, 14)
    ]


def test_render_has_thirty_run_tables_and_one_line_per_run(tmp_path, monkeypatch):
    monkeypatch.setattr(LABELER, "OUT", tmp_path / "DEATH_LABELS.md")
    results = {}
    for index in range(30):
        run_id = f"{index:010x}"
        results[run_id] = {
            "run_id": run_id,
            "finished_at": 1_700_000_000 + index,
            "cause": "low barrier" if index % 2 else "train ahead",
            "last_side_move": "needed" if index % 3 else "unneeded",
            "reason": "evidence",
            "served_models": ["served-model"],
        }
    LABELER.write_markdown(results)
    text = LABELER.OUT.read_text(encoding="utf-8")
    assert "### Causes" in text
    assert "### Last side move: needed against unneeded" in text
    assert text.count("- `") == 30
    lines = [line for line in text.splitlines() if line.startswith("- `")]
    assert lines[0].startswith("- `000000001d`")
    assert "needed" in text and "unneeded" in text


def test_checkpoint_round_trip(tmp_path, monkeypatch):
    monkeypatch.setattr(LABELER, "CHECKPOINTS", tmp_path)
    item = {
        "run_id": "abcdefghij",
        "finished_at": 1_700_000_000,
        "cause": "high barrier",
        "last_side_move": "no side move",
        "reason": "runner under a high barrier",
        "served_models": ["served-model"],
    }
    LABELER.write_result(item)
    assert LABELER.load_results() == {"abcdefghij": item}
    assert not list(tmp_path.glob("*.png"))


def test_label_one_uses_auto_read_only_and_nexus_served_model(monkeypatch):
    calls = []

    def fake_run(command, **kwargs):
        calls.append(command)
        if command[0] == "claude":
            answer = {"cause": "train ahead", "last_side_move": "needed", "reason": "clear evidence"}
            return SimpleNamespace(stdout=json.dumps({"is_error": False, "result": json.dumps(answer)}))
        assert command[0] == "nexus"
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"rows": [{"model": "actual-served-model", "fireworks": True}]}),
        )

    monkeypatch.setattr(LABELER.subprocess, "run", fake_run)
    monkeypatch.setattr(LABELER.shutil, "which", lambda name: "nexus")
    frames = [Path(f"/frames/run_last2s_{index:02d}.png") for index in range(12)]
    item = LABELER.label_one("run", 1_700_000_000.0, frames)

    claude = calls[0]
    assert claude[claude.index("--model") + 1] == "auto"
    assert claude[claude.index("--tools") + 1] == "Read"
    assert item["served_models"] == ["actual-served-model"]
    assert item["requested_model"] == "auto"
    assert item["frames"] == [path.name for path in frames]


def test_main_caps_queued_work_at_worker_count(tmp_path, monkeypatch):
    monkeypatch.setattr(LABELER, "OUT", tmp_path / "DEATH_LABELS.md")
    monkeypatch.setattr(LABELER, "CHECKPOINTS", tmp_path / "checkpoints")
    runs = [(f"{index:010x}", time.time() - index, []) for index in range(10)]
    submitted = []
    discovery_counts = []
    release = threading.Event()

    def discover():
        discovery_counts.append(len(submitted))
        return runs

    real_pool = LABELER.concurrent.futures.ThreadPoolExecutor

    class RecordingPool(real_pool):
        def submit(self, *args, **kwargs):
            submitted.append(args[1])
            return super().submit(*args, **kwargs)

    def fake_label(run_id, finished_at, frames, attempt=1):
        release.wait(2)
        return {
            "run_id": run_id,
            "finished_at": finished_at,
            "cause": "train ahead",
            "last_side_move": "no side move",
            "reason": "test",
            "served_models": ["served-model"],
            "requested_model": "auto",
            "frames": [],
        }

    monkeypatch.setattr(LABELER, "finished_runs", discover)
    monkeypatch.setattr(LABELER, "label_one", fake_label)
    monkeypatch.setattr(LABELER.concurrent.futures, "ThreadPoolExecutor", RecordingPool)
    class _FixedDT(dt.datetime):                 # fixed noon: never crosses midnight/hour on the wall clock
        @classmethod
        def now(cls, tz=None):
            return cls(2026, 12, 20, 12, 0, 0)

    monkeypatch.setattr(LABELER.dt, "datetime", _FixedDT)
    until = (_FixedDT.now() + dt.timedelta(hours=1)).strftime("%H:%M")
    monkeypatch.setattr(sys, "argv", ["labeler", "--once", "--workers", "2", "--until", until])
    timer = threading.Timer(0.2, release.set)
    timer.start()
    try:
        assert LABELER.main() == 0
    finally:
        release.set()
        timer.cancel()

    assert discovery_counts[0] == 0
    assert discovery_counts[1] == 2
    assert len(submitted) == 10
