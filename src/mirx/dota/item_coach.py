"""S-P6 (P5, built on the laptop for the Spark, simulator only): the item coach for Morphling mid, by
phase and by lane opponent.

Data: fetched once from the public OpenDota interface and kept under src/mirx/dota/data/ with the
date fetched (manifest.json): /heroes/10/itemPopularity (start, early, mid, late game, counted from
professional games), /heroes/10/matchups, /benchmarks?hero_id=10 and up to 20 parsed professional
matches with Morphling. Personal fields (personaname, account_id) are stripped.

Live, the coach knows the phase from the game clock (before the horn; 0 to 10 minutes; 10 to 15
minutes), Franco's gold and items from the game state, and the enemy mid from the team feed or from
Franco saying it. A tip may name only an item from the phase list or the sampled purchases that he
does not already own, with its cost from samples/items.json; it may say he can afford it only when
his gold covers the cost. Every tip is checked by validate_item_tip; a rejected tip is dropped.
The lane opponent facts are the opponent's row from samples/heroes.json and the counts from sampled
games against that hero when there are at least 3: reasoning over hero facts and N sampled games,
not a statistics table.
"""

from __future__ import annotations

import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = Path(__file__).resolve().parent / "data"
SAMPLES = ROOT / "samples"
EXTRA_ITEMS = {"town_portal_scroll": {"id": 999, "dname": "Town Portal Scroll", "cost": 100},
               "tango": {"dname": "Tango", "cost": 90}, "branches": {"dname": "Iron Branch", "cost": 55},
               "bottle": {"dname": "Bottle", "cost": 675}, "power_treads": {"dname": "Power Treads", "cost": 1400},
               "magic_wand": {"dname": "Magic Wand", "cost": 460},
               "dragon_lance": {"dname": "Dragon Lance", "cost": 2000}}
MIN_OPPONENT_GAMES = 3
TIP_INTERVAL_S = 20.0

SYSTEM = (
    "You are a Dota 2 item coach for Morphling in the middle lane in the first 15 minutes of a match. "
    "Use ONLY the facts in the JSON: the phase, the allowed items (with cost), the items already owned, "
    "his gold, whether he can afford the next item, his last hits against the sampled medians, and the "
    "enemy mid facts (a hero row and N sampled games). Reply with ONE short tip (max 22 words), plain "
    "text. You may name only an item from allowed_items that is not in owned. Say he can afford an item "
    "only if it is listed in can_afford. Silence is better than a repeat: if nothing useful is in the "
    "facts, reply: nothing")


def _load(name: str, default):
    p = DATA / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - no data: empty
        return default


def item_table() -> dict[str, dict]:
    """key -> {id, dname, cost} from samples/items.json plus the few not listed there."""
    table: dict[str, dict] = {}
    try:
        items = json.loads((SAMPLES / "items.json").read_text(encoding="utf-8"))
        for key, v in items.items():
            if isinstance(v, dict):
                table[key] = {"id": v.get("id"), "dname": v.get("dname", key), "cost": v.get("cost")}
    except Exception:  # noqa: BLE001
        pass
    for key, v in EXTRA_ITEMS.items():
        table.setdefault(key, {}).update(v)
        table[key]["cost"] = table[key].get("cost") or v["cost"]
        table[key]["dname"] = table[key].get("dname") or v["dname"]
    return table


def by_id() -> dict[str, str]:
    return {str(v.get("id")): k for k, v in item_table().items() if v.get("id") is not None}


def phase_lists() -> dict[str, list[tuple[str, int]]]:
    """Phase -> [(item key, professional-game count)] from itemPopularity (the first 10 minutes are early)."""
    pop = _load("item_popularity_10.json", {})
    ids = by_id()
    out = {}
    for phase, key in (("start", "start_game_items"), ("early_0_10", "early_game_items"),
                       ("mid_10_15", "mid_game_items")):
        rows = []
        for item_id, count in (pop.get(key) or {}).items():
            k = ids.get(str(item_id))
            if k:
                rows.append((k, int(count)))
        out[phase] = sorted(rows, key=lambda r: -r[1])
    return out


def phase_for(clock: float) -> str:
    if clock < 0:
        return "start"
    return "early_0_10" if clock < 600 else "mid_10_15"


def hero_names() -> dict[int, str]:
    try:
        heroes = json.loads((SAMPLES / "heroes.json").read_text(encoding="utf-8"))
        return {int(h["id"]): h.get("localized_name", h.get("name")) for h in heroes}
    except Exception:  # noqa: BLE001
        return {}


