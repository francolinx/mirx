"""S-P7 (P5, simulator only): the watcher - chances and danger.

Detectors in code over the team table (S-P2 shape: one row a player, exact, every second), each
firing at most once in 30 seconds:
  1. the enemy mid unseen for 8 seconds: "<hero> missing";
  2. two or more enemies closing on him (distance falling over 3 s, inside 2,500), or side-lane
     enemies unseen for 15 seconds while he stands on the enemy side of the river: "back";
  3. an ally within 1,800 units has an enemy under 40% health in reach: "go, <ally> has <enemy> low";
  4. he is under 35% health with an enemy visible within 1,500 and no ally within 1,500: "back";
  5. on request ("who is ahead"), the scoreboard answer from the team table.

The alert line is built here, so it is on the page within the same second; an `auto` call may add
one line of why and what to do (coach.py / the live page), and if the validator rejects it the alert
stands alone. Rune and other timers live in timers.toml, marked UNVERIFIED for the current patch,
and that detector is off until the times are confirmed in the real game.
"""

from __future__ import annotations

import tomllib
from collections import deque
from pathlib import Path

HERO = "npc_dota_hero_morphling"
COOLDOWN_S = 30.0
MISSING_S = 8.0
SIDE_UNSEEN_S = 15.0
CLOSING_WINDOW_S = 3
CLOSING_RANGE = 2500
CLOSING_DROP = 100
LOW_ALLY_HP = 0.40
LOW_OWN_HP = 0.35
REACH = 1200
ALLY_NEAR = 1500
ALLY_WITH = 1800
MID_CORRIDOR = 1600       # |x - y| of a visible sighting counted as the mid lane
MID_SIGHTINGS = 2         # sightings needed before a real-feed enemy is called the enemy mid

TIMERS_FILE = Path(__file__).resolve().parent / "timers.toml"


def short(hero: str | None) -> str:
    return str(hero or "").replace("npc_dota_hero_", "").replace("_", " ").title()


