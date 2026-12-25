# A charged-off account is worth working, and the day to sell is a clock

Synthetic book of 15,000 charged-off accounts, seed 20261225. No real customer data. All amounts are integer cents.

## Book

| Item | Value |
|---|---|
| Accounts | 15,000 |
| Face value | $32,194,670.63 |
| Mean face | $2,146.31 |
| Median face | $1,506.44 |
| Months to limitation, min / median / max | 30 / 54 / 114 |
| Mean settlement fraction | 0.549 |
| Mean latent hazard multiplier | 1.030 |

## Ladder, same book

| Policy | Net NPV | % of face | Gross collected | Commission | Cost | Sale proceeds | Resolved | Sold | Reached limitation open |
|---|---|---|---|---|---|---|---|---|---|
| Write off, no contact | $162,453.35 | 0.50% | $183,325.42 | $0.00 | $0.00 | $0.00 | 153 | 0 | 14,869 |
| Sell at charge-off, 4 cents on the dollar | $1,287,786.83 | 4.00% | $0.00 | $0.00 | $0.00 | $1,287,786.83 | 0 | 15,000 | 0 |
| In-house contact until the limitation period | $388,824.12 | 1.21% | $1,311,833.46 | $0.00 | $978,986.25 | $0.00 | 1,130 | 0 | 13,891 |
| Place with a 26 percent agency until the limitation period | $1,609,861.30 | 5.00% | $2,366,594.95 | $610,211.70 | $0.00 | $0.00 | 2,037 | 0 | 12,983 |
| Place with a 34 percent agency until the limitation period | $1,942,407.05 | 6.03% | $3,199,267.90 | $1,081,380.06 | $0.00 | $0.00 | 2,729 | 0 | 12,290 |
| Standard agency 6 months, then sell | $1,588,662.73 | 4.93% | $781,944.31 | $203,305.52 | $0.00 | $1,058,152.31 | 660 | 14,340 | 0 |
| Standard agency 12 months, then sell | $1,706,828.85 | 5.30% | $1,230,305.53 | $319,879.44 | $0.00 | $887,247.60 | 1,075 | 13,925 | 0 |
| Standard agency 24 months, then sell | $1,857,831.85 | 5.77% | $1,878,650.56 | $488,449.15 | $0.00 | $632,074.63 | 1,617 | 13,383 | 0 |
| Standard agency 36 months, then sell | $1,830,299.12 | 5.69% | $2,205,381.62 | $570,997.05 | $0.00 | $393,859.12 | 1,884 | 11,185 | 1,940 |
| In-house 6 months, then standard agency | $1,362,687.02 | 4.23% | $2,035,541.64 | $416,484.07 | $110,841.25 | $0.00 | 1,765 | 0 | 13,255 |
| Sell clock: premium agency, sell at the crossover | $2,208,738.71 | 6.86% | $2,997,453.81 | $1,019,134.29 | $0.00 | $458,811.49 | 2,534 | 12,466 | 0 |
| Same clock, one score band for the whole book | $2,193,242.68 | 6.81% | $3,043,911.67 | $1,034,929.97 | $0.00 | $418,719.30 | 2,576 | 12,424 | 0 |

Bellman expectation for the sell clock: $2,240,310.62; realized on this book: $2,208,738.71, a gap of -1.41%. Accounts sold at charge-off: 0. One band for the whole book expects $2,178,972.63.

## The sell clock

Five-year term at charge-off (limitation at month 54), $1,500 face account. Breakeven is the sale price at which selling at charge-off beats working it.

| Band | Hazard multiplier | Value at charge-off | Sell month | Breakeven sale price | Accounts |
|---|---|---|---|---|---|
| 1 | 0.55 | 4.59% of face | 18 | 6.20 cents | 2,196 |
| 2 | 0.80 | 5.76% of face | 31 | 8.38 cents | 3,080 |
| 3 | 1.00 | 6.78% of face | 39 | 9.92 cents | 4,486 |
| 4 | 1.25 | 8.05% of face | 46 | 11.63 cents | 3,088 |
| 5 | 1.60 | 9.80% of face | 53 | 13.70 cents | 2,150 |

## The limitation period

| Term (years) | Months to limitation | Share of book | Band 1 value / sell | Band 3 value / sell | Band 5 value / sell |
|---|---|---|---|---|---|
| 3 | 30 | 15% | 4.59% / 18 | 6.72% / 29 | 9.41% / 29 |
| 4 | 42 | 25% | 4.59% / 18 | 6.78% / 39 | 9.73% / 41 |
| 5 | 54 | 35% | 4.59% / 18 | 6.78% / 39 | 9.80% / 53 |
| 6 | 66 | 15% | 4.59% / 18 | 6.78% / 39 | 9.80% / 55 |
| 10 | 114 | 10% | 4.59% / 18 | 6.78% / 39 | 9.80% / 55 |

## Sensitivity

| Sale price at charge-off | Expected value | % of face | Sold at charge-off |
|---|---|---|---|
| 3 cents | $2,157,518.71 | 6.70% | 0 |
| 4 cents | $2,240,310.62 | 6.96% | 0 |
| 5 cents | $2,344,403.10 | 7.28% | 0 |
| 6 cents | $2,475,948.30 | 7.69% | 0 |
| 8 cents | $2,829,140.73 | 8.79% | 2,196 |

| Hazard decay tau (months) | Expected value | % of face |
|---|---|---|
| 12 | $1,901,717.82 | 5.91% |
| 18 | $2,240,310.62 | 6.96% |
| 24 | $2,569,381.97 | 7.98% |

| Discount rate | Expected value | % of face |
|---|---|---|
| 0% | $2,473,123.54 | 7.68% |
| 8% | $2,240,310.62 | 6.96% |
| 15% | $2,085,289.52 | 6.48% |

## Other seeds

| Seed | Face value | Sell now | Premium forever | Sell clock | % of face | Band 1 sell month | Band 5 sell month |
|---|---|---|---|---|---|---|---|
| 20261226 | $32,360,575.99 | $1,294,423.04 | $2,036,959.63 | $2,282,640.32 | 7.05% | 18 | 53 |
| 20261227 | $32,563,764.62 | $1,302,550.58 | $1,978,543.62 | $2,243,093.68 | 6.89% | 18 | 53 |
| 20261228 | $32,457,988.48 | $1,298,319.54 | $1,955,077.29 | $2,190,548.13 | 6.75% | 18 | 53 |

## Invariants

- Accounts in exactly one end state in every row: max error 0.
- Cash identity net = gross - commission - cost + sale proceeds: max error 0.0 cents.
- Gross collections ordered by treatment intensity (premium >= standard >= in house >= write off) on the shared draws: True.