def hero_rows() -> dict[int, dict]:
    try:
        heroes = json.loads((SAMPLES / "heroes.json").read_text(encoding="utf-8"))
        return {int(h["id"]): h for h in heroes}
    except Exception:  # noqa: BLE001
        return {}


def sampled_games() -> tuple[list[dict], bool]:
    """The fetched professional matches with Morphling: purchases in the first 15 minutes, last hits
    at 5 and 10 minutes, level at 10, and the enemy mid hero. Mid games are used when the sample has
    any (lane_role 2); otherwise every Morphling game is pooled and `mid_only` is False."""
    manifest = _load("manifest.json", {})
    names = hero_names()
    allg, midg = [], []
    for mid in manifest.get("match_ids") or []:
        m = _load(f"matches/{mid}.json", None)
        if not isinstance(m, dict):
            continue
        me = next((p for p in m.get("players") or [] if p.get("hero_id") == 10), None)
        if not me:
            continue
        enemy = next((p for p in m.get("players") or []
                      if p.get("lane_role") == 2 and p.get("hero_id") != 10
                      and p.get("isRadiant") != me.get("isRadiant")), None)
        lh = me.get("lh_t") or []
        lv = me.get("level_t") or []
        g = {
            "match_id": mid,
            "lane_role": me.get("lane_role"),
            "enemy_mid_id": enemy.get("hero_id") if enemy else None,
            "enemy_mid": names.get(enemy.get("hero_id")) if enemy else None,
            "purchases": [{"t": int(p.get("time") or 0), "item": p.get("key")}
                          for p in me.get("purchase_log") or [] if int(p.get("time") or 0) <= 900],
            "lh5": lh[4] if len(lh) > 4 else None,
            "lh10": lh[9] if len(lh) > 9 else None,
            "level10": lv[9] if len(lv) > 9 else None,
        }
        allg.append(g)
        if me.get("lane_role") == 2:
            midg.append(g)
    return (midg, True) if midg else (allg, False)


def mid_games() -> list[dict]:
    return sampled_games()[0]


def sample_summary() -> dict:
    """Counts made in code from the mid games: N beside every number; by enemy mid when N >= 3."""
    games, mid_only = sampled_games()

    def agg(gs):
        buys: dict[str, int] = {}
        for g in gs:
            for p in g["purchases"]:
                if p["item"]:
                    buys[p["item"]] = buys.get(p["item"], 0) + 1
        return {
            "n": len(gs),
            "purchases": sorted(buys.items(), key=lambda r: -r[1])[:8],
            "lh5_median": statistics.median([g["lh5"] for g in gs if g["lh5"] is not None]) if any(g["lh5"] is not None for g in gs) else None,
            "lh10_median": statistics.median([g["lh10"] for g in gs if g["lh10"] is not None]) if any(g["lh10"] is not None for g in gs) else None,
            "level10_median": statistics.median([g["level10"] for g in gs if g["level10"] is not None]) if any(g["level10"] is not None for g in gs) else None,
        }

    by_opp: dict[int, list[dict]] = {}
    for g in games:
        if g["enemy_mid_id"] is not None:
            by_opp.setdefault(g["enemy_mid_id"], []).append(g)
    grouped = {k: agg(v) for k, v in by_opp.items() if len(v) >= MIN_OPPONENT_GAMES}
    return {"pooled": agg(games), "by_enemy_mid": grouped, "games": len(games), "mid_only": mid_only,
            "min_opponent_games": MIN_OPPONENT_GAMES}


