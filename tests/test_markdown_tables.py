"""Source-table figures are evidence only when the layout settles their meaning."""

from decimal import Decimal

import pytest

from pantheon_lab import verify
from pantheon_lab.reading import read


CAPTION = "Aster Works, FY2025 (SGD million)"
HEADER = "| Item | FY2025 | FY2024 |"
RULE = "| --- | ---: | ---: |"
ROW = "| Revenue | 340 | 303 |"
REPORT = "Aster Works' FY2025 revenue was SGD 340 million."


def table(caption=CAPTION, header=HEADER, rule=RULE, row=ROW):
    return "\n".join(filter(None, (caption, header, rule, row)))


def test_issue_example_and_evidence_span():
    source = table()
    result = verify(source, REPORT)
    assert result["outcome"] == "matched"
    assert result["subject"]["names"] == ["Aster Works"]
    assert result["summary"]["source_unread"] == 0
    finding = result["findings"][0]
    cell = finding["source"]
    assert cell["text"] == source[slice(*cell["span"])] == "340"
    assert source[slice(*cell["passage"])].strip() == ROW
    assert cell["period"] == "FY2025" and cell["period_from"] == "column"
    assert cell["currency"] == "SGD" and cell["value"] == "340000000"
    assert "SGD 340000000" in finding["notes"][0]


def test_columns_are_not_interchangeable():
    result = verify(table(), REPORT.replace("FY2025", "FY2024"))
    assert result["outcome"] == "discrepancy"
    assert result["findings"][0]["source"]["text"] == "303"
    assert verify(table(), REPORT.replace("FY2025", "FY2024").replace("340", "303"))["outcome"] == "matched"


@pytest.mark.parametrize(
    "source",
    [
        table(caption="", header="| Item (SGD millions) | FY2025 | FY2024 |"),
        table(caption="", header="| Item | FY2025 (SGD million) | FY2024 (SGD million) |"),
        "SGD million\n\nItem | FY2025 | FY2024\n--- | :---: | ---:\nRevenue | 340 | 303",
        "## Financial results (SGD million)\r\n\r\n" + "\r\n".join((HEADER, RULE, ROW)),
    ],
)
def test_currency_and_scale_can_be_in_the_table_headers(source):
    assert verify(source, "FY2025 revenue was SGD 340 million.")["outcome"] == "matched"


def test_signed_and_grouped_decimals_keep_written_precision():
    source = table(row="| Net income | (1,234.50) | +0.40 |")
    negative, positive = read(source, subject=["Aster Works"]).facts
    assert negative.value == Decimal("-1234500000")
    assert negative.step == positive.step == Decimal("10000")
    assert positive.value == Decimal("400000")
    assert negative.text == source[slice(*negative.span)] == "(1,234.50)"
    assert verify(source, "Aster Works' FY2025 net income was SGD -1,234.50 million.")["outcome"] == "matched"


@pytest.mark.parametrize(
    "source",
    [
        table(caption="Aster Works, FY2025"),  # no currency/scale
        table(caption="Aster Works, FY2025 (million)"),
        table(caption="Aster Works, FY2025 (SGD)"),  # no explicit scale
        table(caption="Aster Works, FY2025 ($ million)"),
        table(header="| Item | Current | FY2024 |"),
        table(header="| Item | Q1 | FY2024 |"),
        table(header="| Item | FY2025 | FY2025 |"),
        table(header="| Item (USD million) | FY2025 | FY2024 |"),
        table(header="| Item | FY2025 (SGD thousand) | FY2024 |"),
        table(row="| Revenue (Asia) | 340 | 303 |"),
        table(row="| Revenue | 340 | 303 |\n| Revenue | 340 | 303 |"),
        table(row="| Revenue | 340 |"),
        table(row="| Asia | | |\n" + ROW),
        table(caption="Aster Works, FY2025 forecast (SGD million)"),
        table(caption="Aster Works, FY2025 adjusted results (SGD million)"),
        table(caption="Aster Works' Europe segment, FY2025 (SGD million)"),
        table(row="| Revenue \\| Sales | 340 | 303 |"),
        "```text\n" + table() + "\n```",
    ],
)
def test_unsettled_table_cannot_support_the_claim(source):
    result = verify(source, REPORT)
    assert result["outcome"] == "unresolved"
    assert result["summary"]["source_unread"] > 0


