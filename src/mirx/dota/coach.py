"""Live Dota coach: structured facts -> one short tip from Nexus Auto (kind `strategy`).

Every tip is checked by validator.py against the facts it was given. A tip that names a hero,
item, player or number not in the facts is dropped (and counted in the ledger), not rewritten.
"""

from __future__ import annotations

import time

import json
import re
from dataclasses import dataclass, field

from ..ledger import Ledger
from ..router import Router
from .validator import allowed_from, validate_text

SYSTEM = (
    "You are a Dota 2 coach watching a live match through Game State Integration. "
    "Use ONLY the facts in the JSON. Do not name any hero, item, player or number that is not in the "
    "facts. Reply with ONE short tip (max 18 words), plain text, no quotes.")


@dataclass
class CoachStats:
    tips: int = 0
    rejected: int = 0
    rejected_examples: list[str] = field(default_factory=list)
    tokens: int = 0

    @property
    def rejection_rate(self) -> float:
        total = self.tips + self.rejected
        return self.rejected / total if total else 0.0


_ITEM_NAMES: dict[str, str] | None = None
_HERO_NAMES: dict[str, str] | None = None


def _tables() -> tuple[dict[str, str], dict[str, str]]:
    """Display names from the OpenDota tables saved in samples/ (so tips may use 'Blink Dagger')."""
    global _ITEM_NAMES, _HERO_NAMES
    if _ITEM_NAMES is None:
        from pathlib import Path
        samples = Path(__file__).resolve().parents[3] / "samples"
        items = json.loads((samples / "items.json").read_text(encoding="utf-8")) if (samples / "items.json").exists() else {}
        heroes = json.loads((samples / "heroes.json").read_text(encoding="utf-8")) if (samples / "heroes.json").exists() else []
        _ITEM_NAMES = {k: v.get("dname", k) for k, v in items.items() if isinstance(v, dict)}
        _HERO_NAMES = {}
        for h in heroes:
            _HERO_NAMES[h["name"].replace("npc_dota_hero_", "")] = h["localized_name"]
    return _ITEM_NAMES, _HERO_NAMES


def display_item(name: str | None) -> str | None:
    if not name:
        return None
    items, _ = _tables()
    return items.get(name.replace("item_", "", 1), name)


def display_hero(name: str | None) -> str | None:
    if not name:
        return None
    _, heroes = _tables()
    return heroes.get(name.replace("npc_dota_hero_", ""), name)


def facts_from_state(state: dict) -> dict:
    """Compact, self-contained facts for one tip. Every allowed name/number comes from here."""
    keys = ("clock", "level", "alive", "health", "mana", "gold", "kills", "deaths", "assists",
            "last_hits", "gpm", "xpm", "recent_events")
    facts = {k: state.get(k) for k in keys if state.get(k) is not None}
    if state.get("hero"):
        facts["hero"] = display_hero(state["hero"])
    if state.get("items"):
        facts["items"] = [display_item(i) for i in state["items"] if i and i != "item_none"]
    return facts


def key_events(prev: dict | None, cur: dict) -> list[str]:
    """What just changed: death, big gold swing, item completed."""
    out = []
    if prev:
        if prev.get("alive") is True and cur.get("alive") is False:
            out.append("hero_died")
        if prev.get("gold") is not None and cur.get("gold") is not None:
            swing = cur["gold"] - prev["gold"]
            if swing >= 500:
                out.append(f"gold_gain_{swing}")
            elif swing <= -500:
                out.append(f"gold_loss_{-swing}")
        if len(cur.get("items") or []) > len(prev.get("items") or []):
            new = [i for i in cur.get("items", []) if i not in prev.get("items", [])]
            if new:
                out.append("item_completed_" + "_".join(new))
    return out


def validate_tip(tip: str, facts: dict) -> tuple[bool, list[str]]:
    strings, numbers = allowed_from(facts)
    return validate_text(tip, strings, numbers)


class LiveCoach:
    def __init__(self, router: Router, ledger: Ledger, task_id: str = "dota-live",
                 min_interval_s: float = 20.0, every_n_posts: int = 4):
        self.router, self.ledger = router, ledger
        self.task_id, self.min_interval_s, self.every_n_posts = task_id, min_interval_s, every_n_posts
        self.prev: dict | None = None
        self.posts = 0
        self.last_tip_at: float | None = None
        self.last_ask_at: float | None = None     # last time the model was asked, accepted or not
        self.stats = CoachStats()

    def should_ask(self, cur: dict) -> bool:
        self.posts += 1
        now = time.time()
        if self.last_ask_at is not None and now - self.last_ask_at < self.min_interval_s:
            return False                      # never more than one ask per min_interval_s
        if self.last_ask_at is None:
            return True
        if self.posts % self.every_n_posts == 0:
            return True
        return bool(key_events(self.prev, cur))

    def on_state(self, state: dict) -> str | None:
        gs = state.get("game_state")
        if gs and "GAME_IN_PROGRESS" not in str(gs):
            return None                       # menus, hero select, post-game: no tips
        if state.get("clock") is None:
            return None                       # no game clock yet: nothing to advise on
        cur = facts_from_state(state)
        events = key_events(self.prev, cur)
        ask = self.should_ask(cur)
        self.prev = cur
        if not ask:
            return None
        facts = dict(cur, trigger=events or ["periodic"])
        self.last_ask_at = time.time()        # a rejected tip still counts: one ask per min_interval_s
        res = self.router.call("strategy", [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": "Facts:\n" + json.dumps(facts) + "\nGive one tip."},
        ], task_id=self.task_id, label="coach tip", max_tokens=500, reasoning_effort="low")
        self.stats.tokens += res.prompt_tokens + res.completion_tokens
        tip = " ".join(res.text.strip().splitlines()[:2]).strip().strip('"')
        ok, bad = validate_tip(tip, facts)
        if not ok or not tip:
            self.stats.rejected += 1
            if tip:
                self.stats.rejected_examples.append(f"{tip[:80]} [{','.join(bad[:4])}]")
            self.ledger.record(task_id=self.task_id, kind="gate", command="tip",
                               note=f"tip rejected: unknown facts {bad[:5]}" if tip else "tip rejected: empty")
            return None
        self.stats.tips += 1
        self.last_tip_at = time.time()
        return tip
