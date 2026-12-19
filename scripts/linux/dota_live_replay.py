"""P7 point 8 (built on the laptop for the Spark, simulator only): prove the live path through the
real routes. Posts the scripted match to /gsi (each sample's player post) and /team (its rows).

    .venv\\Scripts\\python.exe scripts\\linux\\dota_live_replay.py [--no-write]

Runs, live `auto` for the reviews, through the coach page's own FastAPI app in this process:
  1. with the feed, 20x speed, 3 runs: 901 lines, 5 deaths, 4 windows, 4 cards on /status;
  2. with the feed, real speed, the first 5 minutes, once: seconds from the death at 4:10 to its card;
  3. with no /team post at all, 20x, once: the same 4 windows, the not-available line, no enemy named;
  4. mirrored as Dire with the feed, 20x, once: same counts, zones flipped;
  5. median and worst /gsi answer milliseconds during a run.
Writes one table to docs/RESULTS.md.
"""

from __future__ import annotations

import argparse
import statistics
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts" / "linux"))
from fastapi.testclient import TestClient  # noqa: E402

from mirx.dota import bridge, gsi, memory  # noqa: E402
from mirx.dota.gsi_sim import morphling_mid_samples  # noqa: E402
from mirx.dota.live import LiveMatch  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

import coach_page  # noqa: E402

GSI_TOKEN, BOT_TOKEN = "replay-gsi", "replay-bot"


def _mirror(samples):
    out = []
    for s in samples:
        rows = []
        for r in s["team"]:
            r2 = dict(r)
            r2["team"] = "dire" if r["team"] == "radiant" else "radiant"
            r2["x"], r2["y"] = -r["x"], -r["y"]
            if r.get("last_x") is not None:
                r2["last_x"], r2["last_y"] = -r["last_x"], -r["last_y"]
            if r.get("player_id") == 0:
                r2["player_id"] = 7
            rows.append(r2)
        post = {k: v for k, v in s["player"].items()}
        post["hero"] = dict(post["hero"], xpos=-post["hero"]["xpos"], ypos=-post["hero"]["ypos"])
        post["player"] = dict(post["player"], team_name="dire", player_slot=7)
        out.append({"clock": s["clock"], "player": post, "team": rows, "events": s["events"]})
    return out


