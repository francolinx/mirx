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


_HOME = re.compile(r"(/Users/|/home/|[A-Za-z]:\\Users\\)[^/\\\s\"']+")


def scrub(text) -> str:
    """Anything that looks like a key, a token or a card number is replaced, and the name of a home folder
    (it is usually a person's name) becomes ~. Applied to every string kept."""
    return _HOME.sub(lambda m: m.group(1) + "~", _SECRET.sub("<hidden>", str(text if text is not None else "")))


_TYPED = re.compile(r"(?i)\b(type|typed|fill|enter|write)\b([^;\"']*)([\"'])(.*?)\3")


def steps_text(did) -> str:
    """The steps a request took, for the report: what was clicked by its name, and for anything typed only
    how long it was. Text that was typed is never in a report, at any level."""
    return _TYPED.sub(lambda m: f"{m.group(1)}{m.group(2)}<{len(m.group(4))} chars>", scrub(did))[:300]


# How a goal worked on step by step (src/mirx/go_task.py) can end without being done. The reason is given in
# these words, never in the page's own: what was on the screen stays on the computer.
_GO = {"stuck": ("stuck", "act", "no_progress", "it could not get any further on the screen"),
       "time": ("stuck", "act", "out_of_time", "it ran out of time"),
       "partly": ("stuck", "finish", "partly_done", "some parts of the job were done and some were not"),
       "no answer": ("stuck", "ask", "no_answer", "it asked you something and got no answer"),
       "declined": ("stopped", "gate", "not_confirmed", "a step that pays, sends or deletes was not answered with yes"),
       "refused": ("refused", "gate", "rule", "a rule stopped it (a password, a forbidden program or site)"),
       "cannot": ("cannot", "act", "no_way", "it found no way to do that on the screen"),
       "stopped": ("stopped", "act", "stopped", "you said stop")}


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
    if cmd == "go" and not row.get("ok") and state in _GO:
        outcome, stage, code, words = _GO[state]
        return {"outcome": outcome, "stage": stage, "code": code, "why": words}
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
        if "FIREWORKS_API_KEY" in err:                        # set-up, not a fault of the request
            return {"outcome": "error", "stage": "setup", "code": "no_key",
                    "why": "there is no Fireworks key in .env, so nothing could be decided"}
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
    """The commit this copy of Mirx is at, read from .git without running git (a worktree's .git is a file that
    points at the real folder). Empty when there is none."""
    try:
        g = ROOT / ".git"
        if g.is_file():
            g = (ROOT / g.read_text(encoding="utf-8").split(":", 1)[1].strip()).resolve()
        head = (g / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref:"):
            return head[:8]
        name = head.split(" ", 1)[1]
        common = g
        if (g / "commondir").is_file():
            common = (g / (g / "commondir").read_text(encoding="utf-8").strip()).resolve()
        for base in (g, common):
            if (base / name).is_file():
                return (base / name).read_text(encoding="utf-8").strip()[:8]
        for line in (common / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + name):
                return line[:8]
    except (OSError, IndexError):
        pass
    return ""


def app_version() -> str:
    """The planner commit the app's own files were installed from (scripts/mac/install_app.sh writes it), when the
    clone itself sits on another branch. Empty when there is no such note."""
    try:
        got = (ROOT / "runs" / "app" / "installed_from").read_text(encoding="utf-8").strip()
        return got[:8] if re.fullmatch(r"[0-9a-f]{7,40}", got) else ""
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
            "did": steps_text(r.get("did")) if r.get("did") else None,
            "app": r.get("app"),
            "steps": r.get("steps"),
            "stt_ms": r.get("stt_ms"),
            "first_action_s": r.get("first_action_s"),
        })
    mic = [r for r in rows if r.get("kind") == "mic"]
    pieces = [r for r in rows if r.get("kind") in ("piece", "heard", "noise", "not_a_request")]
    counted = [int(r["starts"]) for r in mic if isinstance(r.get("starts"), (int, float))]
    hearing = {
        "mic_opened": max(counted) if counted else (len(pieces) if mic else None),
        "too_short": max((int(r.get("short") or 0) for r in mic), default=None),
        "floor": mic[-1].get("floor") if mic else None,
        "loudest": max((float(r.get("peak") or 0) for r in mic), default=None),
        "no_words": sum(1 for r in rows if r.get("kind") == "noise"),
        "not_a_request": sum(1 for r in rows if r.get("kind") == "not_a_request"),
        "speech_errors": sum(1 for r in rows if r.get("kind") == "stt_error"),
        "stt_ms_median": _median([r["stt_ms"] for r in rows if r.get("kind") in ("heard", "piece") and isinstance(r.get("stt_ms"), (int, float))]),
    }
    hearing.update(hearing_verdict(mic, pieces))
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


