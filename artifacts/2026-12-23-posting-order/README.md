# Posting order is a small part of the overdraft bill

## Problem

A checking account posts its day's debits in some order: arrival, largest first,
smallest first. The order changes no transaction. It changes which item lands
when the balance is already below zero, and each debit paid below the buffer pays
a fee, up to a daily cap. The same month of purchases therefore produces different
fee bills under different sort orders. The argument about overdraft fees is
usually about that sort order. This bench prices the order against the other
levers a fee schedule has: the buffer, the daily cap, the overdraft limit, and
charging interest instead of a per-item fee.

## Why it matters

Overdraft fees are charged per event, not per dollar. On this book of 1,200
synthetic checking accounts over 120 days, a $35 fee sits on top of a median
shortfall that is a fraction of it: the median negative spell lasts 5 days and the
fees charged in it equal 59.9 percent of the deepest shortfall, an annualized
rate of 4,156 percent at the median and 18,127 percent at the 90th percentile. A
36 percent annual line on the same negative closing balances would have cost
$420.32 against $68,040 of per-item fees under chronological order, 161.9 times
less. Meanwhile the lever the debate is about, high to low posting, adds $1,540
or 2.3 percent. A $150 buffer removes 74.1 percent of the bill and the lowest
opening-balance quintile pays 43.3 percent of it.

## Design

One synthetic book: 1,200 accounts, 120 days, 263,563 presented items. Each
account gets an opening balance (lognormal, median $1,916.81), a pay cycle
(biweekly, weekly, monthly or irregular gig work; mean monthly income $3,780.70),
rent on day 1 to 3 of each 30 day period, two to four recurring bills, daily card
purchases (Poisson mean 1.6, lognormal amounts, 86 percent of them under $40), occasional
cash withdrawals and one occasional repair. Credits total $17,945,036.54 and
presented debits $12,318,387.42. No real customer data; every amount is integer
cents.

Each day credits post first. Debits then post in the policy's order:

- **high to low**: amount descending, arrival order breaks ties.
- **chronological**: arrival sequence.
- **low to high**: amount ascending.

An item that would take the balance below the $200 overdraft limit is returned
unpaid. An item paid while the balance is below the buffer is charged $35, at
most 3 fees a day, and the fee posts immediately so it moves the balance the next
item sees. A fourth policy replaces the per-item fee with a 36 percent annual
rate on each negative end-of-day balance.

Every policy runs on the same prepared items, so credits and presented debits
are identical across rows and only the posting outcome differs. A negative spell
runs from the first negative close to the day the balance clears; its rate is
fees divided by deepest shortfall, annualized over its length. The ledger
identity `closing = opening + posted credits - posted debits - fees` is asserted
per account on every policy and sweep.

### Decisions and tradeoffs

| Decision | Choice | What it costs | Why not the alternative |
|---|---|---|---|
| Fee attaches to the item | $35 per debit paid below the buffer | Cost per dollar depends on how small the item is | A percentage rate prices credit, and the credit-line row is that comparison |
| Fee posts immediately | It lowers the balance for later items that day | A fee can push the next item into a fee | End of day assessment hides the cascade the sort order is said to cause |
| Items beyond the limit are returned | $200 overdraft limit, no fee on a returned item | A bounce changes later balances | No limit lets a chronic deficit account post fees for all 120 days |
| Daily cap of 3 | Assumed, swept from 1 to none | Cap binds on only some account-days | The sweep shows what the cap is worth instead of asserting it |
| 36 percent line | Interest on negative closing balances | Same balances priced as money, not events | A per-item fee has no rate to compare |
| Integer cents | Every amount and fee in cents | No fractional interest in the fee path | Floats would let the identity drift |

## Run

```
cd artifacts/2026-12-23-posting-order
PYTHONPATH=$PWD uv run --project ../.. python -m posting.cli bench
```

Writes `results/summary.json` and `results/summary.md` in about 2.5 seconds.
Standard library only. Tests from the repo root:

```
uv run pytest artifacts/2026-12-23-posting-order
```

