# Input template and free sources

## Paste-in form

Copy, fill what you have, leave the rest blank. Blank rows abstain; they are not treated as flat.

```
Economy:
As-of date:
Window: 3 months

Indicator                         Now     Period   Then    Period   Source / release date
New orders index
Inventories index
Initial claims, 4-week average
Activity index (3-mo average) or IP YoY
Bank credit or business loans YoY
Headline CPI YoY
Core PCE YoY (or core CPI YoY)

Context only (never votes)
Copper price and unit / gold price
10-year and 2-year yield
10-year breakeven
High-yield or Baa spread

Risk dials
NFCI
VIX / 3-month VIX
10-year real yield
Central bank assets / government cash / reverse repo

Earlier first prints, if known:
```

**Smallest useful set:** headline CPI, core inflation, claims and one orders or activity measure, each now and three months ago. That can resolve both axes, but with only two growth indicators the best possible confidence is MEDIUM.

## US series on FRED

Any series can be downloaded without a key from `https://fred.stlouisfed.org/graph/fredgraph.csv?id=SERIES&cosd=YYYY-MM-DD`. The identifiers below returned data when checked in December 2026. Some hosts block outside requests; in that case open the series page in a browser and paste the values.

| Slot | Series | Handling |
|---|---|---|
| Orders | `NOCDFSA066MSFRBPHI` minus `IVCDFSA066MSFRBPHI` | Philadelphia Fed current new orders and inventories, diffusion indexes centred on 0. Regional and noisy: compare three-month averages and use the 5-point band. The ISM report gives the national version |
| Labour | `IC4WSA` | 4-week average, in persons |
| Activity | `CFNAIMA3`, or `INDPRO` | CFNAI is already a three-month average; turn INDPRO into YoY |
| Credit | `TOTBKCR` (weekly) or `BUSLOANS` (monthly) | Billions of dollars; turn into YoY |
| Headline | `CPIAUCSL` | Index; turn into YoY |
| Core | `PCEPILFE`, fallback `CPILFESL` | Index; turn into YoY |
| Real yield, breakeven | `DFII10`, `T10YIE` | Percent |
| Credit stress | `BAA10Y`, `BAMLH0A0HYM2` | Percent. The second is licensed by ICE: personal reading only, and FRED carries a limited history |
| Conditions, volatility | `NFCI`, `VIXCLS`, `VXVCLS` | Index levels |
| Liquidity | `WALCL`, `WTREGEN`, `RRPONTSYD` | Millions, millions, **billions** |

The Federal Reserve also publishes a monthly corporate credit spread and excess bond premium: `https://www.federalreserve.gov/econres/notes/feds-notes/ebp_csv.csv`.

## Formulas

- YoY = 100 x (index now / index 12 months earlier - 1)
- Change in YoY = YoY now - YoY three months earlier, in percentage points
- Claims change = 100 x (4-week average now / 4-week average 13 weeks earlier - 1); a negative number is an UP vote for growth
- Net liquidity, $ billions = (WALCL - WTREGEN) / 1000 - RRPONTSYD
- Copper-to-gold ratio: put both in dollars per troy ounce. Copper in USD per tonne / 32,150.7, or copper in USD per pound / 14.5833, then divide by the gold price. Track the change in the ratio, not its level

## Other economies

Keep the four growth slots and two inflation slots, and use national sources.

| Economy | Headline and core | Labour | Orders, activity, credit |
|---|---|---|---|
| Euro area | HICP and HICP excluding energy, food, alcohol and tobacco (Eurostat) | Unemployment rate, inverted | PMI orders and stocks; industrial production; ECB bank lending |
| United Kingdom | CPI and core CPI (ONS) | Unemployment or claimant count, inverted | PMI; monthly GDP; Bank of England lending |
| Japan | CPI and CPI excluding fresh food and energy | Unemployment, inverted | Tankan or PMI; industrial production; bank lending |
| China | CPI and core CPI (NBS) | Surveyed unemployment, inverted | PMI new orders minus finished-goods inventories; industrial output; total social financing growth |

Quarterly indicators may fill a slot if the quarter ended no more than 130 days before the as-of date; compare with the previous quarter and state the longer window. China's January and February data are distorted by the Lunar New Year: use the combined two-month figure or abstain.