def run_case(root: Path, samples, feed: bool, speed: float, task: str, stop_at: int | None = None):
    root.mkdir(parents=True, exist_ok=True)
    led = Ledger(root / f"ledger_{task}.jsonl", machine="dota-live-replay")
    router = Router(led)
    mem = memory.GameMemory(root=root)
    live = LiveMatch(router, led, root=root, memory=mem).start()
    store = gsi.StateStore(memory=mem, on_post=live.on_post)
    store.live = live
    strategist = bridge.Strategist(router, led, min_interval_s=5.0, task_id="replay-bridge")
    service = coach_page.CoachService(router, led, store, strategist)
    app = coach_page.build_app(GSI_TOKEN, BOT_TOKEN, service, store, strategist)
    client = TestClient(app)
    lat = []
    t0 = time.time()
    death_wall: dict[int, float] = {}
    card_wall: dict[int, float] = {}
    use = [s for s in samples if stop_at is None or s["clock"] <= stop_at]
    for s in use:
        ts = time.perf_counter()
        r = client.post(f"/gsi?token={GSI_TOKEN}", json=s["player"])
        lat.append((time.perf_counter() - ts) * 1000.0)
        if feed:
            client.post("/team", json={"clock": s["clock"], "rows": s["team"]}, headers={"X-Bot-Token": BOT_TOKEN})
        for e in s["events"]:
            if e.get("type") == "death":
                death_wall.setdefault(int(e["t"]), time.time())
        if speed > 0:
            # split the wait so the card's arrival is seen within ~0.1 s while the match keeps posting
            end = time.time() + 1.0 / speed
            while time.time() < end:
                time.sleep(min(0.1, max(0.0, end - time.time())))
                try:
                    st_now = client.get("/status").json()
                    for d in st_now.get("deaths") or []:
                        dt = int(d.get("death_t", -1))
                        if dt >= 0 and dt not in card_wall:
                            card_wall[dt] = time.time()
                except Exception:  # noqa: BLE001
                    pass
        else:
            try:
                st_now = client.get("/status").json()
                for d in st_now.get("deaths") or []:
                    dt = int(d.get("death_t", -1))
                    if dt >= 0 and dt not in card_wall:
                        card_wall[dt] = time.time()
            except Exception:  # noqa: BLE001
                pass
    # wait for the window reviews to land (5 s of game clock after the death + model time)
    from mirx.dota.deaths import windows_for
    death_times = sorted({e["t"] for s in use for e in s["events"] if e.get("type") == "death"})
    expected = len(windows_for(death_times))
    deadline = time.time() + 90
    st = client.get("/status").json()
    while time.time() < deadline:
        st = client.get("/status").json()
        for d in st.get("deaths") or []:
            dt = int(d.get("death_t", -1))
            if dt >= 0 and dt not in card_wall:
                card_wall[dt] = time.time()
        if (len(st.get("deaths") or []) >= expected and st.get("samples") == len(use)
                and all(d["accepted"] or d["bad"] for d in st["deaths"])):
            break
        time.sleep(0.1)
    out = {"status": st, "client": client, "lat_median": round(statistics.median(lat), 1) if lat else None,
           "lat_max": round(max(lat), 1) if lat else None, "tracebacks": list(live.tracebacks),
           "wall": round(time.time() - t0, 1), "live": live,
           "death_to_card": {dt: round(card_wall[dt] - death_wall[dt], 1) for dt in sorted(death_wall)
                             if dt in card_wall}}
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    root = ROOT / "runs" / "dota_live_replay"
    samples = morphling_mid_samples()
    rows = []
    # 1. with the feed, 20x, three runs
    for run_no in range(1, 4):
        res = run_case(root / f"feed_run{run_no}", samples, feed=True, speed=20.0, task=f"feed_run{run_no}")
        st = res["status"]
        accepted = sum(1 for d in st["deaths"] if d["accepted"])
        rows.append({"case": f"with feed, 20x, run {run_no}", "samples": st["samples"], "windows": len(st["deaths"]),
                     "accepted": accepted, "not_avail": False, "note": res["tracebacks"][:2],
                     "lat_median": res["lat_median"], "lat_max": res["lat_max"], "wall": res["wall"],
                     "deaths": st["deaths"]})
        print(f"  case 1 run {run_no}: samples={st['samples']} windows={len(st['deaths'])} accepted={accepted} "
              f"lat med={res['lat_median']} max={res['lat_max']} ms wall={res['wall']} s", flush=True)
    # 2. with the feed, real speed, first 5 minutes, once: seconds from the death at 4:10 to its card
    t_start = time.time()
    res = run_case(root / "real_speed", samples, feed=True, speed=1.0, task="real_speed", stop_at=262)
    st = res["status"]
    card = next((d for d in st["deaths"] if d["death_t"] == 250), None)
    # honest seconds from the death post to the moment the card first appeared on /status
    # (polled every ~0.1 s while the match keeps posting), not from the end of the posting loop
    secs_death_to_card = res["death_to_card"].get(250) if card else None
    rows.append({"case": "with feed, real speed, first 5 min", "samples": st["samples"], "windows": len(st["deaths"]),
                 "accepted": sum(1 for d in st["deaths"] if d["accepted"]), "not_avail": False,
                 "note": [f"death 4:10 -> card in {secs_death_to_card} s"], "lat_median": res["lat_median"],
                 "lat_max": res["lat_max"], "wall": res["wall"], "deaths": st["deaths"]})
    print(f"  case 2 real speed: samples={st['samples']} windows={len(st['deaths'])} "
          f"death 4:10 -> card {secs_death_to_card} s", flush=True)
    # 3. no /team at all, 20x, once
    res = run_case(root / "no_feed", samples, feed=False, speed=20.0, task="no_feed")
    st = res["status"]
    not_avail = all(d["facts"][0].get("enemy_positions") == "not available (bot feed not connected)"
                    for d in st["deaths"])
    rows.append({"case": "no /team post, 20x", "samples": st["samples"], "windows": len(st["deaths"]),
                 "accepted": sum(1 for d in st["deaths"] if d["accepted"]), "not_avail": not_avail,
                 "note": res["tracebacks"][:2], "lat_median": res["lat_median"], "lat_max": res["lat_max"],
                 "wall": res["wall"], "deaths": st["deaths"]})
    print(f"  case 3 no feed: samples={st['samples']} windows={len(st['deaths'])} not_available={not_avail} "
          f"tracebacks={res['tracebacks'][:2]}", flush=True)
    # 4. mirrored as Dire with the feed, 20x, once
    res = run_case(root / "dire", _mirror(samples), feed=True, speed=20.0, task="dire")
    st = res["status"]
    rows.append({"case": "mirrored as Dire, with feed, 20x", "samples": st["samples"], "windows": len(st["deaths"]),
                 "accepted": sum(1 for d in st["deaths"] if d["accepted"]), "not_avail": False,
                 "note": [f"zones {[d['zone'] for d in reversed(st['deaths'])]}"] + res["tracebacks"][:2],
                 "lat_median": res["lat_median"], "lat_max": res["lat_max"], "wall": res["wall"],
                 "deaths": st["deaths"]})
    print(f"  case 4 Dire: samples={st['samples']} windows={len(st['deaths'])} "
          f"zones={[d['zone'] for d in reversed(st['deaths'])]}", flush=True)
    lines = [
        f"Command: `.venv\\Scripts\\python.exe scripts\\linux\\dota_live_replay.py` on the Windows laptop, "
        f"{date.today().isoformat()}, live `auto` for the reviews. **Built on the laptop for the Spark, simulator "
        f"only**: the scripted Morphling mid match (S-P1, in the game's own post shape) posted through the coach "
        f"page's real HTTP routes (/gsi, /team); the live match object (live.py) goes by the game clock and reviews "
        f"each death window in a background worker 5 game-seconds after the death. Wall = time from the first post "
        f"to the last card (a 15-minute match at 20x is about 45 s of posts plus the reviews).", "",
        "| Case | Lines in samples.jsonl | Windows (cards) | Reviews accepted | Not-available line | /gsi median ms | /gsi worst ms | Wall s | Notes |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['case']} | {r['samples']} | {r['windows']} | {r['accepted']}/{r['windows']} | "
                     f"{'yes' if r['not_avail'] else 'no'} | {r['lat_median']} | {r['lat_max']} | {r['wall']} | "
                     f"{'; '.join(str(x) for x in r['note'] if x) or '-'} |")
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md",
                      "Live match through the real routes (P7, built on the laptop for the Spark, simulator only)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
