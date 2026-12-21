"""Task executor: instant grammar, then replay, then the planner. Every command passes the gate.

Order of preference, cheapest first:
  1. instant grammar  (no model)
  2. saved skill      (no model, re-validated against the live screen)
  3. planner          (Nexus Auto, one command per line, run as each line arrives)

The planner loop is multi-step: observe, plan a few commands, act, observe again, until
`done`, a block, the step limit or the round limit.
"""

from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from typing import Callable, Iterable

from . import grammar
from .commands import Command, ParseError, parse
from .ledger import Ledger
from .policy import Policy
from .replay import SkillStore

Planner = Callable[[str, dict], Iterable[str]]          # (intent, observation) -> command lines
Approver = Callable[[Command, str], bool]               # (command, rule) -> approved?
Check = Callable[[str, dict], bool]                     # (intent, observation) -> yes/no


def _deny(_cmd: Command, _rule: str) -> bool:
    return False


def _system_of(agent) -> str:
    """windows, mac or linux, from the agent's own module (the chord rules differ by system)."""
    name = (getattr(agent, "system", "") or type(agent).__module__.rsplit(".", 1)[-1]).lower()
    for system in ("linux", "mac", "iphone", "windows"):
        if system in name:
            return "mac" if system == "iphone" else system
    return "windows"


def normalise_text(text: str) -> str:
    """B1: one normal form for comparing the prepared partial with the final sentence (same rule as the cockpit)."""
    t = re.sub(r"\s+", " ", str(text or "")).strip().lower()
    return t.rstrip(".!? ").strip()


def screen_hash(agent) -> str:
    """G1: a hash of what the screen shows now (a frame when the agent can give one, else its text)."""
    fh = getattr(agent, "frame_hash", None)
    if callable(fh):
        try:
            return str(fh())
        except Exception:  # noqa: BLE001 - fall back to the text observation
            pass
    obs = agent.observe()
    return screen_fingerprint({"app": obs.get("app"), "elements": obs.get("elements") or {},
                               "text": obs.get("text") or ""})


def machine_wait(agent, cmd: Command, *, poll: float = 0.1, limit: float = 5.0) -> str:
    """Part G1: wait checked on the machine with no model call. `wait until text "..."` polls the
    agent's screen text every 100 ms; `wait until settled` polls a frame hash until it stops changing.
    Up to 5 s; returns a short note for the ledger."""
    t0 = time.time()
    if cmd.target == "until text":
        want = (cmd.text or "").lower()
        while time.time() - t0 < limit:
            try:
                text = str(agent.observe().get("text") or "").lower()
            except Exception:  # noqa: BLE001
                text = ""
            if want and want in text:
                return f"wait: text seen after {int((time.time() - t0) * 1000)} ms"
            time.sleep(poll)
        return f"wait: text not seen in {limit:.0f} s"
    # until settled: two equal frame hashes in a row (or the screen unchanged across one poll)
    prev = screen_hash(agent)
    while time.time() - t0 < limit:
        time.sleep(poll)
        cur = screen_hash(agent)
        if cur == prev:
            return f"wait: settled after {int((time.time() - t0) * 1000)} ms"
        prev = cur
    return f"wait: screen still changing after {limit:.0f} s"


