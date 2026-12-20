"""Game memory (part H1): every change in a Dota 2 match kept as lines on disk.

Accepts both GSI shapes (one player when playing, all ten when spectating). Changes become
events appended to `runs/dota/<match>/events.jsonl`:

- `item_gained` / `item_lost` with the game clock,
- `kill` / `death` (death carries `where` from position fields when the post has them),
- `gold_xp` once per player per game minute (gold, xp/xpm, gpm, level),
- `ability_level` when an ability level changes,
- `buyback` from GSI `buyback_log` events or a buyback flag turning on.

The coach answers three questions from the timeline, each checked by validator.py: what did I
have at a given minute, when did I get a given item, when and where did I die. Match review joins
this timeline with the public match data when both exist. Missing fields never raise.
"""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from . import validator
from .coach import display_hero, display_item

ROOT = Path(__file__).resolve().parents[3]
RUNS_DOTA = ROOT / "runs" / "dota"


def _safe_name(name: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(name or "")).strip("._")
    return cleaned or "match-unknown"


def _clock(value) -> int | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(value)
    return None


def _fmt_time(sec: int) -> str:
    sec = int(sec)
    sign = "-" if sec < 0 else ""
    sec = abs(sec)
    return f"{sign}{sec // 60}:{sec % 60:02d}"


class GameMemory:
    """Writes one match's change events to runs/dota/<match>/events.jsonl."""

    def __init__(self, root: str | Path = RUNS_DOTA, match_id: str | None = None):
        self.root = Path(root)
        self.match_id: str | None = str(match_id) if match_id else None
        self.path: Path | None = None
        self.prev: dict = {"players": {}, "minutes": {}}
        self.own_slot = None
        self.seen: set[tuple] = set()
        self.events: list[dict] = []
        if self.match_id:
            self._set_path(self.match_id)

    def _set_path(self, match_id: str) -> None:
        self.match_id = str(match_id)
        self.path = self.root / _safe_name(match_id) / "events.jsonl"

    def _emit(self, event: dict) -> dict:
        self.events.append(event)
        if self.path is not None:
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                with self.path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(event) + "\n")
            except OSError:
                pass
        return event

    def on_state(self, state: dict) -> list[dict]:
        """Compare one merged GSI state with the previous one; write any change events."""
        if not isinstance(state, dict):
            return []
        new_events: list[dict] = []
        try:
            if self.match_id in (None, "match-unknown"):
                mid = state.get("matchid")
                if mid is None and isinstance(state.get("map"), dict):
                    mid = state["map"].get("matchid")
                self._set_path(str(mid) if mid else "match-unknown")
            clock = _clock(state.get("clock"))
            if clock is None:
                clock = 0
            slot = state.get("own_player_slot")
            if slot is not None:
                self.own_slot = str(slot)
            players = state.get("players") if isinstance(state.get("players"), list) else []
            prev_players = self.prev.get("players") or {}
            prev_minutes = self.prev.get("minutes") or {}
            cur_players: dict[str, dict] = {}
            minutes: dict[str, int] = dict(prev_minutes)
            for p in players:
                if not isinstance(p, dict):
                    continue
                key = str(p.get("key") or p.get("slot") or len(cur_players))
                if key != "me" and self.own_slot is not None and str(p.get("slot")) == self.own_slot:
                    key = "me"
                cur_players[key] = p
                old = prev_players.get(key) if isinstance(prev_players.get(key), dict) else {}
                hero = p.get("hero")

                def add(ev: dict) -> None:
                    ev.setdefault("clock", clock)
                    ev.setdefault("player", key)
                    if hero:
                        ev.setdefault("hero", hero)
                    new_events.append(self._emit(ev))

                raw_items = p.get("items")
                if not isinstance(raw_items, list):
                    raw_items = []
                old_items = set(old.get("items") or []) if isinstance(old.get("items"), list) else set()
                new_items = [i for i in raw_items if isinstance(i, str) and i and i != "item_none"]
                new_set = set(new_items)
                for item in new_items:
                    if item not in old_items:
                        add({"type": "item_gained", "item": item})
                for item in sorted(old_items - new_set):
                    add({"type": "item_lost", "item": item})

                old_kills = old.get("kills") if isinstance(old.get("kills"), (int, float)) else 0
                new_kills = p.get("kills") if isinstance(p.get("kills"), (int, float)) else None
                if new_kills is not None and new_kills > old_kills:
                    add({"type": "kill", "kills": int(new_kills)})

                old_deaths = old.get("deaths") if isinstance(old.get("deaths"), (int, float)) else 0
                new_deaths = p.get("deaths") if isinstance(p.get("deaths"), (int, float)) else None
                if new_deaths is not None and new_deaths > old_deaths:
                    where = p.get("pos") if isinstance(p.get("pos"), dict) else "unknown"
                    add({"type": "death", "minute": clock // 60 if clock >= 0 else None,
                         "deaths": int(new_deaths), "where": where})

                old_ab = old.get("abilities") if isinstance(old.get("abilities"), dict) else {}
                new_ab = p.get("abilities") if isinstance(p.get("abilities"), dict) else {}
                for name, lvl in new_ab.items():
                    if not isinstance(lvl, (int, float)) or lvl <= 0:
                        continue
                    if lvl > (old_ab.get(name) or 0):
                        add({"type": "ability_level", "ability": name, "level": int(lvl)})

                if clock >= 0:
                    minute = clock // 60
                    if minutes.get(key) != minute:
                        minutes[key] = minute
                        add({"type": "gold_xp", "minute": minute,
                             "gold": p.get("gold"),
                             "xp": p.get("xp") if p.get("xp") is not None else p.get("xpm"),
                             "gpm": p.get("gpm"), "xpm": p.get("xpm"),
                             "level": p.get("level")})

            # buybacks from GSI events (deduped by time + player) or a buyback flag turning on
            for ev in state.get("recent_events") or []:
                if not isinstance(ev, dict):
                    continue
                for name, val in ev.items():
                    if name in ("buyback_log", "buyback") and isinstance(val, dict):
                        t = val.get("time")
                        pid = val.get("playerid", val.get("player", "me"))
                        seen_key = ("buyback", t, str(pid))
                        if seen_key in self.seen:
                            continue
                        self.seen.add(seen_key)
                        if self.own_slot is not None:
                            pkey = "me" if str(pid) == self.own_slot else str(pid)
                        else:
                            pkey = "me" if str(pid) == "me" else str(pid)
                        new_events.append(self._emit({
                            "clock": _clock(t) if _clock(t) is not None else clock,
                            "type": "buyback", "player": pkey, "playerid": pid}))
            for p in players:
                if not isinstance(p, dict):
                    continue
                key = str(p.get("key") or p.get("slot") or "")
                if key != "me" and self.own_slot is not None and str(p.get("slot")) == self.own_slot:
                    key = "me"
                old = prev_players.get(key) if isinstance(prev_players.get(key), dict) else {}
                flag = p.get("buyback")
                if flag is True and not old.get("buyback"):
                    seen_key = ("buyback_flag", clock, key)
                    if seen_key not in self.seen:
                        self.seen.add(seen_key)
                        new_events.append(self._emit({"clock": clock, "type": "buyback", "player": key}))

            self.prev = {"players": cur_players, "minutes": minutes}
        except Exception:  # noqa: BLE001 - game memory must never break the receiver
            return new_events
        return new_events


