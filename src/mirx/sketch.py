"""Sketch mode: a clean outline-and-fill picture in Paint, planned by Nexus Auto.

One streamed `auto` call writes the picture as a short list of shapes, back to front. Code never
decides what the picture is; it only turns that list into mouse work:

1. the shapes are rasterised offline into a label map (which shape is on top at every pixel);
2. every visible piece gets one closed pencil loop traced along its own inner edge, so a bucket
   pour inside it cannot leak, however the shapes overlap;
3. loops and pours are simulated before the mouse moves, then drawn: loops, pours grouped by
   colour, thin lines last;
4. the agent's own capture of the canvas is checked twice: before pouring (a pour that would leak
   on the real line art is not made; its loop is redrawn once) and at the end (a piece that is
   still white is poured again).

Every step is reported to an optional `say(text, at, kind)` callback, which the overlay shows
beside the canvas. No picture, shape list or drawing library is built in: the shapes come from the
model, and `Sketcher` talks to Paint only through a small driver (`sketch_win.WindowsPaint`, or
`FakePaint` in the tests).
"""

from __future__ import annotations

import difflib
import math
import re
import time
from dataclasses import dataclass, field

MARGIN = 10            # nothing is drawn this close to the canvas edge (Paint's resize handles sit there)
MAX_SHAPES = 60
MIN_AREA = 24          # visible pieces smaller than this are left out
MIN_CLEAR = 3          # a pour needs a seed at least this many pixels inside its piece
DP_EPS = 0.75          # how far a simplified loop may stray from the traced edge, in pixels
OUTLINE = "black"

# The names Paint's default palette usually carries, with their colours. Used only when no Paint
# window is open (plan-only previews and tests); a real run reads names and colours from the toolbar.
DEFAULT_PALETTE = {
    "Black": (0, 0, 0), "Gray-50%": (127, 127, 127), "Dark red": (136, 0, 21), "Red": (237, 28, 36),
    "Orange": (255, 127, 39), "Yellow": (255, 242, 0), "Green": (34, 177, 76), "Turquoise": (0, 162, 232),
    "Indigo": (63, 72, 204), "Purple": (163, 73, 164), "White": (255, 255, 255), "Gray-25%": (195, 195, 195),
    "Brown": (185, 122, 87), "Rose": (255, 174, 201), "Gold": (255, 201, 14), "Light yellow": (239, 228, 176),
    "Lime": (181, 230, 29), "Light turquoise": (153, 217, 234), "Blue-gray": (112, 146, 190),
    "Lavender": (200, 191, 231)}

# Everyday colour words a model may write that are not toolbar names: the toolbar names to try, in
# order, then a colour to match by nearness when none of those is on this machine's toolbar.
_GENERIC = {
    "tan": (["Light yellow", "Brown"], (225, 200, 160)), "beige": (["Light yellow"], (240, 225, 185)),
    "cream": (["Light yellow"], (245, 235, 190)), "ivory": (["Light yellow", "White"], (245, 240, 215)),
    "khaki": (["Light yellow"], (235, 225, 170)), "peach": (["Light yellow", "Rose"], (255, 218, 185)),
    "pink": (["Rose"], (255, 182, 193)), "salmon": (["Rose"], (255, 170, 190)),
    "grey": (["Gray-50%", "Gray"], (128, 128, 128)), "gray": (["Gray-50%", "Gray"], (128, 128, 128)),
    "lightgray": (["Gray-25%", "Light gray"], (195, 195, 195)), "lightgrey": (["Gray-25%", "Light gray"], (195, 195, 195)),
    "silver": (["Gray-25%", "Light gray"], (195, 195, 195)), "darkgray": (["Gray-50%", "Gray"], (110, 110, 110)),
    "darkgrey": (["Gray-50%", "Gray"], (110, 110, 110)), "blue": (["Indigo", "Turquoise"], (50, 80, 210)),
    "darkblue": (["Indigo"], (50, 60, 190)), "navy": (["Indigo"], (50, 60, 160)),
    "lightblue": (["Light turquoise"], (160, 215, 235)), "skyblue": (["Light turquoise"], (150, 210, 235)),
    "cyan": (["Turquoise"], (0, 170, 230)), "teal": (["Turquoise"], (0, 160, 200)),
    "darkbrown": (["Brown", "Dark red"], (150, 90, 60)), "lightbrown": (["Brown"], (200, 150, 110)),
    "darkgreen": (["Green"], (30, 150, 70)), "lightgreen": (["Lime"], (170, 225, 60)),
    "violet": (["Purple"], (160, 80, 170)), "magenta": (["Purple", "Rose"], (200, 60, 170)),
    "maroon": (["Dark red"], (130, 0, 20)), "crimson": (["Red"], (230, 30, 40)), "amber": (["Gold"], (255, 200, 20))}

