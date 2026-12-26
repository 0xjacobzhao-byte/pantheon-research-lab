"""Compare figures in a research note with a source excerpt. Standard library only.

Exit status is 0 whenever the check ran, including when it found problems,
and 2 for unreadable input or wrong arguments.
"""

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))

from lab_checks.claims import audit_claims


def read(path):
    try:
        if path == "-":
            return sys.stdin.buffer.read().decode("utf-8")
        return Path(path).read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as error:
        sys.exit(fail(f"Cannot read {path}: {error}"))


def fail(message):
    print(message, file=sys.stderr)
    return 2


def show(result):
    print("Quotation:", result["citation"]["status"])
    for f in result["findings"]:
        name = f["metric"] or "unlabelled figure"
        print(f"{f['status']}: {name} {f['claim']} vs {f['source'] or 'no source'}")
        print(f"  {f['reason']}")
        if f["source_unread"]:
            print("  Source sentence also says:", "; ".join(f["source_unread"]))
    coverage = result["coverage"]
    print(f"Coverage: {coverage['checked']} figure(s) compared. {coverage['note']}")
    for gap in coverage["unresolved"]:
        print("  NOT_CHECKED:", " ".join(gap["text"].split()))
    for text in coverage["references"]:
        print("  Location label:", text)
    if result["review"]:
        print("Review: required")
    else:
        print(
            "Review: nothing flagged in the matched or quoted sentences. "
            "The rest of the source was not read: look for corrections. "
            "Issuer, basis and meaning still need a reader."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--evidence", required=True, help="UTF-8 text, or - for stdin")
    parser.add_argument("--research", required=True, help="UTF-8 text, or - for stdin")
    parser.add_argument("--quote", help="Quotation that should appear in the evidence")
    parser.add_argument("--json", action="store_true", help="Print the full result")
    args = parser.parse_args()
    if args.evidence == args.research == "-":
        parser.error("only one input can come from stdin")
    result = audit_claims(read(args.research), read(args.evidence), quote=args.quote)
    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        show(result)


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    main()
