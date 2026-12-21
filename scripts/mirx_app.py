"""Mirx as an app: one click, and Mirx is listening. No terminal.

    pythonw scripts/mirx_app.py                 Windows; the shortcut from scripts\\make_app_shortcut.ps1 runs this:
                                                voice control and nothing else (one pill, listening)
    pythonw scripts/mirx_app.py --panel         the older pill with buttons under it (drawing, the picture book)
    python  scripts/mirx_app.py --buttons FILE  another set of buttons (the panel)

Since 21 Dec the icon opens voice control only: the panel came up behind the voice pill and looked like an
old version of Mirx (Franco). MIRX_APP_PANEL=1 makes the panel the default again.

The buttons come from a JSON file: `mirx_app.json` in the repository's top folder when it is there (your
own buttons for this machine; not tracked by Git), otherwise `config/app_buttons.json`. A button has an
id, the words on it and the command it runs (a list; a first word "python" means this interpreter).
A Mirx program shows its own pill, so this one steps aside while the program runs and comes back when it
ends. For a command that shows no pill itself set "pill": "mine" (this pill stays up and says it is
running: a game loop, say) or "pill": "hide" (this pill leaves the screen until the command ends: a
video player that should have the screen to itself).
The square stops the running program, the X closes Mirx.

You can speak to it. While the pill is up the microphone listens (the ring on the microphone button):
say a button's name ("draw a monkey", "Mirx, say hello") and it starts as if you had clicked it; say
"stop" and what is running stops. The pill shows what it heard. The speech is turned into text on this
computer (local Whisper) and matched with the buttons' names and the stop words here: no model is
asked and nothing is sent anywhere. Windows only for now; `--no-voice` or MIRX_APP_VOICE=0 turns it off.

    {"title": "Mirx", "hint": "Click a button",
     "env_file": "C:/path/to/another/.env",          optional: where the key is, when not in ./.env
     "start": "voice",                               optional: this button starts by itself when Mirx opens
     (a button may say "loop": true: when its command ends well it starts again, until Stop)
     "env": {"MIRX_REPORT_SEND": "off"},             optional: MIRX_ settings for the programs the buttons start
     "buttons": [{"id": "monkey", "text": "Draw a monkey",
                  "run": ["python", "scripts/sketch_paint.py", "a monkey"]}]}

"start" names a button (one id, or one per system like "buttons"). With the Voice control button there,
opening Mirx is opening voice control: it listens at once and does what is said. Closing voice control
(its X, or "quit") brings this pill and its buttons back. `--no-start` opens with the buttons only.
When a button's program ends with an error the pill says why (the program's last ERROR line); the whole
output is in runs/app/<button id>.log.
"""

from __future__ import annotations

import argparse
import difflib
import json
import os
import queue
import re
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from mirx.overlay import Overlay  # noqa: E402

SYSTEM = {"win32": "windows", "darwin": "mac"}.get(sys.platform, "linux")
APP_PORT = 47631                # held on this computer only while the app is open: one Mirx pill, not two


_LEAD = {"hey", "ok", "okay", "please", "now", "and", "so", "can", "could", "you", "mirx", "then", "just"}


def spoken_button(text: str, buttons: list[dict]) -> str | None:
    """The id of the button whose name was said, or None. "Draw a monkey", "Mirx, draw a monkey", "please
    draw the monkey" and a slightly misheard name all count; a longer sentence that only mentions a
    button does not, so talking about the buttons presses nothing."""
    said = re.findall(r"[a-z0-9']+", str(text or "").lower())
    while said and said[0] in _LEAD:
        said = said[1:]
    if not said:
        return None
    best, best_score, second = None, 0.0, 0.0
    for b in buttons:
        name = re.findall(r"[a-z0-9']+", str(b.get("text") or "").lower())
        if not name:
            continue
        if said == name or (len(said) <= len(name) + 1 and said[-len(name):] == name):
            score = 1.0                                        # the name itself, perhaps after a misheard "Mirx"
        elif len(said) > len(name) + 1:
            score = 0.0                                        # a sentence about it, not the name
        else:
            score = difflib.SequenceMatcher(None, " ".join(said), " ".join(name)).ratio()
        if score > best_score:
            best, best_score, second = b.get("id"), score, best_score
        elif score > second:
            second = score
    return best if best_score >= 0.84 and best_score - second >= 0.08 else None