SKETCH_SYSTEM = (
    "You draw a clean cartoon picture in Microsoft Paint by listing shapes. The canvas is {w} x {h} pixels: "
    "(0,0) is the top-left corner, x grows to the right, y grows downward. Reply with one command per line and "
    "nothing else. Allowed commands, and only these:\n"
    "  note <2 to 6 words>                    names the part the next shapes draw (shown to the person watching)\n"
    "  ellipse cx,cy rx,ry [angle] <colour>   a filled ellipse; the optional angle turns it, in degrees\n"
    "  blob x,y x,y x,y ... <colour>          a filled smooth closed shape through 4 to 24 points listed around its edge\n"
    "  poly x,y x,y x,y ... <colour>          a filled closed shape with straight edges, 3 to 24 points\n"
    "  tube x,y x,y ... w=<width> <colour>    a filled thick rounded band along a smooth curve through 2 to 12 points "
    "(arms, legs, tails, necks, stems)\n"
    "  curve x,y x,y x,y ...                  a thin black smooth line through 3 to 12 points (mouths, brows, creases)\n"
    "  line x,y x,y ...                       a thin black straight line through 2 to 12 points\n"
    "  done\n"
    "Colours, only these names: {colours}\n"
    "How the picture is made: the shapes are painted in the order you list them, each one on top of the ones "
    "before it, and every filled shape gets a thin black outline. So list them back to front: what is behind "
    "first (far ears, tail, far limbs), then the body and head, then what sits on top (belly patch, face patch, "
    "eyes, nose, mouth, near limbs) last. A later shape hides the part of an earlier shape it covers; use that to "
    "join parts cleanly (an arm that starts inside the body, ears half hidden behind the head).\n"
    "Rules for a good drawing:\n"
    "- One subject, drawn large: it fills about two thirds of the canvas height and sits near the middle. Keep "
    "every point between x {m} and {xmax} and between y {m} and {ymax}.\n"
    "- Build it from a few big simple shapes with correct proportions first, then add the small features that "
    "make it recognisable. Use 12 to 40 shapes in all.\n"
    "- Nothing floats: every part touches or overlaps the part it is attached to (a foot overlaps the end of "
    "its leg or the lower edge of the body, a hand overlaps the end of its arm, a held object overlaps the hand).\n"
    "- Leave the background empty (white) unless the request asks for a scene.\n"
    "- An eye is a Black ellipse with a small White ellipse on top of it. Mouths and creases are curve lines.\n"
    "- Put a note line before each part, for example: note left ear\n"
    "- No letters or words in the picture unless the request asks for them.\n"
    "Decide the layout quickly; do not deliberate at length before writing. "
    "No prose, no explanations, no other commands. The shape list is the only output.")

_NUM = r"-?\d+(?:\.\d+)?"
_PT = re.compile(rf"({_NUM})\s*,\s*({_NUM})")
_ELLIPSE = re.compile(rf"^ellipse\s+({_NUM})\s*,\s*({_NUM})\s+({_NUM})\s*,\s*({_NUM})(?:\s+({_NUM}))?\s+(\D.*)$", re.I)
_CLOSED = re.compile(rf"^(poly|blob)\s+((?:{_NUM}\s*,\s*{_NUM}\s+){{3,}})(\D.*)$", re.I)
_TUBE = re.compile(rf"^tube\s+((?:{_NUM}\s*,\s*{_NUM}\s+){{2,}})w\s*=\s*({_NUM})\s+(\D.*)$", re.I)
_OPEN = re.compile(rf"^(curve|line)\s+((?:{_NUM}\s*,\s*{_NUM}\s*){{2,}})$", re.I)
_NOTE = re.compile(r"^note\s*:?\s+(.{1,80})$", re.I)


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name or "").lower())


class SketchRefused(ValueError):
    """The plan cannot be drawn: no usable shape, too many shapes, or too many lines that are not commands."""


@dataclass
class Shape:
    kind: str                                   # ellipse | blob | poly | tube | curve | line
    pts: list[tuple[float, float]]
    fill: str | None = None                     # toolbar colour name for a filled shape; None for a thin line
    rx: float = 0.0
    ry: float = 0.0
    angle: float = 0.0
    width: float = 0.0
    note: str = ""
    index: int = 0

    @property
    def closed(self) -> bool:
        return self.kind in ("ellipse", "blob", "poly", "tube")


@dataclass
class Plan:
    what: str
    size: tuple[int, int]
    colours: dict[str, tuple[int, int, int]]    # toolbar name -> colour, as read from this machine's Paint
    shapes: list[Shape] = field(default_factory=list)
    lines: list[str] = field(default_factory=list)          # accepted lines, as normalised
    refused: list[tuple[str, str]] = field(default_factory=list)
    served: str = ""
    seconds: float = 0.0


