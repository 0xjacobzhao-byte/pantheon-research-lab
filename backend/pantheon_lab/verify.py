"""Check the financial statements in a report against supplied source text.

`verify` compares stated figures, recomputes a short list of formulas and locates
quotations. Everything else is listed as unchecked. A result describes the source
text only. It cannot show that the source is genuine or that a conclusion is sound.
"""

from __future__ import annotations

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from difflib import SequenceMatcher
from functools import lru_cache
from itertools import product

from .citations import bind_quote
from .reading import (
    EARLIER,
    METRICS,
    earlier,
    issuer,
    period_shape,
    read,
    short_name,
)

SCHEMA = "pantheon-verify/1"
LIMIT = 200_000
GROUPS = {
    "match": "matched",
    "discrepancy": "discrepant",
    "unit_mismatch": "discrepant",
    "period_mismatch": "unresolved",
    "unsupported": "unresolved",
    "ambiguous": "unresolved",
    "review": "unresolved",
}
# A written figure may round the source by at most this share of its size.
ROUNDING = Decimal("0.05")

# metric: (operation, first operand, second operand, first and second share a period)
FORMULAS = {
    "gross margin": ("ratio", "gross profit", "revenue", True),
    "operating margin": ("ratio", "operating income", "revenue", True),
    "EBITDA margin": ("ratio", "EBITDA", "revenue", True),
    "net margin": ("ratio", "net income", "revenue", True),
    "free cash flow margin": ("ratio", "free cash flow", "revenue", True),
    "payout ratio": ("ratio", "dividend per share", "earnings per share", True),
    "dividend yield": ("ratio", "dividend per share", "share price", False),
    "price to earnings": ("multiple", "share price", "earnings per share", False),
    "price to book": ("multiple", "share price", "book value per share", False),
    "price to sales": ("multiple", "market cap", "revenue", False),
    "EV/EBITDA": ("multiple", "enterprise value", "EBITDA", False),
    "net debt to EBITDA": ("multiple", "net debt", "EBITDA", False),
    "debt to equity": ("multiple", "total debt", "total equity", True),
    "free cash flow": (
        "difference",
        "operating cash flow",
        "capital expenditure",
        True,
    ),
    "net debt": ("difference", "total debt", "cash", True),
    "total equity": ("difference", "total assets", "total liabilities", True),
    "operating income": ("difference", "EBITDA", "depreciation and amortisation", True),
    "gross profit": ("difference", "revenue", "cost of sales", True),
    "fully diluted value": ("product", "token price", "total supply", False),
}
# These need a full year of the second operand, or of dividends for a yield.
_ANNUAL = {
    "price to earnings", "price to sales", "EV/EBITDA", "net debt to EBITDA",
    "dividend yield",
}  # fmt: skip
# Findings for these name the date of each input.
_DATED = _ANNUAL | {"price to book", "market cap", "fully diluted value"}
_SYMBOLS = {"ratio": "÷", "multiple": "÷", "difference": "−", "product": "×"}
_CORRECTION = re.compile(
    r"\b(?:restated?|restatement|withdrawn|withdrew|corrected|correction|erratum"
    r"|superseded|retracted|in error|no longer valid|revised|revision|amended"
    r"|(?:later|subsequently|since) (?:cut|changed|lowered|raised|reduced|increased|adjusted)"
    r"|wrong|incorrect|should (?:read|be|have been)|misstated)\b"
    r"|更正|重述|撤回|勘误|修订|修正|订正|有误|错误",
    re.IGNORECASE,
)
_BASIS = {"yoy": "year on year", "qoq": "quarter on quarter", "mom": "month on month"}
_NOUN = {"percent": "percent", "points": "percentage points", "multiple": "a multiple",
         "money": "an amount", "count": "a count", "number": "a bare number"}  # fmt: skip


def _show(value, unit, currency=""):
    """Format a normalized value for people."""
    value = Decimal(value)
    if unit == "percent":
        return f"{_trim(value)}%"
    if unit == "points":
        return f"{_trim(value)} percentage points"
    if unit == "multiple":
        return f"{_trim(value)}x"
    size, sign = abs(value), "−" if value < 0 else ""
    name = ""
    for power, label in ((12, " trillion"), (9, " billion"), (6, " million")):
        if size >= Decimal(1).scaleb(power):
            size, name = size.scaleb(-power), label
            break
    if currency == "元":
        return f"{sign}{_trim(size)}{name} yuan"
    lead = currency if currency in {"$", "¥"} else f"{currency} " if currency else ""
    return f"{sign}{lead}{_trim(size)}{name}"


def _trim(value):
    if value == value.to_integral_value():
        text = f"{value.quantize(Decimal(1)):,}"
    else:
        text = f"{value:,.4f}" if abs(value) < 1 else f"{value:,.3f}"
        text = text.rstrip("0").rstrip(".")
    return text.replace("-", "−")


