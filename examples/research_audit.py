"""Compare a synthetic case or a local evidence and responses bundle."""

import argparse
import json
from pathlib import Path

from pantheon_lab.demo import run_audit, sample
from pantheon_lab.evidence import load_json


def summary(data, report):
    evidence = data["evidence"]
    print(evidence.get("source", "Source"), evidence.get("text", ""))
    print("Evidence", report["evidence_status"], report["evidence_hash"])
    for provider, state in report["provider_states"].items():
        audit = report["audits"].get(provider)
        if not audit:
            print(provider, state, "No text audit")
            continue
        print(provider, "· citation", audit["citation"]["status"])
        for f in audit["findings"]:
            print(
                f"  {f['metric']}  {f['claim']} vs {f['source'] or '—'}  {f['status']}"
            )
        if not audit["findings"]:
            print("  No supported figures detected")
        for f in audit["findings"]:
            if f["source_unread"]:
                print("  Source sentence also says:", "; ".join(f["source_unread"]))
        for gap in audit["coverage"]["unresolved"]:
            print("  Not checked:", gap["text"])
    for row in report["disagreement_matrix"]:
        print("Disagreement", row["factor"], row["verdicts"])
    print("Missing", report["missing_evidence"]["all_missing_evidence"])
    print("Review", report["human_review_reasons"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="Your local JSON bundle")
    parser.add_argument("--json", action="store_true", help="Emit the full report")
    parser.add_argument(
        "--template", action="store_true", help="Print editable synthetic input"
    )
    args = parser.parse_args()
    if args.template:
        print(json.dumps(sample(), indent=2, ensure_ascii=False))
    else:
        data = load_json(args.file) if args.file else sample()
        report = run_audit(data)
        if args.json:
            print(
                json.dumps(
                    report,
                    indent=2,
                    sort_keys=True,
                    ensure_ascii=False,
                    allow_nan=False,
                )
            )
        else:
            if not args.file:
                print("Financial AI research audit · synthetic responses")
            summary(data, report)