class SketchParser:
    """Accepts only the sketch commands. Points are clamped into the canvas; a colour must be a toolbar
    name (an everyday colour word is mapped to the nearest toolbar colour). A line that is not a command
    is recorded and skipped; more than `max_refused` of them refuses the whole plan."""

    def __init__(self, colours: dict[str, tuple[int, int, int]], size: tuple[int, int] = (1000, 600),
                 max_shapes: int = MAX_SHAPES, max_refused: int = 6):
        self.colours = dict(colours)
        self.size = (int(size[0]), int(size[1]))
        self.max_shapes, self.max_refused = int(max_shapes), int(max_refused)
        self._by_norm = {_norm(n): n for n in self.colours}
        self.note = ""
        self.shapes: list[Shape] = []
        self.lines: list[str] = []
        self.refused: list[tuple[str, str]] = []

    def colour(self, text: str) -> str | None:
        raw = re.sub(r"^(fill|colour|color)\s*[=:]\s*", "", str(text or "").strip().strip("\"'"), flags=re.I)
        key = _norm(raw.strip("\"'"))
        if not key:
            return None
        if key in self._by_norm:
            return self._by_norm[key]
        if key in _GENERIC and self.colours:
            names, rgb = _GENERIC[key]
            for n in names:
                if _norm(n) in self._by_norm:
                    return self._by_norm[_norm(n)]
            return min(self.colours, key=lambda n: sum((a - c) ** 2 for a, c in zip(self.colours[n], rgb)))
        close = difflib.get_close_matches(key, list(self._by_norm), n=1, cutoff=0.72)
        return self._by_norm[close[0]] if close else None

    def _clamp(self, x: float, y: float) -> tuple[float, float]:
        w, h = self.size
        return (min(max(float(x), MARGIN), w - 1 - MARGIN), min(max(float(y), MARGIN), h - 1 - MARGIN))

    def _points(self, text: str) -> list[tuple[float, float]]:
        return [self._clamp(float(a), float(b)) for a, b in _PT.findall(text)]

    def _add(self, shape: Shape, text: str) -> Shape:
        if len(self.shapes) >= self.max_shapes:
            raise SketchRefused(f"more than {self.max_shapes} shapes")
        shape.index, shape.note = len(self.shapes), self.note
        self.shapes.append(shape)
        self.lines.append(text)
        return shape

    def _refuse(self, text: str, why: str) -> None:
        self.refused.append((text[:80], why))
        if len(self.refused) > self.max_refused:
            raise SketchRefused(f"too many lines that are not sketch commands (last: {why})")

    def parse_line(self, raw: str):
        """Returns "done", a Shape, or None (a note, or a line that was skipped)."""
        text = " ".join(str(raw or "").replace("`", " ").strip().split())
        text = re.sub(r"^(?:[-*•]\s+|\d{1,2}[.)]\s+)", "", text)
        if not text:
            return None
        low = text.lower()
        if low in ("done", "done.", "end"):
            return "done"
        m = _NOTE.match(text)
        if m:
            self.note = m.group(1).strip().strip("\"'.")[:60]
            self.lines.append(f"note {self.note}")
            return None
        m = _ELLIPSE.match(text)
        if m:
            cx, cy, rx, ry = (float(m.group(i)) for i in (1, 2, 3, 4))
            fill = self.colour(m.group(6))
            if fill is None:
                return self._refuse(text, f"unknown colour {m.group(6)!r}")
            if rx < 1 or ry < 1:
                return self._refuse(text, "an ellipse needs radii of at least 1")
            cx, cy = self._clamp(cx, cy)
            return self._add(Shape("ellipse", [(cx, cy)], fill, rx=min(rx, 2000.0), ry=min(ry, 2000.0),
                                   angle=float(m.group(5) or 0.0)), text)
        m = _CLOSED.match(text)
        if m:
            pts = self._points(m.group(2))
            fill = self.colour(m.group(3))
            if fill is None:
                return self._refuse(text, f"unknown colour {m.group(3)!r}")
            need = 4 if m.group(1).lower() == "blob" else 3
            if not need <= len(pts) <= 40:
                return self._refuse(text, f"{m.group(1).lower()} needs {need} to 40 points")
            return self._add(Shape(m.group(1).lower(), pts, fill), text)
        m = _TUBE.match(text)
        if m:
            pts = self._points(m.group(1))
            fill = self.colour(m.group(3))
            if fill is None:
                return self._refuse(text, f"unknown colour {m.group(3)!r}")
            width = float(m.group(2))
            if not 2 <= len(pts) <= 24 or not 3 <= width <= 400:
                return self._refuse(text, "tube needs 2 to 24 points and a width of 3 to 400")
            return self._add(Shape("tube", pts, fill, width=width), text)
        m = _OPEN.match(text)
        if m:
            pts = self._points(m.group(2))
            need = 3 if m.group(1).lower() == "curve" else 2
            if not need <= len(pts) <= 24:
                return self._refuse(text, f"{m.group(1).lower()} needs {need} to 24 points")
            return self._add(Shape(m.group(1).lower(), pts, None), text)
        return self._refuse(text, "not a sketch command")


def system_prompt(size: tuple[int, int], colours: list[str]) -> str:
    w, h = size
    return SKETCH_SYSTEM.format(w=w, h=h, m=MARGIN + 10, xmax=w - MARGIN - 10, ymax=h - MARGIN - 10,
                                colours=", ".join(colours))


def plan_sketch(router, what: str, colours: dict[str, tuple[int, int, int]], size: tuple[int, int], *,
                task_id: str | None = None, on_note=None, effort: str = "low", max_tokens: int = 16000,
                extra: str = "", cancel=None) -> Plan:
    """One streamed `auto` call. Lines are validated as they arrive; `on_note(text)` is called for each
    note line so the person watching sees the plan take shape. A served model that spends its whole
    budget thinking returns nothing: that is asked for once more with twice the budget. `cancel`
    (a threading.Event): stop reading the stream as soon as it is set."""
    plan = Plan(what=what, size=(int(size[0]), int(size[1])), colours=dict(colours))
    system = system_prompt(plan.size, list(colours))
    user = f"Draw: {what}" + (f"\n{extra}" if extra else "")
    t0 = time.time()
    parser = SketchParser(colours, size)
    try:
        for attempt, budget in enumerate((max_tokens, max_tokens * 2)):
            if cancel is not None and cancel.is_set():
                break
            parser = SketchParser(colours, size)
            hurry = "" if attempt == 0 else ("\nYour last answer was empty: you used the whole budget thinking. "
                                             "Think briefly and write the shape list now.")
            messages = [{"role": "system", "content": system + hurry}, {"role": "user", "content": user}]
            for raw in router.stream_lines(messages, task_id=task_id, max_tokens=budget, reasoning_effort=effort,
                                           label="sketch plan" if attempt == 0 else "sketch plan (retry)"):
                if cancel is not None and cancel.is_set():
                    break
                before = parser.note
                got = parser.parse_line(raw)
                if got == "done":
                    break
                if on_note is not None and parser.note != before:
                    try:
                        on_note(parser.note)
                    except Exception:  # noqa: BLE001 - the overlay must never break a plan
                        pass
            if cancel is not None and cancel.is_set():
                break
            if any(s.closed for s in parser.shapes) or parser.lines or parser.refused:
                break                                   # an answer came back (usable or not): no second call
    finally:
        plan.seconds = round(time.time() - t0, 2)
        plan.shapes, plan.lines, plan.refused = parser.shapes, parser.lines, parser.refused
    if not any(s.closed for s in plan.shapes):
        raise SketchRefused("the plan had no filled shape")
    return plan