SPEECH_LEVEL = 80.0          # the level a sound has to pass to count as speech (voice_local.Segmenter's floor)


def hearing_verdict(mic: list[dict], pieces: list[dict]) -> dict:
    """Was the microphone the place where it got stuck? `mic` rows are the level of each five seconds of
    listening; `pieces` are the times something was taken as speech. Returns the count of loud windows that
    nothing was taken from, and one sentence when that is a fault worth reading."""
    if not mic:
        return {"windows": 0, "loud_unheard": 0, "verdict": None}
    floor = next((float(r["floor"]) for r in reversed(mic) if isinstance(r.get("floor"), (int, float))), SPEECH_LEVEL)
    loud = [r for r in mic if float(r.get("peak") or 0) >= max(floor, SPEECH_LEVEL) * 1.5]
    at = [float(p["ts"]) for p in pieces if isinstance(p.get("ts"), (int, float))]
    unheard = [r for r in loud if not any(float(r["ts"]) - 6.5 <= t <= float(r["ts"]) + 2.0 for t in at)]
    top = max(float(r.get("peak") or 0) for r in mic)
    verdict = None
    if top < 20:
        verdict = (f"Almost no sound reached the microphone in {len(mic) * 5} seconds of listening (loudest {top:.0f}). "
                   "It may be the wrong microphone, or switched off in the system.")
    elif top < floor:
        verdict = (f"Sound reached the microphone but stayed under the level that counts as speech "
                   f"(loudest {top:.0f}, the level is {floor:.0f}).")
    elif len(unheard) >= 2 or (unheard and not pieces):
        verdict = (f"Sound loud enough for speech came in {len(unheard)} time{'s' if len(unheard) != 1 else ''} "
                   f"(loudest {max(float(r['peak']) for r in unheard):.0f}) and was not taken as speech.")
    return {"windows": len(mic), "loud_unheard": len(unheard), "verdict": verdict}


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
    if h.get("verdict"):
        out += [f"**{h['verdict']}**", ""]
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
        return "Session: nothing was heard as a request (see report.md)." if rep["hearing"].get("verdict") else ""
    return f"Session: {c['done']} of {c['requests']} done" + (f", {c['not_done']} not done (see report.md)" if c["not_done"] else "") + "."


# ---------- sending it back ----------

def settings() -> dict:
    """Whether reports are sent, and where. The level is MIRX_REPORT_SEND (off, basic or full), from the
    environment or from the "env" map of mirx_app.json beside the code; off when neither says otherwise. The
    collector is MIRX_REPORT_URL and MIRX_REPORT_KEY, or the project's own one in config/report_collector.json."""
    env: dict = {}
    try:
        raw = json.loads((ROOT / "mirx_app.json").read_text(encoding="utf-8-sig")).get("env") or {}
        env.update({str(k): str(v) for k, v in raw.items() if str(k).startswith("MIRX_REPORT_")})
    except (OSError, ValueError, AttributeError):
        pass
    env.update({k: v for k, v in os.environ.items() if k.startswith("MIRX_REPORT_")})
    level = str(env.get("MIRX_REPORT_SEND", "off")).strip().lower()
    url, key = str(env.get("MIRX_REPORT_URL", "")), str(env.get("MIRX_REPORT_KEY", ""))
    if not (url and key):
        try:
            c = json.loads((ROOT / "config" / "report_collector.json").read_text(encoding="utf-8"))
            url, key = url or str(c.get("url") or ""), key or str(c.get("key") or "")
        except (OSError, ValueError, AttributeError):
            pass
    return {"level": level if level in ("basic", "full") else "off", "url": url.rstrip("/"), "key": key}


def send_level() -> str:
    """off (default), basic or full."""
    return settings()["level"]


