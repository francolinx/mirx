"""S-P5 (P5, simulator only): the /deaths page. One card per death window, in order: a small map drawn
here from the coordinates (the player's path for the 60 seconds, enemy sightings, allies; lines and dots, no
game art), a health line, the facts, the review (or "no review this time" when rejected), and the clip when one
exists. No external requests."""

from __future__ import annotations

import html
import json
from pathlib import Path

from . import coach as _coach
from .death_review import clock, display_ability
from .deaths import _own_row

MAP = 200


def _xy(x: float, y: float) -> tuple[float, float]:
    """Map coordinates (-6000..6000) into the 200x200 mini map."""
    return (round((float(x) + 6000) / 12000 * MAP, 1), round((6000 - float(y)) / 12000 * MAP, 1))


def _row_xy(r: dict):
    """Mapped (x, y) when the row has numeric coordinates; None when it does not (a real-game
    feed can lack them; the row is skipped instead of raising)."""
    x, y = r.get("x"), r.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return _xy(x, y)
    return None


def mini_map_svg(samples: list[dict], win: dict, facts_list: list[dict], hero: str,
                 side: str = "radiant") -> str:
    """His path, the enemy sightings and the allies for the window, drawn from the samples."""
    parts = [f'<svg class="map" viewBox="0 0 {MAP} {MAP}" width="{MAP}" height="{MAP}" role="img" '
             f'aria-label="Death window map">',
             f'<rect x="0" y="0" width="{MAP}" height="{MAP}" fill="#0f172a" rx="8"/>']
    # the river (approximate: a band across the middle) and the mid lane diagonal
    parts.append(f'<rect x="0" y="{MAP / 2 - 12}" width="{MAP}" height="24" fill="#1e3a5f" opacity="0.6"/>')
    a, b = _xy(-1800, -1800), _xy(1800, 1800)
    parts.append(f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="#334155" stroke-width="2" '
                 f'stroke-dasharray="4 4"/>')
    in_win = [s for s in samples if win["start_s"] <= int(s["clock"]) <= win["end_s"]]
    enemy_side = "dire" if str(side).lower() == "radiant" else "radiant"
    path = []
    for s in in_win:
        me = _own_row(s, hero, side)
        p = _row_xy(me)
        if p is not None:
            path.append(p)
    if path:
        pts = " ".join(f"{x},{y}" for x, y in path)
        parts.append(f'<polyline points="{pts}" fill="none" stroke="#38bdf8" stroke-width="2"/>')
        parts.append(f'<circle cx="{path[0][0]}" cy="{path[0][1]}" r="3" fill="#38bdf8"/>')
        parts.append(f'<circle cx="{path[-1][0]}" cy="{path[-1][1]}" r="5" fill="#ef4444"/>')
    # allies at the death second
    death_t = win["deaths"][-1]
    at = next((s for s in samples if int(s["clock"]) == death_t), None)
    if at:
        for r in at["team"]:
            if r.get("team") == side and r.get("hero") != hero:
                p = _row_xy(r)
                if p is None:
                    continue
                x, y = p
                parts.append(f'<circle cx="{x}" cy="{y}" r="3" fill="#22c55e"><title>{html.escape(_short(r["hero"]))}'
                             f' (ally)</title></circle>')
    # enemy sightings through the window (dots), and last-seen marks (x)
    seen_dots = set()
    for s in in_win:
        for r in s["team"]:
            if r.get("team") == enemy_side and r.get("visible"):
                p = _row_xy(r)
                if p is None:
                    continue
                x, y = p
                key = (r.get("hero"), int(x // 4), int(y // 4))
                if key not in seen_dots:
                    seen_dots.add(key)
                    parts.append(f'<circle cx="{x}" cy="{y}" r="2.5" fill="#f97316"><title>{html.escape(_short(r["hero"]))}'
                                 f' seen at {clock(s["clock"])}</title></circle>')
    for f in facts_list:
        for u in f.get("unseen_before_arrival") or []:
            if u.get("last_seen_x") is not None:
                x, y = _xy(u["last_seen_x"], u["last_seen_y"])
                parts.append(f'<text x="{x}" y="{y + 3}" font-size="10" fill="#fde68a" text-anchor="middle">x</text>')
    parts.append("</svg>")
    return "".join(parts)


def health_svg(samples: list[dict], win: dict, hero: str = "npc_dota_hero_morphling",
               side: str = "radiant") -> str:
    in_win = [s for s in samples if win["start_s"] <= int(s["clock"]) <= win["end_s"]]
    w, h = 220, 44
    pts = []
    for i, s in enumerate(in_win):
        f = _own_row(s, hero, side)
        frac = (f.get("health") or 0) / max(1, f.get("max_health") or 1)
        pts.append(f"{round(i / max(1, len(in_win) - 1) * w, 1)},{round(h - frac * (h - 4) - 2, 1)}")
    return (f'<svg class="hp" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Health line">'
            f'<rect x="0" y="0" width="{w}" height="{h}" fill="#0f172a" rx="6"/>'
            f'<line x1="0" y1="{round(h - 0.35 * (h - 4) - 2, 1)}" x2="{w}" y2="{round(h - 0.35 * (h - 4) - 2, 1)}" '
            f'stroke="#7f1d1d" stroke-dasharray="3 3"/>'
            f'<polyline points="{" ".join(pts)}" fill="none" stroke="#22c55e" stroke-width="2"/></svg>')


def _short(h: str | None) -> str:
    return str(h or "").replace("npc_dota_hero_", "").replace("_", " ").title()


def facts_html(f: dict) -> str:
    within = f.get("enemies_within_1200") or {}
    rows = [
        ("Where", (f"{f.get('place')} (x={f.get('x')}, y={f.get('y')}; nearest tower landmark)"
                   if f.get("place") else
                   f"{f.get('zone')} (x={f.get('x')}, y={f.get('y')}; zone table approximate)")),
        ("Killer", _coach.display_hero(f.get("killer")) if f.get("killer") != "no enemy hero near" else "no enemy hero near"),
        ("Enemies within 1200 at 10 / 5 / 0 s", " / ".join(str((within.get(k) or {}).get("count", "-")) for k in ("10", "5", "0"))),
        ("Allies within 1500 at 10 / 0 s", f"{len((f.get('allies_within_1500') or {}).get('10', []))} / "
                                           f"{len((f.get('allies_within_1500') or {}).get('0', []))}"),
        ("Unseen before arriving", ", ".join(f"{_short(u['hero'])} {u['seconds']:.0f} s" for u in f.get("unseen_before_arrival") or []) or "none"),
        ("Health fell from", f"{clock(f.get('fall_started_t'))} ({f.get('fall_started_in')} s before the death)"),
        ("Health at 60/30/10/5 s and at death",
         " / ".join(f"{int(round(100 * ((f.get('health_mana') or {}).get(k) or {}).get('health_frac', 0)))}%"
                    for k in ("at_60", "at_30", "at_10", "at_5", "at_death"))),
        ("Teleport scroll ready", "yes" if f.get("tp_ready") else "no"),
        ("Items", ", ".join(_coach.display_item(i) or "" for i in f.get("items") or [])),
        ("Gold", str(f.get("gold")) if f.get("gold") is not None else "not available"),
        ("Level", f"{f.get('level')} (enemy mid {f.get('enemy_mid_level')})"),
        ("Bought in the window", ", ".join(f"{clock(b['t'])} {_coach.display_item(b['item'])}" for b in (f.get("did") or {}).get("bought", [])) or "nothing"),
        ("Abilities used", ", ".join(f"{clock(a['t'])} {display_ability(a['ability'])}" for a in (f.get("did") or {}).get("abilities_used", [])) or "none"),
    ]
    return "<table class='facts'>" + "".join(
        f"<tr><th>{html.escape(k)}</th><td>{html.escape(v)}</td></tr>" for k, v in rows) + "</table>"


def review_html(review: dict | None, bad: list[str] | None = None) -> str:
    if not review:
        # P6 point 3: the card says "no review this time"; the checker's reason stays in the ledger
        return "<div class='review rejected'>no review this time</div>"
    choices = "".join(f"<li>{html.escape(c)}</li>" for c in review.get("other_choices") or [])
    return (f"<div class='review'><p><b>What happened.</b> {html.escape(review.get('what_happened', ''))}</p>"
            f"<p><b>The moment.</b> {html.escape(review.get('moment', ''))}</p>"
            f"<p><b>Other choices.</b></p><ul>{choices}</ul>"
            f"<p><b>The habit.</b> {html.escape(review.get('habit', ''))}</p></div>")


STYLE = """
body{margin:0;background:#0b1120;color:#e2e8f0;font:15px/1.45 system-ui,Segoe UI,Roboto,sans-serif}
main{max-width:900px;margin:0 auto;padding:16px}
h1{font-size:22px;margin:8px 0 4px} h2{font-size:17px;margin:18px 0 6px}
.card{background:#111a2e;border:1px solid #1e293b;border-radius:14px;padding:14px;margin:12px 0}
.row{display:flex;gap:14px;flex-wrap:wrap;align-items:flex-start}
table.facts{border-collapse:collapse;font-size:13px;flex:1;min-width:260px}
table.facts th{text-align:left;color:#94a3b8;font-weight:600;padding:2px 10px 2px 0;vertical-align:top;white-space:nowrap}
table.facts td{padding:2px 0}
.review{margin-top:10px;background:#0f172a;border-radius:10px;padding:10px}
.review.rejected{color:#fca5a5}
.meta{color:#94a3b8;font-size:13px}
video{width:100%;border-radius:10px;margin-top:10px;background:#000}
"""


def render_deaths_html(match_dir: str | Path, samples: list[dict], match_id: str = "",
                       simulated: bool = False, hero: str = "npc_dota_hero_morphling",
                       side: str = "radiant") -> str:
    d = Path(match_dir)
    deaths_dir = d / "deaths"
    reviews_path = deaths_dir / "reviews.json"
    reviews = json.loads(reviews_path.read_text(encoding="utf-8")) if reviews_path.exists() else {}
    cards = []
    files = sorted([p for p in deaths_dir.glob("*.json") if p.stem.isdigit()], key=lambda p: int(p.stem)) \
        if deaths_dir.exists() else []
    for p in files:
        w = json.loads(p.read_text(encoding="utf-8"))
        n = w["n"]
        win = w["window"]
        facts_list = w["facts"]
        rv = (reviews.get("windows") or {}).get(str(n)) if isinstance(reviews, dict) else None
        review = rv.get("review") if rv else None
        bad = rv.get("bad") if rv else None
        # clips: dota_clips.py writes death_<n>.<ext> beside deaths.html (in the match folder);
        # older layouts kept <n>.<ext> under deaths/. The src is relative to deaths.html (match folder).
        clip = next((c for c in (d / f"death_{n}.mp4", d / f"death_{n}.webm",
                                 deaths_dir / f"{n}.mp4", deaths_dir / f"{n}.webm") if c.exists()), None)
        clip_src = (clip.name if clip.parent == d else f"deaths/{clip.name}") if clip else ""
        deaths = " and ".join(clock(t) for t in win["deaths"])
        cards.append(
            f"<div class='card' id='death-{n}'><h2>Death {n} - {deaths} - window {clock(win['start_s'])} to {clock(win['end_s'])}</h2>"
            f"<div class='meta'>{len(facts_list)} death{'s' if len(facts_list) > 1 else ''} in this window</div>"
            f"<div class='row'><div>{mini_map_svg(samples, win, facts_list, hero, side)}<br>{health_svg(samples, win, hero, side)}</div>"
            f"<div style='flex:1;min-width:280px'>{''.join(facts_html(f) for f in facts_list)}</div></div>"
            f"{review_html(review, bad)}"
            + (f"<video src='{html.escape(clip_src)}' autoplay loop muted playsinline></video>" if clip else "")
            + "</div>")
    pattern = (reviews.get("pattern") if isinstance(reviews, dict) else None)
    pat_html = f"<div class='card'><h2>Pattern across this match's deaths</h2><div class='review'>{html.escape(pattern)}</div></div>" if pattern else ""
    banner = "<div class='simBanner'>SIMULATED MATCH</div>" if simulated else ""
    style = STYLE + ".simBanner{background:#b91c1c;color:#fff;font-weight:700;text-align:center;padding:6px;letter-spacing:.08em}"
    return (f"<!doctype html><html><head><meta charset='utf-8'><title>Mirx - deaths</title><style>{style}</style></head>"
            f"<body>{banner}<main><h1>Deaths - {html.escape(match_id or d.name)}</h1>"
            f"<div class='meta'>Facts computed in code from the per-second samples and the team feed (simulator only); "
            f"place from the nearest tower landmark sent by the bot script, else the approximate zone table; the review is one Nexus `auto` call per death window, checked by the fact validator.</div>"
            + "".join(cards) + pat_html + "</main></body></html>")
