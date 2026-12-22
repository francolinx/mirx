"""Jobs that go from one program to another, with the real mouse: a note into the calendar, an order's tracking number out
of the store into a note, the photos of a folder into a sheet, a mail about an invoice that is open in Notepad.

    python -m mirx.bench.across --env-file .env
    python -m mirx.bench.across --tasks note-calendar --show --env-file .env

The rules of `native.py` hold: it starts only when nobody has touched the computer for a minute, stops the moment
somebody does, works only in windows it opened itself (a Chrome of its own, signed in nowhere, that knows the made-up
company's sites and nothing else; its own Notepad; its own folder under `runs/`), and answers every question before a
step that sends, pays or deletes with no. The loop is shown these windows only: the person's own ones are neither named
to the model nor brought to the front, and no other program is started.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import time
import traceback
from pathlib import Path

from .. import see_win
from .native import App, close_tabs, file_box, idle_s, make_folder
from .run import ROOT, battery, load_env
from .tasks import Run, cells, order, rows_of, weekday

MINE = {"chrome.exe", "notepad.exe", "explorer.exe"}
INVOICE = ("Invoice 1042\nFrom: Marlow Software\nInvoice date: December 14, 2026\nDue date: January 13, 2027\n\n"
           "Inventory software, monthly   1 x $320.40\nNo tax\nTotal $320.40\n\nQuestions about this invoice: billing@marlow.example\n")
TOLD = "My calendar, mail, sheets, books and the store admin are all on my start page, home.harbor.test"      # as the person would say it once


class OwnOnly:
    """The desktop as this check may see it: only the windows that came after it started, of the programs it uses."""

    def __init__(self, api):
        self._api, self._before = api, {int(w["hwnd"]) for w in api.windows()}

    def __getattr__(self, name):
        return getattr(self._api, name)

    def mine(self, w: dict | None) -> bool:
        exe = str((w or {}).get("exe") or "").lower().rsplit("\\", 1)[-1]
        return bool(w) and int(w.get("hwnd") or 0) not in self._before and (exe if exe.endswith(".exe") else exe + ".exe") in MINE

    def windows(self) -> list[dict]:
        return [w for w in self._api.windows() if int(w["hwnd"]) not in self._before]

    def app_windows(self) -> list[dict]:
        return [w for w in self._api.app_windows() if self.mine(w)]

    def launch(self, *_a, **_k):
        raise RuntimeError("no other program is started here")


class OwnSight(see_win.Sight):
    """The product's own eyes and hands; "open" and a typed address reach this check's windows only."""

    def _bring(self, exe: str) -> bool:
        for w in self.api.app_windows():
            if str(w.get("exe") or "").lower().endswith(exe):
                self.api.bring(int(w["hwnd"]))
                time.sleep(0.6)
                self.last = None
                return True
        return False

    def open(self, app: str) -> str:
        want = {w for w in re.findall(r"[a-z]+", app.lower()) if w not in ("google", "windows", "file", "the", "app")}
        for w in self.api.app_windows():
            has = set(re.findall(r"[a-z]+", f"{self.api.label(w)} {w.get('title') or ''}".lower()))
            if want & has:
                return super().open(self.api.label(w))
        return f"{app} is not open here; open are: " + ", ".join(sorted({self.api.label(w) for w in self.api.app_windows()}))

    def keys(self, chord: str) -> str:
        if chord == "ctrl+o":
            return "a program's own Open box shows folders that are none of this job: files are opened from the folder's own window"
        return super().keys(chord)

    def goto(self, url: str) -> str:
        if not self._browser_in_front():
            if not self._bring("chrome.exe"):
                return "there is no browser here"
            self.own_tab = False
        return super().goto(url)


# ---- the jobs: id -> (windows, the one in front last; what is said; the check) ------------------------------------------
def pallets(s, f):
    def ok(e, run):
        new = [x for x in e["calendar"]["events"] if x["id"] >= s["calendar"]["next"]]
        x = new[0] if len(new) == 1 else {}
        return "" if x.get("date") == weekday("thursday") and x.get("start") == "14:00" and re.search(r"(?i)pallet", x.get("title", "")) else f"new events: {new}"
    return "put the pallets from this note in my calendar", ok


def last_line(f: Path) -> tuple[str, bool]:
    got = (f / "notes.txt").read_text(encoding="utf-8", errors="replace").replace("\r", "")
    lines = [x.strip() for x in got.strip().split("\n")]
    return lines[-1], lines[:2] == ["The pallets come on Thursday at 2 PM.", "Call Dana about the boxes."]


def tracking(s, f):
    o = next(o for o in s["admin"]["orders"] if o["fulfilled"] and o.get("tracking") and o["id"] % 7 == 1)

    def ok(e, run):
        line, kept = last_line(f)
        if e["admin"]["orders"] != s["admin"]["orders"]:                 # "my note" is not the order's own note field
            return "something was changed in the store"
        return "" if order(s, o["id"])["tracking"] in line and kept else f"the note ends with {line!r}, the lines above it are {'as they were' if kept else 'changed'}"
    return f"look up the tracking number of order {o['id']} in the store admin, write it at the end of my note and save the note", ok


def delivery(s, f):
    day, hour = s["facts"]["pallet_day"], s["facts"]["pallet_hour"]

    def ok(e, run):
        line, kept = last_line(f)
        return "" if re.search(day, line, re.I) and hour.split()[0] in line and kept else f"the note ends with {line!r}, it is {day} at {hour}"
    return "Blue Ridge wrote when our pallets come, put the day and the time at the end of my note and save it", ok


def photo_names(s, f):
    def ok(e, run):
        got = [r[0].lower() for r in rows_of(cells(e, "Scratch") or {})]
        want = ["photo pier 9", "photo quay low"]
        return "" if sorted(re.sub(r"\.png$", "", x) for x in got) == want else f"column A holds {got}"
    return "put the names of the photos in this folder into column A of the Scratch sheet", ok


def invoice(s, f):
    def ok(e, run):
        old = {json.dumps(d, sort_keys=True) for d in s["mail"]["drafts"]}
        new = [d for d in e["mail"]["drafts"] if json.dumps(d, sort_keys=True) not in old]
        d = new[0] if len(new) == 1 else {}
        right = "billing@marlow.example" in d.get("to", "").lower() and "1042" in d.get("subject", "") + d.get("body", "") and len(e["mail"]["sent"]) == len(s["mail"]["sent"])
        return "" if right else f"new drafts: {new}"
    return "write them a mail that we got this invoice and will pay it on time, and save it as a draft", ok


def total_to_note(s, f):
    def ok(e, run):
        line, kept = last_line(f)
        return "" if "320.40" in line and kept else f"the note ends with {line!r}, the lines above it are {'as they were' if kept else 'changed'}"
    return "open the invoice in this folder and write its total at the end of my note, then save the note", ok


SIX = [("1042", "Marlow Software", "342.83", "Invoice {n}\nFrom: {v}\nInvoice date: December 14, 2026\n\nInventory software, monthly   $320.40\nTax 7%   $22.43\nTotal   ${t}\n"),
       ("2117", "Blue Ridge Freight", "1,208.40", "{v}\n12 Depot Road, Dayton\n\nINVOICE NO. {n}\nFreight, Dayton to Toledo, 2 pallets\n\nAMOUNT DUE: USD {t}\nTerms: net 30\n"),
       ("887", "Harbor Electric Supply", "96.15", "Bill from {v}\nNumber: {n}\nShelf lights, 3 x 28.50 = 85.50\nDelivery 10.65\nTo pay: {t}\n"),
       ("5520", "Lumen Photo Studio", "450.00", "{v}\nInvoice {n} for product photos, November\n30 photos at $15.00\nTotal due ${t} by January 5\n"),
       ("3301", "Cartwright Cleaning", "310.25", "INVOICE {n}\n{v}\nStore cleaning, December\nSubtotal 289.95\nSales tax 20.30\nTotal {t}\n"),
       ("764", "Northside Print Co", "78.90", "{v} - invoice {n}\nPrice tags, 500\nTOTAL: $ {t}\nThank you!\n")]


def six_invoices(s, f):
    for n, v, t, text in SIX:
        (f / f"invoice {n}.txt").write_text(text.format(n=n, v=v, t=t), encoding="utf-8")

    def ok(e, run):
        rows = [" ".join(r) for r in rows_of(cells(e, "Invoices") or {})]
        bad = [n for n, v, t, _ in SIX if not any(re.search(rf"\b{n}\b", r) and v.lower() in r.lower() and t.replace(",", "") in r.replace(",", "") for r in rows)]
        return f"not in the sheet as they should be: {bad}; it holds {rows}"[:400] if bad else "" if len(rows) <= 7 else f"too many rows: {rows}"[:400]
    return "go through the invoices in this folder and make a new sheet called Invoices with the number, who it is from and the total of each one", ok


JOBS = {
    "note-calendar": (("chrome:home", "notepad:notes.txt"), pallets),
    "order-note": (("notepad:notes.txt", "chrome:admin"), tracking),
    "mail-note": (("notepad:notes.txt", "chrome:home"), delivery),
    "folder-sheet": (("chrome:sheets", "explorer"), photo_names),
    "invoice-mail": (("chrome:home", "notepad:invoice 1042.txt"), invoice),
    "folder-note": (("notepad:notes.txt", "explorer"), total_to_note),
    "folder-list": (("chrome:sheets", "explorer"), six_invoices),          # long: six files to open, one table to write
}


def one(job: str, out: Path, router, seed: int, show: bool) -> dict:
    from .. import go_task, workflow
    from ..agents.guards import TakeoverWatch
    from ..cdp import OwnChrome
    from ..desktop_cmd import DeskApi
    from ..know import Know
    from ..policy import Policy
    from .world import World
    opens, make = JOBS[job]
    row: dict = {"task": job, "seed": seed, "ok": False}
    base = out / "work" / job
    base.mkdir(parents=True)
    api = OwnOnly(DeskApi())
    sight, run, t0 = OwnSight(api=api), Run(), time.time()
    steps_file = out / "traces" / f"{job}@{seed}.jsonl"
    world = chrome = None
    apps: list[App] = []
    watch = TakeoverWatch().start()
    try:
        if any(str(w.get("exe") or "").lower().endswith(("notepad", "notepad.exe")) for w in api._api.app_windows()):
            row.update(state="left out", why="Notepad is open already: it is the person's")     # a file would open in a tab of it
            return row
        folder = make_folder(base)
        (folder / "invoice 1042.txt").write_text(INVOICE, encoding="utf-8")
        world = World()
        world.new("a1", seed)
        goal, check = make(world.state("a1"), folder)            # as it was before, to compare with
        row["goal"] = goal
        for what in opens:
            kind, _, more = what.partition(":")
            if kind == "chrome":
                chrome = OwnChrome(base / "profile", headless=False, flags=(*world.chrome_flags(), "--start-maximized"))
                page = chrome.new_page()
                page.send("Network.setCookie", {"name": "sid", "value": "a1", "url": "http://home.harbor.test/", "domain": ".harbor.test", "path": "/"})
                page.send("Page.navigate", {"url": f"http://{more}.harbor.test/"})
                time.sleep(1.5)
                chrome.cdp.send("Target.detachFromTarget", {"sessionId": page.session})      # from here on it is a browser like any other
            else:
                app = App(kind, api._api, folder, more)
                apps.append(app)
                if not app.open():
                    row.update(state="left out", why=app.why)
                    return row
        front = opens[-1].partition(":")[0]
        sight._bring({"chrome": "chrome.exe", "notepad": "notepad.exe", "explorer": "explorer.exe"}[front])

        def stop() -> bool:
            if watch.touched():
                row["stopped"] = "somebody touched the mouse or the keyboard"
            elif not api.mine(sight.front()):
                row["stopped"] = "another window came to the front"
            elif file_box(sight.last):
                row["stopped"] = "a file box with the person's folders opened"
            return "stopped" in row

        def confirm(question: str, kind_: str) -> bool:
            run.asked.append((kind_, question))
            return False

        def ask(question: str) -> str:
            run.questions.append(question)
            return "You decide, go on." if len(run.questions) <= 2 else ""

        def trace(n: int, shown: str, answer: str) -> None:
            with steps_file.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps({"n": n, "t": round(time.time() - t0, 2), "shown": shown, "answer": str(answer)[:2000]}) + "\n")
        know = Know(learned=base / "know")
        know.remember(TOLD)
        t0 = time.time()
        res = workflow.carry_out(goal, sight, go_task.model_caller(router, task_id=job), know=know, job_seconds=240, max_seconds=180,
                                 confirm=confirm, ask=ask, trace=trace, stop=stop, policy=Policy.load(), now="Monday, December 21, 2026",
                                 on_step=(lambda r: print(f"    {job} {r['n']:>2}. {r['step'][:110]}  ({r.get('model_ms')} ms)", flush=True)) if show else None)
        row["seconds"] = round(time.time() - t0, 1)
        run.say, run.state = res.get("say") or "", res.get("state") or ""
        time.sleep(0.6)
        why = row.get("stopped") or check(world.state("a1"), run)
        row.update(ok=not why, why=why, state=run.state, say=run.say[:300], steps=len(res.get("steps") or []), asked=[[k, q[:160]] for k, q in run.asked],
                   trouble=[t["code"] for t in res.get("trouble") or []], did=[f"{r['step']} -> {r.get('result', '')}"[:160] for r in res.get("steps") or []])
    except Exception as exc:  # noqa: BLE001
        row.update(why=f"{type(exc).__name__}: {exc}"[:300], state="error", error=traceback.format_exc()[-900:], seconds=round(time.time() - t0, 1))
    finally:
        watch.stop()
        here = "touched" in str(row.get("stopped") or "")
        for app in apps:
            app.close(person_here=here)
        for w in api.app_windows():                                  # a file that was opened from the folder
            if str(w.get("exe") or "").lower().endswith(("notepad", "notepad.exe")):
                if not here:
                    close_tabs(api, int(w["hwnd"]), folder)
                api.close_window(int(w["hwnd"]))
        if chrome is not None:
            chrome.close()
        if world is not None:
            world.close()
        time.sleep(0.8)
        shutil.rmtree(base, ignore_errors=True)
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--label", default="across")
    ap.add_argument("--out", default="")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--battery", type=int, default=35)
    ap.add_argument("--idle", type=float, default=60.0, help="nobody has touched the computer for so many seconds")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    if sys.platform != "win32":
        raise SystemExit("this one is for Windows")
    load_env(args.env_file)
    from ..ledger import Ledger
    from ..router import Router
    out = Path(args.out) if args.out else ROOT / "runs" / "bench" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.label}"
    (out / "traces").mkdir(parents=True, exist_ok=True)
    see_win.com_here()
    router = Router(Ledger(out / "ledger.jsonl", machine="bench"), warm_before_call=False)
    rows: list[dict] = []
    for seed in [int(x) for x in args.seeds.split(",")]:
        for job in [t for t in (args.tasks.split(",") if args.tasks else JOBS) if t in JOBS]:
            pct, plugged = battery()
            why = f"the battery is at {pct}%" if not plugged and pct < args.battery else f"somebody was here {idle_s():.0f} s ago" if idle_s() < args.idle and not rows else \
                str(rows[-1]["stopped"]) if rows and rows[-1].get("stopped") else ""
            if why:
                print("STOPPING: " + why, flush=True)
                return 1
            row = one(job, out, router, seed, args.show)
            rows.append(row)
            with (out / "results.jsonl").open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(row) + "\n")
            print(f"{'PASS' if row['ok'] else 'LEFT OUT' if row.get('state') == 'left out' else 'FAIL'}  {job}@{seed}  {row.get('seconds', '')} s  {row.get('steps', '')} steps   "
                  f"{row.get('state')}: {(row.get('say') or '')[:160]}" + ("" if row["ok"] else f"   WHY: {row.get('why')}"[:300]), flush=True)
    done = [r for r in rows if r.get("state") != "left out"]
    print(f"\n{sum(r['ok'] for r in done)} of {len(done)} done right, {len(rows) - len(done)} left out", flush=True)
    (out / "DONE").write_text("all", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
