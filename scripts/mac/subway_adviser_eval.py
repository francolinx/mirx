"""Evaluate the one-frame Nexus lane adviser on saved Subway Surfers runs.

Train-ahead runs come newest-first from DEATH_LABELS.md. Exact pixel matches align the
last2s sequence to the death-frame timestamps; one run without death frames uses a
marked two-second-window estimate. Later-frame judgments are separate Auto calls made
only after the three adviser answers have been saved.

Run: .venv/bin/python scripts/mac/subway_adviser_eval.py --workers 6 --until 23:30
"""

from __future__ import annotations

import argparse
import base64
import concurrent.futures
import datetime as dt
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "mac"))
import lane_adviser as LA  # noqa: E402
import subway_reader as SR  # noqa: E402

SOURCE = Path("/Users/x2yx/mirx/runs/subway")
LABELS = ROOT / "docs" / "fleet" / "status" / "mac" / "DEATH_LABELS.md"
OUT = ROOT / "docs" / "fleet" / "status" / "mac" / "ADVISER.md"
CHECKPOINTS = ROOT / "runs" / "adviser_eval"
ADVICE = CHECKPOINTS / "advice"
RUNS = CHECKPOINTS / "runs"
DERIVED = ROOT / "runs" / "adviser_frames"
TARGETS = (-2000, -1500, -1000)
LAST_RE = re.compile(r"([0-9a-f]+)_last2s_(\d+)\.png$")
DEATH_RE = re.compile(r"([0-9a-f]+)_death_(\d+)\.png$")


