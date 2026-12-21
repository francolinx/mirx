"""N12: draw a picture in Paint, fast.

One call to `auto` plans the whole picture and streams it as one short command a line; the executor
carries out each line the moment it arrives (no model call per stroke). The model may write only:
    drag x1,y1 x2,y2        one straight stroke on the 0..1000 grid of the canvas
    path x1,y1 ...          one continuous stroke through 3 to 12 points
    fill x,y                pour the current colour into the closed region at x,y
    size 1|2|3|4            brush width
    click "<colour name>"   pick a colour by the Paint toolbar's accessible name
    done
A parser refuses anything else, and more than `max_strokes` strokes. Nexus decides every stroke;
no picture, stroke list or drawing library is built in.
"""

from __future__ import annotations

import re
import time

MAX_STROKES = 200

DRAW_SYSTEM = (
    "You draw a picture with a mouse in a Paint canvas ({w} x {h} pixels). Coordinates are on a 0 to 1000 grid "
    "(0,0 is the top-left corner of the canvas, 1000,1000 the bottom-right). Reply with one command per line and "
    "nothing else. Allowed commands, and only these:\n"
    "  drag x1,y1 x2,y2      one straight brush stroke from (x1,y1) to (x2,y2) on the 0..1000 grid\n"
    "  path x1,y1 x2,y2 ...  one continuous brush stroke through 3 to 12 points (for curves and outlines)\n"
    "  fill x,y              pour the current colour into the closed region that contains (x,y) (the bucket)\n"
    "  size 1|2|3|4          brush width: 1 is thin, 4 is thick\n"
    "  click \"<colour name>\"  pick a colour from the toolbar; one of: {colours}\n"
    "  done                  finish the picture\n"
    "Rules: at most {max_strokes} strokes. Paint the background first (big strokes, fill the canvas), then the main "
    "shapes, details last. Short straight strokes and paths make curves and shapes. Every drag line has exactly four "
    "numbers (x1,y1 x2,y2). click takes ONLY a colour name from the list above, never coordinates. No prose, no "
    "explanations, no other commands. The picture is the only output.")

_DRAG = re.compile(r"^drag\s+(\d{1,4}),(\d{1,4})\s+(\d{1,4}),(\d{1,4})$")
_CLICK = re.compile(r'^click\s+"?([^"\n]{1,30}?)"?$')      # any toolbar name, e.g. "Gray-50%" or "Color 1"
_SIZE = re.compile(r"^size\s+([1-4])$")
_FILL = re.compile(r"^fill\s+(\d{1,4}),(\d{1,4})$")
_PATH = re.compile(r"^path\s+((?:\d{1,4},\d{1,4}\s*){3,12})$")
_POINT = re.compile(r"(\d{1,4}),(\d{1,4})")


class DrawRefused(ValueError):
    """A line that is not one of the allowed draw commands, or too many strokes."""