def _round(value, places=2):
    return value.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)


# Places whose own currency also uses the bare symbol.
_OTHER_DOLLARS = re.compile(
    r"Singapore|Hong Kong|Australia|Canad|New Zealand|Taiwan|(?:S|HK|A|C|NT|NZ)\$"
    r"|\b(?:SGD|HKD|AUD|CAD|TWD|NZD|SGX|HKEX|ASX|TSX)\b|新加坡|香港|港|台|新元|日元|美元"
)


@lru_cache(maxsize=8)
def _names_dollar(text):
    return bool(_OTHER_DOLLARS.search(text))


def _currency(a, b, *texts):
    """'same', 'loose' (a bare symbol read by convention), 'unclear' or 'differ'."""
    if a == b:
        # Only one text may say which dollar it means.
        named = [_names_dollar(text) for text in texts]
        return "unclear" if a in ("$", "元") and len(set(named)) > 1 else "same"
    if not a or not b or "cents" in (a, b):
        return "unclear"
    loose = {"$": "USD", "元": "CNY"}
    if loose.get(a) == b or loose.get(b) == a:
        return "unclear" if any(map(_names_dollar, texts)) else "loose"
    options = {
        "$": {"USD", "SGD", "HKD", "AUD", "CAD", "NZD", "TWD"},
        "¥": {"JPY", "CNY", "元"},
        "元": {"CNY", "HKD", "TWD", "SGD", "USD", "JPY", "¥"},
    }
    return "unclear" if b in options.get(a, ()) or a in options.get(b, ()) else "differ"


def _hint(claim, source, unit):
    """Say how two figures differ, in words a reader can act on."""
    if source and claim == -source:
        return "Same size, opposite sign or direction."
    if claim < 0 and source < 0 and unit == "money":
        text = _hint(-claim, -source, unit)
        return (
            text.replace("The claim", "The negative amount claimed")
            .replace("higher", "larger")
            .replace("lower", "smaller")
        )
    if source and claim:
        ratio = claim / source
        for power in range(1, 10):
            factor = Decimal(1).scaleb(power)
            if ratio in (factor, 1 / factor):
                way = "large" if ratio > 1 else "small"
                return f"The claim is {factor:,f} times too {way}. Check the scale."
    gap = claim - source
    way = "higher" if gap > 0 else "lower"
    digits = [re.sub(r"\D", "", _trim(abs(v))) for v in (claim, source)]
    swap = sorted(digits[0]) == sorted(digits[1]) and len(set(digits[0])) > 1
    extra = " The same digits appear in a different order." if swap else ""
    if unit in {"percent", "points"}:
        word = "point" if abs(gap) == 1 else "points"
        size = abs(gap) if abs(gap) < 1 else _round(abs(gap), 1)
        return f"The claim is {_trim(size)} percentage {word} {way}.{extra}"
    if not source:
        return "The source figure is zero."
    if claim * source < 0:
        # A percentage gap has no clear meaning across zero.
        sides = ("positive", "negative") if claim > 0 else ("negative", "positive")
        return (
            f"The claim is {sides[0]}, but the source figures give a {sides[1]} amount."
        )
    return f"The claim is {_trim(_round(abs(gap / source) * 100, 1))}% {way}.{extra}"


def _values(claim, source):
    """Compare two facts that describe the same thing. Returns status, reason, notes."""
    notes = []
    if claim.unit != source.unit:
        return (
            "unit_mismatch",
            f"The claim gives {_NOUN[claim.unit]}, the source {_NOUN[source.unit]}.",
            notes,
        )
    if claim.unit == "money":
        kind = _currency(claim.currency, source.currency, claim.context, source.context)
        if kind == "differ":
            return (
                "unit_mismatch",
                f"The claim is in {claim.currency}, the source in {source.currency}. "
                "No exchange rate is assumed.",
                notes,
            )
        if kind == "unclear":
            named = [c or "no currency" for c in (claim.currency, source.currency)]
            return (
                "review",
                f"The currency is not settled: {named[0]} in the claim, "
                f"{named[1]} in the source.",
                notes,
            )
        if kind == "loose":
            notes.append("A bare $ is read as US dollars and a bare 元 as renminbi.")
        elif claim.currency in {"", "$", "¥", "元"}:
            notes.append(
                f"Both sides write {claim.currency or 'no currency'}, "
                "so the currency itself was not checked."
            )
    a, b = claim.value, source.value
    if a == b:
        return "match", "The figures agree.", notes
    gap = abs(a - b)
    same_sign = (a < 0) == (b < 0)
    if same_sign and claim.step > source.step and gap <= claim.step / 2:
        if gap <= abs(b) * ROUNDING:
            return "match", f"The claim rounds the source figure, {source.text}.", notes
        return "review", "The claim agrees only after coarse rounding.", notes
    if same_sign and claim.step < source.step and gap <= source.step / 2:
        return (
            "review",
            "The claim is more precise than the source, so the extra digits "
            "cannot be checked.",
            notes,
        )
    if (claim.approx or source.approx) and b and gap <= abs(b) * ROUNDING:
        side = "claim" if claim.approx else "source"
        return "review", f"The {side} is approximate, and the figures are close.", notes
    return "discrepancy", _hint(a, b, claim.unit), notes