31 tests pass in about 0.2 seconds. `tools/gate.py` runs the suite twice and
re-derives both results files with the committed command.

## Results

Measured on the committed book, seed 20261223.

### Policy ladder

| Policy | Fees | Fees charged | Accounts charged | Account-days at cap | Returned items |
|---|---|---|---|---|---|
| High to low, buffer $0, cap 3 | $69,580.00 | 1,988 | 280 | 223 | 4,643 |
| Chronological, buffer $0, cap 3 | $68,040.00 | 1,944 | 276 | 169 | 4,438 |
| Low to high, buffer $0, cap 3 | $60,550.00 | 1,730 | 264 | 84 | 3,819 |
| High to low, buffer $50, cap 3 | $51,590.00 | 1,474 | 255 | 133 | 4,281 |
| Chronological, buffer $25, cap 3 | $58,590.00 | 1,674 | 264 | 125 | 4,251 |
| Chronological, buffer $50, cap 3 | $49,000.00 | 1,400 | 249 | 92 | 4,035 |
| Chronological, buffer $100, cap 3 | $31,360.00 | 896 | 224 | 27 | 3,572 |
| Chronological, buffer $0, cap 1 | $52,010.00 | 1,486 | 276 | 1,486 | 3,775 |
| High to low, buffer $0, no cap | $71,120.00 | 2,032 | 280 | 0 | 4,697 |
| Chronological, buffer $0, no cap | $68,775.00 | 1,965 | 276 | 0 | 4,463 |
| Chronological, 36 percent line | $0.00 | 0 | 0 | 0 | 2,121 |

### Ordering, same book

High to low charged $69,580.00 against $68,040.00 for chronological order, $1,540.00
or 2.3 percent more for 44 more fees. It returned 4,643 items worth $461,332.18
against 4,438 items worth $461,538.25, a difference of $206.07 in returned value on
$1,540.00 more in fees. The housekeeping almost cancels; the fee does not.

| Item size | Fees high to low | Fees chronological | Difference | Fee dollars high to low | Fee dollars chronological |
|---|---|---|---|---|---|
| Under $20 | 1,226 | 1,208 | +18 | $42,910.00 | $42,280.00 |
| $20 to $100 | 414 | 373 | +41 | $14,490.00 | $13,055.00 |
| $100 and up | 348 | 363 | -15 | $12,180.00 | $12,705.00 |

61.7 percent of the high to low fee dollars come from items under $20. The $20 to
$100 band carries the ordering difference: +41 fees.

### Buffer and cap

| Buffer | Chronological fees | Accounts charged | High to low fees | Accounts charged |
|---|---|---|---|---|
| $0 | $68,040.00 | 276 | $69,580.00 | 280 |
| $25 | $58,590.00 | 264 | $60,340.00 | 270 |
| $50 | $49,000.00 | 249 | $51,590.00 | 255 |
| $100 | $31,360.00 | 224 | $33,005.00 | 233 |
| $150 | $17,640.00 | 202 | $18,795.00 | 212 |

A $150 buffer cuts the chronological bill by $50,400.00 or 74.1 percent. The sweep
stops at $150 because a buffer equal to the $200 limit cannot fire a fee: no item
may be paid below the limit, so the fee rule is never reached and that row would
be zero by construction.

| Daily cap | Chronological fees | Fees charged | Account-days at cap | High to low fees |
|---|---|---|---|---|
| 1 | $52,010.00 | 1,486 | 1,486 | $51,555.00 |
| 2 | $64,855.00 | 1,853 | 550 | $65,730.00 |
| 3 | $68,040.00 | 1,944 | 169 | $69,580.00 |
| 5 | $68,775.00 | 1,965 | 2 | $71,120.00 |
| none | $68,775.00 | 1,965 | 0 | $71,120.00 |

Cap 3 against no cap is worth $735.00, 1.1 percent of the chronological bill. A cap
of 1 is worth $16,030.00 or 23.6 percent. At 3 the cap binds on 169 account-days
under chronological order and 223 under high to low.

### Limit sensitivity

