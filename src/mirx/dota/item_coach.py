"""S-P6 (P5, built on the laptop for the Spark, simulator only): the item coach for Morphling mid, by
phase and by lane opponent.

Data: fetched once from the public OpenDota interface and kept under src/mirx/dota/data/ with the
date fetched (manifest.json): /heroes/10/itemPopularity (start, early, mid, late game, counted from
professional games), /heroes/10/matchups, /benchmarks?hero_id=10 and up to 20 parsed professional
matches with Morphling. Personal fields (personaname, account_id) are stripped.

Live, the coach knows the phase from the game clock (before the horn; 0 to 10 minutes; 10 to 15
minutes), Franco's gold and items from the game state, and the enemy mid from the team feed or from
Franco saying it.

P6 point 6: one build order a phase, made from the data: items bought in that phase by at least 20%
of the sampled games, ranked by the share of games; a component whose finished item is also in any
phase list is folded into that finished item. A tip is about the next item on that phase's order
that he does not own (or one of its components), and says what it builds into. Being affordable is
not a reason by itself: ItemTipTracker fires on the next item changing or on gold crossing the cost
of the next item or one of its components, and the same item is not suggested twice unless his gold
fell below its cost and came back. The item named must be the item that caused the tip, with its
cost from samples/items.json; it may say he can afford it only when his gold covers the cost. Every
tip is checked by validate_item_tip; a rejected tip is dropped. The lane opponent is named only when
the facts hold a reason from at least 3 sampled games against that hero (reasoning over hero facts
and N sampled games, not a statistics table); otherwise the opponent is left out.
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
MIN_BUILD_SHARE = 0.20
PHASES = ("start", "early_0_10", "mid_10_15")
TIP_INTERVAL_S = 20.0

SYSTEM = (
    "You are a Dota 2 item coach for Morphling in the middle lane in the first 15 minutes of a match. "
    "Use ONLY the facts in the JSON: the phase, the build_order for this phase (items ranked by the "
    "share of sampled games that bought them, with counts), next_item, allowed_items (with cost), the "
    "items already owned, his gold, can_afford, cause and cause_item, his last hits against the sampled "
    "medians, and the enemy mid facts only when present. Reply with ONE short tip (max 22 words), plain "
    "text, speaking to him as 'you'. Name the item that caused the tip (cause_item) or, when cause_item "
    "is a component, name it and say what it builds into (cause_builds_into). You may name only an item "
    "from allowed_items (which already leaves out owned items and anything in already_suggested). Use the word afford only for "
    "an item listed in can_afford (gold >= its cost); if the cause item costs more than his gold, say "
    "to save for it, never that he can afford it. You may name an item in builds_into_ok only as what "
    "an item builds into. For a low-health, missing or last-hit cause, still speak about the next item "
    "or one of its components. If enemy_mid is absent, do not name any opponent hero. Silence is better "
    "than a repeat: if nothing useful is in the facts, reply: nothing")


def _load(name: str, default):
    p = DATA / name
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - no data: empty
        return default


def _raw_items() -> dict[str, dict]:
    try:
        items = json.loads((SAMPLES / "items.json").read_text(encoding="utf-8"))
        return items if isinstance(items, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def item_table() -> dict[str, dict]:
    """key -> {id, dname, cost, components} from samples/items.json plus the few not listed there."""
    table: dict[str, dict] = {}
    for key, v in _raw_items().items():
        if isinstance(v, dict):
            table[key] = {"id": v.get("id"), "dname": v.get("dname", key), "cost": v.get("cost"),
                          "components": list(v.get("components") or [])}
    for key, v in EXTRA_ITEMS.items():
        table.setdefault(key, {}).update(v)
        table[key].setdefault("components", [])
        table[key]["cost"] = table[key].get("cost") or v["cost"]
        table[key]["dname"] = table[key].get("dname") or v["dname"]
    return table


def parents_of(key: str) -> list[str]:
    """Finished items that build from `key` (from samples/items.json components)."""
    return sorted(ik for ik, v in _raw_items().items()
                  if key in (v.get("components") or []) and ik in item_table())


def components_of(key: str) -> list[str]:
    """Distinct component keys of `key` (in the item table), in order."""
    out: list[str] = []
    for c in (item_table().get(key) or {}).get("components") or []:
        if c in item_table() and c not in out:
            out.append(c)
    return out


def hero_id_by_name(name: str | None) -> int | None:
    """`npc_dota_hero_lina` (or a localized name) -> hero id, from samples/heroes.json."""
    if not name:
        return None
    low = str(name).strip().lower()
    try:
        heroes = json.loads((SAMPLES / "heroes.json").read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None
    for h in heroes:
        if low in (str(h.get("name", "")).lower(), str(h.get("localized_name", "")).lower()):
            return int(h["id"])
    return None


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


def _in_phase(t: int, phase: str) -> bool:
    if phase == "start":
        return t <= 0
    if phase == "early_0_10":
        return 0 < t <= 600
    return 600 < t <= 900


def build_orders(games: list[dict] | None = None) -> dict[str, list[dict]]:
    """P6 point 6: one build order a phase from the sampled games.

    For each phase, the share of sampled games that bought each item in that phase; items under
    MIN_BUILD_SHARE (20%) of games are left out. A component whose finished item is in any phase's
    list (from samples/items.json `components`) is folded into that finished item, so the order
    lists the items to build toward. Ranked by share (ties by key).
    """
    if games is None:
        games, _ = sampled_games()
    n = max(1, len(games))
    table = item_table()
    kept: dict[str, dict[str, int]] = {}
    for phase in PHASES:
        cnt: dict[str, int] = {}
        for g in games:
            for item in {p["item"] for p in g["purchases"] if p["item"] and _in_phase(p["t"], phase)}:
                cnt[item] = cnt.get(item, 0) + 1
        kept[phase] = {k: c for k, c in cnt.items() if c / n >= MIN_BUILD_SHARE and k in table}
    in_any = set().union(*[set(v) for v in kept.values()]) if kept else set()
    folded = {x for x in in_any if any(p in in_any for p in parents_of(x))}
    out: dict[str, list[dict]] = {}
    for phase in PHASES:
        rows = []
        for k, c in sorted(kept[phase].items(), key=lambda kv: (-kv[1], kv[0])):
            if k in folded:
                continue
            rows.append({"key": k, "name": table.get(k, {}).get("dname", k),
                         "cost": table.get(k, {}).get("cost"), "games": c, "n": len(games),
                         "share": round(c / n, 3)})
        out[phase] = rows
    return out


def next_item(phase: str, owned: list[str] | set[str], orders: dict | None = None) -> dict | None:
    """The next item on the phase's build order that he does not own (nor a component of one he owns)."""
    orders = orders if orders is not None else build_orders()
    owned = {str(o).replace("item_", "") for o in owned if o}
    for row in orders.get(phase, []):
        k = row["key"]
        if k in owned:
            continue
        if any(p in owned for p in parents_of(k)):
            continue
        return row
    return None


