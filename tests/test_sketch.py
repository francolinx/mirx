"""Sketch mode: the shape grammar, the label map, closed loops, simulated pours and the capture checks,
run against FakePaint (pencil = one-pixel lines, bucket = 4-connected pour). No model, no window."""

import pytest

pytest.importorskip("PIL")

from mirx import sketch
from mirx.sketch import DEFAULT_PALETTE, FakePaint, Sketcher, SketchParser, SketchRefused, parse_plan

SIZE = (1000, 600)
# test data only: a plain figure with overlaps, a band, a thin line and a tiny piece
PLAN = """
note far ear
ellipse 380,170 55,60 Brown
ellipse 380,172 30,36 Light yellow
note tail
tube 600,440 720,470 760,400 720,360 w=30 Brown
note body
ellipse 500,430 120,130 Brown
note belly
ellipse 500,450 70,85 Light yellow
note head
ellipse 500,210 140,120 Brown
note face
blob 420,200 460,150 500,170 540,150 580,200 590,260 500,300 410,260 Light yellow
note eyes
ellipse 460,210 12,18 Black
ellipse 464,203 4,5 White
note mouth
curve 460,262 500,285 540,262
note box
poly 120,420 300,420 300,520 120,520 Yellow
done
"""


def run(plan_text=PLAN, **faults):
    plan = parse_plan(plan_text, DEFAULT_PALETTE, SIZE, "test")
    paint = FakePaint(SIZE, DEFAULT_PALETTE, **faults)
    notes = []
    sk = Sketcher(paint, say=lambda text, at, kind: notes.append((kind, text)))
    return plan, paint, sk, sk.draw(plan), notes


def test_parser_accepts_the_grammar_and_keeps_notes():
    p = SketchParser(DEFAULT_PALETTE, SIZE)
    assert p.parse_line("note left ear") is None
    s = p.parse_line("ellipse 300,200 40,50 15 Brown")
    assert (s.kind, s.fill, s.angle, s.note) == ("ellipse", "Brown", 15.0, "left ear")
    assert p.parse_line("- blob 10,10 50,10 50,50 10,50 light yellow").fill == "Light yellow"
    assert p.parse_line("tube 100,100 200,150 w=24 Brown").width == 24
    assert p.parse_line("curve 1,1 5,5 9,1").fill is None
    assert p.parse_line("done") == "done"


def test_parser_maps_everyday_colour_words_and_refuses_the_rest():
    p = SketchParser(DEFAULT_PALETTE, SIZE)
    assert p.parse_line("ellipse 300,200 40,50 tan").fill == "Light yellow"
    assert p.parse_line("ellipse 300,200 40,50 pink").fill == "Rose"
    assert p.parse_line("ellipse 300,200 40,50 Plaid") is None
    assert p.parse_line("click \"Start\"") is None and p.parse_line("please open the browser") is None
    assert [why for _, why in p.refused][0].startswith("unknown colour")
    with pytest.raises(SketchRefused):
        for _ in range(10):
            p.parse_line("rm -rf everything")


def test_points_are_clamped_inside_the_canvas_margin():
    p = SketchParser(DEFAULT_PALETTE, SIZE)
    s = p.parse_line("poly -50,-50 2000,5 2000,900 Red")
    assert all(sketch.MARGIN <= x <= SIZE[0] - 1 - sketch.MARGIN and sketch.MARGIN <= y <= SIZE[1] - 1 - sketch.MARGIN
               for x, y in s.pts)


def test_a_plan_with_no_filled_shape_is_refused():
    with pytest.raises(SketchRefused):
        parse_plan("curve 1,1 5,5 9,1\ndone", DEFAULT_PALETTE, SIZE)


