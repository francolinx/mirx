"""WP17 live run: slide the fictional sample transcript through the meeting trigger with Nexus Auto,
compare against the hand-labelled answer key (false positives and misses), and post drafts to a
real dispatcher approval queue (in-process, 127.0.0.1). Writes docs/RESULTS.md.

    .venv\\Scripts\\python.exe scripts\\meeting_live.py
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi.testclient import TestClient  # noqa: E402

from fleetdive import meeting  # noqa: E402
from fleetdive.env import load_dotenv  # noqa: E402
from fleetdive.ledger import Ledger  # noqa: E402
from fleetdive.router import Router  # noqa: E402
from fleetdive.server.dispatcher import create_app  # noqa: E402


def main() -> int:
    load_dotenv()
    sample = json.loads((ROOT / "samples" / "meeting_sample.json").read_text(encoding="utf-8"))
    key = set(json.loads((ROOT / "samples" / "meeting_sample.key.json").read_text(encoding="utf-8"))["commitment_lines"])
    led = Ledger(ROOT / "runs" / "meeting_live.jsonl", machine="meeting")
    if led.path.exists():
        led.path.unlink()
    router = Router(led)
    watcher = meeting.MeetingWatcher(router, led, window=6, task_id="meeting-live")
    t0 = time.perf_counter()
    found = []
    for line in sample["lines"]:
        found += watcher.feed(line)
    elapsed = time.perf_counter() - t0

    hit_lines = {c.line_index for c in found}
    hits = sorted(hit_lines & key)
    false_positives = sorted(hit_lines - key)
    misses = sorted(key - hit_lines)

    db = ROOT / "runs" / "meeting_dispatcher.sqlite3"
    if db.exists():
        db.unlink()
    app = create_app(db_path=db, token="meeting-token")
    client = TestClient(app)
    posted = []
    for c in found:
        aid = client.post("/api/drafts", headers={"X-Fleet-Token": "meeting-token"},
                          json={"intent": c.task, "speaker": c.speaker, "quote": c.quote}).json()["approval_id"]
        posted.append((aid, c))
    pending = client.get("/api/approvals", headers={"X-Fleet-Token": "meeting-token"},
                         params={"status": "pending"}).json()

    out = ["# WP17 meeting trigger (live)", "",
           "Command: `.venv\\Scripts\\python.exe scripts\\meeting_live.py`  ",
           f"Run at: {time.strftime('%Y-%m-%d %H:%M:%S')}. Model requested: `auto` (kind `extract`). "
           "Input: fictional sample transcript `samples/meeting_sample.json` (18 lines, 4 hand-labelled commitments).", "",
           f"- windows asked: {watcher.windows_asked}; wall time: {elapsed:.1f} s",
           f"- commitments found: {len(found)}; hits {len(hits)}/{len(key)}; false positives {len(false_positives)}; "
           f"misses {len(misses)}",
           f"- hand-labelled commitment lines: {sorted(key)}; found lines: {sorted(hit_lines)}",
           f"- drafts in approval queue (pending, nothing auto-run): {len(pending)}"]
    for aid, c in posted:
        out.append(f"  - draft #{aid} [{c.speaker}, line {c.line_index}]: {c.task}  <- \"{c.quote}\"")
    if misses:
        out.append(f"- missed lines: {misses}")
    out.append("")
    text = "\n".join(out)
    results = ROOT / "docs" / "RESULTS.md"
    old = results.read_text(encoding="utf-8")
    marker = "\n---\n\n# WP17 meeting trigger\n"
    if marker in old:
        old = old.split(marker)[0]
    results.write_text(old.rstrip() + marker + "\n" + text, encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
