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
