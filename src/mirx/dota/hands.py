"""Rung 0 fast hands: the decisions, with no input code in it.

In: the newest game-state post, the team table, the creep feed from our bot script, the plan
(skill order, build parts, intent) and the mode ("off" | "assist" | "full").
Out: a list of actions, each a plain dict:
    {"kind": "key", "key": "q"}
    {"kind": "combo", "keys": ["ctrl", "q"]}
    {"kind": "world", "wx": <map x>, "wy": <map y>, "button": 3}     move order on the map
    {"kind": "buy", "item": "item_boots", "name": "Boots of Speed"}
No model call and no picture sits between a trigger and its action. Input (X11, calibration,
the hands thread) lives in live.py and agents/linux_dota.py, not here.

Rules (docs/fleet/planner/TO_SPARK.md, S-04 and S-05):
- The hands act only while the team feed from our own bot script is fresh (checked in live.py).
- Skills (0a): the trigger is the hero's level rising; one point per level; Morphling's paired
  abilities morph_agi/morph_str share one level and are counted once.
- Items (0b): the next part of the build order he does not own, when gold covers its price.
- Lane (0c): last hit an enemy creep the game says dies to one hit (kill_now) inside reach;
  step back when hurt; otherwise stand behind our wave. Never stand under an enemy tower.
- Never repeat an order just to raise a count.
"""

from __future__ import annotations

import json
from pathlib import Path

MODE_OFF, MODE_ASSIST, MODE_FULL = "off", "assist", "full"
MODES = (MODE_OFF, MODE_ASSIST, MODE_FULL)

LOW_HP = 0.35                 # pull back under this health fraction
SHIFT_ENEMY_NEAR = 900        # a visible enemy hero within this distance counts as "near"
SHIFT_TOWER = 1100            # enemy tower radius that counts as "under their tower"
# S-28 kills
WAVEFORM_RANGE = 700
KILL_BURST_FRAC = 0.90        # go when their hp is under this share of my burst
KILL_SECOND_ENEMY = 900       # abort when a second enemy hero is this close to the target
KILL_ABORT_HP = 0.30
KILL_STR_HP = 0.40
# Waveform damage by level: NOT in docs/DOTA_MORPH_ABILITIES.md (the fetched OpenDota entry has no
# damage field) and no other source in the repo; verify against the current patch before relying on it.
WAVEFORM_DMG = {1: 100, 2: 175, 3: 250, 4: 325}
ADAPTIVE_BASE = {1: 50, 2: 70, 3: 90, 4: 110}   # OpenDota constants: damage_base per level
# S-28 jungle (own side camps; never the enemy jungle before level 8)
JUNGLE_CAMPS = {"radiant": [(-4000.0, -1500.0), (-3500.0, -2500.0), (-2500.0, -3500.0), (-1500.0, -4200.0)],
                "dire": [(4000.0, 1500.0), (3500.0, 2500.0), (2500.0, 3500.0), (1500.0, 4200.0)]}
# S-41 switches: the two rules the public deaths imply, each behind its own switch (offline test only)
SWITCHES = {"a_strength_on_first_damage": True, "b_two_enemies_no_waveform": True}
REACH_MARGIN = 150            # a creep is in reach inside attack_range + this
STEP_BACK = 550               # how far behind himself he steps out
ATTACK_COOLDOWN = 0.85        # seconds between two attack clicks (at most)
PAIR = {"morphling_morph_agi": "morphling_morph", "morphling_morph_str": "morphling_morph"}
FOUNTAIN = {"radiant": (-7104.0, -6088.0), "dire": (7104.0, 6088.0)}


def clock_now(post: dict) -> float:
    try:
        return float(((post.get("map") or {}).get("clock_time")) or 0)
    except (TypeError, ValueError):
        return 0.0


def h_x_y(feed: dict) -> tuple[float | None, float | None]:
    h = (feed or {}).get("hero") or {}
    return h.get("x"), h.get("y")


def canonical_ability(name: str | None) -> str:
    n = str(name or "")
    return PAIR.get(n, n)


def ability_levels(post: dict) -> dict[str, int]:
    """Ability name (pairs merged) -> level from the post's abilities block."""
    out: dict[str, int] = {}
    for a in (post.get("abilities") or {}).values():
        if not isinstance(a, dict):
            continue
        name = canonical_ability(a.get("name"))
        if not name:
            continue
        try:
            lvl = int(a.get("level") or 0)
        except (TypeError, ValueError):
            lvl = 0
        if lvl > out.get(name, 0):
            out[name] = lvl
    return out


def item_names(post: dict) -> set[str]:
    out = set()
    for v in (post.get("items") or {}).values():
        if isinstance(v, dict) and v.get("name") and v.get("name") not in ("empty", "item_none"):
            out.add(str(v["name"]))
    return out


