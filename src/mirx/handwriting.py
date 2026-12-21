"""Handwriting for Paint: words written stroke by stroke with the pencil, never typed.

A caption is laid out in a box (word wrap, as large as fits), every letter is a few pencil strokes
from a single-line alphabet, and each letter gets a little of what a hand does: a slant, a wobbling
baseline, a slightly different size, points that are not quite where they should be. The same text
with the same seed gives the same strokes, so a page can be previewed before the mouse moves.

The letter shapes are the simplex roman letters of the Hershey fonts (Dr. A. V. Hershey, U.S.
National Bureau of Standards, 1967; distributed by the Usenet Font Consortium), reduced to the
printable ASCII range. Which words are written, where, how large and in which colour is not decided
here: that comes from the caller (for the picture book, from the model's page plan).
"""

from __future__ import annotations

import math
import random

CAP = 100.0           # glyph units from the top of a capital letter to the baseline
TRACK = 0.86          # letter spacing, as a share of the font's own advance
SPACE = 0.55          # a space, as a share of the font's own advance

# char: (advance, strokes) with strokes as "x,y x,y|x,y ..." in glyph units; y grows downward,
# 0 is the top of a capital letter and 100 the baseline (descenders go to about 133).
_GLYPHS = {
    ' ': (76, ''),
    '!': (48, '24,0 24,67|24,90 19,95 24,100 29,95 24,90'),
    '"': (76, '19,0 19,33|57,0 57,33'),
    '#': (100, '52,-19 19,133|81,-19 48,133|19,43 86,43|14,71 81,71'),
    '$': (95, '38,-19 38,119|57,-19 57,119|81,14 71,5 57,0 38,0 24,5 14,14 14,24 19,33 24,38 33,43 62,52 71,57 76,62 81,71 81,86 71,95 57,100 38,100 24,95 14,86'),
    '%': (114, '100,0 14,100|38,0 48,10 48,19 43,29 33,33 24,33 14,24 14,14 19,5 29,0 38,0 48,5 62,10 76,10 90,5 100,0|81,67 71,71 67,81 67,90 76,100 86,100 95,95 100,86 100,76 90,67 81,67'),
    '&': (124, '110,43 110,38 105,33 100,33 95,38 90,48 81,71 71,86 62,95 52,100 33,100 24,95 19,90 14,81 14,71 19,62 24,57 57,38 62,33 67,24 67,14 62,5 52,0 43,5 38,14 38,24 43,38 52,52 76,86 86,95 95,100 105,100 110,95 110,90'),
    "'": (48, '24,10 19,5 24,0 29,5 29,14 24,24 19,29'),
    '(': (67, '52,-19 43,-10 33,5 24,24 19,48 19,67 24,90 33,110 43,124 52,133'),
    ')': (67, '14,-19 24,-10 33,5 43,24 48,48 48,67 43,90 33,110 24,124 14,133'),
    '*': (76, '38,29 38,86|14,43 62,71|62,43 14,71'),
    '+': (124, '62,14 62,100|19,57 105,57'),
    ',': (38, '24,81 19,86 14,81 19,76 24,81 24,90 14,100'),
    '-': (124, '19,57 105,57'),
    '.': (38, '19,76 14,81 19,86 24,81 19,76'),
    '/': (105, '95,-19 10,133'),
    '0': (95, '43,0 29,5 19,19 14,43 14,57 19,81 29,95 43,100 52,100 67,95 76,81 81,57 81,43 76,19 67,5 52,0 43,0'),
    '1': (95, '29,19 38,14 52,0 52,100'),
    '2': (95, '19,24 19,19 24,10 29,5 38,0 57,0 67,5 71,10 76,19 76,29 71,38 62,52 14,100 81,100'),
    '3': (95, '24,0 76,0 48,38 62,38 71,43 76,48 81,62 81,71 76,86 67,95 52,100 38,100 24,95 19,90 14,81'),
    '4': (95, '62,0 14,67 86,67|62,0 62,100'),
    '5': (95, '71,0 24,0 19,43 24,38 38,33 52,33 67,38 76,48 81,62 81,71 76,86 67,95 52,100 38,100 24,95 19,90 14,81'),
    '6': (95, '76,14 71,5 57,0 48,0 33,5 24,19 19,43 19,67 24,86 33,95 48,100 52,100 67,95 76,86 81,71 81,67 76,52 67,43 52,38 48,38 33,43 24,52 19,67'),
    '7': (95, '81,0 33,100|14,0 81,0'),
    '8': (95, '38,0 24,5 19,14 19,24 24,33 33,38 52,43 67,48 76,57 81,67 81,81 76,90 71,95 57,100 38,100 24,95 19,90 14,81 14,67 19,57 29,48 43,43 62,38 71,33 76,24 76,14 71,5 57,0 38,0'),
    '9': (95, '76,33 71,48 62,57 48,62 43,62 29,57 19,48 14,33 14,29 19,14 29,5 43,0 48,0 62,5 71,14 76,33 76,57 71,81 62,95 48,100 38,100 24,95 19,86'),
    ':': (38, '19,43 14,48 19,52 24,48 19,43|19,76 14,81 19,86 24,81 19,76'),
    ';': (38, '19,43 14,48 19,52 24,48 19,43|24,81 19,86 14,81 19,76 24,81 24,90 14,100'),
    '<': (114, '95,14 19,57 95,100'),
    '=': (124, '19,43 105,43|19,71 105,71'),
    '>': (114, '19,14 95,57 19,100'),
    '?': (86, '14,24 14,19 19,10 24,5 33,0 52,0 62,5 67,10 71,19 71,29 67,38 62,43 43,52 43,67|43,90 38,95 43,100 48,95 43,90'),
    '@': (129, '86,38 81,29 71,24 57,24 48,29 43,33 38,48 38,62 43,71 52,76 67,76 76,71 81,62|57,24 48,33 43,48 43,62 48,71 52,76|86,24 81,62 81,71 90,76 100,76 110,67 114,52 114,43 110,29 105,19 95,10 86,5 71,0 57,0 43,5 33,10 24,19 19,29 14,43 14,57 19,71 24,81 33,90 43,95 57,100 71,100 86,95 95,90 100,86|90,24 86,62 86,71 90,76'),
    'A': (86, '43,0 5,100|43,0 81,100|19,67 67,67'),
    'B': (100, '19,0 19,100|19,0 62,0 76,5 81,10 86,19 86,29 81,38 76,43 62,48|19,48 62,48 76,52 81,57 86,67 86,81 81,90 76,95 62,100 19,100'),
    'C': (100, '86,24 81,14 71,5 62,0 43,0 33,5 24,14 19,24 14,38 14,62 19,76 24,86 33,95 43,100 62,100 71,95 81,86 86,76'),
    'D': (100, '19,0 19,100|19,0 52,0 67,5 76,14 81,24 86,38 86,62 81,76 76,86 67,95 52,100 19,100'),
    'E': (90, '19,0 19,100|19,0 81,0|19,48 57,48|19,100 81,100'),
    'F': (86, '19,0 19,100|19,0 81,0|19,48 57,48'),
    'G': (100, '86,24 81,14 71,5 62,0 43,0 33,5 24,14 19,24 14,38 14,62 19,76 24,86 33,95 43,100 62,100 71,95 81,86 86,76 86,62|62,62 86,62'),
    'H': (105, '19,0 19,100|86,0 86,100|19,48 86,48'),
    'I': (38, '19,0 19,100'),
    'J': (76, '57,0 57,76 52,90 48,95 38,100 29,100 19,95 14,90 10,76 10,67'),
    'K': (100, '19,0 19,100|86,0 19,67|43,43 86,100'),
    'L': (81, '19,0 19,100 76,100'),
    'M': (114, '19,0 19,100|19,0 57,100|95,0 57,100|95,0 95,100'),
    'N': (105, '19,0 19,100|19,0 86,100|86,0 86,100'),
    'O': (105, '43,0 33,5 24,14 19,24 14,38 14,62 19,76 24,86 33,95 43,100 62,100 71,95 81,86 86,76 90,62 90,38 86,24 81,14 71,5 62,0 43,0'),
    'P': (100, '19,0 19,100|19,0 62,0 76,5 81,10 86,19 86,33 81,43 76,48 62,52 19,52'),
    'Q': (105, '43,0 33,5 24,14 19,24 14,38 14,62 19,76 24,86 33,95 43,100 62,100 71,95 81,86 86,76 90,62 90,38 86,24 81,14 71,5 62,0 43,0|57,81 86,110'),
    'R': (100, '19,0 19,100|19,0 62,0 76,5 81,10 86,19 86,29 81,38 76,43 62,48 19,48|52,48 86,100'),
    'S': (95, '81,14 71,5 57,0 38,0 24,5 14,14 14,24 19,33 24,38 33,43 62,52 71,57 76,62 81,71 81,86 71,95 57,100 38,100 24,95 14,86'),
    'T': (76, '38,0 38,100|5,0 71,0'),
    'U': (105, '19,0 19,71 24,86 33,95 48,100 57,100 71,95 81,86 86,71 86,0'),
    'V': (86, '5,0 43,100|81,0 43,100'),
    'W': (114, '10,0 33,100|57,0 33,100|57,0 81,100|105,0 81,100'),
    'X': (95, '14,0 81,100|81,0 14,100'),
    'Y': (86, '5,0 43,48 43,100|81,0 43,48'),
    'Z': (95, '81,0 14,100|14,0 81,0|14,100 81,100'),
    '[': (67, '19,-19 19,133|24,-19 24,133|19,-19 52,-19|19,133 52,133'),
    '\\': (67, '0,0 67,114'),
    ']': (67, '43,-19 43,133|48,-19 48,133|14,-19 48,-19|14,133 48,133'),
    '^': (76, '38,-10 0,57|38,-10 76,57'),
    '_': (86, '0,133 86,133'),
    '`': (38, '24,24 14,33 14,43 19,48 24,43 19,38 14,43'),
    'a': (90, '71,33 71,100|71,48 62,38 52,33 38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86'),
    'b': (90, '19,0 19,100|19,48 29,38 38,33 52,33 62,38 71,48 76,62 76,71 71,86 62,95 52,100 38,100 29,95 19,86'),
    'c': (86, '71,48 62,38 52,33 38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86'),
    'd': (90, '71,0 71,100|71,48 62,38 52,33 38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86'),
    'e': (86, '14,62 71,62 71,52 67,43 62,38 52,33 38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86'),
    'f': (57, '48,0 38,0 29,5 24,19 24,100|10,33 43,33'),
    'g': (90, '71,33 71,110 67,124 62,129 52,133 38,133 29,129|71,48 62,38 52,33 38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86'),
    'h': (90, '19,0 19,100|19,52 33,38 43,33 57,33 67,38 71,52 71,100'),
    'i': (38, '14,0 19,5 24,0 19,-5 14,0|19,33 19,100'),
    'j': (48, '24,0 29,5 33,0 29,-5 24,0|29,33 29,114 24,129 14,133 5,133'),
    'k': (81, '19,0 19,100|67,33 19,81|38,62 71,100'),
    'l': (38, '19,0 19,100'),
    'm': (143, '19,33 19,100|19,52 33,38 43,33 57,33 67,38 71,52 71,100|71,52 86,38 95,33 110,33 119,38 124,52 124,100'),
    'n': (90, '19,33 19,100|19,52 33,38 43,33 57,33 67,38 71,52 71,100'),
    'o': (90, '38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86 76,71 76,62 71,48 62,38 52,33 38,33'),
    'p': (90, '19,33 19,133|19,48 29,38 38,33 52,33 62,38 71,48 76,62 76,71 71,86 62,95 52,100 38,100 29,95 19,86'),
    'q': (90, '71,33 71,133|71,48 62,38 52,33 38,33 29,38 19,48 14,62 14,71 19,86 29,95 38,100 52,100 62,95 71,86'),
    'r': (62, '19,33 19,100|19,62 24,48 33,38 43,33 57,33'),
    's': (81, '67,48 62,38 48,33 33,33 19,38 14,48 19,57 29,62 52,67 62,71 67,81 67,86 62,95 48,100 33,100 19,95 14,86'),
    't': (57, '24,0 24,81 29,95 38,100 48,100|10,33 43,33'),
    'u': (90, '19,33 19,81 24,95 33,100 48,100 57,95 71,81|71,33 71,100'),
    'v': (76, '10,33 38,100|67,33 38,100'),
    'w': (105, '14,33 33,100|52,33 33,100|52,33 71,100|90,33 71,100'),
    'x': (81, '14,33 67,100|67,33 14,100'),
    'y': (76, '10,33 38,100|67,33 38,100 29,119 19,129 10,133 5,133'),
    'z': (81, '67,33 14,100|14,33 67,33|14,100 67,100'),
    '{': (67, '43,-19 33,-14 29,-10 24,0 24,10 29,19 33,24 38,33 38,43 29,52|33,-14 29,-5 29,5 33,14 38,19 43,29 43,38 38,48 19,57 38,67 43,76 43,86 38,95 33,100 29,110 29,119 33,129|29,62 38,71 38,81 33,90 29,95 24,105 24,114 29,124 33,129 43,133'),
    '|': (38, '19,-19 19,133'),
    '}': (67, '24,-19 33,-14 38,-10 43,0 43,10 38,19 33,24 29,33 29,43 38,52|33,-14 38,-5 38,5 33,14 29,19 24,29 24,38 29,48 48,57 29,67 24,76 24,86 29,95 33,100 38,110 38,119 33,129|38,62 29,71 29,81 33,90 38,95 43,105 43,114 38,124 33,129 24,133'),
    '~': (114, '14,71 14,62 19,48 29,43 38,43 48,48 67,62 76,67 86,67 95,62 100,52|14,62 19,52 29,48 38,48 48,52 67,67 76,71 86,71 95,67 100,52 100,43'),
}


