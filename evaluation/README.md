# Evaluation cases

110 short cases that ask one question: does this source support this statement?

This first edition is an openly available development and evaluation set. The answers are public, so it is not a hidden test, and a score on it does not rank models or measure general accuracy. The cases were written for this project with AI assistance and checked in a separate review that labelled each one without seeing the answer. That review was internal. It is not an external audit or a peer review.

Every company, token and economy is invented, and so is every figure. The cases are original and use the repository's [Apache-2.0 licence](../LICENSE).

## Labels

| Label | Use it when |
| --- | --- |
| `supported` | Every material part follows from the source, together with standard financial definitions and arithmetic, allowing ordinary rounding |
| `contradicted` | At least one material part conflicts with the source, or with a standard financial definition applied to it |
| `not_established` | The source neither supports nor conflicts with a material part |

41 cases are supported, 40 contradicted and 29 not established. `abstain` is allowed as an answer and counts as declined.

## Contents

| Category | Cases | Mechanical | Judgment |
| --- | ---: | ---: | ---: |
| `accounting_consistency` | 12 | 6 | 6 |
| `currency_magnitude` | 12 | 11 | 1 |
| `digital_assets` | 10 | 5 | 5 |
| `dividend_sustainability` | 10 | 3 | 7 |
| `macro_vintage` | 10 | 4 | 6 |
| `missing_evidence` | 12 | 4 | 8 |
| `numerical_accuracy` | 12 | 12 | 0 |
| `quotation_evidence` | 12 | 7 | 5 |
| `reporting_period` | 10 | 8 | 2 |
| `valuation_logic` | 10 | 3 | 7 |
| **Total** | **110** | **63** | **47** |

Mechanical cases can be settled by matching and arithmetic. Judgment cases also need an understanding of what the evidence means. The split is approximate. There are 85 distinct sources, and 25 pairs reuse one source with a second statement. Some sources and statements are in Chinese.

## Fields

[`cases.jsonl`](cases.jsonl) holds one JSON object per line.

| Field | Content |
| --- | --- |
| `id`, `category`, `task` | Identifier, one of the ten categories, and `mechanical` or `judgment` |
| `source`, `statement` | The only two fields a system under test should see |
| `expected` | The label |
| `pattern` | The kind of error or near miss, for example `digit_transposition` |
| `explanation`, `calculation`, `limits` | Why the label holds, the arithmetic, and anything assumed |
| `pair` | The case that shares this source, if any |

## Score your own system

Show it one `source` and one `statement` at a time, with the label definitions above. Hold back every other field, and do not show two cases of a pair together. Save one answer per line:

```json
{"id": "num-01", "answer": "contradicted"}
```

```sh
pantheon benchmark --answers my-answers.jsonl
```

All 110 ids must be present. `--sample` prints a few cases, and `--json` prints the scores as data. When you report a result, give counts with their denominators, name the prompt and the model version, and say how many cases were declined. With 10 to 12 cases in a category, one answer moves the rate by 8 to 10 points, so treat category results as examples.

## The Lab's own checker

`pantheon benchmark` runs the [deterministic checker](../docs/verification.md) on the cases. Results for version 1.2.0:

| Measure | Count |
| --- | ---: |
| Answered | 13 of 110 |
| Left to a reader | 97 of 110 |
| Right when answered | 13 of 13 |
| Contradicted statements caught | 12 of 40 |
| Supported statements accepted | 1 of 41 |
| Contradicted or unproven statements accepted | 0 of 69 |
| Supported statements rejected | 0 of 41 |

The checker is narrow, and these numbers show it. It leaves 97 cases to a reader, including all 47 judgment cases, and confirms only one of the 41 supported statements. Declining everything would also give no wrong answers, so read the zeros together with the number answered. They come from an open set that was used during development, and are not an accuracy rate.

An earlier build wrongly rejected `per-08`, because it did not read 第三季度 without a year as a period. It now does, and leaves that case to a reader: it does not subtract one period from another.

The statements were written to be varied and difficult. Results on plainer text are in [the checker guide](../docs/verification.md#how-it-was-tested).

[`checker_results.json`](checker_results.json) records each answer. Tests compare it with Python and with the browser build.

## Add a case

1. Write a new source and statement about an invented company. Do not copy filings, articles or other datasets.
2. Choose the label from the definitions above. If two careful readers could disagree, rewrite the case.
3. Fill in every field and recalculate the arithmetic independently.
4. Do not change a label because a checker or model disagrees with it. Fix the text if it is unclear.
5. Run `python evaluation/update_results.py`, then `python -m pytest -q tests`.
