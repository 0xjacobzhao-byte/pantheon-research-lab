"""Text the figure checker cannot read must stay visible in the result."""

import unicodedata

import pytest
from pantheon_lab import audit_claims

SOURCE = "Revenue growth was 12.3%."


def unresolved(result):
    return [gap["text"] for gap in result["coverage"]["unresolved"]]


@pytest.mark.parametrize(
    "extra,expected",
    [
        (" P/E of 15x.", "P/E of 15x"),
        (
            " Profit doubled and the company has no debt.",
            "Profit doubled and the company has no debt",
        ),
        (" 营收增长30%。", "营收增长30%"),
        ("\n- Profit doubled", "Profit doubled"),
        ("\n\nProfit doubled", "Profit doubled"),
        (" U.S. churn halved.", "U.S. churn halved"),
        (" The P/E is 12.5 today.", "P/E is 12.5 today"),
    ],
)
def test_one_match_does_not_clear_the_document(extra, expected):
    claim = SOURCE + extra
    result = audit_claims(claim, SOURCE, quote=SOURCE)
    assert [f["status"] for f in result["findings"]] == ["match"]
    assert result["review"] and not result["coverage"]["complete"]
    assert unresolved(result) == [expected]
    for gap in result["coverage"]["unresolved"]:
        assert claim[slice(*gap["span"])] == gap["text"]


@pytest.mark.parametrize(
    "claim,expected",
    [
        ("Revenue growth was 12.3% and profit doubled.", ["profit doubled"]),
        ("Revenue growth was never 12.3%.", ["never"]),
        ("Revenue growth in Asia was 12.3%.", ["Asia"]),
        ("Revenue growth was 12.3% in the first quarter.", ["first quarter"]),
    ],
)
def test_unread_wording_inside_a_matched_sentence(claim, expected):
    result = audit_claims(claim, SOURCE, quote=SOURCE)
    assert result["findings"][0]["status"] == "match"
    assert unresolved(result) == expected and result["review"]


@pytest.mark.parametrize("claim", ["", "  \n\t ", "---"])
def test_no_content_is_never_complete(claim):
    result = audit_claims(claim, SOURCE, quote=SOURCE)
    assert result["review"] and result["findings"] == []
    assert not result["coverage"]["complete"] and result["coverage"]["checked"] == 0


@pytest.mark.parametrize(
    "claim",
    [
        SOURCE,
        "Revenue growth was\n  12.3%",
        "- Revenue growth was 12.3%",
        "1. Revenue growth was 12.3%.",
        "**Revenue growth** was 12.3%.",
    ],
)
def test_fully_read_text_is_complete(claim):
    result = audit_claims(claim, SOURCE, quote=SOURCE)
    assert result["coverage"]["complete"] and not result["review"]
    assert result["coverage"]["checked"] == 1


def test_bullets_are_separate_passages():
    source = "Revenue growth was 12.3%. Operating margin was 18.5%."
    claim = "- Revenue growth was 12.3%\n- Operating margin was 18.5%"
    result = audit_claims(claim, source, quote=source)
    assert [f["status"] for f in result["findings"]] == ["match", "match"]
    assert not result["review"]


def test_abbreviation_keeps_its_qualifier():
    result = audit_claims("U.S. revenue growth was 12.3%.", SOURCE, quote=SOURCE)
    assert result["findings"][0]["status"] == "review" and result["review"]
    assert not result["coverage"]["complete"]


@pytest.mark.parametrize(
    "source",
    ["Revenue growth in Asia was 12.3%.", "Revenue growth was 12.3% in Asia."],
)
def test_source_qualifier_is_reported(source):
    result = audit_claims(SOURCE, source, quote=source)
    (finding,) = result["findings"]
    assert finding["status"] == "match" and finding["source_unread"] == ["Asia"]
    assert result["review"]


def test_location_labels_stay_visible():
    result = audit_claims(SOURCE + " See page 99.", SOURCE, quote=SOURCE)
    assert result["coverage"]["references"] == ["See page 99."]
    assert not result["review"]
    assert audit_claims("See page 99.", SOURCE, quote=SOURCE)["review"]


@pytest.mark.parametrize(
    "source,status",
    [
        ("Net income growth was 14.0%.", "match"),
        ("Net income was $14 million. Net income growth was 14.0%.", "match"),
        ("Net income was $14 million.", "unsupported"),
        ("Net income growth was 41.0%.", "discrepancy"),
    ],
)
def test_net_income_growth_is_not_an_amount(source, status):
    result = audit_claims("Net income growth was 14.0%.", source, quote=source)
    (finding,) = result["findings"]
    assert finding["metric"] == "net income growth" and finding["status"] == status
    assert result["review"] == (status != "match")