def _bounds(fact):
    half = fact.step / 2
    if fact.approx:
        half = max(half, abs(fact.value) * ROUNDING)
    return fact.value - half, fact.value + half


def _judge(claim, value, low, high, unit, steps):
    """Compare a claim with a recomputed value, allowing for rounded inputs."""
    half = claim.step / 2
    if abs(claim.value - value) <= half:
        return "match", "The figure follows from the source figures.", steps
    if low <= claim.value + half and claim.value - half <= high:
        return (
            "review",
            "Within the precision of the source figures, but not equal to the result.",
            steps,
        )
    # Compare at the precision the claim uses.
    target = value.quantize(claim.step, ROUND_HALF_UP) if claim.step < 1 else value
    return "discrepancy", _hint(claim.value, target, unit), steps


def _corners(op, first, second):
    results = [op(a, b) for a, b in product(_bounds(first), _bounds(second)) if b]
    return min(results), max(results)


def _change(claim, facts):
    """Recompute a change from two stated levels."""
    pairs = []
    levels = [f for f in facts if f.metric == claim.metric and f.role == "level"]
    for now in levels:
        if now.prior or now.period != claim.period or now.scope != claim.scope:
            continue
        if claim.basis.startswith("vs "):
            before = claim.basis[3:]
        else:
            before = earlier(claim.period, claim.basis or "yoy") if claim.period else ""
        options = [now.base] if now.base else []
        if before:
            options = [f for f in levels if f.period == before] or options
        for then in options:
            # A base named in the same sentence must be the period the claim uses.
            if before and then.period and then.period != before:
                continue
            if claim.basis not in ("", "yoy") and then.period != before:
                continue
            pairs.append((now, then))
    pairs = [
        (a, b) for a, b in pairs
        if a.unit == b.unit and a.currency == b.currency and a.scope == b.scope
        and not a.problem
        and (not b.problem or b.problem == EARLIER)
    ]  # fmt: skip
    if len({(a.value, b.value) for a, b in pairs}) != 1:
        return None
    now, then = pairs[0]
    a, b = (
        _show(now.value, now.unit, now.currency),
        _show(then.value, then.unit, then.currency),
    )
    used = [now, then]
    gap = now.value - then.value
    if claim.unit == "points" or (claim.unit == "money" and now.unit == "money"):
        if claim.unit == "points" and now.unit != "percent":
            return None
        if claim.unit == "money" and _currency(claim.currency, now.currency, claim.context, now.context) not in (
            "same", "loose",
        ):  # fmt: skip
            return "unit_mismatch", "The currency differs from the source.", "", used
        unit = "points" if claim.unit == "points" else "money"
        steps = f"{a} − {b} = {_show(gap, unit, now.currency)}"
        low, high = _corners(lambda x, y: x - y, now, then)
        return *_judge(claim, gap, low, high, unit, steps), used
    if claim.unit != "percent":
        return None
    if claim.loss and now.value < 0 and then.value < 0:
        rate = (now.value / then.value - 1) * 100
        steps = f"{b} → {a}: the loss changed by {_trim(_round(rate))}%"
        low, high = _corners(lambda x, y: (x / y - 1) * 100, now, then)
        return *_judge(claim, rate, low, high, "percent", steps), used
    if claim.loss or then.value <= 0:
        why = (
            "zero" if then.value == 0 else "negative" if then.value < 0 else "a profit"
        )
        return (
            "review",
            f"The starting figure is {why}, so a percentage change has no clear meaning.",
            f"{b} → {a}",
            used,
        )
    rate = gap / then.value * 100
    steps = f"({a} − {b}) ÷ {b} = {_trim(_round(rate))}%"
    low, high = _corners(lambda x, y: (x - y) / y * 100, now, then)
    status, reason, steps = _judge(claim, rate, low, high, "percent", steps)
    if (
        status == "match"
        and not claim.basis
        and period_shape(claim.period)[0] != "year"
    ):
        status, reason = "review", "The claim leaves out the comparison: year on year."
    if now.unit == "percent":
        moved = (
            f"{_trim(gap)} percentage points, or {_trim(_round(rate))}% relative to {b}"
        )
        steps = f"{b} → {a} is {moved}"
        if status == "match" and abs(gap - rate) > claim.step / 2:
            reason = "Correct as a relative change. It is not a change in points."
        elif status != "match" and abs(claim.value - gap) <= claim.step / 2:
            status = "unit_mismatch"
            reason = "The change is in percentage points, not percent."
    return status, reason, steps, used