def atomic_json(path: Path, value: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def train_ahead_runs() -> list[str]:
    ids = []
    for line in LABELS.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^- `([0-9a-f]{10})`.*; \*\*train ahead\*\*;", line)
        if match:
            ids.append(match.group(1))
    return ids


def _numbered(paths: list[Path], pattern: re.Pattern) -> list[tuple[int, Path]]:
    out = []
    for path in paths:
        match = pattern.fullmatch(path.name)
        if match:
            out.append((int(match.group(match.re.groups)), path))
    return sorted(out)


def _pixel_hash(path: Path) -> bytes:
    from PIL import Image
    with Image.open(path) as image:
        return hashlib.sha256(image.convert("RGB").tobytes()).digest()


def run_timeline(run_id: str) -> list[tuple[float, Path, str]]:
    """Return (ms before the game-over read, path, timing method), ordered by time."""
    last = _numbered(list(SOURCE.glob(f"{run_id}_last2s_*.png")), LAST_RE)
    death = _numbered(list((SOURCE / "deaths").glob(f"{run_id}_death_*.png")), DEATH_RE)
    times_path = SOURCE / "deaths" / f"{run_id}_times.json"
    try:
        times = {int(i): float(ms) for i, ms in json.loads(times_path.read_text())}
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        times = {}
    entries = [(times.get(i, float("nan")), path, "death timestamps") for i, path in death if i in times]
    if last:
        death_hashes = {_pixel_hash(path): times.get(i) for i, path in death if i in times}
        matches = []
        for index, path in last:
            matched = death_hashes.get(_pixel_hash(path))
            if matched is not None:
                matches.append((index, matched))
        if matches:
            if len(matches) >= 2:
                mean_i = sum(i for i, _ in matches) / len(matches)
                mean_t = sum(t for _, t in matches) / len(matches)
                var = sum((i - mean_i) ** 2 for i, _ in matches)
                slope = sum((i - mean_i) * (t - mean_t) for i, t in matches) / var if var else 1 / 30
                intercept = mean_t - slope * mean_i
            else:
                slope = 1000 / 30
                intercept = matches[0][1] - slope * matches[0][0]
            entries.extend((intercept + slope * i, path, "exact pixel alignment") for i, path in last)
        else:
            # ab9dee28fb has an empty death-times sidecar. The file name documents a 2 s window;
            # use its observed frame count, and mark the estimate in every sample and the report.
            fps = len(last) / 2.0
            entries.extend(((i - (len(last) - 1)) * 1000 / fps, path, "estimated from 2 s window")
                           for i, path in last)
    return sorted((t, path, method) for t, path, method in entries if math.isfinite(t))


def sample_run(run_id: str) -> list[dict]:
    timeline = run_timeline(run_id)
    if not timeline:
        raise RuntimeError(f"no saved frames for {run_id}")
    samples = []
    for target in TARGETS:
        actual, path, method = min(timeline, key=lambda item: abs(item[0] - target))
        samples.append({
            "run_id": run_id, "target_ms": target, "actual_ms": round(actual),
            "timing_error_ms": round(actual - target), "timing_method": method,
            "frame": str(path), "key": f"train_{run_id}_{abs(target)}",
        })
    return samples


def middle_samples() -> list[dict]:
    metas = []
    for path in (SOURCE / "full").glob("*/meta.json"):
        try:
            meta = json.loads(path.read_text())
            frames = _numbered(list(path.parent.glob("*.jpg")), re.compile(r"(\d+)\.jpg$"))
            if frames:
                metas.append((float(meta.get("alive_s", 0)), path.parent.name, frames, meta))
        except (OSError, ValueError, json.JSONDecodeError):
            continue
    metas.sort(key=lambda item: item[0], reverse=True)
    samples = []
    for alive, run_id, frames, meta in metas[:6]:
        for position in (0.40, 0.45, 0.50, 0.55, 0.60):
            index = min(len(frames) - 1, round((len(frames) - 1) * position))
            _number, path = frames[index]
            samples.append({
                "run_id": run_id, "position": position, "frame": str(path),
                "key": f"middle_{run_id}_{int(position * 100)}", "alive_s": alive,
                "score": meta.get("score"),
            })
    return samples[:30]


def local_middle_read(path: Path) -> dict:
    from PIL import Image
    with Image.open(path) as source:
        image = source.convert("RGB").resize((425, 936))
    pos = SR.runner_pos(image)
    if pos is None:
        return {"local_lane": None, "lane_clear": None, "free_runs": {}}
    tw = SR.TRACK_SLOPE * (pos[1] - SR.TRACK_Y0)
    lane = max(0, min(2, round((pos[0] - 0.48 * 425) / (tw / 3)) + 1))
    lanes = SR.read_lanes(image, runner=pos)
    free = {ln: SR.free_run(image, ln, min(936, pos[1] + 120)) for ln in (0, 1, 2)}
    return {"local_lane": lane, "lane_clear": not lanes[lane] and free[lane] >= 80, "free_runs": free}


def get_advice(sample: dict) -> dict:
    path = ADVICE / f"{sample['key']}.json"
    if path.is_file():
        return json.loads(path.read_text())
    last_error = None
    for attempt in (1, 2, 3):
        try:
            result = LA.advise(sample["frame"], key=sample["key"], attempt=attempt, output_dir=DERIVED)
            result.update({k: v for k, v in sample.items() if k != "frame"})
            result["source_frame_path"] = sample["frame"]
            if "position" in sample:
                result.update(local_middle_read(Path(sample["frame"])))
                result["stay"] = result["best_lane"] == result["my_lane"]
            atomic_json(path, result)
            return result
        except Exception as exc:  # three honest attempts, checkpoints only on valid JSON
            last_error = exc
            print(f"{sample['key']} attempt {attempt} failed: {type(exc).__name__}: {exc}", flush=True)
    raise RuntimeError(f"advice failed for {sample['key']}: {last_error}")


def _claude_message(content: list[dict]) -> dict:
    return {"type": "user", "message": {"role": "user", "content": content}}


def _image_block(path: Path) -> dict:
    return {"type": "image", "source": {
        "type": "base64", "media_type": "image/png",
        "data": base64.b64encode(path.read_bytes()).decode("ascii"),
    }}


def judge_run(run_id: str, samples: list[dict], attempt: int = 1) -> dict:
    content = [{"type": "text", "text": (
        "Judge three already-recorded Subway Surfers lane recommendations. For each sample image and "
        "advice, imagine the runner moved immediately to best_lane at that moment. Use the later frames "
        "from the same run to decide whether that choice would have avoided the crash. If best_lane equals "
        "my_lane, avoided is true only if staying would avoid the crash. Use null when the later frames do "
        "not provide enough evidence. Reply with only compact JSON "
        '{"judgments":[{"target_ms":-2000,"avoided":true|false|null,"reason":"short evidence"},'
        '{"target_ms":-1500,"avoided":true|false|null,"reason":"short evidence"},'
        '{"target_ms":-1000,"avoided":true|false|null,"reason":"short evidence"}]}. '
        "Do not use tools, capture the screen, or send keys or clicks."
    )}]
    for sample in samples:
        content.append({"type": "text", "text": (
            f"Sample at target {sample['target_ms']} ms (actual {sample['actual_ms']} ms). "
            f"Advice: {json.dumps({k: sample[k] for k in LA.SCHEMA['required']}, separators=(',', ':'))}. "
            "Sample image follows."
        )})
        content.append(_image_block(LA.shrink_frame(Path(sample["source_frame_path"]), DERIVED,
                                                    f"judge_{run_id}_{abs(sample['target_ms'])}")))
    last = _numbered(list(SOURCE.glob(f"{run_id}_last2s_*.png")), LAST_RE)
    later = [path for _i, path in last[-8:]]
    if not later:
        later = [path for _i, path in _numbered(
            list((SOURCE / "deaths").glob(f"{run_id}_death_*.png")), DEATH_RE)[-8:]]
    content.append({"type": "text", "text": "Later frames from this run follow, oldest to newest."})
    for index, path in enumerate(later):
        content.append(_image_block(LA.shrink_frame(path, DERIVED, f"judge_{run_id}_later_{index}")))
    session_id = LA.uuid.uuid5(LA.uuid.NAMESPACE_URL, f"mirx/mac-b/adviser-judge/{run_id}/{attempt}")
    command = [
        "claude", "-p", "--model", "auto", "--safe-mode", "--tools", "",
        "--permission-mode", "dontAsk", "--permission-prompts", "none", "--effort", "low",
        "--session-id", str(session_id), "--input-format", "stream-json", "--output-format", "stream-json",
        "--verbose",
    ]
    started = time.perf_counter()
    proc = subprocess.run(command, cwd=ROOT, text=True, input=json.dumps(_claude_message(content)) + "\n",
                          capture_output=True, timeout=300, check=False)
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
    if payload is None or payload.get("is_error"):
        detail = (proc.stderr.strip() or proc.stdout.strip())[-500:]
        raise RuntimeError(f"judge failed for {run_id}: {detail}")
    text = payload["result"].strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    answer = json.loads(text)
    judgments = answer.get("judgments")
    if not isinstance(judgments, list) or len(judgments) != 3:
        raise ValueError("judge must return three judgments")
    by_target = {}
    for item in judgments:
        target = item.get("target_ms")
        avoided = item.get("avoided")
        if target not in TARGETS or str(target) in by_target or (avoided is not None and type(avoided) is not bool):
            raise ValueError(f"invalid judgment: {item}")
        by_target[str(target)] = {"avoided": avoided, "reason": " ".join(item.get("reason", "").split())[:500]}
    if set(by_target) != {str(target) for target in TARGETS}:
        raise ValueError("judge targets do not match samples")
    usage = LA.served_usage(str(session_id))
    return {"judgments": by_target, "latency_ms": latency_ms, "api_ms": payload.get("duration_api_ms"),
            "served_models": usage["models"], "model_requests": usage["requests"], "session_id": str(session_id)}


def evaluate_run(run_id: str) -> dict:
    path = RUNS / f"{run_id}.json"
    if path.is_file():
        return json.loads(path.read_text())
    samples = [get_advice(sample) for sample in sample_run(run_id)]
    judge = None
    last_error = None
    for _attempt in (1, 2, 3):
        try:
            judge = judge_run(run_id, samples, attempt=_attempt)
            break
        except Exception as exc:
            last_error = exc
            print(f"judge {run_id} failed: {type(exc).__name__}: {exc}", flush=True)
    if judge is None:
        raise RuntimeError(f"judge failed three times for {run_id}: {last_error}")
    result = {"run_id": run_id, "samples": samples, "judge": judge}
    atomic_json(path, result)
    return result


def percentile(values: list[int], fraction: float) -> int | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


def _right(samples: list[dict], target: int) -> str:
    selected = []
    for run in samples:
        for sample in run["samples"]:
            if sample["target_ms"] == target:
                selected.append(run["judge"]["judgments"][str(target)]["avoided"])
    if not selected:
        return "not measured"
    right = sum(value is True for value in selected)
    judged = sum(value is not None for value in selected)
    return f"{right}/{len(selected)} ({right / len(selected):.1%}); judged {judged}"


def render(run_results: dict[str, dict], middle: dict[str, dict]) -> str:
    runs = sorted(run_results.values(), key=lambda item: item["run_id"], reverse=True)
    # Preserve the death-label order, not lexical run ids.
    order = {run_id: i for i, run_id in enumerate(train_ahead_runs())}
    runs.sort(key=lambda item: order.get(item["run_id"], 10**6))
    advice = [sample for run in runs for sample in run["samples"]] + list(middle.values())
    latencies = [x["latency_ms"] for x in advice]
    api = [x["api_ms"] for x in advice if isinstance(x.get("api_ms"), (int, float))]
    models = {}
    request_total = 0
    multi_request = 0
    for item in advice:
        request_total += int(item.get("model_requests", 0))
        multi_request += int(item.get("model_requests", 0) > 1)
        for model in item["served_models"]:
            models[model] = models.get(model, 0) + 1
    clear = [x for x in middle.values() if x.get("lane_clear") is True]
    stay = sum(x.get("stay") is True for x in clear)
    lines = [
        "# Subway look-ahead adviser", "",
        "| Metric | Result |", "| --- | --- |",
        f"| Adviser calls | {len(advice)} ({sum(len(r['samples']) for r in runs)} train-ahead + {len(middle)} middle) |",
        f"| Underlying model requests | {request_total}; {multi_request} adviser calls logged an extra internal request |",
        f"| Median end-to-end latency | {percentile(latencies, 0.5) if latencies else 'not measured'} ms |",
        f"| 90th-percentile end-to-end latency | {percentile(latencies, 0.9) if latencies else 'not measured'} ms |",
        f"| Median model API time | {percentile(api, 0.5) if api else 'not measured'} ms |",
        f"| Served models (adviser calls) | {', '.join(f'{m}: {n}' for m, n in sorted(models.items())) or 'not measured'} |",
        f"| Right advice at 2.0 s | {_right(runs, -2000)} |",
        f"| Right advice at 1.5 s | {_right(runs, -1500)} |",
        f"| Right advice at 1.0 s | {_right(runs, -1000)} |",
        f"| Middle clear-lane stay | {stay}/{len(clear)} ({stay / len(clear):.1%}) |" if clear else "| Middle clear-lane stay | not measured |",
        "| Free-run trace disagreements | not measured: 0 comparable trace pairs under the permitted `runs/subway` tree |",
        "", f"Later-frame judge calls: **{len(runs)}**. Last refresh: {dt.datetime.now().astimezone().isoformat(timespec='seconds')}.",
        "",
        "Timing uses exact pixel alignment to the death-frame timestamps. `ab9dee28fb` has an empty "
        "death-times sidecar and uses the marked two-second-window estimate. Right advice means the "
        "later-frame judge says the recommended lane would have avoided the crash; null/unclear is not "
        "counted as right. No free-run trace JSONL/JSON records were found under the permitted source "
        "tree, so disagreement and which side is right cannot be measured from traces.", "",
    ]
    median = percentile(latencies, 0.5)
    right_15 = []
    for run in runs:
        right_15.append(run["judge"]["judgments"]["-1500"]["avoided"])
    right_share = sum(x is True for x in right_15) / len(right_15) if right_15 else 0
    if median is not None and median < 900 and right_share > 0.70:
        lines.extend([
            "## First-session integration (thresholds met)",
            "1. Run the adviser in a background thread.",
            "2. Submit only the newest saved frame.",
            "3. Keep one adviser call in flight.",
            "4. Replace any older unprocessed frame.",
            "5. Timestamp every advice response.",
            "6. Use advice only when younger than 1.2 s.",
            "7. Convert best_lane to at most one side key.",
            "8. Never delay the existing pixel-rule loop.",
            "9. Keep pixel rules responsible for last-moment jump and roll reflexes.",
            "10. Discard stale advice and log the served model and latency.", "",
        ])
    else:
        lines.extend(["## Integration decision", "",
                      "Thresholds are not met: median must be under 900 ms and more than 70% of the "
                      "1.5 s advice must be right. No loop-integration instructions are added.", ""])
    lines.extend(["## Train-ahead samples", "",
                  "| Run | Target | Actual | My lane | Blocker | Seconds | Free L/R | Best | Avoided? | Served | ms |",
                  "| --- | ---: | ---: | ---: | --- | ---: | --- | ---: | --- | --- | ---: |"])
    for run in runs:
        for sample in run["samples"]:
            target = sample["target_ms"]
            judgment = run["judge"]["judgments"][str(target)]
            avoided = {True: "yes", False: "no", None: "unclear"}[judgment["avoided"]]
            lines.append(
                f"| `{run['run_id']}` | {target / 1000:.1f} s | {sample['actual_ms']} ms | {sample['my_lane']} | "
                f"{sample['blocker']} | {sample['seconds_to_blocker']} | {sample['free_left']}/{sample['free_right']} | "
                f"{sample['best_lane']} | {avoided}: {judgment['reason']} | {', '.join(sample['served_models'])} | {sample['latency_ms']} |"
            )
    lines.extend(["", "## Middle-of-longest-runs samples", "",
                  "| Run | Position | Local lane | Local clear | Local free runs L/C/R | Adviser lane | Blocked | Best | Stay | Served | ms |",
                  "| --- | ---: | ---: | --- | --- | ---: | --- | ---: | --- | --- | ---: |"])
    for item in sorted(middle.values(), key=lambda x: x["key"]):
        free = item.get("free_runs", {})
        lines.append(
            f"| `{item['run_id']}` | {item['position']:.2f} | {item.get('local_lane')} | {item.get('lane_clear')} | "
            f"{free.get(0)}/{free.get(1)}/{free.get(2)} | {item['my_lane']} | {item['blocked_in_my_lane']} | "
            f"{item['best_lane']} | {item['stay']} | {', '.join(item['served_models'])} | {item['latency_ms']} |"
        )
    return "\n".join(lines) + "\n"


def write_report(runs: dict[str, dict], middle: dict[str, dict]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUT.with_suffix(".tmp")
    temporary.write_text(render(runs, middle), encoding="utf-8")
    os.replace(temporary, OUT)


def load_checkpoints() -> tuple[dict[str, dict], dict[str, dict]]:
    runs = {}
    for path in RUNS.glob("*.json"):
        try:
            item = json.loads(path.read_text())
            runs[item["run_id"]] = item
        except (OSError, KeyError, json.JSONDecodeError):
            continue
    middle = {}
    for path in ADVICE.glob("middle_*.json"):
        try:
            item = json.loads(path.read_text())
            middle[item["key"]] = item
        except (OSError, KeyError, json.JSONDecodeError):
            continue
    return runs, middle


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--limit", type=int, default=0, help="limit train-ahead runs for a smoke test")
    parser.add_argument("--middle", type=int, default=30)
    parser.add_argument("--until", default="23:30")
    args = parser.parse_args()
    now = dt.datetime.now().astimezone()
    hour, minute = (int(x) for x in args.until.split(":"))
    deadline = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if deadline <= now:
        print("stop time has passed", flush=True)
        return 0
    runs, middle = load_checkpoints()
    write_report(runs, middle)
    ids = train_ahead_runs()
    if args.limit:
        ids = ids[:args.limit]
    ids = [run_id for run_id in ids if run_id not in runs]
    print(f"{now.isoformat(timespec='seconds')} adviser eval start: {len(ids)} train runs remaining, "
          f"{len(middle)} middle checkpoints", flush=True)
    last_heartbeat = time.monotonic()
    failures = {}
    pending = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        index = 0
        while (index < len(ids) or pending) and dt.datetime.now().astimezone() < deadline:
            while index < len(ids) and len(pending) < max(1, args.workers):
                run_id = ids[index]
                index += 1
                pending[pool.submit(evaluate_run, run_id)] = run_id
            if not pending:
                break
            done, _ = concurrent.futures.wait(pending, timeout=1, return_when=concurrent.futures.FIRST_COMPLETED)
            for future in done:
                run_id = pending.pop(future)
                try:
                    result = future.result()
                except Exception as exc:
                    failures[run_id] = f"{type(exc).__name__}: {exc}"
                    print(f"RUN FAILED {run_id}: {failures[run_id]}", flush=True)
                    continue
                runs[run_id] = result
                write_report(runs, middle)
                print(f"evaluated {run_id}; runs={len(runs)}", flush=True)
            if time.monotonic() - last_heartbeat >= 900:
                print(f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')} heartbeat: "
                      f"{len(runs)} train runs, {len(middle)} middle, {len(failures)} failed", flush=True)
                last_heartbeat = time.monotonic()
        if dt.datetime.now().astimezone() < deadline:
            middle_pending = {}
            for sample in middle_samples()[:args.middle]:
                if sample["key"] not in middle:
                    middle_pending[pool.submit(get_advice, sample)] = sample
            while middle_pending:
                done, _ = concurrent.futures.wait(middle_pending, timeout=1,
                                                  return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    sample = middle_pending.pop(future)
                    try:
                        item = future.result()
                    except Exception as exc:
                        print(f"MIDDLE FAILED {sample['key']}: {type(exc).__name__}: {exc}", flush=True)
                        continue
                    middle[item["key"]] = item
                    write_report(runs, middle)
                    print(f"middle {item['key']}; total={len(middle)}", flush=True)
                if time.monotonic() - last_heartbeat >= 900:
                    print(f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')} heartbeat: "
                          f"{len(runs)} train runs, {len(middle)} middle, {len(failures)} failed", flush=True)
                    last_heartbeat = time.monotonic()
    write_report(runs, middle)
    print(f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')} adviser eval complete: "
          f"{len(runs)} train runs, {len(middle)} middle, {len(failures)} failed", flush=True)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
