"""The picture book: the story lines are parsed, pages are previewed with the picture above the words."""
import importlib.util
import sys
from pathlib import Path

from mirx import sketch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("paint_book", ROOT / "scripts" / "paint_book.py")
book = importlib.util.module_from_spec(spec)
sys.modules["paint_book"] = book
spec.loader.exec_module(book)


class FakeRouter:
    def __init__(self, answers):
        self.answers, self.calls = list(answers), 0

    def stream_lines(self, messages, **kw):
        self.calls += 1
        yield from self.answers.pop(0)


GOOD = [f"{i}. Page {i} says help is near | The big red fire truck drives past a green tree on white snow."
        for i in range(1, 11)]


def test_story_lines_are_parsed_and_the_cover_gets_the_title():
    r = FakeRouter([GOOD])
    pages = book.plan_story(r, "Help Is on the Way", "a fire truck saves Christmas", 10)
    assert len(pages) == 10 and r.calls == 1
    assert pages[0]["words"] == "Help Is on the Way"
    assert pages[3]["words"] == "Page 4 says help is near" and "fire truck" in pages[3]["picture"]


def test_story_is_asked_for_once_more_when_lines_are_missing():
    r = FakeRouter([["Here is your book!", GOOD[0], "2) no bar in this line"], GOOD])
    assert len(book.plan_story(r, "T", "t", 10)) == 10 and r.calls == 2


def test_story_that_never_arrives_is_an_error():
    r = FakeRouter([["nothing"], ["still nothing"]])
    try:
        book.plan_story(r, "T", "t", 10)
    except RuntimeError as exc:
        assert "usable pages" in str(exc)
    else:
        raise AssertionError("expected an error")


def test_words_are_cleaned_and_cut_to_a_page():
    assert book.clean_words(' "Honk\u2014honk!" ') == "Honk, honk!"
    assert len(book.clean_words("one two three four five six seven eight nine ten eleven twelve thirteen").split()) == 12


def test_preview_page_has_the_picture_above_and_the_words_below():
    lines = ["note sky", "poly 20,20 980,20 980,300 20,300 Light turquoise",
             "note truck", "poly 300,220 700,220 700,340 300,340 Red",
             "ellipse 380,350 40,40 Black", "ellipse 620,350 40,40 Black"]
    img, info, shapes = book.preview_page(lines, "Help is on the way!", 1, dict(sketch.DEFAULT_PALETTE), 3)
    assert img.size == book.CANVAS and shapes == 4 and info["letters"] == 15
    red = sum(1 for p in img.crop((300, 220, 700, 340)).getdata() if p == (237, 28, 36))
    assert red > 30000
    band = img.crop((36, 446, 964, 588))
    assert sum(1 for p in band.getdata() if p == (0, 0, 0)) > 800          # the words
    assert all(p == (255, 255, 255) for p in img.crop((0, 436, 1000, 444)).getdata())   # a clear gap between them


def test_page_prompt_names_the_page_the_words_and_the_cast_truck():
    a = book.page_prompt(0, 10, {"words": "Help Is on the Way", "picture": "The truck huge and close, facing right."})
    b = book.page_prompt(4, 10, {"words": "It races on.", "picture": "The truck small and far, driving left."})
    assert a.startswith("The cover") and b.startswith("Page 5 of 10")
    assert "use truck" in a and "It races on." in b and "driving left" in b and "No letters" in b


PAL = dict(sketch.DEFAULT_PALETTE)
TRUCK_LINES = ["poly 100,150 300,150 300,220 100,220 Red", "poly 300,170 360,170 360,220 300,220 Red",
               "ellipse 150,230 25,25 Black", "ellipse 320,230 25,25 Black"]


def test_a_cast_member_knows_its_box_and_is_placed_scaled_and_flipped():
    truck = book.make_cast_member(TRUCK_LINES, PAL)
    assert truck["box"] == [100.0, 150.0, 360.0, 255.0] and len(truck["lines"]) == 4
    placed = book.use_lines(truck, PAL, 500, 380, 210)                  # twice as tall as drawn (105 px)
    plan = sketch.parse_plan("\n".join(placed), PAL, book.CANVAS)
    xs = [x for sh in plan.shapes if sh.kind == "poly" for x, _ in sh.pts]
    assert min(xs) == 240 and max(xs) == 760                            # 260 wide became 520, centred on x 500
    cab = [sh for sh in plan.shapes if sh.kind == "poly"][1]
    assert min(x for x, _ in cab.pts) > 500                             # the cab is at the right end: it faces right
    wheels = [sh for sh in plan.shapes if sh.kind == "ellipse"]
    assert all(abs(sh.pts[0][1] + sh.ry - 380) <= 1 for sh in wheels) and wheels[0].rx == 50
    flipped = sketch.parse_plan("\n".join(book.use_lines(truck, PAL, 500, 380, 210, flip=True)), PAL, book.CANVAS)
    cab = [sh for sh in flipped.shapes if sh.kind == "poly"][1]
    assert max(x for x, _ in cab.pts) < 500                             # mirrored: now it faces left