def _rules(metric):
    if metric == "market cap":
        return [
            ("product", "share price", "shares outstanding", False),
            ("product", "token price", "circulating supply", False),
        ]
    return [FORMULAS[metric]] if metric in FORMULAS else []


def _formula(claim, facts):
    """Recompute a ratio, difference or product from stated operands."""
    for op, first, second, same in _rules(claim.metric):
        sides = []
        for name in (first, second):
            sides.append([
                f for f in facts
                if f.metric == name and f.role == "level" and not f.problem
                and (f.scope == claim.scope or not claim.scope and f.scope in _SHARES)
            ])  # fmt: skip
        # Equal inputs give equal results, and long texts repeat them often.
        usable = [
            list({
                (f.period, f.value, f.step, f.unit, f.currency): f for f in reversed(side)
                if not claim.period or f.period == claim.period or _spot(f)
            }.values())[::-1]
            for side in sides
        ]  # fmt: skip
        if same and not claim.period:
            usable = [[f for f in side if not f.period] for side in usable]
        if len(usable[0]) * len(usable[1]) > 10_000:
            return "ambiguous", "The source gives too many possible inputs.", "", []
        pairs = [
            (a, b) for a, b in product(*usable) if not same or a.period == b.period
        ]
        if not pairs:
            if all(sides) and same:
                used = [sides[0][0], sides[1][0]]
                if used[0].period == used[1].period:
                    side = "claim" if not claim.period else "source"
                    if claim.period and used[0].period:
                        return (
                            "period_mismatch",
                            f"The claim is for {claim.period}. "
                            f"The source inputs are for {used[0].period}.",
                            "",
                            used,
                        )
                    return "review", f"The {side} does not name a period.", "", used
                return (
                    "period_mismatch",
                    f"{first} and {second} are not given for the same period.",
                    "",
                    used,
                )
            continue
        if len({(a.value, b.value) for a, b in pairs}) != 1:
            return "ambiguous", "The source gives more than one possible input.", "", []
        a, b = pairs[0]
        used = [a, b]
        flow = a if claim.metric == "dividend yield" else b
        if claim.metric in _ANNUAL and period_shape(flow.period)[0] != "year":
            what = flow.period or "no stated period"
            return (
                "period_mismatch",
                f"{flow.metric} covers {what}. This measure needs a full year.",
                "",
                used,
            )
        # Market prices and share counts change, so their dates must not conflict.
        dates = {f.period for f in used if METRICS[f.metric][0] in {"point", "count"}}
        if period_shape(claim.period)[0] == "date" and dates - {claim.period}:
            return "review", f"Not every input is dated {claim.period}.", "", used
        if len(dates - {""}) > 1:
            return "review", "The inputs are from different dates.", "", used
        years = [int(y) for f in used for y in re.findall(r"20\d\d", f.period)[:1]]
        if len(years) == 2 and not 0 <= max(years) - min(years) <= 1:
            return "period_mismatch", "The inputs are years apart.", "", used
        money = [f.currency for f in used if f.unit == "money"]
        currency = money[0] if money else ""
        if len(money) > 1 and _currency(*money, a.context) not in ("same", "loose"):
            return "review", "The inputs are not in one stated currency.", "", used
        x = _show(a.value, a.unit, a.currency)
        y = _show(b.value, b.unit, b.currency)
        if op in {"ratio", "multiple"}:
            if b.value <= 0 or (
                op == "multiple" and a.value <= 0 and first != "net debt"
            ):
                return (
                    "review",
                    f"{second if b.value <= 0 else first} is zero or negative, "
                    "so this ratio is not meaningful.",
                    f"{x} ÷ {y}",
                    used,
                )
            factor = 100 if op == "ratio" else 1
            unit = "percent" if op == "ratio" else "multiple"
            if claim.unit != unit:
                if claim.unit == "percent" and op == "multiple":
                    factor, unit = 100, "percent"
                else:
                    return None
            fn = lambda p, q, factor=factor: p / q * factor  # noqa: E731
        else:
            unit = "money"
            if claim.unit != "money":
                return None
            if _currency(claim.currency, currency, claim.context, a.context) not in (
                "same",
                "loose",
            ):
                return (
                    "unit_mismatch",
                    f"The inputs are in {currency or 'no stated currency'}, "
                    f"the claim in {claim.currency or 'no stated currency'}.",
                    "",
                    used,
                )
            if op == "difference" and b.value < 0:
                return "review", f"{second} is written as a negative.", "", used
            fn = (lambda p, q: p - q) if op == "difference" else (lambda p, q: p * q)
        value = fn(a.value, b.value)
        shown = _round(value) if unit != "money" else value
        steps = f"{x} {_SYMBOLS[op]} {y} = {_show(shown, unit, currency)}"
        low, high = _corners(fn, a, b)
        status, reason, steps = _judge(claim, value, low, high, unit, steps)
        if (
            claim.metric == "market cap"
            and status == "discrepancy"
            and first == "token price"
        ):
            for supply in facts:
                if (
                    supply.metric in {"total supply", "maximum supply"}
                    and not supply.problem
                ):
                    diluted = a.value * supply.value
                    if abs(diluted - claim.value) <= claim.step / 2:
                        reason = (
                            f"The claim uses {supply.metric}. Market cap uses the "
                            "circulating supply."
                        )
        return status, reason, steps, used
    return None


