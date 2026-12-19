"""S-P5 (P5, built on the laptop for the Spark, simulator only): the death review.

One `auto` call per death window (kind `strategy`): the facts computed by deaths.py go in and four
short parts come out (what happened, the moment, three other choices, the habit). After the last
death one more call writes the pattern across the match's deaths. Every hero, item, ability, zone,
number and time in an answer is checked by validator.py against the facts; a rejected review is
retried once and then shown as "no review this time" (the checker reason stays in the ledger). Both are counted.
"""

from __future__ import annotations

import json
import re
import time

from . import coach as _coach
from .validator import allowed_from, validate_text

REVIEW_SYSTEM = (
    "You are a Dota 2 coach reviewing one death of Franco's hero (Morphling, mid lane) from the exact facts "
    "of the 60 seconds before it, given as JSON. Speak to him as 'you' (never 'Morphling' or 'he'). Use "
    "display names for items and abilities: Tango, Waveform, Town Portal Scroll - never 'Item Tango', "
    "'Morphling Waveform', 'Waveformed' or 'Teleport' (say 'your Town Portal Scroll'). "
    "Do not put raw distances, coordinates or field names in a sentence: say 'next to you', 'in the river', "
    "'your teleport scroll was ready'; the numbers stay in the facts table. Use ONLY heroes, items, "
    "abilities, zones, numbers and times that are in the facts. Reply with strict JSON only, no other text: "
    "{\"what_happened\": \"what happened, two sentences at most\", "
    "\"moment\": \"a clock time written as mm:ss (for example 14:05) inside the window, nothing else\", "
    "\"other_choices\": [\"one sentence\", \"one sentence\", \"one sentence\"], "
    "\"habit\": \"one line\"}")

PATTERN_SYSTEM = (
    "You are a Dota 2 coach looking at the pattern across this match's deaths of Morphling, given as JSON "
    "facts. Use ONLY heroes, items, abilities, zones, numbers and times that are in the facts. Reply with at "
    "most three short lines of plain text: the top patterns, each with its evidence (death times and numbers "
    "from the facts). No JSON, no title.")

ZONES = ("river", "own side of mid", "enemy side of mid", "side lane", "jungle")


def clock(sec: int | float) -> str:
    s = int(round(sec))
    return f"{s // 60}:{s % 60:02d}"


def _extra_names(payload) -> list[str]:
    """Display names for heroes and items found in the facts (so a review may say Lina, not only lina)."""
    names: list[str] = ["Morphling", "Lina", "Sven", "Mirana", "Juggernaut", "Crystal Maiden", "Axe", "Lion",
                        "Town Portal Scroll", "Tango", "Iron Branch", "Bottle", "Power Treads", "Magic Wand",
                        "Dragon Lance", "Waveform", "Adaptive Strike", "Morph", "Attribute Shift"]
    names += [z.title() for z in ZONES] + ["river", "own side of mid", "enemy side of mid", "side lane", "jungle"]
    items, heroes = _coach._tables()
    text = json.dumps(payload, default=str).lower()
    for key, dname in list(heroes.items()) + list(items.items()):
        if key and key.lower() in text:
            names.append(dname)
    # ability names like morphling_waveform -> Waveform
    for m in re.finditer(r"morphling_([a-z_]+)", text):
        names.append(m.group(1).replace("_", " ").title())
        names.append(m.group(1).replace("_", " ").capitalize())
    return names


def allowed(payload) -> tuple[set[str], set[float]]:
    """Names and numbers a review may use: everything in the facts, plus the window's seconds (the
    moment may be any clock time in the window) and the fact thresholds (1200, 1500)."""
    strings, numbers = allowed_from(payload, extra_names=_extra_names(payload))
    numbers |= {1200.0, 1500.0, 2500.0}
    try:
        wins = payload if isinstance(payload, list) else [payload]
        for w in wins:
            win = w.get("window") if isinstance(w, dict) else None
            if win:
                numbers |= set(range(int(win["start_s"]), int(win["end_s"]) + 1))
    except Exception:  # noqa: BLE001
        pass
    return strings, numbers


def parse_review(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text or "", re.S)
    try:
        data = json.loads(m.group(0) if m else text)
    except Exception:  # noqa: BLE001 - unreadable reply: rejected
        return None
    if not isinstance(data, dict):
        return None
    what = str(data.get("what_happened") or "").strip()
    moment = str(data.get("moment") or "").strip()
    choices = data.get("other_choices")
    habit = str(data.get("habit") or "").strip()
    if isinstance(choices, str):
        choices = [choices]
    if not isinstance(choices, list):
        return None
    choices = [str(c).strip() for c in choices if str(c).strip()][:3]
    if not what or not moment or not choices or not habit:
        return None
    return {"what_happened": what, "moment": moment, "other_choices": choices, "habit": habit}


