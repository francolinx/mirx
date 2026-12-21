"""After every session: what Mirx was asked, what it did, where it got stuck and why.

Franco, 21 December: "every command it gets and it fails, there should be an event log ... after every session
and run it's coming back to me ... where things got stuck and the reason why ... especially as we grow with
more users."

Three parts:

1. **The event log.** Voice mode already writes every event of a session to `runs/voice/<time>/voice.jsonl`
   (what the microphone took for speech, what was heard, how it was decided, each result) and every model
   call to `ledger.jsonl` beside it. Nothing new is recorded here.
2. **The report.** `build(folder)` turns those two files into one answer per request: done, refused, cannot,
   stuck, paused, stopped or error, with the stage it stopped at (hear, decide, gate, act, finish) and the
   reason in plain words. `write(folder)` saves it as `report.json` and `report.md` in the session's folder.
3. **Sending it back.** `send(report)` posts it to a collector the owner controls. It is OFF unless
   MIRX_REPORT_SEND says otherwise, and it sends at one of two levels:

   * `basic`: the outcome, stage and reason code of each request, timings, counts and the version. No words
     that were spoken, no names of windows or controls, no text that was typed.
   * `full`: the above plus the words of each request, the steps taken and the reasons in full. For the
     owner's own machines.

   Never sent at any level: audio, screenshots, the text of a window, words that were heard but were not a
   request (a conversation in the room), keys or anything that looks like one.

    python -m mirx.session_report runs/voice/20261221-034016     write and print one session's report
    python -m mirx.session_report --last 5                       the last five sessions, the failures first
"""
from __future__ import annotations

import json
import os
import platform
import re
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

SCHEMA = 1
ROOT = Path(__file__).resolve().parents[2]
OUTCOMES = ("done", "refused", "cannot", "stuck", "paused", "stopped", "error", "heard only")
NOT_DONE = ("refused", "cannot", "stuck", "error")

# How a task that ended "blocked" says so (src/mirx/executor.py), and what that means to a person.
_BLOCKED = (
    ("step limit reached", "finish", "step_limit", "it ran out of steps before it was finished"),
    ("unparseable command", "decide", "bad_step", "the model wrote a step that could not be read"),
    ("not approved:", "gate", "needs_approval", "the step needs an approval and there was nobody to ask"),
    ("could not do it:", "decide", "model_gave_up", "the model said it could not do it"),
    ("stale element", "act", "screen_changed", "the thing it meant to use was gone when it looked again"),
    ("typing on a phone surface", "gate", "phone_typing_off", "typing on the phone is switched off"),
    ("action failed:", "act", "action_failed", "a click or a key did not go through"),
    ("repeated command loop", "finish", "loop", "it kept doing the same step"),
    ("going back and forth", "finish", "loop", "it went back and forth between two screens"),
    ("planner produced no commands", "decide", "no_step", "the model gave no step"),
)
_SECRET = re.compile(r"(?:sk-|fw_|fpk_|sb_secret_|ghp_|xox[bap]-)[A-Za-z0-9_\-]{6,}|\b(?:\d[ -]?){13,19}\b|"
                     r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")


def scrub(text) -> str:
    """Anything that looks like a key, a token or a card number is replaced. Applied to every string kept."""
    return _SECRET.sub("<hidden>", str(text if text is not None else ""))


def classify(row: dict) -> dict:
    """One result row of voice.jsonl -> outcome, the stage it stopped at, a reason code and the reason in words."""
    state = str(row.get("state") or "")
    err = str(row.get("error") or "")
    blocked = str(row.get("blocked") or "")
    cmd = str(row.get("command") or "")
    if cmd == "real":
        if row.get("ok"):
            return {"outcome": "done", "stage": None, "code": None, "why": None}
        return {"outcome": "refused", "stage": "gate", "code": "word_not_typed",
                "why": "real desktop was not switched on: the word was not typed in the box"}
    if state == "cannot":
        return {"outcome": "cannot", "stage": "decide", "code": "not_possible_yet", "why": err or "it has no way to do that yet"}
    if state.startswith("refused"):
        return {"outcome": "refused", "stage": "gate", "code": "real_mode_off", "why": state.split(":", 1)[-1].strip()}
    if state == "no window in front":
        return {"outcome": "stuck", "stage": "act", "code": "no_window", "why": "there was no window in front to work in"}
    if state == "paused_by_user":
        return {"outcome": "paused", "stage": "act", "code": "hands_off", "why": "you took the mouse or keyboard"}
    if state == "blocked" or (blocked and not row.get("ok")):
        for prefix, stage, code, words in _BLOCKED:
            if blocked.startswith(prefix):
                rest = blocked[len(prefix):].strip(" :")
                return {"outcome": "stuck", "stage": stage, "code": code, "why": words + (f" ({rest})" if rest else "")}
        if blocked:                                           # a rule of the policy gate (config/policy.toml)
            return {"outcome": "refused", "stage": "gate", "code": "policy", "why": blocked}
        return {"outcome": "stuck", "stage": "finish", "code": "not_finished", "why": "it stopped before the work was whole"}
    if row.get("ok") is False or (err and not row.get("ok")):
        if re.match(r"^[A-Z][A-Za-z]+(Error|Exception|Timeout)?:", err):
            return {"outcome": "error", "stage": "run", "code": err.split(":", 1)[0], "why": err}
        low = err.lower()
        if any(w in low for w in ("refused", "not allowed", "forbidden", "password", "never")):
            return {"outcome": "refused", "stage": "gate", "code": "rule", "why": err}
        return {"outcome": "stuck", "stage": "act", "code": "not_done", "why": err or "it did not get it done"}
    return {"outcome": "done", "stage": None, "code": None, "why": None}


def _rows(path: Path) -> list[dict]:
    out = []
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except OSError:
        pass
    return out


def version() -> str:
    """The commit this copy of Mirx is at, read from .git without running git. Empty when there is none."""
    try:
        head = (ROOT / ".git" / "HEAD").read_text(encoding="utf-8").strip()
        if head.startswith("ref:"):
            ref = ROOT / ".git" / head.split(" ", 1)[1]
            if ref.is_file():
                return ref.read_text(encoding="utf-8").strip()[:8]
            for line in (ROOT / ".git" / "packed-refs").read_text(encoding="utf-8").splitlines():
                if line.endswith(head.split(" ", 1)[1]):
                    return line[:8]
            return ""
        return head[:8]
    except OSError:
        return ""


def install_id() -> str:
    """A random name for this copy of Mirx, made once and kept in ~/.cache/mirx/install_id. It says that two
    reports came from the same machine and nothing else: it is not the computer's or the person's name."""
    f = Path(os.environ.get("MIRX_STATE") or (Path.home() / ".cache" / "mirx")) / "install_id"
    try:
        got = f.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"[0-9a-f]{16,32}", got):
            return got
    except OSError:
        pass
    got = uuid.uuid4().hex[:20]
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(got, encoding="utf-8")
    except OSError:
        pass
    return got


