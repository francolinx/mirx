"""Parallel vs sequential with long tasks (each needs 30 s or more on its own).

    .venv\\Scripts\\python.exe scripts\\parallel_long.py

Starts its own fleet on ports 8791/8792 (2 browser runners + 1 Windows runner on this laptop),
runs three long Practice Office / Notepad tasks at once, then three equivalent tasks (different
values, so skill replay cannot short-circuit) one after another. Records each task's own wall
time and status in docs/RESULTS.md. Live Nexus Auto via the router; Practice Office results.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402
from parallel_fleet import Api, wait_http  # noqa: E402

PY = sys.executable                 # the Python running this script (normally .venv)
DPORT, OPORT = 8791, 8792
RUNS = ROOT / "runs"


FIRST = ["Ann", "Bo", "Cy", "Di", "Ed", "Flo", "Gil", "Hu", "Ida", "Jo", "Kai", "Lu", "Max", "Nia", "Ola", "Pia",
         "Quin", "Rae", "Sol", "Tam", "Uma", "Vic", "Wes", "Xan", "Yul", "Zed", "Ari", "Bea", "Cal", "Dov"]
LAST = ["Lee", "Ng", "Ode", "Fox", "Ma", "Yu", "Ray", "Pak", "Cho", "Kim", "Moe", "Ono", "Ito", "Om", "Ek", "Sol",
        "Ha", "Su", "Vu", "Ra", "Bo", "Wu", "Lin", "Poe", "Ash", "Eng", "Gil", "Hart", "Ives", "Jay"]
FIRMS = ["Acme", "Beta", "Core", "Delta", "Echo", "Fern", "Gamma", "Helix", "Iris", "Jade", "Kite", "Lime", "Mesa",
         "Nest", "Opal", "Pine", "Quay", "Rook", "Sage", "Tide", "Umbra", "Vale", "Wren", "Xeno", "Yarn", "Zinc",
         "Arc", "Bolt", "Cove", "Dune"]


def people(start, n):
    return [(f"{FIRST[i % 30]} {LAST[(i * 7) % 30]}", FIRMS[i % 30], f"555-{1000 + i}") for i in range(start, start + n)]


def fmt(ppl):
    return "; ".join(f"{n} ({n.split()[0].lower()}@{c.lower()}.test, company {c}, phone {p})" for n, c, p in ppl)


# Each task is data, so the intent and its true-state check come from the same lists.
SPEC = {
    False: {"a": {"people": people(0, 10), "events": [("Ann kickoff", "2026-12-21", "10:00"), ("Bo review", "2026-12-22", "14:00"),
                                                    ("Cy demo", "2026-12-28", "16:00"), ("Di retro", "2026-12-30", "11:00")], "cell": "A1"},
            "b": {"vals": [5, 6, 7, 8, 9], "col": "C", "event": ("Delivery", "2026-12-22", "09:00"), "people": people(10, 10)},
            "win": {"tag": "p", "sums": [(123, "+", 456), (78, "*", 9), (1000, "-", 1), (144, "/", 12)]}},
    True: {"a": {"people": people(16, 10), "events": [("Ed kickoff", "2026-12-23", "11:00"), ("Flo review", "2026-12-24", "15:00"),
                                                    ("Gil demo", "2026-12-29", "16:30"), ("Hu retro", "2026-12-31", "10:30")], "cell": "A2"},
           "b": {"vals": [21, 22, 23, 24, 25], "col": "D", "event": ("Pickup", "2026-12-23", "09:30"), "people": people(26, 4) + people(40, 6)},
           "win": {"tag": "s", "sums": [(234, "+", 567), (89, "*", 7), (2000, "-", 1), (169, "/", 13)]}},
}


def office_a(s):
    evs = " and ".join(f"'{t}' on {d} at {h}" for t, d, h in s["events"])
    return (f"Do these in order. 1) In the CRM, add these contacts: {fmt(s['people'])}. 2) In the Calendar, add the events {evs}. "
            f"3) Read the Invoice 1042 email in Mail and enter its total (just the number) in Sheet cell {s['cell']}.")


def office_b(s):
    col, vals = s["col"], s["vals"]
    cells = ", ".join(f"{v} in {col}{i + 1}" for i, v in enumerate(vals))
    t, d, h = s["event"]
    return (f"Do these in order. 1) In the Sheet, enter {cells}, and the formula =SUM({col}1:{col}{len(vals)}) in "
            f"{col}{len(vals) + 1}. 2) In Files, move report.txt from Inbox to Archive. 3) Read the Delivery window email "
            f"in Mail, then add a Calendar event '{t}' on {d} at {h}. 4) In the CRM, add these contacts: {fmt(s['people'])}.")


def desk(s):
    words = {"+": "plus", "*": "times", "-": "minus", "/": "divided by"}
    sums = ", then ".join(f"{a} {words[op]} {b}" for a, op, b in s["sums"])
    tag = s["tag"]
    return (f"Open Notepad, type the text Mirx long task {tag}, and save the file as {RUNS / f'long_{tag}.txt'}. "
            f"Then open Calculator and compute {sums}.")


PAR = {"pl-a": office_a(SPEC[False]["a"]), "pl-b": office_b(SPEC[False]["b"]), "pl-win": desk(SPEC[False]["win"])}
SEQ = {"pl-a": office_a(SPEC[True]["a"]), "pl-b": office_b(SPEC[True]["b"]), "pl-win": desk(SPEC[True]["win"])}


def office_state():
    import json
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{OPORT}/api/state", headers={"X-Checker-Token": "practice-office-checker"})
    with urllib.request.urlopen(req, timeout=5) as r:
        return json.loads(r.read().decode())


def office_reset():
    import urllib.request
    urllib.request.urlopen(urllib.request.Request(f"http://127.0.0.1:{OPORT}/api/reset", method="POST", data=b"",
                           headers={"X-Checker-Token": "practice-office-checker"}), timeout=5).read()


def verify(name, seq: bool) -> bool:
    """Check true state, not just the runner's own 'done'. (Calculator results are not checked.)"""
    spec = SPEC[seq]
    if name == "pl-win":
        f = RUNS / f"long_{spec['win']['tag']}.txt"
        return f.exists() and f"long task {spec['win']['tag']}" in f.read_text(encoding="utf-8", errors="replace")
    s = office_state()
    names = {c["name"] for c in s["crm"]["contacts"]}
    titles = {e["title"] for e in s["calendar"]["events"]}
    cells = {k: str(v.get("raw", v) if isinstance(v, dict) else v) for k, v in s["sheet"]["cells"].items()}
    if name == "pl-a":
        a = spec["a"]
        return ({n for n, _, _ in a["people"]} <= names and {t for t, _, _ in a["events"]} <= titles
                and "480" in cells.get(a["cell"], ""))
    b = spec["b"]
    col, vals = b["col"], b["vals"]
    return (all(cells.get(f"{col}{i + 1}", "").strip() == str(v) for i, v in enumerate(vals))
            and "SUM" in cells.get(f"{col}{len(vals) + 1}", "").upper()
            and "report.txt" in s["files"]["folders"]["Archive"] and b["event"][0] in titles
            and {n for n, _, _ in b["people"]} <= names)


