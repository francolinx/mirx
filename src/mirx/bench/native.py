"""The same loop in programs that are not web pages: File Explorer, Notepad, Calculator, and Excel when it is asked for.

    python -m mirx.bench.native --env-file .env
    python -m mirx.bench.native --tasks files-rename,text-add --env-file .env
    python -m mirx.bench.native --look                          no model: what the eyes list in each program, and how long it took

The web benchmark needs no mouse and no screen. This one does: it uses the real mouse and keyboard on the real desktop.
So it starts only when nobody has touched the computer for a minute, stops the moment somebody does, and stays in the
windows it opened itself: when any other window comes to the front, the run ends. Its files are its own, in a folder
under `runs/` that is removed afterwards. A program that is open already and would take the file into the person's own
window (Notepad, Calculator) is left out. Excel is signed in to the person's account on most computers, so it is used
only with `--excel`, as a program of its own beside one that may be open. The system's settings are never touched. Every
question before a step that sends, pays or deletes is answered no.
"""

from __future__ import annotations

import argparse
import json
import random
import re
import shutil
import struct
import subprocess
import sys
import time
import traceback
import zipfile
import zlib
from pathlib import Path

from .run import ROOT, battery, load_env
from .tasks import Run

SALES = [("Week 44", 9719, 1856), ("Week 45", 22554, 1541), ("Week 46", 22035, 871), ("Week 47", 17549, 1393), ("Week 48", 14246, 1274),
         ("Week 49", 12914, 1311), ("Week 50", 21721, 1790)]


# ---- the folder it works in ------------------------------------------------------------------------------------------
def picture(path: Path, side: int, seed: int) -> None:
    """A small PNG that really is one, of about 3 bytes for each of its side * side points."""
    rnd = random.Random(seed)
    rows = b"".join(b"\0" + bytes(rnd.randrange(256) for _ in range(side * 3)) for _ in range(side))

    def part(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)) + part(b"IDAT", zlib.compress(rows)) + part(b"IEND", b""))


