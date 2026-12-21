"""The benchmark's own ground: the made-up company opened in a real, hidden Chrome and read and used by the loop's body.
Skipped where Chrome is not installed."""

from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mirx.cdp import OwnChrome, find_chrome  # noqa: E402

pytestmark = pytest.mark.skipif(not find_chrome(), reason="no Google Chrome here")


@pytest.fixture(scope="module")
def body(tmp_path_factory):
    from mirx.bench.world import World
    from mirx.see_cdp import ChromeSight
    world = World()
    chrome = OwnChrome(tmp_path_factory.mktemp("chrome"), flags=world.chrome_flags())
    try:
        world.new("t1", 1)
        page = chrome.new_page()
        page.send("Network.setCookie", {"name": "sid", "value": "t1", "url": "http://home.harbor.test/", "domain": ".harbor.test", "path": "/"})
        yield ChromeSight(chrome, page), world
    finally:
        chrome.close()
        world.close()


def named(look, name):
    return next(t for t in look["things"] if t["name"] == name)


def until(eyes, name, limit=6.0):
    """The look in which a thing of that name is listed, and the thing."""
    t_end = time.time() + limit
    while True:
        look = eyes.look()
        got = next((t for t in look["things"] if t["name"].startswith(name)), None)
        if got or time.time() > t_end:
            assert got, f"{name} is not listed at {look['address']}"
            return look, got
        time.sleep(0.1)


def test_an_address_is_opened_read_and_clicked(body):
    eyes, _ = body
    assert eyes.goto("home.harbor.test") == ""
    look, books = until(eyes, "Books")
    assert look["address"].startswith("home.harbor.test")
    assert eyes.click(books) == ""
    look, _bills = until(eyes, "Bills to enter")
    assert look["address"].startswith("books.harbor.test")
    assert len(eyes.read_page()) > 200


def test_no_other_name_leads_anywhere(body):
    eyes, _ = body
    assert "did not open" in eyes.goto("https://www.example.com")


@pytest.fixture
def drawn(body):
    """The same company with sheets that are drawn, and the loop's body in one of them."""
    from mirx import see_win
    eyes, world = body
    world.new("t1", 1, drawn=True)
    see_win.DRAWN.append("sheets.harbor.test/d/")
    try:
        eyes.goto("sheets.harbor.test/d/s1")
        until(eyes, "name box")
        yield eyes, world
    finally:
        see_win.DRAWN.remove("sheets.harbor.test/d/")


def test_a_drawn_sheet_is_read_and_written(drawn):
    from mirx.go_task import _act
    eyes, world = drawn
    look = eyes.look()
    cells = world.state("t1")["sheets"]["files"]["s1"]["cells"]
    assert cells["B5"] not in "\n".join(look["lines"])                   # nothing on the page has a word of its cells
    text = eyes.read_page()
    assert text.splitlines()[0].startswith("row | A | B") and f'5 | {cells["A5"]} | {cells["B5"]}' in text
    box = named(eyes.look(), "name box")
    assert _act({"do": "type", "id": box["id"], "text": "B5", "enter": True}, eyes.last, eyes, time.sleep) == ""
    look = eyes.look()
    assert named(look, "name box")["value"] == "B5" and any(t["value"] == cells["B5"] for t in look["things"] if t["role"] == "Textbox")
    assert _act({"do": "type", "id": named(look, "name box")["id"], "text": "E2", "enter": True}, look, eyes, time.sleep) == ""
    assert _act({"do": "type", "id": None, "text": "name\tphone\nDana\t555-0101\nLuis\t555-0144"}, eyes.look(), eyes, time.sleep) == ""
    time.sleep(0.5)
    got = world.state("t1")["sheets"]["files"]["s1"]["cells"]
    assert [got.get(k) for k in ("E2", "F2", "E3", "F3", "E4", "F4")] == ["name", "phone", "Dana", "555-0101", "Luis", "555-0144"]
    assert got["B5"] == cells["B5"] and "Luis | 555-0144" in eyes.read_page()
