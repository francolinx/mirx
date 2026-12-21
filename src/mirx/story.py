"""N13: story cards. Mirx draws the captions and diagrams of its own demo.

A card is one entry of the cue sheet `config/story_cards.toml` (id, title, draw). One card is drawn
in this order: clear the canvas; the title; the diagram; the stamp. Titles use the sanctioned
fallback for this build: titles of at most 12 characters in block capitals, planned as strokes by
Nexus (Paint's Text tool could not be driven reliably); the stamp is shown in a narrow Mirx window
directly under Paint. Every stroke is planned by Nexus in one streamed call (N12's planner rules:
only `drag x1,y1 x2,y2` on the 0..1000 canvas grid, `click "<colour name>"` and `done`; at most 60
strokes). A kept card can be drawn again with no model call and its stamp then says `replay`.
"""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

from .draw import DRAW_SYSTEM, DrawParser, DrawRefused
from .paths import config_dir

MAX_CARDS = 10
MAX_TITLE = 40
MAX_STROKE_TITLE = 12        # block-capital stroke titles (the sanctioned fallback)
MAX_STROKES = 60

_ID = re.compile(r"^[a-z0-9][a-z0-9\-]{0,19}$")

CARD_SYSTEM = (
    "You draw one story card in a Paint canvas ({w} x {h} pixels). Coordinates are on a 0 to 1000 grid "
    "(0,0 top-left, 1000,1000 bottom-right). Draw the title \"{title}\" in large BLOCK CAPITALS across the "
    "top third of the canvas: each letter about 120 grid units tall and built from short straight strokes. "
    "Then draw the diagram under it: {diagram}\n"
    "Reply with one command per line and nothing else. Allowed commands, and only these:\n"
    "  drag x1,y1 x2,y2      one straight brush stroke\n"
    "  path x1,y1 x2,y2 ...  one continuous stroke through 3 to 12 points: use it for round letters (C, O, S, U)\n"
    "  size 1|2|3|4          brush width (1 thin, 4 thick)\n"
    "  click \"<colour name>\"  pick a colour; one of: {colours}\n"
    "  done                  finish the card\n"
    "Rules: at most {max_strokes} strokes in total. Letters first, then the diagram. Each letter must be clearly "
    "readable: C is a curve open on the right, not an L. No prose.")


class SheetError(ValueError):
    """A cue sheet that breaks the rules (too many cards, a bad id, a title too long)."""


def parse_sheet(text: str) -> list[dict]:
    try:
        data = tomllib.loads(text)
    except Exception as exc:  # noqa: BLE001
        raise SheetError(f"cue sheet is not valid TOML: {exc}") from exc
    cards = data.get("card") or []
    if not isinstance(cards, list):
        raise SheetError("cue sheet needs [[card]] entries")
    if len(cards) > MAX_CARDS:
        raise SheetError(f"a cue sheet has at most {MAX_CARDS} cards (found {len(cards)})")
    out, seen = [], set()
    for c in cards:
        cid = str(c.get("id") or "").strip()
        title = str(c.get("title") or "").strip()
        draw = str(c.get("draw") or "").strip()
        if not _ID.match(cid):
            raise SheetError(f"bad card id {cid!r} (lower-case letters, digits and dashes)")
        if cid in seen:
            raise SheetError(f"duplicate card id {cid!r}")
        if not title or len(title) > MAX_TITLE:
            raise SheetError(f"card {cid!r}: title must be 1 to {MAX_TITLE} characters")
        if len(draw) > 200:
            raise SheetError(f"card {cid!r}: draw is one line of at most 200 characters")
        seen.add(cid)
        out.append({"id": cid, "title": title, "draw": draw})
    return out


def load_sheet(path: str | Path) -> list[dict]:
    return parse_sheet(Path(path).read_text(encoding="utf-8"))


def write_sheet(path: str | Path, cards: list[dict], draft: bool = True) -> None:
    lines = []
    if draft:
        lines.append("# DRAFT - made from the narration; edit freely. The words in the final video are yours.")
    lines.append("# Each [[card]]: id, title (at most 40 characters; stroke titles at most 12 in BLOCK CAPITALS),")
    lines.append("# and draw (one line saying what the diagram shows; may be empty).")
    for c in cards:
        lines.append("")
        lines.append("[[card]]")
        lines.append(f'id = "{c["id"]}"')
        lines.append(f'title = {json.dumps(str(c["title"]))}')
        lines.append(f'draw = {json.dumps(str(c.get("draw") or ""))}')
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")


def next_card(cards: list[dict], last_id: str | None) -> dict | None:
    """The card after `last_id` in cue-sheet order (the first card when there is no last one)."""
    if not cards:
        return None
    if last_id is None:
        return cards[0]
    for i, c in enumerate(cards):
        if c["id"] == last_id:
            return cards[i + 1] if i + 1 < len(cards) else None
    return cards[0]


def card_by_id(cards: list[dict], cid: str) -> dict | None:
    return next((c for c in cards if c["id"] == cid), None)