def skill_actions(post: dict, skill_order: list[str], bindings: dict, owed: int,
                  skip: set | None = None) -> tuple[list[dict], int]:
    """Spend owed skill points along skill_order. Returns (actions, still_owed). Abilities in
    `skip` (a learn that did not take) are passed over for the next one in the order."""
    if owed <= 0 or not skill_order:
        return [], owed
    levels = ability_levels(post)
    keys = bindings.get("ability_keys") or {}          # canonical ability name -> key
    learn = bindings.get("learn_ability")              # e.g. "ctrl+alt+space", or None
    ctrl = bindings.get("ctrl_key") or "ctrl"
    # how many entries of the order are already leveled
    have = {k: v for k, v in levels.items() if v > 0}
    spent_entries = 0
    remaining: list[str] = []
    for entry in skill_order:
        c = canonical_ability(entry)
        if have.get(c, 0) > 0:
            have[c] -= 1
            spent_entries += 1
        else:
            remaining.append(c)
    actions: list[dict] = []
    for name in remaining:
        if owed <= 0:
            break
        if skip and name in skip:
            continue
        key = keys.get(name)
        if not key:
            break                                     # bindings not learned yet: do not guess
        if learn:
            actions.append({"kind": "key", "key": learn})
            actions.append({"kind": "key", "key": key, "ability": name})
        else:
            actions.append({"kind": "combo", "keys": [ctrl, key], "ability": name})
        owed -= 1
    return actions, owed


def buy_action(post: dict, build_parts: list[dict]) -> dict | None:
    """0b: the next part of the build order he does not own, when the gold covers it.
    build_parts: [{"item": "item_boots", "name": "Boots of Speed", "cost": 500}, ...] in order."""
    owned = item_names(post)
    gold = int(((post.get("player") or {}).get("gold")) or 0)
    for part in build_parts or []:
        item = part.get("item")
        if not item or item in owned:
            continue
        cost = int(part.get("cost") or 0)
        if gold >= cost:
            return {"kind": "buy", "item": item, "name": part.get("name") or item}
        return None                                   # the next part is not affordable yet
    return None


def _dist(ax: float, ay: float, bx: float, by: float) -> float:
    return ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5


def under_enemy_tower(hx: float, hy: float, side: str, creeps: list[dict], towers: list[dict] | None,
                      radius: float = 1100) -> bool:
    """True when the hero is inside `radius` of a live enemy tower and our creeps are not there
    (never stand under the enemy tower without our wave, S-05)."""
    if not towers:
        return False
    for t in towers:
        if not isinstance(t, dict) or t.get("team") == side:
            continue
        tx, ty = t.get("x"), t.get("y")
        if not isinstance(tx, (int, float)) or not isinstance(ty, (int, float)):
            continue
        if _dist(hx, hy, tx, ty) <= radius:
            if not any(c.get("side") == "ally" and _dist(c["x"], c["y"], tx, ty) <= 800 for c in creeps):
                return True
    return False