def run(api, ids, jobs, timeout=600.0):
    """Submit jobs together; return (total wall, {name: (own wall, status)})."""
    t0 = time.perf_counter()
    tid = {name: api("POST", "/api/tasks", {"machine": ids[name], "intent": i})["id"] for name, i in jobs.items()}
    out = {}
    while len(out) < len(tid) and time.perf_counter() - t0 < timeout:
        status = {t["id"]: t["status"] for t in api("GET", "/api/tasks?limit=50")}
        for name, t in tid.items():
            if name not in out and status.get(t) in ("done", "blocked", "failed"):
                out[name] = (time.perf_counter() - t0, status[t])
        time.sleep(0.25)
    for name in tid:
        out.setdefault(name, (time.perf_counter() - t0, "timeout"))
    return time.perf_counter() - t0, out


def main() -> int:
    load_dotenv()
    token = fleet_token()
    env = dict(os.environ, FLEET_TOKEN=token)
    db = RUNS / f"parallel_long_{DPORT}.sqlite3"
    for f in (db, Path(f"{db}-wal"), Path(f"{db}-shm")):
        if f.exists():
            f.unlink()
    for n in ("pl-a", "pl-b", "pl-win"):          # fresh skills: replay must not short-circuit the timing
        (RUNS / f"skills_{n}.json").unlink(missing_ok=True)
    procs, flags = [], []
    try:
        procs.append(subprocess.Popen([PY, "-m", "mirx.server.dispatcher", "--port", str(DPORT), "--db", str(db)], env=env))
        procs.append(subprocess.Popen([PY, "-m", "mirx.server.practice", "--port", str(OPORT)], env=env))
        wait_http(f"http://127.0.0.1:{DPORT}/health")
        wait_http(f"http://127.0.0.1:{OPORT}/")
        url = f"http://127.0.0.1:{DPORT}"
        for name, kind in (("pl-a", "browser"), ("pl-b", "browser"), ("pl-win", "windows")):
            flag = RUNS / f"stop_{name}_{DPORT}.flag"
            flag.unlink(missing_ok=True)
            flags.append(flag)
            procs.append(subprocess.Popen([PY, "-m", "mirx.agent_runner", "--agent", kind, "--name", name, "--url", url,
                                           "--office-url", f"http://127.0.0.1:{OPORT}", "--stop-file", str(flag)], env=env))
        api = Api(url, token)
        ids = {}
        for _ in range(300):
            ids = {m["name"]: m["id"] for m in api("GET", "/api/machines")}
            if len(ids) >= 3:
                break
            time.sleep(0.2)
        # warm-up so Chromium launch is not counted
        run(api, ids, {"pl-a": "scroll down", "pl-b": "scroll down"}, timeout=60)

        par_wall, par = run(api, ids, PAR)
        par = {n: (w, st, verify(n, False)) for n, (w, st) in par.items()}
        office_reset()      # same starting state for the sequential set
        time.sleep(1.0)
        seq_wall, seq = 0.0, {}
        for name, intent in SEQ.items():
            w, r = run(api, ids, {name: intent})
            seq_wall += w
            seq.update({n: (w2, st, verify(n, True)) for n, (w2, st) in r.items()})
            time.sleep(0.5)

        rows = [f"| {n} | {PAR[n][:70]}... | {par[n][0]:.1f} ({par[n][1]}, state {'ok' if par[n][2] else 'wrong'}) | {seq[n][0]:.1f} ({seq[n][1]}, state {'ok' if seq[n][2] else 'wrong'}) |" for n in PAR]
        ok_par = sum(1 for v in par.values() if v[2])
        ok_seq = sum(1 for v in seq.values() if v[2])
        text = "\n".join([
            "## Run (Practice Office + Notepad/Calculator on this laptop)", "",
            "Command: `.venv\\Scripts\\python.exe scripts\\parallel_long.py`  ",
            f"Run at: {time.strftime('%Y-%m-%d %H:%M:%S')}. Model requested: `auto`. Runners: 2 browser sessions "
            "(separate fresh profiles) + 1 Windows runner on one laptop. The sequential set uses the same task shapes "
            "with different values so skill replay cannot short-circuit.", "",
            "| runner | task (parallel set) | own wall in parallel, s (status) | own wall in sequence, s (status) |",
            "| --- | --- | --- | --- |", *rows, "", "Full intents: " + " / ".join(f"`{PAR[n]}`" for n in PAR), "",
            f"**3 in parallel: {par_wall:.1f} s ({ok_par}/3 verified by true state). 3 in sequence: {seq_wall:.1f} s ({ok_seq}/3 verified). "
            f"Speed-up {seq_wall / par_wall:.2f}x.** Tasks under 30 s on their own are reported as measured.", "",
        ])
        results = ROOT / "docs" / "RESULTS.md"
        old = results.read_text(encoding="utf-8")
        marker = "\n---\n\n# Parallel long tasks\n"
        if marker not in old:                    # each run is appended: every run is reported
            old = old.rstrip() + marker
        results.write_text(old.rstrip() + "\n\n" + text, encoding="utf-8")
        print(text)
    finally:
        for f in flags:
            f.write_text("stop")
        deadline = time.time() + 25
        for p in procs[2:]:
            while p.poll() is None and time.time() < deadline:
                time.sleep(0.2)
        for p in procs:
            if p.poll() is None:
                subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
        for f in flags:
            f.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