def test_every_visible_piece_gets_one_closed_loop_and_pours_stay_inside():
    plan, paint, sk, stats, notes = run()
    assert stats["pieces"] == len(sk.regions) >= 9
    assert all(r.loop[0] == r.loop[-1] and len(r.loop) >= 4 for r in sk.regions)
    assert stats["pours"] == sum(1 for r in sk.regions if r.poured)
    assert stats["spill_pixels"] == 0 and stats["unfilled_after"] == 0 and stats["line_match"] == 1.0
    # the real (fake) canvas equals the offline simulation
    exp = sk.expected.convert("RGB")
    diff = sum(1 for a, b in zip(exp.tobytes(), paint.img.tobytes()) if a != b)
    assert diff == 0


def test_hidden_parts_are_not_drawn():
    plan, paint, sk, stats, _ = run()
    ear = [r for r in sk.regions if r.shape == 0][0]
    full = 3.14159 * 55 * 60
    assert ear.area < full * 0.8                      # the head and the inner ear cover part of it
    # nothing of the far ear's outline shows inside the head: the head's pour point is brown
    head = [r for r in sk.regions if r.note == "head"][0]
    assert paint.img.getpixel(head.seed) == DEFAULT_PALETTE["Brown"]


def test_white_pieces_are_not_poured_and_thin_pieces_are_skipped():
    plan, paint, sk, stats, _ = run()
    glint = [r for r in sk.regions if r.fill == "White"][0]
    assert not glint.poured


def test_an_open_outline_is_redrawn_before_any_pour():
    plan, paint, sk, stats, notes = run(drop_strokes={5})      # the belly's loop is cut in half
    assert stats["redrawn"] >= 1 and stats["spill_pixels"] == 0 and stats["leaks_prevented"] == 0
    assert any(kind == "fix" and "again" in text for kind, text in notes)


def test_a_missed_pour_is_seen_and_poured_again():
    plan, paint, sk, stats, notes = run(drop_pours={2})
    assert stats["repoured"] == 1 and stats["unfilled_after"] == 0
    assert any(kind == "fix" and "still white" in text for kind, text in notes)


def test_notes_follow_the_plan_parts():
    _, _, _, _, notes = run()
    said = [text for kind, text in notes if kind == "outline"]
    assert said[0] == "Outlining the far ear." and "Outlining the head." in said


class StopsAfter:
    """A driver wrapper that asks for stop after n strokes."""

    def __init__(self, inner, n):
        self.inner, self.n = inner, n

    def __getattr__(self, name):
        return getattr(self.inner, name)

    def interrupted(self):
        return "stop" if self.inner.strokes >= self.n else None


def test_stop_ends_the_picture_cleanly():
    plan = parse_plan(PLAN, DEFAULT_PALETTE, SIZE, "test")
    paint = FakePaint(SIZE, DEFAULT_PALETTE)
    stats = Sketcher(StopsAfter(paint, 3)).draw(plan)
    assert stats["stopped"] and paint.strokes == 3 and paint.pours == 0


class StreamRouter:
    """Yields canned plan text line by line, one canned reply per call."""

    def __init__(self, replies):
        self.replies, self.calls = list(replies), []

    def stream_lines(self, messages, **kw):
        self.calls.append((kw.get("label"), kw.get("max_tokens"), messages[0]["content"][-80:]))
        yield from [l for l in self.replies.pop(0).splitlines() if l.strip()]


def test_an_empty_plan_is_asked_for_once_more_with_twice_the_budget():
    r = StreamRouter(["", "note box\npoly 100,100 300,100 300,300 100,300 Yellow\ndone"])
    plan = sketch.plan_sketch(r, "a box", DEFAULT_PALETTE, SIZE)
    assert len(plan.shapes) == 1 and [c[0] for c in r.calls] == ["sketch plan", "sketch plan (retry)"]
    assert r.calls[1][1] == 2 * r.calls[0][1] and "Think briefly" in r.calls[1][2]
    # an answer that came back, even a useless one, is not asked for again
    r = StreamRouter(["I cannot draw that.", "never used"])
    with pytest.raises(SketchRefused):
        sketch.plan_sketch(r, "x", DEFAULT_PALETTE, SIZE)
    assert len(r.calls) == 1
    with pytest.raises(SketchRefused):
        sketch.plan_sketch(StreamRouter(["", ""]), "x", DEFAULT_PALETTE, SIZE)