def lane_actions(post: dict, feed: dict | None, side: str, state: dict,
                 towers: list[dict] | None = None, enemy_near: bool = False) -> list[dict]:
    """0c: last hits, stepping in and out, pulling back when hurt. `state` holds last_click_clock."""
    if not isinstance(feed, dict):
        return []
    h = feed.get("hero") or {}
    hx, hy = h.get("x"), h.get("y")
    if hx is None or hy is None:
        return []
    clock = float(feed.get("clock") or (post.get("map") or {}).get("clock_time") or 0)
    hhp, hmhp = h.get("health"), h.get("max_health")
    hp_frac = (hhp / hmhp) if (hhp is not None and hmhp) else 1.0
    rng = h.get("attack_range") or 500
    creeps = feed.get("creeps") or []
    enemies = [c for c in creeps if c.get("side") == "enemy"]
    allies = [c for c in creeps if c.get("side") == "ally"]
    fx, fy = FOUNTAIN.get(side, FOUNTAIN["radiant"])

    def away(dist: float) -> dict:
        dx, dy = fx - hx, fy - hy
        d = (dx * dx + dy * dy) ** 0.5 or 1.0
        return {"kind": "walk", "wx": hx + dx / d * dist, "wy": hy + dy / d * dist}

    # never stand under an enemy tower without our wave: step back out (at most every 3 s)
    if under_enemy_tower(hx, hy, side, creeps, towers):
        lastb = state.get("last_tower_back")
        if lastb is None or clock - lastb >= 3.0:
            state["last_tower_back"] = clock
            return [away(STEP_BACK)]
        return []

    # S-19 lead: fire when the creep's health is at or under my damage plus what it is losing
    # over the swing (attack point + distance / projectile speed)
    dmg = h.get("attack_damage") or 50
    ap = h.get("attack_point") or 0.3
    proj = h.get("projectile_speed") or 900

    def impact_time(c):
        return ap + _dist(hx, hy, c["x"], c["y"]) / max(1.0, proj)

    def lead_ok(c):
        dps = max(0.0, float(c.get("dps") or 0.0))
        return c["health"] <= dmg + dps * impact_time(c)

    # S-26: low health stops trades and stepping forward, not last hits. A ranged swing from max
    # range is allowed at any health when no enemy hero is within 900 (and the tower rule passed).
    low = hp_frac < LOW_HP or (hp_frac < 0.50 and enemy_near)
    allow_clicks = (not enemy_near) or (not low)   # low + enemy near: no swing; healthy or safe: swing
    reach = rng + (REACH_MARGIN if not low else 0)

    # last hit: the creep the lead rule says my hit lands on, inside reach, off cooldown
    killable = [c for c in enemies if lead_ok(c) and _dist(hx, hy, c["x"], c["y"]) <= reach]
    if killable and allow_clicks:
        target = min(killable, key=lambda c: c["health"])
        last = state.get("last_click_clock")
        if last is not None and clock - last < ATTACK_COOLDOWN:
            return []
        state["last_click_clock"] = clock
        return [{"kind": "click_creep", "wx": target["x"], "wy": target["y"],
                 "health": target["health"], "pred": round(target["health"] - float(target.get("dps") or 0) * impact_time(target), 1)}]

    # denies (S-20): our creep under half health that my hit would kill; an enemy last hit wins
    deniable = [c for c in allies if c.get("max_health") and c["health"] < 0.5 * c["max_health"]
                and lead_ok(c) and _dist(hx, hy, c["x"], c["y"]) <= reach]
    if deniable and allow_clicks:
        target = min(deniable, key=lambda c: c["health"])
        last = state.get("last_deny_clock")
        if last is not None and clock - last < ATTACK_COOLDOWN:
            return []
        state["last_deny_clock"] = clock
        return [{"kind": "deny_creep", "wx": target["x"], "wy": target["y"],
                 "health": target["health"], "pred": round(target["health"] - float(target.get("dps") or 0) * impact_time(target), 1)}]

    if low:
        # under 30% with nothing left to use: walk to the fountain (full mode only)
        if hp_frac < 0.30 and _dist(hx, hy, fx, fy) > 400:
            lastf = state.get("last_fountain_clock")
            if lastf is None or clock - lastf >= 8.0:
                state["last_fountain_clock"] = clock
                return [{"kind": "walk", "wx": fx, "wy": fy}]
        return []
    if hp_frac < 0.50:
        # hurt with no last hit due: never step forward; when no enemy hero is near, walk to the
        # fountain to heal (9156419026 stood at 43-50% hp for minutes with creeps 900 away)
        if not enemy_near and _dist(hx, hy, fx, fy) > 400:
            lastf = state.get("last_fountain_clock")
            if lastf is None or clock - lastf >= 8.0:
                state["last_fountain_clock"] = clock
                return [{"kind": "walk", "wx": fx, "wy": fy}]
        return []
    # S-29 point 4: stop following the wave past the river. Stand behind our front creep; never
    # further than the river line toward their tower unless a kill is on; hold at the river.
    sign = 1.0 if side == "radiant" else -1.0
    river_hold = (-500.0, -500.0) if side == "radiant" else (500.0, 500.0)
    if (hx + hy) * sign > 300:                  # he is past the river: walk back to the hold point
        lastb = state.get("last_river_clock")
        if lastb is None or clock - lastb >= 3.0:
            state["last_river_clock"] = clock
            return [{"kind": "walk", "wx": river_hold[0], "wy": river_hold[1]}]
        return []
    # stand right (S-19 point 4): no attack-move; stay inside range of the lowest enemy creep,
    # walk toward it when it is out of reach, otherwise hold position and wait for the lead
    if enemies:
        low = min(enemies, key=lambda c: c["health"])
        if (low["x"] + low["y"]) * sign > 300:
            return []                           # the creep is past the river: last hit from range only
        if _dist(hx, hy, low["x"], low["y"]) > rng + 150:
            lastw = state.get("last_walk_clock")
            if lastw is None or clock - lastw >= 3.0:
                state["last_walk_clock"] = clock
                return [{"kind": "walk", "wx": low["x"], "wy": low["y"]}]
        return []
    if not enemies:
        state["stepped"] = False
        # no creep in reach: walk toward the mid lane (0,0) when he is far from it (at most every 8 s)
        lastw = state.get("last_walk_clock")
        if _dist(hx, hy, 0.0, 0.0) > 2500 and (lastw is None or clock - lastw >= 8.0):
            state["last_walk_clock"] = clock
            return [{"kind": "walk", "wx": 0.0, "wy": 0.0}]
    return []


# Morphling mid skill order up to level 12 (Attribute Shift = morph, counted once). The sampled
# OpenDota games behind item_coach carry no ability_upgrades_arr, so this is a fixed starting order,
# shown on the page; talents (10) are skipped by the order and left to a later cycle.
DEFAULT_SKILL_ORDER = ["morphling_waveform", "morphling_morph_agi", "morphling_waveform",
                       "morphling_adaptive_strike_agi", "morphling_waveform", "morphling_replicate",
                       "morphling_waveform", "morphling_adaptive_strike_agi",
                       "morphling_adaptive_strike_agi", "morphling_adaptive_strike_agi",
                       "morphling_replicate", "morphling_morph_agi"]


