"""Match review: timeline built in code from a finished match's data, then a review from Nexus Auto.

Every claim in the review cites the data field it came from. The validator rejects any hero, item,
player or number that is not in the timeline/facts; a rejected review is dropped and reported.

    .venv/bin/python -m mirx.dota.review --match samples/match_9149377385.json --out docs/figures/match_review_9149377385.md
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

from ..ledger import Ledger
from ..router import Router
from . import memory as memory_mod
from .validator import allowed_from, validate_text

ROOT = Path(__file__).resolve().parents[3]
SAMPLES = ROOT / "samples"


def load_names() -> tuple[dict[int, str], dict[str, str]]:
    heroes_raw = json.loads((SAMPLES / "heroes.json").read_text(encoding="utf-8"))
    heroes = {h["id"]: h["localized_name"] for h in heroes_raw}
    heroes.update({h["name"]: h["localized_name"] for h in heroes_raw})      # npc_dota_hero_x -> name
    items_raw = json.loads((SAMPLES / "items.json").read_text(encoding="utf-8"))
    items = {k: v.get("dname", k) for k, v in items_raw.items() if isinstance(v, dict)}
    return heroes, items


def fmt_time(sec: int) -> str:
    sec = int(sec or 0)
    return f"{sec // 60}:{sec % 60:02d}"


def _memory_rows(memory_events: list[dict], items: dict[str, str]) -> list[dict]:
    """Rows from the game-memory events.jsonl timeline (joined with the public match data)."""
    rows = []
    for ev in memory_events or []:
        if not isinstance(ev, dict):
            continue
        typ = str(ev.get("type") or "event")
        clock = ev.get("clock")
        player = ev.get("player", "me")
        item_raw = ev.get("item")
        if typ in ("item_gained", "item_lost") and item_raw:
            item = items.get(str(item_raw).replace("item_", "", 1), items.get(str(item_raw), str(item_raw)))
            text = f"memory: {player} {typ.replace('_', ' ')} {item}"
        elif typ == "death":
            where = ev.get("where")
            wtext = (f"near ({where.get('x')}, {where.get('y')})" if isinstance(where, dict) and "x" in where
                     else "where unknown")
            text = f"memory: {player} died {wtext}"
        elif typ == "kill":
            text = f"memory: {player} kills {ev.get('kills')}"
        elif typ == "gold_xp":
            text = (f"memory: {player} minute {ev.get('minute')} gold {ev.get('gold')} "
                    f"xp {ev.get('xp')} level {ev.get('level')}")
        elif typ == "ability_level":
            text = f"memory: {player} {ev.get('ability')} level {ev.get('level')}"
        elif typ == "buyback":
            text = f"memory: {player} buyback"
        else:
            text = f"memory: {player} {typ}"
        rows.append({"time": clock, "type": typ, "field": "memory:events.jsonl", "text": text})
    return rows


def build_timeline(match: dict, heroes: dict, items: dict[str, str],
                   memory_events: list[dict] | None = None) -> dict:
    """Timeline rows and per-player facts. Everything here comes straight from the match JSON
    and, when both exist, the local game-memory events timeline."""
    players = []
    for p in match.get("players", []):
        hero = heroes.get(p.get("hero_id"), f"hero_{p.get('hero_id')}")
        inv = [items.get(p.get(f"item_{i}"), p.get(f"item_{i}")) for i in range(6) if p.get(f"item_{i}")]
        players.append({
            "slot": p.get("player_slot"),
            "team": "radiant" if p.get("isRadiant") else "dire",
            "player": p.get("personaname") or p.get("name") or f"slot_{p.get('player_slot')}",
            "hero": hero,
            "level": p.get("level"),
            "kills": p.get("kills"), "deaths": p.get("deaths"), "assists": p.get("assists"),
            "last_hits": p.get("last_hits"), "denies": p.get("denies"),
            "gpm": p.get("gold_per_min"), "xpm": p.get("xp_per_min"),
            "net_worth": p.get("net_worth"), "hero_damage": p.get("hero_damage"),
            "tower_damage": p.get("tower_damage"), "final_items": inv,
        })
    timeline = []
    # deaths: kills_log on the killer side gives time + victim hero
    by_slot = {p.get("player_slot"): p for p in match.get("players", [])}
    for p in match.get("players", []):
        hero = heroes.get(p.get("hero_id"), f"hero_{p.get('hero_id')}")
        for k in p.get("kills_log") or []:
            timeline.append({"time": k.get("time"), "type": "kill", "field": "players[].kills_log",
                             "text": f"{hero} killed {heroes.get(k.get('key'), k.get('key'))}"})
        for k in p.get("deaths_log") or []:
            timeline.append({"time": k.get("time"), "type": "death", "field": "players[].deaths_log",
                             "text": f"{hero} died"})
    for o in match.get("objectives") or []:
        typ = (o.get("type") or "").replace("CHAT_MESSAGE_", "").lower()
        if typ in ("firstblood", "courier_lost", "roshan_killed", "building_kill", "aegis_picked_up", "glyph_used"):
            timeline.append({"time": o.get("time"), "type": typ, "field": "objectives",
                             "text": f"{typ} team={o.get('team')} key={o.get('key')} value={o.get('value')}"})
    # biggest net-worth swings per team from the gold advantage series
    adv = match.get("radiant_gold_adv") or []
    swings = []
    for i in range(1, len(adv)):
        d = adv[i] - adv[i - 1]
        if abs(d) >= 2000:
            swings.append({"time": i * 60, "type": "gold_swing", "field": "radiant_gold_adv",
                           "text": f"radiant gold advantage moved {adv[i - 1]} -> {adv[i]} ({d:+d}) in one minute"})
    # item timings for each player's first 6 purchases (12 rows kept in the facts)
    purchases = []
    for p in match.get("players", []):
        hero = heroes.get(p.get("hero_id"), f"hero_{p.get('hero_id')}")
        for item in (p.get("purchase_log") or [])[:6]:
            purchases.append({"time": item.get("time"), "type": "purchase", "field": "players[].purchase_log",
                              "hero": hero, "text": f"{hero} bought {items.get(item.get('key'), item.get('key'))}"})
    mem_rows = _memory_rows(memory_events or [], items)
    timeline.extend(mem_rows)
    timeline.sort(key=lambda r: (r.get("time") is None, r.get("time") or 0))
    facts = {
        "match_id": match.get("match_id"), "duration_s": match.get("duration"),
        "radiant_win": match.get("radiant_win"), "game_mode": match.get("game_mode"),
        "lobby_type": match.get("lobby_type"), "players": players,
        "timeline": timeline[:40], "gold_swings": swings[:10], "purchases": purchases[:12],
    }
    if memory_events:
        facts["memory_events"] = len(memory_events)
        facts["memory_source"] = "memory:events.jsonl"
    return facts


SYSTEM = (
    "You review a Dota 2 match from the JSON facts provided. Use ONLY names and numbers that appear in "
    "the facts. Every claim must cite the data field or timeline entry it comes from, in square brackets, "
    "e.g. [players[0].deaths_log] or [timeline:time=95]. Reply with four sections: "
    "What went well (2 bullets), Three mistakes (3 bullets, each with a timestamp mm:ss and the field), "
    "Three things to practise (3 bullets), and What the data cannot show (1 bullet). "
    "Every number you write (gold, net worth, K/D/A, last hits, times) must appear verbatim in the JSON "
    "facts; do not compute differences, sums, averages or percentages. "
    "Never mention a hero, item or number that is not in the facts. "
    "Write every ordinary English word in lowercase, even at the start of a sentence, heading or bullet; "
    "capitalise only hero, item and player names exactly as they appear in the facts.")


def make_review(router: Router, facts: dict, task_id: str = "dota-review") -> tuple[str, bool, list[str]]:
    msgs = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": json.dumps(facts)}]
    text = ""
    for attempt in range(2):
        res = router.call("strategy", msgs, task_id=task_id, label="match review" if attempt == 0 else "match review (retry)",
                          max_tokens=3500, reasoning_effort="low")
        text = res.text.strip()
        if text:
            break
    if not text:
        return "", False, ["empty reply"]
    strings, numbers = allowed_from(facts)
    ok, bad = validate_text(text, strings, numbers)
    return text, ok, bad


def render_markdown(review: str, facts: dict, ok: bool, bad: list[str], served: str = "") -> str:
    lines = [f"# Match review {facts['match_id']}", "",
             f"Generated by Nexus Auto (`auto`, served `{served or 'n/a'}`) from the OpenDota match JSON "
             f"saved as `samples/match_{facts['match_id']}.json`. Duration {fmt_time(facts['duration_s'])}. "
             f"Radiant won: {facts['radiant_win']}. Validator: {'passed' if ok else 'REJECTED ' + str(bad[:5])}."
             + (f" Joined with {facts.get('memory_events')} game-memory events from `memory:events.jsonl`."
                if facts.get("memory_events") else ""), "",
             "## Facts (built in code)", "",
             "| player | hero | K/D/A | LH/DN | GPM/XPM | net worth |", "| --- | --- | --- | --- | --- | --- |"]
    for p in facts["players"]:
        lines.append(f"| {p['player']} | {p['hero']} | {p['kills']}/{p['deaths']}/{p['assists']} | "
                     f"{p['last_hits']}/{p['denies']} | {p['gpm']}/{p['xpm']} | {p['net_worth']} |")
    lines += ["", "## Timeline (first 20 rows)", "", "| time | type | field | text |", "| --- | --- | --- | --- |"]
    for r in facts["timeline"][:20]:
        lines.append(f"| {fmt_time(r['time'])} | {r['type']} | `{r['field']}` | {r['text']} |")
    lines += ["", "## Review", "", review if ok else "_Review rejected by the fact validator; not shown._", ""]
    return "\n".join(lines)


def main() -> int:
    from ..env import load_dotenv
    load_dotenv()
    parser = argparse.ArgumentParser()
    parser.add_argument("--match", default=str(SAMPLES / "match_9149377385.json"))
    parser.add_argument("--out", default=None)
    parser.add_argument("--memory-events", default=None,
                        help="events.jsonl from game memory (default: runs/dota/<match_id>/events.jsonl if it exists)")
    args = parser.parse_args()
    match = json.loads(Path(args.match).read_text(encoding="utf-8"))
    heroes, items = load_names()
    mem_events = None
    mem_path = (Path(args.memory_events) if args.memory_events else
                memory_mod.memory_path(memory_mod.RUNS_DOTA, match.get("match_id")))
    if mem_path and (mem_path.is_file() or mem_path.is_dir()):
        mem_events = memory_mod.load_events(mem_path)
    facts = build_timeline(match, heroes, items, memory_events=mem_events)
    led = Ledger(ROOT / "runs" / "dota_review.jsonl", machine="strategist")
    router = Router(led)
    review, ok, bad = make_review(router, facts)
    served = ""
    rows = led.path.read_text(encoding="utf-8").splitlines() if led.path.exists() else []
    if rows:
        served = json.loads(rows[-1]).get("served_model") or ""
    out = Path(args.out) if args.out else ROOT / "docs" / "figures" / f"match_review_{facts['match_id']}.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_markdown(review, facts, ok, bad, served), encoding="utf-8")
    print(f"review written to {out} (validator: {'passed' if ok else 'REJECTED ' + str(bad[:8])})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