| Overdraft limit | High to low fees | Chronological fees | Difference |
|---|---|---|---|
| $100 | $35,070.00 | $32,830.00 | 6.8% |
| $200 | $69,580.00 | $68,040.00 | 2.3% |
| $400 | $162,295.00 | $160,545.00 | 1.1% |

The ordering gap is not a constant. It shrinks as the limit rises, because a
larger limit pays more items into overdraft in both orders and the crossing day
matters less. The headline 2.3 percent is the 2.3 percent at a $200 limit and
this book's item mix.

### Who pays

| Opening quintile | Accounts | Mean opening | High to low fees | Share of fees | Mean fee per account |
|---|---|---|---|---|---|
| 1 | 240 | $519.74 | $30,135.00 | 43.3% | $125.56 |
| 2 | 240 | $1,182.16 | $24,500.00 | 35.2% | $102.08 |
| 3 | 240 | $1,957.04 | $8,820.00 | 12.7% | $36.75 |
| 4 | 240 | $2,914.09 | $3,220.00 | 4.6% | $13.42 |
| 5 | 240 | $3,000.00 | $2,905.00 | 4.2% | $12.10 |

The bottom two quintiles pay 78.5 percent of the fees and the top two 8.8 percent.
The lowest quintile pays 10.4 times the mean fee of the highest.

### What the money costs

A 36 percent annual line on the same negative closing balances would cost $420.32.
Per-item fees cost $68,040.00 under chronological order and $69,580.00 under high
to low, 161.9 and 165.5 times the interest. The line also pays fewer items late:
2,121 returned against 4,438 under the fee policy, 2,317 fewer bounces and
$52,804.06 less returned value, because fees no longer drag the balance down.

| Order | Negative spells | Censored | Spells with a fee | Median days | Median fee as percent of deepest shortfall | Median annualized rate | p90 annualized rate |
|---|---|---|---|---|---|---|---|
| High to low | 614 | 18 | 596 | 5 | 59.9% | 4,156% | 18,127% |
| Chronological | 614 | 17 | 597 | 5 | 60.6% | 4,050% | 16,970% |

Censored spells are still negative at day 120 and are left out of the rate
percentiles. The median spell is 5 days; the rates are fees over the deepest
shortfall in that spell, annualized.

Invariants across every policy and sweep: max ledger imbalance 0 cents, 0 items
that fail `posted + returned = presented`, credits identical across policies, and
the daily cap binds on 223 account-days under high to low.

## Limits

- The fee schedule is assumed: $35 per item, 3 per day cap, $200 overdraft limit,
  $0 buffer, 36 percent line. These are round modelling values, not a survey of
  any bank's published schedule.
- The book is synthetic and calmer than a real checking portfolio: mean monthly
  income $3,780.70 against mean monthly presented debits of $2,566.33. Fee
  payers sit in the low opening-balance and low income tail, so the incidence
  table is partly a property of the generator.
- Returned items are declined with no fee. A real bank charges an NSF fee on a
  returned ACH debit, so a schedule where rent bounces would earn more than this
  book shows.
- No fee reversals, no courtesy waivers, no savings-transfer overdraft
  protection, no early direct deposit, no positive interest, no holidays or
  weekend posting rules. Every one of the 120 days can post.
- One seed and one book. The ordering gap moves with the limit (table above) and
  with the item mix; a single seed is not a confidence interval.
- The annualized rate is `fees / deepest shortfall * 365 / days`, the payday-loan
  convention, not an APR any bank publishes. It flatters nothing and compares to
  nothing official.
- A buffer equal to the limit removes fees by construction, so the sweep stops at
  $150 and should not be read as a fee-free policy at $200.

## Next

- Sweep seeds and card frequency to put bounds on the ordering gap instead of one
  point estimate.
- Add the NSF fee on returned items and a card purchase decline path, then measure
  whether high to low bounces more rent than chronological does.
- Price overdraft protection from savings against both cash levers, including the
  transfer fee and the failure case when savings is empty.
- Solve for the breakeven overdraft: at 36 percent, how large must a shortfall be
  for a $35 per-item fee to be the cheaper price, and how many spells on this book
  are above it.
