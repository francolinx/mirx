"""S-P8 (P5, simulator only): sampled matches, one note - why he dies.

Counts made in code from public OpenDota match JSON: the fetched professional matches with
Morphling listed in data/manifest.json (scripts/linux/dota_patterns.py takes the first --matches
of them, default 20, and switches to the player's own recent matches when DOTA_ACCOUNT_ID is set
in .env), each with the matches and times behind it. One `auto` call writes the coach's note from
the counts (top three patterns with their evidence and one habit), checked by validator.py
against the counts. Output: death_patterns.md and the /patterns page.

Public data cannot show positions second by second; games in a local lobby are not expected to be in
it. Deaths with no hero killer are counted from `killed_by` and reported apart.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from .item_coach import DATA, _load, hero_names
from .validator import allowed_from, validate_text

# cumulative XP needed for each level (level = 1 + number of thresholds passed). APPROXIMATE and
# unsourced: not fetched from OpenDota or any file in this repo; verify against the current patch
# before relying on the level counts.
LEVEL_XP = [0, 240, 640, 1160, 1760, 2440, 3200, 4000, 4800, 5600, 6400, 7200, 7800, 8400, 9000, 9400, 9800, 10200]

NOTE_SYSTEM = (
    "You are a Dota 2 coach writing a short note from death counts over several matches of the same player "
    "(Morphling). Use ONLY the heroes, numbers, match ids and minutes in the counts JSON. Reply with: the top "
    "three patterns, each one line with its evidence (N of M games, which matches, which minutes), then one "
    "line 'Habit: ...' for the next game. Plain text, at most 8 lines.")


def level_from_xp(xp: float) -> int:
    lvl = 1
    for i, need in enumerate(LEVEL_XP):
        if xp >= need:
            lvl = i + 1
    return lvl


def deaths_in_match(m: dict) -> tuple[list[dict], int]:
    """Every death of the Morphling player in one parsed match: minute, killer hero, inside a teamfight or
    not, seconds since his last purchase, his level against the enemy mid's at that minute, gold and last
    hits at that minute. Returns (deaths, deaths_with_no_hero_killer)."""
    names = hero_names()
    players = m.get("players") or []
    me = next((p for p in players if p.get("hero_id") == 10), None)
    if me is None:
        return [], 0
    hero_keys = {"npc_dota_hero_morphling", "morphling"}
    enemy_mid = next((p for p in players if p.get("lane_role") == 2 and p.get("isRadiant") != me.get("isRadiant")), None)
    fights = m.get("teamfights") or []
    purchases = sorted(int(p.get("time") or 0) for p in me.get("purchase_log") or [])
    kills_log_entries = []
    for p in players:
        if p.get("isRadiant") == me.get("isRadiant"):
            continue
        for k in p.get("kills_log") or []:
            key = str(k.get("key") or "")
            if key in hero_keys or key.replace("npc_dota_hero_", "") == "morphling":
                kills_log_entries.append({"t": int(k.get("time") or 0), "killer_id": p.get("hero_id")})
    out = []
    for e in sorted(kills_log_entries, key=lambda x: x["t"]):
        t = e["t"]
        minute = t // 60
        in_fight = any(int(f.get("start") or 0) <= t <= int(f.get("end") or 0) for f in fights)
        last_buy = max([p for p in purchases if p <= t], default=None)
        gold_t = me.get("gold_t") or []
        lh_t = me.get("lh_t") or []
        xp_t = me.get("xp_t") or []
        my_lvl = level_from_xp(xp_t[minute]) if minute < len(xp_t) else None
        em_lvl = None
        if enemy_mid and enemy_mid.get("xp_t") and minute < len(enemy_mid["xp_t"]):
            em_lvl = level_from_xp(enemy_mid["xp_t"][minute])
        out.append({
            "match_id": m.get("match_id"), "t": t, "minute": minute,
            "killer": names.get(e["killer_id"], str(e["killer_id"])),
            "killer_id": e["killer_id"],
            "in_teamfight": in_fight,
            "seconds_since_purchase": (t - last_buy) if last_buy is not None else None,
            "my_level": my_lvl, "enemy_mid_level": em_lvl,
            "gold": gold_t[minute] if minute < len(gold_t) else None,
            "last_hits": lh_t[minute] if minute < len(lh_t) else None,
        })
    total_deaths = int(me.get("deaths") or len(out))
    no_hero = max(0, total_deaths - len(out))
    return out, no_hero


def counts_from_matches(matches: list[dict]) -> dict:
    """Pattern counts made in code, each with the matches and times behind it."""
    deaths: list[dict] = []
    no_hero_total = 0
    for m in matches:
        d, nh = deaths_in_match(m)
        deaths += d
        no_hero_total += nh
    n_matches = len(matches)

    def bucket(pred):
        hits = [d for d in deaths if pred(d)]
        return {"n": len(hits), "games": len({d["match_id"] for d in hits}),
                "evidence": [{"match": d["match_id"], "minute": d["minute"], "t": d["t"]} for d in hits][:12]}

    by_killer: dict[str, int] = {}
    for d in deaths:
        by_killer[d["killer"]] = by_killer.get(d["killer"], 0) + 1
    # two deaths inside two minutes, in the same match
    close_pairs = []
    per_match: dict[int, list[dict]] = {}
    for d in deaths:
        per_match.setdefault(d["match_id"], []).append(d)
    for mid, ds in per_match.items():
        ds = sorted(ds, key=lambda x: x["t"])
        for a, b in zip(ds, ds[1:]):
            if b["t"] - a["t"] <= 120:
                close_pairs.append({"match": mid, "minutes": [a["minute"], b["minute"]]})
    counts = {
        "hero": "Morphling", "matches_N": n_matches,
        "deaths_with_hero_killer": len(deaths), "deaths_with_no_hero_killer": no_hero_total,
        "deaths_per_match": round(len(deaths) / max(1, n_matches), 2),
        "top_killers": sorted(by_killer.items(), key=lambda r: -r[1])[:5],
        "by_phase": {"0_10_min": bucket(lambda d: d["minute"] < 10),
                     "10_20_min": bucket(lambda d: 10 <= d["minute"] < 20),
                     "after_20_min": bucket(lambda d: d["minute"] >= 20)},
        "in_a_fight": bucket(lambda d: d["in_teamfight"]),
        "caught_alone": bucket(lambda d: not d["in_teamfight"]),
        "behind_in_levels": bucket(lambda d: d["my_level"] is not None and d["enemy_mid_level"] is not None
                                   and d["my_level"] < d["enemy_mid_level"]),
        "within_30s_of_buying": bucket(lambda d: d["seconds_since_purchase"] is not None and d["seconds_since_purchase"] <= 30),
        "two_deaths_in_two_minutes": {"n": len(close_pairs), "games": len({p["match"] for p in close_pairs}),
                                      "evidence": close_pairs[:12]},
        "not_available": "time spent dead and positions second by second are not in public match data",
    }
    return counts


def write_note(router, counts: dict, out_md: Path, *, task_id: str | None = None) -> dict:
    """One `auto` call writes the coach's note from the counts; validator checks it against the counts."""
    strings, numbers = allowed_from(counts, extra_names=[h for h, _ in counts.get("top_killers", [])])
    numbers |= {1.0, 2.0, 3.0, 4.0, 5.0}          # "the top three patterns", list numbers
    t0 = time.perf_counter()
    res = router.call("strategy", [{"role": "system", "content": NOTE_SYSTEM},
                                   {"role": "user", "content": json.dumps(counts, default=str)[:7000]}],
                      task_id=task_id, label="death patterns", max_tokens=2500, reasoning_effort="low")
    ms = int((time.perf_counter() - t0) * 1000)
    text = (res.text or "").strip()
    bad = []
    for line in [l for l in text.splitlines() if l.strip()]:
        ok, b = validate_text(line, strings, numbers)
        if not ok:
            bad += b
    accepted = bool(text) and not bad
    note = text if accepted else f"no note (rejected: {', '.join(bad[:5])})"
    out_md.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Death patterns: Morphling", "",
             f"Matches: {counts['matches_N']}; deaths with a hero killer: {counts['deaths_with_hero_killer']} "
             f"({counts['deaths_per_match']} a match); deaths with no hero killer: {counts['deaths_with_no_hero_killer']}.",
             "", "Counts are made in code from public match data; " + counts["not_available"] + ".", "",
             "## Coach's note (Nexus `auto`, checked against the counts)", "", note, "",
             "## Counts", "", "```json", json.dumps(counts, indent=1)[:4000], "```", ""]
    out_md.write_text("\n".join(lines), encoding="utf-8")
    return {"accepted": accepted, "note": note, "bad": bad, "ms": ms,
            "tokens": (res.prompt_tokens or 0) + (res.completion_tokens or 0),
            "cost": res.cost_usd, "served": res.served_model}
