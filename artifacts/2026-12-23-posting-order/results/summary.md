# Posting order is a small part of the overdraft bill

Synthetic book of 1,200 checking accounts over 120 days, seed 20261223.
Fee $35 per item paid below the buffer, 3 per day cap, $200 overdraft limit, buffer $0 unless the row says otherwise.
No real customer data. All amounts are integer cents.

## Book

| Item | Value |
|---|---|
| Accounts | 1,200 |
| Days | 120 |
| Presented items | 263,563 |
| Credits | 11,816 |
| Debits presented | 251,747 |
| Credit value | $17,945,036.54 |
| Debit value presented | $12,318,387.42 |
| Median opening balance | $1,916.81 |
| Mean monthly income | $3,780.70 |
| Items per account-day | 1.83 |

## Policies

| Policy | Fees | Fees charged | Accounts charged | Account-days at cap | Returned items | Returned value | Negative account-days |
|---|---|---|---|---|---|---|---|
| High to low, buffer $0, cap 3 | $69,580.00 | 1,988 | 280 | 223 | 4,643 | $461,332.18 | 3,436 |
| Chronological, buffer $0, cap 3 | $68,040.00 | 1,944 | 276 | 169 | 4,438 | $461,538.25 | 3,430 |
| Low to high, buffer $0, cap 3 | $60,550.00 | 1,730 | 264 | 84 | 3,819 | $467,811.60 | 3,207 |
| High to low, buffer $50, cap 3 | $51,590.00 | 1,474 | 255 | 133 | 4,281 | $447,451.29 | 3,451 |
| Chronological, buffer $25, cap 3 | $58,590.00 | 1,674 | 264 | 125 | 4,251 | $454,955.83 | 3,404 |
| Chronological, buffer $50, cap 3 | $49,000.00 | 1,400 | 249 | 92 | 4,035 | $448,307.54 | 3,400 |
| Chronological, buffer $100, cap 3 | $31,360.00 | 896 | 224 | 27 | 3,572 | $433,972.82 | 3,355 |
| Chronological, buffer $0, cap 1 | $52,010.00 | 1,486 | 276 | 1,486 | 3,775 | $451,118.34 | 3,333 |
| High to low, buffer $0, no cap | $71,120.00 | 2,032 | 280 | 0 | 4,697 | $461,485.17 | 3,454 |
| Chronological, buffer $0, no cap | $68,775.00 | 1,965 | 276 | 0 | 4,463 | $462,001.91 | 3,438 |
| Chronological, 36 percent line | $0.00 | 0 | 0 | 0 | 2,121 | $408,734.19 | 3,226 |

## Ordering, same book

High to low charged $69,580.00 against $68,040.00 for chronological order, $1,540.00 or 2.3 percent more for +44 fees. High to low returned 4,643 items worth $461,332.18; chronological returned 4,438 worth $461,538.25. The same items are presented in both runs, so the difference is what the sort order did to the fee.

| Item size | Fees under high to low | Fees under chronological | Difference | Fees dollars high to low | Fees dollars chronological |
|---|---|---|---|---|---|
| under 20 | 1,226 | 1,208 | +18 | $42,910.00 | $42,280.00 |
| 20 to 100 | 414 | 373 | +41 | $14,490.00 | $13,055.00 |
| 100 plus | 348 | 363 | -15 | $12,180.00 | $12,705.00 |

## Buffer sweep

| Buffer | Chronological fees | Accounts charged | High to low fees | Accounts charged |
|---|---|---|---|---|
| $0 | $68,040.00 | 276 | $69,580.00 | 280 |
| $25 | $58,590.00 | 264 | $60,340.00 | 270 |
| $50 | $49,000.00 | 249 | $51,590.00 | 255 |
| $100 | $31,360.00 | 224 | $33,005.00 | 233 |
| $150 | $17,640.00 | 202 | $18,795.00 | 212 |

The sweep stops at $150 because a buffer equal to the $200 overdraft limit cannot fire a fee: no item may be paid below the limit, so the fee rule is never reached and that row would be zero by construction.

## Daily cap sweep

| Daily cap | Chronological fees | Fees charged | Account-days at cap | High to low fees | Fees charged |
|---|---|---|---|---|---|
| 1 | $52,010.00 | 1,486 | 1,486 | $51,555.00 | 1,473 |
| 2 | $64,855.00 | 1,853 | 550 | $65,730.00 | 1,878 |
| 3 | $68,040.00 | 1,944 | 169 | $69,580.00 | 1,988 |
| 5 | $68,775.00 | 1,965 | 2 | $71,120.00 | 2,032 |
| none | $68,775.00 | 1,965 | 0 | $71,120.00 | 2,032 |

## Limit sensitivity

| Overdraft limit | High to low fees | Chronological fees | Difference | High to low returned | Chronological returned |
|---|---|---|---|---|---|
| $100 | $35,070.00 | $32,830.00 | 6.8% | 3,865 | 3,597 |
| $200 | $69,580.00 | $68,040.00 | 2.3% | 4,643 | 4,438 |
| $400 | $162,295.00 | $160,545.00 | 1.1% | 5,821 | 5,538 |

## Who pays

Accounts sorted by opening balance into five equal groups. Fee dollars are the high to low baseline.

| Opening quintile | Accounts | Mean opening | High to low fees | Share of fees | Mean fee per account | Chronological fees |
|---|---|---|---|---|---|---|
| 1 | 240 | $519.74 | $30,135.00 | 43.3% | $125.56 | $29,470.00 |
| 2 | 240 | $1,182.16 | $24,500.00 | 35.2% | $102.08 | $24,185.00 |
| 3 | 240 | $1,957.04 | $8,820.00 | 12.7% | $36.75 | $8,225.00 |
| 4 | 240 | $2,914.09 | $3,220.00 | 4.6% | $13.42 | $3,080.00 |
| 5 | 240 | $3,000.00 | $2,905.00 | 4.2% | $12.10 | $3,080.00 |

## What the money costs

A 36 percent annual line on the same negative closing balances would cost $420.32. The per-item fees cost $68,040.00 under chronological order and $69,580.00 under high to low, 161.9 and 165.5 times the interest.

| Order | Negative spells | Censored | Spells with a fee | Median days | Median fee as percent of deepest shortfall | Median annualized rate | p90 annualized rate |
|---|---|---|---|---|---|---|---|
| High to low | 614 | 18 | 596 | 5 | 59.9% | 4,156% | 18,127% |
| Chronological | 614 | 17 | 597 | 5 | 60.6% | 4,050% | 16,970% |

## Invariants

- Max ledger imbalance across every policy and sweep: 0 cents.
- Posted plus returned debits equal presented debits on every policy: True.
- Credits identical across every policy: True.
- Items that fail the posted-plus-returned identity: 0.
- Daily cap binds: True (223 account-days at the cap under high to low).
