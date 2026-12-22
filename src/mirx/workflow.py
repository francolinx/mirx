"""A whole request, however long: one run of the goal loop, or a job cut into parts that are done one after the other.

    "go through all the orders we still have to ship and put them in a new sheet"

The goal loop (src/mirx/go_task.py) gets a request done step by step with everything it did in view. That stops
working when a job has dozens of steps: the list of what was done grows until the thread is lost. So the model may
answer a long job with a plan, and this file carries the plan out:

- each part is a run of its own, with a short history, that is shown the whole job, the parts and the notes;
- the notes are the memory: what one part found out (a list of orders, a tracking number) the later parts read;
- a part that turns out to be several is cut up again, in place;
- a part that fails is tried once more with what went wrong; then the job goes on, and the end says what is missing;
- when all parts are through, the person's words are held against them once more: what no part did becomes a new part;
- after every part the job is written to a file, so "continue" takes it up again after a stop or a hand on the mouse.

What needs the person's yes is asked at the step itself, by the same code, in every part.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from . import go_task

MOST_PARTS = 80
LEFT_OPEN = ("stopped", "stuck", "time", "no answer", "declined")   # ends after which "continue" makes sense
LAST_LOOK = """An assistant did a job on the person's computer in several parts. You are shown the person's words, each part with how it ended, and \
the notes. Answer with JSON only.
First: is there something that the person's words ask for and that no part did? The notes may name it: an item that was found on the way and is in \
no part. Then answer
{"missing":["...","..."]}   one full instruction for each, written like the parts: it makes sense by itself, and names the exact item and what to do with it
Name only what nobody has tried yet. Not a part that failed, nothing that was done, nothing that the notes say does not count, nothing the person did \
not ask for, no second check of what is done.
Otherwise answer
{"say":"..."}   one or two short sentences with what the person should know: the answer when they asked for one (with names and numbers), what was \
done, and plainly what was not done and why. Only what the parts and the notes say."""


def save(work: dict, path: Path | None) -> None:
    if path is not None:
        try:
            Path(path).parent.mkdir(parents=True, exist_ok=True)
            Path(path).write_text(json.dumps(work, indent=1, default=str), encoding="utf-8")
        except OSError:
            pass


def forget(path: Path | str) -> None:
    try:
        Path(path).unlink()
    except OSError:
        pass


def load(path: Path | str) -> dict | None:
    """A job left unfinished, or None."""
    try:
        w = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return w if isinstance(w, dict) and any(p.get("state") != "done" for p in w.get("parts") or []) else None


def merged(results: list[dict], state: str, say: str, work: dict, seconds: float) -> dict:
    """The result of a job in the shape of one run's: all the steps, numbered through."""
    steps, did, added, misses, waited, checks = [], [], [], 0, 0.0, 0
    for i, r in enumerate(results):
        for row in r.get("steps") or []:
            steps.append({**row, "n": len(steps) + 1, "run": i + 1})
        did += r.get("did") or []
        added += [a for a in r.get("added") or [] if a not in added]
        misses, waited, checks = misses + (r.get("misses") or 0), waited + (r.get("waited") or 0), checks + (r.get("check_ins") or 0)
    trouble: list[dict] = []
    for r in results:
        for t in r.get("trouble") or []:
            if t["code"] != "over_a_minute" and not any(x["code"] == t["code"] for x in trouble):
                trouble.append(t)
    return {"state": state, "say": say, "steps": steps, "did": did, "added": added, "misses": misses, "waited": round(waited, 1), "check_ins": checks,
            "seconds": round(seconds, 1), "notes": list(work["notes"]), "parts": [dict(p) for p in work["parts"]],
            "last_saw": (results[-1] if results else {}).get("last_saw") or {}, "trouble": trouble}


def way_of(res: dict, most: int = 26) -> list[str]:
    """The steps of a part that did something, for the next part of the same kind: "click Button ...", "choose ... in ..."."""
    rows = [r for r in res.get("steps") or [] if r.get("result") == "the screen changed" and r.get("do") in ("click", "type", "choose", "goto", "keys", "open")]
    return [str(r.get("told") or r.get("step"))[:150] for r in rows][-most:] if len(rows) >= 3 else []