def stroke_title(card: dict) -> str:
    """The title as it is drawn with strokes: upper case, at most 12 characters."""
    title = re.sub(r"\s+", " ", str(card.get("title") or "")).strip().upper()
    if not title or len(title) > MAX_STROKE_TITLE:
        raise SheetError(f"card {card.get('id')!r}: a stroke title must be 1 to {MAX_STROKE_TITLE} block capitals")
    if not re.fullmatch(r"[A-Z0-9 ]+", title):
        raise SheetError(f"card {card.get('id')!r}: a stroke title may only use letters, digits and spaces")
    return title


def stamp_line(live: bool, strokes: int, seconds: float, served: str = "") -> str:
    """The stamp every finished card carries: its own true numbers. It cannot be switched off."""
    kind = "live" if live else "replay"
    parts = [kind, f"{int(strokes)} strokes", f"{seconds:.1f} s"]
    if live and served:
        parts.append(served)
    return ", ".join(parts)


class FixedPlanner:
    """A planner that returns fixed command lines (no model call): clear card, keep card, refusals."""

    streamed = True

    def __init__(self, lines: list[str]):
        self.lines = list(lines)
        self.lines_yielded = 0
        self.parser = None

    def __call__(self, intent: str, obs: dict | None = None):
        for line in self.lines:
            self.lines_yielded += 1
            yield line


def process_command_line(pid: int) -> str:
    """The command line of `pid` on this machine, or '' when it cannot be read."""
    import subprocess
    import sys
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return ""
    if pid <= 1:
        return ""
    if sys.platform.startswith("linux"):
        try:
            raw = Path(f"/proc/{pid}/cmdline").read_bytes()
        except OSError:
            return ""
        return raw.replace(b"\x00", b" ").decode("utf-8", "replace").strip()
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["ps", "-p", str(pid), "-o", "command="],
                               capture_output=True, text=True, timeout=3)
            return r.stdout.strip() if r.returncode == 0 else ""
        except Exception:  # noqa: BLE001
            return ""
    if sys.platform == "win32":
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                f"(Get-CimInstance Win32_Process -Filter 'ProcessId={pid}').CommandLine"],
                               capture_output=True, text=True, timeout=5)
            return r.stdout.strip()
        except Exception:  # noqa: BLE001
            return ""
    return ""


def is_stamp_pid(pid: int) -> bool:
    """True only when `pid` is a live stamp window process (its command line names stamp_window)."""
    import os
    try:
        if int(pid) <= 1 or int(pid) == os.getpid():
            return False
    except (TypeError, ValueError):
        return False
    cmd = process_command_line(pid)
    if not cmd:
        return False
    # the exact module invocation, not any process whose text merely mentions the name
    parts = cmd.split()
    return any(parts[i] == "-m" and parts[i + 1] == "mirx.stamp_window" for i in range(len(parts) - 1))


class CardDeck:
    """Files and the stamp window for story cards: the cue sheet, kept plans, the last card drawn
    and the stamp process. `spawn_stamp(text, x, y, width)` is injectable for offline tests."""

    def __init__(self, runs: str | Path, sheet_path: str | Path | None = None, spawn_stamp=None):
        self.runs = Path(runs)
        self.sheet_path = Path(sheet_path) if sheet_path else config_dir() / "story_cards.toml"
        self.spawn_stamp = spawn_stamp or self._spawn_stamp
        self.stamp_proc = None
        self._pidfile = self.runs / "story_stamp.pid"
        self.stamps: list[dict] = []

    def cards(self) -> list[dict]:
        return load_sheet(self.sheet_path) if self.sheet_path.exists() else []

    def _read_json(self, path: Path, default):
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return default

    def last_id(self) -> str | None:
        return self._read_json(self.runs / "story_state.json", {}).get("last")

    def set_last(self, cid: str) -> None:
        self.runs.mkdir(parents=True, exist_ok=True)
        (self.runs / "story_state.json").write_text(json.dumps({"last": cid}), encoding="utf-8")

    def save_last_plan(self, cid: str, lines: list[str]) -> None:
        self.runs.mkdir(parents=True, exist_ok=True)
        (self.runs / "story_last.json").write_text(json.dumps({"id": cid, "lines": lines}), encoding="utf-8")

    def kept_path(self, cid: str) -> Path:
        return self.runs / "story_kept" / f"{cid}.json"

    def kept_plan(self, cid: str) -> list[str] | None:
        data = self._read_json(self.kept_path(cid), None)
        return list(data.get("lines") or []) if isinstance(data, dict) else None

    def keep(self, cid: str) -> bool:
        """Keep the plan that was just drawn for `cid` (off by default: only `keep card <id>` does this)."""
        last = self._read_json(self.runs / "story_last.json", None)
        if not isinstance(last, dict) or last.get("id") != cid or not last.get("lines"):
            return False
        self.kept_path(cid).parent.mkdir(parents=True, exist_ok=True)
        self.kept_path(cid).write_text(json.dumps({"id": cid, "lines": last["lines"]}), encoding="utf-8")
        return True

    def kill_stamp(self) -> None:
        if self.stamp_proc is not None:
            try:
                self.stamp_proc.terminate()
            except Exception:  # noqa: BLE001
                pass
            self.stamp_proc = None
        try:
            pid = int(self._pidfile.read_text(encoding="ascii").strip())
            if is_stamp_pid(pid):
                import os
                import signal
                os.kill(pid, signal.SIGTERM)
        except Exception:  # noqa: BLE001 - no old stamp window
            pass
        try:
            self._pidfile.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass

    def stamp(self, text: str, x: int, y: int, width: int) -> None:
        self.kill_stamp()
        self.stamps.append({"text": text, "x": int(x), "y": int(y), "width": int(width)})
        self.spawn_stamp(text, int(x), int(y), int(width))

    def _spawn_stamp(self, text: str, x: int, y: int, width: int) -> None:
        import os
        import subprocess
        import sys
        self.runs.mkdir(parents=True, exist_ok=True)
        src = str(Path(__file__).resolve().parents[1])      # so the child finds mirx without an install
        env = dict(os.environ)
        env["PYTHONPATH"] = src + os.pathsep + env.get("PYTHONPATH", "")
        self.stamp_proc = subprocess.Popen([sys.executable, "-m", "mirx.stamp_window", text, str(x), str(y), str(width)],
                                           env=env)
        try:
            self._pidfile.write_text(str(self.stamp_proc.pid), encoding="ascii")
        except Exception:  # noqa: BLE001
            pass


