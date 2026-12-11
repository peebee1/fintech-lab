# A settlement fail costs more to carry than to be fined

Settlement discipline is priced as a fine. On this book the fine is 40 percent of the
bill: carrying the unsettled consideration costs 1.15 bp a day against a 1.00 bp CSDR
penalty on a liquid name. The other 60 percent is financing nobody puts in the risk
report.

The second claim is about the control the rules require. The mandatory buy-in spends
USD 4.04 for every USD 1.00 of penalty and carry it stops, at every spread in the
sweep. Releasing the portion of the trade that is already deliverable removes 70
percent of the bill for USD 2,909 of operations.

## Problem

A trade that does not settle on its intended date is a trade where one side has paid
and the other has not. The rules respond with a cash penalty per business day, scaled
by instrument liquidity. The penalty is small, and it is the number firms track.

Two costs sit around it and are larger:

- **Carry.** The seller has not been paid and the buyer has not received the stock.
  Somebody finances the gap, and at 4.20 percent a year that is 1.15 bp a day, more
  than the 1.00 bp penalty on the most liquid name.
- **The repair.** Chasing the counterparty, borrowing the shortfall, buying in,
  releasing a partial. Each has a price and a different effect on how long the fail
  lasts.

A desk that reports penalty spend is measuring the smallest of the three.

## Why it matters

Settlement fail rates are a supervisory metric, and the operations response is usually
one of two extremes: escalate everything, or wait for the buy-in deadline. Both are
priced wrong.

This artifact builds one book of 23,169 instructions, runs eight policies over the
same 808 fails, and prices each lever separately. The passive bill is USD 174,265.
The composite policy is USD 25,764, 85.22 percent lower, without touching the causes
of the fails at all. The single cheapest intervention is not a chase queue or a buy-in:
it is releasing the portion already in the account, which costs USD 2,909 in total and
removes 70 percent of the bill.

The buy-in result is the uncomfortable one. It binds 27 times and adds USD 7,859 over
the same policy without it, because it pays USD 10,445 to stop USD 2,586 of penalty and
carry. It is also the only lever that closes the position, and this model deliberately
does not price that benefit. See Limits.

## Design

One business day loop per fail. The cause and its exogenous duration are drawn once
from the seeded book and never change between policies, so every row differs only by
the levers it applies.

| Cause | Fails | Mean failing days | Consideration |
|---|---|---|---|
| stock short | 307 | 5.47 | USD 79.43M |
| unmatched instruction | 253 | 1.92 | USD 76.98M |
| cash short | 107 | 1.86 | USD 25.27M |
| FX leg unconfirmed | 101 | 4.09 | USD 30.54M |
| corporate action | 40 | 13.20 | USD 10.98M |

Levers, each priced in the model:

| Lever | Price | Effect |
|---|---|---|
| partial release | USD 3.60 an action | cuts the failing base by the deliverable portion, 35 to 95 percent |
| chase | USD 2.25 a touch, 6 touches a day | removes one failing day per touch |
| recall | 45 bp a year on the borrowed value | clears a stock short next day |
| buy-in | 25 bp of consideration plus USD 150 | ends the fail on the deadline, day 11 |

Policies are combinations:

| Policy | Partial | Chase | Recall | Buy-in |
|---|---|---|---|---|
| passive | no | 0 | no | no |
| partial | yes | 0 | no | no |
| chase_arrival | no | 6, oldest first | no | no |
| chase_exposure | no | 6, highest daily cost first | no | no |
| recall | no | 0 | yes | no |
| buyin_partial | yes | 0 | no | yes |
| composite | yes | 6, highest daily cost first | yes | no |
| oracle_floor | instant settlement, a lower bound, not an achievable policy | | | |

Decisions and tradeoffs:

| Decision | Choice | Why | What it costs |
|---|---|---|---|
| Penalty rate | CSDR cash penalty levels, 1.0 bp a day liquid, 0.5 bp illiquid and SME | the rate is the public rule, not a parameter | the actual rate depends on the instrument and the day, and revisions are not modelled |
| Carry | 4.20 percent a year on the unsettled consideration | a desk funds the gap, and this is the number that makes the claim | real funding is currency and desk specific |
| Queue capacity | 6 touches a day | set so the queue binds, which is the only way queue order can matter | one analyst, not a team |
| Buy-in deadline | 11 business days after intended settlement | 4 days plus the 7 day extension | deferrals and partial buy-ins are not modelled |
| Partial release | deliverable portion released on the first failing day | the portion is there now, and holding it is the defect | eligibility rules per market are not modelled |
| Ground truth | cause and duration drawn before any policy runs | makes the rows comparable | synthetic causes, not observed ones |
| Value | one consideration per trade, unsettled until settlement | funding and penalty share one base | reuse of collateral and netting across trades is out |

## Run

```
cd artifacts/2026-12-11-settlement-fails
PYTHONPATH=. python3 -m settlefail.cli bench      # writes results/summary.json and summary.md
PYTHONPATH=. python3 -m settlefail.cli show       # prints the same numbers, no writes
```

From the lab root, `uv run pytest` runs the suite: 53 tests, under a second, no
network, no clock, no service.

## Results

Book: 23,169 instructions over 60 business days, USD 6.31B instructed, median ticket
USD 182,618. 808 fail, 3.48 percent of instructions, USD 223.21M of consideration.

