"""Phone lane rung 6: one plain sentence in, through the planner and the phone agent.

Each sentence goes through the same path the cockpit uses: the Nexus `auto` text planner
(`mirx.planner.make_planner`) writes commands, the executor gates them, and the phone agent
(`IPhoneMirrorSession`, local OCR observation) carries them out on the real iPhone. No hand-written
steps. After each run the phone is checked and left as found.

Run: .venv/bin/python scripts/mac/phone_rung6.py --allow-iphone-mirror [--chore all|timer|calc|weather] [--runs 3]
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

SENTENCES = {
    "timer": "Open Clock, start a 15-minute timer, and then cancel it so no timer is left running.",
    "calc": "Open Calculator and work out 18 percent of 64.50; say the answer in the done line.",
    "weather": "Open Weather and tell me in one line tomorrow's high and chance of rain for the city shown.",
}


def weather_answer(text: str) -> bool:
    """True when a weather answer names a high temperature and a chance of rain, for any city or day
    (the forecast of the machine's own city changes every day, so no fixed number is required)."""
    low = (text or "").lower()
    if not low:
        return False
    has_temp = bool(re.search(r"\bhigh\b[^.\n]{0,24}\d{1,3}|\b\d{1,3}\s*°\s*f\b|\b\d{1,3}\s*°", low))
    has_chance = bool(re.search(r"\b\d{1,3}\s*%|\bchance of (rain|precipitation)", low))
    return has_temp and has_chance


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-iphone-mirror", action="store_true")
    ap.add_argument("--chore", default="all", choices=["all", "timer", "calc", "weather"])
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()
    if not args.allow_iphone_mirror:
        print("refused: pass --allow-iphone-mirror to run this check.")
        return 2
    from mirx.env import load_dotenv
    load_dotenv()
    from mirx.agents import mac_ax as AX
    from mirx.agents import mac_iphone as I
    from mirx.agents import mac_ocr as OCR
    from mirx.commands import Command
    from mirx.executor import run_task
    from mirx.ledger import Ledger, read
    from mirx.planner import make_planner
    from mirx.policy import Policy
    from mirx.router import Router

    backend = AX.PyObjCBackend()
    wins = I.owned_iphone_windows(backend.cg_windows(), backend.bundle_id)
    if not wins:
        print("FAIL: no iPhone Mirroring window found")
        print("Result: FAIL")
        return 1
    w = I.pick_phone_window(wins, capturable=backend.capture_window)
    if w is None:
        print("FAIL: the mirrored phone window cannot be captured")
        print("Result: FAIL")
        return 1
    wid, pid = int(w["id"]), int(w["pid"])
    end = time.time() + 1.5
    while time.time() < end and backend.front_pid() != pid:
        backend.activate(pid)
        time.sleep(0.05)
    if backend.front_pid() != pid:
        print("FAIL: iPhone Mirroring is not the front app")
        print("Result: FAIL")
        return 1

    from mirx.blackbox import Blackbox
    bb = Blackbox("phone_rung6 " + args.chore, source="script", target="phone")
    ledger_path = ROOT / "runs" / "phone_rung6.jsonl"
    ledger = Ledger(ledger_path, machine="mac")
    from mirx.blackbox import attach_ledger
    attach_ledger(ledger, bb)
    router = Router(ledger)
    policy = Policy.load()
    watch = ROOT / "runs" / "phone_watch"
    watch.mkdir(parents=True, exist_ok=True)

    def save(name, png):
        if png:
            (watch / f"{time.strftime('%H%M%S')}_rung6_{name}.png").write_bytes(png)

    def read_screen():
        return OCR.ocr_items(backend.capture_window(wid))

    session = I.IPhoneMirrorSession(backend, router=router, allow_iphone_mirror=True, confirmed=True)
    session.discover()
    session.last_window = wid

    def home():
        session.act(Command("press", "home", None, "press home"))
        time.sleep(0.25)
        session.act(Command("press", "home", None, "press home"))
        time.sleep(0.35)

    def cleanup():
        """Leave the phone as found whatever the planner did: cancel a running timer, close a
        Weather detail, clear the Calculator, return to the Home Screen."""
        try:
            items = read_screen()
            low = " ".join(it["text"].lower() for it in items)
            if "chance of precipitation" in low or "chance:" in low:
                session.click(44.0, 139.0)
                time.sleep(0.5)
                home()
                items = read_screen()
                low = " ".join(it["text"].lower() for it in items)
            if any(re.match(r"^\d+\s*m(in)?$", it["text"].strip(), re.I) for it in items if it["y"] < 0.09 * 936):
                session.act(Command("open", "Clock", None, 'open "Clock"'))
                time.sleep(0.4)
                for it in read_screen():
                    if it["text"] == "Timers" and it["y"] > 0.85 * 936:
                        session.click(it["x"] + it["w"] / 2, it["y"] + it["h"] / 2)
                        time.sleep(0.6)
                        break
                for it in read_screen():
                    if re.match(r"^\d\d:\d\d$", it["text"]) and it["y"] < 0.45 * 936:
                        session.click(212.0, it["y"] + it["h"] / 2)
                        time.sleep(0.6)
                        break
                if any("Label" in it["text"] for it in read_screen()) and any("Sound" in it["text"] for it in read_screen()):
                    session.click(62.0, 658.0)
                    time.sleep(0.7)
        except Exception:  # noqa: BLE001 - cleanup is best effort, reported by the next check
            pass
        try:
            home()
        except Exception:  # noqa: BLE001
            pass

    def check(chore: str, summary: str, out: dict) -> tuple[bool, str]:
        low = (summary or "").lower()
        if not out.get("success"):
            return False, f"planner stopped: {out.get('blocked') or 'no done line'}"
        items = read_screen()
        text = " ".join(it["text"].lower() for it in items)
        if chore == "timer":
            running = any(re.match(r"^\d\d:\d\d$", it["text"]) and it["y"] < 0.45 * 936 for it in items)
            status_timer = any(re.match(r"^\d+\s*m(in)?$", it["text"].strip(), re.I) for it in items if it["y"] < 0.09 * 936)
            ok = not running and not status_timer
            return ok, ("timer cancelled" if ok else "a timer is still running")
        if chore == "calc":
            ok = "11.61" in low or "11.61" in text
            return ok, ("answer 11.61" if ok else f"answer not in summary ({summary[:80]!r})")
        if chore == "weather":
            ok = weather_answer(summary) or weather_answer(text)
            return ok, (summary[:120] if ok else f"weather line not read ({summary[:80]!r})")
        return False, "unknown chore"

    chores = list(SENTENCES) if args.chore == "all" else [args.chore]
    ok_all = True
    for chore in chores:
        hits = 0
        for run in range(1, args.runs + 1):
            cleanup()
            n0 = len(read(ledger_path)) if ledger_path.exists() else 0
            t0 = time.time()
            timing: dict = {}
            try:
                out = run_task(SENTENCES[chore], session, make_planner(router, task_id=f"r6_{chore}_{run}"),
                               policy, ledger, approve=lambda cmd, rule: True, dry_run=False,
                               task_id=f"r6_{chore}_{run}", max_steps=30, timing=timing, t_submit=t0)
            except Exception as exc:  # noqa: BLE001
                out = {"success": False, "blocked": f"{type(exc).__name__}: {exc}", "executed": []}
            total = time.time() - t0
            rows = read(ledger_path)[n0:]
            model_calls = sum(1 for r in rows if r.get("kind") in ("plan", "decide", "extract", "strategy"))
            first_action = (timing.get("t_first_action") - timing.get("t_submit")) if timing.get("t_first_action") else None
            summary = ""
            for r in rows:
                if r.get("kind") == "gate" and str(r.get("command", "")).startswith("done "):
                    summary = str(r.get("command", ""))[5:].strip().strip('"')
            png = backend.capture_window(wid)
            save(f"{chore}_{run}", png)
            ok, detail = check(chore, summary, out)
            if ok:
                hits += 1
            else:
                ok_all = False
            fa = f"{first_action:.2f} s" if first_action is not None else "n/a"
            print(f"{'PASS' if ok else 'FAIL'}: {chore} run {run} (first action {fa}, total {total:.2f} s, "
                  f"model calls {model_calls}): {detail}")
        print(f"{chore}: {hits}/{args.runs}")
        if hits < args.runs:
            ok_all = False
    cleanup()
    bb.finish(bool(ok_all), "script run")
    print("Result: PASS" if ok_all else "Result: FAIL")
    print(f"Run id: {bb.run_id}")
    return 0 if ok_all else 1


if __name__ == "__main__":
    raise SystemExit(main())
