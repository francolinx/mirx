"""A picture book drawn in Paint by sketch mode, with the words written by hand.

    .venv\\Scripts\\python.exe scripts\\paint_book.py                 # the whole book, live in Paint
    ... --plan-only            # story + every page planned by Nexus Auto, previews only: no Paint, no mouse
    ... --from runs\\book\\<dir>   # draw a book that was already planned (no model call)
    ... --pages 10 --title "Help Is on the Way" --theme "..."

What happens, in order:
1. One Nexus `auto` call writes the book: for every page the words on it and what its picture shows.
2. Every page's picture is planned by its own `auto` call (a shape list, as in sketch mode). These
   calls run side by side while the first pages are already being drawn.
3. Each page is drawn in a Paint window this script launches: the picture in the upper part of the
   canvas, then the words underneath, written letter by letter with the pencil (never typed).
4. The pages are saved as PNG and joined into book.pdf, book.gif and a contact sheet; book.json has
   the story, the seconds per page, tokens and which models Nexus served.

The mouse is used for step 3 only. Touching the mouse or keyboard pauses the drawing; the strip's
stop button or Ctrl+Alt+S ends it. Only Paint windows launched here are touched.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx import handwriting, sketch  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger  # noqa: E402
from mirx.ledger import read as read_ledger  # noqa: E402
from mirx.router import Router  # noqa: E402

TITLE = "Help Is on the Way"
THEME = ("A big red fire truck comes to save Christmas. Something has gone wrong on Christmas Eve, the big red "
         "fire truck hears about it and races through the snow, and by the last page Christmas is saved. Warm, "
         "funny, for small children. The fire truck says or thinks 'Help is on the way!' at least once.")
TRUCK = ("a big friendly Red fire truck seen from the side, facing right: a long Red box body, a Red cab at the front "
         "(the right end) with a Light turquoise side window, a White ladder with rungs lying along the top of the "
         "body, two big Black wheels with Gray-25% hubs, a small Turquoise light on the cab roof, a Yellow stripe "
         "along the body, and a face at the front of the cab: one round White eye with a Black pupil and a small "
         "curved smile under it")
# The cast: the model draws each of these ONCE (the model sheet), and every page reuses those drawings with
# the `use` command, moved, scaled, flipped or tilted. So the truck is the same truck on every page.
CAST = {
    "truck": ("the fire truck, facing right", TRUCK, 16),
    "santa": ("Santa, standing", "Santa Claus standing, seen from the front: a round Red coat with a Black belt, a big "
              "White beard, a Rose face with two small Black eyes, a Red hat with a White rim and a White bobble, "
              "two Red arms, Black boots", 12),
    "elf": ("a small elf, standing", "a small Christmas elf standing, seen from the front: a Green coat, a pointed "
            "Green hat with a Yellow bobble, a Rose face with two small Black eyes and a smile, two Green arms, "
            "Black shoes", 10),
    "sleigh": ("Santa's sleigh, empty, facing right", "Santa's empty sleigh seen from the side, facing right: a Dark "
               "red body that curls up at the front, a Yellow runner under it that curls up at the front, and a "
               "Brown sack of presents in the back", 8),
    "tree": ("a Christmas tree", "a Christmas pine tree: three Green triangles stacked, the widest at the bottom, a "
             "short Brown trunk under them and a Yellow star on the top", 6),
}
CAST_SIZE = (400, 300)                     # every cast member is designed alone on a canvas of this size
CANVAS = (1000, 600)
PICTURE = (1000, 432)                      # the model plans the picture for this part of the canvas
FRAME = (20, 20, 980, 412)                 # the picture's frame, the same on every page
GROUND_Y = 352                             # the snow band starts here; hills may rise above it
WORDS_BOX = (36, 446, 964, 588)            # the words are written here
MAX_WORDS = 10
MAX_PAGE_SHAPES = 150
# every page starts with the same stage, laid by this script: the night sky and a band of snow
STAGE = ["note the night sky",
         f"poly {FRAME[0]},{FRAME[1]} {FRAME[2]},{FRAME[1]} {FRAME[2]},{FRAME[3]} {FRAME[0]},{FRAME[3]} Indigo",
         "note the snow",
         f"poly {FRAME[0]},{GROUND_Y} {FRAME[2]},{GROUND_Y} {FRAME[2]},{FRAME[3]} {FRAME[0]},{FRAME[3]} White"]

STORY_SYSTEM = (
    "You write and direct a picture book for small children. It has exactly {n} pages; page 1 is the cover. Reply "
    "with exactly {n} lines and nothing else, one line per page, in this form:\n"
    "  <number>. <words> | <picture>\n"
    "<words> is what is written on the page: for the cover the title, for the other pages one short sentence of "
    "the story, 3 to {mw} words, plain letters and simple punctuation only.\n"
    "<picture> directs the page like a film shot, in one or two plain sentences, for an artist who has these "
    "ready-made figures: {cast}. Say where each figure in the shot is (left, middle, right, far away, high in the "
    "sky), how big the fire truck is (huge and close, normal, or small and far away), which way it drives (to the "
    "right or to the left), what is moving (speed lines behind it, snow spraying from its wheels, a rope pulled "
    "tight, the sleigh rising), and one Christmas detail of the place (a pale moon, a village with lit windows on "
    "a hill, a row of Christmas trees, a big star, falling snow). Every shot must differ from the one before it: "
    "change where the truck is, how big it is and which way it faces. The fire truck is in every picture. It is "
    "always a snowy night outdoors. Only things that are easy to draw with simple coloured shapes. Do not put "
    "words or letters in the pictures. Keep each line under 70 words, each page on ONE line, and never use the "
    "| sign inside <words> or <picture>.\n"
    "The story must make sense from page 2 to page {n}: a problem, the hero on the way, the rescue, a happy ending. "
    "No two pages say the same thing: each sentence moves the story one step on, and the last page is the happy "
    "ending with everyone together.")

PAGE_RULES = (
    "\nThis picture is one page of a picture book, {pw} wide and {ph} high. Three things are different from a "
    "single drawing:\n"
    "1. The stage is already painted, so do NOT draw it: an Indigo night sky fills the frame (x {x0} to {x1}, "
    "y {y0} to {y1}) and a White band of snow lies along the bottom from y {gy} down. You may add White hills "
    "(blob or poly) that rise above y {gy}, a moon, stars, falling snow, a far village. Keep every point inside "
    "the frame.\n"
    "2. The cast is already drawn, each figure once. Do NOT draw them yourself. Place them with this extra "
    "command:\n"
    "  use <name> x,y h=<height> [flip] [tilt=<degrees>]\n"
    "It puts the figure with the middle of its bottom edge at x,y and makes it <height> pixels tall. flip mirrors "
    "it (a figure that faces right then faces left). tilt turns it by that many degrees, front end up (5 to 12 "
    "for racing or climbing, negative for going downhill). The cast, with width to height:\n{cast}\n"
    "Figures stand ON the snow: y of a standing figure is between {gy} and {y1m}. A figure high in the sky has "
    "a smaller y. Sizes: the truck is 150 to 260 pixels tall when it is the hero of the shot and 60 to 100 when "
    "it is far away; Santa is about 150, the elf about 100, the sleigh about 110, a tree 120 to 220.\n"
    "3. Order: first your far background (moon, stars, hills, village, far trees), then the use lines from the "
    "farthest figure to the nearest, then what is in front of them (snow spray as White blobs at the wheels, a "
    "Brown tube as a rope, speed lines as thin line commands behind a fast truck, falling snow as small White "
    "ellipses of radius 3 to 5, at most 10 of them). Use at most 20 shapes of your own; the use lines do not "
    "count. At most 4 trees and at most 5 figures in one picture. Keep the whole of every figure inside the frame: "
    "a truck 240 pixels tall is about 500 wide, so its x must leave room for half of that on each side.\n"
    "Follow the shot exactly: it says who is where, how big the truck is and which way it drives.")

USE = re.compile(r"^use\s+([a-z_]+)\s+(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s+h\s*=\s*(\d+(?:\.\d+)?)\b(.*)$", re.I)


def clean_words(text: str) -> str:
    words = handwriting.clean(re.sub(r"^[\"'\s]+|[\"'\s]+$", "", str(text or ""))).split(" ")
    return " ".join(w for w in words[:MAX_WORDS + 2] if w)


def parse_story(lines: list[str], n: int) -> list[dict]:
    pages = []
    for raw in lines:
        m = re.match(r"^\s*(?:page\s*)?(\d{1,2})\s*[.):\-]\s*(.+?)\s*\|\s*(.+?)\s*$", str(raw), re.I)
        if not m:
            continue
        words, picture = clean_words(m.group(2)), " ".join(m.group(3).split())
        if words and len(picture) >= 12:
            pages.append({"words": words, "picture": picture})
    return pages[:n]


def plan_story(router, title: str, theme: str, n: int) -> list[dict]:
    """One `auto` call for the whole book; asked once more when fewer than n usable lines came back."""
    system = STORY_SYSTEM.format(n=n, mw=MAX_WORDS, cast="; ".join(f"{k} ({v[0]})" for k, v in CAST.items()))
    user = f"Title: {title}\nThe book: {theme}"
    pages: list[dict] = []
    for attempt in range(2):
        got = list(router.stream_lines([{"role": "system", "content": system},
                                        {"role": "user", "content": user + ("" if attempt == 0 else
                                         f"\nWrite all {n} lines in the form asked for.")}],
                                       task_id="book-story", max_tokens=16000, reasoning_effort="low",
                                       label="book story" if attempt == 0 else "book story (retry)"))
        pages = parse_story(got, n)
        if len(pages) == n:
            break
    if len(pages) < n:
        tail = " / ".join(str(g)[:70] for g in got[-3:])
        raise RuntimeError(f"the story came back with {len(pages)} usable pages, not {n} ({len(got)} lines; last: {tail})")
    pages[0]["words"] = clean_words(title)            # the cover carries the title as given
    return pages


def cast_list(cast: dict | None = None) -> str:
    """One line per cast member for a prompt: name, what it is, width to height."""
    rows = []
    for name, (short, _what, _k) in CAST.items():
        if cast is not None and name not in cast:
            continue
        ratio = ""
        if cast is not None:
            x0, y0, x1, y1 = cast[name]["box"]
            ratio = f", {max(0.2, (x1 - x0) / max(1.0, y1 - y0)):.1f} to 1"
        rows.append(f"  {name}: {short}{ratio}")
    return "\n".join(rows)


def page_prompt(i: int, n: int, page: dict) -> str:
    kind = "The cover" if i == 0 else f"Page {i + 1} of {n}"
    return (f"{kind} of a children's picture book about a big red fire truck that saves Christmas. The words on "
            f"this page will be: \"{page['words']}\". The shot: {page['picture']} Place the fire truck with "
            f"`use truck`, large unless the shot says it is far away. No letters or words in the picture.")


def shape_box(sh) -> tuple[float, float, float, float]:
    if sh.kind == "ellipse":
        (cx, cy), r = sh.pts[0], max(sh.rx, sh.ry) if sh.angle else None
        rx, ry = (r, r) if r else (sh.rx, sh.ry)
        return cx - rx, cy - ry, cx + rx, cy + ry
    pad = sh.width / 2.0 if sh.kind == "tube" else 0.0
    xs, ys = [p[0] for p in sh.pts], [p[1] for p in sh.pts]
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


def fmt_shape(sh) -> str:
    """A shape as the command line that draws it."""
    pts = " ".join(f"{int(round(x))},{int(round(y))}" for x, y in sh.pts)
    if sh.kind == "ellipse":
        ang = f" {int(round(sh.angle))}" if abs(sh.angle) >= 0.5 else ""
        return f"ellipse {pts} {max(2, int(round(sh.rx)))},{max(2, int(round(sh.ry)))}{ang} {sh.fill}"
    if sh.kind in ("blob", "poly"):
        return f"{sh.kind} {pts} {sh.fill}"
    if sh.kind == "tube":
        return f"tube {pts} w={max(3, int(round(sh.width)))} {sh.fill}"
    return f"{sh.kind} {pts}"


def make_cast_member(lines: list[str], palette: dict) -> dict:
    """A cast member from its shape list: the shapes and the box around them."""
    plan = sketch.parse_plan("\n".join(lines), palette, CAST_SIZE)
    boxes = [shape_box(sh) for sh in plan.shapes if sh.closed] or [shape_box(sh) for sh in plan.shapes]
    box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
    return {"lines": [fmt_shape(sh) for sh in plan.shapes], "box": [round(v, 1) for v in box]}


def design_cast(router_for, palette: dict, effort: str = "low", names: list[str] | None = None) -> dict:
    """Each cast member drawn once by its own `auto` call, side by side. A member whose call fails is left
    out (pages are then told the cast without it)."""
    names = names or list(CAST)
    out: dict[str, dict] = {}

    def one(name: str):
        _short, what, k = CAST[name]
        plan = sketch.plan_sketch(router_for(name), what, palette, CAST_SIZE, task_id=f"book-cast-{name}", effort=effort,
                                  extra=("This is one figure for the model sheet of a picture book. Draw only this, "
                                         "alone and large, on empty white: no ground, no shadow, no background. "
                                         f"Use at most {k} shapes."))
        return name, make_cast_member(plan.lines, palette)

    with ThreadPoolExecutor(max_workers=len(names)) as ex:
        futs = [ex.submit(one, nm) for nm in names]
        for f in futs:
            try:
                name, member = f.result()
                out[name] = member
            except Exception as exc:  # noqa: BLE001 - a missing cast member must not stop the book
                print("CAST_FAILED " + f"{type(exc).__name__}: {exc}"[:200], flush=True)
    return out


def _clip(x: float, y: float, inset: float = 2.0) -> tuple[float, float]:
    return (min(max(x, FRAME[0] + inset), FRAME[2] - inset), min(max(y, FRAME[1] + inset), FRAME[3] - inset))


def use_lines(member: dict, palette: dict, x: float, y: float, h: float, flip: bool = False, tilt: float = 0.0) -> list[str]:
    """The cast member's shapes placed on the page: bottom middle at (x, y), h pixels tall, mirrored when
    flip, turned by tilt degrees with the front end up. The figure stays whole: when it would cross the
    frame it is moved back inside (and made smaller when it is larger than the frame), never squashed
    against the edge. Pieces too small to outline and fill at this size are left out."""
    x0, y0, x1, y1 = member["box"]
    ax, ay = (x0 + x1) / 2.0, y1
    a = math.radians((-tilt if flip else tilt))
    ca, sa = math.cos(a), math.sin(a)
    fx0, fy0, fx1, fy1 = FRAME[0] + 6, FRAME[1] + 6, FRAME[2] - 6, FRAME[3] - 6

    def placed(k: float, ox: float, oy: float):
        def tr(px: float, py: float) -> tuple[float, float]:
            u, v = (px - ax) * k, (py - ay) * k
            if flip:
                u = -u
            return ox + u * ca + v * sa, oy - u * sa + v * ca
        return tr

    k = max(0.05, float(h) / max(1.0, y1 - y0))
    for _ in range(2):                                # fit the box of the whole figure into the frame
        tr = placed(k, x, y)
        cs = [tr(px, py) for px in (x0, x1) for py in (y0, y1)]
        bx0, by0 = min(c[0] for c in cs), min(c[1] for c in cs)
        bx1, by1 = max(c[0] for c in cs), max(c[1] for c in cs)
        shrink = min(1.0, (fx1 - fx0) / max(1.0, bx1 - bx0), (fy1 - fy0) / max(1.0, by1 - by0))
        if shrink >= 0.999:
            break
        k *= shrink
    x += max(0.0, fx0 - bx0) - max(0.0, bx1 - fx1)
    y += max(0.0, fy0 - by0) - max(0.0, by1 - fy1)
    tr = placed(k, x, y)

    out = []
    for sh in sketch.parse_plan("\n".join(member["lines"]), palette, CAST_SIZE).shapes:
        t = sketch.Shape(sh.kind, [_clip(*tr(px, py)) for px, py in sh.pts], sh.fill, rx=sh.rx * k, ry=sh.ry * k,
                         angle=(-sh.angle if flip else sh.angle) - math.degrees(a), width=sh.width * k)
        bx0, by0, bx1, by1 = shape_box(t)
        if t.closed and min(bx1 - bx0, by1 - by0) < 6.0:          # too small to outline and pour
            continue
        if not t.closed and max(bx1 - bx0, by1 - by0) < 5.0:
            continue
        out.append(fmt_shape(t))
    return out


def expand_page(raw_lines, palette: dict, cast: dict) -> tuple[list[str], list[tuple[str, str]]]:
    """The model's page lines as plain shape commands: the stage first, `use` lines replaced by the cast
    member's shapes, every point kept inside the frame. Returns (lines, refused)."""
    parser = sketch.SketchParser(palette, PICTURE, max_shapes=MAX_PAGE_SHAPES, max_refused=12)
    out = list(STAGE)
    count = 2
    for raw in raw_lines:
        text = " ".join(str(raw or "").replace("`", " ").strip().split())
        text = re.sub(r"^(?:[-*•]\s+|\d{1,2}[.)]\s+)", "", text)
        m = USE.match(text)
        if m:
            name = m.group(1).lower()
            if name not in cast:
                parser.refused.append((text[:80], f"no cast member {name!r}"))
                continue
            rest = m.group(5).lower()
            tm = re.search(r"tilt\s*=\s*(-?\d+(?:\.\d+)?)", rest)
            placed = use_lines(cast[name], palette, float(m.group(2)), float(m.group(3)),
                               min(400.0, max(20.0, float(m.group(4)))), flip="flip" in rest,
                               tilt=max(-25.0, min(25.0, float(tm.group(1)))) if tm else 0.0)
            if count + len(placed) > MAX_PAGE_SHAPES:
                break
            out.append(f"note {CAST[name][0].split(',')[0]}")
            out.extend(placed)
            count += len(placed)
            continue
        before = parser.note
        try:
            got = parser.parse_line(text)
        except sketch.SketchRefused:
            break
        if got == "done":
            break
        if parser.note != before:
            out.append(f"note {parser.note}")
        if isinstance(got, sketch.Shape):
            if count >= MAX_PAGE_SHAPES:
                break
            # a blob or a tube is a smooth curve through its points and swings past them: keep those further in
            inset = 16.0 if got.kind in ("blob", "tube") else 2.0
            if got.kind == "tube":
                inset += got.width / 2.0
            got.pts = [_clip(px, py, inset) for px, py in got.pts]
            if got.kind == "ellipse":                 # an ellipse must not leave the frame either
                cx, cy = got.pts[0]
                got.rx = min(got.rx, max(2.0, min(cx - FRAME[0], FRAME[2] - cx)))
                got.ry = min(got.ry, max(2.0, min(cy - FRAME[1], FRAME[3] - cy)))
            out.append(fmt_shape(got))
            count += 1
    return out, parser.refused