def test_a_tilted_cast_member_lifts_its_front_end():
    truck = book.make_cast_member(TRUCK_LINES, PAL)
    flat = sketch.parse_plan("\n".join(book.use_lines(truck, PAL, 500, 380, 105)), PAL, book.CANVAS)
    up = sketch.parse_plan("\n".join(book.use_lines(truck, PAL, 500, 380, 105, tilt=10)), PAL, book.CANVAS)
    assert up.shapes[3].pts[0][1] < flat.shapes[3].pts[0][1] - 10       # the front wheel is higher
    assert up.shapes[2].pts[0][1] > flat.shapes[2].pts[0][1] + 5        # the back wheel is lower


def test_a_page_gets_the_stage_the_cast_and_stays_inside_the_frame():
    cast = {"truck": book.make_cast_member(TRUCK_LINES, PAL)}
    raw = ["note the moon", "ellipse 850,90 40,40 Yellow", "use truck 480,385 h=200 tilt=8",
           "use reindeer 100,300 h=90", "note snow spray", "blob 300,380 340,350 380,380 340,470 White",
           "ellipse 30,400 90,90 White", "done", "ellipse 1,1 5,5 Red"]
    lines, refused = book.expand_page(raw, PAL, cast)
    assert lines[:4] == book.STAGE and "note the fire truck" in lines
    assert any("no cast member 'reindeer'" in why for _t, why in refused)
    plan = sketch.parse_plan("\n".join(lines), PAL, book.CANVAS)
    assert len(plan.shapes) == 2 + 1 + 4 + 2                            # stage, moon, truck, spray and one more
    x0, y0, x1, y1 = book.FRAME
    for sh in plan.shapes:
        bx0, by0, bx1, by1 = book.shape_box(sh)
        assert bx0 >= x0 - 1 and bx1 <= x1 + 1 and by0 >= y0 - 1 and by1 <= y1 + 1, (sh.kind, sh.pts)


def test_the_cover_has_a_byline_and_the_pages_a_number():
    cover, info = book.words_strokes("Help Is on the Way", 0, 6)
    title_only, _ = book.handwriting.layout("Help Is on the Way", (36, 446, 964, 548), seed=1, max_cap=70.0, max_lines=1)
    assert info["letters"] == 14 and len(cover) > len(title_only)       # the byline was added under the title
    assert max(p[1] for st in cover for p in st) > 556                  # and it sits at the bottom of the band
    page, info = book.words_strokes("Help is on the way!", 3, 6)
    assert info["letters"] == 15
    assert any(all(px > 900 and py > 556 for px, py in st) for st in page)   # the page number, lower right


def test_join_book_writes_pdf_gif_and_sheet(tmp_path):
    from PIL import Image
    files = []
    for i in range(3):
        f = tmp_path / f"page_{i + 1:02d}.png"
        Image.new("RGB", book.CANVAS, (255, 255 - 40 * i, 255)).save(f)
        files.append(f)
    made = book.join_book(tmp_path, files)
    assert made["pages"] == 3                      # join_book itself still reports pages
    assert (tmp_path / "book.pdf").stat().st_size > 1000 and (tmp_path / "book.gif").exists() and (tmp_path / "sheet.jpg").exists()


def test_a_figure_pushed_past_the_frame_is_moved_back_whole_not_squashed():
    truck = book.make_cast_member(TRUCK_LINES, PAL)
    placed = book.use_lines(truck, PAL, 940, 390, 210, flip=True)       # would hang 230 px over the right edge
    plan = sketch.parse_plan("\n".join(placed), PAL, book.CANVAS)
    body = [sh for sh in plan.shapes if sh.kind == "poly"][0]
    xs = [x for x, _ in body.pts]
    assert max(xs) <= book.FRAME[2] - 6 and (max(xs) - min(xs)) >= 390   # the body kept its 400 px width (2 x 200)
    huge = sketch.parse_plan("\n".join(book.use_lines(truck, PAL, 500, 400, 600)), PAL, book.CANVAS)
    for sh in huge.shapes:                                               # larger than the frame: made smaller, still whole
        bx0, by0, bx1, by1 = book.shape_box(sh)
        assert bx0 >= book.FRAME[0] and bx1 <= book.FRAME[2] and by0 >= book.FRAME[1] and by1 <= book.FRAME[3]


def test_pieces_too_small_to_fill_are_left_out_of_a_far_figure():
    lines = TRUCK_LINES + ["ellipse 200,140 6,6 White", "poly 120,160 130,160 130,168 120,168 Yellow"]
    truck = book.make_cast_member(lines, PAL)
    near = book.use_lines(truck, PAL, 500, 380, 220)
    far = book.use_lines(truck, PAL, 500, 380, 40)
    assert len(near) == 6 and len(far) < 6


def test_a_spilled_or_unfilled_page_is_not_kept():
    assert book.page_spoiled({"spill_pixels": 0, "unfilled_after": 0, "line_match": 1.0}) == ""
    assert "spilled" in book.page_spoiled({"spill_pixels": 203415, "unfilled_after": 7, "line_match": 0.889})
    assert "unfilled" in book.page_spoiled({"spill_pixels": 0, "unfilled_after": 5})
    assert "outline" in book.page_spoiled({"spill_pixels": 10, "unfilled_after": 0, "line_match": 0.6})
