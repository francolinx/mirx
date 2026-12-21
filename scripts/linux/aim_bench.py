#!/usr/bin/env python3
"""S-94 A.3: our own grounding benchmark for the eyes model (Deixis and others).

Renders 30 HTML pages in headless Chromium (settings form, toolbar of icons with labels, table with
a Delete link in one row, dark page; at 1920x1080 and 1280x720), 3 named targets each with a known
box, plus 10 questions for things NOT on the page. Asks the local llama-server (picture first, the
model card prompt, temperature 0, 128 tokens) and measures hits, error in px, not-found right and
wrong, and time per answer. Writes docs/fleet/status/spark/AIM_BENCH.md and the three worst misses.

    .venv/bin/python scripts/linux/aim_bench.py                       # Deixis-0.8B via aim_server.sh model
    .venv/bin/python scripts/linux/aim_bench.py --models Deixis-0.8B=~/mirx/models/Deixis-0.8B=Deixis-0.8B-Q8_0.gguf:mmproj-Deixis-0.8B-F16.gguf
"""
from __future__ import annotations

import argparse
import base64
import json
import random
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from mirx import aim_client as A  # noqa: E402

OUTDIR = ROOT / "runs" / "dota" / "aim_bench"
MD = ROOT / "docs" / "fleet" / "status" / "spark" / "AIM_BENCH.md"
FIG = ROOT / "docs" / "fleet" / "status" / "spark" / "figures"
LLAMA = ROOT / "third_party" / "llama.cpp" / "build" / "bin" / "llama-server"

WORDS = ["Account", "Billing", "Display", "Network", "Privacy", "Storage", "Updates", "Devices", "Language", "Backup"]
ICONS = ["Home", "Search", "Mail", "Calendar", "Notes", "Photos", "Maps", "Music", "Files", "Settings"]
COLS = ["Name", "Owner", "Modified", "Size"]
ROWS = ["Quarterly report", "Budget draft", "Team notes", "Roadmap", "Invoice 2041", "Photos backup"]


def settings_html(rng: random.Random, dark: bool = False) -> tuple[str, list[tuple[str, str]]]:
    """Settings form: 3 targets: the Save button, one labeled field, one section heading."""
    w = rng.choice(WORDS)
    w2 = rng.choice([x for x in WORDS if x != w])
    bg, fg = ("#f7f7f9", "#111") if not dark else ("#101318", "#e8e8e8")
    html = f"""<!doctype html><html><body style="margin:0;background:{bg};color:{fg};font:18px system-ui,sans-serif">
<div style="padding:56px 72px;max-width:900px">
<h1 style="font-size:30px;margin:0 0 28px" id="h">Settings</h1>
<h2 style="font-size:22px;margin:26px 0 12px" id="sec">{w} preferences</h2>
<label style="display:block;margin:0 0 18px" id="f1">{w} name
  <input style="margin-left:12px;padding:8px 10px;font-size:17px;width:280px" value="{w2} user"></label>
<label style="display:block;margin:0 0 26px" id="f2">Notification e-mail
  <input style="margin-left:12px;padding:8px 10px;font-size:17px;width:280px" value="ada@example.org"></label>
<button id="save" style="padding:12px 34px;font-size:18px;border-radius:8px;border:0;background:#2563eb;color:#fff">Save changes</button>
<button id="cancel" style="padding:12px 34px;font-size:18px;border-radius:8px;border:1px solid #888;background:transparent;color:{fg};margin-left:14px">Cancel</button>
</div></body></html>"""
    targets = [("the Save changes button", "#save"), (f"the {w} name input field", "#f1"),
               (f"the {w} preferences heading", "#sec")]
    return html, targets


def toolbar_html(rng: random.Random) -> tuple[str, list[tuple[str, str]]]:
    """Toolbar of icon buttons with labels: 3 targets = three named toolbar buttons."""
    picks = rng.sample(ICONS, 5)
    names = rng.sample(WORDS, 2)
    btns = ""
    for i, p in enumerate(picks):
        btns += (f'<button id="tb{i}" style="width:112px;height:92px;margin:6px;border:1px solid #cfd4dc;'
                 f'border-radius:10px;background:#fff;font:14px system-ui,sans-serif">'
                 f'<div style="width:34px;height:34px;border-radius:8px;background:hsl({i*57+20},60%,55%);margin:0 auto 6px"></div>{p}</button>')
    html = f"""<!doctype html><html><body style="margin:0;background:#eef1f5;font:18px system-ui,sans-serif">
<div style="padding:24px 40px"><div style="font-size:22px;margin-bottom:12px" id="title">{names[0]} workspace</div>
<div style="display:flex;gap:4px;background:#dde3ea;padding:10px;border-radius:14px;width:max-content" id="bar">{btns}</div>
<div style="margin-top:40px"><button id="new" style="padding:12px 28px;font-size:18px;background:#16a34a;color:#fff;border:0;border-radius:8px">New {names[1].lower()}</button>
<button id="share" style="padding:12px 28px;font-size:18px;background:#334155;color:#fff;border:0;border-radius:8px;margin-left:16px">Share</button></div>
</div></body></html>"""
    targets = [(f"the {picks[0]} toolbar button", "#tb0"), (f"the {picks[2]} toolbar button", "#tb2"),
               (f"the New {names[1].lower()} button", "#new")]
    return html, targets


