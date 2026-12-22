"""Dates and sums that have to be right to the day and the cent, worked out here and not by the model.

    {{2026-12-21 + 30 days}}         2027-01-20
    {{Dec 21, 2026 + 10 business days}}   Jan 4, 2027
    {{(12 * 27.35) * 1.07}}          351.17

The model writes the expression where the result belongs (a field, a cell, its last words); it is replaced before anything
is typed. 21 Dec: of a pile of bills entered by the handbook, one was due a day late, because "bill date plus 30 days" had
been reckoned in passing. A date comes back in the form it was written in.
"""

from __future__ import annotations

import ast
import calendar
import operator
import re
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

SPOT = re.compile(r"\{\{\s*(.+?)\s*\}\}", re.S)
FORMS = (("%Y-%m-%d", r"\d{4}-\d{1,2}-\d{1,2}"), ("%m/%d/%Y", r"\d{1,2}/\d{1,2}/\d{4}"), ("%B %d, %Y", r"[A-Z][a-z]+\.? \d{1,2},? \d{4}"), ("%d %B %Y", r"\d{1,2} [A-Z][a-z]+\.? \d{4}"))
MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m} | {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m} | {"sept": 9}
SHIFT = re.compile(r"(?i)^\s*(?:([+-])\s*(\d{1,4})\s*(business days?|working days?|days?|weeks?|months?|years?))")
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.USub: operator.neg, ast.UAdd: operator.pos}


def read_date(text: str) -> tuple[date, str, str] | None:
    """(the date, the form it is written in, what comes after it), or None."""
    for form, pattern in FORMS:
        m = re.match(rf"\s*({pattern})", text)
        if not m:
            continue
        nums, word = [int(x) for x in re.findall(r"\d+", m[1])], re.search(r"[A-Za-z]+", m[1])
        try:
            if form == "%Y-%m-%d":
                day = date(*nums)
            elif form == "%m/%d/%Y":
                day = date(nums[2], nums[0], nums[1])
            else:
                day = date(nums[1], MONTHS[word[0].lower()], nums[0])
        except (ValueError, KeyError, TypeError):
            return None
        if word and len(word[0]) <= 4 and word[0].lower() != "may":
            form = form.replace("%B", "%b")
        if form == "%m/%d/%Y" and not re.search(r"\b0\d", m[1]) and (nums[0] < 10 or nums[1] < 10):
            form = "short"                                           # 1/5/2027, not 01/05/2027
        return day, form, text[m.end():]
    return None


def write_date(day: date, form: str) -> str:
    if form == "short":
        return f"{day.month}/{day.day}/{day.year}"
    return re.sub(r"(?<=[a-z] )0(?=\d,)|^0(?=\d [A-Z])", "", day.strftime(form))


def shifted(day: date, sign: str, n: int, unit: str) -> date:
    n, unit = (-n if sign == "-" else n), unit.lower()
    if unit.startswith("day"):
        return day + timedelta(days=n)
    if unit.startswith("week"):
        return day + timedelta(weeks=n)
    if unit.startswith(("business", "working")):
        step = 1 if n >= 0 else -1
        for _ in range(abs(n)):
            day += timedelta(days=step)
            while day.weekday() >= 5:
                day += timedelta(days=step)
        return day
    months = day.month - 1 + n * (12 if unit.startswith("year") else 1)
    y, m = day.year + months // 12, months % 12 + 1
    return date(y, m, min(day.day, calendar.monthrange(y, m)[1]))    # a month after January 31 is the last of February


def number(text: str) -> float:
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.left), walk(node.right))
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](walk(node.operand))
        raise ValueError("not a sum")
    if len(text) > 400:
        raise ValueError("too long")
    plain = re.sub(r"(?<=\d),(?=\d{3}\b)|[$€£]", "", text).replace("×", "*").replace("÷", "/").replace("−", "-")
    return walk(ast.parse(re.sub(r"(\d+(?:\.\d+)?)\s*%", r"(\1/100)", plain).strip(), mode="eval"))


def work_out(what: str) -> str:
    """The result of one expression as text. ValueError when it is none."""
    got = read_date(what)
    if got:
        day, form, rest = got
        while rest.strip():
            m = SHIFT.match(rest)
            if not m:
                other = read_date(re.sub(r"^\s*(?:-|to|until)\s*", "", rest)) if re.match(r"\s*(?:-|to|until)\s", rest) else None
                if other and not other[2].strip():
                    return str(abs((day - other[0]).days)) + " days"
                raise ValueError(f"not a date to work out: {what}")
            day, rest = shifted(day, m[1], int(m[2]), m[3]), rest[m.end():]
        return write_date(day, form)
    try:
        n = round(float(number(what)) + 0.0, 6)
    except (SyntaxError, ZeroDivisionError, OverflowError, RecursionError) as exc:
        raise ValueError(f"not a sum to work out: {what}") from exc
    cents = Decimal(str(n)).quantize(Decimal("0.01"), ROUND_HALF_UP)
    return str(int(cents)) if cents == int(cents) else str(cents)


def filled_in(text: str) -> tuple[str, str]:
    """The text with every {{...}} worked out, and the first one that could not be ("" when all could)."""
    bad: list[str] = []

    def one(m) -> str:
        try:
            return work_out(m[1])
        except ValueError:
            bad.append(m[1])
            return m[0]
    return (SPOT.sub(one, text) if "{{" in text else text), (bad[0] if bad else "")
