"""Compare bundled model responses or a local JSON array of ModelOverlay objects."""
import argparse
import json
from pathlib import Path

from app.llm_cockpit import get_comparison
from pantheon_lab import compare_research
from pantheon_lab.evidence import load_json


def compare_file(path):
    rows = load_json(path)
    if not isinstance(rows, list) or len(rows) < 2:
        raise ValueError("Expected a JSON array with at least two responses")
    result = compare_research(rows)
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