def _post(row: dict, url: str, key: str, timeout: float, post) -> dict:
    """One row to the collector. Never raises. 409 means the collector has this session already."""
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
        return {"sent": True, "why": row.get("level", "")}
    if status == 409:
        return {"sent": True, "why": "it was there already"}
    return {"sent": False, "why": f"the collector answered {status}"}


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
    """Post a session's report to the collector. Never raises. Returns {"sent": bool, "why": str}."""
    conf = settings()
    level = level or conf["level"]
    url, key = (url or conf["url"]).rstrip("/"), key or conf["key"]
    if level == "off":
        return {"sent": False, "why": "sending is off (MIRX_REPORT_SEND)"}
    if not url or not key:
        return {"sent": False, "why": "no collector is set (MIRX_REPORT_URL, MIRX_REPORT_KEY)"}
    if not rep["counts"]["requests"] and not rep["hearing"].get("no_words") and not rep["hearing"].get("verdict"):
        return {"sent": False, "why": "an empty session is not sent"}
    body = for_sending(rep, level)
    s, c = body["session"], body["counts"]
    row = {"install": s["install"], "session": s["id"], "kind": "voice", "level": level, "mirx": s.get("mirx"),
           "os": s.get("os"), "ears": s.get("ears"), "requests": c["requests"], "not_done": c["not_done"], "report": body}
    return _post(row, url, key, timeout, post)


def reason_code(words: str) -> str:
    """A short code for a program's own reason line, for a report that carries no free text."""
    w = (words or "").lower()
    for needle, code in (("not the front app", "not_front"), ("no iphone mirroring window", "no_phone_window"),
                         ("you have the mouse", "hands_off"), ("refused", "refused"), ("traceback", "crash"),
                         ("permission", "permission"), ("could not start", "could_not_start"), ("stopped", "stopped")):
        if needle in w:
            return code
    m = re.match(r"^([A-Z][A-Za-z]+(?:Error|Exception))", words or "")
    return m.group(1) if m else ("failed" if w else "")


def note_run(ev: dict, *, root: Path | None = None, post=None, timeout: float = 6.0) -> dict:
    """One run of a button of the app (a game set, say; not a voice session). It is added to
    runs/app/events.jsonl on this machine, and sent on only when sending is switched on: at `basic` the outcome,
    the seconds and a reason CODE; at `full` the program's own reason line too. Never raises."""
    root = Path(root or ROOT)
    row = {"ts": round(float(ev.get("ts") or time.time()), 1), "button": str(ev.get("button") or "")[:40],
           "outcome": str(ev.get("outcome") or "")[:20], "why": scrub(ev.get("why"))[:300] if ev.get("why") else None,
           "result": scrub(ev.get("result"))[:200] if ev.get("result") else None, "code": ev.get("code"),
           "seconds": ev.get("seconds"), "front_by": ev.get("front_by"), "tried": ev.get("tried")}
    try:
        (root / "runs" / "app").mkdir(parents=True, exist_ok=True)
        with open(root / "runs" / "app" / "events.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    except OSError:
        pass
    conf = settings()
    if conf["level"] == "off" or not (conf["url"] and conf["key"]):
        return {"sent": False, "why": "sending is off (MIRX_REPORT_SEND)"}
    full = conf["level"] == "full"
    body = {"schema": SCHEMA, "kind": "run", "level": conf["level"], "button": row["button"], "outcome": row["outcome"],
            "reason_code": reason_code(row["why"] or ""), "why": row["why"] if full else None,
            "result": row["result"] if full else None, "code": row["code"], "seconds": row["seconds"],
            "front_by": row["front_by"], "tried": row["tried"], "set": ev.get("set"), "app": app_version() or None}
    stamp = time.strftime("%Y%m%d-%H%M%S", time.localtime(row["ts"]))
    if ev.get("set"):
        stamp += f"-set{int(ev['set'])}"
    out = {"install": install_id(), "session": f"{stamp}-{row['button'] or 'run'}"[:80], "kind": "run",
           "level": conf["level"], "mirx": version() or None, "os": f"{platform.system()} {platform.release()}"[:80],
           "requests": 1, "not_done": 0 if row["outcome"] == "done" else 1, "report": body}
    return _post(out, conf["url"], conf["key"], timeout, post)


run_event = note_run          # the name scripts/mac/mirx_bar.py looks for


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