class CardPlanner:
    """The planner for one card: a kept plan replayed with no model call, or one streamed `auto`
    call for the whole card (title strokes + diagram), validated line by line by DrawParser."""

    streamed = True

    def __init__(self, router, card: dict, *, canvas_size: tuple[int, int] = (0, 0),
                 colours: list[str] | None = None, task_id: str | None = None,
                 replay_lines: list[str] | None = None, stop_check=None,
                 max_strokes: int = MAX_STROKES):
        self.router, self.card, self.task_id = router, card, task_id
        self.canvas_size = canvas_size
        self.colours = list(colours or [])
        self.parser = DrawParser(self.colours, max_strokes)
        self.replay_lines = list(replay_lines) if replay_lines is not None else None
        self.stop_check = stop_check
        self._last_stop_poll = 0.0
        self.lines_yielded = 0
        self.refused: str | None = None
        self.stopped = False
        self.plan: list[str] = []

    def _system(self) -> str:
        w, h = self.canvas_size
        diagram = self.card.get("draw") or "a simple symbol of your choice for the card"
        return CARD_SYSTEM.format(w=w, h=h, title=stroke_title(self.card), diagram=diagram,
                                  colours=", ".join(self.colours) or "(toolbar colours)",
                                  max_strokes=self.parser.max_strokes)

    def _stopped(self) -> bool:
        import time
        if self.stop_check is None:
            return False
        now = time.monotonic()
        if now - self._last_stop_poll < 0.5:
            return False
        self._last_stop_poll = now
        try:
            return bool(self.stop_check())
        except Exception:  # noqa: BLE001
            return False

    def __call__(self, intent: str, obs: dict | None = None):
        if self.refused or self.stopped:
            yield 'done "cannot: card stopped"'
            return
        if self.replay_lines is not None:
            for line in self.replay_lines:
                try:
                    good = self.parser.parse_line(line)
                except DrawRefused as exc:
                    self.refused = str(exc)
                    yield 'done "cannot: kept card refused"'
                    return
                self.lines_yielded += 1
                if good != "done":
                    self.plan.append(good)
                yield good
                if good == "done":
                    return
            yield "done"
            return
        messages = [{"role": "system", "content": self._system()},
                    {"role": "user", "content": f"Draw the story card: {self.card['title']}"}]
        try:
            for raw in self.router.stream_lines(messages, task_id=self.task_id, label="card plan",
                                                max_tokens=4000, reasoning_effort="low"):
                if self._stopped():
                    self.stopped = True
                    yield 'done "cannot: stopped"'
                    return
                try:
                    line = self.parser.parse_line(raw)
                except DrawRefused as exc:
                    self.refused = str(exc)
                    reason = re.sub(r'["\\\n]+', "'", str(exc))[:80]
                    yield f'done "cannot: refused a line ({reason})"'
                    return
                self.lines_yielded += 1
                if line == "done":
                    if self.parser.strokes == 0:
                        self.refused = "the plan had no strokes"
                        yield 'done "cannot: the plan had no strokes"'
                        return
                    yield line
                    return
                self.plan.append(line)
                yield line
            if not self.refused and not self.stopped:
                if self.parser.strokes == 0:
                    self.refused = "the plan had no strokes"
                    yield 'done "cannot: the plan had no strokes"'
                else:
                    yield "done"
        except Exception as exc:  # noqa: BLE001
            self.refused = f"{type(exc).__name__}: {exc}"
            yield f'done "cannot: the card plan failed ({type(exc).__name__})"'