def table_html(rng: random.Random) -> tuple[str, list[tuple[str, str]]]:
    """Table with a Delete link in one row: 3 targets = a Delete link, the search box, the first row name."""
    rows = rng.sample(ROWS, 4)
    body = ""
    for i, r in enumerate(rows):
        body += (f'<tr style="border-top:1px solid #e2e8f0"><td style="padding:12px 16px" id="r{i}">{r}</td>'
                 f'<td style="padding:12px 16px">Ada</td><td style="padding:12px 16px">12 Dec 2026</td>'
                 f'<td style="padding:12px 16px">48 KB</td>'
                 f'<td style="padding:12px 16px"><a id="del{i}" href="#" style="color:#dc2626;font-weight:600">Delete</a></td></tr>')
    html = f"""<!doctype html><html><body style="margin:0;background:#fff;font:18px system-ui,sans-serif;color:#0f172a">
<div style="padding:40px 64px">
<h1 style="font-size:26px;margin:0 0 18px">Files</h1>
<input id="search" placeholder="Search files" style="padding:10px 14px;font-size:17px;width:340px;margin-bottom:22px">
<table style="border-collapse:collapse;width:900px"><tr style="text-align:left;background:#f1f5f9">
<th style="padding:10px 16px">Name</th><th style="padding:10px 16px">Owner</th><th style="padding:10px 16px">Modified</th><th style="padding:10px 16px">Size</th><th></th></tr>{body}</table>
</div></body></html>"""
    targets = [("the Delete link in the row for " + rows[1], "#del1"), ("the Search files box", "#search"),
               ("the link for " + rows[3] + " in the table", "#r3")]
    return html, targets


def dark_html(rng: random.Random) -> tuple[str, list[tuple[str, str]]]:
    """Dark page: 3 targets."""
    a, b = rng.sample(ICONS, 2)
    html = f"""<!doctype html><html><body style="margin:0;background:#0b1020;color:#dbe4f3;font:18px system-ui,sans-serif">
<div style="padding:60px 80px">
<div style="font-size:28px;margin-bottom:30px">Player</div>
<div style="display:flex;gap:18px;margin-bottom:40px">
<button id="p1" style="padding:14px 26px;font-size:18px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:10px">Play</button>
<button id="p2" style="padding:14px 26px;font-size:18px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:10px">Shuffle</button>
<button id="p3" style="padding:14px 26px;font-size:18px;background:#1e293b;color:#e2e8f0;border:1px solid #334155;border-radius:10px">{a} queue</button></div>
<label style="color:#9fb0c8">Volume <input id="vol" type="range" min="0" max="100" value="60" style="vertical-align:middle;margin-left:12px"></label>
<div style="margin-top:44px"><a id="set" href="#" style="color:#7dd3fc">{b} settings</a></div>
</div></body></html>"""
    targets = [(f"the {a} queue button", "#p3"), ("the Volume slider", "#vol"), (f"the {b} settings link", "#set")]
    return html, targets


ABSENT = ["the Export PDF button", "the Log out button", "the printer icon", "the Dark mode switch",
          "the Help link", "the user avatar", "the refresh button", "the Close tab button",
          "the Attach file button", "the Sort dropdown"]