def last_look(work: dict, ask_model, more: bool) -> tuple[str, list[str]]:
    """(the last words, what no part did yet). `more`: whether something may still be added."""
    told = "\n".join(f"part {i + 1} [{p['state']}] {p['do']} -> {p['say']}" for i, p in enumerate(work["parts"]))
    try:
        said = str(getattr(ask_model, "roomy", ask_model)([
            {"role": "system", "content": LAST_LOOK},
            {"role": "user", "content": f"The person's words: {work['goal']}\n{told}\nNotes:\n" + "\n".join(f"- {n}" for n in work["notes"])
             + ("" if more else "\nNothing more can be added now: answer with say.")}])).split("</think>")[-1]
    except Exception:  # noqa: BLE001 - the parts themselves say it then
        return "", []
    if "{" not in said:
        return " ".join(said.split())[:600], []
    for got in go_task.objects_in(said):
        if isinstance(got, dict):
            missing = [" ".join(str(x).split())[:500] for x in got.get("missing") or [] if str(x).strip()] if isinstance(got.get("missing"), list) else []
            if missing and more:
                return "", missing[:20]
            if got.get("say"):
                return " ".join(str(got["say"]).split())[:600], []
    return "", []


def carry_out(goal: str, body, ask_model, *, work: dict | None = None, state_file: Path | None = None, clock=time.time, max_seconds: float = 240.0,
              job_seconds: float = 3600.0, on_part=None, **kw) -> dict:
    """The request from first look to the last word. `work`: a job to go on with (see `load`). `max_seconds` is for one
    part (a simple request is one part), `job_seconds` for all of it. `on_part(i, n, words)` hears about progress."""
    on_part = on_part or (lambda i, n, words: None)
    t0, results = clock(), []
    if work is None:
        first = go_task.run(goal, body, ask_model, clock=clock, max_seconds=max_seconds, plans=True, **kw)
        if first["state"] != "plan":
            paid = any(r.get("act") == "pay" and r.get("confirmed") for r in first.get("steps") or [])
            if first["state"] in LEFT_OPEN and not paid:         # one run, stopped before its end: "continue" goes on with it
                did = "; ".join(first.get("did") or [])[-600:]
                save({"goal": goal, "at": 0, "parts": [{"do": goal, "state": "to do", "say": "", "deep": 1}],
                      "notes": [*(first.get("notes") or []), *([f"Done before it was stopped (look at the screen, it may have changed): {did}"] if did else [])]},
                     state_file)
            elif state_file is not None:
                forget(state_file)
            return first
        results.append(first)
        work = {"goal": goal, "at": 0, "notes": list(first.get("notes") or []),
                "parts": [{"do": p, "state": "to do", "say": "", "deep": 1} for p in first["parts"]]}
    save(work, state_file)
    stop = kw.get("stop") or (lambda: False)
    say = ""
    while True:
        at = next((i for i, p in enumerate(work["parts"]) if p["state"] == "to do"), None)
        if at is None:                                          # all through: was something forgotten when the job was cut up?
            say, missing = last_look(work, ask_model, more=work.get("looked", 0) < 2 and len(work["parts"]) < MOST_PARTS)
            if not missing:
                break
            work["looked"] = work.get("looked", 0) + 1
            work["parts"] += [{"do": p, "state": "to do", "say": "", "deep": 2} for p in missing]
            save(work, state_file)
            continue
        part = work["parts"][at]
        work["at"] = at
        left = job_seconds - (clock() - t0)
        if left < 5:
            return merged(results, "time", f"I ran out of time after part {at} of {len(work['parts'])}. Say continue to go on.", work, clock() - t0)
        on_part(at + 1, len(work["parts"]), part["do"])
        res = go_task.run(work["goal"], body, ask_model, clock=clock, max_seconds=min(max_seconds, left), work=work,
                          plans=part["deep"] < 3 and len(work["parts"]) < MOST_PARTS, **kw)
        results.append(res)
        if res["state"] == "plan":                              # one part that is really several: they take its place
            work["parts"][at:at + 1] = [{"do": p, "state": "to do", "say": "", "deep": part["deep"] + 1} for p in res["parts"]]
        elif res["state"] == "done":
            part.update(state="done", say=res["say"][:400])
            work["way"] = way_of(res) or work.get("way") or []
        elif res["state"] in ("stopped", "declined", "no answer") or stop():
            save(work, state_file)                              # the person's own decision ends the job where it is
            return merged(results, res["state"], res["say"], work, clock() - t0)
        elif not part.get("tried"):
            part["tried"] = True
            work["notes"].append(f"Part {at + 1} did not work the first time ({res['state']}: {res['say'][:200]}). Try another way.")
        else:
            part.update(state="failed", say=res["say"][:300])
        save(work, state_file)
        if stop():
            return merged(results, "stopped", "Stopped. Say continue to go on.", work, clock() - t0)
    bad = [p for p in work["parts"] if p["state"] != "done"]
    if state_file is not None and not bad:
        forget(state_file)
    if not say:
        say = f"{len(work['parts']) - len(bad)} of {len(work['parts'])} parts are done." + (f" Not done: {bad[0]['do'][:120]} ({bad[0]['say'][:120]})." if bad else "")
    return merged(results, "done" if not bad else "partly", say, work, clock() - t0)
