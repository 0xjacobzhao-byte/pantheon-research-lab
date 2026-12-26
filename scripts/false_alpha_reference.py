"""Write the results that the False Alpha page shows before anything runs in the browser.

They come from examples/false_alpha.py. The same script writes the single markets
that the browser tests compare with. It takes about ten minutes on four cores:

    python scripts/false_alpha_reference.py
"""

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))
import false_alpha as lab  # noqa: E402

PAGE = ROOT / "frontend" / "src" / "playground" / "false-alpha"
SEED, MARKETS = 2026, 400
BUDGETS, EDGES = (40, 100, 200, 500, 1000), (0.0, 0.5)
CHECKS = ("backtest", "count", "replay", "holdout")


def market(seed, index, trials, edge, name):
    """One market and one search, with the same random streams as `false_alpha.run`."""
    child = np.random.SeedSequence(seed, spawn_key=(index,))
    streams = child.spawn(2)
    data, looking = (np.random.default_rng(s) for s in streams)
    x, r, best, k = lab.market(data, edge)
    search = lab.SEARCHES[name]
    rule, t, verdicts = lab.judge(looking, search, x, r, trials)
    # The untouched years judge a rule found on the earlier years only. Find it again.
    again = np.random.default_rng(streams[1])
    search(again, x, r, trials)
    early, _ = search(again, x[: -lab.TEST], r[: -lab.TEST], trials)
    return {
        "t": float(t),
        "truth": float(lab.true_ir(rule, best, k)),
        "early_truth": float(lab.true_ir(early, best, k)),
        "passed": dict(zip(CHECKS, map(bool, verdicts.values()))),
    }


def real(row, check):
    """Whether a check approved a rule whose true value is above zero."""
    return row["passed"][check] and row["early_truth" if check == "holdout" else "truth"] > 0


def row(job):
    index, trials, edge, name = job
    return market(SEED, index, trials, edge, name)


def summary(rows):
    years = lab.WEEKS / 52
    return {
        "shown": round(float(np.mean([x["t"] for x in rows])) / years**0.5, 4),
        "truth": round(float(np.mean([x["truth"] for x in rows])), 4),
        "passed": {c: sum(x["passed"][c] for x in rows) for c in CHECKS},
        "real": {c: sum(real(x, c) for x in rows) for c in CHECKS},
    }


def main():
    fixture = [
        {"seed": seed, "market": index, "trials": trials, "edge": edge, "search": name}
        | market(seed, index, trials, edge, name)
        for seed, index, trials in ((1, 0, 200), (1, 7, 40), (7, 3, 100), (2**33 + 5, 2, 100), (1, 13, 1000))
        for edge in EDGES
        for name in lab.SEARCHES
    ]
    (PAGE / "parity.json").write_text(json.dumps(fixture, indent=1) + "\n")
    setups = []
    with ProcessPoolExecutor() as pool:
        for edge in EDGES:
            for trials in BUDGETS:
                for name in lab.SEARCHES:
                    jobs = [(i, trials, edge, name) for i in range(MARKETS)]
                    rows = list(pool.map(row, jobs, chunksize=5))
                    setups.append({"edge": edge, "trials": trials, "search": name} | summary(rows))
                    print(setups[-1], flush=True)
    result = {"seed": SEED, "markets": MARKETS, "setups": setups}
    (PAGE / "reference.json").write_text(json.dumps(result, indent=1) + "\n")


if __name__ == "__main__":
    main()