def build(folder: Path | str) -> dict:
    """The report of one voice session, as data. Reads voice.jsonl and ledger.jsonl in `folder`."""
    folder = Path(folder)
    rows = _rows(folder / "voice.jsonl")
    led = _rows(folder / "ledger.jsonl")
    meta = next((r for r in rows if r.get("kind") == "session"), {})
    ts = [r["ts"] for r in rows if isinstance(r.get("ts"), (int, float))]
    heard_at: dict = {}
    for r in rows:
        if r.get("kind") == "heard" and r.get("text"):
            heard_at[str(r["text"])] = r
    requests = []
    for r in rows:
        if r.get("kind") != "result":
            continue
        c = classify(r)
        if meta.get("hear_only") and c["outcome"] == "done":
            c = {**c, "outcome": "heard only"}                # a check run: decided, and nothing was done
        h = heard_at.get(str(r.get("text") or ""), {})
        requests.append({
            "n": len(requests) + 1,
            "at": time.strftime("%H:%M:%S", time.localtime(r["ts"])) if isinstance(r.get("ts"), (int, float)) else None,
            "heard": scrub(r.get("text"))[:300],
            "source": h.get("source"),
            "action": r.get("command"),
            "decided_by": r.get("decided_by"),
            **c,
            "why": scrub(c["why"])[:300] if c["why"] else None,
            "did": scrub(r.get("did"))[:300] if r.get("did") else None,
            "app": r.get("app"),
            "steps": r.get("steps"),
            "stt_ms": r.get("stt_ms"),
            "first_action_s": r.get("first_action_s"),
        })
    mic = [r for r in rows if r.get("kind") == "mic"]
    hearing = {
        "mic_opened": max((int(r.get("starts") or 0) for r in mic), default=None),
        "too_short": max((int(r.get("short") or 0) for r in mic), default=None),
        "floor": mic[-1].get("floor") if mic else None,
        "loudest": max((float(r.get("peak") or 0) for r in mic), default=None),
        "no_words": sum(1 for r in rows if r.get("kind") == "noise"),
        "not_a_request": sum(1 for r in rows if r.get("kind") == "not_a_request"),
        "speech_errors": sum(1 for r in rows if r.get("kind") == "stt_error"),
        "stt_ms_median": _median([r["stt_ms"] for r in rows if r.get("kind") == "heard" and isinstance(r.get("stt_ms"), (int, float))]),
    }
    counts = {o: sum(1 for q in requests if q["outcome"] == o) for o in OUTCOMES}
    served: dict = {}
    for r in led:
        if r.get("served_model") and r.get("kind") in ("plan", "decide", "extract", "strategy"):
            served[str(r["served_model"])] = served.get(str(r["served_model"]), 0) + 1
    report = {
        "schema": SCHEMA,
        "session": {
            "id": folder.name, "install": install_id(), "mirx": meta.get("mirx") or version(),
            "os": meta.get("os") or f"{platform.system()} {platform.release()}",
            "ears": meta.get("ears"), "started": min(ts) if ts else None, "ended": max(ts) if ts else None,
            "minutes": round((max(ts) - min(ts)) / 60, 1) if ts else None,
            "real_desktop": any(r.get("kind") == "real" and r.get("on") for r in rows),
        },
        "counts": {"requests": len(requests), **counts,
                   "not_done": sum(counts[o] for o in NOT_DONE)},
        "hearing": hearing,
        "requests": requests,
        "models": {"calls": sum(served.values()), "served": served,
                   "cost_usd": round(sum(float(r.get("cost_usd") or 0) for r in led), 6) or None},
    }
    return report


