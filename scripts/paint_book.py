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
TRUCK = ("a big Red fire truck seen from the side, facing right: a long Red box body, a Red cab at the front with a "
         "Light turquoise window, a White ladder with rungs lying along the top, two big Black wheels with "
         "Gray-25% hubs, a small Turquoise light on the cab roof and a Yellow stripe along the body")
SETTING = ("It is a snowy Christmas Eve at night. Unless this page is indoors, the sky is one big Indigo shape with a "
           "few small White snowflakes and the ground is White snow")
CANVAS = (1000, 600)
PICTURE = (1000, 432)                      # the model plans the picture for this part of the canvas
WORDS_BOX = (36, 446, 964, 588)            # the words are written here
MAX_WORDS = 10

STORY_SYSTEM = (
    "You write a picture book for small children. It has exactly {n} pages; page 1 is the cover. Reply with "
    "exactly {n} lines and nothing else, one line per page, in this form:\n"
    "  <number>. <words> | <picture>\n"
    "<words> is what is written on the page: for the cover the title, for the other pages one short sentence of "
    "the story, 3 to {mw} words, plain letters and simple punctuation only.\n"
    "<picture> is one or two plain sentences saying what the page shows, for someone who draws it with simple "
    "coloured shapes: who and what is in it, where (left, middle, right), what the ground and the sky or the wall "
    "behind look like. Only things that are easy to draw; at most four things besides the main character. The same "
    "main character on every page. Do not put words or letters in the pictures.\n"
    "The story must make sense from page 2 to page {n}: a problem, the hero on the way, the rescue, a happy ending.")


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
    system = STORY_SYSTEM.format(n=n, mw=MAX_WORDS)
    user = f"Title: {title}\nThe book: {theme}"
    pages: list[dict] = []
    for attempt in range(2):
        got = list(router.stream_lines([{"role": "system", "content": system},
                                        {"role": "user", "content": user + ("" if attempt == 0 else
                                         f"\nWrite all {n} lines in the form asked for.")}],
                                       task_id="book-story", max_tokens=6000, reasoning_effort="low",
                                       label="book story" if attempt == 0 else "book story (retry)"))
        pages = parse_story(got, n)
        if len(pages) == n:
            break
    if len(pages) < n:
        raise RuntimeError(f"the story came back with {len(pages)} usable pages, not {n}")
    pages[0]["words"] = clean_words(title)            # the cover carries the title as given
    return pages


def page_prompt(i: int, n: int, page: dict) -> str:
    kind = "The cover" if i == 0 else f"Page {i + 1} of {n}"
    return (f"{kind} of a children's picture book, bright and simple: a whole scene that fills the width of the "
            f"canvas, with the ground along the bottom and the sky or a wall behind. {page['picture']} {SETTING}. "
            f"The fire truck always looks the same: {TRUCK}. Draw it large. No letters or words in the picture.")


def words_strokes(words: str, i: int, bold: int):
    strokes, info = handwriting.layout(words, WORDS_BOX, seed=i + 1, max_cap=62.0 if i == 0 else 52.0)
    return strokes, info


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
    ap.add_argument("--bold", type=int, default=4, help="pencil passes per letter stroke (1 to 4)")
    ap.add_argument("--keep", type=float, default=1.5, help="seconds a finished page stays on screen")
    ap.add_argument("--point-ms", type=float, default=1.0)
    ap.add_argument("--frames", action="store_true", help="record every Paint window at 5 frames a second")
    args = ap.parse_args()
    load_dotenv()
    n = max(1, min(12, args.pages))
    src = Path(args.src) if args.src else None
    only = sorted({int(v) for v in re.findall(r"\d+", args.only)}) if (args.only and src is not None) else []
    out = src if only else ROOT / "runs" / "book" / f"{args.name}-{time.strftime('%H%M%S')}"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    from mirx.sketch_run import _load_palette
    palette = _load_palette() or dict(sketch.DEFAULT_PALETTE)

    ov = None
    if not args.plan_only and not args.no_overlay:
        from mirx.overlay import Overlay
        ov = Overlay(enabled=True)
        if ov.alive:
            ov.ready.wait(4.0)
    state = (lambda *a: ov.state(*a)) if ov is not None else (lambda *a: None)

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
                plan = sketch.plan_sketch(routers[i], page_prompt(i, n, story[i]), palette, PICTURE,
                                          task_id=f"book-p{i + 1:02d}", effort=args.effort)
                lines, served, refused = plan.lines, plan.served, plan.refused[:4]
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
            for i, fut in futures.items():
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
                    return {"pencil_strokes": handwriting.draw(sk, strokes, name, args.bold), "colour": name}

                t_page = time.time()
                res = {}
                for attempt in (1, 2):                 # a page that could not be finished is drawn once more
                    res = draw_in_paint(routers[i], agent, f"Page {i + 1} of {n}: {words}", d, overlay=ov, size=CANVAS,
                                        point_delay=args.point_ms / 1000.0, effort=args.effort,
                                        plan_text="\n".join(row["lines"]), task_id=f"book-p{i + 1:02d}",
                                        frames=args.frames, takeover=takeover, close_first=last_hwnd,
                                        after_draw=write_words)
                    last_hwnd = res.get("hwnd")
                    stopped = bool((res.get("stats") or {}).get("stopped")) or (ov is not None and ov.stop.is_set())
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
                state("Working", f"Page {i + 1} of {n} done: {words}", "working")
                if ov is not None and ov.stop.is_set():
                    break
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
    led = [out / "ledger_story.jsonl"] + [out / f"page_{i + 1:02d}" / "ledger.jsonl" for i in range(n)]
    summary = {"title": args.title, "pages": n, "drawn": len(rows), "pages_ok": sum(1 for r in rows if r.get("ok")),
               "total_s": total,
               "story_s": story_s, "plan_only": bool(args.plan_only), "out": str(out), **made, **ledger_totals(led)}
    (out / ("book_repair.json" if only else "book.json")).write_text(
        json.dumps({"summary": summary, "story": story, "pages": rows}, indent=1, default=str), encoding="utf-8")
    print("SUMMARY " + json.dumps(summary, default=str), flush=True)
    if ov is not None:
        ok = summary["pages_ok"] == len(rows)
        ov.state("Done" if ok else "Stopped", f"{summary['pages_ok']} of {len(rows)} pages in {total:.0f} s",
                 "done" if ok else "error")
        time.sleep(3.0)
        ov.close()
    return 0 if summary["pages_ok"] == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
