"""Conservative English figure checks for short, single-issuer excerpts."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from decimal import Decimal

from .citations import bind_quote

# Financial scales and point normalization adapted from Pantheon Research.
_SCALES = {
    "trillion": 12,
    "tn": 12,
    "billion": 9,
    "bn": 9,
    "b": 9,
    "million": 6,
    "mn": 6,
    "m": 6,
    "mm": 6,
    "thousand": 3,
    "k": 3,
}
_CURRENCY = {"$": "USD", "US$": "USD", "€": "EUR", "£": "GBP"}
# Text copied from PDFs often uses a typographic dash where a minus sign is meant.
_DASHES = "‐‑‒–—―﹣－⁻"
_SIGN = rf"[+−{_DASHES}-]"
_FIGURE = re.compile(
    rf"(?<![\w$€£+−{_DASHES}-])(?<!\d[.,])(?:(?P<sign>{_SIGN})\s*)?"
    rf"(?:(?P<cur>US\$|\$|USD|EUR|GBP|AUD|CAD|€|£)\s*(?:(?P<inner>{_SIGN})\s*)?)?"
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)(?![.,]\d)"
    r"(?:\s*(?P<unit>percentage points?|ppts?|pp|basis points?|bps?|per cent|percent|%"
    r"|trillion|billion|million|thousand|tn|bn|mn|mm|[bmk]))?(?!\w)",
    re.IGNORECASE,
)
_METRIC = re.compile(
    r"\b((?:revenue|earnings(?: per share)?|net income)(?: growth)?"
    r"|operating margin|credit losses)\b",
    re.IGNORECASE,
)
# A bare number needs a direct link to a metric. Exclude intervening page,
# reference and identifier labels, and never infer a unit from the source.
_VALUE_CONTEXT = re.compile(
    r"[\s:=]*(?:(?:was|were|is|are|of|at|stood|reached|totaled|reported|grew|rose|"
    r"increased|fell|declined|decreased|up|down|by|to|from|approximately|about)\s+)*",
    re.IGNORECASE,
)
_PERIOD = re.compile(r"\b(?:Q[1-4]\s+)?(?:FY\s*)?20\d\d\b|\bQ[1-4]\b", re.IGNORECASE)
_UP = re.compile(r"\b(grew|rose|increased|up|higher|widened)\b", re.IGNORECASE)
_DOWN = re.compile(r"\b(fell|declined|decreased|down|lower|narrowed)\b", re.IGNORECASE)
_CHANGE = re.compile(
    r"(?:.*\W)?(?:grew|rose|increased|up|higher|widened|fell|declined|decreased|down|lower|narrowed)(?:\s+by)?\s+",
    re.IGNORECASE | re.DOTALL,
)
_UNCERTAIN = re.compile(
    r"\b(if|could|may|might|not|because|due to|forecast|expected|projected|driven by)\b",
    re.IGNORECASE,
)
# Sentence ends. List items start a new passage even without a full stop.
_BREAK = re.compile(
    r"[.!?;](?=\s|$)|[。！？；]"
    r"|\n(?=[ \t]*(?:[-*•]|\d{1,3}[.)])[ \t]+\**[^\W\d_])"
)
_ABBREVIATION = re.compile(
    r"(?:\b[A-Za-z]\.[A-Za-z]|\b(?:Inc|Corp|Ltd|Co|vs|approx|est|No|Mr|Ms|Dr|St))$"
    r"|(?:^|\n)[ \t]*\d{1,3}$"
)
_BULLET = re.compile(r"\s*(?:[-*•]|\d{1,3}[.)])[ \t]+(?=\**[^\W\d_])")
# Coverage accounting. Words here carry no claim once the linked figure is checked.
_CONTEXT_WORD = re.compile(
    r"\b(?:was|were|is|are|of|at|stood|reached|totaled|reported|grew|rose|increased"
    r"|fell|declined|decreased|up|down|by|to|from)\b",
    re.IGNORECASE,
)
# Only this punctuation is harmless. Any other symbol can change meaning, so it
# counts as unread wording.
_LIGHT = re.compile(
    r"(?:\b(?:in|for|the|during|and|while)\b"
    r"|[\s.,;:!'\"“”‘’*_`•()\[\]。，；：！、（）])+",
    re.IGNORECASE,
)
_GROWS = {"revenue", "earnings", "earnings per share", "net income"}
_LOCATOR = re.compile(
    r"\s*(?:(?:see\s+)?(?:page|pages|p\.|pp\.|note|table|figure|exhibit|section)\s+\d+"
    r"|(?:(?:revenue|document|source|filing|report)\s+)?(?:reference|id)\s+\d+"
    r"(?:\s+in\s+(?:19|20)\d\d)?)\s*[.;]?\s*",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Figure:
    raw: str
    value: Decimal
    unit: str
    metric: str
    period: str
    direction: int
    span: tuple[int, int]
    uncertain: bool


def _normalize(match):
    cur = (match["cur"] or "").upper()
    unit = (match["unit"] or "").lower()
    sign = match["sign"] or match["inner"] or ""
    sign = "-" if sign and sign != "+" else sign
    literal = sign + match["num"].replace(",", "")
    if not unit and not cur:
        return Decimal(literal), "missing"
    if unit in _SCALES or not unit:
        kind = _CURRENCY.get(cur, cur or "amount")
        power = _SCALES.get(unit, 0)
    elif unit in {"%", "percent", "per cent"}:
        kind, power = "percent", 0
    else:
        kind, power = "points", 0 if unit.startswith("b") else 2
    return Decimal(f"{literal}e{power}"), kind


def _plain(before, after):
    """True if the figure stands alone, with ordinary text on both sides."""
    if before.endswith("**") and after.startswith("**"):
        before, after = before[:-2], after[2:]
    lead = before.rstrip().removesuffix("**").rstrip()
    return (
        (not before or before[-1].isspace())
        and (not lead or lead[-1].isalnum() or lead[-1] in ":,=")
        and bool(re.match(r"[.,;:!。，；：！]?(?:\s|$|(?<=[。，；：！]))", after))
        # A loose mark after the figure may be a footnote or an open bracket.
        and not re.match(
            r"[\s.,;:!]+(?:\*(?!\*)|[)\]）]|[_([†‡](?=[\s.,;:!]|$))", after
        )
    )


def _passages(text):
    """Yield (start, end) for each sentence or list item."""
    start = 0
    for stop in _BREAK.finditer(text):
        before = text[max(start, stop.start() - 16) : stop.start()]
        if stop.group() == "." and _ABBREVIATION.search(before):
            continue
        yield start, stop.end()
        start = stop.end()
    if start < len(text):
        yield start, len(text)


def _figures(text):
    for start, end in _passages(text):
        bullet = _BULLET.match(text, start, end)
        start = bullet.end() if bullet else start
        line = text[start:end]
        periods = {re.sub(r"\s", "", p.upper()) for p in _PERIOD.findall(line)}
        metrics = list(_METRIC.finditer(line))
        # Unknown qualifiers can indicate another issuer, segment or basis.
        prefix = _PERIOD.sub("", line[: metrics[0].start()]) if metrics else ""
        qualifier = re.sub(
            r"\b(?:in|for|the|during)\b|[\s,:*]", "", prefix, flags=re.IGNORECASE
        )
        for m in _FIGURE.finditer(line):
            preceding = [metric for metric in metrics if metric.end() <= m.start()]
            last = preceding[-1] if preceding else None
            metric = last.group().lower() if last else ""
            context = line[last.end() if last else 0 : m.start()]
            value, unit = _normalize(m)
            if unit == "missing" and (
                not last
                or not _VALUE_CONTEXT.fullmatch(context)
                or re.fullmatch(r"(?:19|20)\d{2}", m["num"])
            ):
                continue
            up, down = bool(_UP.search(context)), bool(_DOWN.search(context))
            if metric in _GROWS and (up or down) and unit == "percent":
                metric += " growth"
            uncertain = (
                qualifier
                or unit == "missing"
                # An unrecognized prefix may be a currency, not a generic amount.
                or (unit == "amount" and not _VALUE_CONTEXT.fullmatch(context))
                or len(periods) > 1
                or (up and down)
                or _UNCERTAIN.search(line)
                or not _plain(line[: m.start()], line[m.end() :])
                or (m["sign"] and m["inner"])
                # A typographic dash may be a minus sign or only punctuation.
                or (m["sign"] or m["inner"] or "+") in _DASHES
                or re.search(r"\b(?:and|or|but|while)\b", context, re.IGNORECASE)
                or (m["cur"] and unit in {"percent", "points"})
                or re.search(
                    r"\b(?:to|from|versus|vs|between)\b", context, re.IGNORECASE
                )
                or (down and value < 0)
                or (up and value < 0)
                # "Up at 5" and "up: 5" give a level, "up by 5" a change.
                or ((up or down) and not _CHANGE.fullmatch(context))
                # A change in a growth rate is not the growth rate.
                or ((up or down) and last and "growth" in last.group().lower())
            )
            yield Figure(
                m.group(),
                value,
                unit,
                metric,
                min(periods, default=""),
                int(up) - int(down),
                (start + m.start(), start + m.end()),
                bool(uncertain),
            )


def _compare(claim, sources):
    candidates = [s for s in sources if s.metric == claim.metric]
    if claim.unit == "missing":
        return "review", "Missing financial unit.", None
    if not claim.metric or claim.uncertain:
        return "review", "Check metric, period or interpretation.", None
    if not candidates:
        return "unsupported", "No figure for this metric in the excerpt.", None
    same_period = [s for s in candidates if s.period == claim.period]
    if not same_period:
        if claim.period and all(s.period for s in candidates):
            return "period_mismatch", "Reporting periods differ.", None
        return "review", "Reporting period missing on one side.", None
    if len(same_period) > 1:
        return "ambiguous", "Multiple source figures for this metric and period.", None
    source = same_period[0]
    if source.uncertain or claim.direction != source.direction:
        return "review", "Check direction or source context.", source
    if source.unit != claim.unit:
        return "unit_mismatch", "Check currency, scale or percentage units.", source
    if source.value != claim.value:
        return "discrepancy", "Normalized figures differ.", source
    return "match", "Same normalized figure for this metric.", source


def _unread(text, start, end, figures):
    """Find wording in one passage that no figure check accounts for."""
    bullet = _BULLET.match(text, start, end)
    covered = [(start, bullet.end())] if bullet else []
    if figures:
        covered += [m.span() for m in _PERIOD.finditer(text, start, end)]
        metrics = list(_METRIC.finditer(text, start, end))
        for figure in figures:
            covered.append(figure)
            for metric in [m for m in metrics if m.end() <= figure[0]][-1:]:
                covered.append(metric.span())
                covered += [
                    m.span()
                    for m in _CONTEXT_WORD.finditer(text, metric.end(), figure[0])
                ]
    gaps, at = [], start
    for low, high in sorted(covered) + [(end, end)]:
        if low > at:
            # Trim connecting words and punctuation from both ends of the gap.
            lead = _LIGHT.match(text, at, low)
            begin, stop = lead.end() if lead else at, low
            for tail in _LIGHT.finditer(text, begin, low):
                if tail.end() == low:
                    stop = tail.start()
            if begin < stop:
                gaps.append({"text": text[begin:stop], "span": (begin, stop)})
        at = max(at, high)
    return gaps


def _coverage(text, findings):
    """Account for every passage, so unread text cannot look like a pass."""
    unresolved, references = [], []
    for start, end in _passages(text):
        inside = [
            f["claim_span"] for f in findings if start <= f["claim_span"][0] < end
        ]
        if not inside and _LOCATOR.fullmatch(text, start, end):
            references.append(text[start:end].strip())
        else:
            unresolved += _unread(text, start, end, inside)
    checked = sum(f["status"] not in {"review", "ambiguous"} for f in findings)
    complete = bool(findings) and checked == len(findings) and not unresolved
    if complete:
        note = "Every passage maps to a figure check. Read each status."
    elif not text.strip():
        note = "No text to check."
    else:
        note = (
            f"Partial check. {len(unresolved)} passage(s) and "
            f"{len(findings) - checked} figure(s) were not resolved. "
            "Treat them as unverified."
        )
    return {
        "checked": checked,
        "unresolved": unresolved,
        "references": references,
        "complete": complete,
        "note": note,
    }


def audit_claims(research: str, evidence: str, *, quote: str | None = None) -> dict:
    """Return independent numeric and citation checks with original character offsets."""
    if not isinstance(research, str) or not isinstance(evidence, str):
        raise TypeError("Expected text")
    citation = bind_quote(evidence, quote) if quote is not None else None
    sources = list(_figures(evidence))
    passages = []
    for start, end in _passages(evidence):
        # A clause after a semicolon can qualify or withdraw the figure before it.
        if passages and evidence[passages[-1][1] - 1] in ";；":
            start = passages.pop()[0]
        passages.append((start, end))
    findings = []
    for claim in _figures(research):
        status, reason, source = _compare(claim, sources)
        span = source.span if source else None
        unread = []
        if status == "match":
            quoted = citation.span if citation and citation.span else span
            for start, end in passages:
                # The matched sentence, and every other sentence that was quoted.
                if start <= span[0] < end or (start < quoted[1] and quoted[0] < end):
                    near = [s.span for s in sources if start <= s.span[0] < end]
                    gaps = _unread(evidence, start, end, near)
                    unread += [gap["text"] for gap in gaps]
            if unread:
                reason = "Same normalized figure. Check the source wording around it."
        cited = bool(
            span
            and citation
            and citation.span
            and citation.span[0] <= span[0]
            and span[1] <= citation.span[1]
        )
        findings.append(
            {
                "metric": claim.metric,
                "period": claim.period,
                "claim": claim.raw,
                "claim_span": claim.span,
                "source": source.raw if source else None,
                "source_span": span,
                "status": status,
                "reason": reason,
                "in_quote": cited,
                "source_unread": unread,
            }
        )
    coverage = _coverage(research, findings)
    return {
        "citation": asdict(citation) if citation else {"status": "missing"},
        "findings": findings,
        "coverage": coverage,
        "review": not coverage["complete"]
        or any(
            f["status"] != "match" or not f["in_quote"] or f["source_unread"]
            for f in findings
        ),
    }
