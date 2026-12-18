<div align="center">
  <img src="frontend/public/pantheon.webp" width="64" alt="Pantheon Research" />
  <h1>Pantheon Research Lab</h1>
  <strong>Open-source tools for trustworthy financial AI</strong>
  <p>Verify financial figures · Trace quotations · Compare model reasoning</p>
</div>

<p align="center">
  <a href="https://github.com/0xjacobzhao-byte/pantheon-research-lab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/0xjacobzhao-byte/pantheon-research-lab/actions/workflows/ci.yml/badge.svg?branch=main" /></a>
  <a href="LICENSE">Apache-2.0</a> · Python 3.11 / 3.12 · <a href="README.zh-CN.md">简体中文</a>
</p>

[Quick start](#quick-start) · [Research verification](#research-verification) · [Python API](#python-api) · [Examples](#examples) · [Documentation](docs/verification.md) · [Contributing](#contributing)

**A real quotation can sit next to a wrong number.** Run `python examples/research_audit.py` after installation to see how three synthetic responses interpret one financial excerpt. Everything runs locally without keys, inference or a database.

The Lab runs independently. [Pantheon Research](https://pantheon-research.com/) keeps its investment engines, models, scoring policies, production pipelines and commercial platform closed source. The Lab does not reproduce its ratings, decisions or forecasts. [Product overview](https://github.com/0xjacobzhao-byte/pantheon-research-overview)

## Quick start

Use Python 3.11 or 3.12. From a terminal on macOS or Linux, install from the clone.

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python examples/research_audit.py
```

```text
Model B · citation anchored
  revenue growth  21.3% vs 12.3%  discrepancy
  operating margin  18.5% vs 18.5%  match
Model C · citation not_found
```

## Research verification

<picture>
  <source media="(max-width: 560px)" srcset="assets/audit-mobile.png" />
  <img src="assets/research-audit.png" alt="The local audit highlights the source quotation, a matching digest and Model B’s revenue discrepancy of 21.3% versus 12.3%. Operating margin matches at 18.5%." />
</picture>

Model B quotes the source exactly and misstates revenue growth. Model C gets both figures right but supplies a quotation the Lab cannot find. The models also disagree on business quality, and the excerpt lacks a segment breakdown. Each finding calls for a different follow-up.

## Python API

```python
from pantheon_lab import EvidencePack, audit_claims, bind_quote, compare_research
from pantheon_lab.demo import sample

data = sample()
pack = EvidencePack(data["evidence"])
text = pack.payload["text"]
response = data["responses"][1]

print(pack.verify(response["evidence_hash"]))  # matched
print(bind_quote(text, response["quote"]).span)  # (0, 70)
checks = audit_claims(response["research"], text, quote=response["quote"])
print([item["status"] for item in checks["findings"]])  # ['discrepancy', 'match']
report = compare_research(data["responses"], evidence=pack)
print(report["disagreement_matrix"][0]["factor"])  # business_quality
```

| Runnable example | What it checks | What still needs review |
| --- | --- | --- |
| [Evidence integrity](examples/verify_evidence.py) | Recompute a versioned JSON digest, inspect missing fields and age | Authenticity and delivery to each model |
| [Citation binding](examples/verify_citations.py) | Locate one whole quotation and recover the original characters | Whether the passage supports the interpretation |
| [Financial figures](examples/verify_financial_claims.py) | Compare signed values, units, metrics and explicit periods in short English excerpts | Issuer identity, implied periods, causality and derived calculations |
| [Model comparison](examples/compare_models.py) | Compare factor verdicts, confidence spread, risk flags and evidence gaps | Accuracy and calibration. Agreement alone cannot rank models |

## Examples

**Bring your own responses.** Export the synthetic template, edit the model fields locally, then generate a deterministic report. Preserve the original evidence identifiers. See the [input contract and limits](docs/verification.md) before changing the source.

```sh
python examples/research_audit.py --template > bundle.json
python examples/research_audit.py --file bundle.json --json > report.json
```

**Explore cached responses.** From the repository root, run `python backend/compare.py --case NVDA`. Try `MA` for weak evidence and `BTC` for an unavailable response. The Lab recomputes the NVDA and MA sample hashes. BTC has only a reported identifier. These historical fixtures illustrate behavior and carry no benchmark claims.

**Open the optional workspace.** Run `docker compose up --build` with recent Docker Compose and no `.env`. Open [the local workspace](http://localhost:5173) to inspect citations, switch responses or export JSON. Choose **Five models** for the cached cases or **Examples** for other research workflows. For native development see [backend](backend/README.md) and [frontend](frontend/README.md).

## How it works

```mermaid
flowchart LR
    E[Evidence JSON] --> H[Recompute digest]
    R[Model responses] --> H
    H -->|Identifiers match| C[Factor comparison]
    H -->|Source text available| Q[Quote spans]
    H -->|Source text available| F[Financial figures]
    Q --> A[Review findings]
    F --> A
    C --> A
    A --> O[Python / JSON / workspace]
```

Pantheon Research contributed the quotation boundaries and JSON hashing primitives. The Lab adapts financial figure normalization with stricter signed decimal checks and reuses its original comparison engine. Aster Works and Models A–C are educational inventions. See [verification details](docs/verification.md) and the separate [Pantheon Research architecture](https://github.com/0xjacobzhao-byte/pantheon-research-overview).

## Contributing

Start with a number format, citation edge case, redistributable fixture, model adapter or report improvement. Include a focused test and explain what the check cannot infer. After the editable install, run `python -m pip install pytest` and `python -m pytest -q tests`. For web changes run the [backend](backend/README.md) and [frontend](frontend/README.md) checks too. Keep private inputs, credentials and licensed datasets out of commits.

[Apache-2.0](LICENSE) · Founded by [Jacob Zhao](https://github.com/0xjacobzhao-byte) · Research and education only.
