"""Conservative English figure checks for short, single-issuer excerpts."""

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
_FIGURE = re.compile(
    r"(?<![\w$€£+−-])(?<!\d[.,])(?:(?P<sign>[+−-])\s*)?"
    r"(?:(?P<cur>US\$|\$|USD|EUR|GBP|AUD|CAD|€|£)\s*(?:(?P<inner>[+−-])\s*)?)?"
    r"(?P<num>(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(?![.,]\d)"
    r"(?:\s*(?P<unit>percentage points?|ppts?|pp|basis points?|bps?|per cent|percent|%"
    r"|trillion|billion|million|thousand|tn|bn|mn|mm|[bmk]))?(?!\w)",
    re.IGNORECASE,
)
_METRIC = re.compile(
    r"\b(revenue(?: growth)?|operating margin|earnings(?: per share)?|net income|credit losses)\b",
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
_UNCERTAIN = re.compile(
    r"\b(if|could|may|might|not|because|due to|forecast|expected|projected|driven by)\b",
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
    sign = (match["sign"] or match["inner"] or "").replace("−", "-")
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


def _figures(text):
    for sentence in re.finditer(r".+?(?:[.!?;](?=\s|$)|$)", text, re.DOTALL):
        line = sentence.group()
        periods = {re.sub(r"\s", "", p.upper()) for p in _PERIOD.findall(line)}
        metrics = list(_METRIC.finditer(line))
        # Unknown qualifiers can indicate another issuer, segment or basis.
        prefix = _PERIOD.sub("", line[: metrics[0].start()]) if metrics else ""
        qualifier = re.sub(
            r"\b(?:in|for|the|during)\b|[\s,:]", "", prefix, flags=re.IGNORECASE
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
            if metric == "revenue" and (up or down) and unit == "percent":
                metric = "revenue growth"
            uncertain = (
                qualifier
                or unit == "missing"
                # An unrecognized prefix may be a currency, not a generic amount.
                or (unit == "amount" and not _VALUE_CONTEXT.fullmatch(context))
                or len(periods) > 1
                or (up and down)
                or _UNCERTAIN.search(line)
                or (m["sign"] and m["inner"])
                or re.search(r"\b(?:and|or|but|while)\b", context, re.IGNORECASE)
                or (m["cur"] and unit in {"percent", "points"})
                or line[: m.start()].endswith("(")
                or re.search(
                    r"\b(?:to|from|versus|vs|between)\b", context, re.IGNORECASE
                )
                or (down and value < 0)
                or (up and value < 0)
                or (
                    metric == "revenue growth"
                    and down
                    and value > 0
                    and "growth" in last.group().lower()
                )
            )
            yield Figure(
                m.group(),
                value,
                unit,
                metric,
                min(periods, default=""),
                int(up) - int(down),
                (sentence.start() + m.start(), sentence.start() + m.end()),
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


def audit_claims(research: str, evidence: str, *, quote: str | None = None) -> dict:
    """Return independent numeric and citation checks with original character offsets."""
    if not isinstance(research, str) or not isinstance(evidence, str):
        raise TypeError("Expected text")
    citation = bind_quote(evidence, quote) if quote is not None else None
    sources = list(_figures(evidence))
    findings = []
    for claim in _figures(research):
        status, reason, source = _compare(claim, sources)
        span = source.span if source else None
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
            }
        )
    return {
        "citation": asdict(citation) if citation else {"status": "missing"},
        "findings": findings,
        "review": not findings
        or any(f["status"] != "match" or not f["in_quote"] for f in findings),
    }
