"""Synthetic public API tests. No network, application server or provider needed."""

import json
from datetime import date

import pytest
from pantheon_lab import EvidencePack, audit_claims, bind_quote, compare_research
from pantheon_lab.demo import run_audit, sample


def test_original_offsets_with_punctuation_and_whitespace():
    text = "§  Earnings\n  were $1,234.50. End"
    result = bind_quote(text, " Earnings were $1,234.50. ")
    assert result.status == "anchored"
    assert result.text == text[slice(*result.span)] == "Earnings\n  were $1,234.50."
    assert result.span[0] == 3
    assert bind_quote("14.1% and 4.1%", "4.1%").span == (10, 14)


@pytest.mark.parametrize(
    "source,quote,status",
    [
        ("Income rose.", "Income fell.", "not_found"),
        ("Sales Sales", "Sales", "ambiguous"),
        ("x x x", "x x", "ambiguous"),
        ("markets", "market", "not_found"),
        ("14.2%", "4.2%", "not_found"),
        ("$1,002.4", "$1,", "not_found"),
        ("1,002.4", "002.4", "not_found"),
        ("19.9", "19", "not_found"),
        ("ok", "", "invalid"),
        (None, "1", "invalid"),
    ],
)
def test_unbound(source, quote, status):
    result = bind_quote(source, quote)
    assert result.status == status and result.span is None and result.text is None


@pytest.mark.parametrize(
    "claim,source,status",
    [
        ("earnings -$1.2m", "earnings USD -1,200,000", "match"),
        ("earnings -$1.2m", "earnings USD 1,200,000", "discrepancy"),
        ("earnings $1.2m", "earnings €1.2m", "unit_mismatch"),
        (
            "operating margin rose 25 bps",
            "operating margin rose 0.25 percentage points",
            "match",
        ),
        (
            "operating margin rose 0.25%",
            "operating margin rose 25 bps",
            "unit_mismatch",
        ),
        ("FY2024 revenue grew 3%", "FY2025 revenue rose 3%", "period_mismatch"),
        ("revenue grew 3%", "operating margin 3%", "unsupported"),
        ("revenue grew 3%", "revenue rose 2%. Revenue rose 3%.", "ambiguous"),
        ("credit losses fell 5%", "credit losses rose 5%", "review"),
        ("Alpha revenue rose 4%", "Beta revenue rose 4%", "review"),
        ("earnings $20 due to demand", "earnings $20", "review"),
        ("FY2025 earnings $20", "earnings $20", "review"),
    ],
)
def test_numeric_context(claim, source, status):
    result = audit_claims(claim, source, quote=source)
    (finding,) = result["findings"]
    assert finding["status"] == status
    assert claim[slice(*finding["claim_span"])] == finding["claim"]
    assert result["review"] == (status != "match")


def test_source_match_outside_citation_and_missing_citation():
    source = "FY2025 revenue increased 12.3%. Operating margin reached 18.5%."
    claim = "Operating margin reached 18.5%."
    for quote, expected in [(None, "missing"), ("revenue increased 12.3%", "anchored")]:
        result = audit_claims(claim, source, quote=quote)
        assert result["citation"]["status"] == expected
        (finding,) = result["findings"]
        assert finding["status"] == "match" and not finding["in_quote"]
        assert result["review"]
    assert audit_claims("FY2025", source)["review"]


def test_json_integrity_and_quality(tmp_path):
    path = tmp_path / "doc.json"
    path.write_text('{"text":"收入","value":23}', encoding="utf-8")
    pack = EvidencePack.from_json(path)
    assert pack.verify() == "missing"
    reordered = {"value": 23, "text": "收入"}
    assert pack.digest == EvidencePack(reordered).digest
    assert pack.digest != EvidencePack(reordered, format="evidence-1.0").digest
    assert pack.verify(EvidencePack(reordered).digest) == "matched"
    changed = EvidencePack(dict(reordered, value=24), declared=pack.digest)
    assert changed.verify(changed.digest) == "mismatch"
    assert changed.declared == pack.digest
    assert (
        pack.quality(as_of=date(2026, 4, 1), max_age_days=1)["freshness"] == "unknown"
    )
    dated = EvidencePack(sample()["evidence"])
    assert dated.quality(as_of=date(2026, 4, 1), max_age_days=1) == {
        "freshness": "stale",
        "missing": ["Segment breakdown"],
    }
    path.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError):
        EvidencePack.from_json(path)
    for invalid in (
        [],
        {1: "bad"},
        {"a": (1, 2)},
        {"a": float("nan")},
        {"a": float("inf")},
    ):
        with pytest.raises((TypeError, ValueError)):
            EvidencePack(invalid)


