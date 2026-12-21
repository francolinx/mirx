"""Handwriting: words become pencil strokes inside their box, the same every time for one seed."""
from mirx import handwriting as H
from mirx import sketch


def test_alphabet_covers_printable_ascii():
    assert all(chr(c) in H.GLYPHS for c in range(32, 127))
    assert H.GLYPHS["A"][1] and not H.GLYPHS[" "][1]


def test_clean_keeps_only_what_can_be_written():
    assert H.clean("  Help\u2019s  on the way\u2014now\u2026 ") == "Help's on the way, now..."
    assert H.clean("caf\u00e9 \u2603") == "caf"


def test_layout_stays_in_the_box_and_is_repeatable():
    box = (36, 446, 964, 588)
    a, info = H.layout("The big red fire truck raced through the snow!", box, seed=3)
    b, _ = H.layout("The big red fire truck raced through the snow!", box, seed=3)
    c, _ = H.layout("The big red fire truck raced through the snow!", box, seed=4)
    assert a == b and a != c
    assert 1 <= len(info["lines"]) <= 2 and info["letters"] == 38
    for st in a:
        assert len(st) >= 2
        for x, y in st:
            assert box[0] <= x <= box[2] and box[1] <= y <= box[3]


def test_short_text_is_written_larger_than_long_text():
    box = (36, 446, 964, 588)
    _, short = H.layout("Help Is on the Way", box, seed=1, max_cap=62)
    _, long_ = H.layout("The big red fire truck raced through the snow to save Christmas for everyone", box, seed=1)
    assert short["cap"] > long_["cap"] and len(short["lines"]) == 1 and len(long_["lines"]) == 2


def test_draw_writes_with_the_pencil_through_the_sketcher():
    paint = sketch.FakePaint((1000, 600), dict(sketch.DEFAULT_PALETTE))
    sk = sketch.Sketcher(paint)
    strokes, info = H.layout("Help is on the way!", (36, 446, 964, 588), seed=2)
    n = H.draw(sk, strokes, "Dark red", bold=2)
    assert n == 2 * info["strokes"]
    img = paint.capture()
    band = img.crop((36, 446, 964, 588))
    top = img.crop((0, 0, 1000, 440))
    dark = lambda im: sum(1 for p in im.getdata() if p != (255, 255, 255))      # noqa: E731
    assert dark(band) > 800 and dark(top) == 0
    assert (136, 0, 21) in set(band.getdata())                                  # written in the colour asked for