def live_facts(clock: float, gold: int, owned: list[str], opponent_id: int | None = None,
               last_hits: int | None = None, health_frac: float | None = None,
               summary: dict | None = None) -> dict:
    """Facts handed to `auto`: phase list + sampled purchases, owned, gold, can_afford, medians, opponent."""
    table = item_table()
    phase = phase_for(clock)
    summary = summary if summary is not None else sample_summary()
    lists = phase_lists()
    allowed: dict[str, dict] = {}
    for k, count in lists.get(phase, []):
        allowed[k] = {"name": table.get(k, {}).get("dname", k), "cost": table.get(k, {}).get("cost"),
                      "professional_games": count}
    for k, count in summary["pooled"]["purchases"]:
        allowed.setdefault(k, {"name": table.get(k, {}).get("dname", k), "cost": table.get(k, {}).get("cost"),
                               "sampled_games": count})
    owned_keys = [o.replace("item_", "") for o in owned if o and o != "item_none"]
    for k in owned_keys:
        allowed.pop(k, None)
    can_afford = [k for k, v in allowed.items() if v.get("cost") is not None and gold >= v["cost"]]
    facts = {
        "clock_s": int(clock), "phase": phase, "gold": int(gold), "owned": owned_keys,
        "allowed_items": allowed, "can_afford": can_afford,
        "last_hits": last_hits,
        "lh5_median": summary["pooled"]["lh5_median"], "lh10_median": summary["pooled"]["lh10_median"],
        "level10_median": summary["pooled"]["level10_median"],
        "sampled_mid_games_N": summary["pooled"]["n"],
        "health_frac": health_frac,
        "sampled_games_scope": ("Morphling mid games" if summary.get("mid_only") else
                                "all Morphling games in the 60 fetched pro matches (none were mid)"),
        "label": f"reasoning over hero facts and N={summary['pooled']['n']} sampled games, not a statistics table",
    }
    if opponent_id is not None:
        row = hero_rows().get(int(opponent_id))
        if row:
            facts["enemy_mid"] = {"hero": row.get("localized_name"), "primary_attr": row.get("primary_attr"),
                                  "attack_type": row.get("attack_type"), "roles": row.get("roles"),
                                  "base_str": row.get("base_str"), "base_agi": row.get("base_agi"),
                                  "base_int": row.get("base_int")}
            g = summary["by_enemy_mid"].get(int(opponent_id))
            facts["enemy_mid_sampled_games"] = ({"N": g["n"], "lh5_median": g["lh5_median"],
                                                 "lh10_median": g["lh10_median"]} if g else None)
    return facts


def _mentioned(text: str, table: dict[str, dict]) -> list[str]:
    low = " " + re.sub(r"[^a-z0-9]+", " ", (text or "").lower()) + " "
    hits = []
    for key, v in table.items():
        dname = " " + re.sub(r"[^a-z0-9]+", " ", str(v.get("dname") or key).lower()).strip() + " "
        kkey = " " + key.replace("_", " ") + " "
        if dname.strip() and dname in low or kkey.strip() and kkey in low:
            hits.append(key)
    return sorted(set(hits))


def validate_item_tip(text: str, facts: dict) -> tuple[bool, list[str]]:
    """An item outside the allowed list is rejected; an owned item is never suggested; 'affordable' never
    fires below the cost."""
    t = (text or "").strip()
    if not t or t.lower() == "nothing":
        return False, ["nothing said"]
    table = item_table()
    allowed = facts.get("allowed_items") or {}
    owned = set(facts.get("owned") or [])
    gold = int(facts.get("gold") or 0)
    bad = []
    hits = _mentioned(t, table)
    for k in hits:
        if k in owned:
            bad.append(f"owned item suggested: {k}")
        elif k not in allowed:
            bad.append(f"item not in the allowed lists: {k}")
    low = t.lower()
    if re.search(r"\b(afford|affordable|can buy|enough gold|buy it now|can get it now)\b", low):
        for k in hits:
            cost = (allowed.get(k) or table.get(k, {})).get("cost")
            if cost is not None and gold < cost:
                bad.append(f"affordable below cost: {k} costs {cost}, gold {gold}")
        if not hits and not any(k in (facts.get("can_afford") or []) for k in hits):
            if not facts.get("can_afford"):
                bad.append("affordable claim with nothing affordable")
    return (len(bad) == 0), bad


def coach_tip(router, facts: dict, *, task_id: str | None = None) -> dict:
    """One `auto` call (kind strategy) -> validated tip, or rejected (dropped, counted)."""
    import time
    t0 = time.perf_counter()
    out = {"accepted": False, "tip": None, "bad": [], "ms": 0, "tokens": 0, "cost": 0.0, "served": ""}
    try:
        res = router.call("strategy", [{"role": "system", "content": SYSTEM},
                                       {"role": "user", "content": json.dumps(facts, default=str)[:6000]}],
                          task_id=task_id, label="item tip", max_tokens=1200, reasoning_effort="low")
    except Exception as exc:  # noqa: BLE001
        out["bad"] = [type(exc).__name__]
        out["ms"] = int((time.perf_counter() - t0) * 1000)
        return out
    out["ms"] = int((time.perf_counter() - t0) * 1000)
    out["tokens"] = (res.prompt_tokens or 0) + (res.completion_tokens or 0)
    out["cost"] = res.cost_usd or 0.0
    out["served"] = res.served_model or ""
    text = " ".join((res.text or "").split())
    ok, bad = validate_item_tip(text, facts)
    if ok:
        out["accepted"], out["tip"] = True, text
    else:
        out["bad"] = bad
    return out