| Policy | Penalty | Funding | Ops | Borrow | Buy-in | Total |
|---|---|---|---|---|---|---|
| passive | USD 69,847.40 | USD 104,417.56 | USD 0.00 | USD 0.00 | USD 0.00 | USD 174,264.96 |
| partial | USD 19,592.53 | USD 29,265.67 | USD 2,908.80 | USD 0.00 | USD 0.00 | USD 51,767.00 |
| chase_arrival | USD 62,883.47 | USD 93,623.94 | USD 841.50 | USD 0.00 | USD 0.00 | USD 157,348.91 |
| chase_exposure | USD 51,857.78 | USD 77,928.76 | USD 841.50 | USD 0.00 | USD 0.00 | USD 130,628.04 |
| recall | USD 42,151.58 | USD 62,540.43 | USD 0.00 | USD 979.27 | USD 0.00 | USD 105,671.28 |
| buyin_partial | USD 18,585.73 | USD 27,686.62 | USD 2,908.80 | USD 0.00 | USD 10,444.52 | USD 59,625.67 |
| composite | USD 8,738.80 | USD 13,088.91 | USD 3,698.55 | USD 238.20 | USD 0.00 | USD 25,764.46 |
| oracle_floor | USD 0.00 | USD 0.00 | USD 0.00 | USD 0.00 | USD 0.00 | USD 0.00 |

What the rows say:

- **The penalty is 40.08 percent of the passive bill.** Funding is 59.92 percent.
  Carry per failing day, 1.15 bp, exceeds the 1.00 bp liquid penalty. The fine is not
  the cost, it is the receipt for the cost.
- **Partial release is the cheapest lever by an order of magnitude.** USD 2,909 of
  operations removes USD 122,498 of the bill, 70.29 percent, because the deliverable
  portion is 75 percent of the trade on average and it costs one action to release.
- **Chasing is real but small.** 6 touches a day removes 25.04 percent. It also makes
  queue order matter: arrival order costs USD 157,348.91, daily cost order
  USD 130,628.04, a 17.0 percent gap for the same headcount. In the fuller policy,
  ordering by size alone lands within 0.01 percent of ordering by daily cost, so the
  finding is that any size aware order beats arrival, not that the score itself is
  magic.
- **Recalling the short is nearly free.** USD 979.27 of borrow removes 39.36 percent,
  because a stock short is the largest cause and a recall turns a nine day fail into
  one day.
- **Capacity saturates early.** 0 touches a day costs USD 34,881.41, 6 costs
  USD 25,764.46, 24 costs USD 24,524.58. The first six touches capture 88 percent of
  what the whole queue can do, and the last 18 add USD 1,239.88.
- **The buy-in loses at every spread tested.** 27 buy-ins at 25 bp cost USD 10,444.52
  and stop USD 2,585.85 of penalty and carry, 4.04 times. At 5 bp it still costs
  USD 5,328.80 and total lands USD 2,742.95 above release only. At 100 bp it is
  USD 78,809.68, 1.52 times the release only policy.
- **The composite never reaches the buy-in deadline.** 6 touches a day plus recall
  clears every fail before day 11, so the mandatory buy-in has nothing left to execute.
  The cheapest policy is the one where the required control never fires.

## Limits

- **Synthetic book.** 23,169 instructions and 808 fails, generated from a seed. The
  fail rate, 3.48 percent, is above the published CSDR average, on purpose, so the
  sample carries enough fails to compare policies. It is a stress book, not a
  representative one.
- **The buy-in is understated as a control.** It closes the position, which removes
  replacement cost risk in a moving market. This model prices only the penalty and
  carry it stops, so a risk adjusted view could justify a buy-in that this table
  rejects. That is a deliberate omission, stated here rather than buried.
- **Rates are levels, not a schedule.** CSDR rates depend on instrument class and are
  revised; 1.0 and 0.5 bp a day are the published cash penalty levels used here. A
  different rate scales the penalty column and does not change the carry comparison.
- **No netting or collateral reuse.** One consideration per trade, funded for every
  failing day. A real desk nets across trades and reuses collateral, which lowers
  carry and would narrow the gap to the penalty.
- **No market specific eligibility.** Partial release assumes the deliverable portion
  can settle in the same cycle. Some markets require a minimum lot or block partials.
- **Borrow is one flat rate.** 45 bp a year on the borrowed value, charged every
  failing day. Hard to borrow names cost more, and a recall can fail.
- **Ops cost is a planning rate.** USD 0.90 a minute loaded, 2.5 minutes a touch, 4
  minutes a partial. It is a parameter, and the conclusion is robust to doubling it
  because ops is under 15 percent of every total.
- **Queue order is tested, not optimized.** Three orders are compared. The optimal
  order under a daily budget is an assignment problem and is not solved here.
- **The horizon is business day indices.** Weekends are excluded by construction and
  holidays are not modelled, so day counts are slightly optimistic.

## Next

1. Price the buy-in's risk transfer: replacement cost in a moving market, and the
   deferral decision that most desks actually take instead.
2. Model partial settlement eligibility per market, with a minimum lot and a cycle
   cut off, which is what decides whether the cheapest lever is available.
3. Replace the synthetic book with a month of real, anonymised fail and settlement
   timestamps from one broker, and re-score every policy.
4. Add collateral reuse and netting across trades, then check whether carry still
   dominates the penalty when funding is netted at the desk level.