def _median(xs: list) -> float | None:
    xs = sorted(x for x in xs if x is not None)
    return xs[len(xs) // 2] if xs else None


def to_markdown(rep: dict) -> str:
    s, c, h = rep["session"], rep["counts"], rep["hearing"]
    when = time.strftime("%d %b %Y, %H:%M", time.localtime(s["started"])) if s.get("started") else s["id"]
    out = [f"# Mirx session, {when}", ""]
    out.append(f"{c['requests']} request{'s' if c['requests'] != 1 else ''}: {c['done']} done, {c['not_done']} not done"
               + (f", {c['paused']} paused by you" if c.get("paused") else "")
               + (f", {c['stopped']} stopped" if c.get("stopped") else "") + ". "
               + (f"Ears: {s['ears']}. " if s.get("ears") else "") + (f"Mirx {s['mirx']}. " if s.get("mirx") else "")
               + (f"{s['minutes']} minutes." if s.get("minutes") is not None else ""))
    bad = [q for q in rep["requests"] if q["outcome"] in NOT_DONE]
    out += ["", "## Not done, and why", ""]
    if bad:
        out += ["| # | Time | Said | It ended | Stopped at | Why |", "| --- | --- | --- | --- | --- | --- |"]
        for q in bad:
            out.append(f"| {q['n']} | {q['at'] or ''} | {_cell(q['heard'])} | {q['outcome']} | {q['stage'] or ''} | {_cell(q['why'])} |")
    else:
        out.append("Nothing failed in this session.")
    out += ["", "## Hearing", ""]
    bits = []
    if h.get("mic_opened") is not None:
        bits.append(f"The microphone took sound for speech {h['mic_opened']} times"
                    + (f" ({h['too_short']} were too short to be words)" if h.get("too_short") else ""))
    bits.append(f"{c['requests']} became requests")
    if h.get("no_words"):
        bits.append(f"{h['no_words']} had no usable words")
    if h.get("not_a_request"):
        bits.append(f"{h['not_a_request']} were speech that was not a request")
    if h.get("speech_errors"):
        bits.append(f"the speech model failed {h['speech_errors']} times")
    out.append("; ".join(bits) + "." + (f" Turning speech into text took {h['stt_ms_median']} ms at the median." if h.get("stt_ms_median") else ""))
    out += ["", "## Every request", "", "| # | Time | Said | Action | Decided by | It ended | First action | Steps |",
            "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for q in rep["requests"]:
        fa = f"{q['first_action_s']} s" if q.get("first_action_s") is not None else ""
        out.append(f"| {q['n']} | {q['at'] or ''} | {_cell(q['heard'])} | {q['action'] or ''} | {_cell(q['decided_by'])} | "
                   f"{q['outcome']} | {fa} | {_cell(q['did']) if q.get('did') else (q['steps'] if q.get('steps') is not None else '')} |")
    m = rep.get("models") or {}
    if m.get("calls"):
        out += ["", f"Model calls: {m['calls']}" + (f", list price ${m['cost_usd']}" if m.get("cost_usd") else "") + "."]
    return "\n".join(out) + "\n"


def _cell(text) -> str:
    return str(text or "").replace("|", "/").replace("\n", " ")[:160]


def write(folder: Path | str) -> dict:
    """Build the report and save report.json and report.md in the session's folder. Returns the report."""
    folder = Path(folder)
    rep = build(folder)
    try:
        (folder / "report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
        (folder / "report.md").write_text(to_markdown(rep), encoding="utf-8")
    except OSError:
        pass
    return rep


def one_line(rep: dict) -> str:
    """What the pill says when a session ends."""
    c = rep["counts"]
    if not c["requests"]:
        return ""
    return f"Session: {c['done']} of {c['requests']} done" + (f", {c['not_done']} not done (see report.md)" if c["not_done"] else "") + "."


# ---------- sending it back ----------

def send_level() -> str:
    """off (default), basic or full: MIRX_REPORT_SEND."""
    lvl = os.environ.get("MIRX_REPORT_SEND", "off").strip().lower()
    return lvl if lvl in ("basic", "full") else "off"


def for_sending(rep: dict, level: str) -> dict:
    """The copy of a report that may leave the machine at this level."""
    out = json.loads(json.dumps(rep))
    out["level"] = level
    if level != "full":
        for q in out["requests"]:
            q["heard"] = None                   # no words that were spoken
            q["did"] = None                     # no names of controls, no text that was typed
            q["app"] = None                     # no names of windows or programs
            q["why"] = None                     # the reason stays as its code
    return out


def send(rep: dict, *, level: str | None = None, url: str | None = None, key: str | None = None,
         timeout: float = 6.0, post=None) -> dict:
    """Post a report to the owner's collector. Never raises. Returns {"sent": bool, "why": str}."""
    level = level or send_level()
    url = (url or os.environ.get("MIRX_REPORT_URL") or "").rstrip("/")
    key = key or os.environ.get("MIRX_REPORT_KEY") or ""
    if level == "off":
        return {"sent": False, "why": "sending is off (MIRX_REPORT_SEND)"}
    if not url or not key:
        return {"sent": False, "why": "no collector is set (MIRX_REPORT_URL, MIRX_REPORT_KEY)"}
    if not rep["counts"]["requests"] and not rep["hearing"].get("no_words"):
        return {"sent": False, "why": "an empty session is not sent"}
    body = for_sending(rep, level)
    s, c = body["session"], body["counts"]
    row = {"install": s["install"], "session": s["id"], "level": level, "mirx": s.get("mirx"), "os": s.get("os"),
           "ears": s.get("ears"), "requests": c["requests"], "not_done": c["not_done"], "report": body}
    data = json.dumps(row).encode("utf-8")
    req = urllib.request.Request(f"{url}/rest/v1/mirx_reports", data=data, method="POST", headers={
        "apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Prefer": "return=minimal"})
    try:
        status = post(req, timeout) if post else urllib.request.urlopen(req, timeout=timeout).status
    except urllib.error.HTTPError as exc:
        status = exc.code
    except Exception as exc:  # noqa: BLE001 - no network is not a fault of the session
        return {"sent": False, "why": f"{type(exc).__name__}"}
    if status in (200, 201, 204):
        return {"sent": True, "why": level}
    if status == 409:
        return {"sent": True, "why": "it was there already"}
    return {"sent": False, "why": f"the collector answered {status}"}


def finish(folder: Path | str) -> dict:
    """Called when a session ends: write the report, send it if that is switched on, and remember that it went."""
    folder = Path(folder)
    rep = write(folder)
    res = send(rep)
    if res["sent"]:
        try:
            (folder / "report.sent").write_text(res["why"], encoding="utf-8")
        except OSError:
            pass
    return {"report": rep, **res}


def send_pending(runs: Path | str, limit: int = 20) -> int:
    """Reports of earlier sessions that never went (the pill was closed hard, or there was no network)."""
    if send_level() == "off":
        return 0
    n = 0
    try:
        folders = sorted((p for p in Path(runs).iterdir() if p.is_dir()), reverse=True)[:limit]
    except OSError:
        return 0
    for f in folders:
        if (f / "voice.jsonl").is_file() and not (f / "report.sent").exists():
            if finish(f)["sent"]:
                n += 1
    return n


def main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="What Mirx was asked, what it did, where it got stuck and why.")
    ap.add_argument("folder", nargs="?", help="one session's folder (runs/voice/<time>)")
    ap.add_argument("--last", type=int, default=0, help="the last N sessions, their failures first")
    ap.add_argument("--runs", default=str(ROOT / "runs" / "voice"))
    args = ap.parse_args(argv)
    if args.folder:
        print(to_markdown(write(args.folder)))
        return 0
    folders = sorted((p for p in Path(args.runs).iterdir() if (p / "voice.jsonl").is_file()), reverse=True)[:max(1, args.last or 5)]
    for f in folders:
        rep = write(f)
        c = rep["counts"]
        print(f"{f.name}: {c['requests']} requests, {c['done']} done, {c['not_done']} not done")
        for q in rep["requests"]:
            if q["outcome"] in NOT_DONE:
                print(f"   {q['at']}  {q['outcome']:8s} at {q['stage'] or '-':7s} \"{q['heard'][:60]}\": {q['why']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