# An earnings multiple may use either share count. The note names the one used.
_SHARES = ((), ("diluted",), ("basic",))


def _spot(fact):
    """A market price needs no reporting period."""
    return METRICS[fact.metric][0] == "point" and (
        not fact.period or period_shape(fact.period)[0] == "date"
    )


def _scope_note(claim, source):
    extra = [w for w in claim.scope if w not in source.scope]
    missing = [w for w in source.scope if w not in claim.scope]
    parts = []
    for side, words in (("claim", extra), ("source", missing)):
        # A quotation is held as an empty word.
        if text := " ".join(w for w in words if w):
            parts.append(f"The {side} adds “{text}”.")
        elif words:
            parts.append(f"The {side} adds a quotation.")
    if not parts:
        parts.append("The words come in a different order.")
    return " ".join(parts)


def _tentative(claim, source):
    status, reason, _ = _values(claim, source)
    if status == "match":
        return "The figures agree"
    if status == "discrepancy":
        return "The figures differ"
    return "The figures are not directly comparable"


def _trend(claim, source, facts):
    """'Fell to 5%' also states a direction. Check it or say it was not checked."""
    if not claim.trend:
        return None
    what = "level" if claim.role == "level" else "figure"
    if source.trend == claim.trend:
        return None
    if source.trend:
        return "discrepancy", f"The {what} agrees, but the source moves the other way."
    before = source.base if claim.role == "level" else None
    before = before or next(
        (
            f for f in facts
            if f.metric == claim.metric and f.role == claim.role and not f.problem
            and f.scope == source.scope and f.unit == source.unit
            and f.currency == source.currency
            and claim.period and f.period == earlier(claim.period)
        ),
        None,
    )  # fmt: skip
    if not before:
        return (
            "review",
            f"The {what} agrees. The source does not state the direction.",
        )
    moved = (source.value > before.value) - (source.value < before.value)
    if moved == claim.trend:
        return None
    if not moved:
        return "discrepancy", f"The {what} agrees, but the source shows no change."
    return "discrepancy", f"The {what} agrees, but the source moves the other way."


