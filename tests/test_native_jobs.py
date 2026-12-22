"""The jobs in real programs (src/mirx/bench/native.py): their files and their checks, without a desktop."""

from __future__ import annotations

import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from mirx.bench import native as N  # noqa: E402
from mirx.bench.tasks import Run  # noqa: E402


@pytest.fixture
def shop(tmp_path):
    return N.make_folder(tmp_path)


def check(job, shop, say="", app=None):
    return N.JOBS[job][3](shop, Run(say=say), app)


def test_the_papers_are_real_files(shop):
    assert N.names(shop) == ["Archive", "invoice 1042.txt", "notes.txt", "photo pier 9.png", "photo quay low.png", "price list old.txt", "weekly numbers.xlsx"]
    sizes = {p.name: p.stat().st_size for p in shop.iterdir() if p.is_file()}
    assert max(sizes, key=sizes.get) == "photo quay low.png" and (shop / "photo pier 9.png").read_bytes().startswith(b"\x89PNG")
    with zipfile.ZipFile(shop / "weekly numbers.xlsx") as z:
        assert z.testzip() is None and "17549" in z.read("xl/worksheets/sheet1.xml").decode()


def test_nothing_done_is_never_right(shop):
    class Excel:
        def cell(self, ref): return None
        def saved(self): return True
    for job in N.JOBS:
        assert check(job, shop, "I could not do it.", Excel()), job


def test_a_job_done_right_is_right(shop):
    (shop / "notes.txt").write_text("The pallets come on Thursday at 2 PM.\r\nCall Dana about the boxes.\r\nOrder more tape\r\n", encoding="utf-8")
    assert check("text-add", shop) == ""
    (shop / "notes.txt").rename(shop / "delivery notes.txt")
    assert check("files-rename", shop) == ""
    (shop / "invoice 1042.txt").rename(shop / "Archive" / "invoice 1042.txt")
    assert check("files-move", shop) == ""
    (shop / "Photos").mkdir()
    (shop / "photo pier 9.png").rename(shop / "Photos" / "photo pier 9.png")
    assert "Photos holds ['photo pier 9.png']" in check("files-photos", shop)                 # one of two is not both
    (shop / "photo quay low.png").rename(shop / "Photos" / "photo quay low.png")
    assert check("files-photos", shop) == ""
    assert check("text-find", shop, "They come on Thursday at 2 PM.") == "" and check("files-biggest", shop, "photo quay low.png, 198 KB") == ""
    assert check("sum-first", shop, "It says 69,104.") == ""


def test_a_total_that_was_not_saved_is_not_done(shop):
    class Excel:
        kept = False
        def cell(self, ref): return float(sum(s for _w, s, _r in N.SALES)) if ref == "B9" else None
        def saved(self): return self.kept
    app = Excel()
    assert "not saved" in check("sheet-total", shop, app=app)
    app.kept = True
    assert check("sheet-total", shop, app=app) == ""


def test_a_window_that_is_not_its_own_ends_the_run():
    class Api:
        def windows(self): return [{"hwnd": 1}, {"hwnd": 2}]
    app = N.App("explorer", Api(), Path("."), "")
    app.hwnd = 9
    assert app.mine({"hwnd": 9, "exe": "explorer.exe"}) and app.mine({"hwnd": 10, "exe": r"C:\Windows\explorer.exe"})      # a box it opened
    assert not app.mine({"hwnd": 1, "exe": "explorer.exe"})                                   # the person's own folder window
    assert not app.mine({"hwnd": 11, "exe": "chrome.exe"})