def plan_page_lines(router, i: int, n: int, page: dict, palette: dict, cast: dict, effort: str = "low",
                    max_tokens: int = 16000) -> tuple[list[str], list]:
    """One streamed `auto` call for a page: the shot as shape lines and use lines, then expanded."""
    system = sketch.system_prompt(PICTURE, list(palette)) + PAGE_RULES.format(
        pw=PICTURE[0], ph=PICTURE[1], x0=FRAME[0], x1=FRAME[2], y0=FRAME[1], y1=FRAME[3], gy=GROUND_Y,
        y1m=FRAME[3] - 8, cast=cast_list(cast))
    user = "Draw: " + page_prompt(i, n, page)
    lines: list[str] = []
    refused: list = []
    for attempt, budget in enumerate((max_tokens, max_tokens * 2)):
        raw = list(router.stream_lines([{"role": "system", "content": system}, {"role": "user", "content": user}],
                                       task_id=f"book-p{i + 1:02d}", max_tokens=budget, reasoning_effort=effort,
                                       label="book page" if attempt == 0 else "book page (retry)"))
        lines, refused = expand_page(raw, palette, cast)
        if len(lines) > len(STAGE) + 2:
            break
    if len(lines) <= len(STAGE) + 2:
        raise sketch.SketchRefused("the page came back with nothing to draw")
    sketch.parse_plan("\n".join(lines), palette, CANVAS)            # raises when it cannot be drawn
    return lines, refused[:4]


