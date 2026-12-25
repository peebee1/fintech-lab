# A charged-off account is worth working, and the day to sell is a clock

## Problem

After about six months of delinquency a card issuer charges off an account. The
balance is still an asset with three exits: work it with a collection agency on
commission, contact the customer in house, or sell it to a debt buyer for cash
today. The buyer quotes cents on the dollar and pays less as the account ages.
The agency takes a share of what it collects. When the contract's limitation
period expires the issuer cannot sue, the buyer pays nothing, and only voluntary
payments remain. The decision is not collect or write off. It is which
treatment, and the month to stop.

## Why it matters

On a synthetic book of 15,000 charged-off accounts and $32,194,670.63 of face
value, selling at charge-off collects 4.00 percent, $1,287,786.83. A 34 percent
agency left on the account until the limitation period collects 6.03 percent,
$1,942,407.05. A stop rule that works each account with that agency and sells
it in the month its remaining value falls to the buyer's price collects 6.86
percent, $2,208,738.71: 71.5 percent more than selling at charge-off and 13.7
percent more than holding everything to the limit.

The sell date is a clock, and the recovery score band sets it: month 18 for
band 1 and month 53 for band 5 on a five-year term. The 26 percent agency, the
obvious cheaper choice, never wins on this model: its fee is 8 points lower and
its monthly collection chance is 35.2 percent lower, so net of commission it
earns 20.7 percent less per account-month at every age. The score band is the
smaller lever. One band for the whole book expects $61,337.99 less, 2.81
percent, because the clock already captures most of the value.

## Design

One synthetic book, seed 20261225. Each account is drawn at charge-off with a
face balance (lognormal, median $1,506.44, mean $2,146.31), a recovery score
band 1 to 5 (shares 15, 20, 30, 20 and 15 percent; mean hazard multipliers 0.55,
0.80, 1.00, 1.25 and 1.60), a contract term of 3, 4, 5, 6 or 10 years (shares
15, 25, 35, 15 and 10 percent), a settlement fraction (uniform 35 to 75 percent
of face, mean 55 percent) and 120 monthly uniform draws. The account is already
six months delinquent at charge-off, so the limitation period lands 30 to 114
months later. A latent multiplier varies within each band (lognormal sigma
0.35, mean 1), so the band is information, not the truth. No real customer
data.

Each month after charge-off, a treatment settles the account with hazard
`base x band multiplier x exp(-age/18)`. Base at band 3 is 0.45 percent a month
in house, 0.85 percent with a 26 percent agency and 1.15 percent with a 34
percent agency. A settlement pays the account's drawn fraction of face; the
agency keeps its commission on the cash; in-house contact costs $1.25 per
active account-month. The buyer's price is 4.0 cents on the dollar times
`exp(-age/40)` while the account is inside its limitation period and zero
after. Once the limitation period passes, no treatment is possible and a 0.05
percent monthly voluntary hazard remains. Cash at month `a` is discounted at 8
percent a year. The horizon is 120 months.

The planner sees the band, the age and the limitation date, and plans on the
mean settlement fraction, not the account's own. Its value at age `a` is a
Bellman table: the larger of the sale price and, for each treatment, expected
cash this month plus the discounted continuation value minus its cost. Below
the limitation period a plan is a premium agency for a prefix of months and a
sale for the rest; on all 25 band and term combinations that is the shape the
table returns, and in-house and the standard agency are never chosen.

Twelve policies replay the same draws on the same book: write off, sell at
charge-off, three fixed treatments, four "standard agency for N months then
sell" rungs, in-house then agency, the stop rule, and the stop rule with one
band for the whole book. Every policy's cash identity
`net = gross - commission - cost + sale proceeds` is asserted, and every
account ends in exactly one of resolved, sold or open at the horizon.

### Decisions and tradeoffs