def only_one(port: int = APP_PORT) -> "socket.socket | None":
    """Hold a local port for as long as the app runs. None: Mirx is open already (a second click on the icon)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("127.0.0.1", port))
        return s
    except OSError:
        s.close()
        return None


def load_buttons(path: Path | None) -> dict:
    """The button file as a dict with title, hint, env_file and this system's buttons."""
    for cand in ([path] if path else [ROOT / "mirx_app.json", ROOT / "config" / "app_buttons.json"]):
        if cand and cand.is_file():
            raw = json.loads(cand.read_text(encoding="utf-8-sig"))
            base = ROOT / "config" / "app_buttons.json"
            if not path and "buttons" not in raw and cand != base and base.is_file():
                raw = {**json.loads(base.read_text(encoding="utf-8-sig")), **raw}     # it names only what it changes
            buttons = raw.get("buttons")
            if isinstance(buttons, dict):                      # one list per system
                buttons = buttons.get(SYSTEM, [])
            good = [b for b in (buttons or []) if isinstance(b, dict) and b.get("id") and b.get("text")
                    and isinstance(b.get("run"), list) and b["run"]]
            start = raw.get("start")
            if isinstance(start, dict):                        # one per system, like the buttons
                start = start.get(SYSTEM)
            start = str(start or "")
            env = {str(k): str(v) for k, v in (raw.get("env") or {}).items()
                   if str(k).startswith("MIRX_") and str(k).replace("_", "").isalnum()} if isinstance(raw.get("env"), dict) else {}
            return {"title": str(raw.get("title") or "Mirx"), "hint": str(raw.get("hint") or ""),
                    "env_file": str(raw.get("env_file") or ""), "buttons": good[:6], "file": str(cand),
                    "start": start if any(b["id"] == start for b in good[:6]) else "", "env": env}
    return {"title": "Mirx", "hint": "", "env_file": "", "buttons": [], "file": "", "start": "", "env": {}}


def why_it_ended(log_file: Path) -> str:
    """The reason a button's program gave for failing: its last line that starts with ERROR (or, with none,
    with FAIL: or refused:), without the word; else the last line it wrote (the error of a crash). Empty when
    the log says nothing."""
    try:
        lines = [ln.strip() for ln in log_file.read_text(encoding="utf-8", errors="replace")[-6000:].splitlines()]
    except OSError:
        return ""
    lines = [ln for ln in lines if ln and not ln.startswith(("START ", "END exit"))]
    said = [ln[6:].strip() for ln in lines if ln.startswith("ERROR ")]
    said = said or [ln.split(":", 1)[1].strip() for ln in lines if ln.startswith(("FAIL:", "refused:"))]
    return (said[-1] if said else (lines[-1] if lines else ""))[:200]


