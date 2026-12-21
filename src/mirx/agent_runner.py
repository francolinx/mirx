"""Machine agent runner: registers with the dispatcher, pulls tasks, runs the executor, streams
ledger rows back, forwards "confirm" verdicts to the approval queue and waits for the phone.

    python -m mirx.agent_runner --agent mock --name laptop --dry-run
    python -m mirx.agent_runner --agent browser --name laptop --url http://127.0.0.1:8765
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import subprocess
import time
import tomllib
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from .commands import parse
from .decide import work_done
from .env import fleet_token, load_dotenv
from . import grammar
from .executor import normalise_text, run_task, screen_fingerprint
from .ledger import Ledger
from .planner import make_planner
from .policy import Policy
from .replay import SkillStore
from .router import Router, fa_level

ROOT = Path(__file__).resolve().parents[2]


IDLE_OBSERVE_S = 1.0       # level 3+: refresh the idle observation about once a second, not every poll

REAL_PHRASE = "I AM AT THE KEYBOARD"


PHONE_TYPING_PHRASE = "ALLOW PHONE TYPING"


def confirm_phone_typing(input_fn=None, print_fn=print, is_tty=None) -> bool:
    """P3: --allow-phone-typing is off by default (typing on a phone surface is refused). Turning it on
    needs a person at the keyboard to type the exact phrase; an unattended run cannot."""
    import sys
    is_tty = sys.stdin.isatty() if is_tty is None else is_tty
    if not is_tty:
        print_fn("refused: --allow-phone-typing needs a person at the keyboard (no interactive console here).")
        return False
    input_fn = input_fn or input
    print_fn("PHONE TYPING: Mirx may now type on a phone surface. Sending, paying and deleting still ask for approval; "
             "banking, wallet, password and payment apps stay refused.")
    try:
        typed = input_fn(f"Type exactly '{PHONE_TYPING_PHRASE}' to continue: ")
    except (EOFError, KeyboardInterrupt):
        return False
    return typed.strip() == PHONE_TYPING_PHRASE


def confirm_real(input_fn=None, print_fn=print, is_tty=None) -> bool:
    """Real-apps mode (--real) may only be turned on by a person at the keyboard: a TTY is required and
    the exact confirmation phrase must be typed. An unattended run (no console, stdin at EOF) cannot."""
    import sys
    is_tty = sys.stdin.isatty() if is_tty is None else is_tty
    if not is_tty:
        print_fn("refused: --real needs a person at the keyboard (no interactive console here).")
        return False
    input_fn = input_fn or input
    print_fn("REAL APPS MODE: Mirx will act on real applications, not the sandbox. Every approval is asked on the phone; "
             "replay is off for anything that sends, deletes or pays.")
    try:
        typed = input_fn(f"Type exactly '{REAL_PHRASE}' to continue: ")
    except (EOFError, KeyboardInterrupt):
        return False
    return typed.strip() == REAL_PHRASE


def never_do_lines(policy) -> list[str]:
    """The never-do rules, shown before the first task in real mode."""
    return [
        "Never-do rules (enforced in code; no prompt can override them):",
        "  forbidden apps: " + (", ".join(policy.forbidden_apps) or "-"),
        "  forbidden domains: " + (", ".join(policy.forbidden_domains) or "-"),
        "  forbidden verbs: " + (", ".join(policy.forbidden_verbs) or "-"),
        "  forbidden text patterns: " + (", ".join(policy.forbidden_text) or "-"),
        "  always need approval: " + (", ".join(policy.confirm_verbs) or "-"),
    ]


def replay_allowed_in_real(lines: list[str]) -> bool:
    """Under --real a saved skill is never replayed if any of its lines sends, deletes or pays."""
    for line in lines:
        try:
            if parse(line).verb in ("send", "delete", "pay"):
                return False
        except Exception:  # noqa: BLE001 - an unreadable saved line is not replayed
            return False
    return True


def machine_system() -> str:
    """The system name the registry and cockpit show: windows, mac, linux (or whatever it is)."""
    s = platform.system().lower()
    return {"darwin": "mac", "windows": "windows", "linux": "linux"}.get(s, s or "unknown")


def repo_commit() -> str:
    """Short commit of this checkout, or "" when it cannot be read (never fatal)."""
    try:
        return subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=5).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


class DispatcherClient:
    """HTTP client for the dispatcher. base_url may be http://127.0.0.1:8765 or an https:// host
    with no port (what Tailscale Serve gives, e.g. https://laptop-name.tailnet.ts.net)."""

    def __init__(self, base_url: str, token: str, timeout: float = 30.0):
        self.base, self.token, self.timeout = base_url.strip().rstrip("/"), token, timeout

    def address(self, path: str) -> str:
        """Full URL for an API path, built from the configured base (no port needed for https)."""
        return self.base + (path if path.startswith("/") else "/" + path)

    def _call(self, method: str, path: str, body: dict | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.address(path), data=data, method=method,
                                     headers={"X-Fleet-Token": self.token, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                return json.loads(resp.read().decode() or "{}")
        except urllib.error.HTTPError as exc:
            if exc.code in (401, 403):
                raise RuntimeError(f"dispatcher at {self.base} refused the request to {path} "
                                   f"(HTTP {exc.code}): check FLEET_TOKEN in .env matches the dispatcher's token") from exc
            raise
        except urllib.error.URLError as exc:
            raise RuntimeError(f"cannot reach the dispatcher at {self.base} ({exc.reason}): start it with "
                               f"`python -m mirx.server.dispatcher` (or scripts/first_run.py) and check FLEET_URL") from exc

    def register(self, name: str, kind: str, info: dict | None = None, machine_id: str | None = None,
                 system: str | None = None, commit: str | None = None) -> dict:
        return self._call("POST", "/api/register", {"name": name, "kind": kind, "info": info or {},
                                                    "machine_id": machine_id,
                                                    "system": machine_system() if system is None else system,
                                                    "commit": repo_commit() if commit is None else commit})

    def heartbeat(self, mid: str, status: str = "idle") -> None:
        self._call("POST", f"/api/machines/{mid}/heartbeat", {"status": status})

    def next_message(self, mid: str, wait: float = 0.0) -> dict:
        """The next task and/or prepare for this machine (long-poll)."""
        path = f"/api/machines/{mid}/tasks/next" + (f"?wait={wait}" if wait else "")
        return self._call("GET", path) or {}

    def next_task(self, mid: str, wait: float = 0.0) -> dict | None:
        return self.next_message(mid, wait).get("task")

    def post_frame(self, mid: str, jpeg: bytes, label: str = "") -> None:
        """Part I1: send the newest live screen frame (JPEG bytes) for this machine."""
        headers = {"X-Fleet-Token": self.token, "Content-Type": "image/jpeg"}
        if label:
            headers["X-Frame-Label"] = label
        req = urllib.request.Request(self.address(f"/api/machines/{mid}/frame"), data=jpeg, method="POST",
                                     headers=headers)
        with urllib.request.urlopen(req, timeout=5) as resp:
            resp.read()

    def watching(self, mid: str) -> bool:
        """Part I1: True while a cockpit is showing this machine's live picture."""
        try:
            return bool(self._call("GET", f"/api/machines/{mid}/watching").get("watching"))
        except Exception:  # noqa: BLE001 - no answer means nobody is watching
            return False

    def task_stopped(self, tid: str) -> bool:
        """N12: True when the cockpit's Stop marked this task stopped."""
        try:
            return self._call("GET", f"/api/tasks/{tid}/status").get("status") in ("stopped", "missing")
        except Exception:  # noqa: BLE001 - a failed check never stops a picture
            return False

    def push_ledger(self, tid: str, rows: list[dict]) -> None:
        if rows:
            self._call("POST", f"/api/tasks/{tid}/ledger", {"rows": rows})

    def finish(self, tid: str, result: dict) -> None:
        self._call("POST", f"/api/tasks/{tid}/result", result)

    def ask_approval(self, tid: str, machine: str, command: str, rule: str) -> int:
        return int(self._call("POST", f"/api/tasks/{tid}/approvals",
                              {"machine": machine, "command": command, "rule": rule})["approval_id"])

    def approval_status(self, aid: int) -> str:
        return self._call("GET", f"/api/approvals/{aid}")["status"]

    def wait_approval(self, aid: int, timeout: float = 300.0, poll: float = 0.5) -> bool:
        end = time.time() + timeout
        while time.time() < end:
            status = self.approval_status(aid)
            if status == "approved":
                return True
            if status == "denied":
                return False
            time.sleep(poll)
        return False


def policy_from_text(text: str) -> Policy:
    data = tomllib.loads(text).get("policy", {})
    unknown = set(data) - set(Policy.__dataclass_fields__)
    if unknown:
        raise KeyError(f"unknown policy keys: {sorted(unknown)}")
    return Policy(**data)


def make_agent(kind: str, name: str, runs: Path, office_url: str = "http://127.0.0.1:8770", real: bool = False,
               router=None, observe: str = "text"):
    if kind == "mock":
        from .agents.mock import MockDesktop
        return MockDesktop()
    if kind == "browser":
        from .agents.browser import BrowserAgent
        port = office_url.rstrip("/").rsplit(":", 1)[-1]        # one fresh profile per fleet + runner
        return BrowserAgent(base_url=office_url, profile_dir=runs / f"profile_{name}_{port}")
    if kind == "windows":
        from .agents.windows import WindowsAgent
        return WindowsAgent(real=real, router=router, observe=observe)
    if kind == "mac":
        from .agents.mac import MacAgent
        return MacAgent(router=router, observe=observe,
                        picture_mode="one_call" if observe == "image" else "controls")
    if kind == "linux":
        from .agents.linux import LinuxAgent
        return LinuxAgent()
    raise SystemExit(f"unknown agent kind {kind}")


class Runner:
    def __init__(self, client: DispatcherClient, agent_kind: str, name: str, dry_run: bool = True,
                 router: Router | None = None, runs_dir: Path | None = None, approval_timeout: float = 300.0,
                 agent_factory=None, office_url: str = "http://127.0.0.1:8770", stop_file: str | None = None,
                 real: bool = False, observe: str = "text", allow_phone_typing: bool = False):
        self.client, self.kind, self.name = client, agent_kind, name
        self.real = real
        self.allow_phone_typing = allow_phone_typing     # P3: off by default; set only by --allow-phone-typing + phrase
        self.observe = observe                           # mac: "text" or "image" (live/picture mode)
        self.dry_run = False if real else dry_run        # real mode never runs dry: it acts, with approvals
        self.agent_factory = agent_factory      # built inside the runner's own thread (Playwright needs it)
        self.office_url, self.stop_file = office_url, stop_file
        self.runs = runs_dir or ROOT / "runs"
        self.runs.mkdir(parents=True, exist_ok=True)
        self.machine_id = uuid.uuid4().hex[:8]
        self.agent = None
        self.router = router
        self.approval_timeout = approval_timeout
        self.policy: Policy | None = None
        self.store = SkillStore(self.runs / f"skills_{name}.json")
        self.ledger_path = self.runs / f"ledger_{name}.jsonl"
        self._stop = False
        self.takeover = None                    # E1: TakeoverWatch when wired in (see loop)
        self._screen = None                      # I1: LiveScreenSender while a cockpit watches this machine
        self.deck = None                         # N13: story-card cue sheet, kept plans and the stamp window
        self._early_obs: dict | None = None      # observation captured while idle (level 3+)
        self._early_obs_at: float | None = None
        self._prepared: dict | None = None       # B1: read-only work done during speech

    def register(self) -> None:
        reg = self.client.register(self.name, self.kind,
                                   {"pid": os.getpid(), "system": machine_system(), "commit": repo_commit(),
                                    "real": bool(getattr(self, "real", False))},
                                   machine_id=self.machine_id)
        self.machine_id = reg["machine_id"]
        self.policy = policy_from_text(reg.get("policy") or "[policy]\n")
        if self.router is None:
            self.router = Router(Ledger(self.ledger_path, machine=self.name))     # before the agent: factories use it
        if self.agent is None:
            self.agent = (self.agent_factory() if self.agent_factory
                          else make_agent(self.kind, self.name, self.runs, self.office_url, real=self.real,
                                          router=self.router, observe=self.observe))
            if hasattr(self.agent, "router") and getattr(self.agent, "router", None) is None:
                self.agent.router = self.router      # live mode (and picture mode) observe through the runner's router
        if self.agent is not None:
            self.agent.allow_phone_typing = bool(self.allow_phone_typing)

    def handle_prepare(self, text: str) -> None:
        """Part B1 (eager start): on a stable interim sentence, do the read-only work now. Instant
        grammar and replay need nothing prepared; otherwise observe the screen (read-only) and ask the
        planner for the first command. Execute NOTHING. Kept for the final sentence only if the
        normalised text, the screen fingerprint and the 20-second age all match."""
        norm = normalise_text(text)
        if not norm or self.agent is None or self.router is None or self.policy is None:
            return
        if grammar.instant(norm) is not None or grammar.draw_request(norm) or grammar.story_request(norm):
            return
        try:
            obs = self.agent.observe()
        except Exception:  # noqa: BLE001 - a failed prepare only means planning starts later
            return
        if getattr(self.agent, "replay", True):
            saved = self.store.get(norm, obs.get("app"))
            if saved is not None:
                expect = self.store.expectations(norm, obs.get("app"))
                live = obs.get("elements", {})
                if all(live.get(ref) == label for ref, label in expect.items()):
                    return                        # replay matches: nothing to prepare
        desktop = self.kind if self.kind in ("windows", "mac", "linux") else "windows"
        planner = make_planner(self.router, task_id=None, policy_notes=self._policy_notes(), desktop=desktop)
        try:
            it = planner(norm, dict(obs))
            first = next(iter(it), None)
            close = getattr(it, "close", None)
            if close:
                close()
        except Exception:  # noqa: BLE001
            return
        if first:
            self._prepared = {"text": norm, "fingerprint": screen_fingerprint(obs), "first": first,
                              "time": time.time()}

    def _stamp_card(self, card_ctx: dict, tid: str, out: dict | None, pending: list[dict]) -> None:
        """N13: every finished card carries its own true numbers (live or replay, strokes, seconds,
        served model) in a narrow Mirx window directly under Paint. The stamp cannot be switched off."""
        from .story import CardPlanner, stamp_line, stroke_title
        from .paint_art import read_words, words_match
        planner = card_ctx["planner"]
        strokes = planner.parser.strokes if getattr(planner, "parser", None) is not None else 0
        paused = bool(out and out.get("state") == "paused_by_user")
        if paused or strokes == 0 or not (out and out.get("success")):
            return                       # stopped, refused or nothing drawn: not a finished card, no stamp
        deck = card_ctx["deck"]
        card = card_ctx["card"]
        title = stroke_title(card)

        def readback() -> str:
            png = self.agent.capture_canvas_png() if hasattr(self.agent, "capture_canvas_png") else None
            return read_words(self.router, png, tid) if png else ""

        # P2: read the title back from the capture; on a mismatch redraw once; still wrong -> no stamp, card fails
        read = readback()
        if not words_match(title, read):
            try:
                self.agent.clear_canvas()
            except Exception:  # noqa: BLE001
                pass
            planner2 = CardPlanner(self.router, card, canvas_size=card_ctx["setup"]["canvas"][2:],
                                   colours=card_ctx["setup"]["colours"], task_id=tid,
                                   replay_lines=planner.replay_lines,
                                   stop_check=lambda: self.client.task_stopped(tid))
            if planner.replay_lines is None:
                card_ctx["replay"] = False
            led2 = Ledger(self.ledger_path, machine=self.name)
            self.router.ledger = led2
            try:
                out2 = run_task(f'card {card["id"]}', self.agent, planner2, self.policy, led2, dry_run=False,
                                task_id=tid, max_steps=120, max_rounds=1, takeover=self.takeover)
            finally:
                self.router.ledger = Ledger(self.ledger_path, machine=self.name)
            planner = card_ctx["planner"] = planner2
            strokes = planner.parser.strokes
            if out2.get("state") == "paused_by_user" or strokes == 0:
                return
            read = readback()
            if not words_match(title, read):
                if out is not None:
                    out["success"] = False
                    out["state"] = "blocked"
                    out["blocked"] = f"title read back wrong: expected {title!r}, read {read!r}"
                pending.append({"machine": self.name, "task_id": tid, "kind": "gate", "command": "title read-back",
                                "gate": "block", "note": f"expected {title!r}, read {read!r}; card not stamped"})
                return
        pending.append({"machine": self.name, "task_id": tid, "kind": "gate", "command": "title read-back",
                        "gate": "allow", "note": f"read {read!r}"})
        t_last = time.time()             # the seconds include the read-back (and a redraw if one happened)
        served = ""
        try:
            from .ledger import read as read_ledger
            plan_rows = [r for r in read_ledger(self.ledger_path)
                         if r.get("task_id") == tid and r.get("kind") == "plan"]
            served = (plan_rows[-1].get("served_model") or "") if plan_rows else ""
        except Exception:  # noqa: BLE001 - the served model is part of the stamp when it is known
            pass
        text = stamp_line(not card_ctx["replay"], strokes, t_last - card_ctx["t_req"], served)
        try:
            from .agents.windows_capture import window_rect
            rect = window_rect(card_ctx["setup"]["hwnd"]) or (0, 0, 420, 300)
        except Exception:  # noqa: BLE001
            rect = (0, 0, 420, 300)
        card_ctx["deck"].stamp(text, rect[0], rect[1] + rect[3] + 2, min(rect[2], 420))
        card_ctx["deck"].save_last_plan(card_ctx["card"]["id"], planner.plan)
        card_ctx["deck"].set_last(card_ctx["card"]["id"])
        pending.append({"machine": self.name, "task_id": tid, "kind": "gate", "command": "stamp",
                        "gate": "allow", "note": text})

    def run_one(self, task: dict, prepared: dict | None = None) -> dict:
        tid = task["id"]
        pending: list[dict] = []

        def flush():
            if pending:
                self.client.push_ledger(tid, list(pending))
                pending.clear()

        last_flush = [0.0]

        def on_step(row: dict):
            pending.append(row)
            now = time.time()
            is_drag = str(row.get("command") or "").startswith("drag ")
            if (row.get("kind") in ("plan", "decide") or str(row.get("gate") or "").startswith(("block", "confirm"))
                    or (is_drag and now - last_flush[0] > 0.5)):
                if is_drag:
                    last_flush[0] = now      # N12: the cockpit's stroke counter updates while it draws
                flush()

        def approve(cmd, rule: str) -> bool:
            flush()
            shown = rule
            try:                           # the phone also sees what #N is: "... (target: Button: Send [Compose])"
                label = self.agent.observe().get("elements", {}).get(cmd.target or "")
                if label:
                    shown = f"{rule} (target: {label})"
            except Exception:  # noqa: BLE001 - the label is a courtesy; the approval still happens
                pass
            aid = self.client.ask_approval(tid, self.name, cmd.raw, shown)
            ok = self.client.wait_approval(aid, timeout=self.approval_timeout)
            pending.append({"machine": self.name, "task_id": tid, "kind": "gate", "command": cmd.raw,
                            "gate": "confirm", "note": f"phone {'approved' if ok else 'denied'} #{aid}"})
            flush()
            return ok

        intent = task["intent"]
        drawing = False
        card_ctx = None
        what = grammar.draw_request(intent)
        story = grammar.story_request(intent)
        if (what or story) and self.kind == "windows" and hasattr(self.agent, "draw_setup"):
            # N12/N13: `draw "<what>"` and story-card intents route to the one-plan planner when the
            # owned front app is Paint
            try:
                setup = self.agent.draw_setup()
            except Exception:  # noqa: BLE001 - no Paint in front: fall through to the ordinary planner
                setup = None
            if setup is None and story and hasattr(self.agent, "adopt_story_window"):
                # a story card: use the Paint window scripts/story_window.ps1 opened for Mirx (marker by
                # pid on our blank canvas), or open our own Paint window on a blank canvas in runs/story/
                try:
                    hwnd = self.agent.adopt_story_window(self.runs / "story" / "window.json")
                    if hwnd is None:
                        canvas = self.runs / "story" / "canvas.png"
                        if not canvas.exists():
                            from PIL import Image
                            canvas.parent.mkdir(parents=True, exist_ok=True)
                            Image.new("RGB", (1000, 720), (255, 255, 255)).save(canvas)
                        hwnd = self.agent.launch("Paint", str(canvas.resolve()))
                    self.agent._wrapper(hwnd).set_focus()
                    time.sleep(0.9)
                    setup = self.agent.draw_setup()
                except Exception:  # noqa: BLE001 - no Paint: the ordinary planner will say so
                    setup = None
            if setup:
                if what:
                    drawing = True
                else:
                    card_ctx = {"story": story, "setup": setup, "planner": None, "card": None, "replay": False}
        early_obs, early_at = (self._early_obs, self._early_obs_at) if fa_level() >= 3 else (None, None)
        self._early_obs = None             # one task only: never reuse an old observation
        if early_obs is None and not drawing and hasattr(self.agent, "reset"):
            self.agent.reset()             # browser tasks start from the Practice Office home page
        led = Ledger(self.ledger_path, machine=self.name, on_row=on_step)
        self.router.ledger = led           # planner and decider rows stream back too
        desktop = self.kind if self.kind in ("windows", "mac", "linux") else "windows"
        if card_ctx is not None:
            from .story import (CardDeck, CardPlanner, FixedPlanner, SheetError, card_by_id, next_card,
                                stroke_title)
            if self.deck is None:
                self.deck = CardDeck(self.runs)
            deck = card_ctx["deck"] = self.deck
            action, cid = card_ctx["story"]
            setup = card_ctx["setup"]
            self.agent.draw_canvas = setup["canvas"]
            self.agent._draw_hwnd = setup["hwnd"]
            drawing = True
            if action == "clear":
                deck.kill_stamp()
                planner = FixedPlanner(['done "card cleared"'])
            elif action == "keep":
                ok = deck.keep(cid)
                planner = FixedPlanner([f'done "kept card {cid}"' if ok else
                                        f'done "cannot: nothing drawn for card {cid} to keep"'])
            else:
                card, err = None, None
                try:
                    cards = deck.cards()
                    if action == "next":
                        card = next_card(cards, deck.last_id())
                        if card is None:
                            err = "no more cards in the cue sheet" if cards else "no cue sheet at config/story_cards.toml"
                    else:
                        card = card_by_id(cards, cid)
                        if card is None:
                            err = f"no card {cid} in the cue sheet"
                    if card is not None:
                        stroke_title(card)          # refuses a title that cannot be drawn in block capitals
                except SheetError as exc:
                    err = str(exc)
                if err:
                    planner = FixedPlanner([f'done "cannot: {re.sub(chr(34), chr(39), err)}"'])
                else:
                    kept = deck.kept_plan(card["id"]) if action == "card" else None
                    deck.kill_stamp()
                    planner = CardPlanner(self.router, card, canvas_size=setup["canvas"][2:],
                                          colours=setup["colours"], task_id=tid,
                                          replay_lines=kept, stop_check=lambda: self.client.task_stopped(tid))
                    card_ctx.update({"card": card, "replay": kept is not None, "t_req": time.time()})
                    try:
                        self.agent.clear_canvas()       # one card: clear the canvas first
                    except Exception as exc:  # noqa: BLE001 - never draw on an unclear canvas
                        planner = FixedPlanner([f'done "cannot: could not clear the canvas ({type(exc).__name__})"'])
                        card_ctx["card"] = None
            card_ctx["planner"] = planner
        elif drawing:
            from .draw import DrawPlanner
            self.agent.draw_canvas = setup["canvas"]
            self.agent._draw_hwnd = setup["hwnd"]
            planner = DrawPlanner(self.router, what, canvas_size=setup["canvas"][2:],
                                  colours=setup["colours"], task_id=tid,
                                  stop_check=lambda: self.client.task_stopped(tid))
        elif (getattr(self.agent, "observe_mode", "text") == "image"
                and getattr(self.agent, "picture_mode", "controls") == "one_call"):
            from .picture import PicturePlanner
            planner = PicturePlanner(self.router, task_id=tid, always_ask=getattr(self.agent, "always_ask", False))
        else:
            planner = make_planner(self.router, task_id=tid, policy_notes=self._policy_notes(), desktop=desktop)
        timing: dict = {}
        # I1: a tap on the live picture arrives as `click gx,gy` on the 0..1000 grid; map it to the
        # captured picture's pixels and run it as an ordinary click through the normal gate
        m = re.match(r"^\s*click\s+(\d{1,4})\s*,\s*(\d{1,4})\s*$", intent)
        if m and self._screen is not None and self._screen.last_full_size:
            from .live_screen import grid_to_pixel
            px, py = grid_to_pixel(int(m.group(1)), int(m.group(2)), self._screen.last_full_size)
            intent = f"click {px},{py}"
            pending.append({"machine": self.name, "task_id": tid, "kind": "gate", "command": intent,
                            "gate": "allow", "note": "live picture tap"})
        live = None if drawing else (self.agent.start_live(task_id=tid) if hasattr(self.agent, "start_live") else None)
        out = None
        try:
            out = run_task(intent, self.agent, planner, self.policy, led, store=None if drawing else self.store,
                           approve=approve, dry_run=self.dry_run, task_id=tid, on_step=on_step,
                           max_rounds=30, max_steps=250 if drawing else 80, timing=timing, t_submit=task.get("created"),
                           early_obs=early_obs, t_observed=early_at,
                           progress_check=None if drawing else (lambda i, h: work_done(self.router, i, h, task_id=tid)),   # long multi-app tasks need ~20+ replans
                           replay_filter=replay_allowed_in_real if self.real else None,
                           takeover=self.takeover, prepared=prepared)
        finally:
            if card_ctx is not None and card_ctx.get("card") is not None and card_ctx.get("planner") is not None:
                self._stamp_card(card_ctx, tid, out, pending)
            if drawing:
                self.agent.draw_canvas = None
                self.agent._draw_hwnd = None
            if hasattr(self.agent, "stop_live"):
                self.agent.stop_live()
            if live is not None:
                pending.append({"machine": self.name, "task_id": tid, "kind": "gate", "command": "live screen",
                                "gate": "allow", "note": f"{live.frames_sent} frame(s) streamed, {live.tokens} tokens"})
        flush()
        self.router.ledger = Ledger(self.ledger_path, machine=self.name)   # idle keep-alive rows stay local, not under this task
        self.client.finish(tid, {"success": out["success"], "result": out})
        return out

    def _policy_notes(self) -> list[str]:
        # The never-do rules are enforced by the gate in code (policy.py), not by the prompt:
        # the planner is not told the forbidden lists, so the gate is what actually stops it.
        return ["send and delete need the user's approval; use them only when the task asks."]

    def _prepare_idle(self) -> None:
        """Level 3+: while idle, leave the screen at its starting point and keep a fresh observation
        ready, so the first thing that happens after a task arrives is planning (not observing)."""
        if self.agent is None or fa_level() < 3:
            return
        try:
            if hasattr(self.agent, "reset"):
                self.agent.reset()
            self._early_obs, self._early_obs_at = self.agent.observe(), time.time()
        except Exception:  # noqa: BLE001 - an early observation is only an optimisation
            self._early_obs = None

    def loop(self, once: bool = False, poll: float = 0.1, idle_timeout: float = 20.0) -> None:
        """Pull and run tasks forever, or exactly one task (waiting up to idle_timeout for it)."""
        self.register()
        if self.takeover is None and not self.dry_run:
            # part E1: a physical mouse or keyboard event pauses the running task (injected input never counts)
            if self.kind == "mac":
                from .agents.mac_takeover import MacTakeoverWatch
                self.takeover = MacTakeoverWatch().start()
            else:
                from .agents.guards import TakeoverWatch
                self.takeover = TakeoverWatch().start()
        if self._screen is None and not self.dry_run:
            # part I1: send changed screen frames while a cockpit is watching this machine
            from .live_screen import LiveScreenSender, capture_for_agent, front_app
            cap = capture_for_agent(self.agent)
            if cap is not None:
                forbidden = list(self.policy.forbidden_apps) if self.policy else []
                self._screen = LiveScreenSender(
                    cap, lambda jpeg, label: self.client.post_frame(self.machine_id, jpeg, label),
                    lambda: self.client.watching(self.machine_id),
                    front_app=front_app, forbidden=forbidden).start()
        if self.real and self.policy is not None:
            for line in never_do_lines(self.policy):
                print(line, flush=True)
        self._prepare_idle()                # reset + observe once, so the first task finds an observation ready
        need_prepare = False
        deadline = time.time() + idle_timeout
        while not self._stop:
            if self.stop_file and Path(self.stop_file).exists():
                break
            try:
                msg = self.client.next_message(self.machine_id, wait=0.5)   # long-poll: wake the moment a task is queued
            except Exception:  # noqa: BLE001 - a transient HTTP error must not kill the runner
                if once and time.time() > deadline:
                    break
                time.sleep(max(poll, 1.0))
                continue
            task = msg.get("task")
            if task is None and msg.get("prepare"):
                # a prepare only runs while no task is waiting: a queued task is never delayed by it
                try:
                    self.handle_prepare(msg["prepare"].get("text") or "")
                except Exception:  # noqa: BLE001 - a prepare never breaks the runner
                    pass
            if task:
                prepared, self._prepared = self._prepared, None
                if self.takeover is not None:
                    try:
                        self.takeover.clear()     # a pause is per task: the next task (e.g. Continue) starts clean
                    except Exception:  # noqa: BLE001
                        pass
                try:
                    self.run_one(task, prepared=prepared)
                except Exception as exc:  # noqa: BLE001 - report and keep the machine alive
                    import traceback
                    traceback.print_exc()
                    self.client.finish(task["id"], {"success": False, "result": {
                        "blocked": f"runner error: {type(exc).__name__}: {exc}"}})
                self._prepare_idle()        # leave the screen at its start with a fresh observation for the next task
                if once:
                    break
            elif once and time.time() > deadline:
                break
            else:
                try:
                    self.client.heartbeat(self.machine_id)
                except Exception:  # noqa: BLE001 - a transient HTTP error must not kill the runner
                    pass
                if fa_level() >= 2 and self.router is not None:
                    try:
                        self.router.warm()          # keep-alive after 30 s idle (level 2+)
                    except Exception:  # noqa: BLE001
                        pass
                if fa_level() >= 3 and self.agent is not None:
                    now = time.time()
                    if self._early_obs is None or self._early_obs_at is None \
                            or now - self._early_obs_at >= IDLE_OBSERVE_S:
                        try:
                            self._early_obs, self._early_obs_at = self.agent.observe(), time.time()
                        except Exception:  # noqa: BLE001
                            self._early_obs = None
                time.sleep(poll)
        self.close()

    def close(self) -> None:
        """Close the agent inside the thread that created it (Playwright requires same-thread)."""
        if self._screen is not None:
            try:
                self._screen.stop()
            except Exception:  # noqa: BLE001
                pass
        if self.takeover is not None:
            try:
                self.takeover.stop()
            except Exception:  # noqa: BLE001
                pass
        if self.agent is not None and hasattr(self.agent, "close"):
            try:
                self.agent.close()
            except Exception:
                pass


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent", default="mock", choices=["mock", "browser", "windows", "mac", "linux"])
    parser.add_argument("--name", default="machine")
    parser.add_argument("--url", default=os.environ.get("FLEET_URL", "http://127.0.0.1:8765"))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--approval-timeout", type=float, default=300.0)
    parser.add_argument("--office-url", default="http://127.0.0.1:8770", help="Practice Office URL for the browser agent")
    parser.add_argument("--stop-file", default=None, help="exit cleanly when this file exists")
    parser.add_argument("--runs-dir", default=None, help="where skills, ledgers and profiles live (default runs/)")
    parser.add_argument("--observe", default="text", choices=["text", "image"],
                        help="mac: image observation (live/picture mode) for screens without text")
    parser.add_argument("--allow-iphone-mirror", action="store_true",
                        help="macOS: act on the mirrored iPhone in picture mode; needs a person at the keyboard to type the "
                             "confirmation phrase, every action is sent to the phone for approval, replay is off")
    parser.add_argument("--real", action="store_true",
                        help="act on real apps, not the sandbox: needs a person at the keyboard to type the confirmation phrase; "
                             "approvals are always asked and replay is off for anything that sends, deletes or pays")
    parser.add_argument("--allow-phone-typing", action="store_true",
                        help="allow `type` on a phone surface (off by default); needs a person at the keyboard to type "
                             "ALLOW PHONE TYPING; sending, paying and deleting still ask, forbidden apps stay refused")
    args = parser.parse_args()
    if args.real and not confirm_real():
        print("Real mode was not confirmed; nothing was started.", flush=True)
        raise SystemExit(2)
    if args.allow_phone_typing and not confirm_phone_typing():
        print("Phone typing was not confirmed; nothing was started.", flush=True)
        raise SystemExit(2)
    holder: dict = {}
    factory = None
    if args.allow_iphone_mirror:
        try:
            from .agents.mac_iphone import IPhoneMirrorSession, confirm_iphone_mirror
        except ImportError:
            print("iPhone Mirroring support is not in this checkout.", flush=True)
            raise SystemExit(2)
        if not confirm_iphone_mirror():
            print("iPhone Mirroring was not confirmed; nothing was started.", flush=True)
            raise SystemExit(2)

        def factory():                       # built in the runner thread, with the runner's router
            from .agents.mac import MacAgent
            return IPhoneMirrorSession(MacAgent().backend, holder["runner"].router,
                                       allow_iphone_mirror=True, confirmed=True)
    client = DispatcherClient(args.url, fleet_token())
    runner = Runner(client, args.agent, args.name, dry_run=args.dry_run, approval_timeout=args.approval_timeout,
                    office_url=args.office_url, stop_file=args.stop_file, real=args.real, observe=args.observe,
                    allow_phone_typing=args.allow_phone_typing, agent_factory=factory,
                    **({"runs_dir": Path(args.runs_dir)} if args.runs_dir else {}))
    holder["runner"] = runner
    runner.loop(once=args.once)


if __name__ == "__main__":
    main()