| Decision | Choice | What it costs | Why not the alternative |
|---|---|---|---|
| Charge-off point | 6 months past due, limitation clock starts there | Every term has 6 months less court time | 180 days is the usual charge-off point; later shifts the clock and changes nothing else |
| Recovery shape | hazard = base x band x exp(-age/18) | The whole table is a model, not a fitted tape | A one parameter decay is the smallest model with a crossover; tau is swept 12 to 24 |
| Treatment scale | 0.45 / 0.85 / 1.15 percent a month at band 3 | Levels are assumptions, only the ordering is meaningful | Relative rates isolate the agency choice; the paper cites no estimate |
| Settlement fraction | Uniform 35 to 75 percent of face | The planner cannot see the drawn fraction | Using the draw in the plan would leak the answer; the mean is what a portfolio knows |
| Commission | 0, 26 or 34 percent of cash collected, no fixed fee | A placement fee would move the crossover | Contingency collection is priced per dollar |
| In-house cost | $1.25 per active account-month | In-house has to be able to lose | A free contact would always beat selling |
| Sale price | 4.0 cents times exp(-age/40) before limitation, 0 after | The level sets when selling starts, the decay sets the crossover | A flat price makes selling at charge-off optimal for every band at once |
| Limitation period | Term minus 6 months, independent of band | Bands 3 to 5 are capped at 29 months on a 3 year term | The period is a contract property, not a score property |
| Discount rate | 8 percent a year | A dollar at month 53 is worth 71 cents | Without discounting the plan waits for tails worth almost nothing |
| Horizon | 120 months | Nothing after the longest limitation | A shorter horizon truncates the 10 year term |
| Score band | Plan on the band mean multiplier | Within band variation is invisible to the plan | A planner who knew the latent multiplier would price the account, not the band |

## Run

```
cd artifacts/2026-12-25-chargeoff-recovery
PYTHONPATH=$PWD uv run --project ../.. python -m chargeoff.cli bench
```

Writes `results/summary.json` and `results/summary.md` in about 11 seconds.
Standard library only. Tests from the repo root:

```
uv run pytest artifacts/2026-12-25-chargeoff-recovery
```

38 tests pass in about 0.5 seconds. `tools/gate.py` runs the suite twice and
re-derives both results files with the committed command.

## Results

Measured on the committed book, seed 20261225, and its three extra seeds.

### The ladder, same book

| Policy | Net NPV | % of face | Gross collected | Commission | Cost | Sale proceeds | Resolved | Sold | Reach limit open |
|---|---|---|---|---|---|---|---|---|---|
| Write off, no contact | $162,453.35 | 0.50% | $183,325.42 | $0.00 | $0.00 | $0.00 | 153 | 0 | 14,869 |
| Sell at charge-off, 4 cents | $1,287,786.83 | 4.00% | $0.00 | $0.00 | $0.00 | $1,287,786.83 | 0 | 15,000 | 0 |
| In-house to the limitation | $388,824.12 | 1.21% | $1,311,833.46 | $0.00 | $978,986.25 | $0.00 | 1,130 | 0 | 13,891 |
| 26 percent agency to the limitation | $1,609,861.30 | 5.00% | $2,366,594.95 | $610,211.70 | $0.00 | $0.00 | 2,037 | 0 | 12,983 |
| 34 percent agency to the limitation | $1,942,407.05 | 6.03% | $3,199,267.90 | $1,081,380.06 | $0.00 | $0.00 | 2,729 | 0 | 12,290 |
| 26 percent agency 6 months, then sell | $1,588,662.73 | 4.93% | $781,944.31 | $203,305.52 | $0.00 | $1,058,152.31 | 660 | 14,340 | 0 |
| 26 percent agency 12 months, then sell | $1,706,828.85 | 5.30% | $1,230,305.53 | $319,879.44 | $0.00 | $887,247.60 | 1,075 | 13,925 | 0 |
| 26 percent agency 24 months, then sell | $1,857,831.85 | 5.77% | $1,878,650.56 | $488,449.15 | $0.00 | $632,074.63 | 1,617 | 13,383 | 0 |
| 26 percent agency 36 months, then sell | $1,830,299.12 | 5.69% | $2,205,381.62 | $570,997.05 | $0.00 | $393,859.12 | 1,884 | 11,185 | 1,940 |
| In-house 6 months, then 26 percent agency | $1,362,687.02 | 4.23% | $2,035,541.64 | $416,484.07 | $110,841.25 | $0.00 | 1,765 | 0 | 13,255 |
| Stop rule: 34 percent agency, sell at the crossover | $2,208,738.71 | 6.86% | $2,997,453.81 | $1,019,134.29 | $0.00 | $458,811.49 | 2,534 | 12,466 | 0 |
| Same stop rule, one band for the book | $2,193,242.68 | 6.81% | $3,043,911.67 | $1,034,929.97 | $0.00 | $418,719.30 | 2,576 | 12,424 | 0 |

