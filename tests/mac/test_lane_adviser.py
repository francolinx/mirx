from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


SPEC = importlib.util.spec_from_file_location(
    "lane_adviser", Path(__file__).resolve().parents[2] / "scripts" / "mac" / "lane_adviser.py"
)
ADVISER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ADVISER)


def valid_advice():
    return {
        "my_lane": 1,
        "blocked_in_my_lane": True,
        "seconds_to_blocker": 1.5,
        "blocker": "train",
        "free_left": True,
        "free_right": False,
        "best_lane": 0,
    }


def test_validate_advice_strict_schema():
    assert ADVISER.validate_advice(valid_advice()) == valid_advice()
    for key, value in (("my_lane", True), ("best_lane", 3), ("free_left", 1), ("blocker", "wall")):
        item = valid_advice()
        item[key] = value
        with pytest.raises(ValueError):
            ADVISER.validate_advice(item)
    item = valid_advice()
    item["extra"] = True
    with pytest.raises(ValueError):
        ADVISER.validate_advice(item)
    item = valid_advice()
    item["blocked_in_my_lane"] = False
    with pytest.raises(ValueError):
        ADVISER.validate_advice(item)


def test_shrink_frame_is_360_wide(tmp_path):
    from PIL import Image

    source = tmp_path / "source.png"
    Image.new("RGB", (425, 936), (20, 30, 40)).save(source)
    output = ADVISER.shrink_frame(source, tmp_path / "derived", "sample")
    with Image.open(output) as image:
        assert image.size == (360, 793)


def test_one_auto_image_call_and_served_model(tmp_path, monkeypatch):
    from PIL import Image

    source = tmp_path / "source.png"
    Image.new("RGB", (425, 936), (20, 30, 40)).save(source)
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if command[0] == "claude":
            message = json.loads(kwargs["input"])
            content = message["message"]["content"]
            assert content[1]["type"] == "image"
            assert content[1]["source"]["media_type"] == "image/png"
            return SimpleNamespace(stdout=json.dumps({
                "is_error": False,
                "result": json.dumps(valid_advice()),
                "duration_api_ms": 1234,
            }))
        assert command[0] == "nexus"
        return SimpleNamespace(returncode=0, stdout=json.dumps({
            "rows": [{"model": "actual-served", "fireworks": True}]
        }))

    monkeypatch.setattr(ADVISER.subprocess, "run", fake_run)
    monkeypatch.setattr(ADVISER.shutil, "which", lambda name: "nexus")
    result = ADVISER.advise(source, key="sample", output_dir=tmp_path / "derived")

    claude_calls = [call for call, _kwargs in calls if call[0] == "claude"]
    assert len(claude_calls) == 1
    command = claude_calls[0]
    assert command[command.index("--model") + 1] == "auto"
    assert command[command.index("--tools") + 1] == ""
    assert command[command.index("--input-format") + 1] == "stream-json"
    assert result["served_models"] == ["actual-served"]
    assert result["model_requests"] == 1
    assert result["api_ms"] == 1234
    assert isinstance(result["latency_ms"], int)
    assert result["image_width"] == 360