def make_pages():
    from playwright.sync_api import sync_playwright
    rng = random.Random(94)
    OUTDIR.mkdir(parents=True, exist_ok=True)
    specs = ([("settings", settings_html)] * 8 + [("toolbar", toolbar_html)] * 8 +
             [("table", table_html)] * 8 + [("dark", dark_html)] * 6)
    pages = []
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        for i, (kind, fn) in enumerate(specs):
            w, h = (1920, 1080) if i % 2 == 0 else (1280, 720)
            html, targets = fn(rng)
            hp = OUTDIR / f"page_{i:02d}.html"; hp.write_text(html, encoding="utf-8")
            pg = br.new_page(viewport={"width": w, "height": h})
            pg.goto(hp.resolve().as_uri())
            shot = OUTDIR / f"page_{i:02d}.png"; pg.screenshot(path=str(shot))
            boxes = []
            for name, sel in targets:
                bb = pg.locator(sel).bounding_box()
                boxes.append({"target": name, "box": [bb["x"], bb["y"], bb["x"] + bb["width"], bb["y"] + bb["height"]]})
            pg.close()
            pages.append({"i": i, "kind": kind, "w": w, "h": h, "png": str(shot), "targets": boxes})
        br.close()
    # 10 absent questions, one on pages 2,5,8,...,29
    absent = []
    for k, pi in enumerate(range(2, 30, 3)[:10]):
        absent.append({"page": pi, "target": ABSENT[k]})
    json.dump({"pages": pages, "absent": absent}, open(OUTDIR / "pages.json", "w"), indent=1)
    return pages, absent