@pytest.mark.parametrize("value", ["", "N/A", "—", "340*", "340%", "USD 340", "340–350", "3,40", "9" * 50])
def test_ambiguous_cell_is_unread_not_a_zero_or_guessed_number(value):
    source = table(row=f"| Revenue | {value} | 303 |")
    result = verify(source, REPORT)
    assert result["outcome"] == "unresolved"
    assert result["summary"]["source_unread"] > 0
    assert verify(source, REPORT.replace("FY2025", "FY2024").replace("340", "303"))["outcome"] == "matched"


def test_nearby_note_changes_the_scope():
    source = table() + "\n\nNote: These figures exclude the Asia division."
    finding = verify(source, REPORT, subject="Aster Works")["findings"][0]
    assert finding["status"] == "review"
    assert any("exclude" in text for text in finding["source_context"])


def test_a_different_issuer_does_not_match_a_table_caption():
    assert verify(table(), REPORT.replace("Aster Works", "Blue Finch"))["outcome"] == "unresolved"


def test_no_period_or_scale_is_supplied_to_another_table_or_prose():
    source = table() + "\n\n| Item | FY2026 | FY2025 |\n" + RULE + "\n| Gross profit | 340 | 303 |\n\nNet income was SGD 340 million."
    result = verify(source, "Aster Works' FY2026 gross profit was SGD 340 million.")
    assert result["outcome"] == "unresolved"
    result = verify(source, "Aster Works' FY2025 net income was SGD 340 million.")
    assert result["outcome"] == "unresolved"


def test_surrounding_prose_and_non_ascii_offsets():
    source = "Aster Works reported its results.\n\n" + table(caption="FY2025 (SGD million)") + "\n\nNet income was SGD 40 million in FY2025."
    assert verify(source, REPORT)["outcome"] == "matched"
    raw = "😀\n\n" + table(caption="SGD million")
    cell = read(raw).facts[0]
    assert raw[slice(*cell.span)] == "340"
    assert "Net income" in source
    assert verify(source, "Aster Works' FY2025 net income was SGD 40 million.")["outcome"] == "matched"


def test_report_tables_remain_unchecked():
    result = verify(table(), table())
    assert result["outcome"] == "unresolved"
    assert result["unchecked"] and not result["findings"]


@pytest.mark.parametrize(
    "before",
    [
        "These are forecast figures.",
        "The figures are unaudited.",
        "Revenue is not actual.",
        "These figures are for the subsidiary.",
        "Aster Works reported its results. Blue Finch reported its results.",
        "These estimates exclude Europe.",
    ],
)
def test_unsettled_preceding_prose_cannot_be_lost(before):
    source = before + "\n\n" + table(caption="", header="| Item (SGD million) | FY2025 | FY2024 |")
    assert verify(source, "FY2025 revenue was SGD 340 million.")["outcome"] == "unresolved"


def test_fences_and_indentation_are_not_financial_evidence():
    for source in (
        "```text\n~~~\n" + table() + "\n~~~\n```",
        "\n".join("    " + line for line in table().splitlines()),
    ):
        assert verify(source, REPORT)["outcome"] == "unresolved"


def test_explicit_unscaled_units_and_periods():
    source = table(caption="SGD units", header="| Item | Q1 2025 | Q1 2024 |")
    assert verify(source, "Revenue was SGD 340 in Q1 2025.")["outcome"] == "matched"


def test_existing_arithmetic_can_cite_multiple_cells():
    source = table(row=ROW + "\n| Gross profit | 102 | 90 |")
    finding = verify(source, "Aster Works' FY2025 gross margin was 30%.")["findings"][0]
    assert finding["status"] == "match"
    assert {source[slice(*cell["span"])] for cell in finding["operands"]} == {"102", "340"}
    assert all(cell["period"] == "FY2025" for cell in finding["operands"])


def test_scale_precision_and_currency_are_preserved():
    source = table()
    assert verify(source, REPORT.replace("SGD", "USD"))["findings"][0]["status"] == "unit_mismatch"
    assert verify(source, REPORT.replace("340", "340.1"))["outcome"] == "unresolved"