def _decode(enc: str) -> list[list[tuple[int, int]]]:
    if not enc:
        return []
    return [[tuple(int(v) for v in p.split(",")) for p in st.split()] for st in enc.split("|")]


GLYPHS = {ch: (adv, _decode(enc)) for ch, (adv, enc) in _GLYPHS.items()}

_REPLACE = {"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-", "\u2014": ", ",
            "\u2026": "...", "\u00a0": " "}


def clean(text: str) -> str:
    """The text reduced to what the alphabet has (printable ASCII); other marks are dropped."""
    out = []
    for ch in str(text or ""):
        ch = _REPLACE.get(ch, ch)
        out.append("".join(c for c in ch if c in GLYPHS))
    return " ".join("".join(out).split())


def advance(ch: str) -> float:
    adv = GLYPHS.get(ch, GLYPHS["?"])[0]
    return adv * (SPACE if ch == " " else TRACK)


def text_width(text: str, cap: float) -> float:
    return sum(advance(c) for c in text) * cap / CAP


def wrap(text: str, width: float, cap: float, max_lines: int) -> list[str] | None:
    """Greedy word wrap at this letter height; None when it does not fit in max_lines."""
    words = clean(text).split(" ")
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = w if not cur else cur + " " + w
        if text_width(trial, cap) <= width:
            cur = trial
            continue
        if not cur or text_width(w, cap) > width:
            return None
        lines.append(cur)
        cur = w
    if cur:
        lines.append(cur)
    return lines if len(lines) <= max_lines else None


