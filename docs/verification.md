# The checker

`verify(source, report)` reads both texts with fixed rules, pairs each figure in the report with the source, and lists what it could not check. It uses no model and no network. The [Playground](playground.md), the command line and the Python function run the same code.

```python
from pantheon_lab import verify

source = "Aster Works reported FY2025 revenue of SGD 3.4 billion, up 12.3% from a year earlier."
report = "Aster Works' FY2025 revenue grew 21.3%. The shares look undervalued."
result = verify(source, report)
print(result["outcome"])  # discrepancy
print(result["findings"][0]["reason"])
# The claim is 9 percentage points higher. The same digits appear in a different order.
print(result["unchecked"][0]["text"])  # The shares look undervalued
```

The checker finds the company name in the opening sentence of the source. If it cannot, a name on one side only leads to review. Pass the name yourself to avoid that, with every form the texts use:

```python
verify(source, report, subject=["Qinghe Technology", "青禾科技"])
```

On the command line, repeat `--subject`. Each text can hold up to 200,000 characters.

## Results

`outcome` describes the whole report.

| Outcome | Meaning |
| --- | --- |
| `matched` | Every figure and quotation matched, and no wording was left over |
| `discrepancy` | At least one figure disagrees, or a quotation was changed |
| `unresolved` | No conflict was found, but something still needs a reader |
| `empty` | There was nothing to check |

Each entry in `findings` has a `status`.

| Status | Meaning |
| --- | --- |
| `match` | The figure is in the source, or follows from it by a listed calculation |
| `discrepancy` | The source gives a different figure for the same measure and period |
| `unit_mismatch` | For example, a change of 5 percentage points reported as 5% |
| `period_mismatch` | The source covers another period or another comparison |
| `unsupported` | The source has no such measure |
| `ambiguous` | The source gives several figures that could apply |
| `review` | The rules cannot settle it. `reason` says why |

An entry also holds the claim and source text with character positions, the calculation, and `notes` about anything the checker assumed. `unchecked` lists wording that no rule could read. `quotes` reports each quotation as `anchored`, `altered`, `not_found`, `ambiguous` or `invalid`. Positions count Python characters from zero. The end is not included.

## What it reads

English and simplified Chinese prose, with these measures:

- **Income:** revenue, gross and operating profit, EBITDA, net income, earnings and dividends per share
- **Cash and balance sheet:** operating and free cash flow, capital expenditure, cash, debt, assets, liabilities, equity
- **Market:** share price, share count, market value, enterprise value, common multiples, token price and supply
- **Economy:** policy rate, inflation, unemployment, GDP

It handles thousands to trillions, 万 and 亿, major currencies, percent, percentage points, basis points, accounting brackets, and calendar, fiscal, quarterly and dated periods. For any other measure, it compares figures only when both texts use the same words.

The source can also contain a simple Markdown table: known monetary measures in
rows, explicit reporting periods in columns, and a currency code and scale in
the adjacent caption or the headers. For example:

```text
Aster Works, FY2025 (SGD million)
| Item | FY2025 | FY2024 |
| --- | ---: | ---: |
| Revenue | 340 | 303 |
```

A report that states Aster Works' FY2025 revenue was SGD 340 million matches the
cell `340`, whose original character span is the evidence. The result explains
its inherited currency, scale and period; the Playground does not offer to
replace a prose figure with the cell's bare digits. A missing or conflicting
currency/period, qualified or unknown row label, malformed shape, or note that
may change what a figure covers needs a reader. Missing, non-numeric or marked
cells remain unread. Table contents never supply a default period to other
prose. Charts, images, footnotes, report tables and more complex table layouts
are not interpreted.

## Calculations

When the source does not state a figure, the checker can recalculate it from stated inputs for matching periods.

