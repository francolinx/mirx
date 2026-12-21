"""N13 measurement: every card on the draft cue sheet, three runs each (live `auto`, self-launched Paint).

    .venv\\Scripts\\python.exe scripts\\story_measure.py [--runs 3]

Per run: clear the canvas, one streamed `auto` plan for the card (title in block capitals as strokes +
diagram, at most 60 strokes), stamp in a narrow Mirx window under Paint, picture saved to
docs/figures/story/<id>_<run>.png. Measures seconds to the first mark, seconds to the stamp, strokes,
served model and list-price cost. Also keeps one card and draws it again with no model call (replay).
"""

from __future__ import annotations

import argparse
import ctypes
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from mirx.agents.windows import WindowsAgent  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.executor import run_task  # noqa: E402
from mirx.ledger import Ledger, read as read_ledger  # noqa: E402
from mirx.policy import Policy  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402
from mirx.story import CardDeck, CardPlanner, load_sheet, stamp_line  # noqa: E402


def close_own_paint() -> None:
    """Paint is single-instance: a leftover window of ours (titled canvas_*) would swallow the next
    launch as a new tab and no new window would appear. Close only our own canvas_* windows."""
    from mirx.agents.windows import _enum_visible, _user32
    for w in _enum_visible():
        if w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith("canvas_"):
            _user32.PostMessageW(w["hwnd"], 0x0010, 0, 0)       # WM_CLOSE
    for _ in range(30):
        if not any(w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith("canvas_")
                   for w in _enum_visible()):
            return
        time.sleep(0.1)


def cost_of(plan_rows: list[dict]) -> float | None:
    """Sum of list-price costs, or None when any plan row has no price."""
    costs = [r.get("cost_usd") for r in plan_rows]
    return round(sum(costs), 6) if costs and all(c is not None for c in costs) else None