class DrawParser:
    """Refuses anything except the allowed draw commands: `drag x1,y1 x2,y2`, `path` (3-12 points),
    `fill x,y`, `size 1..4`, `click "<colour>"` and `done`; all points on the 0..1000 canvas grid."""

    def __init__(self, colours: list[str] | None = None, max_strokes: int = MAX_STROKES):
        self.colours = [c.strip().lower() for c in (colours or []) if c and c.strip()]
        self.max_strokes = int(max_strokes)
        self.strokes = 0
        self.lines = 0

    def _stroke(self, text: str) -> None:
        if self.strokes >= self.max_strokes:
            raise DrawRefused(f"more than {self.max_strokes} strokes")
        self.strokes += 1

    def parse_line(self, line: str) -> str:
        text = " ".join(str(line or "").strip().split())
        if not text:
            raise DrawRefused("empty line")
        if text == "done":
            return "done"
        self.lines += 1
        m = _DRAG.match(text)
        if m:
            pts = [int(v) for v in m.groups()]
            if any(p > 1000 for p in pts):
                raise DrawRefused(f"point outside the 0..1000 canvas grid: {text!r}")
            self._stroke(text)
            return f"drag {pts[0]},{pts[1]} {pts[2]},{pts[3]}"
        m = _PATH.match(text)
        if m:
            pts = [(int(a), int(b)) for a, b in _POINT.findall(m.group(1))]
            if not 3 <= len(pts) <= 12 or any(a > 1000 or b > 1000 for a, b in pts):
                raise DrawRefused(f"path needs 3 to 12 points on the 0..1000 grid: {text[:60]!r}")
            self._stroke(text)
            return "path " + " ".join(f"{a},{b}" for a, b in pts)
        m = _FILL.match(text)
        if m:
            x, y = int(m.group(1)), int(m.group(2))
            if x > 1000 or y > 1000:
                raise DrawRefused(f"point outside the 0..1000 canvas grid: {text!r}")
            self._stroke(text)
            return f"fill {x},{y}"
        m = _SIZE.match(text)
        if m:
            return f"size {m.group(1)}"
        m = _CLICK.match(text)
        if m:
            name = m.group(1).strip()
            if self.colours and name.lower() not in self.colours:
                raise DrawRefused(f"unknown colour {name!r}")
            return f'click "{name}"'
        raise DrawRefused(f"not an allowed draw command: {text[:60]!r}")


class DrawPlanner:
    """The planner the executor calls for `draw "<what>"`: one streamed `auto` call, one line per
    command. Each line is validated by DrawParser before it is yielded; a refused line stops the
    picture with `done "cannot: ..."` and nothing else is executed."""

    streamed = True          # one streamed plan carried out line by line (no replanning per step)

    def __init__(self, router, what: str, *, canvas_size: tuple[int, int] = (0, 0),
                 colours: list[str] | None = None, task_id: str | None = None,
                 max_strokes: int = MAX_STROKES, stop_check=None):
        self.router, self.what, self.task_id = router, what, task_id
        self.canvas_size = canvas_size
        self.colours = list(colours or [])
        self.parser = DrawParser(self.colours, max_strokes)
        self.stop_check = stop_check           # callable -> True when the task was stopped from the cockpit
        self._last_stop_poll = 0.0
        self.lines_yielded = 0
        self.refused: str | None = None
        self.stopped = False

    def _system(self) -> str:
        w, h = self.canvas_size
        return DRAW_SYSTEM.format(w=w, h=h, colours=", ".join(self.colours) or "(toolbar colours)",
                                  max_strokes=self.parser.max_strokes)

    def _stopped(self) -> bool:
        if self.stop_check is None:
            return False
        now = time.monotonic()
        if now - self._last_stop_poll < 0.5:
            return False
        self._last_stop_poll = now
        try:
            return bool(self.stop_check())
        except Exception:  # noqa: BLE001 - a failed check never stops a picture
            return False

    def __call__(self, intent: str, obs: dict | None = None):
        if self.refused or self.stopped:
            yield 'done "cannot: picture stopped"'
            return
        messages = [{"role": "system", "content": self._system()},
                    {"role": "user", "content": f"Draw: {self.what}"}]
        try:
            for raw in self.router.stream_lines(messages, task_id=self.task_id, label="draw plan",
                                                max_tokens=8000, reasoning_effort="low"):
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
                if line == "done" and self.parser.strokes == 0:
                    self.refused = "the plan had no strokes"
                    yield 'done "cannot: the plan had no strokes"'
                    return
                yield line
                if line == "done":
                    return
            # the stream ended without `done`: finish the picture where it is
            if not self.refused and not self.stopped:
                if self.parser.strokes == 0:
                    self.refused = "the plan had no strokes"
                    yield 'done "cannot: the plan had no strokes"'
                else:
                    yield "done"
        except Exception as exc:  # noqa: BLE001 - a broken stream stops the picture cleanly
            self.refused = f"{type(exc).__name__}: {exc}"
            yield f'done "cannot: the picture plan failed ({type(exc).__name__})"'