def _check(claim, facts):
    """Return status, reason, source fact, calculation, operands and notes."""

    def result(status, reason, source=None, steps="", used=(), notes=()):
        return status, reason, source, steps, list(used), list(notes)

    if claim.problem:
        return result("review", claim.problem)
    if claim.basis in {"qoq", "mom"} and period_shape(claim.period)[0] == "year":
        return result("review", "A full year has no quarterly or monthly comparison.")
    pool = [f for f in facts if f.metric == claim.metric and f.loss == claim.loss]
    if not claim.metric:
        # An unknown label is compared only with the very same words.
        facts = pool = [f for f in pool if claim.scope and f.scope == claim.scope]
        if not pool or not re.search(r"[^\W\d_]{3}|[\u3400-\u9fff]{2}", claim.label):
            return result(
                "review", "The checker does not know what this figure measures."
            )
    direct = [f for f in pool if f.role == claim.role and not f.problem]
    timed = [f for f in direct if f.period == claim.period]
    exact = [f for f in timed if f.scope == claim.scope]
    if claim.basis and any(f.basis == claim.basis for f in exact):
        exact = [f for f in exact if f.basis == claim.basis]
    if exact:
        # Restating one figure in two scales or roundings is not a conflict.
        alike = [f for f in exact if f.unit == claim.unit] or exact
        first = min(alike, key=lambda f: f.step)
        distinct = {(f.value, f.step, f.unit, f.currency): f for f in alike}
        if any(_values(f, first)[0] != "match" for f in distinct.values()):
            return result(
                "ambiguous", "The source gives more than one figure for this.", first
            )
        status, reason, notes = _values(claim, first)
        if status == "unit_mismatch" and claim.role == "change":
            again = _change(claim, facts)
            if again and again[0] != "review":
                return result(again[0], again[1], None, again[2], again[3])
        whole_year = period_shape(claim.period)[0] == "year"
        if status == "discrepancy" and claim.role == "change":
            # Growth against another base is a different figure, not a wrong one.
            usual = "yoy" if whole_year else ""
            sides = [f.basis or usual for f in (claim, first)]
            if sides[0] != sides[1] and all(sides):
                status = "match"
        if status == "match" and claim.basis != first.basis:
            if claim.basis and first.basis:
                return result(
                    "period_mismatch",
                    "The comparison periods differ: "
                    f"{_BASIS.get(claim.basis, claim.basis)} in the claim, "
                    f"{_BASIS.get(first.basis, first.basis)} in the source.",
                    first,
                )
            if not claim.basis and not (whole_year and first.basis == "yoy"):
                basis = _BASIS.get(first.basis, first.basis)
                return result(
                    "review", f"The claim leaves out the comparison: {basis}.", first
                )
            elif claim.basis and not (whole_year and claim.basis == "yoy"):
                return result(
                    "review", "The source does not state the comparison period.", first
                )
        if status == "match" and (turn := _trend(claim, first, facts)):
            return result(turn[0], turn[1], first, notes=notes)
        if status == "discrepancy":
            other = {
                f.period for f in direct
                if f.scope == claim.scope and f.period and f.period != claim.period
                and _values(claim, f)[0] == "match"
            }  # fmt: skip
            if len(other) == 1:
                reason = f"The source gives this figure for {other.pop()}, not {claim.period}."
        return result(status, reason, first, notes=notes)
    derived = (
        _change(claim, facts) if claim.role == "change" else _formula(claim, facts)
    )
    if derived:
        status, reason, steps, used = derived
        notes = []
        if used and claim.metric in _DATED:
            dated = ", ".join(f"{f.metric} {f.period or 'undated'}" for f in used)
            notes.append(f"Inputs: {dated}.")
        if status == "match" and claim.trend:
            status, reason = (
                "review",
                "The level agrees. The direction was not checked.",
            )
        return result(status, reason, None, steps, used, notes)
    if timed:
        near = min(timed, key=lambda f: len(set(f.scope) ^ set(claim.scope)))
        return result(
            "review",
            f"{_tentative(claim, near)}, but the wording may describe something else. "
            f"{_scope_note(claim, near)}",
            near,
        )
    if direct:
        near = [f for f in direct if f.scope == claim.scope] or direct
        blank = [f for f in near if not f.period]
        vague = re.fullmatch(r"Q[1-4]|9M", claim.period or "")
        if vague:
            return result(
                "review", f"The claim does not say which {claim.period}.", near[0]
            )
        if not claim.period or blank:
            source = blank[0] if blank else near[0]
            side = "claim" if not claim.period else "source"
            return result(
                "review",
                f"{_tentative(claim, source)}, but the {side} does not name a period.",
                source,
            )
        shape, family = period_shape(claim.period)
        loose = [
            f for f in near
            if period_shape(f.period)[0] == shape and period_shape(f.period)[1] != family
        ]  # fmt: skip
        if loose:
            return result(
                "review",
                f"{claim.period} and {loose[0].period} may cover different months.",
                loose[0],
            )
        year = claim.period[-4:]
        parts = {
            f.period for f in near
            if f.period.endswith(year) or not re.search(r"\d{4}", f.period)
        }  # fmt: skip
        if claim.role == "level" and len(parts) > 1:
            names = " and ".join(sorted(parts))
            return result(
                "review",
                f"The source gives {names}. They might be combined to reach this.",
                near[0],
            )
        names = ", ".join(sorted({f.period for f in near}))
        return result(
            "period_mismatch",
            f"The claim is for {claim.period}. The source gives {names}.",
            near[0],
        )
    broken = [f for f in pool if f.role == claim.role and f.problem]
    if broken:
        return result(
            "review",
            f"The source figure needs a reader: {broken[0].problem}",
            broken[0],
        )
    inputs = {n for rule in _rules(claim.metric) for n in rule[1:3]}
    if claim.role == "change" and pool or any(f.metric in inputs for f in facts):
        return result(
            "review",
            "The source does not state this figure. It has related figures that the "
            "checker cannot combine safely.",
        )
    kind = "change in " if claim.role == "change" else ""
    return result(
        "unsupported",
        f"No {kind}{claim.metric or claim.label} was found in the source.",
    )


_NEGATION = re.compile(
    r"(?:\b(?:not|never|no|cannot|unable|without)|n['’]t|[不没未无]有?)\s*$", re.I
)


_REJECTION = re.compile(
    r"\b(?:not|never|no|without|cannot|unable|den(?:y|ied|ies)|reject(?:s|ed)?|false(?:ly)?"
    r"|disput\w+|refut\w+|failed|if|unless|doubt\w*|unlikely|hardly|question\w*)\b"
    r"|n['’]t\b|否认|怀疑|质疑|拒绝|并非|没有|不|未|如果",
    re.IGNORECASE,
)


