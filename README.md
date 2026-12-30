<div align="center">
  <img src="frontend/public/pantheon.webp" width="64" alt="Pantheon Research" />
  <h1>Pantheon Research Lab</h1>
  <strong>Catch financial errors in AI-written research</strong>
  <p>Compare figures with the source · Recalculate ratios · Find altered quotations</p>
</div>

<p align="center">
  <a href="https://github.com/0xjacobzhao-byte/pantheon-research-lab/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/0xjacobzhao-byte/pantheon-research-lab/actions/workflows/ci.yml/badge.svg?branch=main" /></a>
  <a href="LICENSE">Apache-2.0</a> · Python 3.11+ · <a href="README.zh-CN.md">简体中文</a>
</p>

**[Check a report](https://0xjacobzhao-byte.github.io/pantheon-research-lab/)** · **[Try False Alpha](https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/)** · [Python and command line](#python-toolkit) · [Evaluation cases](#evaluation-cases) · [Agent Skills](#skills) · [Documentation](docs/verification.md) · [Contributing](CONTRIBUTING.md)

**[Pantheon Open Research](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/README.md)** · [Browse all 30 notes](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/README.md#the-notes) · [Verify an AI report](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/how-to-verify-ai-financial-research.md) · [Why backtests win by luck](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/winning-strategy-no-alpha.md)

<picture>
  <source media="(max-width: 560px)" srcset="assets/playground-mobile.png" />
  <img src="assets/playground.png" alt="The Playground compares a source with a report. The report says revenue grew 21.3%, the source says 12.3%. That figure is marked as a disagreement, and the other three figures match." />
</picture>

Give it a source and a text written from that source. It lists each figure that agrees, each one that does not, and everything it could not check. The rules are ordinary Python code. There is no model, account or API key, and your text stays on your computer.

## Playground

[Open the checker](https://0xjacobzhao-byte.github.io/pantheon-research-lab/) in your browser. There are eleven examples, or paste your own text. It runs the Python package inside the page and sends nothing you type anywhere.

To run it on your own computer, with Node.js 20 or later:

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab/frontend
npm ci
npm run playground
```

Then open [localhost:5174](http://localhost:5174). [How it works, and hosting it yourself](docs/playground.md)

## False Alpha

The checker asks whether a report says what its source says. [False Alpha](https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/) asks about another claim: is a winning strategy real, or did someone just test enough of them?

<a href="https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/"><picture>
  <source media="(max-width: 560px)" srcset="assets/false-alpha-mobile.png" />
  <img src="assets/false-alpha.png" alt="False Alpha on a simulated market with nothing to find. After 1,000 tries the winner's backtest shows an information ratio of 1.12, and its true value is minus 0.04. One chart shows every rule tested. Another shows the gains stopping in the years that the search never saw. Two of four checks approve the worthless winner." />
</picture></a>

Search a simulated market with no edge, at random or by learning from the best rules so far. Then compare four checks on the winner, and see what they miss when a weak edge is real. Everything is simulated, and it runs in your browser.

The same experiment is one short Python file. It needs numpy:

```sh
python -m pip install numpy
python examples/false_alpha.py
```

[Method, limits and how to repeat the numbers](docs/false-alpha.md) · [The full study](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/winning-strategy-no-alpha.md)

## Python toolkit

```sh
git clone https://github.com/0xjacobzhao-byte/pantheon-research-lab.git
cd pantheon-research-lab
python -m venv .venv
source .venv/bin/activate
python -m pip install .
```

On Windows, activate with `.venv\Scripts\activate`. The package is not on PyPI.

**Command line**

```sh
echo "Aster Works reported FY2025 revenue of SGD 3.4 billion, up 12.3% from a year earlier." > source.txt
echo "Aster Works' FY2025 revenue grew 21.3% to SGD 3.4 billion. The shares look undervalued." > report.txt
pantheon verify --source source.txt --report report.txt
```

```text
DIFFERS        revenue change (FY2025): 21.3%
               source: 12.3%
               The claim is 9 percentage points higher. The same digits appear in a different order.
MATCH          revenue (FY2025): SGD 3.4 billion
               source: SGD 3.4 billion
               The figures agree.
NOT CHECKED    The shares look undervalued

2 figure(s): 1 matched, 1 discrepant, 0 unresolved. 1 passage(s) not checked.
Both texts were read as being about Aster Works.
Checked against the supplied source only. The source itself was not verified.
```

Add `--json` for the full result. The exit code is 0 when everything matched, 1 for a disagreement, 2 for unreadable input and 3 when something still needs a reader.

**Python**

```python
from pantheon_lab import verify

result = verify(source_text, model_answer)
print(result["outcome"])  # matched, discrepancy, unresolved or empty
for finding in result["findings"]:
    print(finding["status"], finding["claim"]["text"], finding["reason"])
print(result["unchecked"])  # wording no rule could check
```

[check_model_answer.py](examples/check_model_answer.py) shows this around a model call. The [checker guide](docs/verification.md) covers the result format, the formulas and the rounding rules.

### What it can and cannot do

| It checks | It leaves to you |
| --- | --- |
| Amounts, rates and per-share figures, with currency, scale, sign and period | Whether the source itself is right |
| Percent against percentage points | Causes, forecasts, advice and tone |
| 20 standard calculations, such as margins, free cash flow and P/E | Charts, complex tables and unusual wording |
| Monetary figures in simple Markdown source tables with explicit period, currency and scale | Tables in the report, or ambiguous table headings |
| Quotations, word for word | What a quotation proves |

It reads English and simplified Chinese prose with fixed rules, so it declines often. In our last blind test on ordinary results text, an earlier build confirmed 34 of 84 correct reports, caught 37 of 89 wrong ones and passed the rest to a reader. The current rules are stricter and decline more. [Test details](docs/verification.md#how-it-was-tested)

A match means the figure and its wording agree with the source you supplied. It is not proof that a report is right. [Can AI financial research be trusted?](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/how-to-verify-ai-financial-research.md) works through one flawed answer claim by claim.

## Evaluation cases

[110 short cases](evaluation/README.md) test whether a system can tell if a source supports a financial statement. They cover ten areas, including reporting periods, accounting consistency, missing evidence and digital assets. Each case has an answer and an explanation, and every company is invented. Use them with any model or tool:

```sh
pantheon benchmark --answers my-answers.jsonl
pantheon benchmark --sample
```

This first edition is an open development set, not a hidden test or a ranking. The Lab's own checker answers only 13 of the 110 cases, all correctly. It leaves the other 97 to a reader, because they need judgment or wording it has no rules for. [Full results and how to score your own](evaluation/README.md)

## Skills

| Skill | Give it | It returns |
| --- | --- | --- |
| [financial-claim-verification](skills/financial-claim-verification/SKILL.md) | A note or AI answer, and its source text | A label for every checkable claim, recomputed figures, and a list of what was not checked |
| [macro-regime-analysis](skills/macro-regime-analysis/SKILL.md) | Dated macro and market data, or web search | A reading of the current macro environment with supporting and conflicting evidence |
| [equity-valuation-review](skills/equity-valuation-review/SKILL.md) | An existing price target or thesis | A one-page challenge: method fit, independent evidence, sensitivity, bull and bear cases |

They need no Pantheon account, API key or paid data. Your own evidence always works. Web search in the host is optional. Try one of these after installing:

> Check every number and quote in this note against the filing extract below. List what you could not check.

> Review this price target. Which two or three assumptions carry the value, and are the methods really independent?

## Install

**Claude Code**

```text
/plugin marketplace add 0xjacobzhao-byte/pantheon-research-lab
/plugin install pantheon-research-skills@pantheon-research-lab
```

**Codex CLI**

```sh
codex plugin marketplace add 0xjacobzhao-byte/pantheon-research-lab
codex plugin add pantheon-research-skills@pantheon-research-lab
```

**Other Agent Skills clients**, or a single Skill, with the third-party [skills](https://github.com/vercel-labs/skills) installer. Install only the ones you want:

```sh
npx skills add 0xjacobzhao-byte/pantheon-research-lab --skill financial-claim-verification
npx skills add 0xjacobzhao-byte/pantheon-research-lab --skill macro-regime-analysis
npx skills add 0xjacobzhao-byte/pantheon-research-lab --skill equity-valuation-review
```

That installer sends its own anonymous usage data. Put `DISABLE_TELEMETRY=1` in front of the command to turn it off. The Skills themselves include no telemetry.

**By hand.** Copy a folder from [skills](skills) into `~/.claude/skills/` for Claude Code or `~/.agents/skills/` for Codex. Each folder is complete. If a client does not pick a Skill by itself, ask for it by name.

The plugin contains the three Skills only. The Python toolkit and the older demo in this repository are not installed with it.

## Examples

| Example | What it shows |
| --- | --- |
| [Check a model answer](examples/check_model_answer.py) | Send a draft back when a figure disagrees with its source |
| [False Alpha](examples/false_alpha.py) | Search markets with no edge for a winning rule, and see which checks accept it |
| [Compare several responses](examples/research_audit.py) | Audit figures and quotations across models. Accepts your own bundle with `--file` |
| [Evidence integrity](examples/verify_evidence.py) | Hash evidence and spot missing or old inputs |
| [Citation binding](examples/verify_citations.py) | Locate one quotation and recover the original characters |
| [Financial figures](examples/verify_financial_claims.py) | Use the smaller `audit_claims` checker that ships with the Skill |
| [Model comparison](examples/compare_models.py) | Compare verdicts, confidence and evidence gaps |

[Comparing several model responses](docs/response-audits.md) explains the bundle format. An older web workspace for cached model responses runs with `docker compose up --build` at [localhost:5173](http://localhost:5173). See the [backend](backend/README.md) and [frontend](frontend/README.md) notes.

## How it works

```mermaid
flowchart LR
    S[Source text] --> F[Read figures, units, periods and wording]
    R[Report] --> F
    F --> C[Compare or recalculate]
    R --> Q[Find quotations]
    C --> A[Matches and disagreements]
    Q --> A
    F --> N[Everything not checked]
```

The Playground, the Python package and the command line run the same code. Browser tests repeat all 110 evaluation cases and require the same results as Python.

The Lab is independent of the [Pantheon Research](https://pantheon-research.com/) platform, whose models, scoring rules and data pipelines remain closed source. The Lab does not reproduce its ratings, decisions or forecasts. [Product overview](https://github.com/0xjacobzhao-byte/pantheon-research-overview)

## Contributing

New evaluation cases, wording the checker misreads and clearer explanations are all useful. See [CONTRIBUTING.md](CONTRIBUTING.md).

If a check here saves you a mistake, a star helps others find the project.

[Apache-2.0](LICENSE) · Founded by [Jacob Zhao](https://github.com/0xjacobzhao-byte) · Research and education only. Nothing here is investment advice.
