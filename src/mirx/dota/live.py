"""P7: one live match object, fed by every post to /gsi and every table to /team.

For each new second of the game clock while a match is on it builds one sample in the shape
`gsi_sim.morphling_mid_samples()` yields and appends the recorder line to
`runs/dota/<match>/samples.jsonl`. Deaths, purchases and ability uses are worked out from the posts
(the game sends no events). When a death window closes (5 s of game clock after the death) a
background worker computes the window and facts (deaths.py), asks `auto` for the review
(death_review.py), writes deaths/<n>.json and reviews.json and renders deaths.html. The watcher runs
on every recorded second; the item coach runs at most once in 20 s. No model call ever runs on a
request thread. With no bot feed the team table is his own row from the post alone and the facts say
enemy positions are not available.
"""

from __future__ import annotations

import json
import queue
import threading
import time
from pathlib import Path

from . import deaths as deaths_mod
from . import recorder as rec_mod
from .death_page import render_deaths_html
from .death_review import review_window
from .item_coach import coach_tip, hero_id_for, live_facts, sample_summary
from .hands import (FOUNTAIN as _FOUNTAIN, Hands, MODE_OFF, MODES, ability_levels, buy_events,
                    camera_lock_events, canonical_ability, item_names, load_bindings)
from .screen_map import world_to_minimap


def deaths_mod_fountain(side: str) -> tuple[float, float]:
    return _FOUNTAIN.get(str(side).lower(), _FOUNTAIN["radiant"])
from .blackbox import BlackBox
from .rescue import Rescue
from .deaths import NEAR_AT_DEATH
from .watcher import Watcher, explain_alert

ROOT = Path(__file__).resolve().parents[3]
LIVE_STATES = ("DOTA_GAMERULES_STATE_PRE_GAME", "DOTA_GAMERULES_STATE_GAME_IN_PROGRESS")
COACH_INTERVAL_S = 20.0
FEED_FRESH_S = 5.0

TEAM_FIELDS = {
    "player_id": int, "team": str, "hero": str, "bot": bool, "human": bool, "alive": bool, "level": int,
    "kills": int, "deaths": int, "assists": int, "x": int, "y": int, "health": int, "max_health": int,
    "net_worth": int, "visible": bool, "last_seen_s": float, "last_x": int, "last_y": int, "lane": str,
}


def player_id_from_slot(slot) -> int:
    """Bot/team-table player_id (0-9) from the GSI player_slot (0-4 radiant, 128-132 dire).

    The game's GSI posts use player_slot 128..132 for Dire, while the bot script's team table uses
    player_id 0..9 (Dire 5..9). Values already in 0..9 (tests, some feeds) pass through."""
    try:
        s = int(slot)
    except (TypeError, ValueError):
        return 0
    if 0 <= s <= 9:
        return s
    if 128 <= s <= 132:
        return s - 128 + 5
    return s % 128 if s >= 128 else 0


def clean_team_row(row: dict) -> dict:
    """Keep the known fields with checked types; drop unknown fields."""
    out: dict = {}
    for key, typ in TEAM_FIELDS.items():
        if key not in row:
            continue
        v = row.get(key)
        if v is None:
            out[key] = None
            continue
        try:
            if typ is bool:
                if isinstance(v, bool):
                    out[key] = v
                elif isinstance(v, (int, float)):
                    out[key] = bool(v)
                elif isinstance(v, str):
                    out[key] = v.strip().lower() in ("true", "1", "yes")
            elif typ is int:
                out[key] = int(v) if not isinstance(v, bool) else None
            elif typ is float:
                out[key] = float(v) if not isinstance(v, bool) else None
            else:
                out[key] = str(v)[:64]
        except (TypeError, ValueError):
            continue
    items = row.get("items")
    if isinstance(items, list):
        kept = [str(i)[:48] for i in items[:8] if isinstance(i, str) and str(i).startswith("item_")]
        if kept:
            out["items"] = kept
    if out.get("team") not in ("radiant", "dire"):
        out.pop("team", None)
    if isinstance(out.get("net_worth"), int) and out["net_worth"] < 0:
        out.pop("net_worth")                       # GetNetWorth() returns -1 for enemy units: unknown
    return out


def merge_team_tables(tables: dict[str, list[dict]], side: str | None = None) -> list[dict]:
    """Merge the team tables posted by bots on both teams. Each team's own table carries complete
    ally stats (x, y, health, max_health, net_worth); its rows for the other team are the enemy
    view (visible / last_seen). Keep the own-team row for every player and take the visibility
    fields for the enemy team from our own side's table when it is present."""
    tables = {k: v for k, v in (tables or {}).items() if isinstance(v, list)}
    if not tables:
        return []
    if set(tables) <= {"unknown"}:
        return [dict(r) for r in tables.get("unknown", []) if isinstance(r, dict)]
    own_rows: dict = {}      # pid -> row posted by a bot on that row's own team
    views: dict = {}         # pid -> {poster: row}
    for poster, rows in tables.items():
        for r in rows:
            if not isinstance(r, dict) or r.get("player_id") is None:
                continue
            pid = r.get("player_id")
            views.setdefault(pid, {})[poster] = dict(r)
            if poster in ("radiant", "dire") and r.get("team") == poster:
                own_rows[pid] = dict(r)
    side = side if side in ("radiant", "dire") else None
    vis_keys = ("visible", "last_seen_s", "last_x", "last_y")
    merged = []
    for pid in sorted(views):
        own = own_rows.get(pid)
        by_poster = views[pid]
        if own is not None:
            row = own
        else:
            row = by_poster.get(side) or next(iter(by_poster.values()))
        team = row.get("team")
        if side is not None and team == side:
            row["visible"] = True                       # our own heroes are always visible to us
        else:
            enemy_view = by_poster.get(side) if side is not None else None
            if enemy_view is not None and enemy_view is not row:
                for k in vis_keys:
                    if k in enemy_view:
                        row[k] = enemy_view[k]
        merged.append(row)
    return merged


def make_dota_sender(gap_ms: float = 20.0):
    """Sender for the hands (rung 0): attaches to the running Dota 2 window and sends each burst
    through one X11 handle. Off unless MIRX_DOTA_LOCAL_LOBBY=1 (the Dota target flag). Raises
    RuntimeError when the flag is off or the window is not there; the hands record the reason."""
    state: dict = {"target": None, "tried": 0.0}

    def send(events: list[dict]) -> int:
        import os
        import time as _t
        if os.environ.get("MIRX_DOTA_LOCAL_LOBBY") != "1":
            raise RuntimeError("Dota target flag off (MIRX_DOTA_LOCAL_LOBBY=1)")
        t = state["target"]
        if t is None or _t.time() - state["tried"] > 5.0:
            state["tried"] = _t.time()
            from mirx.agents import linux_dota as ld
            w = ld.find_dota_window()
            if w is None:
                raise RuntimeError("Dota 2 window not found; open Dota 2 in a local lobby and keep its "
                                   "window visible, then retry")
            t = ld.DotaTarget(xid=w["xid"], pid=w["pid"], x=w["x"], y=w["y"], w=w["w"], h=w["h"],
                              wm_class=str(w.get("wm_class") or ""))
            state["target"] = t
        return t.burst(events, gap_ms=gap_ms)

    return send