def page_spoiled(stats: dict) -> str:
    """Why a drawn page must not be kept ('' when it is fine): colour that ran out of its shape, or
    shapes left white, or lines that are not where they were drawn."""
    if (stats.get("spill_pixels") or 0) > 1500:
        return f"colour spilled over {stats['spill_pixels']} pixels"
    if (stats.get("unfilled_after") or 0) > 3:
        return f"{stats['unfilled_after']} pieces were left unfilled"
    if stats.get("line_match") is not None and stats["line_match"] < 0.85:
        return f"only {stats['line_match']:.0%} of the outline is where it was drawn"
    return ""


def cast_sheet(cast: dict, palette: dict):
    """The model sheet as one picture: every cast member as the model drew it."""
    from PIL import Image
    names = [nm for nm in CAST if nm in cast]
    sheet = Image.new("RGB", (len(names) * CAST_SIZE[0], CAST_SIZE[1]), (255, 255, 255))
    for k, nm in enumerate(names):
        plan = sketch.parse_plan("\n".join(cast[nm]["lines"]), palette, CAST_SIZE)
        label = sketch.rasterise(plan)
        img = sketch.simulate(plan, sketch.find_regions(plan, label), sketch.outer_rings(label),
                              sketch.visible_runs(plan, label)).convert("RGB")
        sheet.paste(img, (k * CAST_SIZE[0], 0))
    return sheet