def load_events(path_or_dir: str | Path) -> list[dict]:
    p = Path(path_or_dir)
    if p.is_dir():
        p = p / "events.jsonl"
    if not p.is_file():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if isinstance(ev, dict):
            out.append(ev)
    return out


def _subject(events: list[dict], player: str) -> str:
    if player != "me":
        return player
    if any(ev.get("player") == "me" for ev in events):
        return "me"
    return next((str(ev.get("player")) for ev in events if ev.get("player") is not None), "me")


def inventory_at(events: list[dict], minute: int, player: str = "me") -> list[str]:
    """Raw item names held by `player` at the end of `minute` (game clock minute * 60)."""
    subject = _subject(events, player)
    limit = int(minute) * 60
    held: list[str] = []
    for ev in events:
        if ev.get("player") != subject:
            continue
        clock = ev.get("clock")
        if not isinstance(clock, (int, float)) or clock > limit:
            continue
        item = ev.get("item")
        if ev.get("type") == "item_gained" and item:
            if item not in held:
                held.append(item)
        elif ev.get("type") == "item_lost" and item and item in held:
            held.remove(item)
    return held


def item_acquired_at(events: list[dict], item: str, player: str = "me") -> dict | None:
    """First time `player` gained `item` (raw item_* name or display name, case-insensitive)."""
    subject = _subject(events, player)
    want = (item or "").strip().lower()
    want_display = (display_item(want) or want).lower()
    for ev in events:
        if ev.get("type") != "item_gained" or ev.get("player") != subject:
            continue
        raw = str(ev.get("item") or "")
        disp = (display_item(raw) or raw).lower()
        if want in (raw.lower(), disp) or want_display in (raw.lower(), disp):
            clock = ev.get("clock")
            if not isinstance(clock, (int, float)):
                continue
            c = int(clock)
            return {"clock": c, "minute": c // 60 if c >= 0 else 0, "time": _fmt_time(c),
                    "item": raw, "display": display_item(raw) or raw}
    return None