_SPOKE = re.compile(
    r"(?P<who>[^,;:，。]*?)\s*(?:\b(?:said|says?|stated|states|told|wrote|writes|added|argued"
    r"|claimed|claims?|warned|noted)\b|表示|称|认为|指出)",
    re.IGNORECASE,
)


def _plain(text):
    return " ".join(re.findall(r"\w+", text.lower()))


def _quote(source, passages, text, around=""):
    """Locate a quotation, or show the closest source wording."""
    # Final punctuation inside quotation marks often belongs to the report.
    binding = bind_quote(source, text)
    if binding.status == "not_found" and text.rstrip()[-1:] in ".,，。;":
        binding = bind_quote(source, text.rstrip()[:-1])
    if binding.status == "anchored":
        before = source[max(0, binding.span[0] - 20) : binding.span[0]]
        sentence = next((p for p in passages if p[0] <= binding.span[0] < p[1]), None)
        lead = source[sentence[0] : binding.span[0]] if sentence else ""
        if cut := _NEGATION.search(before):
            word = cut.group().strip()
            return (
                "altered",
                f"The source has “{word}” just before these words.",
                binding.span,
            )
        if turn := _REJECTION.search(lead):
            return (
                "ambiguous",
                f"Found, but the source sentence also says “{turn.group().strip()}”.",
                binding.span,
            )
        spoke = _SPOKE.match(" ".join(lead.split())[:2000])
        who = spoke["who"].strip() if spoke else ""
        if who and _plain(who) not in _plain(around):
            return (
                "ambiguous",
                f"Found, but the source attributes these words to “{who}”.",
                binding.span,
            )
        return (
            "anchored",
            "Found word for word. This does not support a conclusion.",
            binding.span,
        )
    if binding.status == "ambiguous":
        return "ambiguous", "These words appear more than once in the source.", None
    if binding.status == "invalid":
        return "invalid", "The quotation is empty.", None

    def units(body):
        found = list(re.finditer(r"[\u3400-\u9fff]|[\w.,%$€£¥-]*\w%?", body))
        return [m.group().lower() for m in found], [m.span() for m in found]

    # Share of the quoted words that one passage contains in the same order.
    (words, _), best, where = units(text), 0.0, None
    known = set(words)
    for start, end in passages:
        near, at = units(source[start:end])
        if len(known & set(near)) < 0.5 * len(known):
            continue
        matcher = SequenceMatcher(None, words, near, autojunk=False)
        blocks = [b for b in matcher.get_matching_blocks() if b.size]
        score = sum(b.size for b in blocks) / len(words or "-")
        if score > best:
            # Keep room for quoted words that changed at either end.
            head = max(0, blocks[0].b - blocks[0].a)
            tail = blocks[-1].b + len(words) - blocks[-1].a - 1
            best = score
            where = (start + at[head][0], start + at[min(tail, len(at) - 1)][1])
    if best >= 0.7 and len(words) >= 4:
        return (
            "altered",
            "Not in the source as written. The closest wording differs.",
            where,
        )
    return "not_found", "These words are not in the source.", None


def _side(fact):
    return {
        "text": fact.text,
        "span": list(fact.span),
        "passage": list(fact.passage),
        "metric": fact.metric or fact.label,
        "kind": fact.role,
        "value": format(fact.value.normalize(), "f"),
        "unit": fact.unit,
        "currency": fact.currency or None,
        "period": fact.period or None,
        "period_from": fact.period_from or None,
    }


def verify(source: str, report: str, *, subject: str | list[str] = ()) -> dict:
    """Check `report` against `source` and return a JSON-ready result.

    `subject` names the company both texts are about, so that "Aster Works revenue"
    and "revenue" can be compared. Without it a name on one side needs review.
    """
    if not isinstance(source, str) or not isinstance(report, str):
        raise TypeError("source and report must be text")
    if max(len(source), len(report)) > LIMIT:
        raise ValueError(f"Each text can hold at most {LIMIT:,} characters")
    with localcontext() as context:
        context.prec = 80
        return _verify(source, report, subject)


