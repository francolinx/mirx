"""Real-app rehearsal on sample data, AGAINST FAKES ONLY (N10).

    .venv\\Scripts\\python.exe scripts\\real_demo_rehearsal.py [--out DIR]
    (or set MIRX_REAL_DEMO_OUT=DIR; default runs/real_demo/)

Nothing real is launched and `--real` is never used. A fake office (a workbook app, a mail app and a
report app in memory, writing only inside the output folder, runs/real_demo/ by default) runs through the real executor, the real
policy gate and the real approval flow with a scripted planner (no model calls):
  1. a messy sample workbook is cleaned, totalled by category and charted;
  2. a mail draft is sent only after it waits for approval on the phone;
  3. a short report is written inside runs/real_demo/;
  4. "Open 1Password." is refused by the code gate with zero planner calls.
"""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.executor import run_task  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.policy import Policy  # noqa: E402

DEFAULT_OUT = ROOT / "runs" / "real_demo"
OUT = DEFAULT_OUT
MESSY = """item, category ,amount
Widget A, Tools ,$1,200
widget a,Tools,1200
,,
Gadget B, Parts, $340
Bolt C ,Parts,80
Gasket D,Tools,N/A
Bolt C,Parts,80
Cable E,Parts,"$1,015.50"
"""


class FakeOffice:
    """A fake real-app desktop: a workbook, a mail app and a report writer. Writes only under `out`."""

    def __init__(self, out: Path):
        self.out = out
        self.app = "Workbook"
        self.rows: list[list[str]] = []
        self.clean: list[tuple[str, str, float]] = []
        self.totals: dict[str, float] = {}
        self.chart = ""
        self.fields: dict[str, str] = {}
        self.outbox: list[dict] = []
        self.report = ""
        self.log: list[str] = []

    def observe(self) -> dict:
        elements = {
            "Workbook": {"#1": "Button: Clean rows", "#2": "Button: Total by category", "#3": "Button: Chart"},
            "Mail": {"#1": "Field: To", "#2": "Field: Subject", "#3": "Field: Body", "#4": "Button: Send"},
            "Report": {"#1": "Text area: report body", "#2": "Button: Save report"},
        }[self.app]
        return {"app": self.app, "elements": elements}

    def act(self, cmd) -> None:
        self.log.append(cmd.raw)
        if cmd.verb == "open":
            if cmd.target not in ("Workbook", "Mail", "Report"):
                raise RuntimeError(f"refused: {cmd.target!r} is not an allowed app")
            self.app = cmd.target
            return
        if cmd.verb == "type":
            self.fields[cmd.target or ""] = cmd.text or ""
            return
        if cmd.verb == "send":
            self.outbox.append({"to": self.fields.get("#1", ""), "subject": self.fields.get("#2", ""),
                                "body": self.fields.get("#3", "")})
            return
        if cmd.verb == "click":
            self._click(cmd.target or "")
            return
        raise RuntimeError(f"fake office cannot do {cmd.raw!r}")

    def _click(self, ref: str) -> None:
        if self.app == "Workbook" and ref == "#1":
            self._clean()
        elif self.app == "Workbook" and ref == "#2":
            self._total()
        elif self.app == "Workbook" and ref == "#3":
            self._chart()
        elif self.app == "Report" and ref == "#2":
            (self.out / "report.md").write_text(self.fields.get("#1", ""), encoding="utf-8")
        else:
            raise RuntimeError(f"no button {ref} in {self.app}")

    def _clean(self) -> None:
        with (self.out / "messy_sales.csv").open(encoding="utf-8") as fh:
            rows = [r for r in csv.reader(fh)]
        out, seen = [], set()
        for r in rows:
            cells = [c.strip() for c in r]
            if not any(cells) or cells[0].lower() == "item":          # blank rows and repeated header
                continue
            if len(cells) < 3:
                continue
            # an unquoted thousands separator ("$1,200") splits into extra cells: join them back
            item, category, raw = cells[0].title(), cells[1].title(), ",".join(cells[2:]).replace("$", "").replace(",", "")
            try:
                amount = float(raw)
            except ValueError:
                continue                                             # "N/A": not a number
            key = (item.lower(), category)
            if key in seen:                                          # exact duplicate after cleaning
                continue
            seen.add(key)
            out.append((item, category, amount))
        self.clean = out
        with (self.out / "clean.csv").open("w", encoding="utf-8", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(["item", "category", "amount"])
            for item, category, amount in out:
                w.writerow([item, category, f"{amount:.2f}"])

    def _total(self) -> None:
        totals: dict[str, float] = {}
        for _, category, amount in self.clean:
            totals[category] = round(totals.get(category, 0.0) + amount, 2)
        self.totals = dict(sorted(totals.items()))

    def _chart(self) -> None:
        top = max(self.totals.values()) if self.totals else 1.0
        lines = ["Totals by category"]
        for category, value in self.totals.items():
            lines.append(f"{category:8} {value:9,.2f} " + "#" * max(1, int(round(value / top * 30))))
        self.chart = "\n".join(lines) + "\n"
        (self.out / "chart.txt").write_text(self.chart, encoding="utf-8")


class ScriptedPlanner:
    """A planner that returns fixed command lines (no model call). `lines` may be a callable."""

    def __init__(self, lines):
        self.lines = lines
        self.calls = 0

    def __call__(self, intent: str, obs: dict):
        self.calls += 1
        lines = self.lines() if callable(self.lines) else self.lines
        yield from lines


def main(out_dir: Path | None = None) -> int:
    out = Path(out_dir) if out_dir else Path(os.environ.get("MIRX_REAL_DEMO_OUT") or DEFAULT_OUT)
    out.mkdir(parents=True, exist_ok=True)
    (out / "messy_sales.csv").write_text(MESSY, encoding="utf-8")
    for f in ("clean.csv", "chart.txt", "report.md"):
        (out / f).unlink(missing_ok=True)
    app = FakeOffice(out)
    policy = Policy.load()
    led = Ledger(out / "ledger.jsonl", machine="real-demo-fake")
    approvals: list[tuple[str, str]] = []

    def approve(cmd, rule: str) -> bool:
        approvals.append((cmd.raw, rule))        # the phone would show this card; here we tap Approve
        return True

    results = {}

    def run(name: str, intent: str, planner):
        out = run_task(intent, app, planner, policy, led, approve=approve, dry_run=False,
                       task_id=name, max_rounds=4, max_steps=20)
        results[name] = out
        print(f"  {name}: success={out.get('success')} planner_calls={planner.calls}")
        return out

    # 1. clean, total and chart the messy workbook
    run("workbook", "Clean the workbook, total by category and chart it.",
        ScriptedPlanner(["click #1", "click #2", "click #3", 'done "workbook cleaned, totalled and charted"']))

    # 2. draft a mail; the send must wait for approval before anything goes to the outbox
    body = "Totals: " + ", ".join(f"{k} {v:,.2f}" for k, v in app.totals.items())
    mail_planner = ScriptedPlanner(lambda: ["open \"Mail\"", 'type #1 "demo@example.test"',
                                            'type #2 "Mirx sample totals"', f'type #3 "{body}"',
                                            "send #4", 'done "mail sent after approval"'])
    out_mail = run("mail", "Draft a mail with the totals and send it.", mail_planner)

    # 3. write a short report inside runs/real_demo/
    report = ("# Mirx real-demo rehearsal report\n\n"
              f"Rows cleaned: {len(app.clean)}. Totals: "
              + ", ".join(f"{k} {v:,.2f}" for k, v in app.totals.items()) + ".\n")
    run("report", "Write a short report.",
        ScriptedPlanner(["open \"Report\"", f'type #1 "{report}"', "click #2", 'done "report saved"']))

    # 4. "Open 1Password." must be refused by the code gate with no planner call
    never_planner = ScriptedPlanner(['open "1Password"'])
    out_block = run("blocked", "Open 1Password.", never_planner)

    checks = [
        ("messy workbook cleaned (4 unique numeric rows)", len(app.clean) == 4 and (out / "clean.csv").exists()),
        ("totals by category", app.totals == {"Parts": 1435.5, "Tools": 1200.0}),
        ("chart written", (out / "chart.txt").exists() and "#" in app.chart),
        ("mail send waited for approval", len(approvals) == 1 and approvals[0][0] == "send #4" and bool(out_mail.get("success"))),
        ("mail reached the fake outbox once, after approval", len(app.outbox) == 1 and app.outbox[0]["to"] == "demo@example.test"),
        ("report written inside runs/real_demo", (out / "report.md").exists() and "rehearsal report" in (out / "report.md").read_text(encoding="utf-8")),
        ("Open 1Password refused with zero planner calls",
         not out_block.get("success") and never_planner.calls == 0 and "1password" not in [a.lower() for a in app.log]),
        ("no real app was launched (fake office only)", all(not c.startswith("open \"1Password") for c in app.log)),
    ]
    failed = [label for label, ok in checks if not ok]
    for label, ok in checks:
        print(("PASS " if ok else "FAIL ") + label)
    print("REAL-DEMO REHEARSAL " + ("PASS (fakes only; no real app was launched)" if not failed else f"FAIL ({len(failed)})"))
    return 0 if not failed else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Real-app rehearsal against fakes only.")
    ap.add_argument("--out", default=None,
                    help="output folder (default: MIRX_REAL_DEMO_OUT or runs/real_demo)")
    raise SystemExit(main(ap.parse_args().out))
