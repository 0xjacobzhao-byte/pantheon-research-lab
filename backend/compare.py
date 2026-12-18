"""Compare bundled model responses or a local JSON array of ModelOverlay objects."""
import argparse
import json
from pathlib import Path

from app.llm_cockpit import get_comparison
from app.llm_five_model_comparison import build_comparison
from app.llm_schema import ModelOverlay


def compare_file(path):
    rows = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(rows, list) or len(rows) < 2:
        raise ValueError("Expected a JSON array with at least two responses")
    models = [ModelOverlay.model_validate(row) for row in rows]
    if len({m.provider for m in models}) != len(models):
        raise ValueError("Use one response per provider")
    if len({(m.market, m.ticker, m.evidence_hash) for m in models}) != 1 or not models[0].evidence_hash:
        raise ValueError("Use one market, ticker and shared evidence hash")
    result = build_comparison(models)
    if len(result["comparable_providers"]) < 2:
        raise ValueError("At least two usable responses are required")
    result["note"] = "Local comparison of supplied responses. Evidence identifiers are self-reported."
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--case", choices=["NVDA", "MA", "BTC"], default="NVDA")
    source.add_argument("--file", type=Path)
    args = parser.parse_args()
    result = compare_file(args.file) if args.file else get_comparison(args.case)
    if result is None:
        parser.error("Case unavailable. Run from the repository's backend directory.")
    print(json.dumps(result, indent=2, ensure_ascii=False))
