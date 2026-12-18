# Auditing a local response bundle

Use [the CLI](../examples/research_audit.py) with `--template` to inspect a complete example. The browser shows the synthetic case. Use Python or `--file` for private inputs. Keep both input and report files outside version control because reports can include source passages.

## Evidence identity

`EvidencePack.from_json("source.json")` takes a nonempty JSON object. Put the issuer in `ticker`, the excerpt in `text`, its reference in `source`, the observation date in `observed` (YYYY-MM-DD) and known gaps in `missing` (list of strings). These optional fields are part of the hashed payload. The expected identifier belongs outside it.

```python
from datetime import date
from pantheon_lab import EvidencePack
from pantheon_lab.demo import REFERENCE, SOURCE

pack = EvidencePack(SOURCE, declared=REFERENCE)
print(pack.verify())  # matched
print(pack.quality(as_of=date(2026, 3, 31), max_age_days=30))
```

`verify()` returns `missing` without a reference. A disagreeing declaration or additional argument yields `mismatch`. Record the digest of the evidence when preparing inputs. Do not replace an old response identifier with the latest digest. The default `utf8-v1` hashes sorted compact JSON with literal Unicode. Use `format="evidence-1.0"` for the original Lab equity payload with ASCII escapes, excluding the provenance envelope. Both use SHA-256 with the `sha256:` prefix. Numbers follow Python JSON serialization, so `1` and `1.0` differ. No Unicode normalization occurs. Duplicate file keys, nonfinite numbers and non-JSON types are rejected.

Freshness uses calendar days and a caller-selected limit. Missing dates yield `unknown` and later observations yield `future`. Check age separately before relying on a historical match. Digest consistency cannot authenticate a source or prove a model read it.

## Numbers and citations

Use short, single-issuer English passages with a metric before each figure. Repeat the period in each sentence. Supported labels include revenue, revenue growth, operating margin, earnings, earnings per share, net income and credit losses. Explicit years, FY2025 and Q1 2025 are examples of period labels. Multiple periods in a sentence, unrecognized qualifiers, conditional wording or conflicting directions can require review.

The parser recognizes decimal points, comma grouping, signed amounts, USD (including $), EUR, GBP, AUD and CAD prefixes, thousand through trillion scales, percentages, percentage points and basis points. One percentage point equals 100 basis points. A percent change has a different unit. Comparison uses signed decimal equality without implicit rounding, exchange rates or inferred table scales. A bare number directly linked to a recognized metric is flagged for review without inferring units. Bare counts, accounting parentheses, ranges, complex tables, currency suffixes and multilingual numeric prose are outside the supported grammar. Unsupported text may be skipped. An empty result needs review.

`bind_quote` is case-sensitive. Whitespace runs may vary. A unique whole occurrence returns `anchored` and the original substring. Offsets count Python Unicode characters, starting at zero and excluding the end. Multiple valid occurrences, including overlaps, return `ambiguous`. The other outcomes are `not_found` and `invalid`. In `audit_claims`, an omitted quote is `missing`. Each finding's `in_quote` checks containment of the **source figure** within the quotation. A matching figure can still need review if it lies outside the quote. Neither check resolves issuer identity, causal statements or the economic meaning of a passage.

## Structured responses

A bundle contains `evidence` and an array of `responses`. Each response uses the [ModelOverlay schema](../backend/pantheon_lab/schema.py). Provide a distinct `provider` label, `model`, `ticker`, `market` (defaults to US), `data_state` and the original `evidence_hash`. Use `CACHED` or `AVAILABLE` with an explicit `business_quality.verdict` for comparable outputs. Optional fields include `research`, `quote`, `confidence` between zero and one, `red_flags` and `missing_evidence`. Use `NOT_GENERATED` for absent output. Never fill a missing verdict with a neutral one.

`compare_research` rejects conflicting identities and evidence versions. It marks shared identifiers alone as `self_reported` and hash matches against supplied content as `recomputed`. Text audits require source text and a usable response with research or a quote. A factor is comparable when at least two usable responses supply verdicts. The agreement score counts unanimous comparable factors divided by comparable factors, or null if there are none. Risk themes use a simple word-prefix heuristic. Inspect the reported flags and notes directly. Confidence spread measures differences in self-reports.

The original `python backend/compare.py --file responses.json` accepts a bare array with at least two usable responses and has no source document. For end-to-end checks use the [bundle workflow](../README.md#examples).