def deaths_at(events: list[dict], player: str = "me") -> list[dict]:
    subject = _subject(events, player)
    out = []
    for ev in events:
        if ev.get("type") != "death" or ev.get("player") != subject:
            continue
        clock = ev.get("clock")
        if not isinstance(clock, (int, float)):
            continue
        c = int(clock)
        out.append({"clock": c, "minute": c // 60 if c >= 0 else 0, "time": _fmt_time(c),
                    "where": ev.get("where", "unknown")})
    return out


def _validate(text: str, facts: dict) -> dict:
    strings, numbers = validator.allowed_from(facts)
    ok, bad = validator.validate_text(text, strings, numbers)
    return {"text": text, "facts": facts, "ok": ok, "bad": bad}


def answer_inventory(events: list[dict], minute: int, player: str = "me") -> dict:
    raw = inventory_at(events, minute, player)
    names = [display_item(i) or i for i in raw]
    facts = {"minute": int(minute), "clock": int(minute) * 60, "items": names}
    if not names:
        text = f"At minute {int(minute)} you had no items recorded."
    elif len(names) == 1:
        text = f"At minute {int(minute)} you had {names[0]}."
    else:
        text = f"At minute {int(minute)} you had {', '.join(names[:-1])} and {names[-1]}."
    return _validate(text, facts)


def answer_item_time(events: list[dict], item: str, player: str = "me") -> dict:
    got = item_acquired_at(events, item, player)
    query_display = display_item(item) or item
    if got is None:
        facts = {"item": query_display, "found": False}
        text = f"You did not get {query_display} in the recorded timeline."
        return _validate(text, facts)
    facts = {"item": got["display"], "clock": got["clock"], "minute": got["minute"], "time": got["time"]}
    text = f"You got {got['display']} at {got['time']}."
    return _validate(text, facts)


def answer_deaths(events: list[dict], player: str = "me") -> dict:
    deaths = deaths_at(events, player)
    rows = []
    parts = []
    for d in deaths:
        where = d["where"]
        if isinstance(where, dict) and "x" in where and "y" in where:
            rows.append({"time": d["time"], "clock": d["clock"], "minute": d["minute"],
                         "where": "position", "x": where["x"], "y": where["y"]})
            parts.append(f"at {d['time']} near ({where['x']}, {where['y']})")
        else:
            rows.append({"time": d["time"], "clock": d["clock"], "minute": d["minute"],
                         "where": "unknown"})
            parts.append(f"at {d['time']} (where unknown)")
    facts = {"count": len(rows), "deaths": rows}
    if not rows:
        text = "You died 0 times in the recorded timeline."
    else:
        text = f"You died {len(rows)} times: " + ", ".join(parts) + "."
    return _validate(text, facts)


def answer_question(question: str, events: list[dict], player: str = "me") -> dict:
    """Answer a plain question from the memory timeline; every answer is validator-checked."""
    q = (question or "").strip()
    low = q.lower()
    m = re.search(r"(?:what did i have|inventory)\s+(?:at|by|in)\s*(?:minute\s*)?(\d+)", low)
    if m:
        return answer_inventory(events, int(m.group(1)), player)
    m = re.search(r"when did i (?:get|buy|complete)\s+(.+?)[?.!]*$", low)
    if m:
        item = m.group(1).strip()
        item = re.sub(r"^(?:a|an|the)\s+", "", item)
        return answer_item_time(events, item, player)
    if re.search(r"when did i die|where did i die|when and where did i die|deaths", low):
        return answer_deaths(events, player)
    return {"text": "", "facts": {}, "ok": False, "bad": [], "error": "question not understood"}


def memory_path(root: str | Path, match_id: str) -> Path:
    return Path(root) / _safe_name(match_id) / "events.jsonl"


def now_stamp() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")