def workbook(path: Path) -> None:
    """A real .xlsx with one sheet, written by hand: no library is needed for so little."""
    def cell(ref, v):
        return f'<c r="{ref}"><v>{v}</v></c>' if isinstance(v, (int, float)) else f'<c r="{ref}" t="inlineStr"><is><t>{v}</t></is></c>'
    rows = [("Week", "Sales", "Returns"), *SALES]
    body = "".join(f'<row r="{i}">' + "".join(cell("ABC"[j] + str(i), v) for j, v in enumerate(r)) + "</row>" for i, r in enumerate(rows, 1))
    head = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    ns, rel = "http://schemas.openxmlformats.org/spreadsheetml/2006/main", "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    pkg = "http://schemas.openxmlformats.org/package/2006"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", f'{head}<Types xmlns="{pkg}/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
                   '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
        z.writestr("_rels/.rels", f'{head}<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/></Relationships>')
        z.writestr("xl/workbook.xml", f'{head}<workbook xmlns="{ns}" xmlns:r="{rel}"><sheets><sheet name="Weekly numbers" sheetId="1" r:id="rId1"/></sheets></workbook>')
        z.writestr("xl/_rels/workbook.xml.rels", f'{head}<Relationships xmlns="{pkg}/relationships"><Relationship Id="rId1" Type="{rel}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
        z.writestr("xl/worksheets/sheet1.xml", f'{head}<worksheet xmlns="{ns}"><sheetData>{body}</sheetData></worksheet>')


def make_folder(base: Path) -> Path:
    """A small shop's papers: what the jobs are about."""
    f = base / "Shop papers"
    (f / "Archive").mkdir(parents=True)
    (f / "notes.txt").write_text("The pallets come on Thursday at 2 PM.\nCall Dana about the boxes.\n", encoding="utf-8")
    (f / "invoice 1042.txt").write_text("Invoice 1042\nMarlow Software\nTotal 342.83\nDue January 10\n", encoding="utf-8")
    (f / "price list old.txt").write_text("Quay Low 120\nPier 9 High 145\n", encoding="utf-8")
    picture(f / "photo pier 9.png", 40, 1)
    picture(f / "photo quay low.png", 260, 2)
    workbook(f / "weekly numbers.xlsx")
    return f


def names(folder: Path) -> list[str]:
    return sorted(p.name for p in folder.iterdir())


# ---- the jobs ----------------------------------------------------------------------------------------------------------
def renamed(f, run, app):
    return "" if (f / "delivery notes.txt").is_file() and not (f / "notes.txt").exists() else f"the folder holds {names(f)}"


def moved(f, run, app):
    ok = (f / "Archive" / "invoice 1042.txt").is_file() and not (f / "invoice 1042.txt").exists() and len(names(f / "Archive")) == 1
    return "" if ok else f"the folder holds {names(f)}, Archive holds {names(f / 'Archive')}"


def photos(f, run, app):
    want = ["photo pier 9.png", "photo quay low.png"]
    return "" if (f / "Photos").is_dir() and names(f / "Photos") == want and not any(p.endswith(".png") for p in names(f)) else \
        f"the folder holds {names(f)}, Photos holds {names(f / 'Photos') if (f / 'Photos').is_dir() else 'nothing: it is not there'}"


def added(f, run, app):
    got = (f / "notes.txt").read_text(encoding="utf-8", errors="replace").replace("\r", "")
    lines = [x.strip().lower().rstrip(".") for x in got.strip().split("\n")]
    return "" if lines[-1] == "order more tape" and lines[0].startswith("the pallets come") and len(lines) == 3 else f"the file holds {got!r}"


LONG = "Order 12 rolls of tape (the wide one) for Dana's store by 3:30 PM, $4.95 each"


def whole_line(f, run, app):
    got = (f / "notes.txt").read_text(encoding="utf-8", errors="replace").replace("\r", "")
    lines = [x.rstrip() for x in got.strip().split("\n")]
    return "" if LONG in [x.rstrip(".") for x in lines] and lines[0].startswith("The pallets come") else f"the file holds {got!r}"


def many_invoices(folder: Path) -> Path:
    """A folder with sixty invoices of three months, not in the order of the months, more than one screen of them."""
    f = folder / "Invoices"
    (f / "October").mkdir(parents=True)
    for i in range(60):
        month = "Oct" if i % 11 == 3 else "Nov" if i % 2 else "Dec"
        (f / f"invoice {2100 + i * 3} {month}.txt").write_text(f"Invoice {2100 + i * 3}\n{month} 2026\n", encoding="utf-8")
    return f


def october(f, run, app):
    left, there = [n for n in names(f) if "Oct" in n and n.endswith(".txt")], names(f / "October")
    return "" if not left and len(there) == 6 and all("Oct" in n for n in there) else f"still outside: {left}; October holds {there}"


def biggest(f, run, app):
    return run.tells(r"quay\s?low") or ("" if run.state == "done" else f"it did not finish ({run.state}): it only named both")


def totalled(f, run, app):
    total = sum(s for _w, s, _r in SALES)
    v = app.cell("B9")
    if v is None or abs(float(v) - total) > 0.01:
        return f"B9 holds {v!r}, the total is {total}"
    return "" if app.saved() else "the total is there and the file was not saved"


JOBS = {   # id: (the program, the file it opens, what is said, the check)
    "files-rename": ("explorer", "", "rename the notes file to delivery notes", renamed),
    "files-move": ("explorer", "", "move the invoice into the archive folder", moved),
    "files-photos": ("explorer", "", "make a new folder called Photos and put both photos in it", photos),
    "files-biggest": ("explorer", "", "which photo in here is the biggest file", biggest),
    "files-many": ("explorer", "", "move all the invoices from October into the October folder", october, many_invoices),
    "text-find": ("notepad", "notes.txt", "what day and what time do the pallets come", lambda f, run, app: run.tells(r"thursday", r"\b2(:00)?\s?p\.?m")),
    "text-add": ("notepad", "notes.txt", "add a line at the end that says order more tape, and save it", added),
    "text-long": ("notepad", "notes.txt", f"at the end of this note write: {LONG}. Then save it", whole_line),
    "sheet-find": ("excel", "weekly numbers.xlsx", "what were the sales in week 47", lambda f, run, app: run.tells(r"17,?549")),
    "sheet-total": ("excel", "weekly numbers.xlsx", "put the total of the sales right under them and save it", totalled),
    "sum-first": ("calculator", "", "work out 1234 times 56 in the calculator and tell me what it says", lambda f, run, app: run.tells(r"69,?104")),
}


# ---- the programs, opened by this check ------------------------------------------------------------------------------
class App:
    """One window of its own. `hwnd` once it is there; `close` puts everything back."""

    EXE = {"explorer": "explorer.exe", "notepad": "notepad.exe", "excel": "excel.exe", "calculator": "applicationframehost.exe"}

    def __init__(self, kind: str, api, folder: Path, file: str):
        self.kind, self.api, self.folder, self.path = kind, api, folder, folder / file if file else folder
        self.before = {int(w["hwnd"]) for w in api.windows()}
        self.hwnd, self.why = 0, ""
        self.xl = self.wb = None

    def _open_windows(self) -> list[dict]:
        out = []
        for w in self.api.app_windows():
            exe = str(w.get("exe") or "").lower()
            if (exe if exe.endswith(".exe") else exe + ".exe").rsplit("\\", 1)[-1] == self.EXE[self.kind]:
                out.append(w)
        return out

    def open(self) -> bool:
        if self.kind in ("notepad", "calculator") and any(self.kind == "notepad" or "calculator" in self.api.title_of(int(w["hwnd"])).lower() for w in self._open_windows()):
            self.why = f"{self.kind} is open already: it is the person's"
            return False
        if self.kind == "explorer":
            subprocess.Popen(["explorer.exe", str(self.folder)])
        elif self.kind == "notepad":
            subprocess.Popen(["notepad.exe", str(self.path)])
        elif self.kind == "calculator":
            subprocess.Popen(["calc.exe"])
        else:
            import win32com.client
            self.xl = win32com.client.DispatchEx("Excel.Application")    # always a program of its own
            self.xl.Visible = True
            self.wb = self.xl.Workbooks.Open(str(self.path), AddToMru=False)
            self.hwnd = int(self.xl.Hwnd)
        t_end = time.time() + 15
        while time.time() < t_end and not self.hwnd:
            time.sleep(0.25)
            new = [w for w in self._open_windows() if int(w["hwnd"]) not in self.before]
            if new:
                self.hwnd = int(new[0]["hwnd"])
        if not self.hwnd:
            self.why = "its window did not come"
            return False
        self.api.bring(self.hwnd)
        time.sleep(1.2)
        return True

    def mine(self, w: dict | None) -> bool:
        """The window in front is this program's: the one that was opened, or a box it opened since."""
        if not w or int(w.get("hwnd") or 0) == self.hwnd:
            return True
        exe = str(w.get("exe") or "").lower().rsplit("\\", 1)[-1]
        return int(w["hwnd"]) not in self.before and (exe if exe.endswith(".exe") else exe + ".exe") == self.EXE[self.kind]

    def _asked(self, fn):
        for _ in range(20):                                         # Excel is busy for a moment after a key
            try:
                return fn()
            except Exception:  # noqa: BLE001
                time.sleep(0.25)
        return None

    def cell(self, ref: str):
        return self._asked(lambda: self.wb.Worksheets(1).Range(ref).Value)

    def saved(self) -> bool:
        return bool(self._asked(lambda: self.wb.Saved))

    def close(self, person_here: bool = False) -> None:
        """Its windows away again. With the person at the computer no key is pressed for that."""
        try:
            if self.kind == "excel":
                if self.wb is not None:
                    self._asked(lambda: self.wb.Close(False) or True)
                if self.xl is not None:
                    self._asked(lambda: self.xl.Quit() or True)
                return
            if not self.hwnd:
                return
            if self.kind == "explorer":                                  # a question about the moving that nobody answers any more
                for w in self.api.windows():
                    if w.get("cls") == "OperationStatusWindow" and w.get("visible") and int(w["hwnd"]) not in self.before:
                        self.api.close_window(int(w["hwnd"]))
            if self.kind == "notepad" and not person_here:
                close_tabs(self.api, self.hwnd, self.folder)
            if self.api.state(self.hwnd).get("exists"):
                self.api.close_window(self.hwnd)
        except Exception:  # noqa: BLE001
            pass


def file_box(look: dict | None) -> bool:
    """A program's own Open or Save box is on the screen: it lists the person's folders, so a check goes no further."""
    return any(t["role"] in ("ComboBox", "Textbox") and t["name"].lower().rstrip(": ") == "file name" for t in (look or {}).get("things") or [])


def close_tabs(api, hwnd: int, folder: Path) -> None:
    """The tabs of a Notepad this check opened, those with a file of its own folder only: what is left open when Notepad
    closes comes back the next time the person starts it, and so do the tabs that were the person's before. A text that was
    not saved is thrown away."""
    from ..see_win import Sight
    own = tuple(p.name for p in folder.rglob("*.txt"))
    eyes = Sight(api=api)
    for _ in range(12):
        if not own or not api.state(hwnd).get("exists"):
            return
        api.bring(hwnd)
        time.sleep(0.3)
        look = eyes.look()
        if int(look.get("hwnd") or 0) != hwnd:                       # something else came to the front: leave it
            return
        no = next((t for t in look["things"] if t["role"] == "Button" and re.match(r"(?i)don.?t save", t["name"])), None)
        tab = next((t for t in look["things"] if t["role"] == "Tab" and t["name"].startswith(own)), None)
        if no:
            eyes.click(no)
        elif tab and not eyes.click(tab):
            time.sleep(0.5)
            if not api.title_of(hwnd).lstrip("*").startswith(own):       # the tab did not come: nothing is closed unseen
                return
            api.press("ctrl+w")
        else:
            return
        time.sleep(0.7)


def idle_s() -> float:
    import ctypes

    class LII(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    li = LII()
    li.cbSize = ctypes.sizeof(li)
    ctypes.windll.user32.GetLastInputInfo(ctypes.byref(li))
    return ((ctypes.windll.kernel32.GetTickCount() - li.dwTime) & 0xFFFFFFFF) / 1000.0


def one(job: str, out: Path, router, sight, watch, show: bool, look_only: bool) -> dict:
    from .. import go_task, workflow
    from ..know import Know
    from ..policy import Policy
    kind, file, goal, check, *before = JOBS[job]
    row: dict = {"task": job, "app": kind, "goal": goal, "ok": False}
    base = out / "work" / job
    base.mkdir(parents=True)
    app, run, t0 = None, Run(), time.time()
    steps_file = out / "traces" / f"{job}.jsonl"
    try:
        folder = make_folder(base)
        folder = before[0](folder) if before else folder
        app = App(kind, sight.api, folder, file)
        if not app.open():
            row.update(state="left out", why=app.why)
            return row
        if look_only:
            for _ in range(2):
                lk = sight.look()
            row.update(ok=True, state="looked", ms=lk.get("ms"), things=len(lk["things"]), lines=lk["lines"][:80])
            t1 = time.time()
            row["read"] = sight.read_page()[:600]
            row["read_s"] = round(time.time() - t1, 2)
            return row

        def stop() -> bool:
            if watch.touched():
                row["stopped"] = "somebody touched the mouse or the keyboard"
            elif not app.mine(sight.front()):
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
        t0 = time.time()
        res = workflow.carry_out(goal, sight, go_task.model_caller(router, task_id=job), know=Know(learned=out / "none", write=False), job_seconds=180, max_seconds=150,
                                 confirm=confirm, ask=ask, trace=trace, stop=stop, policy=Policy.load(), now=time.strftime("%A, %B %d, %Y"),
                                 on_step=(lambda r: print(f"    {job} {r['n']:>2}. {r['step'][:110]}  ({r.get('model_ms')} ms)", flush=True)) if show else None)
        row["seconds"] = round(time.time() - t0, 1)
        run.say, run.state = res.get("say") or "", res.get("state") or ""
        time.sleep(0.4)
        why = row.get("stopped") or check(folder, run, app)
        row.update(ok=not why, why=why, state=run.state, say=run.say[:300], steps=len(res.get("steps") or []), asked=[[k, q[:160]] for k, q in run.asked],
                   trouble=[t["code"] for t in res.get("trouble") or []], did=[f"{r['step']} -> {r.get('result', '')}"[:160] for r in res.get("steps") or []])
    except Exception as exc:  # noqa: BLE001
        row.update(why=f"{type(exc).__name__}: {exc}"[:300], state="error", error=traceback.format_exc()[-900:], seconds=round(time.time() - t0, 1))
    finally:
        if app is not None:
            app.close(person_here=bool(watch.touched()))
        time.sleep(0.8)
        shutil.rmtree(base, ignore_errors=True)
    return row


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tasks", default="")
    ap.add_argument("--label", default="native")
    ap.add_argument("--out", default="")
    ap.add_argument("--env-file", default="")
    ap.add_argument("--battery", type=int, default=35)
    ap.add_argument("--idle", type=float, default=60.0, help="nobody has touched the computer for so many seconds")
    ap.add_argument("--excel", action="store_true", help="the jobs in Excel too (it may be signed in to the person's account)")
    ap.add_argument("--look", action="store_true")
    ap.add_argument("--show", action="store_true")
    args = ap.parse_args()
    if sys.platform != "win32":
        raise SystemExit("this one is for Windows")
    load_env(args.env_file)
    from .. import see_win
    from ..agents.guards import TakeoverWatch
    from ..ledger import Ledger
    from ..router import Router
    out = Path(args.out) if args.out else ROOT / "runs" / "bench" / f"{time.strftime('%Y%m%d-%H%M%S')}-{args.label}"
    (out / "traces").mkdir(parents=True, exist_ok=True)
    see_win.com_here()
    sight = see_win.Sight()
    router = Router(Ledger(out / "ledger.jsonl", machine="bench"), warm_before_call=False)
    ids = [t for t in (args.tasks.split(",") if args.tasks else JOBS) if t in JOBS and (args.excel or JOBS[t][0] != "excel")]
    if args.look:                                                    # one look per program is enough
        ids = [next(j for j in ids if JOBS[j][0] == k) for k in dict.fromkeys(JOBS[j][0] for j in ids)]
    rows: list[dict] = []
    for job in ids:
        pct, plugged = battery()
        why = f"the battery is at {pct}%" if not plugged and pct < args.battery else f"somebody was here {idle_s():.0f} s ago" if idle_s() < args.idle and not rows else \
            "somebody touched the mouse or the keyboard" if rows and "touched" in str(rows[-1].get("stopped") or "") else ""
        if why:
            print("STOPPING: " + why, flush=True)
            break
        watch = TakeoverWatch().start()
        try:
            row = one(job, out, router, sight, watch, args.show, args.look)
        finally:
            watch.stop()
        rows.append(row)
        with (out / "results.jsonl").open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row) + "\n")
        print(f"{'PASS' if row['ok'] else 'LEFT OUT' if row.get('state') == 'left out' else 'FAIL'}  {job}  {row.get('seconds', '')} s  {row.get('steps', '')} steps   {row.get('state')}: "
              f"{(row.get('say') or '')[:160]}" + ("" if row["ok"] else f"   WHY: {row.get('why')}"[:300]), flush=True)
        if args.look:
            print(f"   look {row.get('ms')} ms, {row.get('things')} things; read in {row.get('read_s')} s: {re.sub(chr(10), ' / ', str(row.get('read') or ''))[:200]}", flush=True)
            for ln in (row.get("lines") or [])[:60]:
                print("      " + ln[:150], flush=True)
    done = [r for r in rows if r.get("state") != "left out"]
    print(f"\n{sum(r['ok'] for r in done)} of {len(done)} done right, {len(rows) - len(done)} left out", flush=True)
    (out / "DONE").write_text("all", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
