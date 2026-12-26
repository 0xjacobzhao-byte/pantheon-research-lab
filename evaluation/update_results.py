"""Record the checker's answer and a hash of its full result for every case.

Python tests and browser tests both compare against this file, so the two must
give the same results. Run it after an intended change to the checker:

    python evaluation/update_results.py
"""

import hashlib
import json
from pathlib import Path

from pantheon_lab import verify
from pantheon_lab.benchmark import decide, load_cases

PATH = Path(__file__).with_name("checker_results.json")


def results():
    rows = {}
    for case in load_cases():
        result = verify(case["source"], case["statement"])
        text = json.dumps(result, ensure_ascii=False)
        rows[case["id"]] = {
            "answer": decide(result),
            "sha256": hashlib.sha256(text.encode()).hexdigest(),
        }
    return rows


if __name__ == "__main__":
    PATH.write_text(json.dumps(results(), indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {PATH.name}")
