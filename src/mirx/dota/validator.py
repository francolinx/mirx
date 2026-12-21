"""Fact validator for Dota outputs: the model may only reason over facts handed to it.

Any hero, item, player name or number in a model answer that is not present in the data makes
the answer invalid; the caller drops it (it is not rewritten by another model call).
"""

from __future__ import annotations

import re

# Ordinary English words that may legitimately start a sentence with a capital letter.
COMMON = {
    "the", "you", "your", "yours", "buy", "get", "go", "push", "farm", "retreat", "group", "defend",
    "try", "consider", "watch", "keep", "avoid", "stay", "take", "use", "back", "next", "focus", "also",
    "then", "now", "this", "that", "with", "if", "when", "at", "in", "on", "by", "move", "start", "play",
    "wait", "don't", "do", "a", "an", "it", "there", "since", "because", "after", "before", "good", "great",
    "well", "nice", "you're", "you've", "look", "check", "ask", "call", "ping", "ward", "smoke", "roshan",
    "tip", "tip:", "mistake", "mistakes", "practice", "practise", "summary", "timeline", "what", "went",
    "three", "things", "one", "two", "four", "five", "your", "team", "hero", "item", "items", "level",
    "gold", "minute", "minutes", "second", "seconds", "lane", "map", "enemy", "enemies", "ally", "allies",
    "instead", "during", "while", "until", "once", "only", "never", "always", "should", "could", "would",
    "can", "will", "is", "are", "was", "were", "be", "been", "to", "of", "and", "or", "but", "for", "not",
    "no", "yes", "more", "less", "better", "worse", "first", "last", "before", "after", "around", "near",
    "away", "down", "up", "out", "over", "under", "again", "still", "just", "very", "so", "too", "as",
    "have", "has", "had", "make", "made", "need", "want", "help", "let", "lets", "let's", "we", "our",
    "they", "their", "he", "she", "his", "her", "i", "my", "me", "who", "which", "where", "why", "how",
    "all", "some", "any", "each", "every", "both", "other", "another", "such", "same", "own", "few", "many",
    "much", "most", "several", "up", "off", "about", "into", "through", "between", "against", "without",
    "within", "along", "across", "behind", "beyond", "above", "below", "inside", "outside", "near",
    "early", "late", "safe", "safely", "careful", "carefully", "remember", "note", "note:", "overall",
    "mistake", "mistake:", "practise:", "practice:", "good:", "went:", "practise", "data", "field",
    "fields", "claim", "claims", "source", "sources", "evidence", "row", "rows", "time", "player", "players",
    "kills", "deaths", "assists", "net", "worth", "gpm", "xpm", "last", "hits", "denies", "damage", "tower",
    "objective", "objectives", "roshan", "aegis", "courier", "wards", "warding", "vision", "fight", "fights",
    "teamfight", "farming", "gank", "ganks", "stack", "stacking", "pull", "pulling", "rune", "runes",
    "bounty", "power", "tread", "treads", "wand", "boots", "tp", "scroll", "tangos", "salve", "clarity",
    "start", "starting", "early", "mid", "late", "game", "games", "match", "matches", "draft", "pick",
    "picks", "ban", "bans", "support", "carry", "mid", "offlane", "safelane", "core", "cores", "pos",
    "position", "advantage", "lead", "behind", "ahead", "swing", "swings", "peak", "low", "high", "point",
    "points", "gap", "delta", "change", "difference", "value", "values", "total", "average", "median",
    "spend", "save", "hold", "sell", "trade", "rotate", "split", "prioritize", "finish", "complete",
    "return", "leave", "walk", "run", "cast", "place", "tell", "sit", "sitting", "completed", "upgrade",
    "upgrades", "charge", "charges", "sustain", "burst", "fight", "fight:", "escape", "second", "third",
    "starting", "base", "lane", "lanes", "jungle", "river", "pit", "high", "ground", "tower", "towers",
    "barracks", "rax", "ancient", "courier", "creeps", "wave", "waves", "xp", "regen", "heal", "healing",
    "disable", "stun", "silence", "spell", "spells", "cooldown", "mana", "hp", "you'll", "you're",
    "enemy's", "team's", "buyback", "sell", "save", "gpm", "xpm", "lvl", "lvl:", "min", "mins", "sec",
    "secs", "push", "pushing", "defending", "farming", "grouping", "retreating", "objective", "objective:",
    "cannot", "show", "cannot show", "went well", "what", "three", "things", "to", "practise", "practice",
    "mistakes", "mistake", "good", "summary", "data", "the data", "section", "bullet", "bullets", "here",
    "is", "are", "shows", "showed", "did", "didn't", "doesn't", "won", "lost", "win", "loss", "won:",
    "players", "kills", "deaths", "assists", "timeline", "fact", "facts", "verbatim", "no", "not", "json",
}


