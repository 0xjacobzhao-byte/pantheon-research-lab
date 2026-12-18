# Pantheon Research Lab

**Compare financial research from multiple language models using the same evidence.**

[Quick start](#quick-start) · [Bring your own responses](#bring-your-own-responses) · [Explore the code](#explore-the-code) · [Pantheon Research](https://pantheon-research.com/)

> **Open-source scope**  
> This Apache-2.0 repository contains standalone examples, sample data and research tools. **Pantheon Research’s core research engines, proprietary models, production data pipelines and commercial platform remain closed source.** Lab results do not reproduce the platform’s ratings or forecasts. See the [product overview](https://github.com/0xjacobzhao-byte/pantheon-research-overview) for the production system’s research methodology.

## Where do models disagree?

In the bundled NVDA example, four cached responses describe pricing power as positive. One calls it neutral. The Lab shows the individual verdicts, their supporting notes and the evidence gaps that merit further review.

| Cached case | What to look for |
| --- | --- |
| NVDA | Compare pricing power and differences in the risks each response flags. |
| MA | See why the comparison flags weak evidence even when several verdicts agree. |
| BTC | Gemini has no generated response. The comparison preserves that gap and excludes it from factor comparisons. |

These are historical demonstration fixtures. Model agreement measures consistency only. It cannot establish accuracy, investment performance or a provider ranking.

## Quick start

### Python only

Use Python 3.11 or 3.12. The comparison runs locally with Pydantic and the bundled JSON files. No API keys, server or paid inference required.

```bash
git clone https://github.com/0xjacobzhao-byte/pantheon-research-buidl-quests-2026.git pantheon-research-lab
cd pantheon-research-lab/backend
python -m venv .venv
source .venv/bin/activate
python -m pip install "pydantic>=2.10,<3"
python compare.py --case NVDA
```

Try `--case MA` or `--case BTC`. The JSON report includes provider states, factor disagreements, risk flags, missing evidence and reasons for human review. For NVDA, look for `low_agreement` and `material_risk_disagreement`.

### Interactive workspace

From the repository root, run Docker Compose with support for optional environment files. Leave the optional `.env` absent for the default sample experience.

```bash
docker compose up --build
```

Open [the workspace](http://localhost:5173) and choose **Five-Model LLM**. Compare cached Claude, ChatGPT, Gemini, DeepSeek and Qwen examples. The separate Qwen and DeepSeek live integrations require configuration and may incur provider charges.

[Local API docs](http://localhost:8000/docs) · [NVDA comparison JSON](http://localhost:8000/api/llm/comparison/NVDA) · [Available cases](http://localhost:8000/api/llm/cases)

## Bring your own responses

From `backend/`, export a working input file, then replace its entries with your own structured responses.

```bash
python -c 'import json; from app.llm_cockpit import get_case; print(json.dumps(get_case("NVDA")["overlays"], indent=2))' > responses.json
python compare.py --file responses.json
```

Use one [ModelOverlay](backend/app/llm_schema.py) per supported provider. Supply at least two usable responses with the same market, ticker and evidence hash. The importer compares the supplied identifiers. It cannot independently verify that a provider saw the underlying evidence. Keep private inputs local.

## Explore the code

| Component | Start here |
| --- | --- |
| Evidence packs | [Canonical JSON and SHA-256 hashing](backend/app/evidence_pack.py) |
| Model comparison | [Agreement, disagreement and risk flags](backend/app/llm_five_model_comparison.py) |
| Data lineage | [Trace a source through the sample research workflow](docs/data_lineage.md) |
| Macro risk | [Explore a rule-based regime example](docs/macro_risk_budget.md) |
| Research validation | [Inspect readiness and missing outcomes](docs/research_ops_validation.md) |
| Paper gateway | [Review a simulated order flow](docs/paper_gateway.md) |

## Contributing

A good first contribution is a small, redistributable fixture that exposes a comparison edge case. Include the expected behavior and a focused test. Keep API keys, customer information and licensed datasets out of commits.

Run the relevant checks from the repository root.

```bash
(cd backend && python -m pip install -r requirements.txt && python -m pytest -q)
(cd frontend && npm ci && npm test -- --run && npm run build)
```

## Project history and license

Originally developed for [BUIDL Quests 2026](https://github.com/0xjacobzhao-byte/pantheon-research-buidl-quests-2026/tree/d696c50391b2322239f654cdebd2e6eebefe1267). The linked revision preserves the original submission materials. Legacy competition-specific API paths remain for compatibility.

[Apache-2.0](LICENSE) · [Jacob Zhao](https://github.com/0xjacobzhao-byte) · [X](https://x.com/0xjacobzhao)

For research and education only. Simulations do not place live orders.