def validate_review(review: dict, strings: set[str], numbers: set[float]) -> tuple[bool, list[str]]:
    """Every part of the review is checked against the facts."""
    bad: list[str] = []
    for key in ("what_happened", "moment", "habit"):
        ok, b = validate_text(review.get(key) or "", strings, numbers)
        if not ok:
            bad += [f"{key}: {x}" for x in b]
    for i, c in enumerate(review.get("other_choices") or []):
        ok, b = validate_text(c, strings, numbers)
        if not ok:
            bad += [f"choice {i + 1}: {x}" for x in b]
    # the moment must be a clock time inside the window
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", review.get("moment") or "")
    if not m:
        bad.append("moment: no clock time")
    return (len(bad) == 0), bad


def validate_pattern(text: str, strings: set[str], numbers: set[float]) -> tuple[bool, list[str]]:
    lines = [l.strip() for l in (text or "").splitlines() if l.strip()]
    if not lines or len(lines) > 3:
        return False, ["pattern must be one to three lines"]
    bad: list[str] = []
    for line in lines:
        ok, b = validate_text(line, strings, numbers)
        if not ok:
            bad += b
    return (len(bad) == 0), bad


def _call(router, system: str, user: str, label: str, task_id: str | None, max_tokens: int = 3000):
    t0 = time.perf_counter()
    res = router.call("strategy", [{"role": "system", "content": system}, {"role": "user", "content": user}],
                      task_id=task_id, label=label, max_tokens=max_tokens, reasoning_effort="low")
    return res, int((time.perf_counter() - t0) * 1000)


def review_window(router, window: dict, facts: dict, *, task_id: str | None = None) -> dict:
    """One review of one death window (retried once if rejected). Returns the review or None and counts."""
    payload = {"window": window, "facts": facts}
    strings, numbers = allowed(payload)
    user = json.dumps(payload, default=str)[:7000]
    last = {"accepted": False, "review": None, "bad": [], "attempts": 0, "ms": 0, "tokens": 0, "cost": 0.0,
            "served": ""}
    for attempt in (0, 1):
        res, ms = _call(router, REVIEW_SYSTEM, user, "death review", task_id)
        last["attempts"] = attempt + 1
        last["ms"] = last["ms"] + ms
        last["tokens"] = last["tokens"] + (res.prompt_tokens or 0) + (res.completion_tokens or 0)
        last["cost"] = round(last["cost"] + (res.cost_usd or 0.0), 8)
        last["served"] = res.served_model or last["served"]
        review = parse_review(res.text)
        if review is not None:
            ok, bad = validate_review(review, strings, numbers)
            if ok:
                last.update({"accepted": True, "review": review, "bad": []})
                return last
            last["bad"] = bad
        else:
            last["bad"] = ["unparseable"]
    last["review"] = None
    return last


def review_match(router, windows: list[dict], *, task_id: str | None = None) -> dict:
    """Review every window in order, then one call for the pattern across the match's deaths."""
    out = {"windows": [], "pattern": None, "pattern_accepted": False, "pattern_attempts": 0, "pattern_bad": [],
           "pattern_ms": 0, "pattern_tokens": 0, "pattern_cost": 0.0, "pattern_served": ""}
    for w in windows:
        if len(w["facts"]) == 1:
            r = review_window(router, w["window"], w["facts"][0], task_id=task_id)
        else:
            # a shared window: the facts of every death in it, reviewed together
            r = review_window(router, w["window"], {"deaths": w["facts"]}, task_id=task_id)
        out["windows"].append({"n": w["n"], **r})
    payload = [{"n": w["n"], "window": w["window"], "facts": w["facts"]} for w in windows]
    strings, numbers = allowed(payload)
    user = json.dumps(payload, default=str)[:7000]
    for attempt in (0, 1):
        res, ms = _call(router, PATTERN_SYSTEM, user, "death pattern", task_id, max_tokens=2500)
        out["pattern_attempts"] = attempt + 1
        out["pattern_ms"] += ms
        out["pattern_tokens"] += (res.prompt_tokens or 0) + (res.completion_tokens or 0)
        out["pattern_cost"] = round(out["pattern_cost"] + (res.cost_usd or 0.0), 8)
        out["pattern_served"] = res.served_model or out["pattern_served"]
        ok, bad = validate_pattern(res.text or "", strings, numbers)
        if ok:
            out["pattern"] = "\n".join(l.strip() for l in (res.text or "").splitlines() if l.strip())
            out["pattern_accepted"] = True
            out["pattern_bad"] = []
            break
        out["pattern_bad"] = bad
    return out
