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
from fleetdive.env import fleet_token, load_dotenv  # noqa: E402
from parallel_fleet import Api, wait_http  # noqa: E402

PY = str(ROOT / ".venv" / "Scripts" / "python.exe")
DPORT, OPORT = 8791, 8792
RUNS = ROOT / "runs"


def office_a(people, events, cell):
    ppl = "; ".join(f"{n} ({n.split()[0].lower()}@{c.lower()}.test, company {c}, phone {p})" for n, c, p in people)
    evs = " and ".join(f"'{t}' on {d} at {h}" for t, d, h in events)
    return (f"Do these in order. 1) In the CRM, add these contacts: {ppl}. 2) In the Calendar, add the events {evs}. "
            f"3) Read the Invoice 1042 email in Mail and enter its total (just the number) in Sheet cell {cell}.")


def office_b(vals, col, fname, event, contacts):
    cells = ", ".join(f"{v} in {col}{i + 1}" for i, v in enumerate(vals))
    t, d, h = event
    ppl = "; ".join(f"{n} ({n.split()[0].lower()}@{c.lower()}.test, company {c}, phone {p})" for n, c, p in contacts)
    return (f"Do these in order. 1) In the Sheet, enter {cells}, and the formula =SUM({col}1:{col}{len(vals)}) in "
            f"{col}{len(vals) + 1}. 2) In Files, move {fname} from Inbox to Archive. 3) Read the Delivery window email "
            f"in Mail, then add a Calendar event '{t}' on {d} at {h}. 4) In the CRM, add these contacts: {ppl}.")


def desk(tag, a, b, c, d):
    return (f"Open Notepad, type the text Fleetdive long task {tag}, and save the file as {RUNS / f'long_{tag}.txt'}. "
            f"Then open Calculator and compute {a} + {b}, then compute {c} times {d}.")


PAR = {"pl-a": office_a([("Ann Lee", "Acme", "555-0101"), ("Bo Ng", "Beta", "555-0102"), ("Cy Ode", "Core", "555-0103"), ("Gil Ray", "Gamma", "555-0104"), ("Hu Pak", "Helix", "555-0105"), ("Ike Bo", "Iota", "555-0106"), ("Jan Wu", "Jolt", "555-0107")],
                            [("Ann kickoff", "2026-12-21", "10:00"), ("Bo review", "2026-12-22", "14:00"), ("Cy demo", "2026-12-28", "16:00")], "A1"),
       "pl-b": office_b([5, 6, 7, 8, 9], "C", "report.txt", ("Delivery", "2026-12-22", "09:00"),
                      [("Kai Moe", "Kite", "555-0301"), ("Lu Ono", "Lime", "555-0302"), ("Max Ito", "Mesa", "555-0303"), ("Nia Om", "Nest", "555-0304"), ("Ola Ek", "Opal", "555-0305")]),
       "pl-win": desk("p", 123, 456, 78, 9)}
SEQ = {"pl-a": office_a([("Di Fox", "Delta", "555-0201"), ("Ed Ma", "Echo", "555-0202"), ("Flo Yu", "Fern", "555-0203"), ("Ida Cho", "Iris", "555-0204"), ("Jo Kim", "Jade", "555-0205"), ("Kip Ra", "Kelp", "555-0206"), ("Lia Vu", "Loft", "555-0207")],
                            [("Di kickoff", "2026-12-23", "11:00"), ("Ed review", "2026-12-24", "15:00"), ("Flo demo", "2026-12-29", "16:30")], "A2"),
       "pl-b": office_b([11, 12, 13, 14, 15], "D", "report.txt", ("Pickup", "2026-12-23", "09:30"),
                      [("Ned Poe", "Nova", "555-0401"), ("Oz Lin", "Onyx", "555-0402"), ("Pia Sol", "Pine", "555-0403"), ("Quin Ha", "Quay", "555-0404"), ("Rae Su", "Rook", "555-0405")]),
       "pl-win": desk("s", 234, 567, 89, 7)}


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
    """Check true state, not just the runner's own 'done'."""
    if name == "pl-win":
        f = RUNS / f"long_{'s' if seq else 'p'}.txt"
        return f.exists() and f"long task {'s' if seq else 'p'}" in f.read_text(encoding="utf-8", errors="replace")
    s = office_state()
    names = {c["name"] for c in s["crm"]["contacts"]}
    titles = {e["title"]: e for e in s["calendar"]["events"]}
    cells = {k: str(v.get("raw", v) if isinstance(v, dict) else v) for k, v in s["sheet"]["cells"].items()}
    archive = s["files"]["folders"]["Archive"]
    if name == "pl-a":
        want = ({"Di Fox", "Ed Ma", "Flo Yu", "Ida Cho", "Jo Kim", "Kip Ra", "Lia Vu"}, {"Di kickoff", "Ed review", "Flo demo"}, "A2") if seq else \
               ({"Ann Lee", "Bo Ng", "Cy Ode", "Gil Ray", "Hu Pak", "Ike Bo", "Jan Wu"}, {"Ann kickoff", "Bo review", "Cy demo"}, "A1")
        return want[0] <= names and want[1] <= set(titles) and "480" in cells.get(want[2], "")
    col, n0, fname, ev, who = ("D", 11, "report.txt", "Pickup", "Rae Su") if seq else ("C", 5, "report.txt", "Delivery", "Ola Ek")
    return (all(cells.get(f"{col}{i + 1}", "").strip() == str(n0 + i) for i in range(5))
            and "SUM" in cells.get(f"{col}6", "").upper() and fname in archive and ev in titles and who in names)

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
        procs.append(subprocess.Popen([PY, "-m", "fleetdive.server.dispatcher", "--port", str(DPORT), "--db", str(db)], env=env))
        procs.append(subprocess.Popen([PY, "-m", "fleetdive.server.practice", "--port", str(OPORT)], env=env))
        wait_http(f"http://127.0.0.1:{DPORT}/health")
        wait_http(f"http://127.0.0.1:{OPORT}/")
        url = f"http://127.0.0.1:{DPORT}"
        for name, kind in (("pl-a", "browser"), ("pl-b", "browser"), ("pl-win", "windows")):
            flag = RUNS / f"stop_{name}_{DPORT}.flag"
            flag.unlink(missing_ok=True)
            flags.append(flag)
            procs.append(subprocess.Popen([PY, "-m", "fleetdive.agent_runner", "--agent", kind, "--name", name, "--url", url,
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