def screen_fingerprint(obs: dict) -> str:
    """B1: a short stable hash of what the screen showed (app, elements, text)."""
    data = json.dumps({"app": obs.get("app"), "elements": obs.get("elements") or {}, "text": obs.get("text") or ""},
                      sort_keys=True, default=str)
    return hashlib.sha1(data.encode()).hexdigest()[:16]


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
    max_rounds: int = 6,
    confirm_done: Check | None = None,
    risky: Callable[[Command, dict], bool] | None = None,
    on_step: Callable[[dict], None] | None = None,
    progress_check: Callable[[str, list[str]], bool] | None = None,
    timing: dict | None = None,
    t_submit: float | None = None,
    early_obs: dict | None = None,
    t_observed: float | None = None,
    replay_filter: Callable[[list[str]], bool] | None = None,
    takeover=None,
    prepared: dict | None = None,
    last: list[str] | None = None,
) -> dict:
    """Run one task. `dry_run=True` logs what would happen and touches nothing.

    `progress_check(intent, executed)`: when a stepwise planner starts redoing work it already did
    (typing the same text again, re-opening the same file), ask (up to four times per task) whether the executed
    commands already complete the task; if so, finish instead of looping.

    `last`: the previous task's executed command lines, used by the instant grammar's "again" / "repeat"
    (the runner keeps it across tasks; it still passes the policy gate like any command)."""
    task_id = task_id or uuid.uuid4().hex[:10]
    # First-action timestamps (H05): wall-clock times for the ledger, merged as they become known.
    timing = timing if timing is not None else {}
    if t_submit is not None:
        timing.setdefault("t_submit", t_submit)
    if hasattr(planner, "timing"):
        planner.timing = timing

    def rec(**kw):
        if timing:
            kw["timing"] = dict(timing)
        return ledger.record(**kw)

    have_obs = False
    if early_obs is not None:
        obs = early_obs                     # observed before the task arrived (level 3+, re-checked before acting)
        timing.setdefault("t_observed", t_observed or time.time())
        have_obs = True                     # the first planner call can use it as it stands
    else:
        obs = agent.observe()
        timing.setdefault("t_observed", time.time())
    app = obs.get("app")
    source, lines = "planner", None

    replay_steps: list[dict] = []
    quick = grammar.instant(intent, last=last, system=_system_of(agent))
    if quick is None and not obs.get("picture"):
        quick = grammar.instant_click(intent, obs.get("elements"))     # one labelled element: no model call
    if quick is not None:
        source, lines = "instant", quick
    elif store is not None and getattr(agent, "replay", True):
        saved = store.get(intent, app)
        if saved is not None and replay_filter is not None and not replay_filter(saved):
            saved = None
            rec(task_id=task_id, kind="gate", command="replay",
                note="replay off for this skill (it sends, deletes or pays); planning instead")
        if saved is not None and obs.get("picture"):
            # a picture screen has no element labels to re-validate against: never replay blind taps
            saved = None
            rec(task_id=task_id, kind="gate", command="replay",
                note="replay off on a picture screen (no element labels to re-validate); planning instead")
        if saved is not None:
            expect = store.expectations(intent, app)
            live = obs.get("elements", {})
            if all(live.get(ref) == label for ref, label in expect.items()):
                source, lines = "replay", saved
                replay_steps = store.steps_of(intent, app)
            else:
                rec(task_id=task_id, kind="gate", command="replay",
                              note="saved skill no longer matches the screen; replanning")

    done, blocked, executed, used = False, None, [], {}
    paused = False
    recorded_steps: list[dict] = []      # per executed line: ref + label seen just before it ran
    replay_idx = 0
    replan = False
    history: list[str] = []
    seen: list[str] = []          # text of earlier screens, so a stateless planner can carry facts
    steps = 0
    done_rejections = 0
    failures = 0
    progress_checks = 0
    screens: list[int] = []        # screen state each executed command acted on
    annotated: list[str] = []      # executed commands with the label of their target, for the progress check

    if getattr(ledger, "on_row", None) is not None:
        on_step = None              # the ledger already streams every row to its callback

    def step(row: dict) -> None:
        if on_step is not None:
            on_step(row)

    stepwise = bool(getattr(planner, "stepwise", False))
    streamed = bool(getattr(planner, "streamed", False))   # N12: one streamed plan (draw): loop guards do not apply
    if prepared is not None:
        # Part B1 (eager start): use the prepared first command only if the final text is the same
        # normalised text, the screen has not changed, and it is less than 20 seconds old.
        fresh = time.time() - float(prepared.get("time") or 0) < 20
        if (source == "planner" and prepared.get("first") and fresh
                and normalise_text(intent) == prepared.get("text")
                and screen_fingerprint(obs) == prepared.get("fingerprint")):
            lines = iter([prepared["first"]])
            step(rec(task_id=task_id, kind="gate", command=prepared["first"], gate="allow", note="prepared_used"))
        else:
            step(rec(task_id=task_id, kind="gate", command="prepare", gate="allow", note="prepared_discarded"))
    rounds = max_rounds
    for round_no in range(rounds):
        if lines is None:
            if not have_obs:
                obs = agent.observe()
            have_obs = False
            obs = dict(obs, history=history, seen=list(seen[-2:]))
            lines = planner(intent, obs)
        stop_round = False
        replan = False
        got_any = False
        for line in lines:
            got_any = True
            timing.setdefault("t_first_line", time.time())
            if steps >= max_steps:
                blocked = "step limit reached"
                stop_round = True
                break
            try:
                cmd = parse(line)
            except ParseError as exc:
                row = rec(task_id=task_id, kind="gate", command=line,
                                    gate="block: unparseable", note=str(exc))
                step(row)
                failures += 1
                if stepwise and source == "planner" and failures <= 2:
                    # a reply cut off mid-line (or garbled) gets one more look, never executed
                    history.append(f"(your last line could not be parsed: {line[:80]!r}; write it again in full)")
                    stop_round = replan = True
                    break
                blocked = "unparseable command"
                stop_round = True
                break

            live = agent.observe()
            verdict = policy.check(cmd, focused_app=live.get("app"),
                                   element_label=live.get("elements", {}).get(cmd.target or ""))
            if verdict.decision == "confirm":
                ok = approve(cmd, verdict.rule)
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="confirm",
                                    note="approved" if ok else "denied")
                step(row)
                if not ok:
                    blocked = f"not approved: {cmd.raw}"
                    stop_round = True
                    break
            elif verdict.decision == "block":
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate=verdict.label)
                step(row)
                blocked = verdict.rule
                stop_round = True
                break
            elif risky is not None and cmd.verb not in ("done", "wait") and risky(cmd, live):
                ok = approve(cmd, "decider flagged this as risky")
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="confirm",
                                    note="approved (risky)" if ok else "denied (risky)")
                step(row)
                if not ok:
                    blocked = f"not approved: {cmd.raw}"
                    stop_round = True
                    break
            elif getattr(agent, "always_ask", False) and cmd.verb not in ("done", "wait"):
                # e.g. the mirrored iPhone: every action on it needs the phone's approval
                ok = approve(cmd, "every action on this device needs approval on the phone")
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="confirm",
                                    note="approved (always ask)" if ok else "denied (always ask)")
                step(row)
                if not ok:
                    blocked = f"not approved: {cmd.raw}"
                    stop_round = True
                    break

            if cmd.verb == "done" and (cmd.text or "").strip().lower().startswith(("cannot", "can't", "unable")):
                # the planner says it could not do the task: report it, never save it as a skill
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="allow",
                                    note="planner could not do the task")
                step(row)
                blocked = f"could not do it: {(cmd.text or '').strip()[:120]}"
                stop_round = True
                break
            if cmd.verb == "done":
                if confirm_done is not None and done_rejections < 2:
                    if not confirm_done(intent, agent.observe()):
                        done_rejections += 1
                        row = rec(task_id=task_id, kind="gate", command=cmd.raw,
                                            gate="allow", note="decider says not done yet; continuing")
                        step(row)
                        history.append("(done rejected: task not finished yet)")
                        stop_round = True
                        replan = True
                        break
                done = True
                stop_round = True
                break

            if source == "replay" and replay_idx < len(replay_steps):
                saved_step = replay_steps[replay_idx]
                ref, want = saved_step.get("ref"), saved_step.get("label")
                # identity is role + name; the " = value" suffix changes as fields get filled
                live_label = live.get("elements", {}).get(ref) or ""
                if ref and live_label.split(" = ")[0] != (want or "").split(" = ")[0]:
                    # The screen changed under the saved skill: stop replaying, ask the planner.
                    row = rec(task_id=task_id, kind="gate", command=cmd.raw,
                                        gate="allow",
                                        note="saved skill no longer matches the screen; replanning")
                    step(row)
                    source, replan, stop_round = "planner", True, True
                    break
            if cmd.element is not None:
                used[cmd.target] = live.get("elements", {}).get(cmd.target, "")
                if cmd.target not in live.get("elements", {}):
                    row = rec(task_id=task_id, kind="gate", command=cmd.raw,
                                        gate="block: stale element",
                                        note=f"{cmd.target} not in current observation")
                    step(row)
                    failures += 1
                    if stepwise and source == "planner" and failures <= 2:
                        # the screen moved under the plan (e.g. a dialog still opening): look again
                        history.append(f"({cmd.raw} skipped: {cmd.target} is not on the current screen)")
                        stop_round = replan = True
                        break
                    blocked = f"stale element {cmd.target}"
                    stop_round = True
                    break
            if (progress_check is not None and stepwise and source == "planner" and progress_checks < 4
                    and len(executed) >= 4 and cmd.verb in ("type", "press", "open") and cmd.raw in executed):
                progress_checks += 1
                finished = progress_check(intent, list(annotated))
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="allow",
                                    note="repeat of earlier work; decider: " + ("task already complete" if finished
                                                                                 else "not complete, continuing"))
                step(row)
                if finished:
                    done = True
                    stop_round = True
                    break
            if cmd.verb == "wait" and str(cmd.target or "").startswith("until"):
                # G1: checked on the machine, no model call
                note = "dry-run" if dry_run else machine_wait(agent, cmd)
                row = rec(task_id=task_id, kind="action", command=cmd.raw, gate="allow", note=note)
                step(row)
                executed.append(cmd.raw)
                history.append(cmd.raw)
                annotated.append(cmd.raw)
                if source == "replay":
                    replay_idx += 1
                else:
                    recorded_steps.append({"line": cmd.raw, "ref": None, "label": ""})
                continue
            kind = source if source in ("instant", "replay") else "action"
            steps += 1
            phone_surface = (getattr(agent, "phone_surface", False)
                             or getattr(agent, "observe_mode", "text") == "image")
            if cmd.verb == "type" and phone_surface and not getattr(agent, "allow_phone_typing", False):
                # P3: typing on a phone surface is refused by default; --allow-phone-typing (with its typed
                # phrase) is the only way to turn it on
                row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="block: phone typing",
                          note="typing on a phone surface is refused (start the runner with --allow-phone-typing "
                               "and type its phrase to allow it)")
                step(row)
                blocked = "typing on a phone surface is refused (--allow-phone-typing is off)"
                stop_round = True
                break
            if not dry_run:
                if takeover is not None and takeover.touched():
                    # a person touched the mouse or keyboard: pause before this action (part E1)
                    row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="allow",
                              note="paused by user (physical input)")
                    step(row)
                    paused = True
                    stop_round = True
                    break
                try:
                    agent.act(cmd)
                except RuntimeError as exc:
                    row = rec(task_id=task_id, kind=kind, command=cmd.raw, gate="allow",
                                        note=f"failed: {exc}")
                    step(row)
                    failures += 1
                    # Refusals (sandbox, allow-list, origin) end the task. Ordinary failures (an option
                    # that no longer exists) go back to a stepwise planner, twice at most.
                    # A refused file-dialog path is recoverable (the guard re-checks every attempt), so the
                    # planner may correct it; every other refusal ends the task.
                    terminal = "refused" in str(exc) and "file dialog" not in str(exc)
                    if terminal or not stepwise or source != "planner" or failures > 2:
                        blocked = f"action failed: {exc}"
                        stop_round = True
                        break
                    history.append(f"(that failed: {cmd.raw} -> {str(exc)[:120]}; look at the screen again)")
                    stop_round = replan = True
                    break
            timing.setdefault("t_first_action", time.time())
            row = rec(task_id=task_id, kind=kind, command=cmd.raw, gate="allow",
                                note="dry-run" if dry_run else None)
            step(row)
            executed.append(cmd.raw)
            screens.append(hash((live.get("app"), live.get("text"))))
            label_now = live.get("elements", {}).get(cmd.target or "", "") if cmd.element is not None else ""
            annotated.append(f"{cmd.raw}  [{label_now[:60]}]" if label_now else cmd.raw)
            history.append(cmd.raw)
            if source == "replay":
                replay_idx += 1
            else:
                recorded_steps.append({"line": cmd.raw, "ref": cmd.target if cmd.element is not None else None,
                                       "label": live.get("elements", {}).get(cmd.target or "", "")})
            snap = f"{live.get('app')}: {(live.get('text') or '')[:350]}"
            if snap not in seen:
                seen.append(snap)
            if not streamed and len(executed) >= 3 and executed[-1] == executed[-2] == executed[-3]:
                # A stepwise planner saw a fresh screen each time: hint once, stop at five in a row.
                if not stepwise or (len(executed) >= 5 and len(set(executed[-5:])) == 1):
                    if stepwise and progress_check is not None and progress_checks < 4:
                        progress_checks += 1
                        if progress_check(intent, list(annotated)):
                            step(rec(task_id=task_id, kind="gate", command=cmd.raw, gate="allow",
                                               note="repeated command; decider: task already complete"))
                            done = stop_round = True
                            break
                    blocked = "repeated command loop"
                    break
                history.append(f"(note: '{executed[-1]}' was done three times in a row without finishing; "
                               "it may already have worked - check the screen and do the next part, or done)")
            nav = all(c.startswith(("goto ", "open ")) or
                      used.get(parse(c).target or "", "").startswith(("Link:", "TabItem:", "MenuItem:"))
                      for c in executed[-2:]) if len(executed) >= 2 else False
            # any two alternating commands while the screen cycles through the same two states
            nav = nav or (len(screens) >= 4 and screens[-1] == screens[-3] and screens[-2] == screens[-4]
                         and screens[-1] != screens[-2])
            if not streamed and nav and len(executed) >= 4 and executed[-1] == executed[-3] and executed[-2] == executed[-4] \
                    and executed[-1] != executed[-2]:
                if len(executed) >= 6 and executed[-5] == executed[-1] and executed[-6] == executed[-2]:
                    if progress_check is not None and progress_checks < 4:
                        progress_checks += 1
                        if progress_check(intent, list(annotated)):
                            row = rec(task_id=task_id, kind="gate", command=cmd.raw, gate="allow",
                                                note="back and forth; decider: task already complete")
                            step(row)
                            done = stop_round = True
                            break
                    blocked = "going back and forth between two screens"
                    break
                history.append("(note: you are going back and forth between the same two screens; "
                               "do the next unfinished part of the task, or done if everything is finished)")
            # A stepwise planner (the real Nexus planner) gets a fresh observation after any action
            # that can change the screen, instead of trusting element numbers from before it.
            # (Runs after the loop guards: they used to be skipped for stepwise planners.)
            if stepwise and source == "planner" and cmd.verb not in ("type", "wait"):
                if hasattr(lines, "__next__"):      # a streamed reply: was there more after this line?
                    try:
                        next(lines)
                        history.append(f"(note: your last reply had more lines after {cmd.raw}; only the lines up to here ran "
                                       "because the screen was observed again. Check what is still left to do.)")
                    except StopIteration:
                        pass
                stop_round = True
                replan = True
                break
        if blocked is not None:
            break
        if stop_round and not replan:
            break
        if source in ("instant", "replay") and not replan:
            break
        if not got_any and source not in ("instant", "replay"):
            failures += 1
            if not (stepwise and failures <= 2):
                blocked = "planner produced no commands"
                break
            history.append("(your last reply was empty; write the next command)")
        lines = None  # ask the planner again with a fresh observation

    success = blocked is None and (done or source == "instant") and not paused
    if success and store is not None and not dry_run:
        if source == "planner":
            # per-step expectations carry the validation; `expect` stays empty so a skill recorded
            # across several screens is not rejected by the first screen alone
            store.save(intent, executed + ["done"], app, expect={}, steps=recorded_steps + [{"line": "done"}])
        elif source == "replay":
            store.mark_run(intent, app)
    state = "paused_by_user" if paused else ("done" if success else "blocked")
    return {"task_id": task_id, "source": source, "success": success, "state": state,
            "blocked": blocked, "executed": executed, "dry_run": dry_run}
