"""P1 gallery: two runs of each intro picture, in Paint, with the time-lapse films.

    .venv\\Scripts\\python.exe scripts\\paint_gallery.py [--runs 2] [--only skyline]

For each prompt: a fresh blank canvas in runs/paint/<name>/canvas.png, Paint launched by the agent,
five streamed `auto` passes (background, large shapes, medium shapes, details, words) with a look
call after each pass and one corrective pass allowed, the words read back from the final capture
(a mismatch fails the run), and the Paint window captured at 5 frames a second. Saves the finished
picture and the time-lapse WebP (label drawn into every frame) to docs/figures/intro/ and writes
one table to docs/RESULTS.md.
"""

from __future__ import annotations

import argparse
import shutil
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from mirx.agents.windows import WindowsAgent  # noqa: E402
from mirx.commands import parse  # noqa: E402
from mirx.env import load_dotenv  # noqa: E402
from mirx.ledger import Ledger, read as read_ledger  # noqa: E402
from mirx.paint_art import paint_layered  # noqa: E402
from mirx.policy import Policy  # noqa: E402
from mirx.results_doc import write_section  # noqa: E402
from mirx.router import Router  # noqa: E402

PROMPTS = [
    ("mountain_mirx", "a mountain lake at sunrise with the word MIRX", "MIRX"),
    ("skyline", "a city skyline at night with fireworks", ""),
    ("sailboat", "a sailboat at sunset", ""),
    ("lighthouse", "a lighthouse on a cliff with waves", ""),
    ("rocket", "a rocket leaving its launch pad", ""),
    ("desk", "a desk with a phone and three screens", ""),
]


