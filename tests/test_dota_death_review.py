"""P5 / S-P5 (built on the laptop for the Spark, simulator only): the death review and the /deaths page.
Offline: a fake router answers instead of `auto`."""

from __future__ import annotations

import json
from types import SimpleNamespace

from mirx.dota.death_page import render_deaths_html
from mirx.dota.death_review import parse_review, review_match, review_window, validate_pattern, validate_review
from mirx.dota.deaths import compute_deaths, write_deaths
from mirx.dota.gsi_sim import morphling_mid_samples


class FakeRouter:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def call(self, kind, messages, **kw):
        self.calls.append((kind, messages, kw))
        text = self.replies.pop(0) if self.replies else ""
        return SimpleNamespace(text=text, prompt_tokens=100, completion_tokens=40, cost_usd=0.0004,
                               served_model="m-auto")


GOOD = json.dumps({
    "what_happened": "You traded with Lina for 40 seconds while you stayed under 30% health on your side of mid. You died at 4:10 alone in lane.",
    "moment": "3:30",
    "other_choices": ["Walk back to the tower at 3:30 when your health was low.",
                      "Use the Bottle instead of trading again.",
                      "Ask an ally to rotate to mid."],
    "habit": "Walk back earlier when your health stays under 30%.",
})
BAD = json.dumps({"what_happened": "Invoker ganked mid at 4:10 and killed Morphling.", "moment": "3:30",
                  "other_choices": ["Walk back."], "habit": "Be careful."})


def _windows():
    return compute_deaths(morphling_mid_samples())


def test_a_review_naming_a_hero_not_in_the_facts_is_rejected_then_retried():
    w = _windows()[0]
    router = FakeRouter([BAD, GOOD])
    res = review_window(router, w["window"], w["facts"][0])
    assert res["accepted"] is True and res["attempts"] == 2
    assert len(router.calls) == 2 and router.calls[0][0] == "strategy"   # first answer rejected (Invoker), retried
    bad_rejected = review_window(FakeRouter([BAD, BAD]), w["window"], w["facts"][0])
    assert "Invoker" in " ".join(bad_rejected["bad"])


def test_a_review_that_never_passes_is_shown_as_no_review_rejected():
    w = _windows()[0]
    router = FakeRouter([BAD, BAD])
    res = review_window(router, w["window"], w["facts"][0])
    assert res["accepted"] is False and res["review"] is None and res["attempts"] == 2


def test_a_wrong_number_or_time_in_a_review_is_rejected():
    w = _windows()[0]
    payload = {"window": w["window"], "facts": w["facts"][0]}
    from mirx.dota.death_review import allowed
    strings, numbers = allowed(payload)
    review = parse_review(GOOD)
    ok, bad = validate_review(review, strings, numbers)
    assert ok, bad
    review["what_happened"] = "Lina killed Morphling at 9:59 after 99 seconds under 35% health."
    ok, bad = validate_review(review, strings, numbers)
    assert not ok and "9:59" in " ".join(bad)
    review2 = parse_review(GOOD)
    review2["habit"] = "Buy a Blink Dagger next time."     # not in the facts
    ok, bad = validate_review(review2, strings, numbers)
    assert not ok and any("Blink" in b for b in bad)


def test_review_wording_speaks_to_you_names_places_and_has_no_raw_keys():
    w = _windows()[0]
    from mirx.dota.death_review import allowed, display_names
    strings, numbers = allowed({"window": w["window"], "facts": w["facts"][0]})
    names = display_names(w["facts"][0])
    assert names["item_tango"] == "Tango" and names["morphling_waveform"] == "Waveform"
    for text in ("Morphling died in lane.", "He died in lane.", "Lina was within 1200 of you.",
                 "You died at x=386 in the river.", "Your tp_ready was false.",
                 "You bought item_tango.", "You used Morphling Waveform at 3:30.", "Item Tango was better."):
        r = parse_review(GOOD)
        r["what_happened"] = text
        ok, bad = validate_review(r, strings, numbers)
        assert not ok, text
    r = parse_review(GOOD)
    r["other_choices"] = ["Item Tango was a better buy."]
    assert not validate_review(r, strings, numbers)[0]