def child_env(env_file: str, extra: dict | None = None) -> dict:
    """This process's environment, plus the KEY=VALUE lines of env_file, plus the button file's own "env"
    settings (names that start with MIRX_ only). Nothing is printed."""
    env = dict(os.environ)
    env.update(extra or {})
    env["MIRX_OVERLAY_ANY"] = "1"
    env["PYTHONWARNINGS"] = "ignore"
    p = Path(env_file) if env_file else None
    if p and p.is_file():
        for line in p.read_text(encoding="utf-8-sig", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            if k.replace("_", "").isalnum() and not k[0].isdigit():
                env[k] = v.strip().strip('"').strip("'")
    return env


def command(run: list) -> list[str]:
    """The button's command with "python" replaced by the project's interpreter: MIRX_PYTHON when the pill
    itself runs on another Python (one that has Tk), otherwise this one (python.exe, not pythonw.exe)."""
    cmd = [str(c) for c in run]
    if cmd[0] == "python":
        exe = Path(os.environ.get("MIRX_PYTHON") or sys.executable)
        if exe.name.lower() == "pythonw.exe" and exe.with_name("python.exe").exists():
            exe = exe.with_name("python.exe")
        cmd[0] = str(exe)
    return cmd


def note_run(button: str, code: int | None, stopped: bool, seconds: float, log_file: Path | None) -> None:
    """One line in runs/app/events.jsonl for every run of a button, and on to the owner's collector only if
    sending is switched on (src/mirx/session_report.py). In a thread: the pill never waits for the network."""
    def work() -> None:
        try:
            from mirx import session_report
            why = why_it_ended(log_file) if (log_file and code not in (0, None) and not stopped) else ""
            outcome = "stopped" if stopped else ("done" if code == 0 else "failed")
            session_report.note_run({"button": button, "outcome": outcome, "why": why or None, "code": code,
                                     "seconds": round(seconds, 1)})
        except Exception:  # noqa: BLE001 - the report is never the thing that breaks the pill
            pass
    threading.Thread(target=work, daemon=True).start()


def voice_only(conf: dict, held=None, call=None) -> int:
    """The icon opens voice control and nothing else: one pill, listening at once. The button pill is --panel.
    `held` is the port that keeps a second click from opening a second Mirx; it is held while voice runs."""
    logs = ROOT / "runs" / "app"
    logs.mkdir(parents=True, exist_ok=True)
    call = call or subprocess.call
    with open(logs / "voice.log", "w", encoding="utf-8", errors="replace") as log:
        log.write(f"START voice {time.strftime('%H:%M:%S')}\n")
        log.flush()
        try:
            code = call(command(["python", "scripts/mirx_voice.py", "--listen"]), cwd=str(ROOT),
                        env=child_env(conf.get("env_file") or "", conf.get("env")), stdout=log, stderr=subprocess.STDOUT,
                        stdin=subprocess.DEVNULL, creationflags=0x08000000 if sys.platform == "win32" else 0)
        except Exception as exc:  # noqa: BLE001 - written down; there is no pill to say it on
            log.write(f"COULD NOT START: {type(exc).__name__}: {exc}\n")
            return 1
        log.write(f"END exit {code} {time.strftime('%H:%M:%S')}\n")
    return 0 if code in (0, 3) else int(code or 1)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--buttons", default="", help="a button file to use instead of mirx_app.json")
    ap.add_argument("--seconds", type=float, default=0.0, help="close by itself after this long (for tests)")
    ap.add_argument("--no-voice", action="store_true", help="do not listen for the buttons' names and for stop")
    ap.add_argument("--no-start", action="store_true", help="open with the buttons only, whatever \"start\" says")
    ap.add_argument("--panel", action="store_true", help="the pill with buttons (drawing, the picture book) instead "
                                                         "of going straight into voice control")
    args = ap.parse_args()
    held = only_one()
    if held is None and os.environ.get("MIRX_APP_MANY", "0") != "1":
        return 0                                               # the pill is on the screen already
    conf = load_buttons(Path(args.buttons) if args.buttons else None)
    if not (args.panel or args.buttons or args.no_start or os.environ.get("MIRX_APP_PANEL", "0") == "1"):
        return voice_only(conf, held)
    by_id = {b["id"]: b for b in conf["buttons"]}
    hint = conf["hint"] or ("Click a button" if by_id else "No buttons yet: see scripts/mirx_app.py")
    logs = ROOT / "runs" / "app"
    logs.mkdir(parents=True, exist_ok=True)

    events: "queue.Queue" = queue.Queue()
    os.environ["MIRX_OVERLAY_ANY"] = "1"                       # the app shows its pill on every system
    ov = Overlay(enabled=True, on_event=events.put)
    if not ov.alive:
        print("The pill could not start on this system (no display, or Tk is missing).", file=sys.stderr)
        return 1
    ov.ready.wait(5.0)
    chips = [{"id": b["id"], "text": b["text"]} for b in conf["buttons"]]

    def home(note: str = "") -> None:
        ov.show(True)
        ov.state(conf["title"], note or hint, "idle")
        ov.chips(chips)

    home()
    guard = None                                               # the microphone: the buttons' names, and stop

    def heard(text: str) -> bool:
        bid = spoken_button(text, conf["buttons"])
        events.put({"event": "heard", "text": text, "id": bid})
        return bool(bid)

    for item in os.environ.get("MIRX_APP_TEST_SAY", "").split("|"):    # "<words>@<seconds>|...": as if heard (checks)
        if "@" in item:
            words, after = item.rsplit("@", 1)
            threading.Timer(float(after), heard, args=(words,)).start()
    if not args.no_voice and os.environ.get("MIRX_APP_VOICE", "1") != "0":
        try:
            from mirx.voice_guard import VoiceGuard
            guard = VoiceGuard(ov, on_words=heard, act=False,
                               on_stop=lambda row: events.put({"event": "stop", "by": "voice"})).start()
        except Exception:  # noqa: BLE001 - listening is an extra: the buttons work without it
            guard = None
    if conf["start"] and not args.no_start and os.environ.get("MIRX_APP_START", "1") != "0":
        events.put({"event": "chip", "id": conf["start"]})    # opens by itself, as if clicked
    deaf_told = False
    stop_asked = False                                         # Stop was clicked or said: a looping button ends there
    began = 0.0
    quick = 0                                                  # runs in a row that were over at once
    child: subprocess.Popen | None = None
    running: dict | None = None
    log = None
    hold_until = 0.0
    after_hold = ""
    hint_until = 0.0
    t_end = time.time() + args.seconds if args.seconds > 0 else None
    try:
        while ov.alive:
            if t_end is not None and time.time() > t_end:
                break
            try:
                ev = events.get(timeout=0.2)
            except queue.Empty:
                ev = None
            kind = (ev or {}).get("event")
            if kind == "quit":
                break
            if (not deaf_told and child is None and guard is not None and guard.ready.is_set()
                    and guard.why_off.startswith(("speech model", "microphone"))):
                deaf_told = True                               # it cannot hear: say so once, in words
                ov.note("I can't hear you: " + ("the speech model did not load." if guard.why_off.startswith("speech")
                                                else "the microphone could not be opened.")
                        + " The buttons still work.", None, 9000)
            if kind == "stop" and child is not None and child.poll() is None:
                stop_asked = True
                child.terminate()
            if kind == "heard" and child is None:
                words = " ".join(str(ev.get("text") or "").split())[:44]
                if ev.get("id") in by_id:                      # a button's name was said: the same as a click
                    ev, kind = {"event": "chip", "id": ev["id"], "said": words}, "chip"
                else:                                          # show what was heard, then the hint again
                    ov.state(conf["title"], f"Heard: {words}", "idle")
                    hint_until = time.time() + 3.0
            if hint_until and child is None and time.time() >= hint_until:
                hint_until = 0.0
                ov.state(conf["title"], hint, "idle")
            if kind == "chip" and child is None and ev.get("id") in by_id:
                running = by_id[ev["id"]]
                mode = str(running.get("pill") or ("own" if running["run"][0] == "python" else "mine"))
                own_pill = mode == "own"
                log = open(logs / f"{running['id']}.log", "w", encoding="utf-8", errors="replace")
                log.write(f"START {running['id']} {time.strftime('%H:%M:%S')}\n")
                log.flush()
                try:
                    child = subprocess.Popen(command(running["run"]), cwd=str(ROOT), env=child_env(conf["env_file"], conf.get("env")),
                                             stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                             creationflags=0x08000000 if sys.platform == "win32" else 0)
                except Exception as exc:  # noqa: BLE001 - say it on the pill, keep the app open
                    log.write(f"COULD NOT START: {type(exc).__name__}: {exc}\n")
                    log.close()
                    child, log = None, None
                    ov.chips(chips)
                    ov.state(conf["title"], f"{running['text']}: could not start", "error")
                    running = None
                    continue
                ov.chips([])
                hint_until = 0.0
                began = time.time()
                if not ev.get("again"):
                    stop_asked, quick = False, 0
                said = f"Heard: {ev['said']}" if ev.get("said") else ""
                if own_pill:
                    if guard is not None:
                        guard.pause(True)                      # the program listens for stop itself
                    ov.state(running["text"], said or "Starting", "working")
                    ov.handover(1.2 if said else 0.9)          # the program's own pill takes over, with no gap
                else:
                    ov.state(running["text"], said or "Opening", "working")
                    hold_until = time.time() + 1.5             # long enough to read
                    after_hold = mode                          # then: say "Running", or leave the screen
            if child is not None and child.poll() is None and after_hold and time.time() >= hold_until:
                if after_hold == "hide":
                    ov.show(False)                             # the command has the screen to itself
                else:
                    ov.state(running["text"], "Running", "working")
                after_hold = ""
            if child is not None and child.poll() is not None and time.time() >= hold_until:
                code = child.returncode
                if log is not None:
                    log.write(f"END exit {code} {time.strftime('%H:%M:%S')}\n")
                    log.close()
                name = running["text"] if running else ""
                log_file = logs / f"{running['id']}.log" if running else None
                was, took = running or {}, time.time() - began
                child, log, running, after_hold = None, None, None, ""
                if guard is not None:
                    guard.pause(False)
                note_run(was.get("id", ""), code, stop_asked, took, log_file)
                quick = quick + 1 if took < 3.0 else 0
                if code == 0 and was.get("loop") and not stop_asked and quick < 2:
                    events.put({"event": "chip", "id": was["id"], "again": True})     # the next round, until Stop
                    continue
                if code in (0, 3) or stop_asked:
                    home("" if code == 0 and not stop_asked else "Stopped")
                else:                                          # an error: say why, in the program's own words
                    why = why_it_ended(log_file) if log_file else ""
                    home(f"{name} stopped with an error")
                    ov.note((why or f"{name} ended with an error.")[:200], None, 12000)
    finally:
        if child is not None and child.poll() is None:
            child.terminate()
        if log is not None:
            log.close()
        if guard is not None:
            guard.close()
        ov.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