def _dist(a, b) -> float:
    return ((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5


def _xy(r) -> tuple[float, float] | None:
    """(x, y) when the row carries numeric coordinates; None otherwise (a real-game feed can lack
    them). A missing position skips the position-based detectors instead of raising."""
    if not isinstance(r, dict):
        return None
    x, y = r.get("x"), r.get("y")
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return (x, y)
    return None


def load_timers(path: str | Path | None = None) -> dict:
    p = Path(path) if path else TIMERS_FILE
    try:
        return tomllib.loads(p.read_text(encoding="utf-8")).get("timers", {})
    except Exception:  # noqa: BLE001 - no file: timers off
        return {"enabled": False}


def on_enemy_side_of_river(x: float, y: float, side: str = "radiant") -> bool:
    """Approximate (same table as deaths.zone_name): the mid lane runs along x = y, the river at 0.
    For a Dire player the map is mirrored, so the answer flips."""
    if str(side).lower() == "dire":
        x, y = -x, -y
    return (x + y) > 0 and abs(x - y) <= 2400


def place_phrase(zone: str) -> str:
    """P6 point 5: name the place in words, never coordinates."""
    return {"river": "in the river", "side lane": "in the side lane", "jungle": "in the jungle",
            "own side of mid": "on your side of mid", "enemy side of mid": "on the enemy side of mid"}.get(
        zone, "on the map")


class Watcher:
    """Feed it the team table once a second; it returns the alerts that fired this second."""

    def __init__(self, cooldown_s: float = COOLDOWN_S, timers_path: str | Path | None = None):
        self.cooldown_s = float(cooldown_s)
        self.last_fired: dict[str, float] = {}
        self.history: dict[str, deque] = {}          # enemy hero -> deque[(clock, distance)]
        self.mid_sightings: dict[str, int] = {}      # enemy hero -> visible sightings near the mid diagonal
        self.timers = load_timers(timers_path)

    def _ready(self, key: str, clock: float) -> bool:
        last = self.last_fired.get(key)
        if last is not None and clock - last < self.cooldown_s:
            return False
        self.last_fired[key] = clock
        return True

    def on_table(self, clock: float, rows: list[dict], hero: str = HERO, side: str = "radiant") -> list[dict]:
        from .deaths import zone_name
        alerts: list[dict] = []
        side = str(side).lower()
        enemy_side = "dire" if side == "radiant" else "radiant"
        me = next((r for r in rows if r.get("hero") == hero and str(r.get("team", side)).lower() == side), None)
        if me is None:
            me = next((r for r in rows if r.get("hero") == hero or r.get("player_id") == 0), None)
        if me is None:
            return alerts
        if not me.get("alive", True):
            return alerts                     # P6 point 5: nothing fires while he is dead
        pos = _xy(me)
        place = place_phrase(zone_name(pos[0], pos[1], side=side)) if pos is not None else "on the map"
        enemies = [r for r in rows if r.get("team") == enemy_side]
        allies = [r for r in rows if r.get("team") == side and r is not me]
        # 1. the enemy mid unseen for 8 seconds
        enemy_mid = next((r for r in enemies if r.get("lane") == "mid"), None)
        if enemy_mid is None and enemies and not any("lane" in r for r in enemies):
            # a real feed has no lane field: the mid is the enemy seen most often near the mid lane
            # diagonal after the horn. A fogged position can sit on the diagonal by accident (match
            # 9156063804 at clock 6 named Earthshaker, who went bot, while Shadow Fiend was mid).
            for r in enemies:
                rp = _xy(r)
                if (clock >= 0 and r.get("visible", True) and rp is not None
                        and abs(rp[0] - rp[1]) <= MID_CORRIDOR):
                    self.mid_sightings[r["hero"]] = self.mid_sightings.get(r["hero"], 0) + 1
            best = max(enemies, key=lambda r: self.mid_sightings.get(r["hero"], 0))
            if self.mid_sightings.get(best["hero"], 0) >= MID_SIGHTINGS:
                enemy_mid = best
        if (enemy_mid is not None and enemy_mid.get("alive", True)
                and not enemy_mid.get("visible", True)):
            unseen_s = float(enemy_mid.get("last_seen_s") or 0.0)
            if unseen_s >= MISSING_S and self._ready("missing", clock):
                alerts.append({"t": clock, "code": "missing", "place": place,
                               "text": f"{short(enemy_mid['hero'])} missing, you are {place}"})
        # 2a. two or more enemies closing on him (distance falling over 3 s, inside 2,500)
        closing = []
        if pos is not None:
            for r in enemies:
                if not r.get("visible", True):
                    continue
                rp = _xy(r)
                if rp is None:
                    continue
                d = _dist(rp, pos)
                h = self.history.setdefault(r["hero"], deque(maxlen=CLOSING_WINDOW_S + 1))
                h.append((clock, d))
                if len(h) > CLOSING_WINDOW_S and d <= CLOSING_RANGE and h[0][1] - d >= CLOSING_DROP:
                    closing.append(r["hero"])
        if len(closing) >= 2 and self._ready("back_closing", clock):
            alerts.append({"t": clock, "code": "back_closing", "place": place,
                           "text": f"back, they are closing on you {place}"})
        # 2b. side-lane enemies unseen for 15 s while he stands on the enemy side of the river
        if pos is not None and on_enemy_side_of_river(pos[0], pos[1], side=side):
            unseen_side = [r for r in enemies if r.get("lane") not in (None, "mid", "")
                           and not r.get("visible", True) and float(r.get("last_seen_s") or 0.0) >= SIDE_UNSEEN_S]
            if unseen_side and self._ready("back_side", clock):
                alerts.append({"t": clock, "code": "back_side", "place": place,
                               "text": f"back, enemies missing, you are {place}"})
        # 3. an ally within 1,800 units has an enemy under 40% health in reach
        if pos is not None:
            for a in allies:
                ap = _xy(a)
                if not a.get("alive", True) or ap is None or _dist(ap, pos) > ALLY_WITH:
                    continue
                for e in enemies:
                    ep = _xy(e)
                    if not e.get("visible", True) or not e.get("alive", True) or ep is None:
                        continue
                    hp_frac = (e.get("health") or 0) / max(1, e.get("max_health") or 1)
                    if hp_frac < LOW_ALLY_HP and _dist(ap, ep) <= REACH:
                        key = f"go_{a['hero']}_{e['hero']}"
                        if self._ready(key, clock):
                            alerts.append({"t": clock, "code": "go", "place": place,
                                           "text": f"go, {short(a['hero'])} has {short(e['hero'])} low, you are {place}"})
        # 4. he is under 35% health with an enemy visible within 1,500 and no ally within 1,500
        if pos is not None and me.get("alive", True) and (me.get("health") or 0) < LOW_OWN_HP * max(1, me.get("max_health") or 1):
            enemy_near = any(e.get("visible", True) and _xy(e) is not None and _dist(_xy(e), pos) <= ALLY_NEAR for e in enemies)
            ally_near = any(a.get("alive", True) and _xy(a) is not None and _dist(_xy(a), pos) <= ALLY_NEAR for a in allies)
            if enemy_near and not ally_near and self._ready("back_low_hp", clock):
                alerts.append({"t": clock, "code": "back_low_hp", "place": place,
                               "text": f"back, low health, you are {place}"})
        # rune / timer detector: off until the times are confirmed in the game
        if self.timers.get("enabled"):
            for name, seconds in (self.timers.get("every_s") or {}).items():
                if clock >= seconds and clock % int(seconds) == 0 and self._ready(f"timer_{name}", clock):
                    alerts.append({"t": clock, "code": "timer", "text": f"{name} timer (UNVERIFIED)"})
        return alerts

    def who_is_ahead(self, rows: list[dict]) -> str:
        """Detector 5: the scoreboard answer from the team table."""
        rad = [r for r in rows if r.get("team") == "radiant"]
        dire = [r for r in rows if r.get("team") == "dire"]
        rw = sum(int(r.get("net_worth") or 0) for r in rad)
        dw = sum(int(r.get("net_worth") or 0) for r in dire)
        rk = sum(int(r.get("kills") or 0) for r in rad)
        dk = sum(int(r.get("kills") or 0) for r in dire)
        if abs(rw - dw) < 500:
            lead = "even"
        elif rw > dw:
            lead = f"Radiant ahead by {rw - dw} gold"
        else:
            lead = f"Dire ahead by {dw - rw} gold"
        most_dead = max(rows, key=lambda r: int(r.get("deaths") or 0)) if rows else None
        extra = f"; most deaths: {short(most_dead['hero'])} ({most_dead.get('deaths')})" if most_dead and (most_dead.get("deaths") or 0) > 0 else ""
        return f"{lead} (kills {rk}-{dk}){extra}"

EXPLAIN_SYSTEM = (
    "You are a Dota 2 watcher. The alert line is already shown to the player. Add ONE short line (max 20 words) "
    "saying why and what to do, using ONLY the heroes, items, numbers and times in the facts JSON. Speak to the "
    "player as 'you' (never the hero's name, never 'he', 'his' or 'him'). Name the place in words from the facts "
    "('place' or the zone names), never coordinates, distances or field names. Plain text, no quotes.")

_COORD_FIELDS = ("x", "y", "last_x", "last_y")


def explain_alert(router, alert: dict, rows: list[dict], *, task_id: str | None = None) -> dict:
    """S-P7: one `auto` call adds a line of why and what to do; the validator checks it against the facts.
    If it is rejected (or the call fails) the alert stands alone. Returns accepted, line, ms, tokens, cost.
    Coordinates are left out of the facts the model sees (P6 point 5: no coordinates in a sentence), so
    the validator rejects any coordinate the model invents."""
    import json
    import time
    from .death_review import wording_problems
    from .validator import allowed_from, validate_text
    from . import coach as _coach
    clean_rows = [{k: v for k, v in r.items() if k not in _COORD_FIELDS} if isinstance(r, dict) else r
                  for r in rows]
    payload = {"alert": alert, "team": clean_rows}
    # display names only for heroes that are actually in the rows (no fixed whitelist)
    extra = []
    for r in clean_rows:
        if isinstance(r, dict):
            dname = _coach.display_hero(r.get("hero"))
            if dname and dname not in extra:
                extra.append(dname)
    strings, numbers = allowed_from(payload, extra_names=extra)
    t0 = time.perf_counter()
    out = {"accepted": False, "line": None, "ms": 0, "tokens": 0, "cost": 0.0, "served": "", "bad": []}
    try:
        res = router.call("strategy", [{"role": "system", "content": EXPLAIN_SYSTEM},
                                       {"role": "user", "content": json.dumps(payload, default=str)[:6000]}],
                          task_id=task_id, label="watcher why", max_tokens=1200, reasoning_effort="low")
    except Exception as exc:  # noqa: BLE001 - the alert stands alone
        out["bad"] = [type(exc).__name__]
        out["ms"] = int((time.perf_counter() - t0) * 1000)
        return out
    out["ms"] = int((time.perf_counter() - t0) * 1000)
    out["tokens"] = (res.prompt_tokens or 0) + (res.completion_tokens or 0)
    out["cost"] = res.cost_usd or 0.0
    out["served"] = res.served_model or ""
    text = " ".join((res.text or "").split())
    if text:
        ok, bad = validate_text(text, strings, numbers)
        problems = wording_problems(text)
        bad = bad + problems
        ok = ok and not problems
        if ok:
            out["accepted"] = True
            out["line"] = text
        else:
            out["bad"] = bad
    else:
        out["bad"] = ["empty reply"]
    return out
