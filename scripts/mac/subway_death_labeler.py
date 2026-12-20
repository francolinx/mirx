"""Label finished Subway Surfers runs from their last 12 saved frames.

Every picture judgment is a separate Claude Code call pinned to Nexus ``auto`` with
only the Read tool enabled. The served model is read back with ``nexus claude usage``.
Run artifacts are read-only; text checkpoints stay in this clone's ignored runs/.

Run: .venv/bin/python scripts/mac/subway_death_labeler.py --until 23:30
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import uuid

ROOT = Path(__file__).resolve().parents[2]
SOURCE = Path("/Users/x2yx/mirx/runs/subway")
OUT = ROOT / "docs" / "fleet" / "status" / "mac" / "DEATH_LABELS.md"
CHECKPOINTS = ROOT / "runs" / "subway_death_labels"
CAUSES = (
    "train ahead",
    "train from the side after a side move",
    "low barrier",
    "high barrier",
    "wall or edge bump",
    "nothing visible",
)
SIDE_MOVES = ("needed", "unneeded", "no side move", "unclear")
SCHEMA = {
    "type": "object",
    "properties": {
        "cause": {"type": "string", "enum": list(CAUSES)},
        "last_side_move": {"type": "string", "enum": list(SIDE_MOVES)},
        "reason": {"type": "string"},
    },
    "required": ["cause", "last_side_move", "reason"],
    "additionalProperties": False,
}
FRAME_RE = re.compile(r"([0-9a-f]+)_last2s_(\d+)\.png$")
DEATH_FRAME_RE = re.compile(r"([0-9a-f]+)_death_(\d+)\.png$")


def finished_runs(source: Path = SOURCE) -> list[tuple[str, float, list[Path]]]:
    """Completed runs only, newest first; a times.json is the completion marker."""
    frames: dict[str, list[tuple[int, Path]]] = {}
    for path in source.glob("*_last2s_*.png"):
        match = FRAME_RE.fullmatch(path.name)
        if match:
            frames.setdefault(match.group(1), []).append((int(match.group(2)), path))
    runs = []
    now = time.time()
    for run_id, numbered in frames.items():
        marker = source / "deaths" / f"{run_id}_times.json"
        numbered.sort(key=lambda item: item[0])
        # Avoid a run whose artifacts are still being copied into place.
        if not marker.is_file() or now - marker.stat().st_mtime < 3:
            continue
        if len(numbered) < 12:
            # Two early completed runs have only the full-size pre-death sequence.
            death_frames = []
            for path in (source / "deaths").glob(f"{run_id}_death_*.png"):
                match = DEATH_FRAME_RE.fullmatch(path.name)
                if match:
                    death_frames.append((int(match.group(2)), path))
            numbered = sorted(death_frames, key=lambda item: item[0])
        if len(numbered) < 12:
            continue
        runs.append((run_id, marker.stat().st_mtime, [p for _, p in numbered[-12:]]))
    return sorted(runs, key=lambda item: item[1], reverse=True)


def prompt_for(frames: list[Path]) -> str:
    paths = " ".join(str(path) for path in frames)
    return (
        f"Read only these 12 saved image files, in this order, using the Read tool: {paths}. "
        "These are the final 12 frames of a finished Subway Surfers run. Determine what ended "
        "the run: exactly one of train ahead, train from the side after a side move, low barrier, "
        "high barrier, wall or edge bump, nothing visible. Also determine whether the last side "
        "move was needed: needed, unneeded, no side move, or unclear. A side move is needed only "
        "when it avoids an obstacle in the runner's current lane; a move into an equally blocked "
        "lane is unneeded. Reply with only compact JSON "
        '{"cause":"...","last_side_move":"...","reason":"short evidence"}. Do not read any other '
        "file, do not use any other tool, do not capture the screen, and do not send keys or clicks."
    )


def served_models(session_id: str) -> list[str]:
    nexus = shutil.which("nexus") or str(Path.home() / ".local" / "bin" / "nexus")
    proc = subprocess.run(
        [nexus, "claude", "usage", "--session", session_id, "--json", "--plain"],
        text=True,
        capture_output=True,
        timeout=45,
        check=False,
    )
    if proc.returncode:
        return []
    try:
        report = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return []
    return sorted({row["model"] for row in report.get("rows", []) if row.get("fireworks") and row.get("model")})


def label_one(run_id: str, finished_at: float, frames: list[Path], attempt: int = 1) -> dict:
    session_id = str(uuid.uuid5(uuid.NAMESPACE_URL, f"mirx/mac-b/subway/{run_id}/{attempt}"))
    command = [
        "claude", "-p", "--model", "auto", "--safe-mode", "--tools", "Read",
        "--permission-mode", "dontAsk", "--permission-prompts", "none",
        "--effort", "low", "--session-id", session_id, "--output-format", "json",
        "--json-schema", json.dumps(SCHEMA, separators=(",", ":")),
        prompt_for(frames), "--add-dir", str(SOURCE),
    ]
    started = time.time()
    proc = subprocess.run(command, cwd=ROOT, text=True, capture_output=True, timeout=240, check=False)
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
        raise RuntimeError(f"Claude returned no result JSON (exit {proc.returncode})")
    if payload.get("is_error"):
        raise RuntimeError(str(payload.get("result") or "Claude call failed")[:300])
    answer = json.loads(payload["result"])
    if answer.get("cause") not in CAUSES or answer.get("last_side_move") not in SIDE_MOVES:
        raise ValueError(f"Invalid label: {answer}")
    models = served_models(session_id)
    return {
        "run_id": run_id,
        "finished_at": finished_at,
        "labeled_at": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "cause": answer["cause"],
        "last_side_move": answer["last_side_move"],
        "reason": " ".join(str(answer.get("reason", "")).split())[:500],
        "requested_model": "auto",
        "served_models": models or ["not exposed by Nexus usage"],
        "session_id": session_id,
        "frames": [path.name for path in frames],
        "duration_s": round(time.time() - started, 2),
    }


def load_results() -> dict[str, dict]:
    results = {}
    if not CHECKPOINTS.is_dir():
        return results
    for path in CHECKPOINTS.glob("*.json"):
        try:
            item = json.loads(path.read_text(encoding="utf-8"))
            if path.stem == item["run_id"] and item["cause"] in CAUSES and item["last_side_move"] in SIDE_MOVES:
                results[item["run_id"]] = item
        except (OSError, KeyError, TypeError, json.JSONDecodeError):
            continue
    return results


def write_result(item: dict) -> None:
    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    temporary = CHECKPOINTS / f".{item['run_id']}.tmp"
    temporary.write_text(json.dumps(item, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(temporary, CHECKPOINTS / f"{item['run_id']}.json")


def _count_table(title: str, labels: list[str], order: tuple[str, ...]) -> list[str]:
    counts = {label: labels.count(label) for label in order}
    lines = [f"### {title}", "", "| Label | Runs |", "| --- | ---: |"]
    lines.extend(f"| {label} | {counts[label]} |" for label in order)
    return lines + [""]


def render(results: dict[str, dict]) -> str:
    ordered = sorted(results.values(), key=lambda item: item["finished_at"], reverse=True)
    lines = [
        "# Subway death labels (Mac B)",
        "",
        "Text only. Each finished run was judged by Nexus Auto from its last 12 saved frames. "
        "The source phone pictures remain outside Git. Newest runs are first.",
        "",
        f"Labeled runs: **{len(ordered)}**. Last refresh: "
        f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')}.",
        "",
    ]
    if len(ordered) >= 30:
        lines.extend(_count_table("Causes", [x["cause"] for x in ordered], CAUSES))
        lines.extend(_count_table(
            "Last side move: needed against unneeded",
            [x["last_side_move"] for x in ordered], SIDE_MOVES,
        ))
    else:
        lines.extend([f"Summary tables appear at 30 labeled runs ({len(ordered)}/30).", ""])
    lines.extend(["## Per-run labels", ""])
    for item in ordered:
        finished = dt.datetime.fromtimestamp(item["finished_at"]).astimezone().isoformat(timespec="seconds")
        served = ", ".join(item["served_models"])
        reason = item["reason"].replace("\n", " ")
        lines.append(
            f"- `{item['run_id']}` — {finished}; **{item['cause']}**; last side move: "
            f"**{item['last_side_move']}**; served: `{served}`; {reason}"
        )
    return "\n".join(lines) + "\n"


def write_markdown(results: dict[str, dict]) -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    temporary = OUT.with_suffix(".tmp")
    temporary.write_text(render(results), encoding="utf-8")
    os.replace(temporary, OUT)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--until", default="23:30", help="local stop time, HH:MM (default 23:30)")
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--limit", type=int, default=0, help="stop after this many new labels (0 = no limit)")
    parser.add_argument("--once", action="store_true", help="do not wait for new runs")
    args = parser.parse_args()
    hour, minute = (int(part) for part in args.until.split(":"))
    now = dt.datetime.now().astimezone()
    deadline = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if deadline <= now:
        print(f"Stop time {args.until} has passed; not starting.", flush=True)
        return 0
    results = load_results()
    write_markdown(results)
    print(f"{now.isoformat(timespec='seconds')} start: {len(results)} labels already saved; "
          f"stop {deadline.isoformat(timespec='seconds')}", flush=True)
    last_heartbeat = time.monotonic()
    completed = 0
    failures: dict[str, int] = {}
    pending: dict[concurrent.futures.Future, tuple[str, float, list[Path]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        while dt.datetime.now().astimezone() < deadline:
            available = finished_runs()
            for run_id, finished_at, frames in available:
                if len(pending) >= max(1, args.workers):
                    break  # newest-only scheduling: leave room for newly finished runs
                if run_id in results or run_id in failures or any(x[0] == run_id for x in pending.values()):
                    continue
                if args.limit and completed + len(pending) >= args.limit:
                    break
                future = pool.submit(label_one, run_id, finished_at, frames)
                pending[future] = (run_id, finished_at, frames)
            if pending:
                done, _ = concurrent.futures.wait(pending, timeout=1, return_when=concurrent.futures.FIRST_COMPLETED)
                for future in done:
                    run_id, finished_at, frames = pending.pop(future)
                    try:
                        item = future.result()
                    except Exception as exc:  # retry a failed call with a fresh session, at most 3 attempts
                        failures[run_id] = failures.get(run_id, 0) + 1
                        print(f"{run_id}: attempt {failures[run_id]} failed: {type(exc).__name__}: {exc}", flush=True)
                        if failures[run_id] < 3 and dt.datetime.now().astimezone() < deadline:
                            pending[pool.submit(label_one, run_id, finished_at, frames, failures[run_id] + 1)] = (
                                run_id, finished_at, frames)
                        continue
                    failures.pop(run_id, None)
                    write_result(item)
                    results[run_id] = item
                    completed += 1
                    write_markdown(results)
                    print(f"{run_id}: {item['cause']}; {item['last_side_move']}; "
                          f"served={','.join(item['served_models'])}; total={len(results)}", flush=True)
            elif not args.once:
                time.sleep(20)
            if time.monotonic() - last_heartbeat >= 900:
                print(f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')} heartbeat: "
                      f"{len(results)} labeled, {len(pending)} active, {len(failures)} failed", flush=True)
                last_heartbeat = time.monotonic()
            if not pending and args.limit and completed >= args.limit:
                break
            if not pending and args.once and not any(
                run_id not in results and run_id not in failures for run_id, _finished, _frames in available
            ):
                break
    write_markdown(results)
    print(f"{dt.datetime.now().astimezone().isoformat(timespec='seconds')} stop: {len(results)} labels, "
          f"{completed} new, {len(failures)} failed", flush=True)
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
