"""`verify`: supported checks, and the many ways a figure must not be accepted."""

import json
import runpy
import re
import time
from pathlib import Path

import pytest
from pantheon_lab import audit_claims, verify
from pantheon_lab.reading import read

# (source, report, outcome). Outcomes were set from the wording, then checked.
CASES = [
    (
        "Revenue was SGD 3.4 billion in FY2025 and SGD 3.0 billion in FY2024.",
        "Revenue was SGD 3.4 billion in FY2024.",
        "discrepancy",
    ),
    (
        "Revenue was SGD 3.4 billion in FY2025 and SGD 3.0 billion in FY2024.",
        "Revenue was SGD 3.0 billion in FY2025 and SGD 3.4 billion in FY2024.",
        "discrepancy",
    ),
    (
        "Revenue was SGD 3.4 billion in FY2025 and SGD 3.0 billion in FY2024.",
        "Revenue fell from SGD 3.4 billion in FY2024 to SGD 3.0 billion in FY2025.",
        "discrepancy",
    ),
    (
        "Revenue was SGD 3.4 billion in FY2025 and SGD 3.0 billion in FY2024.",
        "Revenue rose from SGD 3.0 billion in FY2024 to SGD 3.4 billion in FY2025, an increase of 13.3%.",
        "matched",
    ),
    (
        "FY2025 revenue increased 12.3%.",
        "FY2025 revenue decreased 12.3%.",
        "discrepancy",
    ),
    (
        "FY2025 revenue increased 12.3%.",
        "FY2025 revenue did not increase 12.3%.",
        "unresolved",
    ),
    (
        "FY2025 revenue increased 12.3%.",
        "FY2025 profit increased 12.3%.",
        "unresolved",
    ),
    (
        "FY2025 revenue increased 12.3%.",
        "FY2025 revenue increased 12.3 percentage points.",
        "discrepancy",
    ),
    (
        "FY2025 revenue is expected to increase 12.3%.",
        "FY2025 revenue increased 12.3%.",
        "unresolved",
    ),
    (
        "FY2025 revenue increased 12.3% on a constant-currency basis.",
        "FY2025 revenue increased 12.3%.",
        "unresolved",
    ),
    (
        "FY2025 revenue increased 12.3%, excluding acquisitions.",
        "FY2025 revenue increased 12.3%.",
        "unresolved",
    ),
    (
        "FY2025 revenue increased 12.3%, helped by strong demand.",
        "FY2025 revenue increased 12.3%.",
        "matched",
    ),
    (
        "FY2025 adjusted net profit was SGD 50 million. FY2025 net profit was SGD 20 million.",
        "FY2025 net profit was SGD 50 million.",
        "discrepancy",
    ),
    (
        "FY2025 adjusted net profit was SGD 50 million. FY2025 net profit was SGD 20 million.",
        "FY2025 adjusted net profit was SGD 50 million.",
        "matched",
    ),
    (
        "FY2025 adjusted net profit was SGD 50 million.",
        "FY2025 net profit was SGD 50 million.",
        "unresolved",
    ),
    (
        "Q3 2025 revenue was JPY 120 billion.",
        "FY2025 revenue was JPY 120 billion.",
        "unresolved",
    ),
    (
        "Q3 2025 revenue was JPY 120 billion.",
        "Q3 2025 revenue was CNY 120 billion.",
        "discrepancy",
    ),
    (
        "Q3 2025 revenue was ¥120 billion.",
        "Q3 2025 revenue was CNY 120 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was S$3.4 billion.",
        "FY2025 revenue was $3.4 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was HK$3.4 billion.",
        "FY2025 revenue was S$3.4 billion.",
        "discrepancy",
    ),
    (
        "Operating margin rose from 20% in FY2024 to 25% in FY2025.",
        "FY2025 operating margin rose 5%.",
        "discrepancy",
    ),
    (
        "Operating margin rose from 20% in FY2024 to 25% in FY2025.",
        "FY2025 operating margin rose 25%.",
        "matched",
    ),
    (
        "Operating margin rose from 20% in FY2024 to 25% in FY2025.",
        "FY2025 operating margin rose by 500 basis points.",
        "matched",
    ),
    (
        "Operating margin rose from 20% in FY2024 to 25% in FY2025.",
        "FY2025 operating margin fell to 25%.",
        "discrepancy",
    ),
    (
        "Operating margin rose from 20% in FY2024 to 25% in FY2025.",
        "FY2025 operating margin rose by 50 basis points.",
        "discrepancy",
    ),
    (
        "FY2025 revenue was SGD 3.46 billion.",
        "FY2025 revenue was SGD 3.4 billion.",
        "discrepancy",
    ),
    (
        "FY2025 revenue was SGD 3.46 billion.",
        "FY2025 revenue was SGD 3.5 billion.",
        "matched",
    ),
    (
        "FY2025 revenue was SGD 3.5 billion.",
        "FY2025 revenue was SGD 3.46 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was SGD 3.5 billion.",
        "FY2025 revenue was nearly SGD 3.5 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was SGD 3.5 billion.",
        "FY2025 revenue was more than SGD 3.5 billion.",
        "unresolved",
    ),
    (
        "FY2025 operating profit was SGD 85 million on revenue of SGD 500 million.",
        "FY2025 operating margin was 17%.",
        "matched",
    ),
    (
        "FY2025 operating profit was SGD 85 million. Revenue was SGD 500 million.",
        "FY2025 operating margin was 71%.",
        "discrepancy",
    ),
    (
        "FY2025 gross profit was SGD 200 million. FY2025 revenue was SGD 500 million.",
        "FY2025 operating margin was 40%.",
        "unresolved",
    ),
    (
        "Q4 2025 net profit was SGD 20 million. FY2025 revenue was SGD 500 million.",
        "FY2025 net margin was 4%.",
        "unresolved",
    ),
    (
        "FY2025 operating cash flow was USD 90 million. FY2025 capital expenditure was USD 35 million.",
        "FY2025 free cash flow was USD 55 million.",
        "matched",
    ),
    (
        "FY2025 operating cash flow was USD 90 million. FY2025 capital expenditure was USD 35 million.",
        "FY2025 free cash flow was USD 90 million.",
        "discrepancy",
    ),
    (
        "Total debt was SGD 800 million. Cash and cash equivalents were SGD 300 million.",
        "Net debt was SGD 500 million.",
        "matched",
    ),
    (
        "Total debt was SGD 800 million. Cash and cash equivalents were SGD 300 million.",
        "Net debt was SGD 1.1 billion.",
        "discrepancy",
    ),
    (
        "The policy rate was raised by 25 basis points to 3.50%.",
        "The policy rate rose by 25%.",
        "discrepancy",
    ),
    (
        "The policy rate rose from 3.25% to 3.50%.",
        "The policy rate rose 25 basis points.",
        "matched",
    ),
    (
        "The policy rate rose from 3.25% to 3.50%.",
        "The policy rate rose 25%.",
        "discrepancy",
    ),
    (
        "Inflation was 2.1% in March 2025. Inflation was 3.4% in April 2025.",
        "Inflation was 3.4% in March 2025.",
        "discrepancy",
    ),
    (
        "Inflation was 2.1% year on year in March 2025.",
        "Inflation was 2.1% month on month in March 2025.",
        "unresolved",
    ),
    (
        "2025年第一季度营收为12亿元。",
        "2025年营收为12亿元。",
        "unresolved",
    ),
    (
        "2025年上半年净利润为3.5亿元，同比下降8%。",
        "H1 2025 net profit was RMB 350 million, up 8% year on year.",
        "discrepancy",
    ),
    (
        "2025年上半年净利润为3.5亿元，同比下降8%。",
        "H1 2025 net profit was RMB 350 million, down 8% year on year.",
        "matched",
    ),
    (
        "净利润为3500万港元。",
        "Net profit was HKD 35 million.",
        "matched",
    ),
    (
        "净利润为3500万港元。",
        "Net profit was HKD 350 million.",
        "discrepancy",
    ),
    (
        "净利润为3500万港元。",
        "Net profit was HKD 35 million in FY2025.",
        "unresolved",
    ),
    (
        "FY2025 dividends per share were SGD 0.45, including a special dividend of SGD 0.20. The share price was SGD 9.00.",
        "The dividend yield is 5%.",
        "unresolved",
    ),
    (
        "FY2025 dividends per share were 45 cents. The share price was SGD 9.00.",
        "The dividend yield is 5%.",
        "unresolved",
    ),
    (
        "Revenue in FY2025 was USD 1.2 billion and net income was USD 100 million.",
        "FY2025 net income was USD 1.2 billion and revenue was USD 100 million.",
        "discrepancy",
    ),
    (
        "Revenue and net income were USD 1.2 billion and USD 100 million respectively in FY2025.",
        "FY2025 revenue was USD 100 million.",
        "unresolved",
    ),
    (
        "Revenue and net income were USD 1.2 billion and USD 100 million respectively in FY2025.",
        "FY2025 net income was USD 1.2 billion.",
        "unresolved",
    ),
    (
        "Revenue rose between 10% and 12% in FY2025.",
        "FY2025 revenue rose 12%.",
        "unresolved",
    ),
    (
        "Revenue is guided to USD 10-12 billion for FY2025.",
        "FY2025 revenue is USD 12 billion.",
        "unresolved",
    ),
    (
        "Domestic revenue grew 10% and overseas revenue grew 20% in FY2025.",
        "FY2025 overseas revenue grew 10%.",
        "discrepancy",
    ),
    (
        "Domestic revenue grew 10% and overseas revenue grew 20% in FY2025.",
        "FY2025 revenue grew 20%.",
        "unresolved",
    ),
    (
        "FY2025 revenue in Asia grew 5% and in Europe 6%.",
        "FY2025 revenue in Asia grew 6%.",
        "discrepancy",
    ),
    (
        "FY2025 revenue in Asia grew 5% and in Europe 6%.",
        "FY2025 revenue in Europe grew 5%.",
        "unresolved",
    ),
    (
        "The company cut its FY2025 revenue forecast to USD 5 billion.",
        "FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 5 billion.",
        "FY2025 revenue was USD 5 billion, the highest in the industry.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 5 billion.",
        "FY2025 revenue was a record USD 5 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 5 billion.",
        "FY2025 revenue was USD 5 billion? Unclear.",
        "unresolved",
    ),
    (
        "Net debt to EBITDA was 2.1x.",
        "Net debt to EBITDA was 1.2x.",
        "discrepancy",
    ),
    (
        "The P/E ratio was 15x based on FY2025 earnings.",
        "The P/E ratio was 15x.",
        "unresolved",
    ),
    (
        "FY2025 net loss narrowed to SGD 20 million from SGD 50 million.",
        "FY2025 net loss was SGD 20 million.",
        "matched",
    ),
    (
        "FY2025 net loss narrowed to SGD 20 million from SGD 50 million.",
        "FY2025 net profit was SGD 20 million.",
        "discrepancy",
    ),
    (
        "FY2025 net loss narrowed to SGD 20 million from SGD 50 million.",
        "FY2025 net loss widened to SGD 20 million.",
        "discrepancy",
    ),
    (
        "FY2025 revenue growth slowed to 5% from 12%.",
        "FY2025 revenue grew 5%.",
        "matched",
    ),
    (
        "FY2025 revenue growth slowed to 5% from 12%.",
        "FY2025 revenue fell 5%.",
        "discrepancy",
    ),
    (
        "FY2025 revenue growth slowed to 5% from 12%.",
        "FY2025 revenue grew 12%.",
        "discrepancy",
    ),
    (
        "TTM EPS was USD 2.00. The share price was USD 30.00.",
        "The P/E is 15x.",
        "matched",
    ),
    (
        "The company has 100 million shares outstanding. The share price was USD 30.00.",
        "Market cap is USD 3 billion.",
        "unresolved",
    ),
    (
        "Shares outstanding were 100 million. The share price was USD 30.00.",
        "Market cap is USD 300 million.",
        "discrepancy",
    ),
    (
        "FY2025 revenue was USD 0. FY2024 revenue was USD 0.",
        "FY2025 revenue grew 10%.",
        "unresolved",
    ),
    (
        "Revenue: 3,412. Net profit: 410.",
        "Revenue was SGD 3,412 million.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 1.2bn (FY2024: USD 1.0bn).",
        "FY2025 revenue was USD 1.0bn.",
        "discrepancy",
    ),
    (
        "FY2025 revenue was USD 1.2bn (FY2024: USD 1.0bn).",
        "Revenue grew 20% in FY2025 from USD 1.0bn in FY2024.",
        "matched",
    ),
    (
        "Asia revenue was USD 1.2bn in FY2025.",
        "Revenue was USD 1.2bn in FY2025, all of it from Asia.",
        "unresolved",
    ),
    (
        "FY2025 EPS was USD 1.20, versus USD 1.00 a year earlier.",
        "FY2025 EPS grew 20%.",
        "matched",
    ),
    (
        "FY2025 EPS was USD 1.20, versus USD 1.00 a year earlier.",
        "FY2024 EPS was USD 1.20.",
        "discrepancy",
    ),
    (
        "FY2025 revenue was USD 5 billion.",
        "Buy the stock.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 5 billion.",
        "",
        "empty",
    ),
    (
        "",
        "FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 5 billion.",
        "FY2025 revenue was USD 5 billion because prices fell.",
        "unresolved",
    ),
    (
        "FY2025 revenue was USD 5 billion before rebates.",
        "FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
    (
        "Pro forma FY2025 revenue was USD 5 billion.",
        "FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
    (
        "Excluding one-offs, FY2025 revenue was USD 5 billion.",
        "FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
    (
        "If the merger closes, FY2025 revenue would be USD 5 billion.",
        "FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
    (
        "Our competitor said its FY2025 revenue was USD 5 billion.",
        "Our FY2025 revenue was USD 5 billion.",
        "unresolved",
    ),
]


@pytest.mark.parametrize("source,report,outcome", CASES)
def test_outcome(source, report, outcome):
    assert verify(source, report)["outcome"] == outcome


def one(source, report, **kwargs):
    result = verify(source, report, **kwargs)
    (finding,) = result["findings"]
    return finding


@pytest.mark.parametrize(
    "text,value,unit,currency",
    [
        ("SGD 3.4 billion", 3_400_000_000, "money", "SGD"),
        ("S$3,412.5 million", 3_412_500_000, "money", "SGD"),
        ("HK$35m", 35_000_000, "money", "HKD"),
        ("JPY 120bn", 120_000_000_000, "money", "JPY"),
        ("1.2 trillion yen", 1_200_000_000_000, "money", "JPY"),
        ("RMB 4,275万", 42_750_000, "money", "CNY"),
        ("人民币36.8亿元", 3_680_000_000, "money", "CNY"),
        ("3500万港元", 35_000_000, "money", "HKD"),
        ("34亿新元", 3_400_000_000, "money", "SGD"),
        ("-USD 5 million", -5_000_000, "money", "USD"),
        ("\u2212$5 million", -5_000_000, "money", "$"),
        ("minus USD 5 million", -5_000_000, "money", "USD"),
        ("(USD 5 million)", -5_000_000, "money", "USD"),
        ("USD (5) million", -5_000_000, "money", "USD"),
        ("¥3.1 billion", 3_100_000_000, "money", "¥"),
        ("USD 0", 0, "money", "USD"),
    ],
)
def test_money(text, value, unit, currency):
    (fact,) = read(f"Net profit was {text}.").facts
    assert not fact.problem
    assert (fact.value, fact.unit, fact.currency) == (value, unit, currency)


@pytest.mark.parametrize(
    "text,period",
    [
        ("FY2025", "FY2025"),
        ("fiscal year 2025", "FY2025"),
        ("FY24/25", None),
        ("2025", "2025"),
        ("full-year 2025", "2025"),
        ("the year ended 31 December 2025", "2025"),
        ("the year ended 31 March 2025", "12M to 2025-03"),
        ("Q1 2025", "Q1 2025"),
        ("1Q25", "Q1 2025"),
        ("the first quarter of 2025", "Q1 2025"),
        ("Q1 FY2025", "Q1 FY2025"),
        ("the three months ended 31 March 2025", "Q1 2025"),
        ("H1 2025", "H1 2025"),
        ("9M 2025", "9M 2025"),
        ("TTM", "TTM"),
        ("2025财年", "FY2025"),
        ("2025年", "2025"),
        ("2025年第三季度", "Q3 2025"),
        ("2025年上半年", "H1 2025"),
        ("2025年前三季度", "9M 2025"),
    ],
)
def test_periods(text, period):
    (fact,) = read(f"In {text}, revenue was USD 5 million.").facts
    if period:
        assert fact.period == period


@pytest.mark.parametrize(
    "source,report,status,calculation",
    [
        (
            "Revenue was SGD 3.4 billion in FY2025 and SGD 3.0 billion in FY2024.",
            "FY2025 revenue grew 13.3%.",
            "match",
            "(SGD 3.4 billion − SGD 3 billion) ÷ SGD 3 billion = 13.33%",
        ),
        (
            "Operating margin rose from 20% in FY2024 to 25% in FY2025.",
            "FY2025 operating margin rose 5%.",
            "unit_mismatch",
            "20% → 25% is 5 percentage points, or 25% relative to 20%",
        ),
        (
            "FY2025 dividends per share were SGD 0.45. The share price was SGD 9.00.",
            "The dividend yield is 5%.",
            "match",
            "SGD 0.45 ÷ SGD 9 = 5%",
        ),
        (
            "FY2025 net loss narrowed to SGD 26 million from SGD 40 million.",
            "FY2025 net loss narrowed by 35%.",
            "match",
            "−SGD 40 million → −SGD 26 million: the loss changed by −35%",
        ),
        (
            "FY2025 net income was USD 5 million, up from USD 0 in FY2024.",
            "FY2025 net income grew 100%.",
            "review",
            "USD 0 → USD 5 million",
        ),
    ],
)
def test_calculations_are_shown(source, report, status, calculation):
    finding = one(source, report)
    assert (finding["status"], finding["calculation"]) == (status, calculation)
    for side in finding["operands"]:
        assert source[slice(*side["span"])] == side["text"]


def test_derived_result_inside_input_rounding_is_not_a_match():
    source = "Revenue was SGD 3.4 billion in FY2025 and SGD 3.0 billion in FY2024."
    assert one(source, "FY2025 revenue grew 12.9%.")["status"] == "review"


def test_hints_name_the_likely_slip():
    source = "FY2025 revenue increased 12.3% to SGD 3.4 billion."
    wrong = verify(source, "FY2025 revenue increased 21.3% to SGD 3.4 million.")
    growth, level = wrong["findings"]
    assert "different order" in growth["reason"]
    assert "1,000 times too small" in level["reason"]


def test_english_report_against_chinese_source():
    source = "2025财年营业收入为34.2亿元，同比增长12.3%。净利润为-1.2亿元。"
    report = "FY2025 revenue was RMB 3.42 billion, up 12.3% year on year. Net loss was RMB 120 million."
    assert verify(source, report)["outcome"] == "matched"
    assert verify(source, report.replace("3.42", "34.2"))["outcome"] == "discrepancy"


def test_quotations_are_separate_from_claims():
    source = "FY2025 revenue increased 12.3%. Demand is not expected to recover."
    found = verify(
        source, "“FY2025 revenue increased 12.3%” so growth was 21.3% in FY2025."
    )
    assert found["quotes"][0]["status"] == "anchored"
    assert found["outcome"] != "matched"
    only = verify(source, "The filing says “FY2025 revenue increased 12.3%”.")
    assert only["outcome"] == "unresolved" and only["findings"] == []
    altered = verify(source, "The filing says “FY2025 revenue increased 13.2%”.")
    assert altered["quotes"][0]["status"] == "altered"
    assert altered["quotes"][0]["source_text"] == "FY2025 revenue increased 12.3%"
    dropped = verify(source, "The filing says demand is “expected to recover”.")
    assert dropped["outcome"] != "matched"
    cut = verify(
        "We are not able to repay the loan this year.",
        "It is “able to repay the loan this year”.",
    )
    assert cut["quotes"][0]["status"] == "altered" and cut["outcome"] == "discrepancy"


def test_a_name_must_be_a_company_before_it_is_ignored():
    source = "Aster Works Ltd's FY2025 revenue was USD 5 million. Cloud revenue was USD 2 million."
    assert verify(source, "FY2025 revenue was USD 5 million.")["outcome"] == "matched"
    assert one(source, "FY2025 revenue was USD 2 million.")["status"] == "discrepancy"
    assert (
        one(
            "FY2025 Cloud revenue was USD 2 million.",
            "FY2025 revenue was USD 2 million.",
        )["status"]
        == "review"
    )
    other = one(source, "Birch Trading's FY2025 revenue was USD 5 million.")
    assert other["status"] == "review"
    named = "Zenith FY2025 revenue was USD 5 million."
    assert one(named, "FY2025 revenue was USD 5 million.")["status"] == "review"
    assert (
        one(named, "FY2025 revenue was USD 5 million.", subject="Zenith")["status"]
        == "match"
    )


def test_two_companies_are_never_merged():
    source = "Aster Works reported FY2025 revenue of USD 5 million. Birch Trading reported FY2025 revenue of USD 9 million."
    assert one(source, "Aster Works reported FY2025 revenue of USD 9 million.")["status"] in {
        "discrepancy", "review",
    }  # fmt: skip


def test_bare_dollar_is_not_guessed_when_another_dollar_is_in_view():
    assert one("FY2025 revenue was $5 million.", "FY2025 revenue was USD 5 million.")[
        "notes"
    ]
    source = "The company is listed in Singapore. FY2025 revenue was $5 million."
    assert one(source, "FY2025 revenue was USD 5 million.")["status"] == "review"


def test_every_character_offset_is_exact_and_json_safe():
    source = "§ 营收。FY2025 revenue increased 12.3%, helped by “strong” demand."
    report = "🙂 FY2025 revenue increased 21.3%. Buy — now!"
    result = json.loads(json.dumps(verify(source, report), allow_nan=False))
    finding = result["findings"][0]
    assert report[slice(*finding["claim"]["span"])] == "21.3%"
    assert source[slice(*finding["source"]["span"])] == "12.3%"
    for gap in result["unchecked"]:
        assert report[slice(*gap["span"])] == gap["text"]


def test_agrees_with_the_narrower_checker():
    """`audit_claims` is the older contract. The two must never contradict."""
    pairs = [(report, source) for source, report, _ in CASES]
    for report, source in pairs + [(a, b) for b, a in pairs]:
        old = {
            f["claim"].strip(): f["status"]
            for f in audit_claims(report, source)["findings"]
        }
        for f in verify(source, report)["findings"]:
            seen = {old.get(f["claim"]["text"].strip()), f["status"]}
            assert seen != {"match", "discrepancy"}, (report, source)


def test_invalid_input():
    with pytest.raises(TypeError):
        verify(None, "text")
    with pytest.raises(ValueError):
        verify("a" * 200_001, "text")


@pytest.mark.parametrize(
    "text",
    [" " * 60_000, "A" * 60_000, "(" * 30_000, "revenue 5% " * 5_000, "“a " * 20_000],
)
def test_hostile_input_stays_quick(text):
    start = time.perf_counter()
    verify(text, text)
    assert time.perf_counter() - start < 5


def test_readable_without_pydantic():
    import subprocess
    import sys

    code = "import sys; sys.modules['pydantic'] = None; import pantheon_lab as p; print(p.verify('a', 'b')['outcome'])"
    done = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True, check=True
    )
    assert re.fullmatch("unresolved", done.stdout.strip())


def test_recorded_results_are_current():
    # The browser test compares against the same file.
    folder = Path(__file__).parents[1] / "evaluation"
    module = runpy.run_path(str(folder / "update_results.py"))
    recorded = json.loads((folder / "checker_results.json").read_text("utf-8"))
    assert module["results"]() == recorded, "Run python evaluation/update_results.py"


PAIRS = [
    json.loads(line)
    for line in (Path(__file__).parent / "data" / "verify_pairs.jsonl")
    .read_text("utf-8")
    .splitlines()
]


def test_no_unsupported_report_is_accepted():
    # Written to break the checker. Declining is allowed, a wrong verdict is not.
    accepted, rejected = [], []
    for pair in PAIRS:
        outcome = verify(pair["source"], pair["report"])["outcome"]
        if outcome == "matched" and pair["truth"] != "supported":
            accepted.append(pair)
        if outcome == "discrepancy" and pair["truth"] == "supported":
            rejected.append(pair)
    assert not accepted
    assert not rejected


def test_supported_reports_are_still_accepted():
    good = [p for p in PAIRS if p["truth"] == "supported"]
    matched = [
        p for p in good if verify(p["source"], p["report"])["outcome"] == "matched"
    ]
    assert len(matched) >= 200, f"{len(matched)} of {len(good)}"


@pytest.mark.parametrize("digits", ["9" * 40, "0." + "1" * 60])
def test_very_long_numbers_need_a_reader(digits):
    text = f"Revenue was SGD {digits} in 2025."
    for source, report in [(text, text), (TOY, text), (text, TOY)]:
        assert verify(source, report)["outcome"] == "unresolved"


TOY = "Revenue was SGD 5 million in 2025."


@pytest.mark.parametrize(
    "date", ["31 February 2025", "31 February", "12 December 2025", "0 May 2025"]
)
def test_odd_period_ends_are_not_read_as_a_year(date):
    source = f"Revenue for the year ended {date} was SGD 5 million."
    assert verify(source, TOY)["outcome"] == "unresolved"


@pytest.mark.parametrize(
    ("source", "report"),
    [
        (
            "Gross profit was SGD 5 million in 2025. Revenue was SGD 9 million in 2025. "
            * 400,
            "Gross margin was 55.6% in 2025. " * 400,
        ),
        ("a\nA" * 30_000, "a\nA" * 30_000),
        (
            "we expect demand to stay soft now " * 800,
            '"' + "we expect demand to stay firm here " * 800 + '"',
        ),
        (" " * 60_000 + 'x "demand will stay firm next year" said', "Demand."),
    ],
)
def test_repetitive_text_stays_fast(source, report):
    start = time.perf_counter()
    verify(source, report)
    assert time.perf_counter() - start < 10


def test_the_market_value_of_an_asset_is_not_a_market_cap():
    source = "The company owns an office tower. Its market value was USD 80 million."
    report = "The company has a market cap of USD 80 million."
    assert verify(source, report)["outcome"] == "unresolved"


def test_a_long_lead_does_not_hide_the_speaker():
    quote = "\u201cmargins will double within two years\u201d."
    lead = (
        "A short seller whose funds " + "have repeatedly bet against the industry " * 9
    )
    result = verify(f"{lead} said {quote}", f"The company said {quote}")
    assert result["quotes"][0]["status"] == "ambiguous"


@pytest.mark.parametrize(
    ("price", "shares", "claim", "outcome"),
    [
        ("on 1 July 2025", "on 1 July 2025", "On 1 July 2025, market cap", "matched"),
        (
            "on 1 January 2025",
            "on 1 July 2025",
            "On 1 July 2025, market cap",
            "unresolved",
        ),
        ("", "on 1 July 2025", "On 1 July 2025, market cap", "unresolved"),
        ("on 1 January 2025", "on 1 July 2025", "Market cap", "unresolved"),
        ("", "", "Market cap", "matched"),
    ],
)
def test_market_inputs_must_share_a_date(price, shares, claim, outcome):
    source = f"The share price was USD 10 {price}. Shares outstanding were 100 million {shares}."
    result = verify(source.replace(" .", "."), f"{claim} was USD 1 billion.")
    assert result["outcome"] == outcome


@pytest.mark.parametrize(
    ("source", "claim", "status"),
    [
        (
            "Revenue was about SGD 100 million in 2025. Gross profit was SGD 40 million in 2025.",
            "Gross margin was 40% in 2025.",
            "review",
        ),
        (
            "Revenue was about SGD 100 million in 2025. Gross profit was SGD 40 million in 2025.",
            "Gross margin was 41% in 2025.",
            "review",
        ),
        (
            "Revenue was about SGD 100 million in 2025. Gross profit was SGD 40 million in 2025.",
            "Gross margin was 70% in 2025.",
            "discrepancy",
        ),
        (
            "Revenue was about SGD 100 million in 2025.",
            "Revenue was SGD 103 million in 2025.",
            "review",
        ),
        (
            "Revenue was about SGD 100 million in 2025.",
            "Revenue was SGD 120 million in 2025.",
            "discrepancy",
        ),
    ],
)
def test_an_approximate_source_settles_only_large_gaps(source, claim, status):
    assert verify(source, claim)["findings"][0]["status"] == status


@pytest.mark.parametrize(
    ("later", "report", "outcome"),
    [
        ("Net profit was USD 1 million in 2025.", "Revenue was", "unresolved"),
        ("Group revenue was USD 50 million.", "Revenue was", "discrepancy"),
        ("Lending added a further USD 45 million.", "Revenue was", "unresolved"),
        (
            "Across all operations, revenue was USD 50 million.",
            "Revenue was",
            "unresolved",
        ),
        (
            "Net profit was USD 1 million in 2025.",
            "Digital Brokerage's revenue was",
            "matched",
        ),
        (
            "Wealth Management reported revenue of USD 9 million in 2025.",
            "Revenue was",
            "unresolved",
        ),
        (
            "Wealth Management reported revenue of USD 9 million in 2025.",
            "Digital Brokerage's revenue was",
            "matched",
        ),
    ],
)
def test_a_name_that_may_be_a_segment_is_not_taken_as_the_company(
    later, report, outcome
):
    source = f"Digital Brokerage reported revenue of USD 5 million in 2025. {later}"
    assert verify(source, f"{report} USD 5 million in 2025.")["outcome"] == outcome


@pytest.mark.parametrize(
    ("source", "report", "outcome"),
    [
        (
            "Digital Brokerage's 2025 revenue was USD 5 million. Group revenue in 2025 was USD 50 million.",
            "The group's 2025 revenue was USD 5 million. Digital Brokerage's 2025 revenue was USD 5 million.",
            "discrepancy",
        ),
        (
            "Tidewell Leasing Ltd reported 2025 revenue of USD 5 million. Tidewell Group reported 2025 revenue of USD 50 million.",
            "Group revenue in 2025 was USD 5 million.",
            "unresolved",
        ),
        (
            "Tidewell Leasing Ltd reported 2025 revenue of USD 5 million. It is a subsidiary of Tidewell plc.",
            "Group revenue in 2025 was USD 5 million.",
            "unresolved",
        ),
        (
            "Quillon Catering Ltd reported 2025 revenue of USD 5 million. Its parent Quillon plc reported 2025 revenue of USD 50 million.",
            "The group's 2025 revenue was USD 5 million.",
            "unresolved",
        ),
        (
            "Quillon Catering reported 2025 revenue of USD 5 million. Its parent Quillon plc reported 2025 revenue of USD 50 million.",
            "Quillon's 2025 revenue was USD 5 million.",
            "unresolved",
        ),
        (
            "远帆物流公司2025年净利润为2亿元。母公司2025年净利润为15亿元。",
            "2025年集团净利润为2亿元。",
            "unresolved",
        ),
        (
            "青禾物流公司2025年营业收入为6亿元。青禾集团2025年营业收入为34亿元。",
            "2025年集团营业收入为6亿元。",
            "unresolved",
        ),
        (
            "Tidewell Leasing Ltd reported 2025 revenue of USD 5 million.",
            "Revenue in 2025 was USD 5 million.",
            "matched",
        ),
        (
            "Oskar Freight reported 2025 revenue of USD 5 million.",
            "Oskar's 2025 revenue was USD 5 million.",
            "matched",
        ),
        (
            "Oskar Freight reported 2025 revenue of USD 5 million. Net profit was USD 1 million.",
            "Revenue was USD 5 million in 2025. Oskar Freight had a good year.",
            "unresolved",
        ),
        (
            "青禾集团2025年营业收入为34亿元。",
            "2025年集团营业收入为34亿元。",
            "matched",
        ),
    ],
)
def test_a_group_figure_is_not_the_figure_of_one_part(source, report, outcome):
    assert verify(source, report)["outcome"] == outcome


@pytest.mark.parametrize(
    ("claim", "status"),
    [
        ("上半年营业收入为30亿元", "review"),
        ("上半年营业收入为45亿元", "review"),
        ("前三季度营业收入为45亿元", "match"),
        ("前三季度营业收入为15亿元", "discrepancy"),
        ("第三季度营业收入为45亿元", "review"),
    ],
)
def test_a_chinese_quarter_without_a_year_is_a_period(claim, status):
    source = "星河制药2024年前三季度实现营业收入45亿元，其中第三季度为15亿元。"
    findings = verify(source, f"星河制药2024年{claim}。")["findings"]
    assert findings[0]["status"] == status


@pytest.mark.parametrize(
    ("source", "report", "outcome"),
    [
        ("2025年营业收入同比增长一成。", "2025年营业收入同比增长10%。", "matched"),
        ("2025年营业收入同比增长一成。", "2025年营业收入同比增长1%。", "discrepancy"),
        ("2025年营业收入同比增长一成。", "In 2025, revenue grew 10% year on year.", "matched"),
        ("2025年营业收入同比增长10%。", "2025年营业收入同比增长一成。", "matched"),
        ("2025年营业收入同比增长10%。", "2025年营业收入同比增长一成半。", "discrepancy"),
        ("2025年营业收入同比增长两成半。", "2025年营业收入同比增长25%。", "matched"),
        ("2025年营业收入同比增长两成半。", "2025年营业收入同比增长20%。", "discrepancy"),
        ("2025年营业收入同比下降两成半。", "2025年营业收入同比下降25%。", "matched"),
        ("2025年营业收入同比下降两成半。", "2025年营业收入同比增长25%。", "discrepancy"),
        ("2025年营业收入同比增长半成。", "2025年营业收入同比增长5%。", "matched"),
        ("2025年营业收入同比增长一成半。", "2025年营业收入同比增长15%。", "matched"),
        ("2025年营业收入同比翻了一番。", "2025年营业收入同比增长100%。", "matched"),
        ("2025年营业收入同比翻了一番。", "2025年营业收入同比增长50%。", "discrepancy"),
        ("2025年营业收入同比增长100%。", "2025年营业收入同比翻了一番。", "matched"),
        ("2025年营业收入同比增长100%。", "2025年营业收入同比翻倍。", "matched"),
        ("2025年营业收入同比增长100%。", "2025年营业收入同比翻番。", "matched"),
        ("2025年净利润同比减半。", "2025年净利润同比下降50%。", "matched"),
        ("2025年净利润同比减半。", "2025年净利润同比下降40%。", "discrepancy"),
        ("2025年净利润同比减半。", "2025年净利润同比增长50%。", "discrepancy"),
        ("2025年净利润同比下降50%。", "2025年净利润同比减半。", "matched"),
    ],
)
def test_chinese_growth_wording(source, report, outcome):
    assert verify(source, report)["outcome"] == outcome


@pytest.mark.parametrize(
    ("source", "report", "outcome"),
    [
        (
            "2025年营业收入为10亿元，2024年为5亿元。",
            "2025年营业收入同比翻了一番。",
            "matched",
        ),
        (
            "2025年营业收入为5.5亿元，2024年为5亿元。",
            "2025年营业收入同比增长一成。",
            "matched",
        ),
        (
            "2025年营业收入为10亿元，2024年为5亿元。",
            "2025年营业收入同比增长一成。",
            "discrepancy",
        ),
        (
            "2025年净利润为4亿元，2024年为8亿元。",
            "2025年净利润同比减半。",
            "matched",
        ),
        (
            "2025年净利润为4亿元，2024年为8亿元。",
            "2025年净利润同比下降25%。",
            "discrepancy",
        ),
    ],
)
def test_chinese_growth_wording_from_source_figures(source, report, outcome):
    assert verify(source, report)["outcome"] == outcome


@pytest.mark.parametrize(
    ("text", "report"),
    [
        ("2025年营业收入同比增长两倍。", "2025年营业收入同比增长200%。"),
        ("2025年营业收入同比增长200%。", "2025年营业收入同比增长两倍。"),
        ("2025年营业收入增长到两倍。", "2025年营业收入同比增长100%。"),
        ("2025年营业收入同比增长一成多。", "2025年营业收入同比增长10%。"),
        ("2025年营业收入同比增长一成不变。", "2025年营业收入同比增长10%。"),
    ],
)
def test_chinese_growth_wording_not_read_yet(text, report):
    assert verify(text, report)["outcome"] == "unresolved"


def test_cheng_is_not_read_inside_another_word():
    (fact,) = read("2025年半成品存货为5亿元。").facts
    assert (fact.metric, fact.role, fact.value, fact.unit) == (
        "",
        "level",
        500_000_000,
        "money",
    )
    (rate,) = read("2025年毛利率为一成。").facts
    assert (rate.metric, rate.role, rate.value, rate.unit) == (
        "gross margin",
        "level",
        10,
        "percent",
    )


def test_playground_examples_show_what_their_names_promise():
    path = Path(__file__).parents[1] / "frontend/src/playground/examples.json"
    for example in json.loads(path.read_text(encoding="utf-8")):
        names = [n.strip() for n in example.get("company", "").split(",") if n.strip()]
        result = verify(example["source"], example["report"], subject=names)
        expected = {"clean": "matched", "dividend": "unresolved"}
        assert result["outcome"] == expected.get(example["id"], "discrepancy")
