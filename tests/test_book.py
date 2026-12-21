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


def test_page_prompt_keeps_the_same_truck_on_every_page():
    a = book.page_prompt(0, 10, {"words": "x", "picture": "The truck by a tree."})
    b = book.page_prompt(4, 10, {"words": "y", "picture": "The truck on a hill."})
    assert a.startswith("The cover") and b.startswith("Page 5 of 10")
    assert book.TRUCK in a and book.TRUCK in b and "No letters" in b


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
