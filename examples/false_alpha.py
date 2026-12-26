"""Search for a winning trading rule in a market that has none.

Needs Python 3.10+ and numpy. Synthetic data only: no network, account or key.

    python examples/false_alpha.py                 # markets with no signal
    python examples/false_alpha.py --edge 0.5      # a real, weak signal (net information ratio 0.5)
    python examples/false_alpha.py --trials 1000 --histories 200 --seed 7

Each history is a new 20-year market of weekly returns with 20 signals. A rule is a weighting of the signals and is long
or short according to its sign. Two searches spend the same number of backtests: one draws rules at random, the other
breeds new rules from its best ones. The winner is then judged in four ways.

This is a small, separate demonstration. Its numbers are not those of the full study.
The interactive version gives the same results for the same seeds:
https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/
"""

import argparse
import math
from statistics import NormalDist

import numpy as np

WEEKS, SIGNALS, VOL, MEMORY, COST = 1040, 20, 0.02, 0.95, 0.0005
TEST = 312  # the last six years, untouched by the holdout version
LIMIT = NormalDist().inv_cdf(0.95)


def market(rng, edge):
    """Signals known at the close of week t, and the return of the week that follows."""
    x = rng.standard_normal((WEEKS, SIGNALS))
    for t in range(1, WEEKS):
        x[t] = MEMORY * x[t - 1] + math.sqrt(1 - MEMORY**2) * x[t]
    best = np.zeros(SIGNALS)
    k = 0.0
    if edge:
        best[rng.choice(SIGNALS, 3, replace=False)] = 1 / math.sqrt(3)
        trading = COST * 2 * math.acos(MEMORY) / math.pi / VOL
        k = (edge / math.sqrt(52) + trading) / math.sqrt(2 / math.pi)
    r = VOL * (k * x @ best + math.sqrt(1 - k * k) * rng.standard_normal(WEEKS))
    return x, r, best, k


def t_stat(rules, x, r):
    """t of each rule's weekly return after cost, against constant exposure with the same average."""
    p = np.where(rules @ x.T > 0, 1.0, -1.0)
    a = (p - p.mean(1, keepdims=True)) * r
    a[:, 1:] -= COST * np.abs(np.diff(p, axis=1))
    return a.mean(1) / a.std(1) * math.sqrt(len(r))


def unit(w):
    return w / np.linalg.norm(w, axis=1, keepdims=True)


def random_search(rng, x, r, trials):
    rules = unit(rng.standard_normal((trials, SIGNALS)))
    t = t_stat(rules, x, r)
    return rules[t.argmax()], t.max()


def adaptive_search(rng, x, r, trials, batch=20):
    """Breed each batch from the five best rules so far. A plain optimizer, not an AI agent."""
    rules, t = np.empty((0, SIGNALS)), np.empty(0)
    for step in np.geomspace(0.8, 0.2, trials // batch):
        new = rng.standard_normal((batch, SIGNALS))
        if len(rules):
            parents = rules[np.argsort(-t)[:5]]
            new = parents[rng.integers(0, 5, batch)] + step / math.sqrt(SIGNALS) * new
        new = unit(new)
        rules, t = np.vstack([rules, new]), np.append(t, t_stat(new, x, r))
    return rules[t.argmax()], t.max()


SEARCHES = {"random": random_search, "adaptive": adaptive_search}


def judge(rng, search, x, r, trials, replays=19):
    """Winner's t and rule, and whether each evaluation accepts it."""
    rule, t = search(rng, x, r, trials)
    flips = (search(rng, x, (r - r.mean()) * rng.choice([-1, 1], WEEKS), trials)[1] for _ in range(replays))
    early, _ = search(rng, x[:-TEST], r[:-TEST], trials)
    return rule, t, {
        "its own backtest": t > LIMIT,
        "count the trials (Bonferroni)": t > -NormalDist().inv_cdf(0.05 / trials),
        "replay the search on 19 no-edge histories": all(t > f for f in flips),
        "one look at untouched data": t_stat(early[None], x[-TEST:], r[-TEST:])[0] > LIMIT,
    }


def true_ir(rule, best, k):
    gain = k * math.sqrt(2 / math.pi) * rule @ best
    return (gain - COST * 2 * math.acos(MEMORY) / math.pi / VOL) * math.sqrt(52)


def run(seed=1, histories=40, trials=200, edge=0.0):
    if trials < 40 or trials % 20 or histories < 1 or not 0 <= edge <= 2:
        raise ValueError("trials: a multiple of 20 from 40 up; histories: 1 or more; edge: 0 to 2")
    out = {}
    for name, search in SEARCHES.items():
        rows = []
        for child in np.random.SeedSequence(seed).spawn(histories):
            data, looking = (np.random.default_rng(s) for s in child.spawn(2))
            x, r, best, k = market(data, edge)
            rule, t, verdicts = judge(looking, search, x, r, trials)
            rows.append((t * math.sqrt(52 / WEEKS), true_ir(rule, best, k), verdicts))
        out[name] = {
            "backtest": float(np.mean([a for a, _, _ in rows])),
            "true": float(np.mean([b for _, b, _ in rows])),
            "accepted": {v: float(np.mean([c[v] for _, _, c in rows])) for v in rows[0][2]},
        }
    return out


def main():
    ap = argparse.ArgumentParser(description="Search for a winning trading rule in a market that may have none.")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--histories", type=int, default=40)
    ap.add_argument("--trials", type=int, default=200)
    ap.add_argument("--edge", type=float, default=0.0, help="net information ratio of the best rule; 0 means none exists")
    a = ap.parse_args()
    result = run(a.seed, a.histories, a.trials, a.edge)
    print(f"{a.histories} markets, {a.trials} backtests each, true edge of the best possible rule: {a.edge:g}\n")
    for name, row in result.items():
        print(f"{name} search: the winner's backtest shows an information ratio of {row['backtest']:.2f}; "
              f"its true ratio is {row['true']:+.2f}")
        for verdict, share in row["accepted"].items():
            print(f"    accepted by {verdict:<44}{share:6.0%}")
    margin = 1.645 * math.sqrt(0.25 / a.histories)
    print(f"\nSampling error on these shares: up to {margin:.0%} either way. Use more histories to narrow it.")


if __name__ == "__main__":
    main()