class LiveMatch:
    """The live match: samples, deaths, cards, alerts and the item tip. `router` may be None (no reviews)."""

    def __init__(self, router=None, led=None, root: str | Path | None = None, memory=None,
                 watcher: Watcher | None = None, reviewer=None, hands_sender=None,
                 hands_bindings_path: str | Path | None = None, skill_order=None, build_parts=None,
                 hands_capture=None, calibration_path: str | Path | None = None,
                 window_key: str = "1600x900"):
        self.router, self.led = router, led
        self.root = Path(root) if root else ROOT / "runs" / "dota"
        self.memory = memory
        self.watcher = watcher or Watcher()
        self.reviewer = reviewer or (lambda window, facts: review_window(self.router, window, facts,
                                                                          task_id="dota-live"))
        self.lock = threading.RLock()
        self.match_id: str | None = None
        self.match_dir: Path | None = None
        self.samples: list[dict] = []
        self.hero: str = deaths_mod.HERO
        self.side: str = "radiant"
        self.own_id: int = 0
        self.team: list[dict] | None = None
        self.team_at: float | None = None
        self._team_tables: dict[str, list[dict]] = {}   # poster team -> rows it posted
        self.towers: list[dict] = []                    # real tower landmarks sent by the bot script
        self.creeps: dict | None = None                 # newest creep feed post (rung 0 hands)
        self.creeps_at: float | None = None
        self._last_post: dict | None = None
        self.deaths: list[dict] = []          # cards, newest first
        self.alerts: list[dict] = []          # newest first, max 10
        self.item_tip: dict | None = None
        self.item_tips: list[dict] = []                 # every accepted tip this match, for the audit
        self.pending: list[int] = []          # death times whose window is not reviewed yet
        self._reviewed: dict[int, tuple] = {}   # window start second -> deaths tuple already reviewed
        self._prev: dict | None = None
        self._prev_items: dict[str, int] = {}
        self._prev_cd: dict[str, int] = {}
        self._last_clock: int | None = None
        self._last_coach_at = -1e9
        self._summary = None
        self._last_tip: dict | None = None    # {"item", "cost", "fell"}: no repeat until gold falls below cost and comes back
        self._q: "queue.Queue[tuple]" = queue.Queue(maxsize=64)
        self._rq: "queue.Queue[tuple]" = queue.Queue(maxsize=64)     # death reviews: own worker, never behind tips/explains
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        self._review_worker: threading.Thread | None = None
        self.tracebacks: list[str] = []
        self._first_post_saved = False
        # rung 0 fast hands: decisions in hands.py, newest post wins, own thread, never blocks on_post
        self.hands = Hands(mode=MODE_OFF, bindings=load_bindings(hands_bindings_path),
                           skill_order=skill_order, build_parts=build_parts)
        self.hands_sender = hands_sender
        self.hands_capture = hands_capture            # callable -> PNG bytes of the Dota window (pixel reads)
        self.calibration_path = (Path(calibration_path) if calibration_path
                                 else ROOT / "runs" / "dota" / "hands_calibration.json")
        self.window_key = window_key
        self._minimap_cache: tuple[float, dict | None] = (0.0, None)
        self._last_hero_xy: tuple[float, float] | None = None
        self._last_clock_seen: tuple[float, float] | None = None   # (clock, wall time) for the pause guard
        self._last_unpause_at = 0.0
        self._still_since: float | None = None
        self.watchdog: dict | None = None
        # S-13 stuck rule: three repeats of the same action with no movement -> fast path stops,
        # the model gets the trace and a picture and says what to try instead
        self._screen_cache: tuple[float, dict | None] = (0.0, None)
        self._creep_prev: list[tuple] = []          # (side, x, y, health, clock) for the dps read
        self._repeat: dict = {"sig": None, "n": 0, "pos": None}
        self._repeat_pause_until = 0.0
        self.repeats: list[dict] = []
        self._hands_q: "queue.Queue[tuple]" = queue.Queue(maxsize=1)
        self._hands_actions: list[dict] = []
        self._hands_pending: list[dict] = []
        self._hands_skipped = 0
        self._hands_thread: threading.Thread | None = None
        self.box: BlackBox | None = None            # black box run for this match (runs/dota/<m>/blackbox)
        self._camera_pending = False
        self._last_alive: bool | None = None
        self._gate_logged_at = 0.0
        self.rescue: Rescue | None = None           # built on first need (router + sender + capture)
        self.rescues: list[dict] = []
        self._rescue_after = 0.0                    # cooldown after a failed rescue
        self._rescue_tries: dict[str, int] = {}

    # ---------- feeds ----------

    def start(self) -> "LiveMatch":
        if self._worker is None:
            self._worker = threading.Thread(target=self._run, name="dota-live", daemon=True)
            self._worker.start()
        if self._review_worker is None:
            self._review_worker = threading.Thread(target=self._run_reviews, name="dota-death-review", daemon=True)
            self._review_worker.start()
        if self._hands_thread is None:
            self._hands_thread = threading.Thread(target=self._run_hands, name="dota-hands", daemon=True)
            self._hands_thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()

    def on_team(self, body: dict) -> dict:
        """A POST /team body: {"clock": <game clock>, "rows": [...], "poster_team": "radiant"|"dire"}
        (validated by the route). Tables from both teams are merged: each team's own rows win."""
        rows = body.get("rows") if isinstance(body, dict) else None
        poster = body.get("poster_team") if isinstance(body, dict) else None
        if poster not in ("radiant", "dire"):
            poster = "unknown"
        towers = body.get("towers") if isinstance(body, dict) else None
        clean_towers = []
        if isinstance(towers, list):
            for t in towers[:24]:
                if not isinstance(t, dict):
                    continue
                tx, ty = t.get("x"), t.get("y")
                if (not isinstance(tx, (int, float)) or not isinstance(ty, (int, float))
                        or isinstance(tx, bool) or isinstance(ty, bool)):
                    continue
                if t.get("team") not in ("radiant", "dire") or t.get("lane") not in ("top", "mid", "bot") \
                        or t.get("tier") not in ("tier1", "tier2", "tier3"):
                    continue
                clean_towers.append({"team": t["team"], "lane": t["lane"], "tier": t["tier"],
                                     "x": tx, "y": ty})
        with self.lock:
            self._team_tables[poster] = [dict(r) for r in (rows or []) if isinstance(r, dict)]
            if clean_towers:
                self.towers = clean_towers
            self.team = merge_team_tables(self._team_tables, side=self.side)
            self.team_at = time.time()
        return {"ok": True, "rows": len(rows or [])}

    def on_creeps(self, body: dict) -> dict:
        """POST /creeps (rung 0): the human hero's lane creeps within 1500 and his attack stats, sent
        ten times a second by an allied bot. Unknown fields are dropped; never raises."""
        if not isinstance(body, dict):
            return {"ok": False, "creeps": 0}
        h = body.get("hero") if isinstance(body.get("hero"), dict) else {}

        def _num(d, k):
            v = d.get(k)
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None

        hero = {k: _num(h, k) for k in ("x", "y", "health", "max_health", "attack_damage",
                                        "attack_range", "attack_point", "seconds_per_attack",
                                        "projectile_speed")}
        creeps = []
        raw = body.get("creeps")
        if isinstance(raw, list):
            for c in raw[:24]:
                if not isinstance(c, dict):
                    continue
                side = c.get("side")
                if side not in ("enemy", "ally"):
                    continue
                x, y, hp = _num(c, "x"), _num(c, "y"), _num(c, "health")
                if x is None or y is None or hp is None:
                    continue
                row = {"side": side, "x": x, "y": y, "health": hp,
                       "max_health": _num(c, "max_health"), "dist": _num(c, "dist"),
                       "incoming": _num(c, "incoming"), "unit": str(c.get("unit") or "")[:48]}
                if isinstance(c.get("kill_now"), bool):
                    row["kill_now"] = c["kill_now"]
                creeps.append(row)
        clock = _num(body, "clock")
        feed = {"clock": clock, "hero": hero, "creeps": creeps}
        with self.lock:
            self.creeps = feed
            self.creeps_at = time.time()
        return {"ok": True, "creeps": len(creeps)}

    def creeps_fresh(self, max_age_s: float = 0.6) -> bool:
        return self.creeps_at is not None and (time.time() - self.creeps_at) <= max_age_s

    def _fill_own_from_post(self, rows: list[dict], post: dict | None) -> list[dict]:
        """His own row: fill position and health from the game state post when the feed row lacks
        them (the other team's table can win the race and list him as an unseen enemy)."""
        out = [dict(r) for r in rows]
        if not isinstance(post, dict):
            return out
        h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
        own = next((r for r in out if r.get("player_id") == self.own_id
                    and str(r.get("team", "")).lower() == self.side), None)
        if own is None:
            own = next((r for r in out if r.get("hero") == str(h.get("name") or self.hero)
                        and str(r.get("team", "")).lower() == self.side), None)
        if own is not None:
            for key, src in (("x", "xpos"), ("y", "ypos"), ("health", "health"),
                             ("max_health", "max_health")):
                v = h.get(src)
                if own.get(key) is None and isinstance(v, (int, float)) and not isinstance(v, bool):
                    own[key] = int(v)
        return out

    def team_status(self) -> dict:
        with self.lock:
            age = None if self.team_at is None else round(time.time() - self.team_at, 2)
            rows = self._fill_own_from_post(self.team or [], self._last_post)
            return {"rows": rows, "age_s": age, "connected": age is not None and age <= FEED_FRESH_S}

    def _feed_fresh(self) -> bool:
        return self.team_at is not None and (time.time() - self.team_at) <= FEED_FRESH_S and bool(self.team)

    # ---------- /gsi posts ----------

    def on_post(self, post: dict) -> None:
        if not isinstance(post, dict):
            return
        try:
            self._on_post(post)
        except Exception as exc:  # noqa: BLE001 - the receiver must never break
            self.tracebacks.append(f"on_post: {type(exc).__name__}: {exc}")
        if self.hands.mode != MODE_OFF:
            self._hands_enqueue(post)

    # ---------- rung 0: fast hands ----------

    def _hands_enqueue(self, post: dict) -> None:
        """Newest post wins: drop an older waiting one instead of queueing behind it. Never blocks."""
        item = (post, time.time())
        try:
            self._hands_q.put_nowait(item)
        except queue.Full:
            try:
                self._hands_q.get_nowait()
            except queue.Empty:
                pass
            try:
                self._hands_q.put_nowait(item)
            except queue.Full:
                pass

    def set_hands_mode(self, mode: str) -> str | None:
        if not self.hands.set_mode(mode):
            return None
        if mode == MODE_OFF:
            while True:
                try:
                    self._hands_q.get_nowait()
                except queue.Empty:
                    break
        return self.hands.mode

    def _run_hands(self) -> None:
        while not self._stop.is_set():
            try:
                post, arrived_at = self._hands_q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._hands_step(post, arrived_at)
            except Exception as exc:  # noqa: BLE001 - the hands never break the receiver
                self.tracebacks.append(f"hands: {type(exc).__name__}: {exc}")

    def _hands_step(self, post: dict, arrived_at: float) -> None:
        self._pause_guard(post)                  # before the feed check: bots stop posting while paused
        # S-04 rule 4: nothing is sent unless the team feed from our own bot script is fresh
        fresh_team = self._feed_fresh()
        feed = self.creeps if self.creeps_fresh() else None
        with self.lock:
            if self._hands_pending:
                levels = ability_levels(post)
                items = item_names(post)
                now = time.time()
                for p in list(self._hands_pending):
                    seen = False
                    if p["kind"] == "buy" and p.get("item") in items:
                        seen = True
                    elif p["kind"] == "skill" and levels.get(p.get("ability"), 0) > p.get("before", 0):
                        seen = True
                    elif p["kind"] == "last_hit" and int(((post.get("player") or {}).get("last_hits")) or 0) > p.get("before", 0):
                        seen = True
                        p["action"]["hit"] = True
                    elif p["kind"] == "deny" and int(((post.get("player") or {}).get("denies")) or 0) > p.get("before", 0):
                        seen = True
                        p["action"]["hit"] = True
                    elif p["kind"] == "kill":
                        trow = next((r for r in (self.team or []) if r.get("hero") == p.get("target")), None)
                        if trow is not None and trow.get("alive") is False:
                            seen = True
                            p["action"]["killed"] = True
                    elif p["kind"] == "heal":
                        hp_now = (post.get("hero") or {}).get("health")
                        if isinstance(hp_now, (int, float)):
                            p["action"]["hp_after"] = int(hp_now)
                            seen = True
                    if seen:
                        p["action"]["ms_to_seen"] = int((now - p["sent_at"]) * 1000)
                        self._hands_pending.remove(p)
        if not fresh_team:
            self._hands_skipped += 1
            now = time.time()
            if now - self._gate_logged_at >= 10.0:
                self._gate_logged_at = now
                if self.box is not None:
                    self.box.line("gate", action="hands", verdict="refuse", rule="bot feed not fresh")
            return
        hero_alive = bool((post.get("hero") or {}).get("alive", True))
        if self._last_alive is False and hero_alive:
            self._camera_pending = True              # respawn: camera back on the hero
        self._last_alive = hero_alive
        if self._camera_pending and self.hands_sender is not None and hero_alive:
            try:
                from .pixels import console_is_open
                ok_console = True
                if self.hands_capture is not None:
                    # the camera command is typed into the console: open it first, then confirm
                    ok_console = console_is_open(self.hands_capture())
                    if not ok_console:
                        self.hands_sender([{"key": "\\"}, {"wait_ms": 300}])
                        ok_console = console_is_open(self.hands_capture())
                if not ok_console:
                    self._camera_pending = False      # do not type blind; the rescue/watchdog covers the camera
                    if self.box is not None:
                        self.box.line("gate", action="camera", verdict="refuse",
                                      rule="console not confirmed open by local pixel read")
                    raise RuntimeError("console not confirmed open")
                n = self.hands_sender(camera_lock_events())
                self._camera_pending = False
                rec = {"kind": "camera", "at": round(time.time(), 3), "sent": bool(n),
                       "ms_to_sent": int((time.time() - arrived_at) * 1000)}
                self._hands_actions.append(rec)
                self._hands_actions = self._hands_actions[-10:]
                if self.box is not None:
                    self.box.line("act", what="burst", keys=["dota_camera_lock 1"], why="camera on the hero",
                                  front_ok=True, sent=n, trigger="match start or respawn",
                                  ms_to_sent=rec["ms_to_sent"])
            except Exception as exc:  # noqa: BLE001
                if self.box is not None:
                    self.box.line("gate", action="camera", verdict="refuse", rule=f"{type(exc).__name__}: {exc}")
        self._watchdog_step(post, hero_alive)
        if self.hands.stuck is not None and self.router is not None and self.hands_sender is not None:
            self._run_rescue(post)
        if time.time() < self._repeat_pause_until:
            return
        with self.lock:
            rows_now = self._fill_own_from_post(self.team or [], post)
        with self.lock:
            towers_now = list(self.towers)
        feed_ann = None
        if feed is not None:
            feed_ann = dict(feed)
            feed_ann["creeps"] = self._annotate_dps(feed)
        actions = self.hands.step(post, feed_ann, rows=rows_now, towers=towers_now)
        if not actions:
            return
        a0 = actions[0]
        sig = f"{a0.get('kind')}:{a0.get('item') or a0.get('ability') or (round(float(a0.get('wx', 0)) / 300), round(float(a0.get('wy', 0)) / 300))}"
        h = post.get("hero") or {}
        pos = (h.get("xpos"), h.get("ypos"))
        rep = self._repeat
        if rep["sig"] == sig and rep["pos"] is not None and pos[0] is not None and pos[1] is not None \
                and ((pos[0] - rep["pos"][0]) ** 2 + (pos[1] - rep["pos"][1]) ** 2) ** 0.5 < 100:
            rep["n"] += 1
        else:
            rep.update({"sig": sig, "n": 1, "pos": pos})
        if rep["n"] >= 3:
            rep["n"] = 0
            self._repeat_pause_until = time.time() + 30.0
            self.repeats.append({"sig": sig, "at": round(time.time(), 1), "clock": (post.get("map") or {}).get("clock_time")})
            if self.box is not None:
                self.box.line("gate", action="repeat", verdict="refuse",
                              rule=f"same action {sig} three times with no movement")
            self._diagnose(post, sig)
            return
        for a in actions:
            rec = {"kind": a.get("kind"), "trigger_clock": ((post.get("map") or {}).get("clock_time")),
                   "at": round(time.time(), 3), "sent": False}
            if a.get("kind") == "buy":
                rec.update({"item": a.get("item"),
                            "gold": int(((post.get("player") or {}).get("gold")) or 0)})
                if self.hands_sender is not None:
                    try:
                        from .pixels import shop_is_open
                        ok_shop = False
                        if self.hands_capture is not None:
                            if shop_is_open(self.hands_capture()):
                                ok_shop = True
                            else:
                                self.hands_sender([{"key": self.hands.bindings.get("shop_toggle") or "tab"},
                                                   {"wait_ms": 450}])
                                ok_shop = shop_is_open(self.hands_capture())
                        if not ok_shop:
                            rec["reason"] = "shop not confirmed open (local pixel read): nothing typed"
                            if self.box is not None:
                                self.box.line("gate", action="buy", verdict="refuse",
                                              rule="shop not confirmed open by local pixel read")
                        else:
                            n = self.hands_sender(buy_events(a.get("name") or a.get("item"),
                                                             self.hands.bindings, shop_open=True))
                            rec["sent"] = bool(n)
                            rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                            if rec["sent"]:
                                self._hands_pending.append({"kind": "buy", "item": a.get("item"),
                                                            "sent_at": time.time(), "action": rec})
                    except Exception as exc:  # noqa: BLE001
                        rec["reason"] = f"{type(exc).__name__}: {exc}"
                else:
                    rec["reason"] = "no sender attached"
            elif a.get("kind") in ("kill", "attack_hero", "wave_away"):
                sm = self._screen_map()
                hx, hy = (feed or {}).get("hero", {}).get("x"), (feed or {}).get("hero", {}).get("y")
                if sm is None or hx is None or hy is None:
                    rec.update({"reason": "no near-hero screen calibration yet"})
                elif self.hands_sender is not None:
                    try:
                        aff = sm["affine"]

                        def scr(wx, wy):
                            dx, dy = wx - hx, wy - hy
                            return (int(round(aff[0] * dx + aff[1] * dy + aff[2])),
                                    int(round(aff[3] * dx + aff[4] * dy + aff[5])))

                        if a["kind"] == "kill":
                            px, py = scr(a["wx"], a["wy"])
                            events = [{"move": [px, py]}, {"wait_ms": 60}, {"key": a["wave_key"]},
                                      {"wait_ms": 60}, {"click": [px, py], "button": 1}, {"wait_ms": 80},
                                      {"move": [px, py]}, {"wait_ms": 40}, {"key": a["adapt_key"]},
                                      {"wait_ms": 60}, {"click": [px, py], "button": 1}, {"wait_ms": 60},
                                      {"click": [px, py], "button": 3}]
                            rec.update({"target": a.get("target"), "their_hp": a.get("their_hp"),
                                        "est": a.get("est"), "px": px, "py": py})
                            n = self.hands_sender(events)
                            rec["sent"] = bool(n)
                            rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                            if rec["sent"]:
                                self._hands_pending.append({"kind": "kill", "target": a.get("target"),
                                                            "sent_at": time.time(), "action": rec})
                        elif a["kind"] == "attack_hero":
                            px, py = scr(a["wx"], a["wy"])
                            events = [{"move": [px, py]}, {"wait_ms": 50}, {"click": [px, py], "button": 3}]
                            rec.update({"target": a.get("hero"), "px": px, "py": py})
                            n = self.hands_sender(events)
                            rec["sent"] = bool(n)
                            rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                        else:   # wave_away: Waveform toward our fountain
                            fx, fy = deaths_mod_fountain(self.side)
                            px, py = scr(hx + (fx - hx) * 0.35, hy + (fy - hy) * 0.35)
                            wkey = ((self.hands.bindings.get("ability_keys") or {}).get("morphling_waveform")) or "q"
                            events = [{"key": wkey}, {"wait_ms": 60}, {"click": [px, py], "button": 1}]
                            n = self.hands_sender(events)
                            rec["sent"] = bool(n)
                            rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                    except Exception as exc:  # noqa: BLE001
                        rec["reason"] = f"{type(exc).__name__}: {exc}"
                else:
                    rec["reason"] = "no sender attached"
            elif a.get("kind") in ("click_creep", "deny_creep"):
                sm = self._screen_map()
                hx, hy = (feed or {}).get("hero", {}).get("x"), (feed or {}).get("hero", {}).get("y")
                if sm is None or hx is None or hy is None:
                    rec.update({"wx": a.get("wx"), "wy": a.get("wy"),
                                "reason": "no near-hero screen calibration yet"})
                elif self.hands_sender is not None:
                    try:
                        aff = sm["affine"]
                        dx, dy = a["wx"] - hx, a["wy"] - hy
                        px = int(round(aff[0] * dx + aff[1] * dy + aff[2]))
                        py = int(round(aff[3] * dx + aff[4] * dy + aff[5]))
                        rec.update({"px": px, "py": py, "wx": a.get("wx"), "wy": a.get("wy"),
                                    "health": a.get("health"), "pred": a.get("pred")})
                        if a["kind"] == "click_creep":
                            events = [{"move": [px, py]}, {"wait_ms": 60}, {"click": [px, py], "button": 3}]
                        else:
                            events = [{"move": [px, py]}, {"wait_ms": 60}, {"key": "a"}, {"wait_ms": 60},
                                      {"click": [px, py], "button": 1}]
                        n = self.hands_sender(events)
                        rec["sent"] = bool(n)
                        rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                        if rec["sent"]:
                            pl = post.get("player") or {}
                            before = int((pl.get("last_hits") if a["kind"] == "click_creep" else pl.get("denies")) or 0)
                            self._hands_pending.append({"kind": ("last_hit" if a["kind"] == "click_creep" else "deny"),
                                                        "before": before, "sent_at": time.time(), "action": rec})
                    except Exception as exc:  # noqa: BLE001
                        rec["reason"] = f"{type(exc).__name__}: {exc}"
                else:
                    rec["reason"] = "no sender attached"
            elif a.get("kind") in ("world", "walk", "attack_move"):
                mm = self._minimap_map()
                if mm is None:
                    rec.update({"wx": a.get("wx"), "wy": a.get("wy"), "reason": "no minimap calibration yet"})
                elif self.hands_sender is not None:
                    try:
                        mx, my = world_to_minimap(mm, a["wx"], a["wy"])
                        rec.update({"px": mx, "py": my, "wx": a.get("wx"), "wy": a.get("wy")})
                        if a["kind"] == "attack_move":
                            events = [{"move": [mx, my]}, {"wait_ms": 250},
                                      {"key": self.hands.bindings.get("attack_move") or "a"},
                                      {"wait_ms": 80}, {"click": [mx, my], "button": 1}]
                        else:
                            events = [{"move": [mx, my]}, {"wait_ms": 250},
                                      {"click": [mx, my], "button": 3}]
                        n = self.hands_sender(events)
                        rec["sent"] = bool(n)
                        rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                    except Exception as exc:  # noqa: BLE001
                        rec["reason"] = f"{type(exc).__name__}: {exc}"
                else:
                    rec["reason"] = "no sender attached"
            else:
                events = ([{"keys": a["keys"]}] if a.get("kind") == "combo"
                          else [{"key": a.get("key")}])
                if a.get("kind") == "heal":
                    rec.update({"how": a.get("how"), "hp_before": a.get("hp")})
                if self.hands_sender is not None:
                    try:
                        n = self.hands_sender(events)
                        rec["sent"] = bool(n)
                        rec["ms_to_sent"] = int((time.time() - arrived_at) * 1000)
                    except Exception as exc:  # noqa: BLE001
                        rec["reason"] = f"{type(exc).__name__}: {exc}"
                else:
                    rec["reason"] = "no sender attached"
                if a.get("ability"):
                    rec["ability"] = a["ability"]
                if rec.get("sent"):
                    if a.get("kind") == "heal":
                        self._hands_pending.append({"kind": "heal", "sent_at": time.time(), "action": rec})
                    if a.get("ability"):
                        self._hands_pending.append({
                            "kind": "skill", "ability": canonical_ability(a["ability"]),
                            "before": ability_levels(post).get(canonical_ability(a["ability"]), 0),
                            "sent_at": time.time(), "action": rec})
            self._hands_actions.append(rec)
            self._hands_actions = self._hands_actions[-10:]
            if self.box is not None:
                self.box.line("act", what=("buy" if rec["kind"] == "buy" else "burst"),
                              keys=(None if rec["kind"] == "buy" else [rec.get("ability") or rec.get("kind")]),
                              where=(rec.get("item") if rec["kind"] == "buy" else None),
                              why=f"hands {rec['kind']}", front_ok=rec.get("reason") is None,
                              sent=bool(rec.get("sent")), trigger=str(rec.get("trigger_clock")),
                              ms_to_sent=rec.get("ms_to_sent"), ms_to_seen=rec.get("ms_to_seen"))

    def _screen_map(self) -> dict | None:
        """Near-hero world-offset -> screen affine for this window size (hands_calibration.json)."""
        now = time.time()
        if now - self._screen_cache[0] < 5.0:
            return self._screen_cache[1]
        sm = None
        try:
            if self.calibration_path.exists():
                data = json.loads(self.calibration_path.read_text(encoding="utf-8"))
                sm = (data.get(self.window_key) or {}).get("screen")
        except Exception:  # noqa: BLE001
            sm = None
        self._screen_cache = (now, sm)
        return sm

    def _annotate_dps(self, feed: dict) -> list[dict]:
        """Attach dps (health lost per second, from the last 10 Hz feed sample) to each creep."""
        clock = float(feed.get("clock") or 0)
        out = []
        prev = self._creep_prev
        new_prev = []
        for c in feed.get("creeps") or []:
            d = dict(c)
            dps = 0.0
            for (side, x, y, hp, pc) in prev:
                if side != c.get("side"):
                    continue
                if ((x - c["x"]) ** 2 + (y - c["y"]) ** 2) ** 0.5 <= 90:
                    dt = clock - pc
                    if 0.03 <= dt <= 1.0 and hp >= c["health"]:
                        dps = max(0.0, (hp - c["health"]) / dt)
                    break
            d["dps"] = round(dps, 1)
            new_prev.append((c.get("side"), c["x"], c["y"], c["health"], clock))
            out.append(d)
        self._creep_prev = new_prev
        return out

    def _minimap_map(self) -> dict | None:
        """world -> minimap pixel fit for this window size (runs/dota/hands_calibration.json)."""
        now = time.time()
        if now - self._minimap_cache[0] < 5.0:
            return self._minimap_cache[1]
        mm = None
        try:
            if self.calibration_path.exists():
                data = json.loads(self.calibration_path.read_text(encoding="utf-8"))
                mm = (data.get(self.window_key) or {}).get("minimap")
        except Exception:  # noqa: BLE001
            mm = None
        self._minimap_cache = (now, mm)
        return mm

    def _pause_guard(self, post: dict) -> None:
        """In a running match (clock > 0) a clock that does not advance for 4 s means the game is
        paused or frozen; the guard records one refusal line in the black box and sends no key
        (S-21: Pause is unbound from P, now F12). Runs before the fresh-feed check because the bots
        stop posting the team feed while the game is paused."""
        clock = float(((post.get("map") or {}).get("clock_time")) or 0)
        if clock <= 0:
            self._last_clock_seen = None
            return
        now = time.time()
        lc = self._last_clock_seen
        if lc is None or clock != lc[0]:
            self._last_clock_seen = (clock, now)
            return
        # S-21: Pause is unbound from P (now F12), so a stray letter cannot pause the game; the
        # guard only records a stopped clock loudly (no key is sent)
        if now - lc[1] >= 4.0 and self._last_unpause_at <= lc[1]:
            self._last_unpause_at = now
            if self.box is not None:
                self.box.line("gate", action="pause", verdict="refuse",
                              rule="game clock stopped for 4 s (paused or frozen); Pause is on F12 now")

    def _watchdog_step(self, post: dict, hero_alive: bool) -> None:
        """S-12: a hero alive and not moved for 60 s outside the fountain gets one loud line
        (/status, the page, the black box) and, in full mode, the rescue is called to move him."""
        hero = post.get("hero") or {}
        clock = float(((post.get("map") or {}).get("clock_time")) or 0)
        hx, hy = hero.get("xpos"), hero.get("ypos")
        if not hero_alive or clock < 0 or not isinstance(hx, (int, float)) or not isinstance(hy, (int, float)):
            self._last_hero_xy = None
            self._still_since = None
            return
        fx, fy = deaths_mod_fountain(self.side)
        if ((hx - fx) ** 2 + (hy - fy) ** 2) ** 0.5 < 1600:
            self._last_hero_xy = (hx, hy)
            self._still_since = None
            self.watchdog = None
            return
        last = self._last_hero_xy
        if last is None or ((hx - last[0]) ** 2 + (hy - last[1]) ** 2) ** 0.5 > 80:
            self._last_hero_xy = (hx, hy)
            self._still_since = time.time()
            self.watchdog = None
            return
        if self._still_since is not None and time.time() - self._still_since >= 60 and self.watchdog is None:
            self.watchdog = {"clock": int(clock), "s": 60, "at": round(time.time(), 1),
                             "text": f"hero has not moved for 60 s at {int(clock // 60)}:{int(clock % 60):02d} "
                                     f"(x={int(hx)}, y={int(hy)})"}
            if self.box is not None:
                self.box.line("gate", action="watchdog", verdict="refuse", rule="hero has not moved for 60 s")
            if self.hands.mode == "full" and self.hands.stuck is None:
                self.hands.stuck = {"kind": "move", "x": hx, "y": hy}

    def _diagnose(self, post: dict, sig: str) -> None:
        """S-13: the model sees the trace and a picture and says what is going wrong."""
        if self.router is None or self.hands_capture is None:
            return
        try:
            import base64
            from .rescue import RESCUE_SYSTEM
            png = self.hands_capture()
            b64 = base64.b64encode(png).decode()
            trace = self._hands_actions[-5:]
            prompt = (f"The fast path repeated the same action {sig} three times with no change. "
                      f"State: clock {((post.get('map') or {}).get('clock_time'))}, hero "
                      f"{(post.get('hero') or {}).get('xpos')},{(post.get('hero') or {}).get('ypos')}, mode {self.hands.mode}. "
                      f"Last actions: {json.dumps(trace, default=str)[:1500]}. Say what is going wrong and "
                      "what to try instead (one or two sentences), or give one action.")
            res = self.router.call(
                "decide",
                [{"role": "system", "content": RESCUE_SYSTEM},
                 {"role": "user", "content": [{"type": "text", "text": prompt},
                                              {"type": "image_url",
                                               "image_url": {"url": f"data:image/png;base64,{b64}"}}]}],
                task_id="dota-rescue", label="rescue-diagnose", max_tokens=300, reasoning_effort="low",
                deadline_s=15)
            if self.box is not None:
                self.box.line("model", purpose="repeat-diagnose", requested_model="auto",
                              served_model=getattr(res, "served_model", None), outcome="ok")
                self.box.line("result", ok=True, reason="repeat diagnose", goal=f"repeat {sig}",
                              text=(res.text or "")[:500])
        except Exception as exc:  # noqa: BLE001
            if self.box is not None:
                self.box.line("error", where="repeat.diagnose", text=f"{type(exc).__name__}: {exc}")

    def _run_rescue(self, post: dict) -> None:
        """The fast path is stuck: the model looks at the Dota window and works it out (bounded)."""
        stuck = dict(self.hands.stuck or {})
        sig = f"{stuck.get('kind')}:{stuck.get('item') or stuck.get('ability')}"
        now = time.time()
        if now < self._rescue_after:
            return
        if self._rescue_tries.get(sig, 0) >= 2:
            if stuck.get("kind") == "buy" and stuck.get("item"):
                self.hands.gave_up.add(stuck["item"])
            elif stuck.get("kind") == "skill" and stuck.get("ability"):
                self.hands.skill_failed[stuck["ability"]] = 99
            if self.box is not None:
                self.box.line("gate", action="rescue", verdict="refuse",
                              rule=f"two rescues failed for {sig}; giving it up, hands move on")
            self.hands.clear_stuck()
            return
        self._rescue_tries[sig] = self._rescue_tries.get(sig, 0) + 1
        if self.rescue is None:
            try:
                from mirx.agents import linux_dota as ld
                win = ld.find_dota_window()
                if win is None:
                    raise RuntimeError("Dota 2 window not found; open Dota 2 in a local lobby and keep "
                                       "its window visible, then retry")
                w, h = int(win["w"]), int(win["h"])
                self.rescue = Rescue(self.router, self.hands_sender, lambda: ld.DotaTarget(
                    xid=win["xid"], pid=win["pid"], x=win["x"], y=win["y"], w=w, h=h).capture_png(),
                    box=self.box, window=(w, h))
            except Exception as exc:  # noqa: BLE001
                if self.box is not None:
                    self.box.line("error", where="rescue.build", text=f"{type(exc).__name__}: {exc}")
                self.hands.clear_stuck()
                return
        if self.box is not None:
            self.box.line("command", text=f"rescue {stuck.get('kind')} {stuck.get('item') or stuck.get('ability')}",
                          source="watchdog", target="dota")
        if stuck.get("kind") == "move":
            sx, sy = stuck.get("x"), stuck.get("y")

            def moved():
                p = self._last_post or post
                h = p.get("hero") or {}
                px, py = h.get("xpos"), h.get("ypos")
                if not isinstance(px, (int, float)) or not isinstance(py, (int, float)):
                    return False
                return ((px - sx) ** 2 + (py - sy) ** 2) ** 0.5 > 250
            goal = ("Move the hero: the game is running and he has not moved for 60 s. Right-click on the "
                    "minimap (bottom-left of the screen) toward the mid lane, or right-click the ground near him.")
            state = f"hero at ({sx}, {sy}) clock={((post.get('map') or {}).get('clock_time'))}"
            out = self.rescue.run(goal, state, moved)
            if out["ok"]:
                self.hands.clear_stuck()
                self.watchdog = None
                self._still_since = time.time()
        elif stuck.get("kind") == "buy":
            item = stuck.get("item")
            goal = f"Buy {stuck.get('name') or item} from the in-match shop with the match gold (it is not in the hero's items yet)."
            state = f"gold={((post.get('player') or {}).get('gold'))} items={sorted(item_names(post))}"

            def check():
                p = self._last_post or post
                return item in item_names(p)
            out = self.rescue.run(goal, state, check)
            if out["ok"]:
                self.hands.clear_stuck()
                self.hands.buy_tries.pop(item, None)
        elif stuck.get("kind") == "skill":
            ab = stuck.get("ability")
            before = ability_levels(post).get(ab, 0)
            goal = (f"Learn the hero's ability {ab} (spend the unspent skill point) in the Dota window; "
                    "the ability bar is at the bottom of the screen.")
            state = f"level={((post.get('hero') or {}).get('level'))} abilities={ability_levels(post)} owed={stuck.get('owed')}"

            def check():
                p = self._last_post or post
                return ability_levels(p).get(ab, 0) > before
            out = self.rescue.run(goal, state, check)
            if out["ok"]:
                self.hands.clear_stuck()
                self.hands.owed = max(0, self.hands.owed - 1)
                self.hands._owed_since = None
                self.hands._skill_wait = 3
                self.hands.skill_failed.pop(ab, None)
        else:
            self.hands.clear_stuck()
            return
        self.rescues.append({"stuck": stuck, "ok": out["ok"], "ms": out["ms"], "steps": len(out["steps"])})
        if not out["ok"]:
            self._rescue_after = time.time() + 20.0          # do not spin: wait 20 s before the next

    def hands_status(self) -> dict:
        with self.lock:
            return {"mode": self.hands.mode, "actions": list(self._hands_actions),
                    "feed_fresh": self._feed_fresh(), "skipped_not_fresh": self._hands_skipped,
                    "stuck": self.hands.stuck, "rescues": list(self.rescues),
                    "watchdog": self.watchdog, "minimap": self._minimap_map() is not None,
                    "screen": self._screen_map() is not None,
                    "shift_seconds": dict(self.hands.shift_seconds), "kills": list(self.hands.kills),
                    "rung": self.hands.last_rung,
                    "blackbox_run": (self.box.run_id if self.box is not None else None)}

    def _save_first_post(self, post: dict) -> None:
        """P7 point 9: keep the first post seen (personal fields and any auth section removed) in
        runs/dota/first_post.json so the next builder can compare the game's shape with ours."""
        if self._first_post_saved:
            return
        self._first_post_saved = True
        try:
            import copy
            clean = copy.deepcopy(post)
            clean.pop("auth", None)
            pl = clean.get("player")
            if isinstance(pl, dict):
                for key in list(pl.keys()):
                    if str(key).lower() in ("name", "steamid", "accountid", "steam_id", "account_id"):
                        pl.pop(key, None)
            out = self.root / "first_post.json"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(clean, indent=1), encoding="utf-8")
        except Exception:  # noqa: BLE001
            pass

    def _on_post(self, post: dict) -> None:
        self._save_first_post(post)
        m = post.get("map") if isinstance(post.get("map"), dict) else {}
        h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
        p = post.get("player") if isinstance(post.get("player"), dict) else {}
        state = str(m.get("game_state") or "")
        if state and not any(s in state for s in LIVE_STATES):
            return                                   # not pre-game or in progress: no lines
        clock_raw = m.get("clock_time")
        if not isinstance(clock_raw, (int, float)):
            return
        clock = int(clock_raw)
        hero = str(h.get("name") or self.hero)
        side = str(p.get("team_name") or "radiant").lower()
        if side not in ("radiant", "dire"):
            side = "radiant"
        mid_raw = m.get("matchid")
        mid = str(mid_raw) if mid_raw not in (None, "", 0, "0") else None
        with self.lock:
            self._last_post = post
            new_match = (self.match_id is None or (mid is not None and mid != self.match_id)
                         or (self._last_clock is not None and clock < self._last_clock - 60))
            if new_match:
                name = mid or ("live-" + time.strftime("%Y-%m-%d-%H%M%S"))
                self._start_match(name)
            self.hero, self.side = hero, side
            if new_match:
                self._reset_deaths_page()
            self.own_id = player_id_from_slot(p.get("player_slot") if p.get("player_slot") is not None else 0)
            if self._last_clock is not None and clock < self._last_clock:
                return                               # same second (or paused): no new line
            events = self._events(post, clock)
            if clock == self._last_clock and self._prev is not None:
                # same second, later post: keep the latest post's facts for this second
                self.samples[-1]["player"] = post
                self.samples[-1]["team"] = self._team_rows(post)
                if events:
                    self.samples[-1]["events"].extend(events)
                    self._after_events(clock, events)
                return
            team_rows = self._team_rows(post)
            sample = {"clock": clock, "wall_offset": round(time.time(), 3), "player": post, "team": team_rows,
                      "events": events}
            self.samples.append(sample)
            self._last_clock = clock
            path = self.match_dir / "samples.jsonl"
            rec_mod.append_sample(path, rec_mod.sample_from_state(clock, time.time(), post, team_rows))
            if len(team_rows) > 1:
                try:
                    fired = self.watcher.on_table(clock, team_rows, self.hero, self.side)
                except Exception as exc:  # noqa: BLE001 - a watcher error never stops the match
                    self.tracebacks.append(f"watcher: {type(exc).__name__}: {exc}")
                    fired = []
                for a in fired:
                    self.alerts.insert(0, dict(a, explain=None, explain_ms=None))
                    self.alerts = self.alerts[:10]
                    self._enqueue(("explain", dict(a), team_rows))
            if clock - self._last_coach_at >= COACH_INTERVAL_S:
                self._last_coach_at = clock
                self._enqueue(("coach", clock, post, team_rows))
            self._after_events(clock, events)

    def _reset_deaths_page(self) -> None:
        """A new match starts with an empty /deaths page, so the previous match's card is cleared."""
        if self.match_dir is None:
            return
        try:
            (self.match_dir / "deaths.html").write_text(
                render_deaths_html(self.match_dir, [], self.match_id or "", simulated=False,
                                   hero=self.hero, side=self.side), encoding="utf-8")
        except Exception:  # noqa: BLE001 - the page reset must never stop the match
            pass

    def _start_match(self, name: str) -> None:
        self.match_id = name
        self.match_dir = self.root / name
        self.match_dir.mkdir(parents=True, exist_ok=True)
        (self.match_dir / "samples.jsonl").write_text("", encoding="utf-8")
        self.samples, self.deaths, self.alerts, self.pending = [], [], [], []
        self._reviewed = {}
        self._prev, self._prev_items, self._prev_cd = None, {}, {}
        self._last_clock = None
        self._last_coach_at = -1e9
        self._last_tip = None
        self.item_tip = None
        self._team_tables = {}
        self.towers = []
        self.creeps = None
        self.creeps_at = None
        self.item_tips = []
        self._camera_pending = True
        self._last_alive = None
        self.hands.clear_stuck()
        self.hands.walked_to_mid = False
        self.hands.lane_state = {}
        self._hands_actions = []
        self._hands_pending = []
        self._repeat = {"sig": None, "n": 0, "pos": None}
        self._repeat_pause_until = 0.0
        self._rescue_tries = {}
        self._rescue_after = 0.0
        self._last_hero_xy = None
        self._still_since = None
        self.watchdog = None
        if self.box is not None:
            self.box.close()
        try:
            self.box = BlackBox(self.match_dir / "blackbox", run_id=str(self.match_id or "match"))
        except Exception:  # noqa: BLE001
            self.box = None
        if self.memory is not None:
            try:
                self.memory.match_id = None
                self.memory.events = []
                self.memory.prev = {"players": {}, "minutes": {}}
                self.memory.seen = set()
                self.memory._set_path(name)
            except Exception:  # noqa: BLE001
                pass

    def _team_rows(self, post: dict) -> list[dict]:
        if self._feed_fresh():
            return self._fill_own_from_post(self.team or [], post)
        h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
        p = post.get("player") if isinstance(post.get("player"), dict) else {}
        return [{
            "player_id": self.own_id, "team": self.side, "hero": str(h.get("name") or self.hero),
            "bot": False, "human": True, "alive": bool(h.get("alive", True)), "level": h.get("level") or 1,
            "kills": int(p.get("kills") or 0), "deaths": int(p.get("deaths") or 0),
            "assists": int(p.get("assists") or 0), "x": int(h.get("xpos") or 0), "y": int(h.get("ypos") or 0),
            "health": int(h.get("health") or 0), "max_health": int(h.get("max_health") or 1),
            "net_worth": int(p.get("gold") or 0), "visible": True, "last_seen_s": None, "last_x": None,
            "last_y": None, "source": "gsi",
        }]

    def _item_counts(self, post: dict) -> dict[str, int]:
        counts: dict[str, int] = {}
        for v in (post.get("items") or {}).values():
            if isinstance(v, dict):
                n = v.get("name")
                if n and n not in ("", "empty", "item_none"):
                    counts[n] = counts.get(n, 0) + 1
        return counts

    def _events(self, post: dict, clock: int) -> list[dict]:
        events: list[dict] = []
        h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
        p = post.get("player") if isinstance(post.get("player"), dict) else {}
        alive = h.get("alive")
        deaths_n = int(p.get("deaths") or 0)
        prev = self._prev or {}
        prev_alive = prev.get("alive")
        prev_deaths = int(prev.get("deaths") or 0)
        died = (alive is False and prev_alive is True) or (deaths_n > prev_deaths and prev_alive is not False)
        if died:
            x, y = h.get("xpos"), h.get("ypos")
            killers = []
            if self._feed_fresh():
                enemy = "dire" if self.side == "radiant" else "radiant"
                for r in self.team or []:
                    rx, ry = r.get("x"), r.get("y")
                    if (r.get("team") == enemy and r.get("visible", True) and isinstance(x, (int, float))
                            and isinstance(y, (int, float)) and isinstance(rx, (int, float))
                            and isinstance(ry, (int, float))
                            and ((rx - x) ** 2 + (ry - y) ** 2) ** 0.5 <= NEAR_AT_DEATH):
                        killers.append(r.get("hero"))
            events.append({"type": "death", "player_id": self.own_id, "t": clock, "killers": killers,
                           "x": x, "y": y})
        items = self._item_counts(post)
        for name, n in items.items():
            if n > self._prev_items.get(name, 0):
                events.append({"type": "purchase", "player_id": self.own_id, "item": name, "t": clock})
        cds = {}
        for slot, a in (post.get("abilities") or {}).items():
            if isinstance(a, dict) and a.get("name"):
                cd = int(a.get("cooldown") or 0)
                cds[a["name"]] = cd
                if cd > 0 and self._prev_cd.get(a["name"], 0) == 0:
                    events.append({"type": "ability_used", "player_id": self.own_id, "ability": a["name"],
                                   "t": clock})
        self._prev = {"alive": alive, "deaths": deaths_n}
        self._prev_items, self._prev_cd = items, cds
        return events

    def _after_events(self, clock: int, events: list[dict]) -> None:
        for e in events:
            if e.get("type") == "death":
                if clock not in self.pending:
                    self.pending.append(clock)
        if self.pending and clock >= max(self.pending) + 5:
            self._enqueue(("review", list(self.pending)))

    # ---------- background worker ----------

    def _enqueue(self, job: tuple) -> None:
        try:
            (self._rq if job[0] == "review" else self._q).put_nowait(job)
        except queue.Full:
            pass

    def _run(self) -> None:
        while not self._stop.is_set():
            try:
                job = self._q.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                if job[0] == "explain":
                    self._do_explain(job[1], job[2])
                elif job[0] == "coach":
                    self._do_coach(job[1], job[2], job[3])
            except Exception as exc:  # noqa: BLE001 - a worker error never breaks the receiver
                self.tracebacks.append(f"{job[0]}: {type(exc).__name__}: {exc}")

    def _run_reviews(self) -> None:
        while not self._stop.is_set():
            try:
                job = self._rq.get(timeout=0.2)
            except queue.Empty:
                continue
            try:
                if job[0] == "review":
                    self._do_review(job[1])
            except Exception as exc:  # noqa: BLE001 - a worker error never breaks the receiver
                self.tracebacks.append(f"{job[0]}: {type(exc).__name__}: {exc}")

    def _do_review(self, times: list[int]) -> None:
        with self.lock:
            samples = list(self.samples)
            hero, side = self.hero, self.side
            towers = list(self.towers)
            match_id, match_dir = self.match_id, self.match_dir
            windows = deaths_mod.compute_deaths(samples, hero, side, towers=towers)
            todo = [w for w in windows if self._reviewed.get(w["window"]["start_s"]) != tuple(w["window"]["deaths"])]
            remaining = []
            for t in self.pending:
                w = next((w for w in windows if t in w["window"]["deaths"]), None)
                if w is None or self._reviewed.get(w["window"]["start_s"]) != tuple(w["window"]["deaths"]):
                    remaining.append(t)
            self.pending = remaining
        for w in todo:
            facts = w["facts"][0] if len(w["facts"]) == 1 else {"deaths": w["facts"]}
            r = self.reviewer(w["window"], facts)
            if not r.get("accepted") and self.led is not None:
                try:  # P6 point 3: the checker's reason goes to the ledger, never to the page
                    self.led.record(task_id="dota-live", kind="gate", command="death review",
                                    note=f"review rejected: {(r.get('bad') or [])[:5]}")
                except Exception:  # noqa: BLE001
                    pass
            with self.lock:
                if self.match_id != match_id or self.match_dir != match_dir:
                    return                  # a new match started while the model was answering
                self._reviewed[w["window"]["start_s"]] = tuple(w["window"]["deaths"])
                d0 = w["facts"][0]
                card = {"n": w["n"], "death_t": w["window"]["deaths"][-1], "deaths": w["window"]["deaths"],
                        "window": w["window"], "zone": d0.get("zone"), "facts": w["facts"],
                        "accepted": bool(r.get("accepted")), "review": r.get("review"),
                        "bad": r.get("bad") or [], "ms": r.get("ms"), "served": r.get("served"),
                        "attempts": r.get("attempts")}
                self.deaths = [c for c in self.deaths if c["window"]["start_s"] != w["window"]["start_s"]]
                self.deaths.insert(0, card)
                self.deaths.sort(key=lambda c: c["death_t"], reverse=True)
                self._write_deaths(samples)

    def _write_deaths(self, samples: list[dict]) -> None:
        if self.match_dir is None:
            return
        ddir = self.match_dir / "deaths"
        ddir.mkdir(parents=True, exist_ok=True)
        windows = deaths_mod.compute_deaths(samples, self.hero, self.side, towers=self.towers)
        for w in windows:
            payload = dict(w, match_id=self.match_id)
            (ddir / f"{w['n']}.json").write_text(json.dumps(payload, indent=1), encoding="utf-8")
        reviews = {"windows": {str(c["n"]): {k: c[k] for k in ("accepted", "review", "bad", "ms", "served")}
                               for c in self.deaths},
                   "pattern": None}
        (ddir / "reviews.json").write_text(json.dumps(reviews, indent=1), encoding="utf-8")
        (self.match_dir / "deaths.html").write_text(
            render_deaths_html(self.match_dir, samples, self.match_id or "", simulated=False,
                               hero=self.hero, side=self.side), encoding="utf-8")

    def _do_explain(self, alert: dict, rows: list[dict]) -> None:
        if self.router is None:
            return
        res = explain_alert(self.router, alert, rows, task_id="dota-live")
        with self.lock:
            for a in self.alerts:
                if a.get("t") == alert.get("t") and a.get("code") == alert.get("code") and a.get("explain") is None:
                    a["explain"] = res.get("line") if res.get("accepted") else None
                    a["explain_ms"] = res.get("ms")
                    a["explain_served"] = res.get("served")
                    break

    def _do_coach(self, clock: int, post: dict, rows: list[dict]) -> None:
        if self.router is None:
            return
        if self._summary is None:
            self._summary = sample_summary()
        h = post.get("hero") if isinstance(post.get("hero"), dict) else {}
        p = post.get("player") if isinstance(post.get("player"), dict) else {}
        items = [v.get("name") for v in (post.get("items") or {}).values()
                 if isinstance(v, dict) and v.get("name") and v.get("name") not in ("empty", "item_none")]
        opponent_id = None
        if len(rows) > 1:
            enemy = "dire" if self.side == "radiant" else "radiant"
            em = next((r for r in rows if r.get("team") == enemy and r.get("lane") == "mid"), None)
            if em is None:
                em = next((r for r in rows if r.get("team") == enemy and r.get("hero")
                           and hero_id_for(r.get("hero")) is not None), None)
            opponent_id = hero_id_for(em.get("hero")) if em else None
        gold = int(p.get("gold") or 0)
        no_repeat: list[str] = []
        with self.lock:
            last = self._last_tip
            if last is not None:
                if last.get("cost") is not None and gold < last["cost"]:
                    last["fell"] = True
                if not (last.get("fell") and last.get("cost") is not None and gold >= last["cost"]):
                    no_repeat = [last["item"]]
                else:
                    self._last_tip = None
        facts = live_facts(clock, gold, items, opponent_id=opponent_id,
                           last_hits=p.get("last_hits"),
                           health_frac=round((h.get("health") or 0) / max(1, h.get("max_health") or 1), 3),
                           summary=self._summary, do_not_repeat=no_repeat)
        res = coach_tip(self.router, facts, task_id="dota-live")
        if res.get("accepted"):
            tip = {"clock": clock, "text": res["tip"], "item": res.get("item"),
                   "ms": res.get("ms"), "served": res.get("served"),
                   "gold": gold, "owned": list(items), "no_repeat": list(no_repeat)}
            with self.lock:
                self.item_tip = {"clock": clock, "text": res["tip"], "item": res.get("item"),
                                 "ms": res["ms"], "served": res.get("served")}
                self.item_tips.append(tip)
                cost = (facts["allowed_items"].get(res.get("item")) or {}).get("cost")
                self._last_tip = {"item": res.get("item"), "cost": cost, "fell": False}
            if self.match_dir is not None:
                try:
                    self.match_dir.mkdir(parents=True, exist_ok=True)
                    with (self.match_dir / "item_tips.jsonl").open("a", encoding="utf-8") as fh:
                        fh.write(json.dumps(tip) + "\n")
                except Exception:  # noqa: BLE001 - a log write never breaks the receiver
                    pass

    # ---------- read side ----------

    def status(self) -> dict:
        with self.lock:
            return {"match": self.match_id, "samples": len(self.samples), "hero": self.hero, "side": self.side,
                    "deaths": list(self.deaths), "alerts": list(self.alerts), "item_tip": self.item_tip,
                    "item_tips": list(self.item_tips),
                    "creeps": self.creeps,
                    "creeps_age_s": (None if self.creeps_at is None
                                     else round(time.time() - self.creeps_at, 2)),
                    "hands": self.hands_status(),
                    "pending_deaths": list(self.pending), "tracebacks": list(self.tracebacks[-5:])}

    def deaths_html_path(self) -> Path | None:
        if self.match_dir is not None and (self.match_dir / "deaths.html").exists():
            return self.match_dir / "deaths.html"
        return None
