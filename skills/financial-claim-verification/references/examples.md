# Worked examples

All companies, quotations and figures are synthetic.

## 1. Real quotation, wrong number

**Source, FY2025 results release:** "Revenue growth was 12.3%. Customer retention improved in every region."

**Note:** "Revenue growth was 21.3%. As the company put it, 'Customer retention improved in every region.'"

| # | Claim | Evidence | Label | Reason |
| --- | --- | --- | --- | --- |
| 1 | Revenue growth 21.3% | 12.3%, first sentence | DISCREPANCY | Same metric and document, different value |
| 2 | Quotation on retention | Exact words, second sentence | VERIFIED_MATCH | Exists, and supports the retention point |

Result: 1 of 2 checkable claims matches. The quotation is real and does nothing to support the growth figure beside it.

## 2. Correct figures, invented quotation

**Source, FY2025 annual report:** "Operating margin was 18.5%. Net income was $64.0 million. We expect input costs to stay elevated through the first half."

**Note:** "Operating margin was 18.5% and net income was $64.0 million. The CFO said, 'Input costs have peaked.'"

| # | Claim | Evidence | Label | Reason |
| --- | --- | --- | --- | --- |
| 1 | Operating margin 18.5% | 18.5% | VERIFIED_MATCH | Same metric, unit and value |
| 2 | Net income $64.0 million | $64.0 million | VERIFIED_MATCH | Same metric, currency and value |
| 3 | "Input costs have peaked", CFO | "We expect input costs to stay elevated through the first half" | UNSUPPORTED | Words absent, no speaker named, and the source says otherwise |

Result: 2 of 3 checkable claims match. The quotation carries the note's argument and has no basis in the source. Two correct figures do not offset it.

## 3. One match, several unread claims

**Source:** "Revenue growth was 12.3%."

**Note:** "Revenue growth was 12.3%. P/E of 15x. Profit doubled and the company has no debt. 营收增长30%。"

| # | Claim | Evidence | Label | Reason |
| --- | --- | --- | --- | --- |
| 1 | Revenue growth 12.3% | 12.3% | VERIFIED_MATCH | Same metric and value |
| 2 | P/E of 15x | None | UNSUPPORTED | Needs a dated price and earnings per share |
| 3 | Profit doubled | None | UNSUPPORTED | No profit figure supplied |
| 4 | No debt | None | UNSUPPORTED | No balance sheet supplied |
| 5 | 营收增长30% (revenue grew 30%) | 12.3% | DISCREPANCY | Conflicts with the source and with claim 1 |

Result: 1 of 5 checkable claims matches. Claim 5 contradicts claim 1 inside the same note.

The optional script compares only claim 1 and prints the rest:

```text
Quotation: missing
match: revenue growth 12.3% vs 12.3%
  Same normalized figure for this metric.
Coverage: 1 figure(s) compared. Partial check. 3 passage(s) and 0 figure(s) were not resolved. Treat them as unverified.
  NOT_CHECKED: P/E of 15x
  NOT_CHECKED: Profit doubled and the company has no debt
  NOT_CHECKED: 营收增长30%
Review: required
```

## 4. Derived figures and basis

**Source:** "Revenue was €240.0 million in FY2021 and €351.4 million in FY2025. FY2025 diluted earnings per share were €1.90 reported and €2.25 adjusted."

| Claim | Label | Working |
| --- | --- | --- |
| "Revenue compounded at 10% a year" | VERIFIED_MATCH | (351.4 / 240.0)^(1/4) - 1 = 10.0%. Four intervals, not five |
| "Earnings per share of €2.25" with no basis stated | NEEDS_REVIEW | True on the adjusted basis only. Reported is €1.90 |
| "Revenue rose by 46%" | VERIFIED_MATCH | 351.4 / 240.0 - 1 = 46.4%, stated to the nearest percent |
| "Earnings per share of $2.25" | DISCREPANCY | Currency differs |
