"""Command line entry point: `pantheon verify` and `pantheon benchmark`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .benchmark import (
    ABSTAIN,
    LABELS,
    baselines,
    decide,
    load_cases,
    run,
    score,
)
from .verify import verify

EXIT = """exit codes:
  0  every figure matched and nothing was left unchecked
  1  at least one discrepancy
  2  the input could not be read or is not valid
  3  no discrepancy, but something still needs a reader
"""
_CODES = {"matched": 0, "discrepancy": 1, "unresolved": 3, "empty": 3}
_WORDS = {
    "match": "MATCH",
    "discrepancy": "DIFFERS",
    "unit_mismatch": "UNIT DIFFERS",
    "period_mismatch": "OTHER PERIOD",
    "unsupported": "NOT IN SOURCE",
    "ambiguous": "AMBIGUOUS",
    "review": "NEEDS A READER",
}


def _read(path):
    if path == "-":
        return sys.stdin.buffer.read().decode("utf-8-sig")
    return Path(path).read_text(encoding="utf-8-sig")


def _line(text):
    return " ".join(text.split())


def render(result):
    """Plain-text report."""
    out = []
    for f in result["findings"]:
        claim, source = f["claim"], f["source"]
        change = " change" if claim["kind"] == "change" else ""
        label = f"{claim['metric'] or 'unlabelled figure'}{change}"
        period = f" ({claim['period']})" if claim["period"] else ""
        out.append(f"{_WORDS[f['status']]:<15}{label}{period}: {_line(claim['text'])}")
        if source:
            out.append(f"{'':15}source: {_line(source['text'])}")
        if f["calculation"]:
            out.append(f"{'':15}{f['calculation']}")
        out.append(f"{'':15}{f['reason']}")
        out += [f"{'':15}source also says: {_line(c)}" for c in f["source_context"]]
        out += [f"{'':15}note: {note}" for note in f["notes"]]
    for q in result["quotes"]:
        out.append(
            f"{'QUOTE ' + q['status'].upper().replace('_', ' '):<15} {_line(q['text'])}"
        )
        out.append(f"{'':15}{q['reason']}")
        if q["status"] == "altered":
            out.append(f"{'':15}source: {_line(q['source_text'])}")
    out += [f"{'NOT CHECKED':<15}{_line(u['text'])}" for u in result["unchecked"]]
    s = result["summary"]
    if out:
        out.append("")
    out.append(
        f"{s['figures']} figure(s): {s['matched']} matched, {s['discrepant']} discrepant, "
        f"{s['unresolved']} unresolved. {s['unchecked']} passage(s) not checked."
    )
    if result["subject"] and result["subject"]["from"] == "source":
        out.append(
            f"Both texts were read as being about {result['subject']['names'][0]}."
        )
    out.append(result["limits"][0])
    return "\n".join(out)


def _dump(value):
    print(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False))


def _verify(args):
    if args.source == args.report == "-":
        raise ValueError("Only one input can come from stdin")
    result = verify(_read(args.source), _read(args.report), subject=args.subject or ())
    if args.json:
        _dump(result)
    else:
        print(render(result))
    return _CODES[result["outcome"]]


def _rate(part):
    return f"{part['count']} of {part['of']}"


def _answers(path):
    rows = [json.loads(line) for line in _read(path).split("\n") if line.strip()]
    answers = {row["id"]: row["answer"] for row in rows}
    if len(answers) != len(rows):
        raise ValueError("Duplicate case id in answers")
    return answers


def _benchmark(args):
    cases = load_cases(args.cases)
    if args.sample:
        picked = [
            c for c in cases if c["id"] in ("cur-07", "cur-08", "num-01", "per-01")
        ]
        for case in picked or cases[:4]:
            answer = decide(verify(case["source"], case["statement"]))
            print(f"{case['id']}  expected {case['expected']}, checker {answer}")
            print(f"  source     {case['source']}")
            print(f"  statement  {case['statement']}")
            print(f"  why        {case['explanation']}\n")
        return 0
    answers = _answers(args.answers) if args.answers else run(cases)
    report = score(cases, answers)
    if args.json:
        _dump({**report, "baselines": baselines(cases), "answers": answers})
        return 0
    print("Answers from", args.answers or "the deterministic checker", "\n")
    print(f"{'':25}{'cases':>6}{'right':>7}{'wrong':>7}{'declined':>10}")
    rows = [("all", report["all"])]
    rows += [
        (k, v) for part in ("by_task", "by_category") for k, v in report[part].items()
    ]
    for name, r in rows:
        counts = (
            f"{r['cases']:>6}{r['correct']:>7}{r['incorrect']:>7}{r['abstained']:>10}"
        )
        print(f"{name:<25}{counts}")
    total = report["all"]
    answered = total["cases"] - total["abstained"]
    print(f"\nAnswered            {answered} of {total['cases']} cases")
    print(f"Right when answered {total['correct']} of {answered}")
    print(f"Supported accepted  {_rate(total['true_acceptance'])}")
    print(f"Wrongly accepted    {_rate(total['false_acceptance'])} not supported")
    print(f"Wrongly rejected    {_rate(total['false_rejection'])} supported")
    print("\nSame answer for every case, for comparison:")
    for answer, base in baselines(cases).items():
        print(
            f"  {answer:<17}{base['correct']:>3} right,"
            f"{base['false_acceptance']['count']:>4} wrongly accepted"
        )
    print(
        "\nFew wrong answers mean little without the number answered. This is an open"
        "\ndevelopment set, written with this project, not a measure of general accuracy."
    )
    return 0


def parser():
    top = argparse.ArgumentParser(
        prog="pantheon",
        description="Check financial statements against source text. Runs offline.",
    )
    commands = top.add_subparsers(dest="command", required=True)
    check = commands.add_parser(
        "verify",
        help="check a report against its source",
        description="Compare the figures and quotations in a report with source text.",
        epilog=EXIT,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    check.add_argument(
        "--source", required=True, help="UTF-8 text file, or - for stdin"
    )
    check.add_argument(
        "--report", required=True, help="UTF-8 text file, or - for stdin"
    )
    check.add_argument(
        "--subject", action="append", help="company both texts are about (repeatable)"
    )
    check.add_argument(
        "--json", action="store_true", help="print the full result as JSON"
    )
    check.set_defaults(run=_verify)
    bench = commands.add_parser(
        "benchmark",
        help="score answers on the open evaluation cases",
        description="Score the checker, or your own answers, on the evaluation cases.",
        epilog='Answers are JSON Lines: {"id": "num-01", "answer": "contradicted"}. '
        f"Labels: {', '.join((*LABELS, ABSTAIN))}.",
    )
    bench.add_argument("--answers", help="JSON Lines file with one answer per case")
    bench.add_argument("--cases", help="use another case file with the same fields")
    bench.add_argument(
        "--sample", action="store_true", help="show a few cases and stop"
    )
    bench.add_argument("--json", action="store_true", help="print the scores as JSON")
    bench.set_defaults(run=_benchmark)
    return top


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = parser().parse_args(argv)
    try:
        return args.run(args)
    except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as error:
        print(f"pantheon: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