def test_custom_comparison_and_real_audit():
    data = sample()
    rows = data["responses"]
    reported = compare_research(rows)
    assert reported["evidence_status"] == "self_reported" and reported["audits"] == {}
    report = run_audit(data)
    assert report["evidence_status"] == "recomputed"
    assert [r["status"] for r in report["audits"]["Model B"]["findings"]] == [
        "discrepancy",
        "match",
    ]
    assert report["audits"]["Model C"]["citation"]["status"] == "not_found"
    assert report["disagreement_matrix"][0]["factor"] == "business_quality"
    assert json.dumps(report, sort_keys=True) == json.dumps(
        run_audit(sample()), sort_keys=True
    )
    rows[-1].update(data_state="UNAVAILABLE", evidence_hash=None)
    assert (
        "Model C" not in run_audit(data)["agreement_matrix"]["factors"][0]["verdicts"]
    )
    for change in [
        {"provider": "model a"},
        {"ticker": "OTHER"},
        {"evidence_hash": None},
        {"evidence_hash": "different"},
        {"business_quality": {}},
    ]:
        with pytest.raises(ValueError):
            compare_research([rows[0], dict(rows[1], **change)])
    with pytest.raises(ValueError, match="digest mismatch"):
        compare_research(rows, EvidencePack({"text": "modified"}))


@pytest.mark.parametrize(
    "amount", ["− $5 million", "- $5 million", "USD − 5m", "$- 5m"]
)
def test_detached_minus_keeps_sign_and_span(amount):
    source = "FY2025 net income was $5 million."
    claim = f"FY2025 net income was {amount}."
    result = audit_claims(claim, source, quote=source)
    (finding,) = result["findings"]
    assert finding["claim"] == claim[slice(*finding["claim_span"])] == amount
    assert finding["status"] == "discrepancy" and result["review"]
    negative = "FY2025 net income was -$5 million."
    assert not audit_claims(claim, negative, quote=negative)["review"]


def test_currency_prefix_is_material():
    source = "FY2025 revenue was AUD 10 million."
    for code, status in [("CAD", "unit_mismatch"), ("AUD", "match"), ("CHF", "review")]:
        claim = f"FY2025 revenue was {code} 10 million."
        result = audit_claims(claim, source, quote=source)
        assert result["findings"][0]["status"] == status
        assert result["review"] == (status != "match")
    unknown = "Revenue was JPY 10 million."
    assert audit_claims("Revenue was CHF 10 million.", unknown, quote=unknown)["review"]


def test_missing_unit_requires_review_without_losing_valid_findings():
    source = "FY2025 revenue was $10 million. FY2025 operating margin was 18%."
    for number in ("99", "18", "18.5"):
        claim = source.replace("18%", number)
        result = audit_claims(claim, source, quote=source)
        revenue, margin = result["findings"]
        assert revenue["status"] == "match"
        assert margin["metric"] == "operating margin" and margin["claim"] == number
        assert margin["status"] == "review" and result["review"]
    control = source + " See page 99. Revenue reference 123. Document ID 987 in 2025."
    result = audit_claims(control, source, quote=source)
    assert len(result["findings"]) == 2 and not result["review"]


def test_incomplete_figure_alone_triggers_comparison_review():
    data = sample()
    data["responses"] = data["responses"][:2]
    data["evidence"] = {"text": data["evidence"]["text"]}
    for row in data["responses"]:
        row["evidence_hash"] = EvidencePack(data["evidence"]).digest
        row["research"] = row["quote"]
        row["missing_evidence"] = []
    assert not run_audit(data)["human_review_required"]
    row = data["responses"][1]
    row["research"] = row["research"].replace("18.5%", "99")
    report = run_audit(data)
    assert report["human_review_required"]
    assert report["human_review_reasons"] == ["check_claims_or_citations"]