def default_build_parts() -> list[dict]:
    """The lane build from item_coach.build_order: starting items, then the cheapest parts of the
    first early item (Power Treads: Boots, Gloves, Band of Elvenskin)."""
    try:
        from .item_coach import build_order
        start = [p for p in build_order("start") if p["key"] in ("tango", "branches", "faerie_fire", "circlet")]
        early = [p for p in build_order("early_0_10") if p["key"] in ("boots", "gloves", "boots_of_elves")]
        return [{"item": f"item_{p['key']}", "name": p["name"], "cost": int(p["cost"])} for p in start + early]
    except Exception:  # noqa: BLE001
        return []


def buy_events(name: str, bindings: dict, shop_open: bool = False) -> list[dict]:
    """0b, way 2 (keyboard only): open the shop, type the item name into the focused search box
    (Shop Search Gets Focus On Open is on), Enter buys the first result, close the shop. When the
    shop is already open (confirmed by a local pixel read) the leading Tab is left out, so the
    shop is not toggled shut and the letters never fall on the game's hotkeys."""
    shop = bindings.get("shop_toggle") or "tab"
    # Escape first closes any chat box or stray panel; the shop is opened only when the pixel read
    # says it is closed; the search box is clicked at its cached spot so the letters cannot fall
    # on the game's hotkeys or the chat (match 9156261958 typed into chat and paused the game)
    ev: list[dict] = []
    if not shop_open:
        # only when the shop is closed: clear any chat box, then open the shop
        ev += [{"key": "escape"}, {"wait_ms": 120}, {"key": "escape"}, {"wait_ms": 150},
               {"key": shop}, {"wait_ms": 450}]
    # the shop is open: never send Escape first (it would close the shop and the letters would
    # become hotkeys: the 'p' of "boots of speed" paused the game in match 9156261958)
    ev += [{"click": [1320, 55], "button": 1}, {"wait_ms": 150}]
    for ch in str(name).lower():
        if ch.isalnum() or ch == " ":
            ev.append({"key": ch})
    # two Escapes close the shop (or a chat box that an unfocused Enter may have opened); no
    # trailing Tab, which would re-open the shop after an Escape
    ev += [{"wait_ms": 200}, {"key": "enter"}, {"wait_ms": 120}, {"key": "escape"}, {"wait_ms": 120},
           {"key": "escape"}]
    return ev


def camera_lock_events(console_open: bool = False) -> list[dict]:
    """Console command that keeps the camera on the hero (verified in match 9156123833: the hero
    stayed centred while walking). Sent at the start of a match and after a respawn.
    With console_open=True the console is already open and confirmed by a pixel read, so the
    leading Escape + backslash toggle is left out (it would close the console first)."""
    if console_open:
        ev: list[dict] = []
    else:
        ev = [{"key": "escape"}, {"wait_ms": 120}, {"key": "\\"}, {"wait_ms": 300}]
    ev += [{"key": ch} for ch in "dota_camera_lock 1"]
    ev += [{"key": "enter"}, {"wait_ms": 150}, {"key": "\\"}]
    return ev


def load_bindings(path: str | Path | None) -> dict:
    """Real key bindings from the controls pass (runs/dota/controls.json). Empty when not learned."""
    if path is None:
        return {}
    p = Path(path)
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