def test_the_moment_must_be_a_clock_time():
    w = _windows()[0]
    from mirx.dota.death_review import allowed
    strings, numbers = allowed({"window": w["window"], "facts": w["facts"][0]})
    review = parse_review(GOOD)
    review["moment"] = "early in the lane"
    ok, bad = validate_review(review, strings, numbers)
    assert not ok and any("moment" in b for b in bad)


def test_pattern_validation_one_to_three_lines():
    from mirx.dota.death_review import allowed
    windows = _windows()
    strings, numbers = allowed([{"n": w["n"], "window": w["window"], "facts": w["facts"]} for w in windows])
    assert validate_pattern("Two deaths in the enemy side of mid at 12:00 and 12:40.", strings, numbers)[0]
    assert not validate_pattern("", strings, numbers)[0]
    assert not validate_pattern("a\nb\nc\nd", strings, numbers)[0]
    assert not validate_pattern("Invoker was the problem at 4:10.", strings, numbers)[0]


def test_review_match_reviews_every_window_and_the_pattern():
    windows = _windows()
    generic = json.dumps({"what_happened": "You died in the window.", "moment": "0:00",
                          "other_choices": ["Back off earlier."], "habit": "Watch health."})
    replies = [generic for _ in windows] + ["Deaths repeat on the enemy side."]
    router = FakeRouter(replies)
    out = review_match(router, windows)
    assert len(out["windows"]) == 4 and all(w["accepted"] for w in out["windows"])
    assert out["pattern_accepted"] is True and "enemy side" in out["pattern"]
    assert len(router.calls) == 5


def test_deaths_page_renders_cards_map_health_facts_and_review(tmp_path):
    samples = morphling_mid_samples()
    write_deaths(samples, tmp_path / "deaths", match_id="morphling-mid-sim")
    windows = _windows()
    w0 = windows[0]
    (tmp_path / "deaths" / "reviews.json").write_text(json.dumps({
        "windows": {"1": {"accepted": True, "review": json.loads(GOOD), "bad": []},
                    "2": {"accepted": False, "review": None, "bad": ["what_happened: Invoker"]}},
        "pattern": "Two deaths at 12:00 and 12:40 share one window."}), encoding="utf-8")
    page = render_deaths_html(tmp_path, samples, "morphling-mid-sim")
    assert page.count("class='card'") >= 4 and "Death 1 - 4:10" in page
    assert "<svg class=\"map\"" in page and "<svg class=\"hp\"" in page
    assert "own side of mid" in page and "no enemy hero near" in page
    assert "What happened." in page and "no review this time" in page and "Invoker" not in page
    # display names in the facts table, never raw keys; unspent gold is a number
    assert "Tango" in page and "Waveform" in page
    assert "Item Tango" not in page and "Morphling Waveform" not in page and "item_tango" not in page
    assert "<th>Gold</th><td>" in page and "None" not in page
    assert "Pattern across this match" in page and "12:00 and 12:40" in page


def test_a_hero_not_in_the_facts_is_rejected_with_no_fixed_whitelist():
    w = _windows()[0]
    from mirx.dota.death_review import allowed, parse_review, validate_review
    strings, numbers = allowed({"window": w["window"], "facts": w["facts"][0]})
    # Axe was in the old hard-coded whitelist but is not in this window's facts
    r = parse_review(GOOD)
    r["what_happened"] = "You were stunned by Axe on your side of mid and you died."
    ok, bad = validate_review(r, strings, numbers)
    assert not ok and any("Axe" in b for b in bad)
    # a hero that IS in the facts is accepted
    r_ok = parse_review(GOOD)
    r_ok["what_happened"] = "You traded with Lina on your side of mid and died."
    ok2, bad2 = validate_review(r_ok, strings, numbers)
    assert ok2, bad2


def test_extra_names_match_whole_words_not_substrings():
    from mirx.dota.death_review import _extra_names
    assert "Lina" not in _extra_names({"note": "salination of the lane"})   # "lina" inside a word
    assert "Lina" in _extra_names({"note": "lina is mid"})
    assert "Lina" in _extra_names({"note": "npc_dota_hero_lina"})