| Figure | Calculation |
| --- | --- |
| Growth, or change in points | Later figure against the earlier one |
| Gross, operating, EBITDA, net and free cash flow margin | Profit or cash flow ÷ revenue |
| Payout ratio | Dividend per share ÷ earnings per share |
| Dividend yield | Annual dividend per share ÷ share price |
| Price to earnings, to book, to sales | Share price ÷ earnings or book value per share. Market value ÷ revenue |
| EV/EBITDA, net debt to EBITDA | Enterprise value or net debt ÷ annual EBITDA |
| Debt to equity | Total debt ÷ total equity |
| Free cash flow | Operating cash flow − capital expenditure |
| Net debt | Total debt − cash |
| Total equity | Total assets − total liabilities |
| Operating profit | EBITDA − depreciation and amortisation |
| Gross profit | Revenue − cost of sales |
| Market value | Share price × shares outstanding, or token price × circulating supply |
| Fully diluted value | Token price × total supply |

These are common definitions. A company may define a measure differently, and its own definition comes first.

## Rounding

Arithmetic uses exact decimals. A report may round the source: 3.4 billion matches 3.42 billion, as long as the rounding moves the figure by no more than 5%. Coarser rounding needs a reader. So does a report that is more precise than its source, because the extra digits cannot be checked. A calculated figure must match at the precision the report uses. If the source inputs are themselves rounded and the difference could come from that, the result is `review`.

A few conventions are assumed and shown in `notes`. A bare `$` matches US dollars, and a bare 元 matches renminbi, unless either text names another dollar. A figure without a date is read as the period of the results heading or opening sentence, or of an earlier result when no other period is named. The note then says so.

When a report does not name its company, it is read as being about the company that opens the source, if that name has a legal form such as Ltd, 公司 or 集团. A name without one, such as Digital Brokerage, may be a segment, so the report has to give it before its first figure. "Group revenue" is taken as that company's own unless the source mentions a parent, a segment or another company. The result shows the name used under `subject`. Pass `subject`, or fill in the company names in the Playground, to settle it.

Market prices and share counts used together must not have different dates. When the source says "about" or "approximately", an exact claim close to it goes to a reader.

## Limits

- The source is taken as given. The checker cannot tell whether it is genuine, current or complete.
- A match covers the figure and the wording next to it. It does not cover causes, forecasts, advice or tone.
- Rules read words, not meaning. Unusual phrasing can still be misread, in either direction. Please [report it](https://github.com/0xjacobzhao-byte/pantheon-research-lab/issues) with an invented example.
- Doubt leads to `review`, so expect many correct reports to need a reader.
- If the source mentions a correction, matching figures need review, because the correction may apply to them.

## How it was tested

An AI reviewer that did not write the checker wrote three batches of invented source and report pairs. It fixed every label before it saw any output. Each batch led to fixes and then became a regression test, so only the first run of a batch is a fair measure.

First run of the last batch, 191 pairs of ordinary results text in English and Chinese:

| | Count |
| --- | ---: |
| Correct reports confirmed | 34 of 84 |
| Correct reports flagged as wrong | 0 of 84 |
| Wrong reports flagged | 37 of 89 |
| Wrong or unsupported reports confirmed | 0 of 107 |

All other reports were passed to a reader. The zeros are not an accuracy rate. One reviewer wrote these texts, and extra probes after the run found a mistake the batch had missed: a forecast year could be attached to an undated result. That is fixed and tested. The previous batch, written to break the checker, had been wrongly confirmed in 24 of 99 cases before its fixes. A final review found that a segment could be taken for the whole company. The stricter rule for company names confirms fewer correct reports: 204 of the 333 in the stored pairs, down from 221.

This was internal, AI-assisted testing, not an external audit. About 1,000 pairs from this work are in [`tests/data`](../tests/data/verify_pairs.jsonl). The [evaluation cases](../evaluation/README.md) are a separate and harder set.

## Older functions

`audit_claims` is the smaller checker that ships with the [financial-claim-verification](../skills/financial-claim-verification/SKILL.md) Skill. `EvidencePack`, `bind_quote` and `compare_research` handle evidence hashes, quotation positions and several model responses. They are covered in [Comparing several model responses](response-audits.md).
