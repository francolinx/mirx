"""Task executor: instant grammar, then replay, then the planner. Every command passes the gate.

Order of preference, cheapest first:
  1. instant grammar  (no model)
  2. saved skill      (no model, re-validated against the live screen)
  3. planner          (Nexus Auto, one command per line, run as each line arrives)
"""

from __future__ import annotations

import uuid
from typing import Callable, Iterable

from . import grammar
from .commands import Command, ParseError, parse
from .ledger import Ledger
from .policy import Policy
from .replay import SkillStore

Planner = Callable[[str, dict], Iterable[str]]          # (intent, observation) -> command lines
Approver = Callable[[Command, str], bool]               # (command, rule) -> approved?


def _deny(_cmd: Command, _rule: str) -> bool:
    return False


def run_task(
    intent: str,
    agent,
    planner: Planner,
    policy: Policy,
    ledger: Ledger,
    store: SkillStore | None = None,
    approve: Approver = _deny,
    dry_run: bool = True,
    task_id: str | None = None,
    max_steps: int = 40,
) -> dict:
    """Run one task. `dry_run=True` logs what would happen and touches nothing."""
    task_id = task_id or uuid.uuid4().hex[:10]
    obs = agent.observe()
    app = obs.get("app")
    source, lines = "planner", None

    quick = grammar.instant(intent)
    if quick is not None:
        source, lines = "instant", quick
    elif store is not None:
        saved = store.get(intent, app)
        if saved is not None:
            expect = store.expectations(intent, app)
            live = obs.get("elements", {})
            if all(live.get(ref) == label for ref, label in expect.items()):
                source, lines = "replay", saved
            else:
                ledger.record(task_id=task_id, kind="gate", command="replay",
                              note="saved skill no longer matches the screen; replanning")
    if lines is None:
        lines = planner(intent, obs)

    done, blocked, executed, used = False, None, [], {}
    for n, line in enumerate(lines):
        if n >= max_steps:
            blocked = "step limit reached"
            break
        try:
            cmd = parse(line)
        except ParseError as exc:
            ledger.record(task_id=task_id, kind="gate", command=line, gate="block: unparseable", note=str(exc))
            blocked = "unparseable command"
            break

        verdict = policy.check(cmd, focused_app=agent.observe().get("app"))
        if verdict.decision == "confirm":
            ok = approve(cmd, verdict.rule)
            ledger.record(task_id=task_id, kind="gate", command=cmd.raw, gate="confirm",
                          note="approved" if ok else "denied")
            if not ok:
                blocked = f"not approved: {cmd.raw}"
                break
        elif verdict.decision == "block":
            ledger.record(task_id=task_id, kind="gate", command=cmd.raw, gate=verdict.label)
            blocked = verdict.rule
            break

        if cmd.verb == "done":
            done = True
            break
        if cmd.element is not None:
            used[cmd.target] = agent.observe().get("elements", {}).get(cmd.target, "")
        kind = source if source in ("instant", "replay") else "action"
        if not dry_run:
            try:
                agent.act(cmd)
            except RuntimeError as exc:
                ledger.record(task_id=task_id, kind=kind, command=cmd.raw, gate="allow", note=f"failed: {exc}")
                blocked = f"action failed: {exc}"
                break
        ledger.record(task_id=task_id, kind=kind, command=cmd.raw, gate="allow",
                      note="dry-run" if dry_run else None)
        executed.append(cmd.raw)

    success = blocked is None and (done or source == "instant")
    if success and store is not None and not dry_run:
        if source == "planner":
            store.save(intent, executed + ["done"], app, expect=used)
        elif source == "replay":
            store.mark_run(intent, app)
    return {"task_id": task_id, "source": source, "success": success,
            "blocked": blocked, "executed": executed, "dry_run": dry_run}
