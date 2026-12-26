# False Alpha

[False Alpha](https://0xjacobzhao-byte.github.io/pantheon-research-lab/false-alpha/) lets you search a simulated market for a winning trading rule and then judge the winner. Because the market is made up, the true value of every rule is known. You can see when a check is right and when it is fooled.

## What it calculates

**The market.** Twenty slow-moving signals and one weekly return, for 20 years. With nothing to find, the return ignores the signals. With a weak real edge, three of the signals carry a little information, and the best possible rule has a true information ratio of 0.5 a year after costs.

**A rule** weighs the twenty signals and is long or short each week. Every change of position costs 0.05% for each unit traded. Its gain is compared with a constant holding of the same average size, so that simply being long earns nothing. The result is an information ratio: the yearly gain divided by how much it varies. Grinold and Kahn's textbook *Active Portfolio Management* calls 0.5 good and 1.0 exceptional.

**The search** tests 40 to 1,000 rules on the same history and keeps the best one.

- *At random*: every rule is drawn independently.
- *Learn from the best*: each new batch of 20 varies the five best rules so far. This is a small optimizer, not an AI agent.

**The checks** each aim for at most 5% false approvals, one-sided.

| Check | What it does | Where it can go wrong |
| --- | --- | --- |
| The winner's own backtest | Tests the winner as if it were the only rule tried | Ignores the search |
| Count the tries | Divides the 5% by the number of rules (Bonferroni) | Assumes a list fixed in advance |
| Replay the whole search | Subtracts the average return, gives each week a random sign, and runs the entire search again on 19 such histories. The winner must beat all of them | Needs returns that are symmetric around their average. Misses many weak edges |
| Untouched years | Searches the first 14 years and tests that winner once on the last 6 | Has less data, so it misses more. It fails if you look and then change the search |

The page stops the replays at the first one that does as well as the winner, because the answer is then known.

**False approvals and finding a real edge are different things.** The left chart counts markets with nothing to find in which a check approves the winner. The right chart counts markets with a weak edge in which it approves a rule whose true value is above zero. The first is not the share of all tested rules that are false.

## Where the numbers come from

- **One market**: calculated in your browser each time. The page opens with market 1 of seed 1, the first one drawn. It was not chosen for its result.
- **400 markets**: calculated in advance by [false_alpha_reference.py](../scripts/false_alpha_reference.py), seed 2026, and labelled so on the page. Both searches see the same markets.
- **Your own run**: 40 markets at a time, with seed 1, calculated in your browser.

Bars show 95% sampling ranges (Wilson).

The browser version is a TypeScript port of [false_alpha.py](../examples/false_alpha.py), including the random numbers that NumPy draws. Tests require the same verdicts for the same seeds, and scores equal to nine decimals. This avoids a download of several megabytes for Python and NumPy.

## Repeat it in Python

You need Python 3.10 or later and numpy.

```sh
python -m pip install numpy
python examples/false_alpha.py                  # nothing to find
python examples/false_alpha.py --edge 0.5       # a weak real edge
python examples/false_alpha.py --trials 1000    # the page's default budget
```

The first command takes a few seconds and the last under a minute. It prints how often each check approves any rule, right or wrong. For the 400 markets on the page, use `--seed 2026 --histories 400`. To rebuild the page's numbers, run `python scripts/false_alpha_reference.py`, which takes several minutes.

## Limits

- Every percentage depends on this market, this kind of rule and these two searches. None is an error rate for real funds, traders or AI tools.
- Change the search and the numbers change, above all for the count of tries.
- The simulated returns have no trends, crashes or changing volatility, and the edge never fades. Real markets have all of these.
- "True edge" means a true value above zero, however small.
- This is a teaching version, with fewer markets, fewer replays and fewer checks than the full study. It is not a reproduction of it.

## The full study

[How to find a winning trading strategy in a market with no alpha](https://github.com/0xjacobzhao-byte/pantheon-research-overview/blob/main/docs/research/winning-strategy-no-alpha.md) reports the larger experiment. In simulated markets with no edge, a search that learned from its own backtests had a worthless rule approved in 96% of markets by the usual correction for the number of tries. A random search with the same number of tries: 2.5%. Those are the study's numbers. The page and the Python file calculate their own.

## Privacy and speed

The page has no account, analytics or server, and loads nothing from other sites. The settings are in the address so that you can share a setup. The simulation runs in background workers: about a second for one market, and up to a minute or two for 40 markets with 1,000 rules on a phone. You can cancel it.
