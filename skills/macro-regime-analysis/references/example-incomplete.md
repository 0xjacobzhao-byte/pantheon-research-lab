# Example: stale and missing evidence

Synthetic data for an invented economy, Norland, as of 20 March 2031. The user pasted this:

```
New orders 51.8, inventories 47.0 (Feb survey). In November: 49.5 and 48.9.
Claims 4-week average 208k, week ending 1 February. 13 weeks before that: 226k.
Headline CPI 2.6% Feb, 3.0% Nov.
Core PCE 2.5% Jan, 2.8% Oct.
VIX 14. High-yield spread 2.9%.
```

## Working

| Indicator | Now | Then | Change | Age on 20 Mar | Vote |
|---|---|---|---|---|---|
| Orders minus inventories | 4.8 (Feb) | 0.6 (Nov) | +4.2 pts | 20 days | UP |
| Claims, 4-week average | 208k (to 1 Feb) | 226k | -8.0% | 47 days, limit 14 | ABSTAIN, stale |
| Activity | not supplied | | | | ABSTAIN |
| Credit | not supplied | | | | ABSTAIN |
| Headline CPI YoY | 2.6% (Feb) | 3.0% (Nov) | -0.4pp | 20 days | DOWN |
| Core PCE YoY | 2.5% (Jan) | 2.8% (Oct) | -0.3pp | 48 days, limit 65 | DOWN |

The claims figure and the core PCE figure are almost the same age. One is stale and the other is not, because claims are published every week and core PCE once a month.

## Brief

**REGIME: UNRESOLVED | Norland | as of 20 March 2031 | window 3 months**
Growth UNRESOLVED (1 up, 0 down, 0 flat, 3 abstained), leaning up. Inflation DOWN (0 up, 2 down).
Confidence LOW: growth rests on one fresh indicator out of four.

**What can be said.** Inflation is slowing on both measures, from 3.0% to 2.6% headline and 2.8% to 2.5% core. It is still above a 2% target. The regime lies between Goldilocks (if growth is rising) and Slowdown (if it is falling). Those two call for very different worries, so choosing one would hide the main uncertainty.

**Supports growth.** Orders have pulled ahead of inventories, from a gap of 0.6 to 4.8.

**Contradicts.** Nothing fresh. That is an absence of evidence, not agreement.

**Risk dials.** Volatility 14 and high-yield spread 2.9%: both NOT RANKED, because no history was supplied. Calm markets are context and do not fill the missing growth votes.

**Missing.** Claims for the weeks since 1 February, any activity index, any credit series.

**Would change it.**
- Current claims, compared with the 4-week average 13 weeks earlier. At least 3% lower gives a second UP vote and GOLDILOCKS, with MEDIUM confidence at best because only two growth indicators would be fresh.
- At least 3% higher gives a 1-1 tie, and growth stays UNRESOLVED.
- Three months of an activity index would allow a majority either way.

**Fastest fix.** Paste the latest weekly claims release. It is the cheapest number that can settle the reading.