def parse_plan(text: str, colours: dict[str, tuple[int, int, int]], size: tuple[int, int], what: str = "") -> Plan:
    """A plan from saved text (tests, replays of a saved plan)."""
    parser = SketchParser(colours, size)
    for raw in str(text or "").splitlines():
        if parser.parse_line(raw) == "done":
            break
    if not any(s.closed for s in parser.shapes):
        raise SketchRefused("the plan had no filled shape")
    return Plan(what=what, size=(int(size[0]), int(size[1])), colours=dict(colours), shapes=parser.shapes,
                lines=parser.lines, refused=parser.refused)


# ---------- geometry ----------

def _ellipse_points(cx, cy, rx, ry, angle_deg, step: float = 2.0) -> list[tuple[float, float]]:
    n = max(16, int(2 * math.pi * max(rx, ry) / step))
    ca, sa = math.cos(math.radians(angle_deg)), math.sin(math.radians(angle_deg))
    out = []
    for i in range(n):
        t = 2 * math.pi * i / n
        x, y = rx * math.cos(t), ry * math.sin(t)
        out.append((cx + x * ca - y * sa, cy + x * sa + y * ca))
    return out


def _catmull(p0, p1, p2, p3, step: float) -> list[tuple[float, float]]:
    n = max(2, int(math.hypot(p2[0] - p1[0], p2[1] - p1[1]) / step))
    out = []
    for i in range(n):
        t = i / n
        t2, t3 = t * t, t * t * t
        out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    return out


def smooth_closed(pts, step: float = 2.0) -> list[tuple[float, float]]:
    n = len(pts)
    out = []
    for i in range(n):
        out += _catmull(pts[i - 1], pts[i], pts[(i + 1) % n], pts[(i + 2) % n], step)
    return out


def smooth_open(pts, step: float = 2.0) -> list[tuple[float, float]]:
    n = len(pts)
    if n < 3:
        return [tuple(p) for p in pts]
    out = []
    for i in range(n - 1):
        out += _catmull(pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(n - 1, i + 2)], step)
    out.append(tuple(pts[-1]))
    return out


def simplify(points: list[tuple[int, int]], eps: float = DP_EPS) -> list[tuple[int, int]]:
    """Douglas-Peucker on an open chain: keeps the ends and every point further than eps from the chord."""
    n = len(points)
    if n < 3:
        return list(points)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        ax, ay = points[a]
        bx, by = points[b]
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        best, bi = -1.0, -1
        for i in range(a + 1, b):
            px, py = points[i]
            d = (abs(dy * (px - ax) - dx * (py - ay)) / length) if length else math.hypot(px - ax, py - ay)
            if d > best:
                best, bi = d, i
        if best > eps:
            keep[bi] = True
            stack.append((a, bi))
            stack.append((bi, b))
    return [p for p, k in zip(points, keep) if k]


def simplify_loop(loop: list[tuple[int, int]], eps: float = DP_EPS) -> list[tuple[int, int]]:
    """A closed loop (first point == last point) simplified in two halves, so the chord is never zero."""
    if len(loop) < 5:
        return list(loop)
    x0, y0 = loop[0]
    far = max(range(len(loop)), key=lambda i: (loop[i][0] - x0) ** 2 + (loop[i][1] - y0) ** 2)
    if far in (0, len(loop) - 1):
        return list(loop)
    return simplify(loop[:far + 1], eps) + simplify(loop[far:], eps)[1:]


# ---------- raster helpers on flat byte maps (pure Python, C-speed inner loops) ----------

_ZERO, _ONE = b"\x00", b"\x01"


def flood_spans(bits: bytearray, w: int, h: int, start: int) -> list[tuple[int, int, int]]:
    """4-connected pour over the bytes equal to 1, starting at index `start`. The poured bytes are set to
    0 in `bits`. Returns the spans as (row, x0, x1) with x1 exclusive."""
    spans: list[tuple[int, int, int]] = []
    stack = [start]
    while stack:
        i = stack.pop()
        if not bits[i]:
            continue
        y = i // w
        r0 = y * w
        r1 = r0 + w
        a = bits.rfind(_ZERO, r0, i)
        a = r0 if a < 0 else a + 1
        b = bits.find(_ZERO, i, r1)
        b = r1 if b < 0 else b
        bits[a:b] = bytes(b - a)
        spans.append((y, a - r0, b - r0))
        for ny in (y - 1, y + 1):
            if 0 <= ny < h:
                lo, hi = ny * w + (a - r0), ny * w + (b - r0)
                j = bits.find(_ONE, lo, hi)
                while j >= 0:
                    stack.append(j)
                    k = bits.find(_ZERO, j, hi)
                    if k < 0:
                        break
                    j = bits.find(_ONE, k, hi)
    return spans


def spans_area(spans) -> int:
    return sum(b - a for _, a, b in spans)


def spans_bbox(spans) -> tuple[int, int, int, int]:
    return (min(a for _, a, _b in spans), min(y for y, _a, _b in spans),
            max(b for _, _a, b in spans), max(y for y, _a, _b in spans) + 1)


_N8 = ((1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1))   # clockwise on screen, from east


def trace_loop(mask: bytearray, w: int, start: int, limit: int = 400000) -> list[tuple[int, int]]:
    """Moore boundary tracing of the piece of `mask` (bytes 1) that contains `start`, which must be its
    top-most, left-most pixel. Returns the outer edge as a closed loop of pixels (first == last). The
    mask must have a border of zeros."""
    sx, sy = start % w, start // w
    x, y, d = sx, sy, 4                         # the pixel to the west of the start is outside
    loop = [(sx, sy)]
    first = None
    while len(loop) < limit:
        nd = -1
        for t in range(1, 9):
            c = (d + t) % 8
            if mask[(y + _N8[c][1]) * w + x + _N8[c][0]]:
                nd = c
                break
        if nd < 0:                              # a single pixel
            break
        if (x, y) == (sx, sy):
            if first is None:
                first = nd
            elif nd == first:                   # about to repeat the first move: the loop is complete
                break
        x, y = x + _N8[nd][0], y + _N8[nd][1]
        loop.append((x, y))
        d = (nd + 6) % 8 if nd % 2 == 0 else (nd + 5) % 8
    if loop[-1] != loop[0]:
        loop.append(loop[0])
    return loop


