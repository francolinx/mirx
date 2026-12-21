"""One-picture Subway Surfers lane adviser through Nexus Auto.

Reads one saved frame, shrinks it to 360 px wide, and makes exactly one Claude Code
call pinned to ``auto`` with the PNG embedded as an image block and tools disabled.
The answer is strict JSON. The served model is read back from Nexus usage; latency is
measured before that lookup.

Run: .venv/bin/python scripts/mac/lane_adviser.py <saved-frame.png>
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import math
from pathlib import Path
import shutil
import subprocess
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
DERIVED = ROOT / "runs" / "adviser_frames"
BLOCKERS = ("train", "low barrier", "high barrier", "none")
SCHEMA = {
    "type": "object",
    "properties": {
        "my_lane": {"type": "integer", "enum": [0, 1, 2]},
        "blocked_in_my_lane": {"type": "boolean"},
        "seconds_to_blocker": {"type": ["number", "null"]},
        "blocker": {"type": "string", "enum": list(BLOCKERS)},
        "free_left": {"type": "boolean"},
        "free_right": {"type": "boolean"},
        "best_lane": {"type": "integer", "enum": [0, 1, 2]},
    },
    "required": [
        "my_lane", "blocked_in_my_lane", "seconds_to_blocker", "blocker",
        "free_left", "free_right", "best_lane",
    ],
    "additionalProperties": False,
}


def validate_advice(value: dict) -> dict:
    if set(value) != set(SCHEMA["required"]):
        raise ValueError(f"advice fields must be exactly {SCHEMA['required']}")
    if type(value["my_lane"]) is not int or value["my_lane"] not in (0, 1, 2):
        raise ValueError("my_lane must be 0, 1 or 2")
    if type(value["best_lane"]) is not int or value["best_lane"] not in (0, 1, 2):
        raise ValueError("best_lane must be 0, 1 or 2")
    for key in ("blocked_in_my_lane", "free_left", "free_right"):
        if type(value[key]) is not bool:
            raise ValueError(f"{key} must be boolean")
    if value["blocker"] not in BLOCKERS:
        raise ValueError("unknown blocker")
    seconds = value["seconds_to_blocker"]
    if seconds is not None and (type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0):
        raise ValueError("seconds_to_blocker must be a finite non-negative number or null")
    if value["blocked_in_my_lane"] and value["blocker"] == "none":
        raise ValueError("blocked lane cannot have blocker none")
    if not value["blocked_in_my_lane"] and value["blocker"] != "none":
        raise ValueError("unblocked lane must have blocker none")
    return value


def shrink_frame(frame_path: Path, output_dir: Path = DERIVED, key: str = "frame") -> Path:
    from PIL import Image

    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{key}.png"
    with Image.open(frame_path) as source:
        image = source.convert("RGB")
        height = round(image.height * 360 / image.width)
        image.resize((360, height), Image.Resampling.LANCZOS).save(output, "PNG")
    return output


def served_usage(session_id: str) -> dict:
    nexus = shutil.which("nexus") or str(Path.home() / ".local" / "bin" / "nexus")
    proc = subprocess.run(
        [nexus, "claude", "usage", "--session", session_id, "--json", "--plain"],
        text=True, capture_output=True, timeout=45, check=False,
    )
    if proc.returncode:
        return {"models": [], "requests": 0}
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"models": [], "requests": 0}
    rows = [row for row in report.get("rows", []) if row.get("fireworks") and row.get("model")]
    return {"models": sorted({row["model"] for row in rows}), "requests": len(rows)}


def advise(frame_path: str | Path, *, key: str | None = None, attempt: int = 1,
           output_dir: Path = DERIVED) -> dict:
    source = Path(frame_path).resolve()
    key = key or source.stem
    image = shrink_frame(source, output_dir, key)
    session_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"mirx/mac-b/lane-adviser/{key}/{attempt}"))
    prompt = (
        "This is one saved Subway Surfers game frame. Lanes are numbered 0=left, 1=center, "
        "2=right from the runner's perspective. Estimate the runner's current lane, whether a "
        "blocker is ahead in that lane, its kind and seconds to contact (null if none or not "
        "estimable), whether the immediately adjacent left/right lanes are free to enter and "
        "continue into, and the best lane to avoid the blocker. free_left/free_right are false "
        "for an off-track edge. If no lane is blocked, best_lane is the current lane. Reply with "
        'only compact JSON {"my_lane":0|1|2,"blocked_in_my_lane":true|false,'
        '"seconds_to_blocker":number|null,"blocker":"train"|"low barrier"|"high barrier"|"none",'
        '"free_left":true|false,"free_right":true|false,"best_lane":0|1|2}. '
        "Do not use tools, capture the screen, or send keys or clicks."
    )
    message = {
        "type": "user",
        "message": {"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image", "source": {
                "type": "base64", "media_type": "image/png",
                "data": base64.b64encode(image.read_bytes()).decode("ascii"),
            }},
        ]},
    }
    command = [
        "claude", "-p", "--model", "auto", "--safe-mode", "--tools", "",
        "--permission-mode", "dontAsk", "--permission-prompts", "none", "--effort", "low",
        "--session-id", session_id, "--input-format", "stream-json", "--output-format", "stream-json",
        "--verbose",
    ]
    started = time.perf_counter()
    proc = subprocess.run(command, cwd=ROOT, text=True, input=json.dumps(message) + "\n",
                          capture_output=True, timeout=240, check=False)
    latency_ms = round((time.perf_counter() - started) * 1000)
    payload = None
    for line in reversed(proc.stdout.splitlines()):
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict) and "result" in candidate:
            payload = candidate
            break
    if payload is None:
        detail = (proc.stderr.strip() or proc.stdout.strip())[-500:]
        raise RuntimeError(f"Claude returned no result JSON (exit {proc.returncode}): {detail}")
    if payload.get("is_error"):
        raise RuntimeError(str(payload.get("result") or "Claude call failed")[:300])
    advice = validate_advice(json.loads(payload["result"]))
    usage = served_usage(session_id)
    return {
        **advice,
        "key": key,
        "source_frame": source.name,
        "image_width": 360,
        "requested_model": "auto",
        "served_models": usage["models"] or ["not exposed by Nexus usage"],
        "model_requests": usage["requests"],
        "latency_ms": latency_ms,
        "api_ms": payload.get("duration_api_ms"),
        "session_id": session_id,
        "called_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("frame", type=Path)
    parser.add_argument("--key", default=None)
    args = parser.parse_args()
    print(json.dumps(advise(args.frame, key=args.key), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
