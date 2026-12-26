"""Score answers against the open evaluation cases.

The labels were set and reviewed apart from the checker. The checker is one system
under test and declines most judgment cases. Declining is counted, never rewarded.
"""

from __future__ import annotations

import json
from pathlib import Path

from .verify import verify

LABELS = ("supported", "contradicted", "not_established")
ABSTAIN = "abstain"


def load_cases(path=None):
    """Read the bundled cases, or a JSON Lines file with the same fields."""
    if path is None:
        # Inside an installed wheel, then in a repository checkout.
        here = Path(__file__).resolve()
        path = here.parent / "evaluation" / "cases.jsonl"
        if not path.is_file():
            path = here.parents[2] / "evaluation" / "cases.jsonl"
    text = Path(path).read_text("utf-8-sig")
    cases = [json.loads(line) for line in text.split("\n") if line.strip()]
    if not cases:
        raise ValueError("The case file is empty")
    ids = [case["id"] for case in cases]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate case id")
    for case in cases:
        if case["expected"] not in LABELS:
            raise ValueError(f"Unknown label in {case['id']}")
    return cases


def decide(result):
    """Turn a `verify` result into one label, or abstain."""
    if result["outcome"] == "discrepancy":
        return "contradicted"
    if result["outcome"] == "matched":
        return "supported"
    open_items = [f["status"] for f in result["findings"] if f["group"] == "unresolved"]
    loose = [
        q for q in result["quotes"] if q["status"] not in ("anchored", "not_found")
    ]
    absent = any(q["status"] == "not_found" for q in result["quotes"])
    if (
        not result["unchecked"]
        # A gap is only a finding when the whole source could be read.
        and not result["summary"]["source_unread"]
        and not loose
        and (open_items or absent)
        and set(open_items) <= {"unsupported", "period_mismatch"}
    ):
        return "not_established"
    return ABSTAIN


def score(cases, answers):
    """Count decisions. `answers` maps every case id to a label or "abstain"."""
    missing = [case["id"] for case in cases if case["id"] not in answers]
    extra = sorted(set(answers) - {case["id"] for case in cases})
    if missing or extra:
        raise ValueError(f"Missing answers: {missing}. Unknown ids: {extra}")
    bad = sorted({str(a) for a in answers.values() if a not in (*LABELS, ABSTAIN)})
    if bad:
        raise ValueError(f"Unknown labels: {bad}")

    def tally(group):
        pairs = [(case["expected"], answers[case["id"]]) for case in group]
        true = [got for want, got in pairs if want == "supported"]
        rest = [got for want, got in pairs if want != "supported"]
        return {
            "cases": len(pairs),
            "correct": sum(want == got for want, got in pairs),
            "incorrect": sum(got not in (want, ABSTAIN) for want, got in pairs),
            "abstained": sum(got == ABSTAIN for _, got in pairs),
            # Read the next three together. Declining everything makes no errors.
            "true_acceptance": {"count": true.count("supported"), "of": len(true)},
            # Accepting a statement the source does not support is the costly error.
            "false_acceptance": {"count": rest.count("supported"), "of": len(rest)},
            "false_rejection": {
                "count": sum(got in LABELS[1:] for got in true),
                "of": len(true),
            },
        }

    def split(key):
        names = sorted({case[key] for case in cases})
        return {name: tally([c for c in cases if c[key] == name]) for name in names}

    return {
        "schema": "pantheon-benchmark/1",
        "all": tally(cases),
        "by_task": split("task"),
        "by_category": split("category"),
        "by_expected": split("expected"),
    }


def baselines(cases):
    """Scores for answers that ignore the text, to put real scores in context."""
    return {
        answer: score(cases, dict.fromkeys((c["id"] for c in cases), answer))["all"]
        for answer in (*LABELS, ABSTAIN)
    }


def run(cases):
    """Answer every case with the deterministic checker."""
    return {c["id"]: decide(verify(c["source"], c["statement"])) for c in cases}
