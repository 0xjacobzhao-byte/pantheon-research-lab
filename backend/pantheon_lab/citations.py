"""Locate a unique literal quotation, allowing whitespace variation."""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Binding:
    status: str
    span: tuple[int, int] | None = None
    text: str | None = None


def _word(ch: str) -> bool:
    return bool(re.match(r"\w", ch))


def _whole_span(text: str, start: int, end: int) -> bool:
    """Reject cuts inside words and around decimal and grouping separators."""

    def at(i):
        return text[i] if 0 <= i < len(text) else ""

    first, before = at(start), at(start - 1)
    if _word(first) and (_word(before) or (before in ".," and at(start - 2).isdigit())):
        return False
    if first in ".," and at(start + 1).isdigit() and before.isdigit():
        return False
    last, after = at(end - 1), at(end)
    if _word(last) and (_word(after) or (after in ".," and at(end + 1).isdigit())):
        return False
    return not (last in ".," and after.isdigit() and at(end - 2).isdigit())


def bind_quote(source: str, quote: str) -> Binding:
    if not isinstance(source, str) or not isinstance(quote, str) or not quote.strip():
        return Binding("invalid")
    # Look ahead so overlapping matches are visible.
    pattern = re.compile("(?=(" + r"\s+".join(map(re.escape, quote.split())) + "))")
    span = None
    for match in pattern.finditer(source):
        if _whole_span(source, *match.span(1)):
            if span is not None:
                return Binding("ambiguous")
            span = match.span(1)
    if span is None:
        return Binding("not_found")
    return Binding("anchored", span, source[slice(*span)])