def place_right_third(hwnd: int) -> None:
    """Fixed size in the right third of the screen so a screen recorder can frame it."""
    sw, sh = ctypes.windll.user32.GetSystemMetrics(0), ctypes.windll.user32.GetSystemMetrics(1)
    w, h = sw // 3, int(sh * 0.8)
    ctypes.windll.user32.MoveWindow(int(hwnd), sw - w, int(sh * 0.08), w, h, True)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--no-write", action="store_true")
    ap.add_argument("--only", default=None, help="trial: just this card id (no replay row, no table)")
    args = ap.parse_args()
    load_dotenv()
    out = ROOT / "runs" / "story"
    out.mkdir(parents=True, exist_ok=True)
    fig = ROOT / "docs" / "figures" / "story"
    fig.mkdir(parents=True, exist_ok=True)
    cards = load_sheet(ROOT / "src" / "mirx" / "config" / "story_cards.toml")
    if args.only:
        cards = [c for c in cards if c["id"] == args.only]
    deck = CardDeck(out, sheet_path=ROOT / "src" / "mirx" / "config" / "story_cards.toml")
    policy = Policy.load()
    rows = []
    close_own_paint()

    def run_card(card: dict, run_no: int, replay: bool = False) -> dict | None:
        from PIL import Image
        close_own_paint()
        canvas_file = out / f"canvas_{card['id']}.png"
        Image.new("RGB", (1000, 720), (255, 255, 255)).save(canvas_file)
        agent = WindowsAgent()
        led_path = out / f"ledger_{card['id']}_{run_no}.jsonl"
        led_path.unlink(missing_ok=True)
        led = Ledger(led_path, machine="laptop-story")
        try:
            hwnd = agent.launch("Paint", str(canvas_file.resolve()))
            agent._wrapper(hwnd).set_focus()
            time.sleep(0.9)
            setup = agent.draw_setup()
            if not setup:
                print(f"  {card['id']} run {run_no}: Paint canvas not found", flush=True)
                return None
            agent.draw_canvas, agent._draw_hwnd = setup["canvas"], setup["hwnd"]
            router = Router(led)
            tid = f"card-{card['id']}-{run_no}"
            kept = deck.kept_plan(card["id"]) if replay else None
            planner = CardPlanner(router, card, canvas_size=setup["canvas"][2:], colours=setup["colours"],
                                  task_id=tid, replay_lines=kept)
            t_req = time.time()
            agent.clear_canvas()
            timing: dict = {}
            result = run_task(f"card {card['id']}", agent, planner, policy, led, dry_run=False, task_id=tid,
                              max_steps=80, max_rounds=2, timing=timing)
            t_last = time.time()
            png = agent._capture_picture()
            if png:
                (fig / f"{card['id']}_{run_no}{'_replay' if replay else ''}.png").write_bytes(png)
            plan_rows = [r for r in read_ledger(led_path) if r.get("task_id") == tid and r.get("kind") == "plan"]
            tokens = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in plan_rows)
            cost = cost_of(plan_rows)
            served = (plan_rows[-1].get("served_model") or "") if plan_rows else ""
            strokes = planner.parser.strokes
            finished = bool(result.get("success")) and strokes > 0
            if finished:
                text = stamp_line(not replay, strokes, t_last - t_req, served)
                from mirx.agents.windows_capture import window_rect
                rect = window_rect(setup["hwnd"]) or (0, 0, 420, 300)
                deck.stamp(text, rect[0], rect[1] + rect[3] + 2, min(rect[2], 420))   # narrow window under Paint
                t_stamp = time.time()
            else:
                text = "not stamped (card not finished)"
                t_stamp = t_last
            first = timing.get("t_first_action")
            row = {"id": card["id"], "title": card["title"], "run": run_no, "replay": replay,
                   "ok": bool(result.get("success")), "strokes": strokes,
                   "first_s": round(first - t_req, 2) if first else None,
                   "stamp_s": round(t_stamp - t_req, 2), "tokens": tokens, "cost": cost,
                   "served": served, "stamp": text, "blocked": result.get("blocked")}
            deck.save_last_plan(card["id"], planner.plan)
            deck.set_last(card["id"])
            print(f"  {card['id']} run {run_no}{' REPLAY' if replay else ''}: ok={row['ok']} strokes={strokes} "
                  f"first={row['first_s']} s stamp={row['stamp_s']} s tokens={tokens} cost={cost} "
                  f"served={served}" + (f" blocked={row['blocked']}" if row["blocked"] else ""), flush=True)
            return row
        finally:
            agent.draw_canvas = None
            try:
                deck.kill_stamp()
            except Exception:  # noqa: BLE001
                pass
            try:
                agent.close()
            except Exception:  # noqa: BLE001
                pass
            close_own_paint()

    for card in cards:
        for run_no in range(1, args.runs + 1):
            row = run_card(card, run_no)
            if row:
                rows.append(row)
    if args.only:
        return 0
    # keep the card that was just drawn and draw it again with no model call: the stamp says replay
    last_drawn = deck.last_id()
    if last_drawn and deck.keep(last_drawn):
        replay_card = next(c for c in cards if c["id"] == last_drawn)
        replay_row = run_card(replay_card, args.runs + 1, replay=True)
        if replay_row:
            rows.append(replay_row)

    lines = [
        f"Command: `.venv\\Scripts\\python.exe scripts\\story_measure.py --runs {args.runs}` on the Windows laptop, "
        f"{date.today().isoformat()}, live `auto`, Paint launched by the agent and placed in the right third of the "
        f"screen. One streamed `auto` plan per card (title in block capitals as strokes + diagram, at most 60 "
        f"strokes); the stamp (`live, N strokes, X s, <served model>`) is a narrow Mirx window directly under Paint. "
        f"Seconds run from the request (before clearing the canvas) to the first mark and to the stamp. "
        f"Cost is list price from config/prices.toml. Pictures: docs/figures/story/.", "",
        "| Card | Run | Done | Strokes | First mark s | Stamp s | Tokens | Cost (list) | Served model | Stamp |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['title']} (`{r['id']}`) | {r['run']}{' replay' if r['replay'] else ''} | "
                     f"{'yes' if r['ok'] else 'no'} | {r['strokes']} | {r['first_s']} | {r['stamp_s']} | "
                     f"{r['tokens']} | {r['cost'] if r['cost'] is not None else 'not measured'} | "
                     f"{r['served'] or 'none (replay)'} | {r['stamp']} |")
    ok_rows = [r for r in rows if r["ok"]]
    if ok_rows:
        med_first = sorted(r["first_s"] for r in ok_rows if r["first_s"] is not None)
        med_stamp = sorted(r["stamp_s"] for r in ok_rows)
        lines += ["", f"Finished cards: {len(ok_rows)}/{len(rows)}; median first mark "
                      f"{med_first[len(med_first) // 2]:.2f} s, median stamp {med_stamp[len(med_stamp) // 2]:.2f} s "
                      f"(aim: under 8 s). Titles are block capitals planned as strokes by Nexus (Paint's Text tool "
                      f"was not driven); the stamp is a narrow Mirx window under Paint."]
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md", "Story cards: Mirx draws the captions of its own demo (N13)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