class ItemTipTracker:
    """When the next-item tip fires (P6 point 6).

    Fires when the next item on the build order changes (phase start, or after he finishes the last
    one), or when his gold crosses the cost of the next item or one of its unowned components.
    Being affordable is not a reason by itself: only the next item or its components are ever named.
    The same item is not suggested twice unless his gold fell below its cost and came back.
    """

    def __init__(self, orders: dict | None = None):
        self.orders = orders if orders is not None else build_orders()
        self.prev_gold: int | None = None
        self.prev_next: str | None = None
        self.prev_phase: str | None = None
        self.suggested: dict[str, dict] = {}   # key -> {"dipped": bool}

    def _allowed(self, key: str, gold: int) -> bool:
        st = self.suggested.get(key)
        if st is None:
            return True
        cost = (item_table().get(key) or {}).get("cost")
        return bool(st.get("dipped")) and cost is not None and gold >= cost

    def note(self, clock: float, gold: int, owned: list[str] | set[str]) -> tuple[str | None, str | None]:
        """Feed one second. Returns (cause, cause_item) when a tip should be asked, else (None, None)."""
        table = item_table()
        phase = phase_for(clock)
        owned_keys = {str(o).replace("item_", "") for o in owned if o and o != "item_none"}
        row = next_item(phase, owned_keys, self.orders)
        nxt = row["key"] if row else None
        comps = [c for c in components_of(nxt) if c not in owned_keys] if nxt else []
        for k, st in self.suggested.items():
            cost = (table.get(k) or {}).get("cost")
            if cost is not None and gold < cost:
                st["dipped"] = True
        cause = cause_item = None
        changed = (nxt != self.prev_next and (self.prev_next is None or self.prev_next in owned_keys
                                              or self.prev_phase != phase))
        if nxt and changed and self._allowed(nxt, gold):
            cause, cause_item = "next item", nxt
        elif nxt and self.prev_gold is not None:
            for c in [nxt] + comps:
                cost = (table.get(c) or {}).get("cost")
                if cost is not None and self.prev_gold < cost <= gold and self._allowed(c, gold):
                    cause, cause_item = "affordable", c
                    break
        if cause_item is not None:
            cost = (table.get(cause_item) or {}).get("cost")
            self.suggested[cause_item] = {"dipped": bool(cost is not None and gold < cost)}
        self.prev_gold, self.prev_next, self.prev_phase = int(gold), nxt, phase
        return cause, cause_item

    def repeat_blocked(self, gold: int, exclude: str | None = None) -> list[str]:
        """Items already suggested that may not be named again yet (gold never dipped below cost and came back)."""
        return sorted(k for k in self.suggested if k != exclude and not self._allowed(k, gold))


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
               summary: dict | None = None, cause: str | None = None,
               cause_item: str | None = None, orders: dict | None = None,
               suggested_blocked: list[str] | None = None) -> dict:
    """Facts handed to `auto`: phase build order, next item, allowed items (next item + its unowned
    components), owned, gold, can_afford, medians, cause/cause_item, and the enemy mid only when there
    are at least 3 sampled games against that hero."""
    table = item_table()
    phase = phase_for(clock)
    summary = summary if summary is not None else sample_summary()
    orders = orders if orders is not None else build_orders()
    owned_keys = [o.replace("item_", "") for o in owned if o and o not in ("item_none", "empty")]
    owned_set = set(owned_keys)
    order = orders.get(phase, [])
    nxt = next_item(phase, owned_set, orders)
    allowed: dict[str, dict] = {}
    next_info = None
    if nxt:
        nk = nxt["key"]
        next_comps = [c for c in components_of(nk) if c not in owned_set]
        next_info = {"key": nk, "name": nxt["name"], "cost": nxt["cost"],
                     "games": nxt["games"], "share": nxt["share"],
                     "components": [{"key": c, "name": table.get(c, {}).get("dname", c),
                                     "cost": table.get(c, {}).get("cost")} for c in next_comps],
                     "builds_into": [{"key": p, "name": table.get(p, {}).get("dname", p)}
                                     for p in parents_of(nk)]}
        allowed[nk] = {"name": nxt["name"], "cost": nxt["cost"], "games": nxt["games"],
                       "share": nxt["share"], "builds_into": []}
        for c in next_comps:
            allowed[c] = {"name": table.get(c, {}).get("dname", c), "cost": table.get(c, {}).get("cost"),
                          "builds_into": [nk]}
    # an item already suggested without a gold dip is not offered again
    for k in list(allowed):
        if k in set(suggested_blocked or []) and k != cause_item:
            allowed.pop(k)
    can_afford = [k for k, v in allowed.items() if v.get("cost") is not None and gold >= v["cost"]]
    cause_builds_into: list[str] = []
    if cause_item and nxt and cause_item != nxt["key"] and cause_item in components_of(nxt["key"]):
        cause_builds_into = [nxt["key"]]
    builds_into_ok = sorted(set((parents_of(nxt["key"]) if nxt else []))
                            | set(parents_of(cause_item) if cause_item else []))
    facts = {
        "clock_s": int(clock), "phase": phase, "gold": int(gold), "owned": owned_keys,
        "build_order": [{"key": r["key"], "name": r["name"], "cost": r["cost"],
                         "games": r["games"], "share": r["share"]} for r in order],
        "next_item": next_info,
        "allowed_items": allowed, "can_afford": can_afford,
        "cause": cause, "cause_item": cause_item, "cause_builds_into": cause_builds_into,
        "already_suggested": list(suggested_blocked or []),
        "builds_into_ok": builds_into_ok,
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
        g = summary["by_enemy_mid"].get(int(opponent_id))
        row = hero_rows().get(int(opponent_id))
        if g and g["n"] >= MIN_OPPONENT_GAMES and row:
            facts["enemy_mid"] = {"hero": row.get("localized_name"), "primary_attr": row.get("primary_attr"),
                                  "attack_type": row.get("attack_type"), "roles": row.get("roles"),
                                  "base_str": row.get("base_str"), "base_agi": row.get("base_agi"),
                                  "base_int": row.get("base_int")}
            facts["enemy_mid_sampled_games"] = {"N": g["n"], "lh5_median": g["lh5_median"],
                                                "lh10_median": g["lh10_median"]}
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
    """An item outside the allowed list (the next build-order item and its components) is rejected; an
    owned item is never suggested; 'affordable' never fires below the cost; the tip must name the item
    that caused it, and a component tip must say what it builds into."""
    t = (text or "").strip()
    if not t or t.lower() == "nothing":
        return False, ["nothing said"]
    table = item_table()
    allowed = facts.get("allowed_items") or {}
    owned = set(facts.get("owned") or [])
    gold = int(facts.get("gold") or 0)
    bad = []
    hits = _mentioned(t, table)
    already = set(facts.get("already_suggested") or [])
    targets = set(facts.get("builds_into_ok") or []) | set(facts.get("cause_builds_into") or [])
    for k in hits:
        if k in owned:
            bad.append(f"owned item suggested: {k}")
        elif k in targets:
            continue                     # naming what an item builds into is not a purchase suggestion
        elif k in already:
            bad.append(f"repeated item suggestion without a gold dip: {k}")
        elif k not in allowed:
            bad.append(f"item not in the allowed lists: {k}")
    cause_item = facts.get("cause_item")
    if cause_item:
        if cause_item not in hits:
            bad.append(f"tip does not name the item that caused it: {cause_item}")
        bi = facts.get("cause_builds_into") or []
        if bi and not any(k in hits for k in bi):
            bad.append("component tip does not say what it builds into: " + ",".join(bi))
    low = t.lower()
    if re.search(r"\b(afford|affordable|can buy|enough gold|buy it now|can get it now)\b", low):
        for k in hits:
            if k in targets:
                continue             # naming what an item builds into is not an affordable claim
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