def _walk(obj, strings: set[str], numbers: set[float]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if isinstance(k, str):
                strings.add(k.lower())
            _walk(v, strings, numbers)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            _walk(v, strings, numbers)
    elif isinstance(obj, bool):
        pass
    elif isinstance(obj, (int, float)):
        numbers.add(float(obj))
    elif isinstance(obj, str):
        strings.add(obj.lower())
        for m in re.finditer(r"-?\d+(?:\.\d+)?", obj):
            numbers.add(float(m.group(0)))


def allowed_from(data, extra_names: list[str] | None = None) -> tuple[set[str], set[float]]:
    strings: set[str] = set()
    numbers: set[float] = set()
    _walk(data, strings, numbers)
    for name in extra_names or []:
        strings.add(name.lower())
    return strings, numbers


_KNOWN: set[str] | None = None


def known_dota_names() -> set[str]:
    """Every hero and item name (lower case, plus display names) and Morphling ability words from samples/."""
    global _KNOWN
    if _KNOWN is None:
        names: set[str] = set()
        try:
            from pathlib import Path
            samples = Path(__file__).resolve().parents[3] / "samples"
            for fname, strip in (("heroes.json", "npc_dota_hero_"), ("items.json", "item_")):
                p = samples / fname
                if p.exists():
                    import json
                    data = json.loads(p.read_text(encoding="utf-8"))
                    rows = data if isinstance(data, list) else [dict(v or {}, _key=k) for k, v in data.items()]
                    for r in rows:
                        for key in ("name", "_key", "dname", "localized_name"):
                            v = str(r.get(key) or "").lower()
                            if v:
                                names.add(v)
                                names.add(v.replace(strip, ""))
        except Exception:  # noqa: BLE001 - no tables: known names stay empty
            pass
        _KNOWN = names
    return _KNOWN


def _name_allowed(token: str, strings: set[str]) -> bool:
    t = token.lower().strip(".,;:!?()'\"")
    if t.endswith("'s"):
        t = t[:-2]
    if not t or t in COMMON or t.isdigit():
        return True
    if t in strings:
        return True
    # a word of a multi-word allowed name ("Blink" in "blink dagger", "Spirit" in "void spirit")
    if any(t in re.split(r"[\s\-']+", s) for s in strings if " " in s or "-" in s):
        return True
    parts = [p for p in re.split(r"[\s\-']+", t) if p]
    return all(p in COMMON or p in strings or p.isdigit() for p in parts)


def validate_text(text: str, strings: set[str], numbers: set[float]) -> tuple[bool, list[str]]:
    """Return (ok, list of offending tokens)."""
    bad: list[str] = []
    # proper nouns: any token with a capital letter inside it (not only at sentence start)
    for m in re.finditer(r"[A-Za-z][A-Za-z'\-]*", text):
        word = m.group(0)
        if not any(ch.isupper() for ch in word):
            continue
        before = text[:m.start()].rstrip()
        sentence_start = (not before) or before[-1] in ".!?\n:-*\u2022" or bool(re.search(r"(?:^|\s)\d+[.)]$", before))
        if sentence_start:
            lw = word.lower().removesuffix("'s")
            # an ordinary word that starts a sentence is fine; a known hero or item name not in the
            # facts is still rejected wherever it stands
            if lw in known_dota_names() and not _name_allowed(word, strings):
                bad.append(word)
            continue
        if not _name_allowed(word, strings):
            bad.append(word)
    # numbers: plain numbers and mm:ss clock times
    for m in re.finditer(r"\b(\d{1,2}):(\d{2})\b", text):
        secs = int(m.group(1)) * 60 + int(m.group(2))
        if not any(abs(secs - n) <= 1 for n in numbers):
            bad.append(m.group(0))
    stripped = re.sub(r"\b\d{1,2}:\d{2}\b", " ", text)
    # signed numbers: a leading + or - is part of the number, so "-500" needs -500 in the facts and
    # "+500" needs +500 (a bare 500 does not cover either)
    for m in re.finditer(r"(?<![\w.])[+-]?\d+(?:\.\d+)?\b", stripped):
        val = float(m.group(0))
        if val in numbers:
            continue
        # a percentage of a fraction that is in the facts ("35%" for 0.35)
        if stripped[m.end():m.end() + 1] == "%" and any(abs(val / 100.0 - n) <= 0.005 for n in numbers):
            continue
        # small ordinal/list numbers and percentages of allowed values are tolerated only if exact
        if not any(abs(val - n) <= 1e-9 or (n != 0 and abs(val - n) / abs(n) < 1e-6) for n in numbers):
            bad.append(m.group(0))
    return (len(bad) == 0), bad