The Bellman expectation for the stop rule is $2,240,310.62; it realizes
$2,208,738.71, 1.41 percent below the expectation. The gap is sampling noise on
15,000 accounts, and the three extra seeds land from 7.05 to 6.75 percent of
face against a 6.96 percent expectation.

In-house contact costs 74.63 cents for every dollar it collects: $978,986.25 of
contact against $1,311,833.46 of cash, 1.21 percent net. The 26 percent agency
shows 25.78 percent commission on gross and the 34 percent agency 33.80
percent. The 36 month rung is worth less than the 24 month rung, $1,830,299.12
against $1,857,831.85, because 1,940 accounts reach their limitation period
open and have no buyer left; the 24 month rung strands none. The stop rule
sells 12,466 accounts and collects from 2,534, and its sale proceeds are 20.77
percent of its net value.

### The sell clock

Five-year term at charge-off (limitation at month 54), $1,500 face account. The
breakeven price is the sale price at which selling at charge-off beats working
the account.

| Band | Hazard multiplier | Value at charge-off | Sell month | Breakeven sale price | Accounts in book |
|---|---|---|---|---|---|
| 1 | 0.55 | 4.59% of face | 18 | 6.20 cents | 2,196 |
| 2 | 0.80 | 5.76% of face | 31 | 8.38 cents | 3,080 |
| 3 | 1.00 | 6.78% of face | 39 | 9.92 cents | 4,486 |
| 4 | 1.25 | 8.05% of face | 46 | 11.63 cents | 3,088 |
| 5 | 1.60 | 9.80% of face | 53 | 13.70 cents | 2,150 |

Two decays cross. The account's remaining recovery value falls with an 18 month
time constant and the buyer's price falls with a 40 month constant, so working
the account wins early and the buyer wins late. The crossover is the sell date.
Working the weakest band is worth 14.75 percent more than selling it at
charge-off; working the strongest band is worth 145.0 percent more. At 4.0
cents no account in any band is sold at charge-off. A 6.20 cent price would
make band 1 sell at charge-off, and at 8 cents the whole weakest band sells on
day one (the sensitivity table shows 2,196 accounts sold at charge-off).

### The agency choice

A 34 percent agency collects 35.2 percent more gross than a 26 percent agency
and keeps 66 cents of each dollar against 74 cents. Net per account-month it
earns 0.759 percent of face at band 3 against 0.629 percent, 20.7 percent more
at every age. The 26 percent agency would need a 20.7 percent higher collection
rate to catch up, and the 34 percent agency's fee could rise to 45.3 percent
before the 26 percent agency wins. On the ladder the fixed premium policy beats
the fixed standard policy by $332,545.75, 20.66 percent. The cheaper fee is not
a strategy; it is a smaller share of a smaller pool.

### The limitation period

| Term (years) | Months to limitation | Share of book | Band 1 value / sell | Band 3 value / sell | Band 5 value / sell |
|---|---|---|---|---|---|
| 3 | 30 | 15% | 4.59% / 18 | 6.72% / 29 | 9.41% / 29 |
| 4 | 42 | 25% | 4.59% / 18 | 6.78% / 39 | 9.73% / 41 |
| 5 | 54 | 35% | 4.59% / 18 | 6.78% / 39 | 9.80% / 53 |
| 6 | 66 | 15% | 4.59% / 18 | 6.78% / 39 | 9.80% / 55 |
| 10 | 114 | 10% | 4.59% / 18 | 6.78% / 39 | 9.80% / 55 |

The limitation period is a cliff, not a gentle decay: it ends the plan. On a
three year term bands 3 to 5 are pulled forward to a sale at month 29, one
month before the cliff, and band 5 loses 0.39 points of face value. The weakest
band sells at 18 months regardless of term, so its value is identical at every
term. The 36 month rung in the ladder is the cost of planning past the cliff:
1,940 accounts have no market by the sale date.