def free_port() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def start_server(gguf: Path, mmproj: Path, port: int) -> subprocess.Popen:
    proc = subprocess.Popen([str(LLAMA), "-m", str(gguf), "--mmproj", str(mmproj), "--host", "127.0.0.1",
                             "--port", str(port), "-ngl", "99", "-c", "4096", "--temp", "0",
                             "--reasoning-budget", "0", "--no-webui"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(120):
        try:
            if b'"ok"' in urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2).read():
                return proc
        except Exception:  # noqa: BLE001
            time.sleep(1)
    proc.kill()
    raise RuntimeError(f"llama-server on port {port} did not become healthy")


def dist_to_box(x: float, y: float, b) -> float:
    dx = max(b[0] - x, 0, x - b[2]); dy = max(b[1] - y, 0, y - b[3])
    return (dx * dx + dy * dy) ** 0.5


def run_model(name: str, url: str, pages, absent) -> dict:
    import statistics
    present_res, absent_res = [], []
    t0 = time.time()
    for pg in pages:
        png = Path(pg["png"]).read_bytes()
        for t in pg["targets"]:
            ts = time.perf_counter(); out = A.aim(png, t["target"], url=url, deadline_s=30); ms = (time.perf_counter() - ts) * 1000
            rec = {"page": pg["i"], "kind": pg["kind"], "w": pg["w"], "h": pg["h"], "target": t["target"],
                   "box": t["box"], "out": out, "ms": ms}
            if "x" in out:
                rec["err"] = dist_to_box(out["x"], out["y"], t["box"])
                rec["hit"] = rec["err"] == 0
            else:
                rec["err"] = None; rec["hit"] = False
            present_res.append(rec)
    for a in absent:
        pg = pages[a["page"]]
        png = Path(pg["png"]).read_bytes()
        ts = time.perf_counter(); out = A.aim(png, a["target"], url=url, deadline_s=30); ms = (time.perf_counter() - ts) * 1000
        absent_res.append({"page": pg["i"], "kind": pg["kind"], "target": a["target"], "out": out, "ms": ms,
                           "said_not_found": out.get("not_found") is True})
    hits = sum(1 for r in present_res if r["hit"])
    errs = sorted(r["err"] for r in present_res if r["err"] is not None)
    nf_absent = sum(1 for r in absent_res if r["said_not_found"])
    nf_present = sum(1 for r in present_res if r["out"].get("not_found") is True)
    errs_present = sum(1 for r in present_res if "error" in r["out"])
    all_ms = sorted(r["ms"] for r in present_res + absent_res)

    def pct(v, q):
        return v[min(len(v) - 1, int(q * (len(v) - 1)))] if v else 0
    res = {"name": name, "present": len(present_res), "hits": hits, "median_err": statistics.median(errs) if errs else None,
           "absent": len(absent_res), "not_found_absent": nf_absent, "not_found_present": nf_present,
           "errors": errs_present, "p50_ms": pct(all_ms, 0.5), "p95_ms": pct(all_ms, 0.95),
           "wall_s": time.time() - t0, "present_res": present_res, "absent_res": absent_res}
    return res


def write_md(results: list[dict]):
    FIG.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw
    lines = ["# Aim bench: does the eyes model click the right place? (S-94 A.3)", "",
             f"Written by `scripts/linux/aim_bench.py` on {time.strftime('%Y-%m-%d %H:%M')} on the Spark (GB10), llama.cpp "
             "built with CUDA (third_party/llama.cpp, commit 927f2a29), llama-server on 127.0.0.1, the model card's "
             "prompt (picture first), temperature 0, 128 tokens.", "",
             f"Pages: 30 headless-Chromium screenshots (settings form, toolbar, table with Delete links, dark page; "
             f"15 at 1920x1080 and 15 at 1280x720), 3 named targets each = {results[0]['present'] if results else 0} "
             f"present-target questions, plus {results[0]['absent'] if results else 0} questions for things not on the page.",
             "A hit = the click lands inside the target's box. Error = pixels from the click to the box (0 inside).", "",
             "| Model | Hits | Median error px | Not found on absent | Said not found when present | Errors | p50 ms | p95 ms |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        me = "n/a" if r["median_err"] is None else f"{r['median_err']:.0f}"
        lines.append(f"| {r['name']} | {r['hits']}/{r['present']} | {me} | {r['not_found_absent']}/{r['absent']} | "
                     f"{r['not_found_present']}/{r['present']} | {r['errors']} | {r['p50_ms']:.0f} | {r['p95_ms']:.0f} |")
    # three worst misses of the first model
    worst = sorted([x for x in results[0]["present_res"] if not x["hit"]],
                   key=lambda x: -(x["err"] if x["err"] is not None else 10 ** 6))[:3] if results else []
    lines += ["", "## Three worst misses" + (f" ({results[0]['name']})" if results else ""), ""]
    for k, w in enumerate(worst, 1):
        im = Image.open(w["page"] and Path(OUTDIR / f"page_{w['page']:02d}.png")).convert("RGB")
        b = w["box"]
        pad = 70
        x0, y0 = max(0, int(b[0] - pad)), max(0, int(b[1] - pad))
        x1, y1 = min(im.width, int(b[2] + pad)), min(im.height, int(b[3] + pad))
        crop = im.crop((x0, y0, x1, y1))
        d = ImageDraw.Draw(crop)
        d.rectangle((b[0] - x0, b[1] - y0, b[2] - x0, b[3] - y0), outline=(0, 200, 0), width=3)
        out = w["out"]
        if "x" in out:
            cx, cy = out["x"] - x0, out["y"] - y0
            d.line((cx - 10, cy, cx + 10, cy), fill=(230, 0, 0), width=3)
            d.line((cx, cy - 10, cx, cy + 10), fill=(230, 0, 0), width=3)
        crop.save(FIG / f"aim_miss_{k}.png")
        what = (f"clicked ({out['x']},{out['y']}), {w['err']:.0f} px away" if "x" in out else f"said {out}")
        lines.append(f"- `figures/aim_miss_{k}.png`: page {w['page']} ({w['kind']}, {w['w']}x{w['h']}), target "
                     f"\"{w['target']}\" (green box); {what}. Red cross = the click.")
    lines += ["", "Raw answers: `runs/dota/aim_bench/results.json`.", ""]
    MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="*", default=None,
                    help="name=dir=gguf:mmproj (default Deixis-0.8B=~/mirx/models/Deixis-0.8B=Deixis-0.8B-Q8_0.gguf:mmproj-Deixis-0.8B-F16.gguf)")
    ap.add_argument("--url", default=None, help="use an already running server for one model (no --models)")
    ap.add_argument("--no-regen", action="store_true")
    args = ap.parse_args()
    if args.no_regen and (OUTDIR / "pages.json").exists():
        data = json.loads((OUTDIR / "pages.json").read_text())
        pages, absent = data["pages"], data["absent"]
    else:
        pages, absent = make_pages()
    specs = args.models or [f"Deixis-0.8B={ROOT / 'models' / 'Deixis-0.8B'}=Deixis-0.8B-Q8_0.gguf:mmproj-Deixis-0.8B-F16.gguf"]
    results = []
    if args.url:
        results.append(run_model("Deixis-0.8B", args.url, pages, absent))
    else:
        for spec in specs:
            name, mdir, files = spec.split("=", 2)
            gguf, mmproj = files.split(":")
            port = free_port()
            proc = start_server(Path(mdir) / gguf, Path(mdir) / mmproj, port)
            try:
                results.append(run_model(name, f"http://127.0.0.1:{port}", pages, absent))
            finally:
                proc.kill(); proc.wait()
    json.dump([{k: v for k, v in r.items() if k not in ("present_res", "absent_res")} | {"present_res": r["present_res"], "absent_res": r["absent_res"]} for r in results],
              open(OUTDIR / "results.json", "w"), indent=1)
    write_md(results)
    for r in results:
        print(f"{r['name']}: hits {r['hits']}/{r['present']}, median err {r['median_err']}, nf absent {r['not_found_absent']}/{r['absent']}, nf present {r['not_found_present']}, p50 {r['p50_ms']:.0f} ms, p95 {r['p95_ms']:.0f} ms, wall {r['wall_s']:.0f} s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
