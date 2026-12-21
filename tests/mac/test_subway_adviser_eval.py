from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest


SPEC = importlib.util.spec_from_file_location(
    "subway_adviser_eval",
    Path(__file__).resolve().parents[2] / "scripts" / "mac" / "subway_adviser_eval.py",
)
EVAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EVAL)


def test_train_ahead_runs_follow_document_order(tmp_path, monkeypatch):
    labels = tmp_path / "DEATH_LABELS.md"
    labels.write_text(
        "- `aaaaaaaaaa` — now; **train ahead**; last side move: **no side move**\n"
        "- `bbbbbbbbbb` — earlier; **low barrier**; last side move: **no side move**\n"
        "- `cccccccccc` — earlier; **train ahead**; last side move: **needed**\n"
    )
    monkeypatch.setattr(EVAL, "LABELS", labels)
    assert EVAL.train_ahead_runs() == ["aaaaaaaaaa", "cccccccccc"]


def test_exact_pixel_alignment_selects_three_targets(tmp_path, monkeypatch):
    from PIL import Image

    run_id = "dddddddddd"
    (tmp_path / "deaths").mkdir()
    last = []
    for index in range(30):
        path = tmp_path / f"{run_id}_last2s_{index:02d}.png"
        Image.new("RGB", (20, 20), (index, 0, 0)).save(path)
        last.append(path)
    times = []
    for index in range(11):
        path = tmp_path / "deaths" / f"{run_id}_death_{index:02d}.png"
        # Death 1..10 exactly match last2s 0..9; death 0 is the earlier -2 s frame.
        source = last[index - 1] if index else None
        if source:
            path.write_bytes(source.read_bytes())
        else:
            Image.new("RGB", (20, 20), (0, 1, 0)).save(path)
        times.append([index, -2000 + index * 100])
    (tmp_path / "deaths" / f"{run_id}_times.json").write_text(json.dumps(times))
    monkeypatch.setattr(EVAL, "SOURCE", tmp_path)

    samples = EVAL.sample_run(run_id)

    assert [x["actual_ms"] for x in samples] == [-2000, -1500, -1000]
    assert all(x["timing_error_ms"] == 0 for x in samples)
    assert samples[0]["timing_method"] == "death timestamps"
    assert samples[1]["timing_method"] in ("death timestamps", "exact pixel alignment")


def test_middle_samples_top_six_five_positions(tmp_path, monkeypatch):
    from PIL import Image

    for run in range(8):
        run_id = f"{run:010x}"
        folder = tmp_path / "full" / run_id
        folder.mkdir(parents=True)
        (folder / "meta.json").write_text(json.dumps({"alive_s": 100 - run, "score": run}))
        for index in range(10):
            Image.new("RGB", (10, 10), (run, index, 0)).save(folder / f"{index:04d}.jpg")

    monkeypatch.setattr(EVAL, "SOURCE", tmp_path)
    samples = EVAL.middle_samples()

    assert len(samples) == 30
    assert [x["run_id"] for x in samples[::5]] == [f"{run:010x}" for run in range(6)]
    assert [x["position"] for x in samples[:5]] == [0.40, 0.45, 0.50, 0.55, 0.60]


def test_report_has_required_top_metrics(tmp_path, monkeypatch):
    labels = tmp_path / "labels.md"
    labels.write_text("- `aaaaaaaaaa` — now; **train ahead**;\n")
    monkeypatch.setattr(EVAL, "LABELS", labels)
    samples = []
    for target in EVAL.TARGETS:
        samples.append({
            **EVAL.LA.validate_advice({
                "my_lane": 1, "blocked_in_my_lane": True, "seconds_to_blocker": 1.0,
                "blocker": "train", "free_left": True, "free_right": False, "best_lane": 0,
            }),
            "target_ms": target, "actual_ms": target, "served_models": ["served"],
            "latency_ms": 1000, "api_ms": 800, "seconds_to_blocker": 1.0,
        })
    run = {"run_id": "aaaaaaaaaa", "samples": samples, "judge": {"judgments": {
        str(target): {"avoided": True, "reason": "clear"} for target in EVAL.TARGETS
    }}}
    text = EVAL.render({"aaaaaaaaaa": run}, {})
    assert "| Adviser calls | 3 (3 train-ahead + 0 middle) |" in text
    assert "| Median end-to-end latency | 1000 ms |" in text
    assert "| Right advice at 1.5 s | 1/1 (100.0%); judged 1 |" in text
    assert "Free-run trace disagreements" in text
    assert "Thresholds are not met" in text