### Sensitivity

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

A higher sale price is worth more to the plan even before it sells anything,
because it is an option on a better exit: 3 to 6 cents moves the expected value
from 6.70 to 7.69 percent with no account sold at charge-off. Faster decay (tau
12) cuts value to 5.91 percent; slower decay (tau 24) lifts it to 7.98 percent,
so the level is an assumption and the ranking is the claim. Discounting at 0
percent lifts value to 7.68 percent; at 15 percent it falls to 6.48 percent.

### Other seeds

| Seed | Face value | Sell now | Premium forever | Stop rule | % of face | Band 1 sell month | Band 5 sell month |
|---|---|---|---|---|---|---|---|
| 20261226 | $32,360,575.99 | $1,294,423.04 | $2,036,959.63 | $2,282,640.32 | 7.05% | 18 | 53 |
| 20261227 | $32,563,764.62 | $1,302,550.58 | $1,978,543.62 | $2,243,093.68 | 6.89% | 18 | 53 |
| 20261228 | $32,457,988.48 | $1,298,319.54 | $1,955,077.29 | $2,190,548.13 | 6.75% | 18 | 53 |

Sell now is 4.00 percent of face on every seed because the price is a constant.
The stop rule lands between 6.75 and 7.05 percent, and the sell months do not
move, because the clock is a property of the model, not of the draw.

Invariants across all twelve policies: max end-state error 0, max cash identity
error 0.0 cents, and gross collections ordered by intensity (premium >= standard
>= in house >= write off) on the shared draws.

## Limits

- The book is synthetic and the recovery process is a single exponential hazard
  with one tau. The tau sweep alone moves the stop rule from 5.91 to 7.98
  percent of face, so the level is a modelling choice, not a market recovery
  rate. Only the ordering and the crossover logic are the claim.
- The settlement fraction is uniform and independent of the band and the
  balance. In a real book larger balances settle for a lower fraction, which
  would move the value of the weakest band.
- The limitation period is a clean cliff at the contract term minus six months,
  the same for every state, with no tolling, no partial payment restart, no
  bankruptcy and no probate. Nothing here is legal advice.
- No legal suit option is modelled. Suing is the one lever the limitation
  period directly changes, and it could make a strong band worth working past
  month 53.
- The buyer's price is a smooth exponential decay with no bid, no minimum
  price, no lotting and no forward flow. A bulk sale in the real market is
  lumpy and priced on a sample.
- No agency capacity, no performance heterogeneity between firms, no placement
  fee, and no second look at an account after it is placed. No partial payment
  plans, settlement offers, deceased or incapacitated handling, or taxes.
- In-house contact is assumed to cost $1.25 per account-month and to collect
  0.45 percent a month at band 3. In-house is dominated on this book at every
  age, and that conclusion depends on that cost; it is not swept.
- The planner knows the band mean multiplier and the mean settlement fraction,
  not the account's latent multiplier or its own fraction. A real recovery score
  is continuous and calibrated, not a five point band.
- The stop rule realizes 1.41 percent below its Bellman expectation on this
  book, and one of the three extra seeds lands 2.6 percent below its own
  expectation. Sampling noise on 15,000 accounts is the size of the score band's
  effect.
- One horizon (120 months), one discount rate per row, and one score band table.
  The sell clock is stable across the three extra seeds, not across a different
  hazard shape.

## Next

- Fit the hazard shape and tau to a real charge-off recovery tape: monthly cure
  and settlement rates by age, balance and score band, then recompute the sell
  month.
- Add the legal suit option with a cost, a win rate and an expected recovery, so
  the limitation period changes the plan instead of only ending it.
- Make the settlement amount a decision: a partial payment plan and a lump sum
  offer price, instead of a drawn fraction of face.
- Add agency performance heterogeneity and placement capacity, then test whether
  rotating accounts between a premium and a standard agency beats the premium
  agency alone.
- Price a forward flow sale with a multi-month delivery schedule against the
  spot sale, and compare the two exits at the same crossover.
- Calibrate the score band against a real recovery score's lift curve and report
  how much of the score's value survives the clock.