def _seed(spans, w: int, h: int) -> tuple[int, int, int]:
    """The pixel deepest inside a piece and how many pixels deep it is (0 when the piece is one pixel thin)."""
    from PIL import Image, ImageFilter
    x0, y0, x1, y1 = spans_bbox(spans)
    bw, bh = x1 - x0 + 2, y1 - y0 + 2
    buf = bytearray(bw * bh)
    for y, a, b in spans:
        o = (y - y0 + 1) * bw + (a - x0 + 1)
        buf[o:o + (b - a)] = b"\xff" * (b - a)
    cur = Image.frombytes("L", (bw, bh), bytes(buf))
    last, depth = cur, 0
    while depth < 60:
        nxt = cur.filter(ImageFilter.MinFilter(3))
        if nxt.getbbox() is None:
            break
        cur, last, depth = nxt, nxt, depth + 1
    box = last.getbbox()
    data = last.tobytes()
    rows = sorted(range(box[1], box[3]), key=lambda r: abs(r - (box[1] + box[3]) // 2))
    for r in rows:
        i = data.find(b"\xff", r * bw + box[0], r * bw + box[2])
        if i >= 0:
            j = data.find(b"\x00", i, r * bw + box[2])
            j = r * bw + box[2] if j < 0 else j
            mid = (i + j - 1) // 2
            return (mid % bw) + x0 - 1, r + y0 - 1, depth
    return x0, y0, 0


@dataclass
class Region:
    """One visible piece of a filled shape: its loop, where to pour, and what to expect."""
    shape: int
    fill: str
    note: str
    area: int
    bbox: tuple[int, int, int, int]
    loop: list[tuple[int, int]]                 # simplified closed loop, canvas pixels
    seed: tuple[int, int] | None                # where to pour, or None when the piece is too thin
    clear: int = 0
    sim_spans: list = field(default_factory=list)   # what the pour covers in the offline simulation
    poured: bool = False
    skipped: str = ""                           # why no pour was made, when none was


def rasterise(plan: Plan):
    """The label map: an "L" image where each pixel holds 1 + the index of the filled shape on top (0 = none)."""
    from PIL import Image, ImageDraw
    w, h = plan.size
    img = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(img)
    for s in plan.shapes:
        if not s.closed:
            continue
        k = s.index + 1
        if s.kind == "ellipse":
            d.polygon(_ellipse_points(s.pts[0][0], s.pts[0][1], s.rx, s.ry, s.angle), fill=k)
        elif s.kind == "blob":
            d.polygon(smooth_closed(s.pts), fill=k)
        elif s.kind == "poly":
            d.polygon(s.pts, fill=k)
        elif s.kind == "tube":
            r = s.width / 2.0
            # a band is the union of discs along its centre line: no pinholes at the joints
            for cx, cy in smooth_open(s.pts, max(1.0, r / 4.0)):
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=k)
    # nothing at the canvas edge: a frame of MARGIN pixels stays empty
    m = MARGIN
    d.rectangle([0, 0, w - 1, m - 1], fill=0)
    d.rectangle([0, h - m, w - 1, h - 1], fill=0)
    d.rectangle([0, 0, m - 1, h - 1], fill=0)
    d.rectangle([w - m, 0, w - 1, h - 1], fill=0)
    return img


def find_regions(plan: Plan, label_img) -> list[Region]:
    """Every visible piece of every filled shape, back to front, each with its closed loop and pour point."""
    w, h = plan.size
    data = label_img.tobytes()
    out: list[Region] = []
    for s in plan.shapes:
        if not s.closed:
            continue
        k = s.index + 1
        table = bytes(1 if v == k else 0 for v in range(256))
        bits = bytearray(data.translate(table))
        pos = bits.find(_ONE)
        while pos >= 0:
            spans = flood_spans(bits, w, h, pos)
            area = spans_area(spans)
            if area >= MIN_AREA:
                mask = bytearray(w * h)
                for y, a, b in spans:
                    mask[y * w + a:y * w + b] = b"\x01" * (b - a)
                loop = simplify_loop(trace_loop(mask, w, pos))
                sx, sy, depth = _seed(spans, w, h)
                out.append(Region(shape=s.index, fill=s.fill or "", note=s.note, area=area,
                                  bbox=spans_bbox(spans), loop=loop,
                                  seed=(sx, sy) if depth >= MIN_CLEAR else None, clear=depth))
            pos = bits.find(_ONE, pos)
    return out


def outer_rings(label_img) -> list[list[tuple[int, int]]]:
    """One loop just outside each drawn group, so the outline against the background is as heavy as the
    lines between pieces (which are two loops side by side)."""
    from PIL import ImageFilter
    w, h = label_img.size
    grown = label_img.point(lambda v: 255 if v else 0).filter(ImageFilter.MaxFilter(3))
    bits = bytearray(grown.tobytes().translate(bytes(1 if v else 0 for v in range(256))))
    rings = []
    pos = bits.find(_ONE)
    while pos >= 0:
        spans = flood_spans(bits, w, h, pos)
        if spans_area(spans) >= MIN_AREA:
            mask = bytearray(w * h)
            for y, a, b in spans:
                mask[y * w + a:y * w + b] = b"\x01" * (b - a)
            rings.append(simplify_loop(trace_loop(mask, w, pos)))
        pos = bits.find(_ONE, pos)
    return rings


def visible_runs(plan: Plan, label_img) -> list[tuple[Shape, list[tuple[int, int]]]]:
    """The parts of each thin line that no later filled shape covers, as simplified pixel chains."""
    w, h = plan.size
    px = label_img.load()
    out = []
    for s in plan.shapes:
        if s.closed:
            continue
        chain = smooth_open(s.pts, 1.5) if s.kind == "curve" else _dense(s.pts, 1.5)
        run: list[tuple[int, int]] = []
        for fx, fy in chain:
            x, y = int(round(fx)), int(round(fy))
            ok = MARGIN <= x < w - MARGIN and MARGIN <= y < h - MARGIN and px[x, y] <= s.index
            if ok:
                if not run or run[-1] != (x, y):
                    run.append((x, y))
            elif run:
                if len(run) >= 2:
                    out.append((s, simplify(run)))
                run = []
        if len(run) >= 2:
            out.append((s, simplify(run)))
    return out


def _dense(pts, step: float) -> list[tuple[float, float]]:
    out = []
    for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
        n = max(1, int(math.hypot(x2 - x1, y2 - y1) / step))
        out += [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n)]
    out.append(tuple(pts[-1]))
    return out