def close_own_paint() -> None:
    from mirx.agents.windows import _enum_visible, _user32
    for w in _enum_visible():
        if w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith(("canvas", "art_")):
            _user32.PostMessageW(w["hwnd"], 0x0010, 0, 0)
    for _ in range(30):
        if not any(w["class"] == "MSPaintApp" and (w["title"] or "").lower().startswith(("canvas", "art_"))
                   for w in _enum_visible()):
            return
        time.sleep(0.1)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=2)
    ap.add_argument("--only", default="")
    ap.add_argument("--speed", type=float, default=8.0)
    ap.add_argument("--no-write", action="store_true")
    args = ap.parse_args()
    load_dotenv()
    from paint_timelapse import build_film
    policy = Policy.load()
    fig = ROOT / "docs" / "figures" / "intro"
    fig.mkdir(parents=True, exist_ok=True)
    rows = []
    prompts = [p for p in PROMPTS if not args.only or p[0] == args.only]
    for name, prompt, words in prompts:
        for run_no in range(1, args.runs + 1):
            close_own_paint()
            work = ROOT / "runs" / "paint" / f"{name}_{run_no}"
            shutil.rmtree(work, ignore_errors=True)
            work.mkdir(parents=True, exist_ok=True)
            canvas = work / "canvas.png"
            from PIL import Image
            Image.new("RGB", (1000, 720), (255, 255, 255)).save(canvas)
            led_path = work / "ledger.jsonl"
            led = Ledger(led_path, machine="laptop-paint")
            agent = WindowsAgent()
            try:
                hwnd = agent.launch("Paint", str(canvas.resolve()))
                agent._wrapper(hwnd).set_focus()
                time.sleep(0.9)
                setup = agent.draw_setup()
                if not setup:
                    print(f"  {name} run {run_no}: Paint canvas not found", flush=True)
                    continue
                agent.draw_canvas, agent._draw_hwnd = setup["canvas"], setup["hwnd"]
                agent.act(parse("size 1"))
                router = Router(led)
                tid = f"art-{name}-{run_no}"
                t0 = time.time()
                st = paint_layered(router, agent, policy, led, prompt, words, task_id=tid,
                                   frames_dir=work / "frames")
                wall = time.time() - t0
                rows_led = [r for r in read_ledger(led_path) if r.get("task_id") == tid]
                calls = [r for r in rows_led if r.get("kind") in ("plan", "decide")]
                tokens = sum((r.get("prompt_tokens") or 0) + (r.get("completion_tokens") or 0) for r in calls)
                costs = [r.get("cost_usd") for r in calls]
                cost = round(sum(costs), 6) if costs and all(c is not None for c in costs) else None
                served = sorted({r.get("served_model") for r in calls if r.get("served_model")})
                final_png = st.get("final_png")
                pic_path = fig / f"{name}_{run_no}.png"
                if final_png:
                    pic_path.write_bytes(final_png)
                frames = sorted((work / "frames").glob("frame_*.jpg"))
                film_bytes = None
                if frames:
                    film = build_film(frames, fig / f"{name}_{run_no}.webp",
                                      args.speed, st["seconds"], st["strokes"], ", ".join(served) or "none")
                    film_bytes = film["bytes"]
                row = {"name": name, "prompt": prompt, "run": run_no, "seconds": st["seconds"], "wall": round(wall, 1),
                       "lines": st["lines"], "strokes": st["strokes"], "passes": len(st["passes"]),
                       "look_calls": st["look_calls"], "corrective": st["corrective_passes"],
                       "calls": len(calls), "tokens": tokens, "cost": cost, "served": ", ".join(served),
                       "words": words, "words_read": st["words_read"], "words_ok": st["words_ok"],
                       "frames": st["frames"], "film_bytes": film_bytes, "paused": st["paused"]}
                rows.append(row)
                print(f"  {name} run {run_no}: {st['seconds']} s, {st['lines']} lines, {st['strokes']} strokes, "
                      f"passes={len(st['passes'])} looks={st['look_calls']} corr={st['corrective_passes']} "
                      f"calls={len(calls)} tokens={tokens} cost={cost} words_ok={st['words_ok']} "
                      f"(read {st['words_read']!r}) frames={st['frames']}", flush=True)
            finally:
                agent.draw_canvas = None
                try:
                    agent.close()
                except Exception:  # noqa: BLE001
                    pass
                close_own_paint()
    try:
        from mirx.story import CardDeck
        CardDeck(ROOT / "runs" / "story").kill_stamp()      # no stamp window child left behind
    except Exception:  # noqa: BLE001
        pass
    lines = [
        f"Command: `.venv\\Scripts\\python.exe scripts\\paint_gallery.py --runs {args.runs}` on the Windows laptop, "
        f"{date.today().isoformat()}, live `auto`, Paint launched by the agent on a blank 1000x720 canvas in runs/paint/. "
        f"Each picture: up to five streamed `auto` passes (background, large shapes, medium shapes, details, words), a "
        f"look call after each pass (one corrective pass allowed), the words read back from the final capture (a mismatch "
        f"fails the run), the Paint window captured at 5 frames a second. The film is a time-lapse at {args.speed:g}x "
        f"and says so on every frame (animated WebP, Pillow). Cost is list price from config/prices.toml.", "",
        "| Picture | Run | Real drawing s | Lines | Strokes | Passes | Look calls | Corrective | Model calls | Tokens | Cost (list) | Served model | Words read back | Film |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        wb = "n/a" if r["words_ok"] is None else ("pass" if r["words_ok"] else f"FAIL (read {r['words_read']!r})")
        film = f"{r['film_bytes'] // 1024} KB" if r["film_bytes"] else "none"
        lines.append(f"| {r['prompt']} | {r['run']} | {r['seconds']} | {r['lines']} | {r['strokes']} | {r['passes']} | "
                     f"{r['look_calls']} | {r['corrective']} | {r['calls']} | {r['tokens']} | {r['cost']} | "
                     f"{r['served']} | {wb} | {film} |")
    body = "\n".join(lines)
    print("\n" + body)
    if not args.no_write:
        write_section(ROOT / "docs" / "RESULTS.md", "Intro picture gallery (P1)", body)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