def _verify(source, report, subject):
    subject = [subject] if isinstance(subject, str) else list(subject)
    named = "caller" if subject else None
    if not subject and (name := issuer(source, report)):
        subject = [n for n in (name, short_name(name, source, report)) if n]
        named = "source"
    exact = named == "source"
    evidence = read(source, subject=subject, exact=exact)
    claims = read(report, quotes=True, subject=subject, exact=exact)
    warning = _CORRECTION.search(source)
    findings, unread = [], list(claims.unread)
    for claim in claims.facts:
        status, reason, fact, steps, used, notes = _check(claim, evidence.facts)
        context = []
        for words, span, cause in [
            a for f in ([fact] if fact else used) for a in f.after
        ]:
            if words and not any(words == w for w, _, _ in claim.after):
                context.append(source[slice(*span)].strip())
                if status == "match" and cause is not True:
                    status = "review"
                    reason = "The figures agree, but the source qualifies its figure."
        mirrored = [w for w, _, _ in fact.after] if fact else []
        unread += [
            span for words, span, why in claim.after
            if why != "figure" and (words not in mirrored or not words)
        ]  # fmt: skip
        frames = [span for f in ([fact] if fact else used) for span in f.frame]
        same = {_plain(report[slice(*span)]) for span in claim.frame}
        frames = [span for span in frames if _plain(source[slice(*span)]) not in same]
        if frames and GROUPS[status] != "unresolved":
            status = "review"
            reason = "A nearby source sentence may change what this figure covers."
        context += [source[slice(*span)].strip() for span in dict.fromkeys(frames)]
        if status == "match" and warning:
            status = "review"
            reason = (
                "The figures agree, but the source mentions a correction: "
                f"“{warning.group()}”."
            )
        if (
            status == "match"
            and not claim.approx
            and any(f.approx for f in ([fact] if fact else used))
        ):
            status = "review"
            reason = (
                "The source figure is approximate. The claim states it as exact."
                if fact
                else "A source figure is approximate. The claim states an exact result."
            )
        if any(f.problem == EARLIER for f in used):
            notes.append("The source does not name the earlier period.")
        for cell in ([fact] if fact else used):
            if cell.period_from == "column":
                amount = format(cell.value.normalize(), "f")
                notes.append(
                    f"Table cell “{cell.text}” reads as {cell.currency} {amount} "
                    f"for {cell.period}, using the table's own headers or caption."
                )
        read_as = {
            name: side.period
            for side, name in ((claim, "report"), (fact, "source"))
            if side and side.period_from in {"only", "heading"}
        }
        if len(read_as) == 2 and len(set(read_as.values())) == 1:
            notes.append(
                f"Neither text dates this figure. Both read as {claim.period}."
            )
        else:
            notes += [
                f"The {name} does not date this figure. Read as {period}."
                for name, period in read_as.items()
            ]
        findings.append(
            {
                "status": status,
                "group": GROUPS[status],
                "reason": reason,
                "claim": _side(claim),
                "source": _side(fact) if fact else None,
                "calculation": steps or None,
                "operands": [_side(f) for f in used],
                "source_context": context,
                "notes": notes,
            }
        )
    quotes = []
    for n, (start, end) in enumerate(claims.quotes):
        text = report[start:end]
        status, reason, span = _quote(
            source,
            # The search for similar wording is slow, so it has a limit.
            evidence.passages[:400] if n < 100 and end - start < 2000 else [],
            text,
            next((report[a:b] for a, b in claims.passages if a <= start < b), ""),
        )
        quotes.append(
            {
                "status": status,
                "reason": reason,
                "text": text,
                "span": [start, end],
                "source_span": list(span) if span else None,
                "source_text": source[slice(*span)] if span else None,
            }
        )
    unchecked = []
    for start, end in sorted(set(unread)):
        # A quotation has its own result, so list only the words around it.
        for quote in claims.quotes:
            if start < quote[0] and quote[1] < end <= quote[1] + 2:
                end = quote[0] - 1
        while end > start and (
            report[end - 1].isspace() or report[end - 1] in ".,;。，；"
        ):
            end -= 1
        if end > start:
            unchecked.append({"text": report[start:end], "span": [start, end]})
    groups = [f["group"] for f in findings]
    altered = sum(q["status"] == "altered" for q in quotes)
    loose = sum(q["status"] not in {"anchored", "altered"} for q in quotes)
    summary = {
        "statements": len(claims.passages) - len(claims.references),
        "figures": len(findings),
        "matched": groups.count("matched"),
        "discrepant": groups.count("discrepant"),
        "unresolved": groups.count("unresolved"),
        "unchecked": len(unchecked),
        "quotes": len(quotes),
        "source_unread": len(evidence.unread)
        + sum(not f.metric for f in evidence.facts),
        "quotes_found": sum(q["status"] == "anchored" for q in quotes),
    }
    if summary["discrepant"] or altered:
        outcome = "discrepancy"
    elif summary["unresolved"] or unchecked or loose:
        outcome = "unresolved"
    elif findings:
        outcome = "matched"
    else:
        outcome = "unresolved" if quotes else "empty"
    return {
        "schema": SCHEMA,
        "outcome": outcome,
        "subject": {"names": subject, "from": named} if named else None,
        "summary": summary,
        "findings": findings,
        "quotes": quotes,
        "unchecked": unchecked,
        "references": [report[a:b] for a, b in claims.references],
        "limits": [
            "Checked against the supplied source only. The source itself was not verified.",
            "Unchecked wording may be wrong. Causes, forecasts and advice are never checked.",
        ],
    }
