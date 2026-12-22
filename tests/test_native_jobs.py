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


def check(job, shop, say="", app=None, state="done"):
    return N.JOBS[job][3](shop, Run(say=say, state=state), app)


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
    for i, (job, (_kind, _file, _goal, _check, *before)) in enumerate(N.JOBS.items()):
        where = before[0](N.make_folder(shop.parent / f"own{i}")) if before else shop
        assert check(job, where, "I could not do it.", Excel()), job


def test_many_files_moved_at_once(tmp_path):
    folder = N.many_invoices(N.make_folder(tmp_path))
    october = [p for p in folder.iterdir() if "Oct" in p.name and p.is_file()]
    assert len(october) == 6 and len(list(folder.glob("*.txt"))) == 60
    for p in october[:5]:
        p.rename(folder / "October" / p.name)
    assert "still outside" in check("files-many", folder)                                    # five of six is not all
    october[5].rename(folder / "October" / october[5].name)
    assert check("files-many", folder) == ""
    other = next(folder.glob("*Nov.txt"))
    other.rename(folder / "October" / other.name)
    assert check("files-many", folder)                                                       # nor is one too many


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
    assert check("files-biggest", shop, "photo pier 9 is 4.79 KB, the size of photo quay low was never shown", state="stuck")     # naming both is no answer


def test_a_line_with_a_wrong_letter_is_wrong(shop):
    note = shop / "notes.txt"
    was = note.read_text(encoding="utf-8")
    note.write_text(was + N.LONG + "\n", encoding="utf-8")
    assert check("text-long", shop) == ""
    note.write_text(was + N.LONG.replace("tape", "aape") + "\n", encoding="utf-8")
    assert "aape" in check("text-long", shop)


def test_a_total_that_was_not_saved_is_not_done(shop):
    class Excel:
        kept = False
        def cell(self, ref): return float(sum(s for _w, s, _r in N.SALES)) if ref == "B9" else None
        def saved(self): return self.kept
    app = Excel()
    assert "not saved" in check("sheet-total", shop, app=app)
    app.kept = True
    assert check("sheet-total", shop, app=app) == ""


def test_a_question_left_by_moving_files_is_closed_with_its_folder_window():
    class Api:
        there = [{"hwnd": 1, "cls": "OperationStatusWindow", "visible": True}]                # the person's own copying
        def __init__(self): self.closed = []
        def windows(self): return self.there
        def state(self, hwnd): return {"exists": True}
        def close_window(self, hwnd): self.closed.append(hwnd)
    api = Api()
    app = N.App("explorer", api, Path("."), "")
    app.hwnd = 9
    api.there = [*api.there, {"hwnd": 9, "cls": "CabinetWClass", "visible": True}, {"hwnd": 10, "cls": "OperationStatusWindow", "visible": True},
                 {"hwnd": 11, "cls": "OperationStatusWindow", "visible": False}]
    app.close()
    assert api.closed == [10, 9]


def test_a_window_that_is_not_its_own_ends_the_run():
    class Api:
        def windows(self): return [{"hwnd": 1}, {"hwnd": 2}]
    app = N.App("explorer", Api(), Path("."), "")
    app.hwnd = 9
    assert app.mine({"hwnd": 9, "exe": "explorer.exe"}) and app.mine({"hwnd": 10, "exe": r"C:\Windows\explorer.exe"})      # a box it opened
    assert not app.mine({"hwnd": 1, "exe": "explorer.exe"})                                   # the person's own folder window
    assert not app.mine({"hwnd": 11, "exe": "chrome.exe"})