def fit(text: str, box: tuple[float, float, float, float], max_cap: float = 58.0, min_cap: float = 20.0,
        max_lines: int = 2) -> tuple[list[str], float]:
    """(lines, cap height) for the largest letters that fit the box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    width, height = x1 - x0, y1 - y0
    cap = float(max_cap)
    while cap >= min_cap:
        for n in range(1, max_lines + 1):
            lines = wrap(text, width, cap, n)
            if lines is not None and len(lines) * cap * 1.55 - cap * 0.2 <= height:
                return lines, cap
        cap -= 2.0
    lines = wrap(text, width, min_cap, 99) or [clean(text)]
    return lines[:max_lines], float(min_cap)


def layout(text: str, box: tuple[float, float, float, float], seed: int = 0, max_cap: float = 58.0,
           max_lines: int = 2, wobble: float = 1.0) -> tuple[list[list[tuple[float, float]]], dict]:
    """Pencil strokes (canvas pixels) for the text, centred in the box, with a hand's unevenness.

    Returns (strokes, info); info has lines, cap, letters and the bounding box of the writing."""
    x0, y0, x1, y1 = box
    lines, cap = fit(text, box, max_cap=max_cap, max_lines=max_lines)
    rng = random.Random(int(seed) * 7919 + len(clean(text)))
    k = cap / CAP
    line_h = cap * 1.55
    block = len(lines) * line_h - cap * 0.55
    top = y0 + max(0.0, ((y1 - y0) - block) / 2.0)
    slant = 0.10 + rng.uniform(-0.03, 0.03) * wobble           # the whole hand leans a little
    strokes: list[list[tuple[float, float]]] = []
    letters = 0
    for li, line in enumerate(lines):
        base = top + cap + li * line_h + rng.uniform(-1.5, 1.5) * wobble
        x = x0 + ((x1 - x0) - text_width(line, cap)) / 2.0
        drift = rng.uniform(-0.012, 0.012) * wobble            # the line climbs or sinks a little
        xs = x
        for ch in line:
            adv, glyph = GLYPHS.get(ch, GLYPHS["?"])
            if ch != " ":
                letters += 1
                s = k * (1.0 + rng.uniform(-0.045, 0.045) * wobble)
                dy = rng.uniform(-0.035, 0.035) * cap * wobble + (x - xs) * drift
                lean = slant + rng.uniform(-0.035, 0.035) * wobble
                for st in glyph:
                    pts = []
                    for gx, gy in st:
                        jx = rng.uniform(-0.011, 0.011) * cap * wobble
                        jy = rng.uniform(-0.011, 0.011) * cap * wobble
                        px = x + gx * s + (CAP - gy) * s * lean + jx
                        py = base + dy - (CAP - gy) * s + jy
                        pts.append((px, py))
                    if len(pts) == 1:                              # a dot: a short tick the pencil can make
                        pts.append((pts[0][0] + 1.5, pts[0][1] + 1.0))
                    strokes.append(pts)
            x += advance(ch) * k
    lo_x = max(x0, min((p[0] for st in strokes for p in st), default=x0))
    hi_x = min(x1, max((p[0] for st in strokes for p in st), default=x1))
    lo_y = min((p[1] for st in strokes for p in st), default=y0)
    hi_y = max((p[1] for st in strokes for p in st), default=y1)
    # nothing may leave the box: a stroke outside the canvas is refused by the driver
    strokes = [[(min(x1, max(x0, px)), min(y1, max(y0, py))) for px, py in st] for st in strokes]
    return strokes, {"lines": lines, "cap": cap, "letters": letters, "strokes": len(strokes),
                     "bbox": [round(lo_x), round(lo_y), round(hi_x), round(hi_y)]}


_BOLD = [(0, 0), (1, 0), (0, 1), (1, 1), (2, 1), (1, 2)]      # 5 and 6 make a rounder, heavier line


def passes(strokes, bold: int = 3):
    """The strokes again with one-pixel offsets: Paint's pencil is one pixel wide."""
    for dx, dy in _BOLD[:max(1, min(len(_BOLD), int(bold)))]:
        for st in strokes:
            yield [(int(round(px)) + dx, int(round(py)) + dy) for px, py in st]


def draw(sketcher, strokes, colour: str = "Black", bold: int = 3) -> int:
    """Write with the pencil through a `sketch.Sketcher` (so a taken mouse pauses and stop stops).
    Returns the number of pencil strokes made."""
    sketcher._tool("pencil")
    sketcher._colour(colour)
    n = 0
    for pts in passes(strokes, bold):
        dedup = [pts[0]] + [p for a, p in zip(pts, pts[1:]) if p != a]
        if len(dedup) < 2:
            dedup = [dedup[0], (dedup[0][0] + 1, dedup[0][1])]
        sketcher._stroke(dedup)
        n += 1
    return n


def preview(img, strokes, rgb=(0, 0, 0), bold: int = 3):
    """Draw the same strokes on a PIL image (what the page should look like)."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    for pts in passes(strokes, bold):
        d.line(pts, fill=tuple(rgb), width=1)
    return img