BYLINE = "drawn and written by Mirx"


def words_strokes(words: str, i: int, bold: int):
    """The page's words as pencil strokes. The cover: the title large, a small byline under it. The other
    pages: the sentence, and the page number small in the lower right corner."""
    x0, y0, x1, y1 = WORDS_BOX
    if i == 0:
        strokes, info = handwriting.layout(words, (x0, y0, x1, y1 - 40), seed=1, max_cap=70.0, max_lines=1)
        more, _ = handwriting.layout(BYLINE, (x0 + 200, y1 - 34, x1 - 200, y1), seed=91, max_cap=20.0, max_lines=1)
    else:
        strokes, info = handwriting.layout(words, (x0, y0, x1 - 30, y1 - 6), seed=i + 1, max_cap=54.0)
        more, _ = handwriting.layout(str(i + 1), (x1 - 46, y1 - 30, x1, y1), seed=40 + i, max_cap=18.0, max_lines=1)
    return strokes + more, info


def pick_colour(colours: dict, wanted: list[str]) -> str:
    names = {sketch._norm(k): k for k in colours}
    for w in wanted:
        if sketch._norm(w) in names:
            return names[sketch._norm(w)]
    return min(colours, key=lambda k: sum(colours[k]))


def preview_page(lines: list[str], words: str, i: int, palette: dict, bold: int):
    plan = sketch.parse_plan("\n".join(lines), palette, CANVAS, words)
    label = sketch.rasterise(plan)
    regions = sketch.find_regions(plan, label)
    img = sketch.simulate(plan, regions, sketch.outer_rings(label), sketch.visible_runs(plan, label)).convert("RGB")
    strokes, info = words_strokes(words, i, bold)
    name = pick_colour(palette, ["Dark red", "Red"] if i == 0 else ["Black"])
    handwriting.preview(img, strokes, palette[name], bold)
    return img, info, len(plan.shapes)