def thicken(run: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """A thin line drawn there and back one pixel apart, so it is as heavy as the outlines."""
    if len(run) < 2:
        return list(run)
    dx, dy = abs(run[-1][0] - run[0][0]), abs(run[-1][1] - run[0][1])
    ox, oy = (0, 1) if dx >= dy else (1, 0)
    return list(run) + [(x + ox, y + oy) for x, y in reversed(run)]


def simulate(plan: Plan, regions: list[Region], rings, runs) -> "object":
    """Draws the loops and pours offline exactly as planned and returns the expected picture ("P" image:
    0 white, 1 outline, 2.. the plan's colours). Fills in each region's `sim_spans`; a pour that would
    escape its piece in the simulation is cancelled here, before any mouse moves."""
    from PIL import Image, ImageDraw
    w, h = plan.size
    names = list(plan.colours)
    img = Image.new("P", (w, h), 0)
    d = ImageDraw.Draw(img)
    for r in regions:
        d.line(r.loop, fill=1, width=1)
    for ring in rings:
        d.line(ring, fill=1, width=1)
    data = bytearray(img.tobytes())
    white = bytes(1 if v == 0 else 0 for v in range(256))
    for r in regions:
        r.sim_spans = []
        if r.seed is None:
            r.skipped = r.skipped or "too thin to pour"
            continue
        i = r.seed[1] * w + r.seed[0]
        if data[i] != 0:
            r.seed, r.skipped = None, "the pour point is on a line"
            continue
        bits = bytearray(bytes(data).translate(white))
        spans = flood_spans(bits, w, h, i)
        if spans_area(spans) > r.area * 1.05 + 20:
            r.seed, r.skipped = None, "the pour would leak in the simulation"
            continue
        r.sim_spans = spans
        idx = 2 + names.index(r.fill) if r.fill in names else 0
        if idx:
            fillb = bytes([idx])
            for y, a, b in spans:
                data[y * w + a:y * w + b] = fillb * (b - a)
    img = Image.frombytes("P", (w, h), bytes(data))
    d = ImageDraw.Draw(img)
    for _s, run in runs:
        d.line(thicken(run), fill=1, width=1)
    pal = [255, 255, 255, 0, 0, 0]
    for n in names:
        pal += list(plan.colours[n])
    img.putpalette(pal + [0] * (768 - len(pal)))
    return img


def white_map(rgb_img, floor: int = 232) -> bytearray:
    """1 where the picture is (near) white, 0 elsewhere, as a flat byte map."""
    from PIL import ImageChops
    r, g, b = rgb_img.convert("RGB").split()
    low = ImageChops.darker(r, ImageChops.darker(g, b))
    return bytearray(low.tobytes().translate(bytes(1 if v >= floor else 0 for v in range(256))))


def _is_white(colour: tuple[int, int, int]) -> bool:
    return min(colour) >= 232


# ---------- the executor ----------

class Stopped(Exception):
    """The person pressed stop (or said it)."""


class Sketcher:
    """Carries a Plan out through a paint driver.

    The driver provides: `size`, `tool(name)` ("pencil" or "fill"), `colour(name)`, `stroke(points)`,
    `pour(x, y)`, `capture()` (an RGB picture of the canvas at canvas size, or None), `interrupted()`
    (None, "user" when the person took the mouse, "stop" when stop was asked) and `wait_still()`.
    """

    def __init__(self, driver, say=None, outer_ring: bool = True, verify: bool = True):
        self.driver, self._say, self.outer_ring, self.verify = driver, say, outer_ring, verify
        self.tool = self.colour = None
        self.stats = {"shapes": 0, "pieces": 0, "loops": 0, "pours": 0, "lines": 0, "redrawn": 0,
                      "repoured": 0, "skipped_pours": 0, "leaks_prevented": 0, "pauses": 0, "covered": 0,
                      "stopped": False, "unfilled_after": 0, "wrong_colour": 0, "spill_pixels": 0,
                      "line_match": None, "seconds": {}}

    def say(self, text: str, at=None, kind: str = "info") -> None:
        if self._say is not None:
            try:
                self._say(text, at, kind)
            except Exception:  # noqa: BLE001 - the overlay must never break a drawing
                pass

    def _ready(self) -> None:
        why = self.driver.interrupted()
        if why == "stop":
            raise Stopped()
        if why == "user":
            self.stats["pauses"] += 1
            self.say("Paused: you took the mouse. I carry on when it is still.", None, "pause")
            if self.driver.wait_still() == "stop":
                raise Stopped()
            tool, colour = self.tool, self.colour
            self.tool = self.colour = None
            if tool:
                self._tool(tool)
            if colour:
                self._colour(colour)

    def _tool(self, name: str) -> None:
        if self.tool != name:
            self.driver.tool(name)
            self.tool = name

    def _colour(self, name: str) -> None:
        if self.colour != name:
            self.driver.colour(name)
            self.colour = name

    def _stroke(self, pts) -> None:
        self._ready()
        if self.driver.stroke(pts) is False:                    # the stroke would have started on another window
            self.stats["covered"] += 1

    def _black(self, plan: Plan) -> str:
        for n in plan.colours:
            if _norm(n) == OUTLINE:
                return n
        return min(plan.colours, key=lambda n: sum(plan.colours[n]))

    def draw(self, plan: Plan) -> dict:
        st, t0 = self.stats, time.time()
        w, h = plan.size
        label = rasterise(plan)
        regions = find_regions(plan, label)
        rings = outer_rings(label) if self.outer_ring else []
        runs = visible_runs(plan, label)
        self.expected = simulate(plan, regions, rings, runs)
        self.regions = regions
        from PIL import Image, ImageDraw
        self._loops = Image.new("L", (w, h), 0)
        pen = ImageDraw.Draw(self._loops)
        for loop in [r.loop for r in regions] + list(rings):
            pen.line(loop, fill=255, width=1)
        st["shapes"], st["pieces"] = len(plan.shapes), len(regions)
        st["seconds"]["prepare"] = round(time.time() - t0, 2)
        black = self._black(plan)
        try:
            # 1. every loop, back to front
            t1 = time.time()
            self._tool("pencil")
            self._colour(black)
            last_note = None
            for r in regions:
                if r.note and r.note != last_note:
                    self.say(f"Outlining the {r.note}.", (r.bbox[2], (r.bbox[1] + r.bbox[3]) // 2), "outline")
                    last_note = r.note
                self._stroke(r.loop + r.loop[1:3])           # run past the start so the loop is closed
                st["loops"] += 1
            for ring in rings:
                self._stroke(ring + ring[1:3])
                st["loops"] += 1
            st["seconds"]["outline"] = round(time.time() - t1, 2)

            # 2. look at the real line art before pouring anything
            t2 = time.time()
            if self.verify:
                self._check_before_pour(plan, regions, black)
            st["seconds"]["check"] = round(time.time() - t2, 2)

            # 3. pours, grouped by colour
            t3 = time.time()
            self._tool("fill")
            order = []
            for r in regions:
                if r.fill and r.fill not in order:
                    order.append(r.fill)
            for name in order:
                if _is_white(plan.colours.get(name, (0, 0, 0))):
                    continue                                   # the canvas is already white there
                batch = [r for r in regions if r.fill == name and r.seed is not None]
                if not batch:
                    continue
                self._ready()
                self._colour(name)
                last_note = None
                for r in batch:
                    if r.note and r.note != last_note:
                        self.say(f"Filling the {r.note} {name.lower()}.",
                                 (r.bbox[2], (r.bbox[1] + r.bbox[3]) // 2), "fill")
                        last_note = r.note
                    self._ready()
                    if self.driver.pour(*r.seed) is False:      # something covered that point
                        r.skipped = "covered by another window"
                        st["covered"] += 1
                        continue
                    r.poured = True
                    st["pours"] += 1
            st["skipped_pours"] = sum(1 for r in regions if r.seed is None and r.clear >= MIN_CLEAR)
            st["seconds"]["fill"] = round(time.time() - t3, 2)

            # 4. thin lines on top
            t4 = time.time()
            if runs:
                self._tool("pencil")
                self._colour(black)
                last_note = None
                for s, run in runs:
                    if s.note and s.note != last_note:
                        self.say(f"Adding the {s.note}.", (max(x for x, _ in run), run[0][1]), "detail")
                        last_note = s.note
                    self._stroke(thicken(run))
                    st["lines"] += 1
            st["seconds"]["lines"] = round(time.time() - t4, 2)

            # 5. check the finished picture and repair what is still white
            t5 = time.time()
            if self.verify:
                self._check_after(plan, regions)
            st["seconds"]["verify"] = round(time.time() - t5, 2)
        except Stopped:
            st["stopped"] = True
            self.say("Stopped.", None, "stop")
        st["seconds"]["total"] = round(time.time() - t0, 2)
        return st

    # ----- checks on the agent's own capture of the canvas -----

    def _capture(self, plan: Plan):
        """(picture, white map) of the canvas at canvas size, or (None, None)."""
        img = self.driver.capture()
        if img is None:
            return None, None
        if img.size != plan.size:
            from PIL import Image
            img = img.resize(plan.size, Image.NEAREST)
        return img, white_map(img)

    def _capture_white(self, plan: Plan):
        return self._capture(plan)[1]

    def _line_match(self, white: bytearray, size) -> float:
        """Share of the planned outline pixels that are dark (within one pixel) on the real canvas."""
        from PIL import Image, ImageChops, ImageFilter
        dark = Image.frombytes("L", size, bytes(white).translate(bytes([255, 0] + [0] * 254)))
        both = ImageChops.darker(self._loops, dark.filter(ImageFilter.MaxFilter(3)))
        want = self._loops.histogram()[255]
        return round(both.histogram()[255] / want, 3) if want else 1.0

    def _would_leak(self, white: bytearray, r: Region, w: int, h: int) -> str:
        """"" when a pour at r.seed stays inside the piece on the real line art, else the reason."""
        x, y = r.seed
        for dy in (-1, 0, 1):
            if white[(y + dy) * w + x - 1:(y + dy) * w + x + 2] != b"\x01\x01\x01":
                return "the pour point is not clear"
        spans = flood_spans(bytearray(white), w, h, y * w + x)
        if spans_area(spans) > spans_area(r.sim_spans) * 1.25 + 150:
            return "the outline is open"
        return ""

    def _check_before_pour(self, plan: Plan, regions: list[Region], black: str) -> None:
        w, h = plan.size
        white = self._capture_white(plan)
        if white is None:
            return
        self.stats["line_match"] = self._line_match(white, plan.size)
        if self.stats["line_match"] < 0.8:
            # the mouse outran Paint: every loop again, slowly, before anything is poured
            self.say("My lines came out rough. Drawing the outlines again, slower.", None, "fix")
            self._tool("pencil")
            self._colour(black)
            for r in regions:
                self._ready()
                self.driver.stroke(r.loop + r.loop[1:3], slow=True)
                self.stats["redrawn"] += 1
            white = self._capture_white(plan)
            if white is None:
                return
            self.stats["line_match"] = self._line_match(white, plan.size)
        bad = [r for r in regions if r.seed is not None and self._would_leak(white, r, w, h)]
        if bad:
            self._tool("pencil")
            self._colour(black)
            for r in bad:
                self.say(f"The outline of the {r.note or 'shape'} is open. Drawing it again before I pour.",
                         (r.bbox[2], (r.bbox[1] + r.bbox[3]) // 2), "fix")
                self._ready()
                self.driver.stroke(r.loop + r.loop[1:3], slow=True)
                self.stats["redrawn"] += 1
            white = self._capture_white(plan)
            if white is None:
                return
            for r in bad:
                why = self._would_leak(white, r, w, h)
                if why:
                    r.seed, r.skipped = None, why
                    self.stats["leaks_prevented"] += 1
                    self.say(f"Leaving the {r.note or 'shape'} unfilled: {why}, and a pour would spill.",
                             (r.bbox[2], (r.bbox[1] + r.bbox[3]) // 2), "fix")

    def _check_after(self, plan: Plan, regions: list[Region]) -> None:
        w, h = plan.size
        for attempt in (0, 1):
            img, white = self._capture(plan)
            if white is None:
                return
            px = img.load()
            unfilled, wrong = [], []
            for r in regions:
                if not r.poured or not r.sim_spans:
                    continue
                left = sum(white[y * w + a:y * w + b].count(1) for y, a, b in r.sim_spans)
                if left > 0.5 * spans_area(r.sim_spans):
                    unfilled.append(r)
                elif max(abs(a - b) for a, b in zip(px[r.seed], plan.colours[r.fill])) > 40:
                    wrong.append(r)
            self.stats["unfilled_after"], self.stats["wrong_colour"] = len(unfilled), len(wrong)
            if not (unfilled or wrong) or attempt == 1:
                break
            self._tool("fill")
            for r in unfilled + wrong:
                if r in unfilled and self._would_leak(white, r, w, h):
                    continue
                self._ready()
                self.colour = None                       # click the swatch again: the last click may have missed
                self._colour(r.fill)
                self.driver.pour(*r.seed)
                self.stats["repoured"] += 1
                was = "was still white" if r in unfilled else "had the wrong colour"
                self.say(f"The {r.note or 'shape'} {was}. It is {r.fill.lower()} now.",
                         (r.bbox[2], (r.bbox[1] + r.bbox[3]) // 2), "fix")
        # colour where the plan has none: pixels that should be white and are not, away from any line
        from PIL import Image, ImageChops, ImageFilter
        blank = self.expected.tobytes().translate(bytes(255 if v == 0 else 0 for v in range(256)))
        keep = Image.frombytes("L", (w, h), blank).filter(ImageFilter.MinFilter(7))
        frame = Image.new("L", (w, h), 0)
        frame.paste(255, (6, 6, w - 6, h - 6))           # Paint's own border shows at the edge of a capture
        want_white = ImageChops.darker(keep, frame).tobytes()
        self.stats["spill_pixels"] = sum(1 for i in range(0, w * h, 5) if want_white[i] and not white[i]) * 5


# ---------- a stand-in for Paint (tests and --dry) ----------

class FakePaint:
    """Pencil strokes are one-pixel lines and the bucket is a 4-connected pour, as in Paint. `faults`
    can drop loops or pours to exercise the checks."""

    def __init__(self, size: tuple[int, int], colours: dict[str, tuple[int, int, int]],
                 drop_strokes=(), drop_pours=()):
        from PIL import Image
        self.size = (int(size[0]), int(size[1]))
        self.colours = dict(colours)
        self.img = Image.new("RGB", self.size, (255, 255, 255))
        self._tool, self._rgb = "pencil", (0, 0, 0)
        self.drop_strokes, self.drop_pours = set(drop_strokes), set(drop_pours)
        self.strokes = self.pours = 0
        self.log: list[tuple] = []

    def tool(self, name: str) -> None:
        self._tool = name
        self.log.append(("tool", name))

    def colour(self, name: str) -> None:
        self._rgb = tuple(self.colours[name])
        self.log.append(("colour", name))

    def stroke(self, pts, slow: bool = False) -> None:
        from PIL import ImageDraw
        self.strokes += 1
        self.log.append(("stroke", len(pts), slow))
        if self.strokes in self.drop_strokes and not slow:
            pts = pts[:max(2, len(pts) // 2)]              # half a loop: an open outline
        d = ImageDraw.Draw(self.img)
        if len(pts) == 1:
            d.point(pts, fill=self._rgb)
        else:
            d.line(pts, fill=self._rgb, width=1)

    def pour(self, x: int, y: int) -> None:
        self.pours += 1
        self.log.append(("pour", x, y))
        if self.pours in self.drop_pours:
            return
        w, h = self.size
        target = self.img.getpixel((x, y))
        if target == self._rgb:
            return
        flat = self.img.tobytes()
        t = bytes(target)
        bits = bytearray(w * h)
        pos = flat.find(t)
        while pos >= 0:                                  # mark every pixel of the target colour
            if pos % 3 == 0:
                bits[pos // 3] = 1
            pos = flat.find(t, pos + 1)
        spans = flood_spans(bits, w, h, y * w + x)
        px = self.img.load()
        for yy, a, b in spans:
            for xx in range(a, b):
                px[xx, yy] = self._rgb

    def capture(self):
        return self.img.copy()

    def interrupted(self):
        return None

    def wait_still(self):
        return None
