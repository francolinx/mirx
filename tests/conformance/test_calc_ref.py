"""Offline check of the shared conformance helper `calc_ref` (no desktop needed)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_conformance import calc_ref  # noqa: E402


def test_calc_ref_skips_a_longer_label_that_merely_contains_the_digit():
    obs = {"elements": {"#1": "Button: 10 to the X", "#2": "Button: 1", "#3": "Button: Equals"}}
    assert calc_ref(obs, "1") == "#2"
    assert calc_ref(obs, "Equals") == "#3"


def test_calc_ref_accepts_the_parenthesised_description_form():
    obs = {"elements": {"#1": "Button: + (Add)", "#2": "Button: +/−"}}
    assert calc_ref(obs, "+") == "#1"


def test_calc_ref_raises_when_the_button_is_missing():
    obs = {"elements": {"#1": "Button: 10 to the X"}}
    with pytest.raises(AssertionError, match="no Calculator button"):
        calc_ref(obs, "1")