def join_book(out: Path, files: list[Path]) -> dict:
    from PIL import Image
    made = {}
    ims = [Image.open(f).convert("RGB") for f in files if f.exists()]
    if not ims:
        return made
    ims[0].save(out / "book.pdf", save_all=True, append_images=ims[1:])
    ims[0].save(out / "book.gif", save_all=True, append_images=ims[1:], duration=1800, loop=0)
    cols = 5 if len(ims) > 4 else len(ims)
    rows = (len(ims) + cols - 1) // cols
    tw, th = 360, int(360 * CANVAS[1] / CANVAS[0])
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 6, rows * th + (rows + 1) * 6), (40, 40, 40))
    for k, im in enumerate(ims):
        sheet.paste(im.resize((tw, th)), (6 + (k % cols) * (tw + 6), 6 + (k // cols) * (th + 6)))
    sheet.save(out / "sheet.jpg", quality=88)
    made.update(pdf=str(out / "book.pdf"), gif=str(out / "book.gif"), sheet=str(out / "sheet.jpg"), pages=len(ims))
    return made


def ledger_totals(paths: list[Path]) -> dict:
    tokens, served, cost, calls = 0, {}, 0.0, 0
    for p in paths:
        if not p.exists():
            continue
        for r in read_ledger(p):
            if r.get("kind") != "plan":
                continue
            calls += 1
            tokens += (r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0)
            if r.get("served_model"):
                served[r["served_model"]] = served.get(r["served_model"], 0) + 1
            cost += r.get("cost_usd") or 0.0
    return {"model_calls": calls, "tokens": tokens, "served": served, "cost_usd": round(cost, 5)}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--title", default=TITLE)
    ap.add_argument("--theme", default=THEME)
    ap.add_argument("--pages", type=int, default=10)
    ap.add_argument("--name", default="book")
    ap.add_argument("--plan-only", action="store_true", help="story and page plans with previews; no Paint, no mouse")
    ap.add_argument("--from", dest="src", default="", help="a folder of an earlier run: draw its story and plans again")
    ap.add_argument("--only", default="", help="with --from: draw only these pages again, in that folder (e.g. 6,10)")
    ap.add_argument("--workers", type=int, default=5, help="page plans asked for at the same time")
    ap.add_argument("--no-overlay", action="store_true")
    ap.add_argument("--no-takeover", action="store_true")
    ap.add_argument("--effort", default="low")
    ap.add_argument("--bold", type=int, default=5, help="pencil passes per letter stroke (1 to 6); the cover gets one more")
    ap.add_argument("--keep", type=float, default=1.5, help="seconds a finished page stays on screen")
    ap.add_argument("--quick-close", action="store_true",
                    help="end the Paint this run opened at once, so its save question never comes on screen")
    ap.add_argument("--no-voice", action="store_true",
                    help="do not listen for a spoken \"stop\" while drawing (see src/mirx/voice_guard.py)")
    ap.add_argument("--point-ms", type=float, default=1.0)
    ap.add_argument("--frames", action="store_true", help="record every Paint window at 5 frames a second")
    args = ap.parse_args()
    if args.quick_close:
        os.environ["MIRX_PAINT_QUICK_CLOSE"] = "1"
    load_dotenv()
    n = max(1, min(12, args.pages))
    src = Path(args.src) if args.src else None
    only = sorted({int(v) for v in re.findall(r"\d+", args.only)}) if (args.only and src is not None) else []
    out = src if only else ROOT / "runs" / "book" / f"{args.name}-{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    from mirx.sketch_run import _load_palette
    palette = _load_palette() or dict(sketch.DEFAULT_PALETTE)
    # a book page carries the cast as well as its own shapes: more than a single drawing's 60
    sketch.SketchParser.__init__.__defaults__ = ((1000, 600), MAX_PAGE_SHAPES, 6)

    ov = None
    if not args.plan_only and not args.no_overlay:
        from mirx.overlay import Overlay
        ov = Overlay(enabled=True)
        if ov.alive:
            ov.ready.wait(4.0)
    state = (lambda *a: ov.state(*a)) if ov is not None else (lambda *a: None)
    guard = None
    if ov is not None and ov.alive and not args.no_voice:      # the microphone as a brake: "stop" ends the drawing
        try:
            from mirx.voice_guard import VoiceGuard
            guard = VoiceGuard(ov).start()
        except Exception:  # noqa: BLE001 - listening is an extra: it must never keep a drawing from starting
            guard = None

    # 1. the story
    if src is not None:
        story = json.loads((src / "story.json").read_text(encoding="utf-8"))[:n]
        story_s = 0.0
    else:
        state("Thinking", f"Writing the story: {args.title}", "thinking")
        story = plan_story(Router(Ledger(out / "ledger_story.jsonl", machine="laptop-book")), args.title, args.theme, n)
        story_s = round(time.time() - t0, 2)
    n = len(story)
    todo = [i for i in range(n) if not only or (i + 1) in only]
    if not only:
        (out / "story.json").write_text(json.dumps(story, indent=1), encoding="utf-8")
    print("STORY " + json.dumps({"pages": n, "story_s": story_s, "words": [p["words"] for p in story]}), flush=True)

    # 1b. the cast: every figure drawn once by the model, reused on every page
    cast: dict = {}
    cast_s = 0.0
    if src is not None:
        if (src / "cast.json").exists():
            cast = json.loads((src / "cast.json").read_text(encoding="utf-8"))
    else:
        state("Thinking", "Drawing the cast: the fire truck, Santa, the elf, the sleigh, a tree", "thinking")
        t_cast = time.time()
        (out / "cast").mkdir(parents=True, exist_ok=True)
        cast = design_cast(lambda nm: Router(Ledger(out / "cast" / f"ledger_{nm}.jsonl", machine="laptop-book")),
                           palette, effort=args.effort)
        cast_s = round(time.time() - t_cast, 2)
        (out / "cast.json").write_text(json.dumps(cast, indent=1), encoding="utf-8")
        try:
            cast_sheet(cast, palette).save(out / "cast.png")
        except Exception as exc:  # noqa: BLE001 - the sheet is only a picture for people
            print("CAST_SHEET_FAILED " + f"{type(exc).__name__}: {exc}"[:200], flush=True)
        if "truck" not in cast:
            raise RuntimeError("the fire truck could not be designed: no book without its hero")
    print("CAST " + json.dumps({"members": list(cast), "cast_s": cast_s,
                                "shapes": {k: len(v["lines"]) for k, v in cast.items()}}), flush=True)

    # 2. every page's picture plan, side by side
    routers = [Router(Ledger(out / f"page_{i + 1:02d}" / "ledger.jsonl", machine="laptop-book")) for i in range(n)]
    for i in range(n):
        (out / f"page_{i + 1:02d}").mkdir(parents=True, exist_ok=True)
    planned: dict[int, dict] = {}
    lock = threading.Lock()

    def plan_page(i: int) -> dict:
        t1 = time.time()
        row = {"page": i + 1, "ok": False}
        try:
            if src is not None:
                lines = (src / f"page_{i + 1:02d}" / "plan.txt").read_text(encoding="utf-8").splitlines()
                served, refused = "saved plan", []
            else:
                lines, refused = plan_page_lines(routers[i], i, n, story[i], palette, cast, effort=args.effort)
                served = ""
            row.update(ok=True, lines=lines, plan_s=round(time.time() - t1, 2), ready_at=round(time.time() - t0, 2),
                       served=served, refused=refused)
        except Exception as exc:  # noqa: BLE001 - one page must not stop the book
            row.update(error=f"{type(exc).__name__}: {exc}"[:300], plan_s=round(time.time() - t1, 2))
        with lock:
            planned[i] = row
        return row

    pool = ThreadPoolExecutor(max_workers=max(1, args.workers))
    futures = {i: pool.submit(plan_page, i) for i in todo}

    rows = []
    files = []
    if args.plan_only:
        for i, fut in futures.items():
            row = fut.result()
            d = out / f"page_{i + 1:02d}"
            if row["ok"]:
                (d / "plan.txt").write_text("\n".join(row["lines"]) + "\n", encoding="utf-8")
                try:
                    img, info, shapes = preview_page(row["lines"], story[i]["words"], i, palette, args.bold)
                    img.save(out / f"page_{i + 1:02d}.png")
                    files.append(out / f"page_{i + 1:02d}.png")
                    row.update(shapes=shapes, words=info)
                except Exception as exc:  # noqa: BLE001
                    row.update(ok=False, error=f"preview: {type(exc).__name__}: {exc}"[:300])
            row.pop("lines", None)
            rows.append(row)
            print("PAGE " + json.dumps(row, default=str), flush=True)
    else:
        from mirx.agents.guards import TakeoverWatch
        from mirx.agents.windows import WindowsAgent
        from mirx.sketch_run import draw_in_paint
        from mirx.sketch_win import close_paint
        takeover = None if args.no_takeover else TakeoverWatch().start()
        agent = WindowsAgent()
        last_hwnd = None
        try:
            last_page = list(futures)[-1] if futures else -1
            for i, fut in futures.items():
                if args.src:                           # no model call: say what is really happening
                    state("Working", f"Page {i + 1} of {n}: from the plan saved earlier", "working")
                else:
                    state("Thinking", f"Page {i + 1} of {n}: planning the picture", "thinking")
                row = fut.result()
                d = out / f"page_{i + 1:02d}"
                words = story[i]["words"]
                if not row["ok"]:
                    rows.append(row)
                    print("PAGE " + json.dumps(row, default=str), flush=True)
                    continue
                strokes, winfo = words_strokes(words, i, args.bold)

                def write_words(sk, say, strokes=strokes, words=words, i=i):
                    name = pick_colour(sk.driver.colours, ["Dark red", "Red"] if i == 0 else ["Black"])
                    say(f"Writing by hand: {words}", (WORDS_BOX[0] + 40, WORDS_BOX[1] + 30), "info")
                    return {"pencil_strokes": handwriting.draw(sk, strokes, name, args.bold + (1 if i == 0 else 0)),
                            "colour": name}

                t_page = time.time()
                res = {}
                for attempt in (1, 2):                 # a page that could not be finished is drawn once more
                    res = draw_in_paint(routers[i], agent, f"Page {i + 1} of {n}: {words}", d, overlay=ov, size=CANVAS,
                                        point_delay=args.point_ms / 1000.0, effort=args.effort,
                                        plan_text="\n".join(row["lines"]), task_id=f"book-p{i + 1:02d}",
                                        frames=args.frames, takeover=takeover, close_first=last_hwnd,
                                        after_draw=write_words)
                    last_hwnd = res.get("hwnd")
                    st = res.get("stats") or {}
                    stopped = bool(st.get("stopped")) or (ov is not None and ov.stop.is_set())
                    spoiled = page_spoiled(st)
                    if spoiled and res.get("ok"):
                        res["ok"], res["error"] = False, spoiled
                    if res.get("ok") or stopped:
                        break
                    row["first_try_error"] = res.get("error")
                    state("Working", f"Page {i + 1} of {n}: drawing it again", "working")
                row["tries"] = attempt
                row.pop("lines", None)
                row.update(ok=bool(res.get("ok")), page_s=round(time.time() - t_page, 2), draw_s=res.get("draw_s"),
                           words_s=res.get("after_s"), words=winfo, shapes=res.get("shapes"), stats=res.get("stats"),
                           done_at=round(time.time() - t0, 2), error=res.get("error"))
                final = d / "final.png"
                if final.exists():
                    shutil.copy2(final, out / f"page_{i + 1:02d}.png")
                    files.append(out / f"page_{i + 1:02d}.png")
                rows.append(row)
                print("PAGE " + json.dumps(row, default=str), flush=True)
                if i == last_page and row["ok"]:        # the last page stays up as finished, not as work going on
                    state("Done", f"Page {i + 1} of {n}: {words}", "done")
                else:
                    state("Working", f"Page {i + 1} of {n} done: {words}", "working")
                if ov is not None and ov.stop.is_set():
                    break
                if ov is not None:
                    if ov.stop.wait(max(0.0, args.keep)):       # the finished page stays; stop ends the wait
                        break
                else:
                    time.sleep(max(0.0, args.keep))
        finally:
            if takeover is not None:
                takeover.stop()
            close_paint(agent, last_hwnd)
    pool.shutdown(wait=False)

    if only:                                        # a repair: the book is every page now in the folder
        files = [out / f"page_{i + 1:02d}.png" for i in range(n)]
    made = join_book(out, files)
    made["pages_saved"] = made.pop("pages", 0)
    total = round(time.time() - t0, 2)
    led = ([out / "ledger_story.jsonl"] + [out / "cast" / f"ledger_{nm}.jsonl" for nm in CAST]
           + [out / f"page_{i + 1:02d}" / "ledger.jsonl" for i in range(n)])
    summary = {"title": args.title, "pages": n, "drawn": len(rows), "pages_ok": sum(1 for r in rows if r.get("ok")),
               "total_s": total,
               "story_s": story_s, "cast_s": cast_s, "cast": list(cast), "plan_only": bool(args.plan_only),
               "out": str(out), **made, **ledger_totals(led)}
    (out / ("book_repair.json" if only else "book.json")).write_text(
        json.dumps({"summary": summary, "story": story, "pages": rows}, indent=1, default=str), encoding="utf-8")
    print("SUMMARY " + json.dumps(summary, default=str), flush=True)
    stopped = ov is not None and ov.stop.is_set()
    if guard is not None:
        guard.close()
        print("VOICE " + json.dumps(guard.report(), default=str), flush=True)
    if ov is not None:
        ok = summary["pages_ok"] == len(rows)
        said = f"{summary['pages_ok']} of {len(rows)} pages in {total:.0f} s"
        if not ok and guard is not None and guard.stop_words:
            said = f"Stopped by voice. Heard: {guard.stop_words}"
        ov.hide()                                      # the last step's note: gone, so these words show
        ov.state("Done" if ok else "Stopped", said, "done" if ok else "error")
        time.sleep(3.0)
        ov.close()
    if summary["pages_ok"] == len(rows):
        return 0
    return 3 if stopped else 1                       # 3: the person stopped it (button, hotkey or the word)


if __name__ == "__main__":
    raise SystemExit(main())