class Hands:
    """Stateful decisions for one match: mode, owed skill points, the last action. No input code."""

    def __init__(self, mode: str = MODE_OFF, bindings: dict | None = None,
                 skill_order: list[str] | None = None, build_parts: list[dict] | None = None,
                 side: str = "radiant"):
        self.mode = mode if mode in MODES else MODE_OFF
        self.bindings = dict(bindings or {})
        self.skill_order = list(skill_order or [])
        self.build_parts = list(build_parts or [])
        self.side = side
        self.last_level: int | None = None
        self.owed = 0
        self._skill_wait = 0
        self.skill_tries: list[dict] = []          # {"ability", "before", "at"} waiting to show up
        self.skill_failed: dict[str, int] = {}     # ability -> learns that did not take
        self.skill_log: list[str] = []
        self.lane_state: dict = {}
        self.bought: list[str] = []
        self.landed: set[str] = set()             # items seen in `items` after a buy: never re-bought
        self.shift_mode: str | None = None        # "str" | "agi": Attribute Shift direction sent
        self._heal_at = 0.0
        self.shift_seconds: dict[str, float] = {"agi": 0.0, "str": 0.0, "none": 0.0}
        self._last_clock: float | None = None
        self.kill: dict | None = None             # active kill attempt: target, until, x, y, est, their_hp
        self.kills: list[dict] = []               # finished attempts (target, est, their_hp, result, clock)
        self._hp_hist: list[tuple[float, float]] = []   # (wall time, hp_frac) for the 2 s damage read
        self._threat_until = 0.0                  # S-29 hysteresis: back to agility 2 s after a threat
        self.last_rung = "none"                   # S-33: which ladder rung fired last tick
        self.switches = dict(SWITCHES)            # S-41 rule switches
        self.gave_up: set[str] = set()            # parts the rescue could not buy: not retried again
        self.buy_sent_at: dict[str, float] = {}
        self.buy_tries: dict[str, int] = {}
        self.buy_retry_s = 3.0
        self.stuck: dict | None = None            # the rescue path's trigger (kind, item/ability)
        self.hero_name: str | None = None
        self._owed_since: float | None = None
        self.walked_to_mid = False                # the horn walk to mid is sent once

    def clear_stuck(self) -> None:
        self.stuck = None

    def set_mode(self, mode: str) -> bool:
        if mode not in MODES:
            return False
        self.mode = mode
        return True

    def step(self, post: dict, feed: dict | None, rows: list[dict] | None = None,
             towers: list[dict] | None = None) -> list[dict]:
        """One decision pass on the newest post. Returns actions to send now (possibly empty)."""
        if self.mode == MODE_OFF or not isinstance(post, dict):
            return []
        hero = post.get("hero") or {}
        if not hero.get("alive", True):
            return []
        # the skill order and item plan are Morphling's: another hero (a mis-picked lobby) gets no
        # skill or buy actions, so the hands never press keys for the wrong hero
        hname = str(hero.get("name") or "")
        self.hero_name = hname
        if hname and hname != "npc_dota_hero_morphling":
            self.stuck = None
            return []
        actions: list[dict] = []
        # 0a skills: one point per level; points owed = hero level minus the levels the abilities
        # block already shows along the skill order (paired morph abilities counted once)
        try:
            level = int(hero.get("level") or 0)
        except (TypeError, ValueError):
            level = 0
        if level > 0:
            levels = ability_levels(post)
            # a learn that has not shown up within a second did not take: try the next ability
            import time as _t0
            nowt = _t0.time()
            for tr in list(self.skill_tries):
                if levels.get(tr["ability"], 0) > tr["before"]:
                    self.skill_tries.remove(tr)
                    self.skill_failed.pop(tr["ability"], None)
                elif nowt - tr["at"] >= 1.0:
                    self.skill_tries.remove(tr)
                    self.skill_failed[tr["ability"]] = self.skill_failed.get(tr["ability"], 0) + 1
                    self.skill_log.append(f"learn {tr['ability']} did not take; next in the order")
                    self._skill_wait = 0
            order_c = [canonical_ability(e) for e in self.skill_order]
            spent = sum(min(levels.get(c, 0), order_c.count(c)) for c in set(order_c)) if order_c else 0
            target = max(0, level - spent)
            if self._skill_wait > 0:
                self._skill_wait -= 1
            elif target > self.owed:
                self.owed = target
            if self.owed > 0:
                if self._owed_since is None:
                    self._owed_since = nowt
                elif nowt - self._owed_since > 3.0 and self.stuck is None and self._skill_wait == 0 \
                        and not self.skill_tries:
                    nxt = next((canonical_ability(e) for e in self.skill_order
                                if canonical_ability(e) not in self.skill_failed), None)
                    self.stuck = {"kind": "skill", "ability": nxt, "owed": self.owed}
            else:
                self._owed_since = None
            if self.owed > 0 and not self.skill_tries:
                skip = {a for a, n in self.skill_failed.items() if n >= 1}
                acts, left = skill_actions(post, self.skill_order, self.bindings, self.owed, skip=skip)
                if acts:
                    actions.extend(acts)
                    self.owed = left
                    self._skill_wait = 3             # let the next few posts show the new levels
                    for a in acts:
                        if a.get("ability"):
                            self.skill_tries.append({"ability": canonical_ability(a["ability"]),
                                                     "before": levels.get(canonical_ability(a["ability"]), 0),
                                                     "at": nowt})
            self.last_level = level
        # 0b items: one try per item; if the item has not shown up buy_retry_s later, try again
        # (a buy sent before the horn or while a panel had focus is lost, not done)
        import time as _t
        # never re-buy a part that has landed in `items` this match (Faerie Fire and Tango are
        # consumables and vanish from `items` when used: buying them again every post was a loop,
        # S-13). A buy that has not landed is retried after 3 s.
        owned_now = item_names(post)
        for it in self.bought:
            if it in owned_now:
                self.landed.add(it)
        parts = [p for p in self.build_parts if p.get("item") not in self.landed
                 and p.get("item") not in self.gave_up]
        # the keyboard shop path needs the in-game HUD: before the horn the shop does not open
        # with Tab (the strategy screen is up and the letters would be hotkeys), so buys wait
        # until clock >= 0
        buy = buy_action(post, parts) if clock_now(post) >= 0 else None
        if buy is not None:
            sent = self.buy_sent_at.get(buy["item"])
            if sent is None or _t.time() - sent >= self.buy_retry_s:
                tries = self.buy_tries.get(buy["item"], 0)
                if tries >= 2 and self.stuck is None:
                    self.stuck = {"kind": "buy", "item": buy["item"], "name": buy.get("name")}
                else:
                    self.buy_sent_at[buy["item"]] = _t.time()
                    self.buy_tries[buy["item"]] = tries + 1
                    if buy["item"] not in self.bought:
                        self.bought.append(buy["item"])
                    actions.append(buy)
        # Morphling Attribute Shift on D (agility) and F (strength): shift toward strength when
        # health is low or an enemy hero is on him, toward agility while safe (S-17)
        levels = ability_levels(post)
        hx, hy = hero.get("xpos"), hero.get("ypos")
        hhp, hmhp = hero.get("health"), hero.get("max_health")
        hp_frac = (hhp / hmhp) if (isinstance(hhp, (int, float)) and hmhp) else 1.0
        enemy_side = "dire" if self.side == "radiant" else "radiant"
        near = False
        if isinstance(hx, (int, float)) and isinstance(hy, (int, float)):
            for r in rows or []:
                if r.get("team") != enemy_side or not r.get("visible", True):
                    continue
                rx, ry = r.get("x"), r.get("y")
                if isinstance(rx, (int, float)) and isinstance(ry, (int, float)) \
                        and _dist(hx, hy, rx, ry) <= SHIFT_ENEMY_NEAR:
                    near = True
                    break
        # S-26 heal: Faerie Fire under 25% health with an enemy hero near (self-use item key)
        import time as _th
        if hp_frac < 0.25 and near and "item_faerie_fire" in item_names(post) \
                and _th.time() - self._heal_at >= 5.0:
            for slot, v in (post.get("items") or {}).items():
                if isinstance(v, dict) and v.get("name") == "item_faerie_fire":
                    key = (self.bindings.get("items") or {}).get(str(slot))
                    if key:
                        self._heal_at = _th.time()
                        actions.append({"kind": "heal", "how": "faerie_fire", "key": key,
                                        "hp": hhp, "hp_frac": round(hp_frac, 3)})
                    break
        # S-28 shift loop: safe (no enemy hero within 1200, not under their tower, hp > 60%):
        # agility; threatened (enemy within 900, under their tower, hp < 50%): strength; else keep
        clock = clock_now(post)
        if self._last_clock is not None and clock > self._last_clock and clock - self._last_clock < 5.0:
            self.shift_seconds[self.shift_mode or "none"] += clock - self._last_clock
        self._last_clock = clock
        enemy_dmin = None
        for r in rows or []:
            if r.get("team") != enemy_side or not r.get("visible", True):
                continue
            rx, ry = r.get("x"), r.get("y")
            if isinstance(rx, (int, float)) and isinstance(ry, (int, float)) and isinstance(hx, (int, float)):
                d = _dist(hx, hy, rx, ry)
                enemy_dmin = d if enemy_dmin is None else min(enemy_dmin, d)
        under_tower = False
        if isinstance(hx, (int, float)) and isinstance(hy, (int, float)):
            for t in towers or []:
                if t.get("team") != enemy_side:
                    continue
                tx, ty = t.get("x"), t.get("y")
                if isinstance(tx, (int, float)) and isinstance(ty, (int, float)) and _dist(hx, hy, tx, ty) <= SHIFT_TOWER:
                    under_tower = True
                    break
        # S-29: threat = being hurt, not distance. Strength only when hp < 45%, or lost > 15% of
        # max health in the last 2 s, or an enemy hero is inside 450 with our wave gone, or two
        # enemy heroes are within 1200, or under their tower. Otherwise agility is held.
        import time as _ts
        nowt = _ts.time()
        self._hp_hist.append((nowt, hp_frac))
        self._hp_hist = [(t, f) for (t, f) in self._hp_hist if nowt - t <= 2.5]
        lost2 = max(0.0, self._hp_hist[0][1] - hp_frac) if self._hp_hist else 0.0
        enemies_near = []
        for r in rows or []:
            if r.get("team") != enemy_side or not r.get("visible", True):
                continue
            rx, ry = r.get("x"), r.get("y")
            if isinstance(rx, (int, float)) and isinstance(ry, (int, float)) and isinstance(hx, (int, float)) \
                    and r.get("alive", True):
                enemies_near.append(_dist(hx, hy, rx, ry))
        our_wave = any(c.get("side") == "ally" and isinstance(hx, (int, float))
                       and _dist(hx, hy, c["x"], c["y"]) <= 600 for c in ((feed or {}).get("creeps") or []))
        close_enemy = any(d <= 450 for d in enemies_near)
        two_enemies = len([d for d in enemies_near if d <= 1200]) >= 2
        first_damage = lost2 > 0.15 and self.switches.get("a_strength_on_first_damage", True)
        threatened = (hp_frac < 0.45 or first_damage or under_tower or two_enemies
                      or (close_enemy and not our_wave))
        if threatened:
            self._threat_until = nowt + 2.0
        if levels.get("morphling_morph", 0) > 0:
            if threatened:
                want = "str"
            elif self.shift_mode is None or (hp_frac > 0.55 and nowt >= self._threat_until):
                want = "agi"                    # safe: hold agility, never sit at none
            else:
                want = None                     # hysteresis: hold strength until 2 s clear and hp > 55%
            if want is not None and want != self.shift_mode:
                keys = self.bindings.get("ability_keys") or {}
                key = keys.get("morphling_morph_str" if want == "str" else "morphling_morph_agi")
                if key:
                    self.shift_mode = want
                    actions.append({"kind": "shift", "shift": want, "key": key,
                                    "hp": hhp, "enemy_d": None if enemy_dmin is None else int(enemy_dmin)})
        # S-41 (b): two enemy heroes in range with Waveform on cooldown -> walk back to the tower
        # instead of last-hitting
        if self.mode == MODE_FULL and self.switches.get("b_two_enemies_no_waveform", True) \
                and isinstance(hx, (int, float)) and isinstance(hy, (int, float)):
            near2 = 0
            for r in rows or []:
                if r.get("team") == enemy_side and r.get("visible", True) and r.get("alive", True):
                    rx, ry = r.get("x"), r.get("y")
                    if isinstance(rx, (int, float)) and isinstance(ry, (int, float)) and _dist(hx, hy, rx, ry) <= 1200:
                        near2 += 1
            wf_cd = 0
            for a in (post.get("abilities") or {}).values():
                if isinstance(a, dict) and a.get("name") == "morphling_waveform":
                    wf_cd = a.get("cooldown") or 0
            if near2 >= 2 and wf_cd > 0:
                fx, fy = FOUNTAIN.get(self.side, FOUNTAIN["radiant"])
                self.last_rung = "leave"
                return actions + [{"kind": "walk", "wx": fx, "wy": fy}]
        # S-28 kills (full mode): burst = Waveform + Adaptive Strike (agi) + 3 attacks at current damage
        if self.mode == MODE_FULL and isinstance(hx, (int, float)) and isinstance(hy, (int, float)):
            vis_enemies = []
            for r in rows or []:
                if r.get("team") != enemy_side or not r.get("visible", True):
                    continue
                rx, ry = r.get("x"), r.get("y")
                if isinstance(rx, (int, float)) and isinstance(ry, (int, float)) and r.get("alive", True):
                    vis_enemies.append(r)
            if self.kill is not None:
                k = self.kill
                tgt = next((r for r in vis_enemies if r.get("hero") == k["target"]), None)
                others = [r for r in vis_enemies if r.get("hero") != k["target"]
                          and _dist(r["x"], r["y"], k["x"], k["y"]) <= KILL_SECOND_ENEMY]
                if tgt is None:
                    self.kills.append({**{kk: k[kk] for kk in ("target", "est", "their_hp", "clock")}, "result": "target gone"})
                    self.kill = None
                elif hp_frac < KILL_ABORT_HP or others or clock > k["until"]:
                    self.kills.append({**{kk: k[kk] for kk in ("target", "est", "their_hp", "clock")},
                                       "result": ("hp low" if hp_frac < KILL_ABORT_HP else ("second hero" if others else "timeout"))})
                    self.kill = None
                    actions.append({"kind": "wave_away"})
                else:
                    self.kill["x"], self.kill["y"] = tgt["x"], tgt["y"]
                    actions.append({"kind": "attack_hero", "wx": tgt["x"], "wy": tgt["y"], "hero": k["target"]})
                return actions
            if not threatened or (hp_frac >= KILL_STR_HP):
                wf_lvl = levels.get("morphling_waveform", 0)
                ad_lvl = levels.get("morphling_adaptive_strike_agi", 0)
                # S-36 step 2: burst from the ability numbers (docs/DOTA_MORPH_ABILITIES.md):
                # Waveform + Adaptive Strike agility form (base 50/70/90/110 + agility * 0.5..2.5
                # by level; agility taken from the post when present, else damage as a proxy) + 3 attacks
                agi = hero.get("agility")
                if not isinstance(agi, (int, float)):
                    agi = max(0.0, (hero.get("attack_damage") or 60) - 15.0)
                mult = {1: 1.0, 2: 1.5, 3: 2.0, 4: 2.5}.get(ad_lvl, 0.0)
                adaptive = (ADAPTIVE_BASE.get(ad_lvl, 0) + float(agi) * mult) if ad_lvl > 0 else 0
                burst = WAVEFORM_DMG.get(wf_lvl, 0) + adaptive + 3 * (hero.get("attack_damage") or 60)
                mana = hero.get("mana")
                # Waveform 115 (docs/DOTA_MORPH_ABILITIES.md:10) + Adaptive Strike 40/50/60/70 (:20)
                mana_need = 115 + ({1: 40, 2: 50, 3: 60, 4: 70}.get(ad_lvl, 0) if ad_lvl > 0 else 0)
                if isinstance(mana, (int, float)) and mana < mana_need:
                    burst = 0.0                       # not enough mana for Waveform + Adaptive
                keys = self.bindings.get("ability_keys") or {}
                wkey, akey = keys.get("morphling_waveform"), keys.get("morphling_adaptive_strike_agi")
                if wkey and akey and wf_lvl > 0:
                    for r in vis_enemies:
                        d = _dist(hx, hy, r["x"], r["y"])
                        if d > WAVEFORM_RANGE:
                            continue
                        thp = r.get("health") or 0
                        if thp > KILL_BURST_FRAC * burst:
                            continue
                        # their tower covers them? (within 1100 of a live enemy tower)
                        covered = any(t.get("team") == enemy_side and isinstance(t.get("x"), (int, float))
                                      and _dist(r["x"], r["y"], t["x"], t["y"]) <= SHIFT_TOWER for t in (towers or []))
                        if covered and not (int(hero.get("level") or 0) >= 6 and hp_frac > 0.70):
                            continue
                        if any(o is not r and _dist(o["x"], o["y"], r["x"], r["y"]) <= KILL_SECOND_ENEMY for o in vis_enemies):
                            continue
                        if hp_frac < KILL_ABORT_HP:
                            continue
                        self.kill = {"target": r.get("hero"), "until": clock + 6.0, "x": r["x"], "y": r["y"],
                                     "est": burst, "their_hp": thp, "clock": clock}
                        return actions + [{"kind": "kill", "target": r.get("hero"), "wx": r["x"], "wy": r["y"],
                                           "wave_key": wkey, "adapt_key": akey, "est": burst, "their_hp": thp}]
        # S-33 one ladder (top wins): dead -> leave -> heal -> kill -> last hit/deny -> harass ->
        # position. The position rung: before 7:00 ALWAYS the lane hold point (our side of the
        # river); after 7:00 jungle only when the mid wave is dead/pushed, hp > 60% and safe, and
        # back to lane when the next wave is due.
        if self.mode == MODE_FULL and feed is not None and isinstance(hx, (int, float)) and isinstance(hy, (int, float)):
            lane_creeps = [c for c in feed.get("creeps", []) if c.get("side") == "enemy"
                           and _dist(hx, hy, c["x"], c["y"]) <= 900]
            fx, fy = FOUNTAIN.get(self.side, FOUNTAIN["radiant"])
            sign = 1.0 if self.side == "radiant" else -1.0
            hold = (-500.0, -500.0) if self.side == "radiant" else (500.0, 500.0)
            self.last_rung = "position"
            if not lane_creeps:
                if hp_frac <= 0.60 and (enemy_dmin is None or enemy_dmin > 1200) and _dist(hx, hy, fx, fy) > 400:
                    lastf = self.lane_state.get("last_fountain_clock")
                    if lastf is None or clock - lastf >= 8.0:
                        self.lane_state["last_fountain_clock"] = clock
                        self.last_rung = "heal"
                        return actions + [{"kind": "walk", "wx": fx, "wy": fy}]
                    return actions
                # before 7:00: hold at the mid hold point on our side of the river, never the jungle
                if clock < 420.0:
                    if _dist(hx, hy, hold[0], hold[1]) > 800:
                        lastw = self.lane_state.get("last_midwalk_clock")
                        if lastw is None or clock - lastw >= 8.0:
                            self.lane_state["last_midwalk_clock"] = clock
                            return actions + [{"kind": "walk", "wx": hold[0], "wy": hold[1]}]
                    return actions
                # after 7:00: own camp only when safe and healthy. At/near a camp: hold (do not
                # bounce between the camp and the far-from-mid rule); far from mid elsewhere: back
                # to mid.
                camps_all = JUNGLE_CAMPS.get(self.side, JUNGLE_CAMPS["radiant"])
                if min(_dist(hx, hy, c[0], c[1]) for c in camps_all) <= 700:
                    return actions
                if _dist(hx, hy, 0.0, 0.0) > 2500:
                    if (enemy_dmin is None or enemy_dmin > 1200) and hp_frac > 0.50:
                        lastw = self.lane_state.get("last_midwalk_clock")
                        if lastw is None or clock - lastw >= 8.0:
                            self.lane_state["last_midwalk_clock"] = clock
                            return actions + [{"kind": "walk", "wx": 0.0, "wy": 0.0}]
                    return actions
                if hp_frac > 0.60 and (enemy_dmin is None or enemy_dmin > 1500) and not under_tower:
                    camps = JUNGLE_CAMPS.get(self.side, JUNGLE_CAMPS["radiant"])
                    camp = min(camps, key=lambda c: _dist(hx, hy, c[0], c[1]))
                    if _dist(hx, hy, camp[0], camp[1]) > 500:
                        lastj = self.lane_state.get("last_jungle_clock")
                        if lastj is None or clock - lastj >= 6.0:
                            self.lane_state["last_jungle_clock"] = clock
                            self.last_rung = "jungle"
                            return actions + [{"kind": "walk", "wx": camp[0], "wy": camp[1], "jungle": True}]
                    return actions
                return actions
        # 0c lane (full mode only: assist leaves the mouse to the player)
        if self.mode == MODE_FULL:
            hx, hy = (h_x_y(feed) if feed else (None, None))
            if not self.walked_to_mid and clock_now(post) >= 0 and hx is not None:
                fx, fy = FOUNTAIN.get(self.side, FOUNTAIN["radiant"])
                if _dist(hx, hy, fx, fy) < 1600:
                    self.walked_to_mid = True
                    actions.append({"kind": "walk", "wx": 0.0, "wy": 0.0})    # mid at the horn
            actions.extend(lane_actions(post, feed, self.side, self.lane_state, towers=towers,
                                        enemy_near=near))
        return actions
