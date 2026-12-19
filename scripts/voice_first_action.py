"""Time to first action FROM THE END OF SPEECH (Franco's target: under 1 second), measured end to end.

    .venv\\Scripts\\python.exe scripts\\voice_first_action.py [--runs 10] [--port 8820]

Starts its own dispatcher + Practice Office on 127.0.0.1 and a real browser runner (live `auto`), opens the
cockpit in a fresh headless Chromium at 390 px with a SCRIPTED speech recognizer (the real microphone is
Franco's to try), switches **Live voice** on, and for each run emits the final transcript of a spoken task
("In the Sheet, enter N in cell C3."). The moment the cockpit receives the final transcript is
`t_end_of_speech` (recorded in the page as Date.now()); the dispatcher's ledger gives `t_first_action`
(after the first command was carried out). Time = t_first_action - t_end_of_speech. Prints median and p90
in ms with the success rate and writes the table to docs/RESULTS.md.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import subprocess
import sys
import threading
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from mirx.env import fleet_token, load_dotenv  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402

FAKE_SR = """
window.webkitSpeechRecognition = class {
  start() { window.__rec = this; }
  stop() { this.onend && this.onend(); }
};
window.SpeechRecognition = window.webkitSpeechRecognition;
window.__emit = function (results) {
  window.__emitTime = Date.now();
  window.__rec.onresult({results: results.map(function (r) {
    var a = [ {transcript: r.t} ]; a.isFinal = !!r.final; return a;
  })});
};
"""


def free_port(start: int) -> int:
    import socket
    for port in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    raise RuntimeError("no free port")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=10)
    ap.add_argument("--port", type=int, default=8820)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--eager", action="store_true",
                    help="part B1: the scripted recogniser also emits interim partials on a stated timeline "
                         "(partial 1 at -1.50 s, the full sentence as an interim at -1.20 s, final at 0)")
    ap.add_argument("--section", default=None)
    args = ap.parse_args()
    load_dotenv()
    token = fleet_token()
    dport, oport = free_port(args.port), free_port(args.port + 1)
    url, office = f"http://127.0.0.1:{dport}", f"http://127.0.0.1:{oport}"
    runs = ROOT / "runs" / "voice_first_action"
    shutil.rmtree(runs, ignore_errors=True)
    runs.mkdir(parents=True, exist_ok=True)
    db = runs / "dispatcher.sqlite3"
    env = dict(os.environ, FLEET_TOKEN=token, PYTHONPATH=str(ROOT / "src"))
    env.pop("MIRX_LIVE", None)
    H = {"X-Fleet-Token": token, "Content-Type": "application/json"}
    CHECKER = {"X-Checker-Token": "practice-office-checker"}

    def http(method: str, u: str, body: dict | None = None, headers: dict | None = None):
        req = urllib.request.Request(u, method=method, data=json.dumps(body).encode() if body is not None else None,
                                     headers=headers or H)
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode() or "{}")

    procs, stop_file = [], runs / "stop_runner"
    try:
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.dispatcher", "--port", str(dport),
                                       "--db", str(db)], env=env))
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.server.practice", "--port", str(oport)], env=env))
        time.sleep(1.5)
        procs.append(subprocess.Popen([sys.executable, "-m", "mirx.agent_runner", "--agent", "browser", "--name",
                                       "voice-box", "--url", url, "--office-url", office, "--runs-dir", str(runs),
                                       "--stop-file", str(stop_file)], env=env))
        for _ in range(200):
            if any(m["name"] == "voice-box" and m["online"] for m in http("GET", url + "/api/machines")):
                break
            time.sleep(0.1)
        from playwright.sync_api import sync_playwright
        records = []
        with sync_playwright() as pw:
            br = pw.chromium.launch()
            page = br.new_page(viewport={"width": 390, "height": 844})
            page.add_init_script(FAKE_SR)
            page.goto(f"{url}/?token={token}", wait_until="domcontentloaded")
            page.wait_for_selector(".machine", timeout=10000)
            page.check("#liveVoice")
            for i in range(args.runs):
                http("POST", office + "/api/reset", headers=CHECKER)
                intent = f"In the Sheet, enter {i + 3} in cell C3."
                page.click("#micBtn")
                if args.eager:
                    # stated timeline: partial 1 ("In the", two words: no prepare) at -1.50 s, the full sentence as
                    # an interim at -1.20 s, final at 0 (the prepare timer fires 300 ms after it, at -0.90 s)
                    page.evaluate("__emit([{t: 'In the', final: false}])")
                    page.wait_for_timeout(300)
                    page.evaluate("t => __emit([{t: t, final: false}])", intent)
                    page.wait_for_timeout(1200)
                page.evaluate("t => __emit([{t: t, final: true}])", intent)
                t_speech = page.evaluate("window.__emitTime") / 1000.0
                tid = None
                end = time.time() + 30
                while time.time() < end and tid is None:
                    rows = http("GET", url + "/api/tasks")
                    hit = next((t for t in rows if t["intent"] == intent), None)
                    if hit:
                        tid = hit["id"]
                        break
                    time.sleep(0.02)
                status = "queued"
                end = time.time() + 60
                while time.time() < end:
                    row = next((t for t in http("GET", url + "/api/tasks") if t["id"] == tid), None)
                    if row and row["status"] in ("done", "blocked"):
                        status = row["status"]
                        break
                    time.sleep(0.05)
                led = [r for r in http("GET", url + "/api/ledger?limit=500") if r.get("task_id") == tid]
                t_action = None
                for r in led:
                    tm = r.get("timing") or {}
                    if tm.get("t_first_action"):
                        t_action = tm["t_first_action"]
                notes = [r.get("note") for r in led]
                used = "prepared_used" in notes
                discarded = "prepared_discarded" in notes
                state = http("GET", office + "/api/state", headers=CHECKER)
                ok = bool(status == "done" and state["sheet"]["cells"].get("C3") == str(i + 3))
                ms = (t_action - t_speech) * 1000 if t_action else None
                records.append({"intent": intent, "status": status, "ok": ok, "ms": ms,
                                "used": used, "discarded": discarded})
                if ms is not None:
                    print(f"  {i + 1}/{args.runs} {status:7} ok={ok} end-of-speech -> first action = {ms:.0f} ms", flush=True)
                else:
                    print(f"  {i + 1}/{args.runs} {status:7} ok={ok} no first action (prepared used={used} discarded={discarded})",
                          flush=True)
                time.sleep(0.4)
            page.wait_for_timeout(800)
            shown = page.inner_text("#tasks") if page.query_selector("#tasks") else ""
            print("cockpit shows first-action time on the task row:", "first action" in shown)
            br.close()
        good = [r["ms"] for r in records if r["ok"] and r["ms"] is not None]
        med = statistics.median(good) if good else None
        p90 = sorted(good)[min(len(good) - 1, int(round(0.9 * (len(good) - 1))))] if good else None
        used_n = sum(1 for r in records if r["used"])
        wasted_n = sum(1 for r in records if r["discarded"])
        cond = ("with eager start (part B1): interim partials at -1.50 s and the full sentence as an interim at -1.20 s, "
                "final at 0 (the prepare timer fires at -0.90 s)"
                if args.eager else "without eager start (final transcript only, no partials)")
        section = args.section or ("Time to first action from the end of speech (voice, "
                                   + ("eager start B1)" if args.eager else "no eager start)"))
        body = "\n".join([
                f"Command: `.venv\\Scripts\\python.exe scripts\\voice_first_action.py --runs {args.runs}"
                + (" --eager" if args.eager else "") + f"` on the Windows laptop, "
                f"{date.today().isoformat()}, live `auto`. Scripted speech recognizer in the cockpit (Live voice on; the real "
                f"microphone is Franco's to try); {cond}. Each run: the final transcript of `In the Sheet, enter N in cell C3.` "
                f"arrives in the cockpit (t_end_of_speech, recorded in the page) and the cockpit sends the task at once; "
                f"t_first_action comes from the dispatcher ledger. Time = t_first_action - t_end_of_speech.", "",
                "| Success | Runs | Median ms | p90 ms | Prepares used | Calls wasted (discarded) | Target |",
                "| --- | --- | --- | --- | --- | --- | --- |",
                f"| {sum(r['ok'] for r in records)}/{len(records)} | {len(good)} measured | "
                + (f"{med:.0f} | {p90:.0f} | " if good else "not measured | not measured | ")
                + f"{used_n}/{len(records)} | {wasted_n} | under 1000 ms |"])
        print("\n" + body)
        if not args.no_write:
            write_section(ROOT / "docs" / "RESULTS.md", section, body)
            print(f"wrote docs/RESULTS.md section {section!r}")
        return 0 if all(r["ok"] for r in records) else 1
    finally:
        stop_file.write_text("stop", encoding="ascii")
        time.sleep(3)
        for p in procs:
            if p.poll() is None:
                p.terminate()
        for p in procs:
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()


if __name__ == "__main__":
    raise SystemExit(main())