@pytest.mark.parametrize(
    "figure",
    [
        *[f"{dash}12.3%" for dash in "-−‐‑‒–—―﹣－⁻"],
        "– 12.3%",
        "( 12.3% )",
        "（12.3%）",
        "▼12.3%",
        "12.3% ↓",
        "≠12.3%",
        "approximately 12.3%",
    ],
)
def test_signs_and_symbols_never_clear_a_plain_figure(figure):
    plain, marked = "Revenue growth was 12.3%.", f"Revenue growth was {figure}."
    assert audit_claims(marked, plain, quote=plain)["review"]
    assert audit_claims(plain, marked, quote=marked)["review"]
    assert not audit_claims(plain, plain, quote=plain)["review"]


def test_quoted_retraction_is_not_ignored():
    source = "Revenue growth was 12.3%. That figure was withdrawn."
    assert audit_claims("Revenue growth was 12.3%.", source, quote=source)["review"]


def test_typographic_minus_on_currency():
    result = audit_claims(
        "Net income was –$5.0 million.", "Net income was $5.0 million."
    )
    assert result["findings"][0]["status"] != "match"


def clears(claim, source):
    return not audit_claims(claim, source, quote=source)["review"]


def test_leading_decimal_is_not_read_as_a_whole_number():
    for a, b in [(".5%", "5%"), (".25%", "25%"), ("$.5 million", "$5 million")]:
        for claim, source in [(a, b), (b, a)]:
            assert not clears(f"Revenue grew {claim}.", f"Revenue grew {source}.")
    assert clears("Revenue grew .5%.", "Revenue grew 0.5%.")


@pytest.mark.parametrize(
    "claim,source",
    [
        ("Revenue rose by $5.0 billion.", "Revenue up at $5.0 billion."),
        ("Operating margin rose by 12.3%.", "Operating margin up at 12.3%."),
        ("Revenue rose 12.3%.", "Revenue growth rose 12.3%."),
        ("Revenue growth was 12.3%.", "Revenue growth was 12.3%?"),
        ("Revenue rose $5.0 billion.", "Revenue up: $5.0 billion."),
        ("Revenue rose $5.0 billion.", "Revenue rose, was $5.0 billion."),
        ("Revenue growth was 12.3%.", "Revenue growth was 12.3% *."),
        ("Revenue growth was 12.3%.", "Revenue growth was 12.3% , *"),
        ("Revenue growth was 12.3%.", "Revenue growth was 12.3% _."),
        ("Revenue growth was 12.3%.", "Revenue growth was 12.3% (."),
        ("Revenue growth was 12.3%.", "Revenue growth was (of 12.3% )."),
    ],
)
def test_different_statements_never_clear(claim, source):
    assert not clears(claim, source) and not clears(source, claim)


def test_only_plain_text_may_touch_a_clearing_figure():
    """Any symbol beside the figure, in either text, sends it to review."""
    plain = "Revenue growth was 12.3%."
    symbols = [
        c
        for c in map(chr, range(0x21, 0x2C00))
        if unicodedata.category(c)[0] in "PSCM" and not c.isspace()
    ]
    assert len(symbols) > 2000
    harmless = {"+", *".,;:!"}
    for c in symbols:
        for figure in (f"{c}12.3%", f"{c} 12.3%", f"{c}12.3%{c}", f"12.3%{c}"):
            if c in harmless or (c in ":,=" and figure == f"{c} 12.3%"):
                continue
            marked = f"Revenue growth was {figure}."
            assert not clears(plain, marked), (figure, hex(ord(c)))
            assert not clears(marked, plain), (figure, hex(ord(c)))


@pytest.mark.parametrize(
    "figure", ["(**12.3%**)", "(“12.3%”)", "('12.3%')", "(`12.3%`)"]
)
def test_accounting_brackets_around_markup_never_clear(figure):
    plain, marked = "Revenue growth was 12.3%.", f"Revenue growth was {figure}."
    assert not clears(plain, marked) and not clears(marked, plain)


def test_bold_figures_still_clear():
    assert clears("**Revenue growth:** **12.3%**.", "Revenue growth was 12.3%.")


def test_clause_after_a_semicolon_is_read():
    source = "Revenue growth was 12.3%; this has been withdrawn."
    quote = "Revenue growth was 12.3%"
    assert audit_claims("Revenue growth was 12.3%.", source, quote=quote)["review"]


def test_direction_without_a_known_metric_does_not_crash():
    assert audit_claims("Sales rose 5%.", "Orders fell 5%.")["review"]


def test_bold_labels_in_a_list_still_clear():
    source = "Revenue growth was 12.3%. Operating margin was 18.5%."
    note = "- **Revenue growth** was **12.3%**.\n- **Operating margin** was **18.5%**."
    result = audit_claims(note, source, quote=source)
    assert [f["status"] for f in result["findings"]] == ["match", "match"]
    assert not result["review"]
    assert audit_claims(note.replace("12.3", "21.3"), source, quote=source)["review"]
